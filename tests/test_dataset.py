from datetime import UTC, datetime

from koel.dataset import build_dataset
from koel.models import Shoe, Variant


def shoe(id, price, source="bosonozka"):
    return Shoe(
        id=id,
        source=source,
        title=id,
        url="https://example.com",
        image="",
        second_hand=source == "vinted",
        variants=[Variant(size="25", price=price)],
    )


def test_build_dataset_sorts_by_price_and_reports_sources():
    now = datetime(2026, 11, 28, tzinfo=UTC)

    def broken():
        raise RuntimeError("blocked")

    data = build_dataset({"bosonozka": lambda: [shoe("a", 900), shoe("b", 300)], "vinted": broken}, now=now)

    assert data["generated_at"] == "2026-11-28T00:00:00+00:00"
    assert [p["id"] for p in data["products"]] == ["b", "a"]
    assert data["sources"]["bosonozka"] == {"ok": True, "count": 2}
    assert data["sources"]["vinted"] == {"ok": False, "count": 0, "error": "RuntimeError: blocked"}


def test_build_dataset_omits_empty_optional_fields():
    data = build_dataset({"bosonozka": lambda: [shoe("a", 900)]})

    item = data["products"][0]["offers"][0]
    assert "condition" not in item
    assert item["variants"][0] == {"size": "25", "price": 900}
    assert "image_large" not in item


def test_build_dataset_includes_vocabulary_for_filter_order():
    data = build_dataset({})

    assert data["vocabulary"]["types"][0] == "Zimní boty"
    assert set(data["vocabulary"]) == {"types", "seasons", "materials", "colors"}


def test_build_dataset_groups_shop_colors_but_keeps_vinted_listings_separate():
    red = shoe("bosonozka:1", 1990)
    red.title = "Barefoot dětské kotníkové boty Koel - Dimo Tex Napa Red červené"
    blue = shoe("bosonozka:2", 1890)
    blue.title = "Barefoot dětské kotníkové boty Koel - Dimo Tex Napa Blue modré"
    used = shoe("vinted:1", 450, source="vinted")
    used.title = "Koel Dimo Tex Napa Blue"

    data = build_dataset({"bosonozka": lambda: [red, blue], "vinted": lambda: [used]})

    assert [(p["name"], [o["id"] for o in p["offers"]]) for p in data["products"]] == [
        (None, ["vinted:1"]),
        ("Dimo", ["bosonozka:2", "bosonozka:1"]),
    ]
    assert data["sources"]["vinted"] == {"ok": True, "count": 1}
