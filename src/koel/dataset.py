import logging
from collections.abc import Callable
from datetime import UTC, datetime

from koel.classify import COLORS, MATERIALS, SEASONS, TYPES
from koel.models import Shoe
from koel.products import group_products

logger = logging.getLogger(__name__)


def build_dataset(scrapers: dict[str, Callable[[], list[Shoe]]], now: datetime | None = None) -> dict:
    """Run all scrapers. A failing source is reported, not fatal, so the page still shows the others."""
    items: list[Shoe] = []
    sources = {}
    for name, scrape in scrapers.items():
        try:
            shoes = scrape()
        except Exception as exc:
            logger.exception("%s failed", name)
            sources[name] = {"ok": False, "count": 0, "error": f"{type(exc).__name__}: {exc}"}
        else:
            items += shoes
            sources[name] = {"ok": True, "count": len(shoes)}
    items.sort(key=lambda s: (min(v.price for v in s.variants), s.id))
    products = group_products(items)  # keeps the order of the cheapest offer of each product
    return {
        "generated_at": (now or datetime.now(UTC)).isoformat(timespec="seconds"),
        "sources": sources,
        "vocabulary": {"types": TYPES, "seasons": SEASONS, "materials": MATERIALS, "colors": COLORS},
        "products": [p.to_dict() for p in products],
    }
