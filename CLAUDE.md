# vend-market-data — context for Claude Code

Consolidation layer over four scraper repos. No site scraping, no GCP: the nightly
workflow clones the source repos (secret `SOURCES_TOKEN`), runs `build.py`, and
commits `facts/`, `reference/` and `digest/`. Read `CATALOG.md` for the schema.

- **Never edit `facts/`, `reference/` or `digest/` by hand.** They are rebuilt.
- **`events.csv` is hand-maintained** and is where knowledge about data quality
  lives. An `exclude` row tags matching facts as `exclude:E##` on the next build.
  Add rows when a source repo documents a new outage or methodology change.
- Upstream numbers are never altered. Fix data problems in the source repo; record
  them here.
- A missing source file is a warning in the digest, not a failure, so one source
  repo breaking does not stop the others refreshing.
- **`fetch_external.py` is the one thing here that goes to the network**: official
  statistics APIs (OFV, Statistics Denmark, Statistics Sweden, NAV) and four
  monthly press releases (OFV used cars, Vroom on Mynewsdesk, Eiendom Norge and
  FINN jobs on NTB Kommunikasjon) into `facts/external.csv`. A press-release
  parser must fail when its sentence is missing, never guess. Do not read
  eiendomnorge.no itself: its terms and robots.txt say no. `external/manual.csv`
  is the fallback for a month a parser missed; it also holds the time-to-sell history
  (2024-12 to 2026-09) read from the archived releases. `external/seed/` is the old Excel
  tracker's history; do not edit it.
- `build_market_data.py` builds `Market_data.xlsx`, the analyst workbook, by
  running vend-scraper-v2's workbook builders and adding sheets. A layout change
  to the scraper sheets belongs in vend-scraper-v2, not here. It holds volumes only.
- `build_price_data.py` builds `Price_data.xlsx`: reported ARPA, announced and
  current price lists, recorded price changes, and the package mix for cars and
  homes. Anything about price or mix goes there, not in `Market_data.xlsx`.
  `price_model.py` holds the list-price ARPA arithmetic (pure functions, tested). The
  estimate is list price x mix and nothing else: do not fold assumed discounts or
  upsell into it, since the gap to reported ARPA is the thing being read.
  `announced_manual.csv` (hand-maintained) holds announced increases that are on no
  price page, e.g. finn jobs 2027 from a customer newsletter; remove a row once the
  price monitor reads the new list itself.
  `reference/reported_kpis.csv` is the one hand-maintained file under `reference/`:
  add each quarter's ARPA rows from the report, with source.
- Tests: `python -m unittest discover -s tests` (stdlib, offline). To build
  locally, symlink the four checkouts into `sources/` and run `python build.py`.
- Commits to `main` happen only from the workflow on `main`; a branch run prints
  the diff instead.
