from koel import bosonozka
from koel.models import Shoe, Variant


def test_parse_listing_first_page(fixture_html):
    page = bosonozka.parse_listing(fixture_html("bosonozka/listing-first-page.html"))

    assert len(page.products) == 22  # the "top products" box is not part of the listing
    assert page.next_url == "/koel4kids/strana-2/"

    first = page.products[0]
    assert first.id == "60434"
    assert first.url == "https://www.bosonozka.cz/zimni-obuv/barefoot-zimni-boty-koel-milo-3-0-hydro-wp-navy/"
    assert first.title == "Barefoot zimní boty Koel - Milo 3.0 Hydro WP Navy modré"
    assert first.image.startswith("https://www.bosonozka.cz/user/shop/detail/60434_")
    # the same photo at 1024 px for the photo viewer, the listing one is a small thumbnail
    assert first.image_large.startswith("https://www.bosonozka.cz/user/shop/big/60434_")
    assert "?" not in first.image_large
    assert first.sizes == ["24", "29", "31", "33", "35", "41"]


def test_parse_listing_last_page(fixture_html):
    page = bosonozka.parse_listing(fixture_html("bosonozka/listing-last-page.html"))

    assert len(page.products) == 6
    assert page.next_url is None


def test_listing_product_has_kids_sizes(fixture_html):
    products = bosonozka.parse_listing(fixture_html("bosonozka/listing-first-page.html")).products

    kids = [p for p in products if p.has_kids_sizes()]
    adults = [p for p in products if not p.has_kids_sizes()]
    assert kids and adults
    assert all(min(float(s) for s in p.sizes) > 35 for p in adults)


def test_parse_detail_variants(fixture_html):
    detail = bosonozka.parse_detail(fixture_html("bosonozka/detail-unisex-many-sizes-prices.html"))

    assert detail.brand == "KOEL"
    assert len(detail.variants) == 18
    assert detail.variants[0] == bosonozka.DetailVariant(
        size="24", price=2011, in_stock=True, length_mm=162, width_mm=66
    )
    assert detail.variants[1] == bosonozka.DetailVariant(
        size="25", price=2117, in_stock=False, length_mm=168, width_mm=68
    )
    # the shop's table of real inner dimensions says the variant labels "Délka/Šířka boty" are inner length/width
    in_stock = [v.size for v in detail.variants if v.in_stock]
    assert in_stock == ["24", "29", "31", "33", "35", "41"]


def test_parse_detail_params(fixture_html):
    detail = bosonozka.parse_detail(fixture_html("bosonozka/detail-unisex-many-sizes-prices.html"))

    assert detail.params["Kategorie"] == ["Zimní obuv"]
    assert detail.params["Barva"] == ["Modrá", "Tmavě modrá"]
    assert detail.params["Sezóna"] == ["Zima"]
    assert detail.params["Materiál svršku"] == ["Broušená kůže", "Membrána"]


def test_parse_detail_variant_without_inner_dimensions(fixture_html):
    detail = bosonozka.parse_detail(fixture_html("bosonozka/detail-insoles-not-shoes.html"))

    assert detail.variants[0] == bosonozka.DetailVariant(
        size="22", price=522, in_stock=False, length_mm=None, width_mm=None
    )
    assert detail.variants[1].in_stock is True


def test_to_shoe_keeps_only_kids_sizes_in_stock(fixture_html):
    product = bosonozka.parse_listing(fixture_html("bosonozka/listing-first-page.html")).products[0]
    detail = bosonozka.parse_detail(fixture_html("bosonozka/detail-unisex-many-sizes-prices.html"))

    shoe = bosonozka.to_shoe(product, detail)

    assert isinstance(shoe, Shoe)
    assert shoe.id == "bosonozka:60434"
    assert shoe.image_large == product.image_large
    assert shoe.source == "bosonozka"
    assert shoe.second_hand is False
    assert shoe.variants == [
        Variant(size="24", price=2011, length_mm=162, width_mm=66),
        Variant(size="29", price=2117, length_mm=191, width_mm=74),
        Variant(size="31", price=2117, length_mm=204, width_mm=78),
        Variant(size="33", price=2291, length_mm=217, width_mm=84),
        Variant(size="35", price=2117, length_mm=230, width_mm=88),
    ]
    assert shoe.types == ["Zimní boty"]
    assert shoe.seasons == ["Zima"]
    assert shoe.colors == ["Modrá"]
    assert shoe.materials == ["Semiš", "Membrána", "Vlna"]


def test_to_shoe_koel4kids_brand(fixture_html):
    detail = bosonozka.parse_detail(fixture_html("bosonozka/detail-koel4kids-mixed-variant-labels.html"))
    product = bosonozka.ListingProduct(
        id="1",
        url="https://example.com",
        title="Barefoot tenisky Koel4kids - Mason Mesh Lavandel fialové",
        image="",
        sizes=["24"],
    )

    shoe = bosonozka.to_shoe(product, detail)

    assert shoe is not None
    assert "Tenisky" in shoe.types
    assert shoe.colors == ["Růžová", "Fialová"]


def test_to_shoe_rejects_other_brands(fixture_html):
    detail = bosonozka.parse_detail(fixture_html("bosonozka/detail-other-brand.html"))
    product = bosonozka.ListingProduct(
        id="1",
        url="https://example.com",
        title="Barefoot dětské zimní boty Jonap - Jerry roseate fialové",
        image="",
        sizes=["24"],
    )

    assert bosonozka.to_shoe(product, detail) is None


def test_to_shoe_rejects_non_shoes(fixture_html):
    detail = bosonozka.parse_detail(fixture_html("bosonozka/detail-insoles-not-shoes.html"))
    product = bosonozka.ListingProduct(
        id="1", url="https://example.com", title="Zateplovací vložky do holínek Koel", image="", sizes=["23"]
    )

    assert bosonozka.to_shoe(product, detail) is None


def test_scrape_follows_pagination_and_skips_adult_only(fixture_html):
    pages = {
        "https://www.bosonozka.cz/koel4kids/": fixture_html("bosonozka/listing-first-page.html"),
        "https://www.bosonozka.cz/koel4kids/strana-2/": fixture_html("bosonozka/listing-last-page.html"),
    }
    requested = []

    def fetch(url):
        requested.append(url)
        if url in pages:
            return pages[url]
        return fixture_html("bosonozka/detail-unisex-many-sizes-prices.html")

    shoes = bosonozka.scrape(fetch)

    listing_products = bosonozka.parse_listing(pages["https://www.bosonozka.cz/koel4kids/"]).products
    listing_products += bosonozka.parse_listing(pages["https://www.bosonozka.cz/koel4kids/strana-2/"]).products
    kids_products = [p for p in listing_products if p.has_kids_sizes()]
    detail_requests = [u for u in requested if u not in pages]
    assert len(detail_requests) == len(kids_products)
    assert len(shoes) == len(kids_products)


def test_parse_listing_lazy_loaded_images(fixture_html):
    products = bosonozka.parse_listing(fixture_html("bosonozka/listing-first-page.html")).products

    assert all(p.image.startswith("https://www.bosonozka.cz/user/shop/") for p in products)
    assert all("\n" not in p.image for p in products)
