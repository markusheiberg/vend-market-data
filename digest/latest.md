# Vend market digest

Generated 2026-12-03 04:56 UTC. Data up to **2026-12-01**.
Read `CATALOG.md` for what each series means and `events.csv` before trusting a jump.

## Series with no value today

None. Every daily series that reported in the last 30 days reported today.

## Series blanked by the outlier filter today

The scrape returned a value but `daily_filtered` nulled it as >3 std dev from
the series' all-time mean. On a trending series that is usually a real move,
not a bad scrape: compare against the days before in `facts/listings.csv`.

- bilhandel.dk · mobility_cars · private · listings

## Listings stock (daily series)

7-day average against the previous 7 days, and against the same window 4 weeks
earlier. Event-excluded values are left out. † = latest value was blanked by the
outlier filter (raw shown). ⚠️ = latest value older than a day.

| site | vertical | segment | latest | date | 7d vs prior 7d | vs 4 weeks ago |
|---|---|---|---:|---|---:|---:|
| bilbasen.dk | mobility_cars | dealer | 50 966 | 2026-12-01 | +1.6% | +5.1% |
| bilbasen.dk | mobility_cars | private | 3 869 | 2026-12-01 | -5.0% | -9.6% |
| bilhandel.dk | mobility_cars | dealer | 27 593 | 2026-12-01 | +2.0% | +4.2% |
| bilhandel.dk | mobility_cars | private | 313 † | 2026-12-01 | -84.7% | -84.7% |
| biltorvet.dk | mobility_cars | dealer | 44 631 | 2026-10-20 ⚠️ |  |  |
| biltorvet.dk | mobility_cars | private | 2 284 | 2026-10-20 ⚠️ |  |  |
| blocket.se | mobility_cars | dealer | 134 823 | 2026-12-01 | +0.9% | +5.8% |
| blocket.se | mobility_cars | private | 24 484 | 2026-12-01 | -3.3% | -6.3% |
| blocket.se | mobility_other | dealer | 64 834 | 2026-12-01 | +0.7% | +2.9% |
| blocket.se | mobility_other | private | 9 483 | 2026-12-01 | -9.5% | -28.7% |
| etuovi.com | real_estate_homes | - | 49 451 | 2026-12-01 | -1.2% | -2.8% |
| finn.no | jobs_listings | - | 12 127 | 2026-12-01 | -3.1% | -4.6% |
| finn.no | jobs_positions | - | 25 378 | 2026-12-01 | -1.3% | -3.9% |
| finn.no | mobility_cars | dealer | 60 580 | 2026-12-01 | +1.7% | +7.9% |
| finn.no | mobility_cars | private | 17 161 | 2026-12-01 | -4.0% | -8.3% |
| finn.no | mobility_other | dealer | 29 394 | 2026-12-01 | -0.5% | +0.9% |
| finn.no | mobility_other | private | 5 857 | 2026-12-01 | -8.4% | -29.3% |
| finn.no | real_estate_homes | - | 19 464 | 2026-12-01 | -4.1% | -10.5% |
| finn.no | real_estate_homes_new | - | 17 350 | 2026-12-01 | +0.6% | +0.2% |
| finn.no | real_estate_other | - | 25 678 | 2026-12-01 | -1.5% | -1.8% |
| hemnet.se | real_estate_homes | - | 41 229 | 2026-10-25 ⚠️ |  |  |
| hemnet.se | real_estate_homes_incl_upcoming | - | 66 051 | 2026-12-01 |  |  |
| hemnet.se | real_estate_homes_upcoming | - | 5 723 | 2026-10-05 ⚠️ |  |  |
| hjem.no | real_estate_homes | - | 7 516 | 2026-12-01 | -4.1% | -10.2% |
| oikotie.fi | real_estate_homes | - | 45 570 | 2026-12-01 | -1.3% | -2.6% |
| tradera.com | mobility_cars | dealer | 55 019 | 2026-12-01 | +1.0% | +7.5% |
| tradera.com | mobility_cars | private | 3 245 | 2026-12-01 | -1.1% | +1.8% |
| wayke.se | mobility_cars | dealer | 53 039 | 2026-10-08 ⚠️ |  |  |

## Package mix

Shares in %. Car packages are a 10% sample of dealer listings; finn homes is a
full crawl of used homes.

| site | vertical | latest week | mix now | mix 4 runs earlier |
|---|---|---|---|---|
| blocket.se | mobility_cars | 2026-11-23 | basis 70.0 / pluss 0.9 / premium 29.1 | basis 67.2 / pluss 1.8 / premium 31.0 |
| finn.no | mobility_cars | 2026-11-23 | basis 35.0 / pluss 23.3 / premium 41.7 | basis 35.2 / pluss 23.9 / premium 40.9 |
| finn.no | real_estate_homes | 2026-11-29 | large 64.0 / medium 32.5 / small 3.6 | large 63.1 / medium 33.9 / small 3.0 |

## Danish dealer market (bilinfo, weekly)

Cars per week. Implied sold = last week's stock x 7 / adjusted days to sell;
implied added = change in stock + sold. Adjusted days put the history on one
basis across bilinfo's 2026-06-08 definition change (E17), as the bilinfo
workbook does. Days are whole numbers, so one day moves sold by ~2%.
* = a week with no report, interpolated.

| week | stock | adj. days to sell | implied sold | implied added |
|---|---:|---:|---:|---:|
| 2026-10-12 * | 51 500 | 57 | 6 318 | 6 368 |
| 2026-10-19 | 51 500 | 57 | 6 325 | 6 325 |
| 2026-10-26 | 51 700 | 57 | 6 325 | 6 525 |
| 2026-11-02 | 51 700 | 57 | 6 349 | 6 349 |
| 2026-11-09 | 51 700 | 57 | 6 349 | 6 349 |
| 2026-11-16 | 52 000 | 57 | 6 349 | 6 649 |

## Price changes, last 30 days

None (excluding glitches listed in `events.csv`).

## Price-related news, last 30 days

None.

## Data events touching the last 30 days

- **E12** 2026-09-02→ongoing · leboncoin.fr mobility_cars · info: DataDome blocks the scraper and robots.txt disallows the path. Only two manual observations exist; the series is not tracked.
- **E19** 2026-11-09→2026-11-18 · * * · info: vend-market-data build failed on all 10 scheduled runs 2026-11-09 to 11-18: package_table() raised on a blank package_share value from finn-mobility-packages week 2026-11-09 (finn 0/0/0 after finn refused every ad fetch with 403). facts/ and digest/ stayed at data up to 2026-11-07. Fixed 2026-11-19 (7b65649); rebuilt to data up to 2026-11-18 after the upstream zero rows were deleted.
- **E20** 2026-11-09→2026-11-15 · * mobility_cars · info: No Tradera vs Blocket private car census for the week of 2026-11-09: on 2026-11-15 22:59 UTC tradera.com answered the census's first request with 403 four times and the run wrote nothing. One-off in 30 days; vend-scraper-v2 read Tradera normally the same night. Not recoverable: the census is a point-in-time snapshot. finn-mobility-packages health.md now flags a missed census.
- **E21** 2026-11-02→2026-11-16 · finn.no real_estate_* · info: finn.no real estate counts NULL for 15 nights (used homes, new builds, real_estate_other): every /realestate/ search URL loaded with no count on it, 14 of 14 URLs each night, while finn cars, other mobility and jobs parsed normally in the same run. Most likely finn blocking our Cloud Run egress on /realestate/: the homes package crawl got HTTP 403 on that same search URL on 11-08 and 11-15. Recovered by itself on 11-17 with no code change. Not recoverable (finn shows only today's stock); weeks 11-02 and 11-09 have no weekly value.
