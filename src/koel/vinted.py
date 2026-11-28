"""Scraper for vinted.cz.

The JSON API needs a session, but the server-rendered catalog page embeds the
search results in the Next.js flight data, so we read those. Searches are
capped at 960 results, therefore we query each kids shoe category group
separately (which also gives us the shoe type) and split groups that hit the
cap by price ranges.
"""

import json
import logging
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from koel.classify import COLORS, Classification, classify_text, is_kids_size
from koel.models import KIDS_MAX_SIZE, Shoe, Variant

BASE_URL = "https://www.vinted.cz"
CATALOG_URL = f"{BASE_URL}/catalog"
SEARCH_TEXT = "koel"
RESULTS_CAP = 960
MAX_PRICE = 5000  # CZK; the topmost price range is open-ended anyway
BRAND_RE = re.compile(r"koel\s*(4\s*kids)?", re.IGNORECASE)

# Leaf categories under Děti > Dívčí oblečení > Obuv and Děti > Chlapecké oblečení > Obuv
CATEGORY_GROUPS: dict[str, list[str]] = {
    "Kotníkové boty": ["2695", "2696", "2726", "2727"],
    "Sněhule": ["2697", "2728"],
    "Holínky": ["2698", "2729"],
    "Tenisky": ["2718", "2719", "2720", "2750", "2751", "2752", "2714", "2745", "2708", "2735"],
    "Sandály": ["2705", "2733", "2704", "2732", "2707", "2734", "2690", "2730", "2717", "2749"],
    "Pohorky": ["2711", "2742"],
    "Capáčky": ["1525", "1653"],
    "Bačkory": ["1534", "1661"],
    "Polobotky": ["2702", "2701", "2721", "2722", "1528", "1655"],
    "Baleríny": ["2753"],
}

# Vinted color filter ids, mapped to our vocabulary. Titles rarely mention colors, so we
# run one search per color to learn them.
COLOR_IDS: dict[str, str] = {
    "1": "Černá",
    "2": "Hnědá",
    "3": "Šedá",
    "4": "Béžová",
    "5": "Růžová",
    "6": "Fialová",
    "7": "Červená",
    "8": "Žlutá",
    "9": "Modrá",
    "10": "Zelená",
    "11": "Oranžová",
    "12": "Bílá",
    "13": "Stříbrná",
    "14": "Zlatá",
    "15": "Barevná",
    "16": "Zelená",  # khaki
    "17": "Modrá",  # turquoise
    "20": "Béžová",  # cream
    "21": "Oranžová",  # apricot
    "22": "Růžová",  # coral
    "23": "Vínová",
    "24": "Růžová",  # rose
    "25": "Fialová",  # lilac
    "26": "Modrá",  # light blue
    "27": "Modrá",  # navy
    "28": "Zelená",  # dark green
    "29": "Žlutá",  # mustard
    "30": "Zelená",  # mint
}

FLIGHT_DATA_RE = re.compile(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', re.DOTALL)
ITEMS_MARKER = '"items":{"items":['

logger = logging.getLogger(__name__)


class ParseError(Exception):
    pass


@dataclass(frozen=True)
class VintedItem:
    id: str
    title: str
    url: str
    brand: str | None
    size: str | None
    condition: str | None
    price: int
    image: str
    image_large: str = ""


@dataclass(frozen=True)
class CatalogPage:
    items: list[VintedItem]
    total_entries: int
    total_pages: int


def _round_price(amount: str) -> int:
    return int(Decimal(amount).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _parse_item(data: dict) -> VintedItem:
    item = data["productItem"]
    box = item.get("itemBox") or {}
    details = (box.get("secondLine") or "").split(" · ")
    size, condition = (details[0], details[-1]) if len(details) > 1 else (None, details[0] or None)
    price = item.get("totalItemPrice") or item["price"]
    return VintedItem(
        id=str(item["id"]),
        title=item["title"].strip(),
        url=BASE_URL + item["url"].split("?")[0],
        brand=box.get("firstLine") or None,
        size=size,
        condition=condition,
        price=_round_price(price["amount"]),
        image=item.get("thumbnailUrl") or "",
        # the first photo's own URL is its 800 px version, the thumbnail is 310 px
        image_large=((item.get("photos") or [{}])[0].get("url")) or "",
    )


def parse_catalog(html: str) -> CatalogPage:
    for chunk in FLIGHT_DATA_RE.findall(html):
        if '\\"items\\":{\\"items\\":[' not in chunk:
            continue
        data = json.loads(f'"{chunk}"')
        start = data.index(ITEMS_MARKER) + len('"items":')
        payload, _ = json.JSONDecoder().raw_decode(data, start)
        pagination = payload.get("pagination")
        if not isinstance(pagination, dict):
            pagination = {}
        return CatalogPage(
            items=[_parse_item(i) for i in payload["items"]],
            total_entries=pagination.get("total_entries", 0),
            total_pages=pagination.get("total_pages", 0),
        )
    raise ParseError("Search results not found in the page")


def to_shoe(item: VintedItem, category_type: str | None) -> Shoe | None:
    if not item.brand or not BRAND_RE.fullmatch(item.brand.strip()):
        return None
    if not item.size or not is_kids_size(item.size, KIDS_MAX_SIZE):
        return None
    classification = (
        Classification(types=[category_type] if category_type else []) | classify_text(item.title)
    ).with_derived_seasons()
    return Shoe(
        id=f"vinted:{item.id}",
        source="vinted",
        title=item.title,
        url=item.url,
        image=item.image,
        image_large=item.image_large or None,
        second_hand=True,
        condition=item.condition,
        variants=[Variant(size=item.size.replace(",", "."), price=item.price)],
        types=classification.types,
        seasons=classification.seasons,
        materials=classification.materials,
        colors=classification.colors,
    )


Fetch = Callable[[str, list[tuple[str, str]]], str]


def _params(
    catalog_ids: Iterable[str], page: int, price_from: int | None, price_to: int | None, extra: list[tuple[str, str]]
) -> list[tuple[str, str]]:
    params = [("search_text", SEARCH_TEXT), *(("catalog[]", c) for c in catalog_ids), *extra]
    params.append(("order", "price_low_to_high"))
    if price_from:
        params.append(("price_from", str(price_from)))
    if price_to is not None:
        params += [("price_to", str(price_to)), ("currency", "CZK")]
    params.append(("page", str(page)))
    return params


def _search(
    fetch: Fetch, catalog_ids: list[str], extra: list[tuple[str, str]], lo: int = 0, hi: int = MAX_PRICE
) -> list[VintedItem]:
    price_from, price_to = (lo or None), (None if hi >= MAX_PRICE else hi)
    first = parse_catalog(fetch(CATALOG_URL, _params(catalog_ids, 1, price_from, price_to, extra)))
    if first.total_entries >= RESULTS_CAP and hi - lo > 1:
        mid = (lo + hi) // 2
        # ranges overlap at the boundary so that prices with decimals aren't lost
        return _search(fetch, catalog_ids, extra, lo, mid) + _search(fetch, catalog_ids, extra, mid, hi)
    if first.total_entries >= RESULTS_CAP:
        logger.warning("vinted: price range %d-%d still capped, some items are missing", lo, hi)
    items = list(first.items)
    for page in range(2, first.total_pages + 1):
        items += parse_catalog(fetch(CATALOG_URL, _params(catalog_ids, page, price_from, price_to, extra))).items
    return items


def scrape(
    fetch: Fetch, groups: dict[str, list[str]] = CATEGORY_GROUPS, colors: dict[str, str] = COLOR_IDS
) -> list[Shoe]:
    shoes: dict[str, Shoe] = {}
    for category_type, catalog_ids in groups.items():
        items = _search(fetch, catalog_ids, [])
        found = [s for s in (to_shoe(i, category_type) for i in items) if s]
        logger.info("vinted: %s: %d items, %d kids Koel shoes", category_type, len(items), len(found))
        for shoe in found:
            shoes.setdefault(shoe.id, shoe)

    all_catalog_ids = [c for ids in groups.values() for c in ids]
    for color_id, color in colors.items():
        items = _search(fetch, all_catalog_ids, [("color_ids[]", color_id)])
        logger.info("vinted: color %s (%s): %d items", color_id, color, len(items))
        for item in items:
            if shoe := shoes.get(f"vinted:{item.id}"):
                shoe.colors = sorted({*shoe.colors, color}, key=COLORS.index)
    return list(shoes.values())
