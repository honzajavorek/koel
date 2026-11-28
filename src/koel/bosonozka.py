"""Scraper for bosonozka.cz, a Shoptet e-shop.

The brand listing shows only in-stock sizes, which is enough to skip adult-only
products. Detail pages are needed for per-size prices, inner dimensions and
the structured parameters (category, color, season, material).
"""

import logging
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.parse import urljoin

from selectolax.lexbor import LexborHTMLParser, LexborNode

from koel.classify import classify_params, classify_text, is_kids_size
from koel.models import KIDS_MAX_SIZE, Shoe, Variant

BASE_URL = "https://www.bosonozka.cz"
START_URL = f"{BASE_URL}/koel4kids/"
SIZE_PARAMETER_ID = "5"
BRAND_RE = re.compile(r"koel\s*(4\s*kids)?", re.IGNORECASE)
NON_SHOE_CATEGORIES = {"Vložky do bot"}

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ListingProduct:
    id: str
    url: str
    title: str
    image: str
    sizes: list[str]
    image_large: str = ""

    def has_kids_sizes(self) -> bool:
        return any(is_kids_size(s, KIDS_MAX_SIZE) for s in self.sizes)


@dataclass(frozen=True)
class ListingPage:
    products: list[ListingProduct]
    next_url: str | None


@dataclass(frozen=True)
class DetailVariant:
    size: str
    price: int
    in_stock: bool
    length_mm: int | None
    width_mm: int | None


@dataclass(frozen=True)
class Detail:
    brand: str | None
    variants: list[DetailVariant]
    params: dict[str, list[str]]


def _text(node: LexborNode | None) -> str:
    return node.text(strip=True) if node else ""


def _image_url(img: LexborNode | None) -> str:
    """Images below the fold have a placeholder in src and the real URL in data-src."""
    if img is None:
        return ""
    url = (img.attributes.get("data-src") or img.attributes.get("src") or "").strip()
    return urljoin(BASE_URL, url) if not url.startswith("data:") else ""


def _large_image_url(url: str) -> str:
    """Shoptet serves the 1024 px version of a product photo under /big/, the listing uses a small /detail/ one."""
    if "/user/shop/detail/" not in url:
        return ""
    return url.split("?")[0].replace("/user/shop/detail/", "/user/shop/big/")


def parse_listing(html: str) -> ListingPage:
    tree = LexborHTMLParser(html)
    products = []
    for card in tree.css("#products .product .p"):
        link = card.css_first("a.name")
        image = card.css_first("a.image img")
        sizes = [_text(a) for a in card.css(f'.widget-parameter-wrapper[data-parameter-id="{SIZE_PARAMETER_ID}"] a')]
        products.append(
            ListingProduct(
                id=card.attributes["data-micro-product-id"],
                url=urljoin(BASE_URL, link.attributes["href"]),
                title=" ".join(_text(card.css_first("[data-testid=productCardName]")).split()),
                image=_image_url(image),
                image_large=_large_image_url(_image_url(image)),
                sizes=sizes,
            )
        )
    next_link = tree.css_first("link[rel=next]")
    return ListingPage(products=products, next_url=next_link.attributes.get("href") if next_link else None)


def _parse_variant(option: LexborNode) -> DetailVariant | None:
    label = option.text().replace("\xa0", " ")
    size = re.search(r"Velikost: ([^,\s]+)", label)
    if not size:
        return None
    # the shop's table of "real inner dimensions" shows these are the inner length and width
    length = re.search(r"Délka boty: (\d+)", label)
    width = re.search(r"Šířka boty: (\d+)", label)
    return DetailVariant(
        size=size.group(1),
        price=round(float(option.attributes["data-customerprice"])),
        in_stock="data-disable-button" not in option.attributes,
        length_mm=int(length.group(1)) if length else None,
        width_mm=int(width.group(1)) if width else None,
    )


def parse_detail(html: str) -> Detail:
    tree = LexborHTMLParser(html)
    options = [o for o in tree.css("#simple-variants-select option") if o.attributes.get("value")]
    variants = [v for v in map(_parse_variant, options) if v]

    params: dict[str, list[str]] = {}
    for row in tree.css(".extended-description table.detail-parameters tr"):
        th, td = row.css_first("th"), row.css_first("td")
        if th and td:
            name = _text(th).rstrip(":").strip()
            params[name] = [_text(a) for a in td.css("a")] or [_text(td)]

    return Detail(
        brand=_text(tree.css_first("[data-testid=productCardBrandName]")) or None, variants=variants, params=params
    )


def to_shoe(product: ListingProduct, detail: Detail) -> Shoe | None:
    if not detail.brand or not BRAND_RE.fullmatch(detail.brand):
        return None
    if NON_SHOE_CATEGORIES & set(detail.params.get("Kategorie", [])):
        return None

    from_params = classify_params(detail.params).with_derived_seasons()
    if not from_params.types:
        return None
    from_title = classify_text(product.title)

    variants = [
        Variant(size=v.size, price=v.price, length_mm=v.length_mm, width_mm=v.width_mm)
        for v in detail.variants
        if v.in_stock and is_kids_size(v.size, KIDS_MAX_SIZE)
    ]
    if not variants:
        return None

    return Shoe(
        id=f"bosonozka:{product.id}",
        source="bosonozka",
        title=product.title,
        url=product.url,
        image=product.image,
        image_large=product.image_large or None,
        second_hand=False,
        variants=variants,
        types=from_params.types,
        seasons=from_params.seasons,
        materials=from_params.materials or from_title.materials,
        colors=from_params.colors or from_title.colors,
    )


def scrape(fetch: Callable[[str], str], workers: int = 4) -> list[Shoe]:
    products: list[ListingProduct] = []
    url: str | None = START_URL
    while url:
        page = parse_listing(fetch(url))
        products.extend(page.products)
        url = urljoin(BASE_URL, page.next_url) if page.next_url else None
    logger.info("bosonozka: %d products listed", len(products))

    kids_products = list({p.id: p for p in products if p.has_kids_sizes()}.values())
    with ThreadPoolExecutor(max_workers=workers) as pool:
        details = list(pool.map(lambda p: parse_detail(fetch(p.url)), kids_products))

    shoes = [s for s in map(to_shoe, kids_products, details, strict=True) if s]
    logger.info("bosonozka: %d kids products, %d shoes", len(kids_products), len(shoes))
    return shoes
