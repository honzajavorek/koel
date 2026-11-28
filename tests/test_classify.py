import pytest

from koel.classify import classify_params, classify_text, parse_size


@pytest.mark.parametrize(
    "text, expected",
    [
        ("24", 24.0),
        ("23,5", 23.5),
        ("23.5", 23.5),
        (" 31 ", 31.0),
        ("Univerzální", None),
        ("", None),
        ("24-25", None),
    ],
)
def test_parse_size(text, expected):
    assert parse_size(text) == expected


@pytest.mark.parametrize(
    "title, types, seasons",
    [
        ("Zimní boty Koel 30", ["Zimní boty"], ["Zima"]),
        ("Koel 29 zimni", ["Zimní boty"], ["Zima"]),
        ("Buty zimowe 23", ["Zimní boty"], ["Zima"]),
        ("Celoroční boty Koel Danny Fantasy vel. 27", ["Celoroční boty"], ["Jaro/podzim"]),
        ("Koel prechodné barefoot topánky 31", ["Celoroční boty"], ["Jaro/podzim"]),
        ("Holinky Koel", ["Holínky"], []),
        ("Gumáky Koel", ["Holínky"], []),
        ("Koel Wellies tractors", ["Holínky"], []),
        ("Sandálky Koel", ["Sandály"], ["Léto"]),
        ("Botasky Koel 25", ["Tenisky"], []),
        ("Plátěné tenisky Koel", ["Tenisky", "Plátěnky"], ["Léto"]),
        ("Dívčí kontníkové boty", ["Kotníkové boty"], []),
        ("Zimní kožené kozačky Koel s ovčí vlnou", ["Zimní boty", "Kozačky"], ["Zima"]),
        ("Koel 22", [], []),
    ],
)
def test_classify_text_types_and_seasons(title, types, seasons):
    result = classify_text(title)
    assert result.types == types
    assert result.seasons == seasons


@pytest.mark.parametrize(
    "title, materials",
    [
        ("Koel Denis Napa, barefoot kožené tenisky, vel 31", ["Kůže"]),
        ("Celoroční boty Koel David Suede", ["Semiš"]),
        ("Barefoot dětské zimní boty Koel - Demil Tex Wool Blue", ["Membrána", "Vlna"]),
        ("Koel milo hydro - zimni boty s membranou, vel.28", ["Membrána"]),
        ("Plátěné boty Koel", ["Textil"]),
        ("Koel Bonnie Lambswool, vel. 21, barva Old pink", ["Vlna"]),
        ("Texas", []),
    ],
)
def test_classify_text_materials(title, materials):
    assert classify_text(title).materials == materials


@pytest.mark.parametrize(
    "title, colors",
    [
        ("Barefoot zimní boty Koel - Milo 3.0 Hydro WP Navy modré", ["Modrá"]),
        ("Koel Bonnie Lambswool, vel. 21, barva Old pink", ["Růžová"]),
        ("Barefoot Korl Drew merino vel. 33 černé", ["Černá"]),
        ("Czarne botki dziewczęce skórzane rozmiar 33", ["Černá"]),
        ("Koel Bob M Olive vel.27", ["Zelená"]),
        ("Barefoot zimní boty Koel - Dry Hydro Bordo vínové", ["Vínová"]),
        ("Koel Dimo Tex Napa Merino Cognac hnědé", ["Hnědá"]),
        ("Redwood", []),
        ("Zimní boty Koel", []),
    ],
)
def test_classify_text_colors(title, colors):
    assert classify_text(title).colors == colors


def test_classify_params_maps_shop_vocabulary():
    params = {
        "Kategorie": ["Zimní obuv", "Kotníková obuv", "KOEL velikost 22"],
        "Barva": ["Modrá", "Tmavě modrá", "Třpytky"],
        "Sezóna": ["Podzim", "Zima"],
        "Materiál svršku": ["Broušená kůže", "Membrána"],
        "Materiál podšívky": ["Vlna"],
    }
    result = classify_params(params)
    assert result.types == ["Zimní boty", "Kotníkové boty"]
    assert result.seasons == ["Zima", "Jaro/podzim"]
    assert result.materials == ["Semiš", "Membrána", "Vlna"]
    assert result.colors == ["Modrá"]


def test_classify_params_empty():
    result = classify_params({})
    assert (result.types, result.seasons, result.materials, result.colors) == ([], [], [], [])


def test_classification_merge_keeps_order_and_dedupes():
    a = classify_text("Zimní boty modré")
    b = classify_text("Kotníkové zimní boty černé")
    merged = a | b
    assert merged.types == ["Zimní boty", "Kotníkové boty"]
    assert merged.colors == ["Modrá", "Černá"]
    assert merged.seasons == ["Zima"]
