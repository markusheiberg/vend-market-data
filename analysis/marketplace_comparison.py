"""Hemnet vs Booli, Finn vs Hjem, Tradera vs Blocket: one long CSV for the analysis.

Sections (column `section`), in the order of the storyline:

  1 hemnet_booli_content    hemnet stock + new listings (weekly, ours) and Hemnet's
                            reported published listings (quarterly). Booli: no data,
                            see NOTE rows
  2 hemnet_booli_trends     Google Trends hemnet vs booli, 5y weekly + yearly means
  3 finn_hjem_content       finn.no used homes vs hjem.no stock (weekly) + hjem/finn ratio
  4 finn_hjem_trends        Google Trends finn vs hjem.no (+ hjem.no on its own scale)
  5 homes_arpa              Hemnet ARPL (SEK) vs finn residential-for-sale ARPA (NOK),
                            quarterly as reported; finn homes package mix (weekly, ours)
  6 se_cars_content         Swedish cars: tradera vs blocket, dealer and private
                            (weekly, ours) + tradera/blocket ratios
  7 cars_arpa               Vend-reported mobility ARPA where stated; blocket dealer
                            package mix (weekly, ours)
  8 cars_trends             Google Trends blocket bil vs tradera bil, blocket vs tradera,
                            tradera bil on its own scale

Every row says where it came from (`source`) and carries any caveat (`note`,
`quality_flag`). Rows flagged exclude:E## are kept but have value blank, the same
rule as the workbook: a glitch is visible, not plotted.

Inputs (defaults relative to the repo root):
  facts/listings_weekly.csv            our weekly series (Monday weeks)
  --trends  google_trends CSV          vend-scraper-v2 data/google_trends.csv
                                       (latest snapshot per comparison)
  --kpis    reported KPI CSV           reference/reported_kpis.csv (from filings)

Google Trends weeks start on Sunday; they are shifted +1 day to the Monday so
they line up with our weeks. A Trends value is relative to the peak within ONE
comparison, so compare terms within a comparison, never across comparisons.

    python analysis/marketplace_comparison.py --trends ../vend-scraper-v2/data/google_trends.csv
"""
import argparse
import csv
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

TREND_SECTIONS = {
    "hemnet_vs_booli": "hemnet_booli_trends",
    "finn_vs_hjem": "finn_hjem_trends",
    "finn_no_vs_hjem_no": "finn_hjem_trends",
    "hjem_no_alone": "finn_hjem_trends",
    "blocket_bil_vs_tradera_bil": "cars_trends",
    "blocket_vs_tradera": "cars_trends",
    "tradera_bil_alone": "cars_trends",
}
TREND_NOTES = {
    "hjem_no_alone": "hjem.no on its OWN scale (peak=100): shape over time only; "
                     "next to finn it reads ~0",
    "tradera_bil_alone": "tradera bil on its OWN scale (peak=100): shape over time only; "
                         "next to blocket bil it reads ~0",
}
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
    by_term_year = defaultdict(list)
    for r in trends:
        comp = r["comparison"]
        section = TREND_SECTIONS.get(comp)
        if not section:
            continue
        sunday = dt.date.fromisoformat(r["week_start"])
        monday = (sunday + dt.timedelta(days=1)).isoformat()
        partial = str(r.get("is_partial", "")).lower() in ("true", "1")
        out.append(row(section=section, country=GEO_COUNTRY.get(r["geo"], r["geo"]),
                       site="google_trends", series=f"{comp}:{r['term']}", metric="search_interest",
                       freq="weekly", date=monday, value=r["value"], unit="index_0_100_within_comparison",
                       source=f"Google Trends {r.get('timeframe', '')} fetched {r.get('fetched_at', '')[:10]}",
                       quality_flag="partial_week" if partial else "", note=TREND_NOTES.get(comp, "")))
        if not partial:
            by_term_year[(section, r["geo"], comp, r["term"], sunday.year)].append(int(r["value"]))
    # Yearly means: the summary a chart title can quote. First/last years are
    # partial years (5y window), flagged.
    years = sorted({k[4] for k in by_term_year})
    for (section, geo, comp, term, year), vals in sorted(by_term_year.items()):
        out.append(row(section=section, country=geo, site="google_trends", series=f"{comp}:{term}",
                       metric="search_interest_year_mean", freq="yearly", date=f"{year}-01-01",
                       value=round(sum(vals) / len(vals), 2), unit="index_0_100_within_comparison",
                       source="derived from Google Trends weekly",
                       quality_flag="partial_year" if year in (years[0], years[-1]) else "",
                       note=f"{len(vals)} full weeks"))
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

    rows = weekly_rows(read(a.weekly))
    for path, fn in ((a.trends, trends_rows), (a.kpis, kpi_rows)):
        if Path(path).exists():
            rows += fn(read(path))
        else:
            print(f"  missing {path}: section skipped")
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
