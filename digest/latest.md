# Vend market digest

Generated 2026-11-30 17:43 UTC. Data up to **2026-11-29**.
Read `CATALOG.md` for what each series means and `events.csv` before trusting a jump.

## Series with no value today

- hemnet.se · real_estate_homes_incl_upcoming · - · new_listings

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
| bilbasen.dk | mobility_cars | dealer | 50 649 | 2026-11-29 | +1.4% | +4.7% |
| bilbasen.dk | mobility_cars | private | 3 906 | 2026-11-29 | -4.9% | -8.2% |
| bilhandel.dk | mobility_cars | dealer | 28 344 | 2026-11-29 | +2.7% | +2.6% |
| bilhandel.dk | mobility_cars | private | 316 † | 2026-11-29 | -60.7% | -60.2% |
| biltorvet.dk | mobility_cars | dealer | 44 631 | 2026-10-20 ⚠️ |  |  |
| biltorvet.dk | mobility_cars | private | 2 284 | 2026-10-20 ⚠️ |  |  |
| blocket.se | mobility_cars | dealer | 134 179 | 2026-11-29 | +1.1% | +5.7% |
| blocket.se | mobility_cars | private | 24 650 | 2026-11-29 | -3.4% | -5.5% |
| blocket.se | mobility_other | dealer | 64 873 | 2026-11-29 | +0.6% | +2.9% |
| blocket.se | mobility_other | private | 9 651 | 2026-11-29 | -9.0% | -28.5% |
| etuovi.com | real_estate_homes | - | 50 086 | 2026-11-29 | -0.9% | -2.7% |
| finn.no | jobs_listings | - | 12 881 | 2026-11-29 | -3.2% | -5.3% |
| finn.no | jobs_positions | - | 26 616 | 2026-11-29 | -2.2% | -4.4% |
| finn.no | mobility_cars | dealer | 59 816 | 2026-11-29 | +1.7% | +8.1% |
| finn.no | mobility_cars | private | 17 340 | 2026-11-29 | -3.6% | -6.7% |
| finn.no | mobility_other | dealer | 29 429 | 2026-11-29 | -0.3% | +1.5% |
| finn.no | mobility_other | private | 5 971 | 2026-11-29 | -8.6% | -29.6% |
| finn.no | real_estate_homes | - | 19 819 | 2026-11-29 | -3.6% | -9.4% |
| finn.no | real_estate_homes_new | - | 17 364 | 2026-11-29 | +0.3% | -0.2% |
| finn.no | real_estate_other | - | 25 574 | 2026-11-29 | -1.1% | -1.4% |
| hemnet.se | real_estate_homes | - | 41 229 | 2026-10-25 ⚠️ |  |  |
| hemnet.se | real_estate_homes_incl_upcoming | - | 66 948 | 2026-11-29 |  |  |
| hemnet.se | real_estate_homes_upcoming | - | 5 723 | 2026-10-05 ⚠️ |  |  |
| hjem.no | real_estate_homes | - | 7 638 | 2026-11-29 | -3.5% | -9.9% |
| oikotie.fi | real_estate_homes | - | 46 093 | 2026-11-29 | -1.1% | -2.3% |
| tradera.com | mobility_cars | dealer | 54 860 | 2026-11-29 | +1.4% | +7.2% |
| tradera.com | mobility_cars | private | 3 237 | 2026-11-29 | -1.4% | +1.6% |
| wayke.se | mobility_cars | dealer | 53 039 | 2026-10-08 ⚠️ |  |  |

## Package mix

Shares in %. Car packages are a 10% sample of dealer listings; finn homes is a
full crawl of used homes.

| site | vertical | latest week | mix now | mix 4 runs earlier |
|---|---|---|---|---|
| blocket.se | mobility_cars | 2026-11-16 | basis 69.7 / pluss 0.7 / premium 29.6 | basis 67.0 / pluss 1.9 / premium 31.1 |
| finn.no | mobility_cars | 2026-11-16 | basis 33.9 / pluss 24.0 / premium 42.2 | basis 34.4 / pluss 23.6 / premium 42.0 |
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
