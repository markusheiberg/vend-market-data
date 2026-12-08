# Vend market digest

Generated 2026-12-08 16:38 UTC. Data up to **2026-12-07**.
Read `CATALOG.md` for what each series means and `events.csv` before trusting a jump.

## Series with no value today

None. Every daily series that reported in the last 30 days reported today.

## Listings stock (daily series)

7-day average against the previous 7 days, and against the same window 4 weeks
earlier. Event-excluded values are left out. † = latest value was blanked by the
outlier filter (raw shown). ⚠️ = latest value older than a day.

| site | vertical | segment | latest | date | 7d vs prior 7d | vs 4 weeks ago |
|---|---|---|---:|---|---:|---:|
| bilbasen.dk | mobility_cars | dealer | 51 725 | 2026-12-07 | +2.1% | +6.6% |
| bilbasen.dk | mobility_cars | private | 3 685 | 2026-12-07 | -4.3% | -13.6% |
| bilhandel.dk | mobility_cars | dealer | 27 933 | 2026-12-07 | -0.8% | +5.7% |
| bilhandel.dk | mobility_cars | private | 318 | 2026-12-07 | -46.0% | -85.3% |
| biltorvet.dk | mobility_cars | dealer | 44 631 | 2026-10-20 ⚠️ |  |  |
| biltorvet.dk | mobility_cars | private | 2 284 | 2026-10-20 ⚠️ |  |  |
| blocket.se | mobility_cars | dealer | 136 974 | 2026-12-07 | +1.5% | +6.2% |
| blocket.se | mobility_cars | private | 24 014 | 2026-12-07 | -2.7% | -8.5% |
| blocket.se | mobility_other | dealer | 65 005 | 2026-12-07 | +0.1% | +1.9% |
| blocket.se | mobility_other | private | 8 681 | 2026-12-07 | -9.5% | -29.8% |
| etuovi.com | real_estate_homes | - | 48 895 | 2026-12-07 | -2.1% | -4.2% |
| finn.no | jobs_listings | - | 12 241 | 2026-12-07 | -4.5% | -8.9% |
| finn.no | jobs_positions | - | 25 800 | 2026-12-07 | -2.3% | -6.5% |
| finn.no | mobility_cars | dealer | 61 611 | 2026-12-07 | +2.3% | +8.0% |
| finn.no | mobility_cars | private | 16 424 | 2026-12-07 | -5.2% | -13.3% |
| finn.no | mobility_other | dealer | 29 422 | 2026-12-07 | -0.3% | +0.2% |
| finn.no | mobility_other | private | 5 541 | 2026-12-07 | -7.6% | -29.2% |
| finn.no | real_estate_homes | - | 18 178 | 2026-12-07 | -6.5% |  |
| finn.no | real_estate_homes_new | - | 17 267 | 2026-12-07 | -0.0% |  |
| finn.no | real_estate_other | - | 25 620 | 2026-12-07 | -0.8% |  |
| hemnet.se | real_estate_homes | - | 41 229 | 2026-10-25 ⚠️ |  |  |
| hemnet.se | real_estate_homes_incl_upcoming | - | 64 887 | 2026-12-07 |  |  |
| hemnet.se | real_estate_homes_upcoming | - | 5 723 | 2026-10-05 ⚠️ |  |  |
| hjem.no | real_estate_homes | - | 7 075 | 2026-12-07 | -6.0% | -13.8% |
| oikotie.fi | real_estate_homes | - | 45 173 | 2026-12-07 | -1.7% | +12.2% |
| tradera.com | mobility_cars | dealer | 56 134 | 2026-12-07 | +1.4% | +6.5% |
| tradera.com | mobility_cars | private | 3 260 | 2026-12-07 | +0.6% | +1.5% |
| wayke.se | mobility_cars | dealer | 53 039 | 2026-10-08 ⚠️ |  |  |

## Package mix

Shares in %. Car packages are a 10% sample of dealer listings; finn homes is a
full crawl of used homes.

| site | vertical | latest week | mix now | mix 4 runs earlier |
|---|---|---|---|---|
| blocket.se | mobility_cars | 2026-11-30 | basis 71.8 / pluss 1.1 / premium 27.0 | basis 68.1 / pluss 1.8 / premium 30.2 |
| finn.no | mobility_cars | 2026-11-30 | basis 32.3 / pluss 24.6 / premium 43.1 | basis 36.3 / pluss 22.4 / premium 41.4 |
| finn.no | real_estate_homes | 2026-12-06 | large 63.9 / medium 32.4 / small 3.8 | large 63.4 / medium 33.5 / small 3.1 |

## Danish dealer market (bilinfo, weekly)

Cars per week. Implied sold = last week's stock x 7 / adjusted days to sell;
implied added = change in stock + sold. Adjusted days put the history on one
basis across bilinfo's 2026-06-08 definition change (E17), as the bilinfo
workbook does. Days are whole numbers, so one day moves sold by ~2%.
* = a week with no report, interpolated.

| week | stock | adj. days to sell | implied sold | implied added |
|---|---:|---:|---:|---:|
| 2026-10-19 | 51 500 | 57 | 6 325 | 6 325 |
| 2026-10-26 | 51 700 | 57 | 6 325 | 6 525 |
| 2026-11-02 | 51 700 | 57 | 6 349 | 6 349 |
| 2026-11-09 | 51 700 | 57 | 6 349 | 6 349 |
| 2026-11-16 | 52 000 | 57 | 6 349 | 6 649 |
| 2026-11-23 | 52 400 | 57 | 6 386 | 6 786 |

## Price changes, last 30 days

None (excluding glitches listed in `events.csv`).

## Price-related news, last 30 days

- 2026-12-07 · www.blocket.se · [Den 1 februari 2027 får annonspaketen Bas, Plus och Premium nya priser. Läs mer och räkna ut priser för 2027 här .](https://www.blocket.se/for-foretag/fordon/priser#notice-dc7b2660b14f)

## Data events touching the last 30 days

- **E12** 2026-09-02→ongoing · leboncoin.fr mobility_cars · info: DataDome blocks the scraper and robots.txt disallows the path. Only two manual observations exist; the series is not tracked.
- **E19** 2026-11-09→2026-11-18 · * * · info: vend-market-data build failed on all 10 scheduled runs 2026-11-09 to 11-18: package_table() raised on a blank package_share value from finn-mobility-packages week 2026-11-09 (finn 0/0/0 after finn refused every ad fetch with 403). facts/ and digest/ stayed at data up to 2026-11-07. Fixed 2026-11-19 (7b65649); rebuilt to data up to 2026-11-18 after the upstream zero rows were deleted.
- **E20** 2026-11-09→2026-11-15 · * mobility_cars · info: No Tradera vs Blocket private car census for the week of 2026-11-09: on 2026-11-15 22:59 UTC tradera.com answered the census's first request with 403 four times and the run wrote nothing. One-off in 30 days; vend-scraper-v2 read Tradera normally the same night. Not recoverable: the census is a point-in-time snapshot. finn-mobility-packages health.md now flags a missed census.
- **E21** 2026-11-02→2026-11-16 · finn.no real_estate_* · info: finn.no real estate counts NULL for 15 nights (used homes, new builds, real_estate_other): every /realestate/ search URL loaded with no count on it, 14 of 14 URLs each night, while finn cars, other mobility and jobs parsed normally in the same run. Most likely finn blocking our Cloud Run egress on /realestate/: the homes package crawl got HTTP 403 on that same search URL on 11-08 and 11-15. Recovered by itself on 11-17 with no code change. Not recoverable (finn shows only today's stock); weeks 11-02 and 11-09 have no weekly value.
