# Vend market digest

Generated 2026-12-19 15:36 UTC. Data up to **2026-12-18**.
Read `CATALOG.md` for what each series means and `manual/events.csv` before trusting a jump.

## Series with no value today

None. Every daily series that reported in the last 30 days reported today.

## Listings stock (daily series)

7-day average against the previous 7 days, and against the same window 4 weeks
earlier. Event-excluded values are left out. † = latest value was blanked by the
outlier filter (raw shown). ⚠️ = latest value older than a day.

| site | vertical | segment | latest | date | 7d vs prior 7d | vs 4 weeks ago |
|---|---|---|---:|---|---:|---:|
| bilbasen.dk | mobility_cars | dealer | 53 804 | 2026-12-18 | +1.5% | +7.1% |
| bilbasen.dk | mobility_cars | private | 3 370 | 2026-12-18 | -6.0% | -18.7% |
| bilhandel.dk | mobility_cars | dealer | 29 268 | 2026-12-18 | +2.0% | +5.4% |
| bilhandel.dk | mobility_cars | private | 313 | 2026-12-18 | -0.8% | -85.1% |
| biltorvet.dk | mobility_cars | dealer | 44 631 | 2026-10-20 ⚠️ |  |  |
| biltorvet.dk | mobility_cars | private | 2 284 | 2026-10-20 ⚠️ |  |  |
| blocket.se | mobility_cars | dealer | 140 539 | 2026-12-18 | +1.2% | +5.5% |
| blocket.se | mobility_cars | private | 22 373 | 2026-12-18 | -4.2% | -12.2% |
| blocket.se | mobility_other | dealer | 65 381 | 2026-12-18 | +0.3% | +1.4% |
| blocket.se | mobility_other | private | 7 522 | 2026-12-18 | -8.6% | -31.4% |
| etuovi.com | real_estate_homes | - | 47 627 | 2026-12-18 | -1.3% | -5.3% |
| finn.no | jobs_listings | - | 14 900 | 2026-12-18 | +6.1% | -1.7% |
| finn.no | jobs_positions | - | 31 346 | 2026-12-18 | +6.6% | +1.2% |
| finn.no | mobility_cars | dealer | 64 892 | 2026-12-18 | +2.2% | +8.8% |
| finn.no | mobility_cars | private | 14 308 | 2026-12-18 | -7.5% | -19.6% |
| finn.no | mobility_other | dealer | 29 939 | 2026-12-18 | +0.2% | -0.1% |
| finn.no | mobility_other | private | 4 741 | 2026-12-18 | -8.7% | -28.9% |
| finn.no | real_estate_homes | - | 15 595 | 2026-12-18 | -8.9% | -22.1% |
| finn.no | real_estate_homes_new | - | 17 106 | 2026-12-18 | -0.4% | -0.6% |
| finn.no | real_estate_other | - | 24 829 | 2026-12-18 | -1.6% | -4.3% |
| hemnet.se | real_estate_homes | - | 41 229 | 2026-10-25 ⚠️ |  |  |
| hemnet.se | real_estate_homes_incl_upcoming | - | 62 054 | 2026-12-18 | -2.7% |  |
| hemnet.se | real_estate_homes_upcoming | - | 5 723 | 2026-10-05 ⚠️ |  |  |
| hjem.no | real_estate_homes | - | 6 279 | 2026-12-18 | -7.0% | -19.5% |
| oikotie.fi | real_estate_homes | - | 43 554 | 2026-12-18 | -1.7% | -5.3% |
| tradera.com | mobility_cars | dealer | 57 621 | 2026-12-18 | +1.4% | +6.0% |
| tradera.com | mobility_cars | private | 3 204 | 2026-12-18 | -1.1% | -2.2% |
| wayke.se | mobility_cars | dealer | 53 039 | 2026-10-08 ⚠️ |  |  |

## Package mix

Shares in %. Car packages are a 10% sample of dealer listings; finn homes is a
full crawl of used homes.

| site | vertical | latest week | mix now | mix 4 runs earlier |
|---|---|---|---|---|
| blocket.se | mobility_cars | 2026-12-07 | basis 68.6 / pluss 3.0 / premium 28.4 | basis 69.5 / pluss 0.6 / premium 29.9 |
| finn.no | mobility_cars | 2026-12-07 | basis 33.7 / pluss 24.7 / premium 41.6 | basis 34.3 / pluss 24.7 / premium 41.0 |
| finn.no | real_estate_homes | 2026-12-13 | large 63.6 / medium 32.5 / small 4.0 | large 63.7 / medium 33.1 / small 3.2 |

## Danish dealer market (bilinfo, weekly)

Cars per week. Implied sold = last week's stock x 7 / adjusted days to sell;
implied added = change in stock + sold. Adjusted days put the history on one
basis across bilinfo's 2026-06-08 definition change (E17), as the bilinfo
workbook does. Days are whole numbers, so one day moves sold by ~2%.
* = a week with no report, interpolated.

| week | stock | adj. days to sell | implied sold | implied added |
|---|---:|---:|---:|---:|
| 2026-11-02 | 51 700 | 57 | 6 349 | 6 349 |
| 2026-11-09 | 51 700 | 57 | 6 349 | 6 349 |
| 2026-11-16 | 52 000 | 57 | 6 349 | 6 649 |
| 2026-11-23 | 52 400 | 57 | 6 386 | 6 786 |
| 2026-11-30 | 52 900 | 58 | 6 324 | 6 824 |
| 2026-12-07 | 53 400 | 58 | 6 384 | 6 884 |

## Price changes, last 30 days

| date | site | what | field | old | new | change |
|---|---|---|---|---:|---:|---:|
| 2026-12-08 | blocket.se | bil · bilannonser · Premium · Fler än 100 000 | price_from_nok | 287.37 | 278.37 | -3.13% |

## Price-related news, last 30 days

- 2026-12-07 · www.blocket.se · [Den 1 februari 2027 får annonspaketen Bas, Plus och Premium nya priser. Läs mer och räkna ut priser för 2027 här .](https://www.blocket.se/for-foretag/fordon/priser#notice-dc7b2660b14f)

## Data events touching the last 30 days

- **E12** 2026-09-02→ongoing · leboncoin.fr mobility_cars · info: DataDome blocks the scraper and robots.txt disallows the path. Only two manual observations exist; the series is not tracked.
- **E19** 2026-11-09→2026-11-18 · * * · info: vend-market-data build failed on all 10 scheduled runs 2026-11-09 to 11-18: package_table() raised on a blank package_share value from finn-mobility-packages week 2026-11-09 (finn 0/0/0 after finn refused every ad fetch with 403). facts/ and digest/ stayed at data up to 2026-11-07. Fixed 2026-11-19 (7b65649); rebuilt to data up to 2026-11-18 after the upstream zero rows were deleted.
- **E22** 2026-12-14→2026-12-14 · google_trends mobility_cars · info: blocket bil vs tradera bil pair added; Trends history rescaled for all pairs. Car-specific searches in one Trends compare request (SE), beside the blocket vs tradera brand pair, which is a separate request: the two pairs compare nothing with each other. Low volume: tradera bil reads 0 in 243 of 262 weeks. Every run re-fetches all pairs and Google rescales history each time, so the existing pairs shifted slightly (fetch 1b95be1b95cf).
- **E23** 2026-10-08→ongoing · wayke.se mobility_cars · info: wayke.se series ENDS 2026-10-07. From 2026-10-08 Cloudflare answers every request (robots.txt included) with a challenge, HTTP 403, from the runner and from Cloud Run. Retired 2026-12-19 (in DISABLED in vend-scraper-v2 main.py); no escalation past a fresh session is licensed. Tradera's dealer car feed is sourced from Wayke (~93% of it), so tradera.com mobility_cars dealer is the nearest live read.
- **E24** 2026-10-20→ongoing · biltorvet.dk mobility_cars · info: biltorvet.dk dealer and private series END 2026-10-19 (NULL 2026-10-20 to 2026-12-18: a parse bug, on saved-search URLs robots.txt disallows). From 2026-12-19 one series, segment 'total': cars + vans for all sellers, from the search pages robots.txt allows. It equals the old dealer + private added together (checked to the unit 2026-12-19: 46,428 cars + 6,539 vans = 52,967); private was ~4%. For a continuous series sum the old two and append 'total'.
- **E25** 2026-11-25→ongoing · bilhandel.dk mobility_cars · info: bilhandel.dk private stock fell 2,100 -> 325 overnight on 2026-11-25 and has held at 310-330 since, while dealer stock moved normally. A step that size on one night is a change in what the site counts under 'privat-saelger' (or a purge), not the market: do not read it as a trend, and do not compare across the date. Cause not verified on the site.
- **E27** 2026-12-20→ongoing · * mobility_cars · break: Dealer car package sample changed on both sites from the first run after 2026-12-19: the NEWEST 20% of each price bucket (about one week of new dealer listings) instead of a random 10% of the stock. Sampled counts double again, and shares are NOT comparable across the change: before it they describe the stock, after it the week's new ads. sample_method in the source file marks each week (random / newest).
- **E28** 2026-11-08→ongoing · tradera.com mobility_cars · info: Tradera vs Blocket private car census ended: last run 2026-11-02. From 2026-11-22 Tradera timed out the plain client on page 1 every Sunday. Probed 2026-12-19: a headless browser still gets the page, but Tradera's robots.txt now disallows every URL with sellerType= for all agents, so the census was retired instead of moved to a browser.
- **E29** 2026-11-22→2026-11-28 · hemnet.se real_estate_homes_incl_upcoming · info: hemnet.se counts missing seven nights, 2026-11-22 to 11-28. Cause not probed; hemnet's Cloudflare challenge is the usual one. Estimated in facts/listings_estimates.csv.
