"""Price_data.xlsx: what the sites charge, what mix they sell, and the ARPA
that results. Kept apart from Market_data.xlsx, which is volumes.

  Estimated ARPA       list price x measured mix per vertical against reported ARPA: the gap
                       is upsell net of discounts
  Homes mix by geo     finn.no used homes per weekly run: zone x price band x package, priced
  Jobs mix             finn.no job ads by full-time / part-time and occupation, priced
  Private seller prices what private sellers are charged, where it is published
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

import price_model as pm
from build_market_data import (BLOCK, ROOT, SUB, d, exclude_note, header, put, read_csv,
                               sheet_package_cars, sheet_package_homes, title, widths)

ORDER = ["Estimated ARPA", "Homes mix by geo", "Jobs mix", "Reported ARPA", "Private seller prices", "Announced prices", "Price changes", "Price list",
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
          "As the companies report it (manual/reported_kpis.csv, each value with its source "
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
          "recorded in manual/events.csv, not a price change.")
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


# ------------------------------------------------------------------ estimated ARPA

# The reported series each estimate is read against (manual/reported_kpis.csv).
REPORTED = {
    "homes": ("arpa_residential_for_sale", "Residential for sale (quarterly series as published from Q1 2025)"),
    "cars_no": ("arpa_mobility", "Norway Professional"),
    "cars_se": ("arpa_mobility", "Sweden Professional (like-for-like, excl. spare parts/accessories)"),
    "cars_dk": ("arpa_mobility", "Denmark Professional (pay-per-ad basis)"),
    "jobs": ("arpa_jobs", "Jobs Norway total (sourced ads not included)"),
}
# site in the weekly mix file, price-list source, price-list package -> share column, currency
CARS = {
    "cars_no": ("finn", "finn.no", "finn_cars", {"Basis": "basis_pct", "Pluss": "pluss_pct", "Premium": "premium_pct"}, "NOK"),
    "cars_se": ("blocket", "blocket.se", "blocket_cars", {"Bas": "basis_pct", "Plus": "pluss_pct", "Premium": "premium_pct"}, "SEK"),
}
MONEY, SHARE = "#,##0", "0.0%"


def reported(kpis: list[dict], which: str) -> dict:
    metric, segment = REPORTED[which]
    return {k["period"]: num(k["value"]) for k in kpis
            if k["metric"] == metric and k["segment"] == segment and "Q" in k["period"]
            and k["unit"] not in ("thousand_ads",)}


def gap_cells(rep, est):
    """reported - list, reported / list - 1, and the gap as a share of reported."""
    if rep is None or est is None:
        return [None, None, None]
    return [rep - est, rep / est - 1, (rep - est) / rep]


def car_quarters(which: str, mix: list[dict], events: list[dict], history: list[dict]) -> list[dict]:
    """Per quarter: package shares and the list price of the average ad at
    that mix, for a dealer at the top of each volume tier."""
    file_site, site, source, cols, _ = CARS[which]
    ok = [r for r in mix if not exclude_note(events, site, "mobility_cars", d(r["week"]))]
    out = []
    for q, v in sorted(pm.quarterly_shares(ok, file_site, cols).items(), key=lambda kv: period_key(kv[0])):
        tiers = raw = pm.tier_table(pm.list_at(history, source, pm.quarter_end(q)), tuple(cols))
        if which == "cars_no":
            tiers = pm.ladder_average(tiers)   # finn publishes a marginal ladder; blocket_cars is already an average
        out.append({"quarter": q, **v, "raw": raw, "dealer": None,
                    "tiers": [(t, pm.weighted(v["share"], p)) for t, p in tiers]})
    return out


# the scraper's package names -> the price list's
DEALER_NAMES = {"cars_no": {"basis": "Basis", "pluss": "Pluss", "premium": "Premium"},
                "cars_se": {"basis": "Bas", "pluss": "Plus", "premium": "Premium"}}


def add_dealer_sizes(cars: dict, sizes: list[dict]) -> None:
    """One list-price ARPA per quarter from the dealer size histogram of the
    quarter's last run. Each dealer's volume there is already its last-twelve-
    months average x 52, the basis the sites price on. finn's ladder is
    marginal, blocket's table an average, as in car_quarters."""
    for which, rows in cars.items():
        runs = defaultdict(list)
        for x in sizes:
            if x["site"] == CARS[which][0]:
                runs[x["run_timestamp"]].append(x)
        for q in rows:
            mine = [ts for ts in sorted(runs) if pm.quarter(d(ts[:10])) == q["quarter"]]
            g = pm.dealer_arpa(runs[mine[-1]], q["raw"], DEALER_NAMES[which], which == "cars_no") if mine else None
            if g:
                g["tier_share"] = dict(sorted(g["tier_share"].items(), key=lambda kv: pm.tier_floor(kv[0])))
                g["as_of"] = mine[-1][:10]
                q["dealer"] = g


def latest_state(latest: list[dict], source: str) -> dict:
    """A price list as last scraped, in the shape price_model.tier_table reads."""
    return {(x["year"], x["subcategory"], x["package"], x["unit_range"]): price_of(x)
            for x in latest if x["source"] == source and price_of(x) is not None}


def growth_2027(cells, runs, prices, cars, latest, manual) -> list[list]:
    """Blended list price growth into next year, per vertical, weighted by the
    latest measured mix. Rows: [vertical, currency, from, weighting, list now,
    list next, growth, low, high, basis]."""
    out = []
    years = sorted({k[0] for k in prices})
    if runs and len(years) >= 2:
        last = runs[-1]
        mine = [c for c in cells if c["run_date"] == last["run_date"]]
        y0, y1 = years[-2], years[-1]
        a, b = pm.reprice(mine, prices, y0), pm.reprice(mine, prices, y1)
        per_cell = [prices[(y1, c["geo_zone"], c["band"], k)] / prices[(y0, c["geo_zone"], c["band"], k)] - 1
                    for c in mine for k in pm.PACKAGES]
        if a and b:
            out.append(["Homes, finn.no used homes", "NOK", str(y1), f"stock of {last['run_date']}, every zone x band x package cell",
                        a, b, b / a - 1, min(per_cell), max(per_cell),
                        f"finn price list {y1} against {y0}. Low and high are single cells."])
            for k in pm.PACKAGES:
                n = sum(c["n"][k] for c in mine)
                pa = sum(c["n"][k] * prices[(y0, c["geo_zone"], c["band"], k)] for c in mine) / n if n else None
                pb = sum(c["n"][k] * prices[(y1, c["geo_zone"], c["band"], k)] for c in mine) / n if n else None
                if pa and pb:
                    out.append([f"   of which {k.capitalize()} ({n / last['total']:.0%} of listings)", "NOK", str(y1), "",
                                pa, pb, pb / pa - 1, None, None, ""])
    for which, label, new_src, new_is_marginal in (("cars_no", "Cars, finn.no dealers", "finn_cars_2027", True),
                                                   ("cars_se", "Cars, blocket.se dealers", "blocket_cars_2027", True)):
        _, _, old_src, cols, cur = CARS[which]
        if not cars[which]:
            continue
        q = cars[which][-1]
        pk = tuple(cols)
        old = pm.tier_table(latest_state(latest, old_src), pk)
        if which == "cars_no":
            old = pm.ladder_average(old)
        new = pm.tier_table(latest_state(latest, new_src), pk)
        new = pm.ladder_average(new) if new_is_marginal else new
        new_by = {pm.tier_top(t): p for t, p in new}
        pairs = [(t, pm.weighted(q["share"], p), pm.weighted(q["share"], new_by[pm.tier_top(t)]))
                 for t, p in old if pm.tier_top(t) in new_by]
        if not pairs:
            continue
        g = sorted(b / a - 1 for _, a, b in pairs)
        out.append([label, cur, "1 Feb 2027", f"package mix of {q['quarter']}; one figure per dealer volume tier",
                    None, None, g[len(g) // 2], g[0], g[-1],
                    f"{new_src} against {old_src}, both as the average price per ad up to the top of a tier. "
                    f"Growth is the median of {len(g)} tiers; dealer sizes are not public."])
    old = {k[2]: p for k, p in latest_state(latest, "bilinfo_prices").items() if k[1] == "bilannonser"}
    new = {k[2]: p for k, p in latest_state(latest, "bilbasen_2027").items() if k[1] == "bilannonser"}
    both = sorted(set(old) & set(new))
    if both:
        g = sorted(new[k] / old[k] - 1 for k in both)
        a, b = sum(old[k] for k in both) / len(both), sum(new[k] for k in both) / len(both)
        out.append(["Cars, bilbasen.dk dealers", "DKK", "1 Feb 2027", "no mix tracked: the packages weighted equally",
                    a, b, b / a - 1, g[0], g[-1],
                    "bilbasen_2027 against bilinfo_prices, packages " + ", ".join(both)
                    + ". Discount rates are unchanged; the spend thresholds rise about 8%."])
    for m in manual:
        pct = num(m["change_pct"])
        if pct is not None:
            out.append([f"{m['vertical']}, {m['site']}", m["currency"], m["effective_from"], "as announced, one figure",
                        None, None, pct / 100, None, None, m["source"]])
    return out


def last_common(rows: list[dict], rep: dict, field: str):
    """The latest quarter that has both an estimate and a reported figure."""
    both = [r for r in rows if r.get(field) and rep.get(r["quarter"]) is not None]
    return both[-1] if both else None


JOB_TABS = {"heltid": "full", "deltid": "part"}


def job_prices(history: list[dict], day) -> dict:
    """{('full' | 'part', 'Kategori N'): price} from the finn_jobb list in force."""
    out = {}
    for (_, sub, pk, _), p in pm.list_at(history, "finn_jobb", day).items():
        tab = JOB_TABS.get(sub.lower()[:6])
        if tab and pk:
            out[(tab, pk)] = p
    return out


def job_estimate(jobs: dict, history: list[dict], day):
    """The latest measured job mix priced at the list in force on `day`."""
    if not jobs["mix"]:
        return None
    m = jobs["mix"][-1]
    a = pm.job_arpa(m["full_share"], m["occupation"], jobs["categories"], job_prices(history, day))
    return dict(a, full_share=m["full_share"], day=m["run_date"]) if a else None


def sheet_jobs(wb, jobs: dict, history: list[dict]):
    ws = wb.create_sheet("Jobs mix")
    title(ws, "finn.no job ads by full-time / part-time and occupation, at list price",
          "finn's job price list is a full-time and a part-time table of four categories set by occupation. "
          "Counts are the filter counts on finn's job search, stored nightly. An ad can be both full-time and "
          "part-time, so the share is of the two counts added. Low / high: every ad in the cheapest / dearest "
          "category. Estimate: the occupations finn names as typical for a category (manual/job_categories.csv).")
    mix, cats = jobs["mix"], jobs["categories"]
    if not mix:
        ws["A4"] = ("No data yet: vend-scraper-v2 stores the filter counts from the first nightly run after "
                    "2026-12-19 (data/finn_job_facets.csv).")
        return
    names = sorted({c for c in cats.values()})
    header(ws, 4, ["Date", "Full-time ads", "Part-time ads", "Full-time share", "List price low",
                   "List price high", "List-price ARPA, mapped occupations", "Share of counted ads mapped",
                   *[f"{c} share" for c in names]])
    for i, m in enumerate(mix):
        a = pm.job_arpa(m["full_share"], m["occupation"], cats, job_prices(history, m["run_date"])) or {}
        vals = [m["run_date"], m["full"], m["part"], m["full_share"], a.get("low"), a.get("high"),
                a.get("arpa"), a.get("coverage"), *[(a.get("cat_share") or {}).get(c) for c in names]]
        for j, v in enumerate(vals):
            put(ws, 5 + i, 1 + j, v, SHARE if j in (3, 7) or j >= 8 else MONEY if j else None)
    r = 5 + len(mix) + 2
    last = mix[-1]
    ws.cell(row=r, column=1, value=f"Occupations on {last['run_date']} (finn shows its 15 largest)").font = BLOCK
    header(ws, r + 1, ["Occupation", "Ads", "Share of counted", "Price category", "Basis"])
    basis = jobs["basis"]
    tot = sum(last["occupation"].values())
    for i, (o, n) in enumerate(sorted(last["occupation"].items(), key=lambda kv: -kv[1])):
        for j, v in enumerate([o, n, n / tot, cats.get(o, "not mapped"), basis.get(o, "")]):
            put(ws, r + 2 + i, 1 + j, v, SHARE if j == 2 else MONEY if j == 1 else None)
    widths(ws, 26, 16, 14)
    ws.column_dimensions["E"].width = 40
    ws.freeze_panes = "A5"


PRIVATE_SOURCES = ("finn_private_cars", "blocket_private")


def sheet_private(wb, latest: list[dict], changes: list[dict], kpis: list[dict]):
    ws = wb.create_sheet("Private seller prices")
    title(ws, "What private sellers are charged",
          "Published consumer prices the monitor reads daily. finn states one 'from' price for a private car "
          "ad (the real price depends on the car and shows only while creating the ad). Blocket publishes a "
          "'from' price per category. Below: recorded changes, then reported private ARPA.")
    cols = ["site", "category", "subcategory", "package", "unit", "price from", "currency", "price since"]
    header(ws, 4, cols)
    rows = [x for x in latest if x["source"] in PRIVATE_SOURCES]
    r = 5
    for x in sorted(rows, key=lambda x: (x["source"], x["category"], x["subcategory"])):
        vals = [SITE.get(x["source"], x["source"]), x["category"], x["subcategory"], x["package"],
                x["unit_range"], num(x["price_from_nok"]), "SEK" if x["source"].startswith("blocket") else "NOK",
                d(x["price_since"]) if x.get("price_since") else None]
        for j, v in enumerate(vals):
            put(ws, r, 1 + j, v)
        r += 1
    r += 1
    ws.cell(row=r, column=1, value="Recorded changes").font = BLOCK
    header(ws, r + 1, ["date", "site", "category", "subcategory", "old", "new", "change %", "use"])
    r += 2
    moved = [c for c in changes if c["source"] in PRIVATE_SOURCES]
    for c in sorted(moved, key=lambda c: c["observed_at"], reverse=True):
        vals = [d(c["observed_date"]), c["site"], c["category"], c["subcategory"], num(c["old_value"]),
                num(c["new_value"]), num(c["change_pct"]),
                "no" if c.get("quality_flag", "").startswith("exclude") else "yes"]
        for j, v in enumerate(vals):
            put(ws, r, 1 + j, v, "0.0" if j == 6 else None)
        r += 1
    if not moved:
        ws.cell(row=r, column=1, value="None since the history starts (2026-07-12).")
        r += 1
    r += 1
    ws.cell(row=r, column=1, value="Reported private ARPA").font = BLOCK
    header(ws, r + 1, ["segment", "period", "value", "unit", "y/y %"])
    r += 2
    priv = [k for k in kpis if "rivate" in k["segment"] and k["metric"].startswith("arpa") and "Q" in k["period"]]
    for k in sorted(priv, key=lambda k: (k["segment"], period_key(k["period"]))):
        for j, v in enumerate([k["segment"], k["period"], num(k["value"]), k["unit"], num(k["yoy_pct"])]):
            put(ws, r, 1 + j, v, "0.0" if j == 4 else None)
        r += 1
    widths(ws, 34, 14, 8)
    ws.column_dimensions["B"].width = 34
    ws.column_dimensions["C"].width = 34
    ws.freeze_panes = "A5"


def sheet_estimated(wb, kpis, homes_q, homes_runs, cells, prices, cars, history, growth, job_data=None):
    ws = wb.create_sheet("Estimated ARPA")
    title(ws, "List-price ARPA at the measured mix, against reported ARPA",
          "List-price ARPA = the published price of the average ad at the package mix we measure, before "
          "volume discounts and with no extra products. Reported minus list is therefore upsell NET of "
          "discounts: positive means extras outweigh discounts, negative the reverse. Public data cannot split the two.")
    head = ["Vertical", "Quarter", "Currency", "List-price ARPA at mix", "List low", "List high",
            "Reported ARPA", "Reported - list", "Reported / list - 1", "Gap, share of reported", "Reading"]
    ws.cell(row=3, column=1, value="Conclusion, latest quarter with both figures").font = BLOCK
    header(ws, 4, head)
    r = 5

    def line(vals, fmts):
        nonlocal r
        for j, (v, f) in enumerate(zip(vals, fmts)):
            put(ws, r, 1 + j, v, f)
        r += 1
    fm = [None, None, None, MONEY, MONEY, MONEY, MONEY, MONEY, SHARE, SHARE, None]

    rep_h = reported(kpis, "homes")
    hq = last_common(homes_q, rep_h, "arpa")
    if hq:
        g = gap_cells(rep_h[hq["quarter"]], hq["arpa"])
        word = "above" if g[0] >= 0 else "below"
        line(["Homes, finn.no used homes", hq["quarter"], "NOK", hq["arpa"], None, None, rep_h[hq["quarter"]], *g,
              f"Reported is {abs(g[1]):.0%} {word} list price at mix: "
              + ("upsell is larger than discounts." if g[0] >= 0 else "discounts are larger than upsell.")
              + (f" Stock mix. The quarter's NEW listings price at {hq['new_arpa']:,.0f}."
                 if hq.get("new_arpa") else " Stock mix.")], fm)
    for which, label in (("cars_no", "Cars, finn.no dealers"), ("cars_se", "Cars, blocket.se dealers")):
        rep = reported(kpis, which)
        cq = last_common(cars[which], rep, "tiers")
        if not cq:
            continue
        hi, lo, rv = cq["tiers"][0][1], cq["tiers"][-1][1], rep[cq["quarter"]]
        where = pm.bracket(rv, cq["tiers"])
        if cq["dealer"]:
            g = gap_cells(rv, cq["dealer"]["arpa"])
            word = "above" if g[0] >= 0 else "below"
            line([label, cq["quarter"], CARS[which][4], cq["dealer"]["arpa"], lo, hi, rv, *g,
                  f"Reported is {abs(g[1]):.0%} {word} list price at the measured package mix and dealer "
                  "sizes (a dealer's last-twelve-months average sets its volume tier). Reported also "
                  "covers non-car ads, extras and minimum fees."], fm)
            continue
        if rv > hi:
            g = gap_cells(rv, hi)
            text = (f"Reported is {where}: at least {g[1]:.0%} comes from outside the package price list "
                    "(extras, monthly minimum fees, non-car ads), more for every dealer on a volume tier.")
        else:
            g = [None, None, None]
            text = (f"Reported sits {where} (average price for a dealer of that size). Dealer sizes are "
                    "not public, so mix cannot split discount from upsell here; follow the trend below.")
        line([label, cq["quarter"], CARS[which][4], None, lo, hi, rv, *g, text], fm)
    rep_j = reported(kpis, "jobs")
    if rep_j:
        q = max(rep_j, key=period_key)
        jobs = pm.list_at(history, "finn_jobb", pm.quarter_end(q))
        full = sorted(p for (_, sub, _, _), p in jobs.items() if sub.lower().startswith("heltid"))
        part = sorted(p for (_, sub, _, _), p in jobs.items() if sub.lower().startswith("deltid"))
        ja = job_estimate(job_data, history, pm.quarter_end(q)) if job_data else None
        if ja:
            est = ja["arpa"]
            g = gap_cells(rep_j[q], est if est else ja["low"])
            line(["Jobs, finn.no", q, "NOK", est, ja["low"], ja["high"], rep_j[q], *g,
                  f"Full-time share {ja['full_share']:.0%} (ads on {ja['day']}). Low and high: every ad in "
                  "the cheapest / dearest category at that share. "
                  + (f"The estimate rests on the {ja['coverage']:.0%} of counted ads whose occupation finn "
                     "names as typical for a category. " if est else "")
                  + ("Reported is below even the low bound: discounts outweigh upsell."
                     if rep_j[q] < ja["low"] else "")], fm)
        elif full:
            g = gap_cells(rep_j[q], full[0])
            line(["Jobs, finn.no", q, "NOK", None, full[0], full[-1], rep_j[q], *g,
                  f"No mix is tracked for jobs. Reported is {abs(g[1]):.0%} below the CHEAPEST full-time "
                  f"list price (part-time from {part[0]:,.0f}): discounts outweigh upsell, unless the "
                  "part-time share is large." if g[0] < 0 else
                  "No mix is tracked for jobs. Reported is above the cheapest full-time list price."], fm)
    rep_d = reported(kpis, "cars_dk")
    if rep_d:
        q = max(rep_d, key=period_key)
        dk = pm.list_at(history, "bilinfo_prices", pm.quarter_end(q))
        pk = sorted(p for (_, sub, _, _), p in dk.items() if sub == "bilannonser")
        if pk:
            line(["Cars, bilbasen.dk dealers", q, "DKK", None, pk[0], pk[-1], rep_d[q], None, None, None,
                  "No mix is tracked for Denmark. List prices are per package before a spend discount of up "
                  "to 65%, so reported near the middle package means large extras or little discounting."], fm)

    # ---- announced growth
    r += 2
    ws.cell(row=r, column=1, value="Blended list price growth from the announced price lists").font = BLOCK
    ws.cell(row=r + 1, column=1, value="Next year's published list against the list in force, weighted by the latest "
            "measured mix. This is the list price effect alone: reported ARPA also moves with mix, discounts and "
            "extras, and a list that changes on 1 February covers eleven months of the year.").font = SUB
    r += 2
    header(ws, r, ["Vertical", "Currency", "From", "List price now", "List price next", "Growth", "Low", "High",
                   "Weighting", None, "Basis"])
    r += 1
    for g in growth:
        line([g[0], g[1], g[2], g[4], g[5], g[6], g[7], g[8], g[3], None, g[9]],
             [None, None, None, MONEY, MONEY, SHARE, SHARE, SHARE, None, None, None])

    # ---- homes detail
    r += 2
    ws.cell(row=r, column=1, value="Homes: finn.no used homes, per quarter").font = BLOCK
    ws.cell(row=r + 1, column=1, value="Stock mix priced at the list. From the first geo run the estimate uses every "
            "zone x price band x package cell; before it, the national mix at that run's average list price per "
            "package. New listings: every zone x price band x package cell of the listings new in the quarter's "
            "runs where that grid exists (basis says so); otherwise the stock's prices on the new-listings mix.").font = SUB
    r += 2
    header(ws, r, ["Quarter", "Large %", "Medium %", "Small %", "Avg list Large", "Avg list Medium",
                   "Avg list Small", "List-price ARPA (stock mix)", "List-price ARPA (new listings)",
                   "Reported ARPA", "Reported - list", "Reported / list - 1", "Gap, share of reported", "Basis"])
    r += 1
    for q in homes_q:
        sh, ap = q["share"] or {}, q.get("avg_price") or {}
        rv = rep_h.get(q["quarter"])
        vals = [q["quarter"], *[sh.get(k) for k in pm.PACKAGES], *[ap.get(k) for k in pm.PACKAGES],
                q["arpa"], q["new_arpa"], rv, *gap_cells(rv, q["arpa"]), q["basis"]]
        line(vals, [None, SHARE, SHARE, SHARE, MONEY, MONEY, MONEY, MONEY, MONEY, MONEY, MONEY, SHARE, SHARE, None])
    if homes_runs:
        last = homes_runs[-1]
        mine = [c for c in cells if c["run_date"] == last["run_date"]]
        r += 1
        ws.cell(row=r, column=1, value=f"Latest run {last['run_date']}: the same listings at each price list, "
                "and if every one were on a single package").font = BLOCK
        r += 1
        years = sorted({k[0] for k in prices})
        header(ws, r, [f"Price list {y}" for y in years] + ["Change", "All Large", "All Medium", "All Small"])
        r += 1
        ys = [pm.reprice(mine, prices, y) for y in years]
        chg = ys[-1] / ys[-2] - 1 if len(ys) >= 2 and ys[-1] and ys[-2] else None
        line([*ys, chg, *[last["all"][k] for k in pm.PACKAGES]], [MONEY] * len(ys) + [SHARE, MONEY, MONEY, MONEY])

    # ---- cars detail
    for which, label, note in (
            ("cars_no", "Cars: finn.no dealers, per quarter",
             "Columns: average list price per ad for a dealer whose volume is the top of that tier, at the quarter's "
             "package mix (finn's ladder is marginal; it is averaged here). Reported ARPA covers all professional "
             "mobility ads, not cars alone."),
            ("cars_se", "Cars: blocket.se dealers, per quarter",
             "Columns: Blocket's own average price per ad up to the top of that tier, at the quarter's package mix. "
             "Reported ARPA covers all professional mobility ads, not cars alone.")):
        rows = cars[which]
        if not rows:
            continue
        rep = reported(kpis, which)
        tiers = [t for t, _ in max(rows, key=lambda x: len(x["tiers"]))["tiers"]]
        pk = list(CARS[which][3])
        r += 2
        ws.cell(row=r, column=1, value=label).font = BLOCK
        ws.cell(row=r + 1, column=1, value=note).font = SUB
        r += 2
        header(ws, r, ["Quarter", *[f"{k} %" for k in pk], "Weeks", "Sample", "Reported ARPA", "Reported sits",
                       "List-price ARPA at dealer sizes", "Reported / list - 1", "Dealers in sample",
                       *[f"tier {t}" for t in tiers]])
        r += 1
        for q in rows:
            rv = rep.get(q["quarter"])
            by = dict(q["tiers"])
            dl = q["dealer"] or {}
            vals = [q["quarter"], *[q["share"][k] for k in pk], q["weeks"], " + ".join(q["methods"]), rv,
                    pm.bracket(rv, q["tiers"]) if rv else "", dl.get("arpa"),
                    rv / dl["arpa"] - 1 if rv and dl else None, dl.get("dealers"), *[by.get(t) for t in tiers]]
            line(vals, [None, SHARE, SHARE, SHARE, None, None, MONEY, None, MONEY, SHARE, MONEY]
                 + [MONEY] * len(tiers))
        with_sizes = [q for q in rows if q["dealer"]]
        if with_sizes:
            q = with_sizes[-1]
            r += 1
            ws.cell(row=r, column=1, value=f"{q['quarter']}: share of ads by the dealer's volume tier, yearly volume from the "
                    f"average of the last {q['dealer']['weeks']} weekly sample(s) as of {q['dealer']['as_of']} "
                    "(52 = a full LTM; fewer is noisy)").font = SUB
            r += 1
            header(ws, r, [f"tier {t}" for t in q["dealer"]["tier_share"]])
            r += 1
            line(list(q["dealer"]["tier_share"].values()), [SHARE] * len(q["dealer"]["tier_share"]))
        else:
            ws.cell(row=r, column=1, value="Dealer sizes: no run yet. finn-mobility-packages stores them from "
                    "the first weekly run after 2026-12-19.").font = SUB
            r += 1
    widths(ws, 26, 14, 22)
    ws.column_dimensions["K"].width = 60
    ws.column_dimensions["N"].width = 44
    ws.column_dimensions["H"].width = 40
    ws.freeze_panes = "A5"


def sheet_homes_geo(wb, cells: list[dict], runs: list[dict]):
    ws = wb.create_sheet("Homes mix by geo")
    title(ws, "finn.no used homes: package mix by zone and property price band, per weekly run",
          "Whole stock of each weekly crawl. Price band is finn's own, set per zone on the asking price. "
          "List price = finn's ad price for that zone, band and package, ex. VAT. Filter on run_date, zone or band. "
          "Blocks on the right: shares per zone and per band over time.")
    head = ["run_date", "zone", "zone name", "price band", "large", "medium", "small", "total",
            "Large %", "Medium %", "Small %", "list Large", "list Medium", "list Small", "list-price ARPA",
            "price year"]
    header(ws, 4, head)
    order = lambda c: (c["run_date"], c["geo_zone"], pm.BANDS.index(c["band"]) if c["band"] in pm.BANDS else 9)
    for i, c in enumerate(sorted(cells, key=order)):
        vals = [c["run_date"], c["geo_zone"], c["zone"], c["band"], *[c["n"][k] for k in pm.PACKAGES], c["total"],
                *[c["n"][k] / c["total"] for k in pm.PACKAGES], *[c["price"][k] for k in pm.PACKAGES],
                c["revenue"] / c["total"], c["price_year"]]
        for j, v in enumerate(vals):
            put(ws, 5 + i, 1 + j, v, SHARE if j in (8, 9, 10) else MONEY if j in (11, 12, 13, 14) else None)
    if cells:
        ws.auto_filter.ref = f"A4:P{4 + len(cells)}"

    col = len(head) + 2
    for name, key, groups in (("By zone", "geo_zone", sorted({c["geo_zone"] for c in cells})),
                              ("By price band", "band", [b for b in pm.BANDS if any(c["band"] == b for c in cells)])):
        ws.cell(row=2, column=col, value=name + ": Large / Medium / Small share and list-price ARPA").font = BLOCK
        ws.cell(row=3, column=col, value="run_date").font = BLOCK
        sub = ["Large %", "Medium %", "Small %", "ARPA"]
        for gi, g in enumerate(groups):
            ws.cell(row=3, column=col + 1 + gi * 4, value=g).font = BLOCK
        header(ws, 4, ["run_date"] + sub * len(groups), col)
        for i, run in enumerate(runs):
            put(ws, 5 + i, col, run["run_date"])
            for gi, g in enumerate(groups):
                cs = [c for c in cells if c["run_date"] == run["run_date"] and c[key] == g]
                tot = sum(c["total"] for c in cs)
                if not tot:
                    continue
                for j, k in enumerate(pm.PACKAGES):
                    put(ws, 5 + i, col + 1 + gi * 4 + j, sum(c["n"][k] for c in cs) / tot, SHARE)
                put(ws, 5 + i, col + 4 + gi * 4, sum(c["revenue"] for c in cs) / tot, MONEY)
        col += 2 + 4 * len(groups)
    # national, per run
    ws.cell(row=2, column=col, value="All zones").font = BLOCK
    header(ws, 4, ["run_date", "listings", "Large %", "Medium %", "Small %", "list-price ARPA"], col)
    for i, run in enumerate(runs):
        for j, v in enumerate([run["run_date"], run["total"], *[run["share"][k] for k in pm.PACKAGES], run["arpa"]]):
            put(ws, 5 + i, col + j, v, SHARE if j in (2, 3, 4) else MONEY if j == 5 else None)
    widths(ws, 12, 11, col + 6)
    ws.column_dimensions["C"].width = 28
    ws.freeze_panes = "E5"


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
    "Estimated ARPA       - list price x measured mix (price_model.py) against reported ARPA. The gap is",
    "                       upsell net of discounts. Homes use every zone x price band x package cell;",
    "                       cars show the list price per dealer volume tier, since dealer sizes are not public.",
    "                       From the first run after 2026-12-19 cars get one number: each dealer's volume tier",
    "                       is set by its average weekly ads over the last twelve months x 52, the basis the",
    "                       sites price on (finn-mobility-packages dealer_sizes.csv). Until a year of runs exists",
    "                       the average is over the weeks there are. A group buying under one contract appears",
    "                       as separate outlets, so the tier is biased low and the price high.",
    "Homes mix by geo     - finn-bolig-packages data/geo_zone_history.csv, one grid per weekly run.",
    "Jobs mix             - vend-scraper-v2 data/finn_job_facets.csv: the filter counts on finn's job search,",
    "                       stored nightly. Occupation to price category is manual/job_categories.csv: only",
    "                       the roles finn names as typical for a category are mapped; add rows there.",
    "Private seller prices- vend-price-monitor. finn publishes one 'from' price for private car ads; the",
    "                       real price shows only while creating an ad, so it is not tracked.",
    "Reported ARPA        - manual/reported_kpis.csv, hand-maintained from the quarterly reports.",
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

    events = read_csv(ROOT / "manual" / "events.csv")
    latest = read_csv(ROOT / "reference" / "price_list_latest.csv")
    wb = Workbook()
    wb.remove(wb.active)
    kpis = read_csv(ROOT / "manual" / "reported_kpis.csv")
    history = read_csv(ROOT / "facts" / "prices.csv")
    home_price_rows = read_csv(ROOT / "reference" / "finn_homes_package_prices.csv")
    homes_dir = src / "finn-bolig-packages" / "data"
    car_mix = read_csv(src / "finn-mobility-packages" / "data" / "weekly_package_mix.csv")
    geo_path, new_path = homes_dir / "geo_zone_history.csv", homes_dir / "package_mix_new.csv"
    new_mix = read_csv(new_path) if new_path.exists() else []
    hp = pm.home_prices(home_price_rows)
    cells = pm.homes_cells(read_csv(geo_path) if geo_path.exists() else [], hp)
    runs = pm.homes_runs(cells)
    homes_stock = [x for x in read_csv(homes_dir / "packages_history.csv")
                   if not exclude_note(events, "finn.no", "real_estate_homes", d(x["run_date"]))]
    cars = {w: car_quarters(w, car_mix, events, history) for w in CARS}
    sizes_path = src / "finn-mobility-packages" / "data" / "dealer_sizes.csv"
    add_dealer_sizes(cars, read_csv(sizes_path) if sizes_path.exists() else [])
    homes_q = pm.homes_quarters(runs, homes_stock, new_mix)
    new_geo = homes_dir / "geo_zone_new_history.csv"
    new_q = pm.homes_new_quarters(
        pm.homes_runs(pm.homes_cells(read_csv(new_geo) if new_geo.exists() else [], hp)),
        {d(x["run_date"]) for x in new_mix if x.get("usable", "yes") != "yes"})
    for q in homes_q:
        if q["quarter"] in new_q:
            q["new_arpa"] = new_q[q["quarter"]]["arpa"]
            q["basis"] += f"; new listings: own grid, {new_q[q['quarter']]['listings']:,} ads"
    facets_path = src / "vend-scraper-v2" / "data" / "finn_job_facets.csv"
    cat_rows = read_csv(ROOT / "manual" / "job_categories.csv")
    jobs = {"mix": pm.job_mix(read_csv(facets_path) if facets_path.exists() else []),
            "categories": {x["occupation"]: x["category"] for x in cat_rows},
            "basis": {x["occupation"]: x["basis"] for x in cat_rows}}
    changes = read_csv(ROOT / "facts" / "price_changes.csv")
    sheet_estimated(wb, kpis, homes_q, runs, cells, hp, cars, history,
                    growth_2027(cells, runs, hp, cars, latest, read_csv(ROOT / "manual" / "announced.csv")), jobs)
    sheet_homes_geo(wb, cells, runs)
    sheet_jobs(wb, jobs, history)
    sheet_private(wb, latest, changes, kpis)
    sheet_arpa(wb, kpis)
    sheet_announced(wb, latest)
    sheet_changes(wb, changes)
    sheet_price_list(wb, latest)
    sheet_home_prices(wb, home_price_rows)
    sheet_package_cars(wb, car_mix, events)
    sheet_package_homes(wb, read_csv(src / "finn-bolig-packages" / "data" / "packages_history.csv"), events)
    sheet_homes_new(wb, new_mix)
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
