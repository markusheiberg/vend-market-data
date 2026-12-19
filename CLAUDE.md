# vend-market-data — context for Claude Code

Consolidation layer over four scraper repos. No site scraping, no GCP: the nightly
workflow clones the source repos (secret `SOURCES_TOKEN`), runs `build.py`, and
commits `facts/`, `reference/` and `digest/`. Read `CATALOG.md` for the schema.

- **Never edit `facts/`, `reference/` or `digest/` by hand.** They are rebuilt.
- **Everything typed in by hand lives in `manual/`**, and nothing else does:
  `events.csv` (outages, glitches, methodology breaks; an `exclude` row tags matching
  facts as `exclude:E##` on the next build; add rows when a source repo documents a
  new one), `reported_kpis.csv` (each quarter's reported ARPA and volumes, with
  source), `external.csv` (a month a press-release parser missed, and the
  time-to-sell history 2024-12 to 2026-09), `announced.csv` (an announced price
  increase that is on no price page; remove the row once the price monitor reads the
  new list) and `health_ack.csv` (series known to be dead, so the weekly health
  check stops reporting them).
- Upstream numbers are never altered. Fix data problems in the source repo; record
  them here.
- A missing source file is a warning in the digest, not a failure, so one source
  repo breaking does not stop the others refreshing.
- **`fetch_external.py` is the one thing here that goes to the network**: official
  statistics APIs (OFV, Statistics Denmark, Statistics Sweden, NAV) and four
  monthly press releases (OFV used cars, Vroom on Mynewsdesk, Eiendom Norge and
  FINN jobs on NTB Kommunikasjon) into `facts/external.csv`. A press-release
  parser must fail when its sentence is missing, never guess. Do not read
  eiendomnorge.no itself: its terms and robots.txt say no. `external/seed/` is the old Excel
  tracker's history; do not edit it.
- **`fetch_pre_silent.py` is the other script that goes to the network**: Vend's
  own release list on vend.com (robots.txt allows everything) and, for a letter not
  yet stored, its page or its PDF on NTB Kommunikasjon, into `facts/pre_silent.csv`.
  One list request a night; a letter is read once. The numbers are the first two
  months of a quarter as Vend reported them, kept for reference. The parser raises
  when the overview heading or a section is missing. Definitions change between
  letters; the `note` column carries each figure's footnote.
- **Estimates never go into `facts/listings.csv`.** `gap_estimates.py` writes best
  guesses for the gaps in `manual/gap_estimates.csv` to `facts/listings_estimates.csv`,
  flagged `estimate:<event id>`. `Market_data.xlsx` reads it for its volume sums
  (Volume calibration, Pre-silent volumes) through `volume_model.with_estimates`, which
  fills only days with no clean scraped value; the stock and position sheets stay as scraped. In BigQuery the same rows
  are `market_scraper.market_counts_estimates`, loaded by vend-scraper-v2's
  `ops.yml` → `load-estimates`; never `market_counts`.
- **A gap is proposed before it is filled.** `gap_estimates.py` lists every run of 5 or
  more missing days with clean data on both sides and no row in `manual/gap_estimates.csv`,
  with the fill it would write, in `digest/gap_proposals.md`; the weekly health issue
  carries the same list. Only the user decides: a row with `decision` = `estimate`
  fills it, `leave` keeps the hole and ends the proposal. Do not add either row unasked.
- `build_market_data.py` builds `Market_data.xlsx`, the analyst workbook, by
  running vend-scraper-v2's workbook builders and adding sheets. A layout change
  to the scraper sheets belongs in vend-scraper-v2, not here. It holds volumes only.
- `build_price_data.py` builds `Price_data.xlsx`: reported ARPA, announced and
  current price lists, recorded price changes, and the package mix for cars and
  homes. Anything about price or mix goes there, not in `Market_data.xlsx`.
  `price_model.py` holds the list-price ARPA arithmetic (pure functions, tested). The
  estimate is list price x mix and nothing else: do not fold assumed discounts or
  upsell into it, since the gap to reported ARPA is the thing being read.
- Inputs read straight from the source checkouts by the workbook builders, each a
  clean skip when missing: finn-bolig `geo_zone_new_history.csv` (new listings by
  zone and band; with `package_mix_new.csv` also the first-seen homes count on
  Volume calibration and Pre-silent volumes), finn-mobility `dealer_sizes.csv` (each dealer's volume tier from its last-twelve-months average, one car
  ARPA number), vend-scraper-v2 `finn_job_facets.csv` (jobs mix) and google-traffic
  `google_trends_monthly.csv` (Search interest). `manual/job_categories.csv` maps a
  finn occupation to a job price category: only roles finn names as typical; a row
  added there is an assumption and says so in `basis`.
- Tests: `python -m unittest discover -s tests` (stdlib, offline). To build
  locally, symlink the four checkouts into `sources/` and run `python build.py`.
- Commits to `main` happen only from the workflow on `main`; a branch run prints
  the diff instead.
