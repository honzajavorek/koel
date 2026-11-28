"""Shared vocabulary for both sources, so that items can be filtered together.

Structured shop parameters are mapped explicitly, free text (titles) is matched
by keyword stems. Czech is primary, but Vinted listings also come in Slovak,
Polish and English, and Koel model names often contain English color names.
"""

import re
from dataclasses import dataclass, field
from typing import Self

TYPES = [
    "Zimní boty",
    "Sněhule",
    "Celoroční boty",
    "Kotníkové boty",
    "Tenisky",
    "Plátěnky",
    "Sandály",
    "Holínky",
    "Kozačky",
    "Pohorky",
    "Capáčky",
    "Bačkory",
    "Polobotky",
    "Baleríny",
]
SEASONS = ["Zima", "Jaro/podzim", "Léto"]
MATERIALS = ["Kůže", "Semiš", "Membrána", "Vlna", "Textil", "Syntetika", "Guma"]
COLORS = [
    "Černá",
    "Bílá",
    "Šedá",
    "Hnědá",
    "Béžová",
    "Modrá",
    "Zelená",
    "Červená",
    "Vínová",
    "Růžová",
    "Fialová",
    "Žlutá",
    "Oranžová",
    "Zlatá",
    "Stříbrná",
    "Barevná",
]

SEASONS_BY_TYPE = {
    "Zimní boty": "Zima",
    "Sněhule": "Zima",
    "Celoroční boty": "Jaro/podzim",
    "Sandály": "Léto",
    "Plátěnky": "Léto",
}


def _patterns(spec: dict[str, list[str]]) -> dict[str, re.Pattern]:
    """Each keyword matches at a word start; a trailing '$' means whole word only."""
    compiled = {}
    for label, keywords in spec.items():
        parts = [rf"{re.escape(k[:-1])}\b" if k.endswith("$") else re.escape(k) for k in keywords]
        compiled[label] = re.compile(r"\b(?:" + "|".join(parts) + ")", re.IGNORECASE)
    return compiled


TYPE_KEYWORDS = _patterns(
    {
        "Zimní boty": ["zimn", "zimow", "zimné", "winter"],
        "Sněhule": ["sněhul", "snehul", "śniegow", "snow boot"],
        "Celoroční boty": ["celoroč", "celoroc", "přechodn", "prechodn", "jarní", "jarni", "podzimní", "podzimni"],
        "Kotníkové boty": ["kotník", "kotnik", "kontník", "kontnik", "členkov", "clenkov", "ankle"],
        "Tenisky": ["tenisk", "botask", "botas", "sneaker", "trampk"],
        "Plátěnky": ["plátěn", "platen", "plátěnk"],
        "Sandály": ["sandál", "sandal", "sandał"],
        "Holínky": ["holín", "holin", "gumák", "gumak", "wellie", "kalosz", "čižm"],
        "Kozačky": ["kozač", "kozac", "kozak"],
        "Pohorky": ["pohork", "trek", "outdoor"],
        "Capáčky": ["capáč", "capac", "první botičky", "prvni boticky", "první krůčky"],
        "Bačkory": ["bačkor", "backor", "papuč", "papuc", "přezůvk", "prezuvk", "domácí obuv"],
        "Polobotky": ["polobot"],
        "Baleríny": ["balerín", "balerin"],
    }
)

SEASON_KEYWORDS = _patterns(
    {
        "Zima": ["zimn", "zimow", "zimné", "winter"],
        "Jaro/podzim": ["celoroč", "celoroc", "přechodn", "prechodn", "jarní", "jarni", "podzim", "jesien"],
        "Léto": ["letní", "letni", "letn", "summer"],
    }
)

MATERIAL_KEYWORDS = _patterns(
    {
        "Kůže": ["kůž", "kuz", "kožen", "kozen", "leather", "napa", "nappa", "skór", "skor"],
        "Semiš": ["semiš", "semis", "suede", "velur", "broušen"],
        "Membrána": ["membrán", "membran", "tex$", "hydro", "wp$", "nepromok", "waterproof"],
        "Vlna": ["vln", "wool", "merino", "ovčí", "ovci", "lambswool", "kožíš", "kozis", "wełn"],
        "Textil": ["textil", "plátěn", "platen", "cotton", "canvas", "mesh"],
        "Guma": ["gum", "kaučuk"],
    }
)

COLOR_KEYWORDS = _patterns(
    {
        "Černá": ["čern", "cern", "black", "czarn"],
        "Bílá": ["bíl", "bila", "bile", "white", "biał", "bial"],
        "Šedá": ["šed", "sedá", "sedé", "grey", "gray", "szar", "antracit", "anthracite"],
        "Hnědá": ["hněd", "hned", "brown", "cognac", "koňak", "chocolate", "čokolád", "brąz", "camel", "tan$"],
        "Béžová": ["béž", "bezov", "beige", "sand$", "nude", "krémov", "cream"],
        "Modrá": ["modr", "blue", "navy", "jeans", "denim", "tyrkys", "turquoise", "petrol", "niebiesk", "granat"],
        "Zelená": ["zelen", "green", "olive", "oliv", "khaki", "mint", "zielon"],
        "Červená": ["červen", "cerven", "red$", "czerwon"],
        "Vínová": ["vínov", "vinov", "bordo", "burgund", "wine"],
        "Růžová": ["růžov", "ruzov", "pink", "fuchsi", "salmon", "blossom", "róż", "roz$", "lososov"],
        "Fialová": ["fialov", "violet", "purple", "lavand", "levand", "lila", "fiolet"],
        "Žlutá": ["žlut", "zlut", "yellow", "mustard", "hořčic", "żółt"],
        "Oranžová": ["oranž", "oranz", "orange"],
        "Zlatá": ["zlat", "gold"],
        "Stříbrná": ["stříbr", "stribr", "silver"],
        "Barevná": ["barevn", "multicolor", "rainbow", "duhov"],
    }
)

PARAM_TYPES = {
    "Zimní obuv": "Zimní boty",
    "Zimní boty": "Zimní boty",
    "Sněhule": "Sněhule",
    "Celoroční obuv": "Celoroční boty",
    "Celoroční boty": "Celoroční boty",
    "Kotníková obuv": "Kotníkové boty",
    "Kotníkové boty": "Kotníkové boty",
    "Tenisky": "Tenisky",
    "Obuv pod kotník - tenisky": "Tenisky",
    "Sportovní": "Tenisky",
    "Barefoot plátěnky": "Plátěnky",
    "Sandály": "Sandály",
    "Holínky": "Holínky",
    "Gumáky": "Holínky",
    "Kozačky": "Kozačky",
    "Pohorky": "Pohorky",
    "První botičky": "Capáčky",
    "Capáčky": "Capáčky",
    "Domácí obuv": "Bačkory",
    "Přezůvky a papučky": "Bačkory",
    "Polobotky": "Polobotky",
    "Baleríny": "Baleríny",
}
PARAM_SEASONS = {"Zima": "Zima", "Jaro": "Jaro/podzim", "Podzim": "Jaro/podzim", "Léto": "Léto"}
PARAM_MATERIALS = {
    "Hladká kůže": "Kůže",
    "Kůže": "Kůže",
    "Broušená kůže": "Semiš",
    "Membrána": "Membrána",
    "Textil": "Textil",
    "Syntetika": "Syntetika",
    "Guma": "Guma",
}
PARAM_LINING_MATERIALS = {"Vlna": "Vlna", "Kožíšek": "Vlna"}
PARAM_COLORS = {
    "Černá": "Černá",
    "Bílá": "Bílá",
    "Šedá": "Šedá",
    "Hnědá": "Hnědá",
    "Béžová": "Béžová",
    "Modrá": "Modrá",
    "Tmavě modrá": "Modrá",
    "Světle modrá": "Modrá",
    "Tyrkysová": "Modrá",
    "Zelená": "Zelená",
    "Mint": "Zelená",
    "Červená": "Červená",
    "Vínová": "Vínová",
    "Růžová": "Růžová",
    "Fuchsiová": "Růžová",
    "Fialová": "Fialová",
    "Žlutá": "Žlutá",
    "Oranžová": "Oranžová",
    "Zlatá": "Zlatá",
    "Stříbrná": "Stříbrná",
    "Barevný": "Barevná",
}


def _unique(values) -> list[str]:
    return list(dict.fromkeys(values))


def _sorted(values, vocabulary: list[str]) -> list[str]:
    return sorted(set(values), key=vocabulary.index)


@dataclass(frozen=True)
class Classification:
    types: list[str] = field(default_factory=list)
    seasons: list[str] = field(default_factory=list)
    materials: list[str] = field(default_factory=list)
    colors: list[str] = field(default_factory=list)

    def __or__(self, other: Self) -> Self:
        """Union preserving the order of first appearance."""
        return Classification(
            types=_unique(self.types + other.types),
            seasons=_unique(self.seasons + other.seasons),
            materials=_unique(self.materials + other.materials),
            colors=_unique(self.colors + other.colors),
        )

    def with_derived_seasons(self) -> Self:
        derived = [SEASONS_BY_TYPE[t] for t in self.types if t in SEASONS_BY_TYPE]
        return Classification(self.types, _sorted(self.seasons + derived, SEASONS), self.materials, self.colors)


def _match(text: str, patterns: dict[str, re.Pattern]) -> list[str]:
    return [label for label, pattern in patterns.items() if pattern.search(text)]


def classify_text(text: str) -> Classification:
    return Classification(
        types=_match(text, TYPE_KEYWORDS),
        seasons=_match(text, SEASON_KEYWORDS),
        materials=_match(text, MATERIAL_KEYWORDS),
        colors=_match(text, COLOR_KEYWORDS),
    ).with_derived_seasons()


def classify_params(params: dict[str, list[str]]) -> Classification:
    def mapped(name: str, mapping: dict[str, str], vocabulary: list[str]) -> list[str]:
        return _sorted((mapping[v] for v in params.get(name, []) if v in mapping), vocabulary)

    return Classification(
        types=_unique(PARAM_TYPES[v] for v in params.get("Kategorie", []) if v in PARAM_TYPES),
        seasons=mapped("Sezóna", PARAM_SEASONS, SEASONS),
        materials=_sorted(
            mapped("Materiál svršku", PARAM_MATERIALS, MATERIALS)
            + mapped("Materiál podšívky", PARAM_LINING_MATERIALS, MATERIALS),
            MATERIALS,
        ),
        colors=mapped("Barva", PARAM_COLORS, COLORS),
    )


def parse_size(text: str) -> float | None:
    text = text.strip().replace(",", ".")
    if re.fullmatch(r"\d+(\.\d+)?", text):
        return float(text)
    return None


def is_kids_size(text: str, max_size: float) -> bool:
    size = parse_size(text)
    return size is not None and size <= max_size
