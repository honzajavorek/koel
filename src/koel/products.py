"""Grouping the shop's colors of the same shoe model into a single product.

Bosonožka titles follow a fixed pattern, e.g. "Barefoot dětské tenisky Koel - Danny II Napa Taupe béžové",
so the model is the first word after the brand. Vinted listings are never paired: their titles and photos
don't tell look-alike models apart reliably, so each listing is a product of its own.
"""

import re
from dataclasses import dataclass

from koel.models import Shoe

NOT_MODELS = {"blue", "yellow", "white", "flowers", "blossom", "solid", "neopren"}
"""First words of shop titles which describe a color or material, e.g. wellies called just "Koel - Yellow"."""

_SHOP_MODEL = re.compile(r"\bkoel(?:4kids)?\s+-\s+([^\W\d_]+)", re.IGNORECASE)


def bosonozka_model(title: str) -> str | None:
    match = _SHOP_MODEL.search(title)
    if not match or match.group(1).lower() in NOT_MODELS:
        return None
    return match.group(1).capitalize()


@dataclass
class Product:
    id: str
    name: str | None
    offers: list[Shoe]

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "offers": [offer.to_dict() for offer in self.offers]}


def _min_price(shoe: Shoe) -> int:
    return min(v.price for v in shoe.variants)


def group_products(shoes: list[Shoe]) -> list[Product]:
    """Group the shop's offers by model, keeping the order of first appearance. Vinted listings stay single."""
    products: list[Product] = []
    by_model: dict[str, Product] = {}
    for shoe in shoes:
        model = bosonozka_model(shoe.title) if shoe.source == "bosonozka" else None
        if model is None:
            products.append(Product(id=shoe.id, name=None, offers=[shoe]))
            continue
        if model not in by_model:
            by_model[model] = Product(id=f"model:{model.lower()}", name=model, offers=[])
            products.append(by_model[model])
        by_model[model].offers.append(shoe)

    for product in products:
        product.offers.sort(key=lambda s: (_min_price(s), s.id))
    return products
