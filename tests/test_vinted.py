import pytest

from koel import vinted
from koel.models import Variant


def test_parse_catalog(fixture_html):
    page = vinted.parse_catalog(fixture_html("vinted/catalog-snow-boots-single-page.html"))

    assert page.total_entries == 30
    assert page.total_pages == 1
    assert len(page.items) == 30
    item = page.items[0]
    assert item.id.isdigit()
    assert item.url.startswith("https://www.vinted.cz/items/")
    assert item.brand == "Koel"
    assert item.size == "28"
    assert item.condition == "Uspokojivý"
    assert item.price == 71  # total incl. buyer protection fee, rounded
    assert item.image.startswith("https://images1.vinted.net/")
    assert item.image_large.startswith("https://images1.vinted.net/")
    assert "/f800/" in item.image_large  # 800 px version for the photo viewer


def test_parse_catalog_capped_results(fixture_html):
    page = vinted.parse_catalog(fixture_html("vinted/catalog-ankle-boots-capped.html"))

    assert page.total_entries == vinted.RESULTS_CAP
    assert len(page.items) == 96


def test_parse_catalog_past_last_page(fixture_html):
    page = vinted.parse_catalog(fixture_html("vinted/catalog-past-last-page.html"))

    assert page.items == []
    assert page.total_entries == 0
    assert page.total_pages == 0


def test_parse_catalog_items_without_size(fixture_html):
    items = vinted.parse_catalog(fixture_html("vinted/catalog-non-shoes-and-no-size.html")).items

    by_title = {i.title: i for i in items}
    assert by_title["KOELL śpiworek niemowlęcy 1 TOG, nowy"].size is None
    assert by_title["KOELL śpiworek niemowlęcy 1 TOG, nowy"].condition == "Nový s visačkou"
    assert by_title["Sneakersi Koel Barefoot impermeabili imblaniti"].size == "Univerzální"


def test_parse_catalog_rejects_unexpected_html():
    with pytest.raises(vinted.ParseError):
        vinted.parse_catalog("<html><body>Access denied</body></html>")


def make_item(**kwargs):
    defaults = dict(
        id="1",
        title="Zimní boty Koel modré",
        url="https://www.vinted.cz/items/1",
        brand="Koel",
        size="28",
        condition="Dobrý",
        price=500,
        image="https://images1.vinted.net/x.webp",
        image_large="https://images1.vinted.net/x-f800.webp",
    )
    return vinted.VintedItem(**(defaults | kwargs))


def test_to_shoe():
    shoe = vinted.to_shoe(make_item(), "Sněhule")

    assert shoe.id == "vinted:1"
    assert shoe.source == "vinted"
    assert shoe.second_hand is True
    assert shoe.condition == "Dobrý"
    assert shoe.image_large == "https://images1.vinted.net/x-f800.webp"
    assert shoe.variants == [Variant(size="28", price=500)]
    assert shoe.types == ["Sněhule", "Zimní boty"]
    assert shoe.seasons == ["Zima"]
    assert shoe.colors == ["Modrá"]


@pytest.mark.parametrize("brand", ["Koel", "KOEL", "Koel4kids", "koel4kids", "Koel 4 Kids"])
def test_to_shoe_accepts_koel_brands(brand):
    assert vinted.to_shoe(make_item(brand=brand), None) is not None


@pytest.mark.parametrize("brand", ["Koell", "Jonap", "Bundgaard"])
def test_to_shoe_rejects_other_brands(brand):
    assert vinted.to_shoe(make_item(brand=brand), None) is None


@pytest.mark.parametrize("size", [None, "Univerzální", "36", "40"])
def test_to_shoe_rejects_missing_or_adult_sizes(size):
    assert vinted.to_shoe(make_item(size=size), None) is None


def test_to_shoe_new_with_tags_is_still_second_hand():
    shoe = vinted.to_shoe(make_item(condition="Nový s visačkou"), None)
    assert shoe.second_hand is True
    assert shoe.condition == "Nový s visačkou"


def test_scrape_splits_capped_price_ranges(fixture_html):
    capped = fixture_html("vinted/catalog-ankle-boots-capped.html")
    small = fixture_html("vinted/catalog-snow-boots-single-page.html")
    empty = fixture_html("vinted/catalog-past-last-page.html")
    calls = []

    def fetch(url, params):
        params = dict(params)
        calls.append(params)
        price_range = (int(params.get("price_from", 0)), int(params.get("price_to", vinted.MAX_PRICE)))
        # pretend only the full range and the first half are over the cap
        if price_range in [(0, vinted.MAX_PRICE), (0, vinted.MAX_PRICE // 2)]:
            return capped if params["page"] == "1" else empty
        return small

    shoes = vinted.scrape(fetch, groups={"Kotníkové boty": ["2695"]}, colors={})

    ranges = [(c.get("price_from"), c.get("price_to")) for c in calls if c["page"] == "1"]
    assert ranges[0] == (None, None)
    assert len(ranges) == 1 + 2 + 2  # full range, its halves, halves of the first half
    ids = [s.id for s in shoes]
    assert len(ids) == len(set(ids)), "items are deduplicated across overlapping ranges"
    assert all("Kotníkové boty" in s.types for s in shoes)


def test_scrape_adds_colors_from_color_searches(fixture_html):
    snow = fixture_html("vinted/catalog-snow-boots-single-page.html")
    empty = fixture_html("vinted/catalog-past-last-page.html")
    snow_ids = {f"vinted:{i.id}" for i in vinted.parse_catalog(snow).items}

    def fetch(url, params):
        colors = [v for k, v in params if k == "color_ids[]"]
        if not colors or colors == ["27"]:  # navy
            return snow
        return empty

    shoes = vinted.scrape(fetch, groups={"Sněhule": ["2697"]}, colors={"27": "Modrá", "1": "Černá"})

    assert {s.id for s in shoes} <= snow_ids
    assert all("Modrá" in s.colors for s in shoes)
    assert not any("Černá" in s.colors and "čern" not in s.title.lower() for s in shoes)
