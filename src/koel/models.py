from dataclasses import asdict, dataclass, field

KIDS_MAX_SIZE = 35
"""Largest EU size considered a kids size. Koel and Koel4Kids are filtered by size, not by brand."""


@dataclass(frozen=True)
class Variant:
    size: str
    price: int
    length_mm: int | None = None
    """Real inner length, measured by the shop."""
    width_mm: int | None = None
    """Real inner width, measured by the shop."""


@dataclass
class Shoe:
    id: str
    source: str
    title: str
    url: str
    image: str
    second_hand: bool
    variants: list[Variant]
    condition: str | None = None
    types: list[str] = field(default_factory=list)
    seasons: list[str] = field(default_factory=list)
    materials: list[str] = field(default_factory=list)
    colors: list[str] = field(default_factory=list)
    image_large: str | None = None
    """The same photo in a size for the photo viewer, the image is a small thumbnail."""

    def to_dict(self) -> dict:
        data = asdict(self)
        for variant in data["variants"]:
            for key in ("length_mm", "width_mm"):
                if variant[key] is None:
                    del variant[key]
        for key in ("condition", "image_large"):
            if data[key] is None:
                del data[key]
        return data
