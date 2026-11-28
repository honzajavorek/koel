import argparse
import json
import logging
from pathlib import Path

from koel import bosonozka, vinted
from koel.dataset import build_dataset
from koel.http import Fetcher


def main() -> None:
    parser = argparse.ArgumentParser(description="Download Koel kids shoes from all sources into a single JSON file.")
    parser.add_argument("-o", "--output", type=Path, default=Path("build/shoes.json"))
    parser.add_argument("--cache", type=Path, help="cache downloaded pages in this directory (for development)")
    parser.add_argument("--source", choices=["bosonozka", "vinted"], action="append", help="limit to a source")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    fetcher = Fetcher(delays={"www.bosonozka.cz": 0.25, "www.vinted.cz": 2.0}, cache_dir=args.cache)

    scrapers = {
        "bosonozka": lambda: bosonozka.scrape(fetcher.get),
        "vinted": lambda: vinted.scrape(fetcher.get),
    }
    if args.source:
        scrapers = {name: scrapers[name] for name in args.source}

    data = build_dataset(scrapers)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    logging.info("%d products written to %s", len(data["products"]), args.output)

    if not any(s["ok"] for s in data["sources"].values()):
        raise SystemExit("All sources failed")
