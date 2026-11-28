# koel 👟

A minimal personal app which helps tired parents to choose shoes for their kid more quickly.

The app lists:

- all KOEL shoes from bosonozka.cz which are for kids - [non-ideal example of start URL](https://www.bosonozka.cz/koel4kids/)
- all KOEL shoes from vinted.cz which are for kids - [non-ideal example of start URL](https://www.vinted.cz/catalog?search_text=koel&catalog[]=1193&page=1&time=1795866490)

Koel and Koel4Kids should be treated the same, filtered to "for kids" by sizes, not by brand.

It classifies both sources so that they can be shown on a single page as a single product listing, including images. Second hand items are visibly marked as second hand.

Filters:

- size
- type (holínky, sněhule, tenisky…)
- season (zima…)
- material
- color

Sort by:

- price

Development:

- modern uv-managed project running on the latest stable Python
- every night GitHub Action runs a Python script which downloads latest info about shoes and publishes a single HTML file to GitHub Pages
- npm-managed vanilla JavaScript frontend, pure modern vanilla CSS
- target platform of the frontend is iOS Safari commonly used in 2026
- mobile-first layout, can extend to desktop size for better overview, but phone usability and accessibility is a priority
- red-green TDD, each corner case in scrapers must be covered by real-world HTML fixture saved alongside tests

## How it works

```
src/koel/            Python scrapers (uv project)
  bosonozka.py       Shoptet e-shop: brand listing → detail pages (per-size price, stock, inner length and width, parameters)
  vinted.py          catalog pages (results embedded in Next.js data), one search per kids' shoe category group and per color
  products.py        groups the shop's colors of one model into a product
  classify.py        shared vocabulary of types, seasons, materials and colors for both sources
  dataset.py         merges sources into one JSON; a failing source is reported on the page, not fatal
tests/               pytest, with real-world HTML fixtures in tests/fixtures/
frontend/            vanilla JS + CSS, bundled by esbuild into a single dist/index.html with the data inlined
.github/workflows/   nightly scrape, build and deploy to GitHub Pages
```

- "For kids" means EU size ≤ 35 (`KIDS_MAX_SIZE` in `src/koel/models.py`). Bosonožka products keep only kids sizes that are in stock, each with the real inner length and width the shop measured.
- Vinted caps every search at 960 results, so searches go by category group and are split by price range when capped.
- Vinted prices include the buyer protection fee (without shipping), Bosonožka prices are per size.
- The shop's colors of one model are grouped into a single product. Bosonožka titles name the model right after the brand ("Koel - Danny II Napa…"). Vinted listings are never paired with shop models or with each other: neither their titles nor their photos tell the look-alike Koel models apart reliably.
- Type, season and material of Vinted items are derived from the Vinted category and the listing title, so they are best effort. Colors come from Vinted's own color filter.

## Running locally

Requires [uv](https://docs.astral.sh/uv/) and Node.js.

```sh
uv run pytest                     # scraper tests
npm install && npm test           # frontend tests

uv run koel --cache .cache        # download shoes into build/shoes.json (takes ~5 min, --cache makes reruns instant)
npm run dev                       # build dist/index.html and serve it at http://localhost:8000
```

To publish, enable GitHub Pages with source "GitHub Actions" in the repository settings. The workflow runs every night, on push to `main`, and manually.
