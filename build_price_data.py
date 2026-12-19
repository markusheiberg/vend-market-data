"""Price_data.xlsx: what the sites charge, what mix they sell, and the ARPA
that results. Kept apart from Market_data.xlsx, which is volumes.

  Reported ARPA        Vend's and Hemnet's reported ARPA / ARPL per quarter, with y/y
  Announced prices     next year's published price lists against this year's, with %
  Price changes        every change the price monitor has recorded
  Price list           the price lists as they stand today
  Homes package prices finn's used-home ad prices, year against year
  Package mix cars     dealer car listings by package, finn.no and blocket.se
  Package mix homes    finn.no used homes by package, whole stock
  Homes new listings   the same split for the listings new in each weekly run
  Price news           articles and price-page notices the monitor flagged
  Notes

Everything is plain values read from facts/, reference/ and the source repos'
data/ folders. Nothing is fetched.

    python build_price_data.py --out Price_data.xlsx
    python build_price_data.py --sources ..      # sibling checkouts, local run
"""
import argparse
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook

from build_market_data import (BLOCK, ROOT, d, header, put, read_csv, sheet_package_cars,
                               sheet_package_homes, title, widths)

ORDER = ["Reported ARPA", "Announced prices", "Price changes", "Price list",
         "Homes package prices", "Package mix cars", "Package mix homes",
         "Homes new listings", "Price news", "Notes"]

# Next year's list (left) against the list in force (right). Only pairs whose
# rows mean the same thing: blocket_cars is an average price up to the top of a
# tier and blocket_cars_2027 a marginal one, so they are not paired.
ANNOUNCED = [("finn_cars_2027", "finn_cars", "finn.no dealer cars", "NOK"),
             ("bilbasen_2027", "bilinfo_prices", "bilbasen.dk / bilinfo", "DKK")]

SITE = {"finn": "finn.no homes", "finn_cars": "finn.no dealer cars",
        "finn_cars_2027": "finn.no dealer cars", "finn_other_mobility": "finn.no other mobility",
        "finn_jobb": "finn.no jobs", "finn_private_cars": "finn.no private cars",
        "blocket_cars": "blocket.se dealer cars", "blocket_cars_2027": "blocket.se dealer cars",
        "blocket_private": "blocket.se private", "blocket_butik": "blocket.se dealers, other",
        "blocket_dealer_fees": "blocket.se dealer fees", "bilbasen": "bilbasen.dk",
        "bilbasen_2027": "bilbasen.dk / bilinfo", "bilinfo_prices": "bilbasen.dk / bilinfo",
        "dba_cars": "dba.dk cars"}

PRICE_FIELDS = ("price_from_nok", "price_to_nok", "price_per_month_nok")


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def price_of(r: dict):
    for f in PRICE_FIELDS:
        if num(r.get(f)) is not None:
            return num(r[f])
    return None


def period_key(p: str):
    m = re.match(r"(\d{4})(Q(\d)|FY)?", p)
    return (int(m.group(1)), int(m.group(3)) if m.group(3) else 9) if m else (0, 0)


# ------------------------------------------------------------------ sheets

def sheet_arpa(wb, kpis: list[dict]):
    ws = wb.create_sheet("Reported ARPA")
    title(ws, "Reported ARPA / ARPL per quarter",
          "As the companies report it (reference/reported_kpis.csv, each value with its source "
          "there). One row per series; definitions differ between rows, so read along a row, "
          "not down a column. Second block: y/y % as reported.")
    rows = [k for k in kpis if k["metric"].startswith(("arpa", "arpl")) and "Q" in k["period"]]
    periods = sorted({k["period"] for k in rows}, key=period_key)
    series = defaultdict(dict)
    for k in rows:
        series[(k["company"], k["site"], k["segment"], k["metric"], k["unit"])][k["period"]] = k
    ident = ["company", "site", "segment", "metric", "unit"]
    top = 4
    for block, field, fmt in (("Value", "value", "#,##0"), ("y/y %, as reported", "yoy_pct", "0")):
        ws.cell(row=top - 1, column=1, value=block).font = BLOCK
        header(ws, top, ident + periods)
        r = top + 1
        for key in sorted(series, key=lambda k: (k[0] != "Vend Marketplaces", k[3], k[1], k[2])):
            for i, v in enumerate(key):
                put(ws, r, 1 + i, v)
            for j, p in enumerate(periods):
                k = series[key].get(p)
                put(ws, r, len(ident) + 1 + j, num(k[field]) if k else None, fmt)
            r += 1
        top = r + 3
    widths(ws, 20, 10, len(ident) + len(periods))
    ws.column_dimensions["B"].width = 18
    ws.column_dimensions["C"].width = 58
    ws.column_dimensions["D"].width = 24
    ws.freeze_panes = "F5"


def sheet_announced(wb, latest: list[dict]):
    ws = wb.create_sheet("Announced prices")
    title(ws, "Announced price lists against the list in force",
          "Row by row where the two lists mean the same thing. blocket.se dealer cars is left "
          "out: the current list is an average price up to the top of a volume tier and the "
          "2027 list a marginal one (like for like, blocket's own calculators give about +10%).")
    header(ws, 4, ["site", "currency", "category", "subcategory", "package", "unit_range",
                   "current list", "current", "announced list", "announced", "change %"])
    r = 5
    summary = []
    for new_src, old_src, site, cur in ANNOUNCED:
        key = lambda x: (x["category"], x["subcategory"], x["package"], x["geo"], x["unit_range"])
        old = {key(x): x for x in latest if x["source"] == old_src}
        new = {key(x): x for x in latest if x["source"] == new_src}
        pcts = []
        for k in sorted(new):
            n, o = price_of(new[k]), price_of(old[k]) if k in old else None
            pct = (n / o - 1) if n is not None and o else None
            if pct is not None:
                pcts.append(pct)
            vals = [site, cur, k[0], k[1], k[2], k[4], old_src if k in old else "not in current list",
                    o, new_src, n, pct]
            for i, v in enumerate(vals):
                put(ws, r, 1 + i, v, "0.0%" if i == 10 else ("#,##0.00" if i in (7, 9) else None))
            r += 1
        if pcts:
            summary.append((site, len(pcts), min(pcts), sorted(pcts)[len(pcts) // 2], max(pcts)))
    ws.cell(row=3, column=13, value="Summary of matched rows").font = BLOCK
    header(ws, 4, ["site", "rows", "min %", "median %", "max %"], 13)
    for i, s in enumerate(summary):
        for j, v in enumerate(s):
            put(ws, 5 + i, 13 + j, v, "0.0%" if j >= 2 else None)
    widths(ws, 24, 13, 17)
    ws.column_dimensions["D"].width = 26
    ws.column_dimensions["E"].width = 30
    ws.column_dimensions["G"].width = 20
    ws.column_dimensions["I"].width = 18
    ws.column_dimensions["M"].width = 24
    ws.freeze_panes = "A5"


def sheet_changes(wb, changes: list[dict]):
    ws = wb.create_sheet("Price changes")
    title(ws, "Recorded price changes",
          "Every price the monitor has seen move since its history starts (2026-07-12). A new "
          "year's list is reported here as a change from 2026-12 on. use = no is a scrape glitch "
          "recorded in events.csv, not a price change.")
    cols = ["observed_date", "site", "source", "year", "category", "subcategory", "package", "geo",
            "unit_range", "currency", "old_value", "new_value", "change_pct", "use", "quality_flag"]
    header(ws, 4, cols)
    for i, x in enumerate(sorted(changes, key=lambda x: x["observed_at"], reverse=True)):
        row = dict(x, use="no" if x.get("quality_flag", "").startswith("exclude") else "yes")
        for j, c in enumerate(cols):
            v = row.get(c)
            if c == "observed_date":
                v = d(v)
            elif c in ("old_value", "new_value", "change_pct", "year"):
                v = num(v)
            put(ws, 5 + i, 1 + j, v, "0.0" if c == "change_pct" else None)
    if not changes:
        ws["A5"] = "No changes recorded."
    widths(ws, 13, 13, len(cols))
    for col in "FG":
        ws.column_dimensions[col].width = 28
    ws.freeze_panes = "A5"


def sheet_price_list(wb, latest: list[dict]):
    ws = wb.create_sheet("Price list")
    title(ws, "Price lists as they stand",
          "One row per published price. Prices are as published, ex. VAT on the business lists, in "
          "the site's own currency: SEK for blocket, DKK for bilbasen, bilinfo and dba. "
          "price_since = when that price was first seen. A discount row holds a rate in %.")
    cols = ["site", "source", "year", "category", "subcategory", "package", "geo", "unit_range",
            "price_from", "price_to", "price_per_month", "price_since", "last_scraped", "url"]
    header(ws, 4, cols)
    for i, x in enumerate(sorted(latest, key=lambda x: (SITE.get(x["source"], x["source"]), x["source"]))):
        vals = [SITE.get(x["source"], x["source"]), x["source"], num(x["year"]), x["category"],
                x["subcategory"], x["package"], x["geo"], x["unit_range"],
                *(num(x[f]) for f in PRICE_FIELDS),
                d(x["price_since"]) if x.get("price_since") else None,
                d(x["last_scraped_at"]) if x.get("last_scraped_at") else None, x["url"]]
        for j, v in enumerate(vals):
            put(ws, 5 + i, 1 + j, v)
    widths(ws, 24, 13, len(cols))
    for col in "EF":
        ws.column_dimensions[col].width = 30
    ws.column_dimensions["N"].width = 60
    ws.freeze_panes = "A5"


def sheet_home_prices(wb, prices: list[dict]):
    ws = wb.create_sheet("Homes package prices")
    title(ws, "finn.no used-home ad prices by zone, package and price band",
          "Ex. VAT, after the package discount and before any volume discount. Typed in from "
          "finn's price page and checked for structure (finn-bolig-packages). One column per year.")
    years = sorted({x["year"] for x in prices})
    grid = defaultdict(dict)
    for x in prices:
        grid[(x["geo_zone"], x["zone_description"], x["package"], x["package_label"],
              x["price_band"], x["band_min_mnok"], x["band_max_mnok"])][x["year"]] = x
    head = ["geo_zone", "zone", "package", "finn name", "price band", "from MNOK", "to MNOK"]
    head += [f"price {y}" for y in years] + [f"discount % {y}" for y in years]
    if len(years) >= 2:
        head.append(f"change {years[-2]} to {years[-1]}")
    header(ws, 4, head)
    band = ["LAV", "UNDER", "VANLIG", "OVER", "HOY"]
    pk = ["large", "medium", "small"]
    order = lambda k: (k[0], pk.index(k[2]) if k[2] in pk else 9, band.index(k[4]) if k[4] in band else 9)
    for i, k in enumerate(sorted(grid, key=order)):
        vals = [num(k[0]), k[1], k[2], k[3], k[4], num(k[5]), num(k[6])]
        p = [num(grid[k][y]["price_nok_ex_vat"]) if y in grid[k] else None for y in years]
        vals += p + [num(grid[k][y]["package_discount_pct"]) if y in grid[k] else None for y in years]
        if len(years) >= 2:
            vals.append(p[-1] / p[-2] - 1 if p[-1] and p[-2] else None)
        for j, v in enumerate(vals):
            put(ws, 5 + i, 1 + j, v, "0.0%" if len(years) >= 2 and j == len(vals) - 1 else None)
    widths(ws, 10, 13, len(head))
    ws.column_dimensions["B"].width = 34
    ws.freeze_panes = "A5"


def sheet_homes_new(wb, rows: list[dict]):
    ws = wb.create_sheet("Homes new listings")
    title(ws, "Package mix of the used homes NEW in each weekly finn.no crawl",
          "Every listing first seen in that run, not a sample. Moves before the stock mix does. "
          "days = the window the row covers (7 normally). usable = no marks a partial run or the "
          "one after it. Small is a far lower share here than in the stock: Small ads stay up longer.")
    cols = ["run_date", "days", "large", "medium", "small", "total", "Large %", "Medium %",
            "Small %", "listings in run", "usable"]
    header(ws, 4, cols)
    if not rows:
        ws["A5"] = "No data yet: finn-bolig-packages writes data/package_mix_new.csv with its Monday export."
    for i, x in enumerate(rows):
        vals = [d(x["run_date"]), num(x["days_since_prev"]), num(x["large_new"]), num(x["medium_new"]),
                num(x["small_new"]), num(x["total_new"]), num(x["large_pct"]), num(x["medium_pct"]),
                num(x["small_pct"]), num(x["listings_in_run"]), x["usable"]]
        for j, v in enumerate(vals):
            put(ws, 5 + i, 1 + j, v, "0.0" if j in (6, 7, 8) else None)
    widths(ws, 12, 12, len(cols))
    ws.freeze_panes = "A5"


def sheet_news(wb, news: list[dict]):
    ws = wb.create_sheet("Price news")
    title(ws, "Price announcements the monitor has flagged",
          "Articles and price-page notices matching a price keyword, newest first. The flag is a "
          "keyword match and over-flags; the title says what it is.")
    header(ws, 4, ["seen_date", "site", "title", "url"])
    flagged = [x for x in news if x.get("price_related") == "1"]
    for i, x in enumerate(sorted(flagged, key=lambda x: x["seen_at"], reverse=True)):
        for j, v in enumerate([d(x["seen_date"]), x["site"], x["title"], x["url"]]):
            put(ws, 5 + i, 1 + j, v)
    widths(ws, 12, 16, 2)
    ws.column_dimensions["C"].width = 100
    ws.column_dimensions["D"].width = 90
    ws.freeze_panes = "A5"


NOTES = [
    "Price_data.xlsx: prices, package mix and reported ARPA. Volumes are in Market_data.xlsx.",
    "",
    "Reported ARPA        - reference/reported_kpis.csv, hand-maintained from the quarterly reports.",
    "Announced prices     - next year's list against the current one, where the rows are comparable.",
    "Price changes        - vend-price-monitor, one row per price field that moved.",
    "Price list           - vend-price-monitor, the lists as last scraped.",
    "Homes package prices - finn-bolig-packages data/package_prices.csv.",
    "Package mix cars     - finn-mobility-packages weekly sample. Method changed 2026-12 (sample_method).",
    "Package mix homes    - finn-bolig-packages weekly full crawl, the whole stock.",
    "Homes new listings   - finn-bolig-packages, the listings new in each weekly run.",
    "Price news           - vend-price-monitor, flagged articles and price-page notices.",
    "",
    "A price list is what a site publishes; ARPA is what it earns per ad after mix, discounts and",
    "extras. The two move together only loosely, and the listing volumes behind ARPA include bumps.",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", default=None, help="dir holding the source repo checkouts")
    ap.add_argument("--out", default="Price_data.xlsx")
    args = ap.parse_args()
    src = (Path(args.sources) if args.sources else ROOT / "sources").resolve()
    if not (src / "finn-mobility-packages").exists():
        src = ROOT.parent

    events = read_csv(ROOT / "events.csv")
    latest = read_csv(ROOT / "reference" / "price_list_latest.csv")
    wb = Workbook()
    wb.remove(wb.active)
    sheet_arpa(wb, read_csv(ROOT / "reference" / "reported_kpis.csv"))
    sheet_announced(wb, latest)
    sheet_changes(wb, read_csv(ROOT / "facts" / "price_changes.csv"))
    sheet_price_list(wb, latest)
    sheet_home_prices(wb, read_csv(ROOT / "reference" / "finn_homes_package_prices.csv"))
    sheet_package_cars(wb, read_csv(src / "finn-mobility-packages" / "data" / "weekly_package_mix.csv"), events)
    sheet_package_homes(wb, read_csv(src / "finn-bolig-packages" / "data" / "packages_history.csv"), events)
    new_path = src / "finn-bolig-packages" / "data" / "package_mix_new.csv"
    sheet_homes_new(wb, read_csv(new_path) if new_path.exists() else [])
    sheet_news(wb, read_csv(ROOT / "facts" / "news.csv"))

    ws = wb.create_sheet("Notes")
    for i, line in enumerate(NOTES):
        c = ws.cell(row=1 + i, column=1, value=line)
        if i == 0:
            c.font = BLOCK
    ws.cell(row=len(NOTES) + 2, column=1,
            value="Built (UTC) " + datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"))
    ws.column_dimensions["A"].width = 110

    wb._sheets.sort(key=lambda s: ORDER.index(s.title))
    wb.active = 0
    wb.save(args.out)
    print(f"wrote {args.out}: {len(wb.sheetnames)} sheets")
    for n in wb.sheetnames:
        print(f"  {n:22} {wb[n].max_row} x {wb[n].max_column}")


if __name__ == "__main__":
    main()
