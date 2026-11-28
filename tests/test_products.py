import pytest

from koel.models import Shoe, Variant
from koel.products import bosonozka_model, group_products


@pytest.mark.parametrize(
    "title, model",
    [
        ("Barefoot dětské kotníkové boty Koel - Daro Leather Lavandel fialové", "Daro"),
        ("Barefoot zimní boty Koel - Milo 3.0 Hydro WP Purple fialové", "Milo"),
        ("Barefoot dětské tenisky Koel - Danny II Napa Taupe béžové", "Danny"),
        ("Barefoot tenisky KOEL - Mason Mesh Lavandel vegan fialové", "Mason"),
        ("Barefoot dětské zimní holínky Koel - Wibi Solid Wool Yellow žluté", "Wibi"),
        ("Barefoot kotníkové outodoorkové boty Koel - Ruo Prints Navy modré", "Ruo"),
    ],
)
def test_bosonozka_model_is_the_first_word_after_the_brand(title, model):
    assert bosonozka_model(title) == model


@pytest.mark.parametrize(
    "title",
    [
        "Barefoot dětské holínky Koel - Blue tmavě modré",
        "Barefoot dětské holínky Koel - Yellow žluté",
        "Barefoot dětské holínky Koel - White flowers bílé",
        "Barefoot dětské holínky Koel - Flowers bílé kytičky",
        "Barefoot dětské holínky Koel - Blossom růžové",
        "Barefoot dětské holínky Koel - Solid V2 Yellow žluté",
        "Barefoot dětské holínky Koel - Neopren Navy modré",
    ],
)
def test_bosonozka_shoes_named_only_by_color_or_material_have_no_model(title):
    assert bosonozka_model(title) is None


def shoe(id, title, price, source="bosonozka", image=None):
    return Shoe(
        id=id,
        source=source,
        title=title,
        url=f"https://example.com/{id}",
        image=image or f"https://img/{id}",
        second_hand=source == "vinted",
        variants=[Variant(size="25", price=price)],
    )


def test_group_products_groups_shop_colors_of_one_model():
    shoes = [
        shoe("bosonozka:1", "Barefoot dětské kotníkové boty Koel - Dimo Tex Napa Red červené", 1990),
        shoe("bosonozka:2", "Barefoot dětské kotníkové boty Koel - Dimo Tex Napa Blue modré", 1890),
        shoe("bosonozka:3", "Barefoot dětské holínky Koel - Blue tmavě modré", 990),
    ]

    products = group_products(shoes)

    assert [(p.id, p.name, [o.id for o in p.offers]) for p in products] == [
        ("model:dimo", "Dimo", ["bosonozka:2", "bosonozka:1"]),
        ("bosonozka:3", None, ["bosonozka:3"]),
    ]


def test_group_products_never_pairs_vinted_listings_even_when_the_title_names_a_shop_model():
    shoes = [
        shoe("bosonozka:1", "Barefoot dětské kotníkové boty Koel - Dimo Tex Napa Red červené", 1990),
        shoe("vinted:1", "Koel Dimo Tex Napa Blue", 450, source="vinted"),
        shoe("vinted:2", "Koel Dimo 27", 500, source="vinted"),
    ]

    products = group_products(shoes)

    assert [(p.id, p.name, [o.id for o in p.offers]) for p in products] == [
        ("model:dimo", "Dimo", ["bosonozka:1"]),
        ("vinted:1", None, ["vinted:1"]),
        ("vinted:2", None, ["vinted:2"]),
    ]


def test_product_to_dict_nests_offers():
    [product] = group_products([shoe("bosonozka:1", "Barefoot tenisky Koel - Dylan Textiel modré", 1490)])

    data = product.to_dict()

    assert data["id"] == "model:dylan"
    assert data["name"] == "Dylan"
    assert [o["id"] for o in data["offers"]] == ["bosonozka:1"]
