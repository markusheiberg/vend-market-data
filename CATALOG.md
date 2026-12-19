# Vend market data: catalog

This repo is the one place to read everything the Vend scrapers collect. It is
rebuilt every morning from four source repos and contains no scraping code of its
own. **Read `digest/latest.md` first, then `manual/events.csv` before trusting any jump.**

| file | grain | what |
|---|---|---|
| `digest/latest.md` | snapshot | what moved, what broke, price changes and news, last 30 days |
| `manual/events.csv` | one row per known event | outages, glitches, methodology breaks, fixed bugs. Hand-maintained |
| `facts/listings.csv` | one row per series × date × metric | every count series, in one long table |
| `facts/listings_weekly.csv` | one row per series × ISO week × metric | the same at a weekly grain, ~40k tokens: **the file a Claude project holds**. Daily series = mean of clean days (stock needs 2, new listings 4, as the BigQuery `weekly_avg` view); weekly series pass through; dates are Mondays; `valid_days` says how many days fed the mean. `quality_flag` as in `listings.csv`: blank on every daily mean (built from clean days only), kept on weekly series, so `exclude:E##` glitch weeks and `interpolated` bilinfo weeks are marked here too |
| `facts/prices.csv` | one row per price-row state | price lists over time: `new`, `changed`, `removed` |
| `facts/price_changes.csv` | one row per changed price field | old, new, % change |
| `facts/private_cars_se.csv` | one row per weekly census × site × metric × band | Tradera vs Blocket private cars: price and days-since-published distributions, full history |
| `facts/news.csv` | one row per article | B2B blog posts from finn and blocket |
| `facts/external.csv` | one row per series × country × month | official market statistics: new car registrations and used car sales (NO, SE, DK), homes listed and sold (NO), NAV new vacancies. Written by `fetch_external.py`, not `build.py`; see below |
| `facts/pre_silent.csv` | one row per quarter × vertical × metric × segment | Vend's pre-silent newsletters: new approved ads (thousands) and recommerce GMV for the first two months of each quarter, with reported y/y, footnote, publish date and link. Written by `fetch_pre_silent.py`. From Q2 2025 |
| `facts/listings_estimates.csv` | as `facts/listings.csv` | **Estimates, not measurements.** Best-guess daily values for the gaps listed in `manual/gap_estimates.csv`, every row flagged `estimate:<event id>` with the method in `source`. Stock is a straight line across the gap; new listings are anchored on an outside monthly series where one exists, else the weekday mean of the days around the gap. Written by `gap_estimates.py`. Not in `facts/listings.csv`. `Market_data.xlsx` reads it for the volume sums on Volume calibration and Pre-silent volumes, and says so on those sheets |
| `manual/` | hand-kept | `events.csv`, `reported_kpis.csv` (reported ARPA and volumes), `external.csv`, `announced.csv`, `health_ack.csv`. The only files typed in by hand |
| `health_check.py` | weekly | lists every series that has stopped arriving; `.github/workflows/health.yml` runs it on Mondays and opens a GitHub issue when anything is listed |
| `reference/price_list_latest.csv` | one row per price | every tracked price list today |
| `reference/finn_homes_package_prices.csv` | year × zone × package × band | what finn charges for a home listing (typed in, validated) |
| `reference/finn_homes_geo_zone_latest.csv` | zone × price band | latest finn used-home listings by geo zone and price band |

## `facts/listings.csv`

| column | meaning |
|---|---|
| `date` | ISO date. Daily series: the scrape date (Oslo). Weekly series: the **Monday** of the ISO week |
| `grain` | `daily`, `weekly` or `point` (one-off manual observation) |
| `country`, `site` | `NO`/`SE`/`DK`/`FI`/`FR` and the domain, e.g. `finn.no` |
| `vertical` | `mobility_cars`, `mobility_other`, `real_estate_homes`, `real_estate_homes_new`, `real_estate_homes_upcoming`, `real_estate_other`, `jobs_positions`, `jobs_listings` |
| `segment` | `dealer`, `private`, or blank (no seller split) |
| `package` | package name for package metrics, else blank |
| `metric` | see below |
| `value` | the number |
| `unit` | `listings`, `pct`, `sampled_listings`, `fraction`, `visitors`, `days`, `cars_per_week` |
| `is_sample` | `1` when the value comes from a sample and is not a market total |
| `quality_flag` | blank = clean. `interpolated` = no report that week, filled on a straight line (bilinfo only; fine for trends). `outlier` = upstream filter blanked it, raw value kept. `manual` = typed in. `exclude:E##` = covered by an exclude event |
| `source` | source repo and file |

Metrics:

| metric | sites | meaning |
|---|---|---|
| `listings` | all daily sites | live listing stock |
| `new_listings` | finn.no, blocket.se, hemnet.se (for-sale only), oikotie.fi, etuovi.com | listings published that day |
| `package_share` | finn.no, blocket.se cars (dealer); finn.no used homes | % of listings on each package |
| `package_sample_count` | finn.no, blocket.se cars (dealer) | sampled listings per package. **A sample, not a market count** |
| `package_count` | finn.no used homes | listings per package, full crawl |
| `sample_fraction` | finn.no, blocket.se cars (dealer) | share of listings the car package scrape classified that week: 0.05 until 2026-07-20, 0.10 since. Compare `package_sample_count` only between weeks with the same value |
| `visits`, `supply_cars`, `avg_days_to_sell` | bilinfo.dk | bilinfo's weekly report on the Danish dealer market (Bilbasen), as reported. `supply_cars` is filled across weeks with no report by straight-line interpolation, flagged `interpolated` |
| `adj_days_to_sell` | bilinfo.dk | **use this, not `avg_days_to_sell`.** Days to sell on one basis: before 2026-06-08 bilinfo measured the top 50 models only, so those weeks are reported × 56/41 (rounded to 0.1); from the break it equals reported (E17). Same definition as the bilinfo workbook in vend-scraper-v2, read from it on every build. Interpolated across missing weeks |
| `implied_cars_sold` | bilinfo.dk | estimate, cars per week: last week's `supply_cars` × 7 / this week's `adj_days_to_sell`. Really outflow (cars also leave unsold), so an upper bound on sales |
| `median_price`, `p25_price`, `p75_price` | tradera.com, blocket.se (private cars) | weekly census of every private car listing, SEK |
| `median_days_since_published` | tradera.com, blocket.se (private cars) | median listing age. Tradera: exact publish date. Blocket: an **estimate** from the ad ID sequence, since Blocket shows no publish date |
| `cars_on_both_sites`, `…_pct_of_tradera`, `…_pct_of_blocket` | `tradera.com+blocket.se` (private cars) | private cars listed on both, matched on brand, model, year, mileage, fuel and gearbox, minus the matches expected by chance. A lower bound (a different mileage typed on each site is missed). From 2026-10 |
| `median_days_since_renewed` | blocket.se (private cars) | median time since the ad was published or last renewed (the card time). Below the estimate above by however much renewing goes on |
| `implied_cars_added` | bilinfo.dk | estimate, cars per week: this week's `supply_cars` − last week's + `implied_cars_sold`. Matches the workbook's implied new listings × 7 to the car on every reported week |

## Rules that are easy to get wrong

- **For trends, keep `quality_flag` blank or `interpolated`.** Keep `outlier` rows if a series
  is trending: the upstream filter compares against the all-time mean, so a
  steady seasonal move eventually gets blanked (see E16).
- **finn.no `real_estate_homes` is USED homes only, on purpose.** It is the revenue
  signal. `real_estate_homes_new` is context. Do not add them by default.
- **Tradera dealer cars are syndicated from Wayke** (since May 2026, E18). Never add
  tradera.com dealer to wayke.se: most listings are the same cars. Tradera dealer
  before 2026-05-13 is excluded from trends; the ramp was the feed switching on.
- **Private car listing age is not measured the same way on the two sites.**
  Tradera ads run 60 days and carry their publish date. Blocket's is estimated
  from ad IDs (an ad is no newer than the oldest card time among higher IDs),
  so compare Tradera with `median_days_since_published`, never with
  `median_days_since_renewed`. The census reads every listing, so these are
  market figures, not samples; the stock itself is in the daily `listings`.
- **leboncoin.fr has a `total` segment that overlaps `dealer` + `private`.** Never
  sum segments for that site. It is also only two manual points (E12).
- **Car package counts are a sample** (`is_sample=1`) and doubled on 2026-07-20 when
  the sample went from 5% to 10% (E07). Use `package_share` for trends.
- **Package names differ by vertical.** Cars: premium / pluss / basis. Homes:
  large / medium / small (finn's Stor / Medium / Liten).
- **bilinfo days to sell changed definition on 2026-06-08** (41 → 56 in one week,
  no market change). Use `adj_days_to_sell` for anything spanning June 2026; the
  implied flows already do.
- **bilinfo's implied sold and added are estimates.** Days to sell is reported in
  whole days, so a one-day change moves implied sold by about 2%; read them as a
  trend over several weeks, not week to week.
- **Weekly dates are Mondays.** A run on Sunday 2026-10-04 is dated 2026-09-28.
  finn homes package rows are the exception: they carry the run date.
- **Prices are in the site's own currency** (`currency` column) despite the
  `price_*_nok` column names, and ex. VAT for finn.
- **Price history starts 2026-07-12** (E08). A new year's price list shows as
  `removed` + `new` rows, not changes, because `year` is part of the identity.

## `facts/external.csv`

Columns: `date` (month end), `country`, `series`, `value`, `unit`, `source`,
`source_url`, `method`, `fetched`. Only complete months are stored.

| series | country | source | method |
|---|---|---|---|
| `new_car_registrations` | NO | OFV open export (CC-BY) | api |
| `new_car_registrations` | SE | Statistics Sweden, `PersBilarDrivMedel`, fuels summed | api |
| `new_car_registrations` | DK | Statistics Denmark `BIL51` | api |
| `used_car_sales` | DK | Statistics Denmark `BIL56`, Ejerskift | api |
| `job_vacancies_new` | NO | NAV `STIL020`, row "I alt" | api (current year) |
| `used_car_sales` | NO | OFV statistics page and monthly used-car article (Eierskifter) | api, press release |
| `used_car_sales` | SE | Vroom "Bilmarknaden" release on Mynewsdesk (dealer sales, cars under 10 years) | api, press release |
| `homes_listed`, `homes_sold` | NO | Eiendom Norge's monthly release on NTB Kommunikasjon | api, press release |
| `homes_days_to_sell` | NO | the same release: national average days to sell a home. From 2024-12; the months before the fetcher existed are in `manual/external.csv`, read from the archived releases | api, press release, manual |
| `finn_job_positions_yoy` | NO | FINN jobs monthly release on NTB Kommunikasjon (fraction, not %) | api, press release |

`method` says where a value came from: `seed` (the old Excel tracker, in
`external/seed/monthly_history.csv`), `manual` (`manual/external.csv`) or `api`.
Later wins: seed, then the file as it stands, then manual, then api. So an API
value replaces the tracker's, and official revisions flow in.

**Press-release series.** Four series exist only as one sentence in a monthly
release. Each parser looks for the exact sentence the publisher has used and
fails loudly when it is missing, so a reworded release shows as a warning and a
`STALE` flag, never as a wrong number. Then add the month by hand in
`manual/external.csv` and fix the pattern. Each run reads only the newest
release, so a month is picked up when the job runs within a month or so of
publication (OFV about 100 days, Vroom about seven months).

Eiendom Norge's own site is not read: its terms require consent to compile its
statistics and its robots.txt disallows automated agents. The press release on
NTB is what it distributes for quoting; the rows carry it as their source.

OFV's used car count includes technical ownership transfers (about 20,000 to
DNB Finans in February 2026). The tracker's February 2026 seed value was
adjusted for them; fetched months are as published.

The fetch prints `STALE` for a series whose latest month is more than 75 days
old. That is the reminder to type in a manual month.

`external/seed/stock_history.csv` is finn.no and blocket.se live stock since
2014 from the old tracker. History only; it feeds the `Stock history` sheet.

## `Market_data.xlsx`

`build_market_data.py` builds the analyst workbook and `build.yml` publishes it
to the `workbook-latest` release each morning. It runs vend-scraper-v2's two
workbook builders, uses the daily workbook as the base and adds the bilinfo
sheets, `Google Trends`, `Cars market`, `Homes market`, `Jobs market`,
`Relative position` (share of live listings against the main competitor per
market, plus the finn x hjem and tradera x blocket overlaps), `Volume calibration`
(scraped new listings per quarter against reported volumes), `Stock history`,
`Splice check` (old tracker against scraper in the months both exist) and
`external_data`. Volumes only. The arithmetic is in `volume_model.py`.

## `Price_data.xlsx`

`build_price_data.py` builds the price workbook, published the same way. Prices,
mix and ARPA, kept apart from the volumes:

| sheet | from |
|---|---|
| `Estimated ARPA` | `price_model.py`: published list price at the measured package mix, against reported ARPA. The gap is upsell net of discounts. Homes are priced cell by cell (zone x price band x package); cars are shown per dealer volume tier; jobs and Denmark have no mix, only the list range. Second block: blended list price growth into next year from the announced lists, weighted by the latest mix; an increase announced only outside the price pages is typed into `manual/announced.csv` |
| `Homes mix by geo` | finn-bolig-packages `geo_zone_history.csv`: the zone x price band x package grid per weekly run, with list prices |
| `Reported ARPA` | `manual/reported_kpis.csv`: ARPA / ARPL per quarter, value and y/y |
| `Announced prices` | next year's price list against the current one, row by row with % |
| `Price changes` | `facts/price_changes.csv` |
| `Price list` | `reference/price_list_latest.csv` |
| `Homes package prices` | `reference/finn_homes_package_prices.csv`, year against year |
| `Package mix cars` | finn-mobility-packages `weekly_package_mix.csv` |
| `Package mix homes` | finn-bolig-packages `packages_history.csv` (the stock) |
| `Homes new listings` | finn-bolig-packages `package_mix_new.csv` (new each week) |
| `Price news` | `facts/news.csv`, price-flagged rows |

## `manual/events.csv`

| column | meaning |
|---|---|
| `id` | `E##`, referenced from `quality_flag` |
| `date_from`, `date_to` | inclusive. Blank `date_to` = ongoing |
| `site`, `vertical`, `segment`, `metric` | which rows it covers. `*`, blank or a glob (`jobs_*`) matches all |
| `kind` | `outage`, `glitch`, `methodology`, `new_series`, `fixed`, `blocked`, `filter`, `coverage`, `duplicate` |
| `flag` | `exclude` = values are wrong, tagged in facts. `break` = do not compare across this date. `info` = context |
| `summary`, `source` | what happened, and where it is documented |

Add a row when you find something new. A new `exclude` event is applied to the
facts on the next build.

## Where it comes from

| source repo | cadence | feeds |
|---|---|---|
| `vend-scraper-v2` | daily scrape 23:50 Oslo, exported ~23:00–03:00 UTC | daily listings, bilinfo weekly, leboncoin manual |
| `finn-mobility-packages` | weekly, Sunday night | car package mix; Tradera vs Blocket private car census (from 2026-10) |
| `finn-bolig-packages` | weekly, Sunday night | home package mix, geo grid, finn home prices |
| `vend-price-monitor` | daily 06:00 Oslo, exported 18:30 UTC | price lists, news |

Each source repo's own `data/health.md` and `CLAUDE.md` hold the detail. This
repo copies; it never edits upstream numbers. The only transformations are
reshaping to the long format, choosing the filtered over the raw daily value
(keeping the raw one when the filter blanked it), keeping the later of two
same-day finn homes runs, and tagging `exclude` events.
