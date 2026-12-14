"""Hemnet vs Booli, Finn vs Hjem, Tradera vs Blocket: one long CSV for the analysis.

Sections (column `section`), in the order of the storyline:

  1 hemnet_booli_content    hemnet stock + new listings (weekly, ours) and Hemnet's
                            reported published listings (quarterly). Booli: no data,
                            see NOTE rows
  2 hemnet_booli_trends     Google Trends booli vs hemnet (one compare request), 5y weekly:
                            relative values, share of pair, yearly means, 2022=100 index
  3 finn_hjem_content       finn.no used homes vs hjem.no stock (weekly) + hjem/finn ratio
  4 finn_hjem_trends        Google Trends finn bolig vs hjem.no (one compare request)
  5 homes_arpa              Hemnet ARPL (SEK) vs finn residential-for-sale ARPA (NOK),
                            quarterly as reported; finn homes package mix (weekly, ours)
  6 se_cars_content         Swedish cars: tradera vs blocket, dealer and private
                            (weekly, ours) + tradera/blocket ratios
  7 cars_arpa               Vend-reported mobility ARPA where stated; blocket dealer
                            package mix (weekly, ours)
  8 cars_trends             Google Trends, two separate compare requests: blocket vs
                            tradera (brand terms, whole-marketplace interest) and
                            blocket bil vs tradera bil (cars-specific, low volume)

Every row says where it came from (`source`) and carries any caveat (`note`,
`quality_flag`). Rows flagged exclude:E## are kept but have value blank, the same
rule as the workbook: a glitch is visible, not plotted.

Inputs (defaults relative to the repo root):
  facts/listings_weekly.csv            our weekly series (Monday weeks)
  --trends  google_trends CSV          vend-scraper-v2 data/google_trends.csv
                                       (latest snapshot per comparison)
  --kpis    reported KPI CSV           reference/reported_kpis.csv (from filings)

Google Trends weeks start on Sunday; they are shifted +1 day to the Monday so
they line up with our weeks. Each pair is one Trends compare request, so its two
terms are relative to each other; values never compare across pairs.

    python analysis/marketplace_comparison.py --trends ../vend-scraper-v2/data/google_trends.csv
"""
import argparse
import csv
import sys
import datetime as dt
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

COLS = ["section", "country", "site", "series", "metric", "freq", "date", "value",
        "unit", "source", "quality_flag", "note"]

NOTES = {
    ("hemnet.se", "real_estate_homes"):
        "for-sale only until 2026-10-05; 2026-10-06..10-25 INCLUDES upcoming (hemnet "
        "redesign), not comparable with earlier weeks; series ends 10-25",
    ("hemnet.se", "real_estate_homes_upcoming"): "hemnet 'Kommande'; ends 2026-10-05",
    ("hemnet.se", "real_estate_homes_incl_upcoming"):
        "for-sale + upcoming, one count, from 2026-11-19; wider than the old for-sale series",
    ("tradera.com", "mobility_cars", "dealer"):
        "tradera began syndicating dealer cars from Wayke 2026-05: most dealer stock is "
        "Wayke inventory, not dealers listing on tradera directly (E18)",
    ("finn.no", "real_estate_homes"):
        "USED homes only (is_new_property=false); NULL 2026-11-02..16 (E21)",
}

# One Trends request per PAIR (Trends' compare function): the two terms are
# relative to each other, the pair's higher peak week = 100. Values compare
# within a pair, never across pairs. comparison id -> section, in storyline order.
TREND_PAIRS = {
    "booli_vs_hemnet": "hemnet_booli_trends",
    "blocket_vs_tradera": "cars_trends",
    "blocket_bil_vs_tradera_bil": "cars_trends",
    "finn_bolig_vs_hjem": "finn_hjem_trends",
}
TREND_NOTE = "relative to the other term of this pair (pair's higher peak week = 100)"
TREND_NOTES = {
    "finn_bolig_vs_hjem": TREND_NOTE + "; hjem.no is small next to finn bolig and often "
                          "below Google's reporting threshold (reads 0)",
    "blocket_bil_vs_tradera_bil": TREND_NOTE + "; car-specific searches, low volume: tradera "
                                  "bil is below Google's reporting threshold (reads 0) in most "
                                  "weeks. A separate request from the blocket vs tradera brand "
                                  "pair, so the two pairs compare nothing with each other",
}
INDEX_BASE_YEAR = 2022
# Below this yearly mean the base year is noise, not a level: hjem.no's 2022 mean
# is 0.5 (it registers only from 2024), which turned 2024 into "1,411". Such a
# term gets no index; its yearly means still stand.
INDEX_MIN_BASE = 5
GEO_COUNTRY = {"SE": "SE", "NO": "NO"}


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def row(**kw):
    out = {c: "" for c in COLS}
    out.update({k: ("" if v is None else v) for k, v in kw.items()})
    return out


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def weekly_rows(weekly):
    """Sections 1, 3, 5, 6, 7 from our weekly facts."""
    pick = [
        ("hemnet_booli_content", "hemnet.se", "real_estate_homes", "", "", ("listings", "new_listings")),
        ("hemnet_booli_content", "hemnet.se", "real_estate_homes_upcoming", "", "", ("listings",)),
        ("hemnet_booli_content", "hemnet.se", "real_estate_homes_incl_upcoming", "", "", ("listings", "new_listings")),
        ("finn_hjem_content", "finn.no", "real_estate_homes", "", "", ("listings", "new_listings")),
        ("finn_hjem_content", "hjem.no", "real_estate_homes", "", "", ("listings",)),
        ("homes_arpa", "finn.no", "real_estate_homes", "", "*", ("package_share",)),
        ("se_cars_content", "tradera.com", "mobility_cars", "dealer", "", ("listings",)),
        ("se_cars_content", "tradera.com", "mobility_cars", "private", "", ("listings",)),
        ("se_cars_content", "blocket.se", "mobility_cars", "dealer", "", ("listings", "new_listings")),
        ("se_cars_content", "blocket.se", "mobility_cars", "private", "", ("listings", "new_listings")),
        ("se_cars_content", "tradera.com", "mobility_cars", "private", "", ("median_price",)),
        ("se_cars_content", "blocket.se", "mobility_cars", "private", "", ("median_price",)),
        ("cars_arpa", "blocket.se", "mobility_cars", "dealer", "*", ("package_share",)),
    ]
    out, level = [], defaultdict(dict)
    for r in weekly:
        for section, site, vert, seg, pkg, metrics in pick:
            if (r["site"], r["vertical"], r["segment"]) != (site, vert, seg) or r["metric"] not in metrics:
                continue
            if (pkg == "") != (r["package"] == ""):
                continue
            flag = r["quality_flag"]
            value = "" if flag.startswith("exclude") else r["value"]
            series = "_".join(x for x in (site.split(".")[0], vert, seg, r["package"]) if x)
            note = NOTES.get((site, vert, seg)) or NOTES.get((site, vert), "")
            out.append(row(section=section, country=r["country"], site=site, series=series,
                           metric=r["metric"], freq="weekly", date=r["date"], value=value,
                           unit=r["unit"], source="vend-market-data facts/listings_weekly.csv",
                           quality_flag=flag, note=note))
            if r["metric"] == "listings" and value != "":
                level[(site, vert, seg)][r["date"]] = float(value)

    def ratio(section, country, name, num_key, den_key, note):
        a, b = level.get(num_key, {}), level.get(den_key, {})
        for d in sorted(set(a) & set(b)):
            if b[d]:
                out.append(row(section=section, country=country, site="derived", series=name,
                               metric="listings_ratio", freq="weekly", date=d,
                               value=round(a[d] / b[d], 4), unit="ratio",
                               source="derived from listings_weekly", note=note))

    ratio("finn_hjem_content", "NO", "hjem_over_finn_used_homes",
          ("hjem.no", "real_estate_homes", ""), ("finn.no", "real_estate_homes", ""),
          "hjem.no stock / finn.no USED-homes stock")
    ratio("se_cars_content", "SE", "tradera_over_blocket_dealer",
          ("tradera.com", "mobility_cars", "dealer"), ("blocket.se", "mobility_cars", "dealer"),
          "tradera dealer stock is mostly Wayke-syndicated (E18)")
    ratio("se_cars_content", "SE", "tradera_over_blocket_private",
          ("tradera.com", "mobility_cars", "private"), ("blocket.se", "mobility_cars", "private"),
          "private car stock, tradera / blocket")
    return out


def trends_rows(trends):
    out = []
    weekly = defaultdict(dict)            # (comp, monday) -> {term: value}
    meta = {}
    for r in trends:
        comp = r["comparison"]
        if comp not in TREND_PAIRS:
            continue
        sunday = dt.date.fromisoformat(r["week_start"])
        monday = (sunday + dt.timedelta(days=1)).isoformat()
        partial = str(r.get("is_partial", "")).lower() in ("true", "1")
        weekly[(comp, monday)][r["term"]] = int(r["value"])
        meta[(comp, monday)] = (r["geo"], partial, sunday.year,
                                f"Google Trends {r.get('timeframe', '')} fetched {r.get('fetched_at', '')[:10]}")

    by_year = defaultdict(list)            # (comp, term, year) -> values
    share_year = defaultdict(lambda: [0, 0])  # (comp, term, year) -> [term sum, pair sum]
    for (comp, monday), vals in sorted(weekly.items()):
        geo, partial, year, source = meta[(comp, monday)]
        section, total = TREND_PAIRS[comp], sum(vals.values())
        flag = "partial_week" if partial else ""
        for term, v in vals.items():
            series = f"{comp}:{term}"
            common = dict(section=section, country=geo, site="google_trends", series=series,
                          freq="weekly", date=monday, source=source, quality_flag=flag)
            out.append(row(metric="search_interest", value=v, unit="index_pair_peak_100",
                           note=TREND_NOTES.get(comp, TREND_NOTE), **common))
            out.append(row(metric="share_of_pair", value=round(100 * v / total, 1) if total else "",
                           unit="pct", note="this term / (both terms) that week; blank when both are 0",
                           **common))
            if not partial:
                by_year[(comp, term, year)].append(v)
                share_year[(comp, term, year)][0] += v
                share_year[(comp, term, year)][1] += total

    years = sorted({k[2] for k in by_year})
    means = {k: sum(v) / len(v) for k, v in by_year.items()}
    for (comp, term, year), m in sorted(means.items()):
        section, geo = TREND_PAIRS[comp], next(g for (c, _), (g, *_r) in meta.items() if c == comp)
        series = f"{comp}:{term}"
        flag = "partial_year" if year in (years[0], years[-1]) else ""
        n = len(by_year[(comp, term, year)])
        common = dict(section=section, country=geo, site="google_trends", series=series,
                      freq="yearly", date=f"{year}-01-01", source="derived from Google Trends weekly",
                      quality_flag=flag)
        out.append(row(metric="search_interest_year_mean", value=round(m, 2),
                       unit="index_pair_peak_100", note=f"{n} full weeks", **common))
        t, pair_total = share_year[(comp, term, year)]
        out.append(row(metric="share_of_pair_year", value=round(100 * t / pair_total, 1) if pair_total else "",
                       unit="pct", note="sum of this term / sum of both terms over the year", **common))
        base = means.get((comp, term, INDEX_BASE_YEAR))
        if base is not None and base < INDEX_MIN_BASE:
            if year == INDEX_BASE_YEAR:
                out.append(row(section=section, country=geo, site="google_trends", series=series,
                               metric=f"search_interest_index_{INDEX_BASE_YEAR}", freq="note",
                               date=f"{year}-01-01", source="derived from Google Trends weekly",
                               note=f"no index: {INDEX_BASE_YEAR} mean is {base:.2f}, too little "
                                    f"search volume to be a base (needs >= {INDEX_MIN_BASE})"))
        elif base:
            out.append(row(metric=f"search_interest_index_{INDEX_BASE_YEAR}", value=round(100 * m / base, 1),
                           unit=f"index_{INDEX_BASE_YEAR}=100",
                           note=f"yearly mean / {INDEX_BASE_YEAR} mean x 100", **common))
    return out


def kpi_rows(kpis):
    section_of = {"arpl": "homes_arpa", "arpa_residential_for_sale": "homes_arpa",
                  "arpa_total": "homes_arpa", "published_listings": "hemnet_booli_content",
                  "paid_listings": "hemnet_booli_content",
                  "naa_total": "finn_hjem_content", "naa_residential_for_sale": "finn_hjem_content",
                  "arpa_mobility": "cars_arpa", "ads_mobility": "cars_arpa"}
    out = []
    for r in kpis:
        section = section_of.get(r["metric"])
        if section is None:
            section = "cars_arpa" if "mobility" in r["metric"] else "homes_arpa"
        # The segment text names the definition (e.g. ARPL per PUBLISHED vs per PAID
        # listing, Vend's restated bases), so it is part of the series: a chart
        # must never join two definitions into one line.
        series = f"{r['company']}: {r.get('segment', '')}".strip(": ")
        note = "; ".join(x for x in (r.get("note", ""),
                                     f"YoY {r['yoy_pct']}%" if r.get("yoy_pct") else "") if x)
        out.append(row(section=section, country=r.get("country", ""), site=r.get("site", ""),
                       series=series, metric=r["metric"], freq="quarterly", date=r["period_end"],
                       value=r["value"], unit=r["unit"],
                       source=f"{r.get('source_doc_title', '')} {r.get('source_url', '')}".strip(),
                       note=note))
    return out


def note_rows():
    return [row(section="hemnet_booli_content", country="SE", site="booli.se", series="booli",
                metric="listings", freq="note", date="2026-11-30",
                source="debug_booli.py via ops.yml probe-booli 2026-11-30",
                note="NO DATA: booli.se answers every automated load with a Cloudflare challenge "
                     "(HTTP 403, cf-mitigated=challenge) from the GitHub runner and the sandbox, "
                     "including its sitemap. Cloud Run egress untested. Booli is covered by "
                     "Google Trends only.")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weekly", default=ROOT / "facts" / "listings_weekly.csv")
    ap.add_argument("--trends", default=ROOT.parent / "vend-scraper-v2" / "data" / "google_trends.csv")
    ap.add_argument("--kpis", default=ROOT / "reference" / "reported_kpis.csv")
    ap.add_argument("--out", default=ROOT / "analysis" / "marketplace_comparison.csv")
    a = ap.parse_args()

    # Every input is required, and all are checked BEFORE the output is touched.
    # Until 2026-12-14 a missing input printed "section skipped" and the script
    # still overwrote the CSV without those sections: run as documented with
    # --trends ../vend-scraper-v2/... from a checkout where that path did not
    # exist, it silently wrote a file with no Google Trends data at all.
    missing = [f"  --{name} {path}" for name, path in
               (("weekly", a.weekly), ("trends", a.trends), ("kpis", a.kpis))
               if not Path(path).is_file()]
    if missing:
        sys.exit("ERROR: input file(s) not found, nothing written:\n" + "\n".join(missing)
                 + "\nPass the real path, e.g. --trends /path/to/vend-scraper-v2/data/google_trends.csv")

    trends = read(a.trends)
    # A Trends export missing a configured pair (a run where Google refused one
    # request exports without it) would drop that pair just as silently.
    absent = sorted(set(TREND_PAIRS) - {r["comparison"] for r in trends})
    if absent:
        sys.exit(f"ERROR: {a.trends} has no rows for {absent}; nothing written. "
                 "Re-run the google-trends job (vend-scraper-v2 ops.yml -> run-trends) "
                 "and export, or remove the pair from TREND_PAIRS.")

    rows = weekly_rows(read(a.weekly)) + trends_rows(trends) + kpi_rows(read(a.kpis))
    rows += note_rows()
    order = ["hemnet_booli_content", "hemnet_booli_trends", "finn_hjem_content", "finn_hjem_trends",
             "homes_arpa", "se_cars_content", "cars_arpa", "cars_trends"]
    rows.sort(key=lambda r: (order.index(r["section"]), r["series"], r["metric"], r["freq"], r["date"]))
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    counts = defaultdict(int)
    for r in rows:
        counts[r["section"]] += 1
    print(f"wrote {a.out}: {len(rows)} rows")
    for s in order:
        print(f"  {s:<22} {counts[s]:>5}")


if __name__ == "__main__":
    main()
