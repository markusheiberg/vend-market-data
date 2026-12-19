"""One workbook with all the market data: Market_data.xlsx.

Replaces the hand-merged "Market data" Excel. It is the vend-scraper-v2 daily
workbook (Monthly, QTD, QoQ, Charts, Coverage ...) with everything else added
as extra sheets, in the order the hand-merged file used:

  from vend-scraper-v2 build_workbook.py       Monthly ... Charts Jobs, Coverage,
                                               Notes, Config, data, raw  (as built)
  from vend-scraper-v2 build_bilinfo_workbook  Bilinfo weekly / seasonal / chart
                                               data / notes, bilinfo_data
  built here                                   Google Trends,
                                               Cars market, Homes market, Jobs
                                               market, Stock history, external_data

The two upstream builders are RUN, not copied, so their sheets cannot drift from
the workbooks they publish themselves. The daily workbook is opened as the base
(its formulas, tables, names and conditional formats survive untouched); the
bilinfo sheets are copied in cell by cell with `data!` references pointed at
`bilinfo_data`. Sheets built here hold plain values.

    python build_market_data.py --out Market_data.xlsx
    python build_market_data.py --sources ..      # sibling checkouts, local run

Needs openpyxl and the source repos (the workflow clones them into sources/).
"""
import argparse
import csv
import re
import statistics
import subprocess
import sys
import tempfile
from collections import defaultdict
from copy import copy
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table

import volume_model as vm

ROOT = Path(__file__).resolve().parent

TITLE = Font(bold=True, size=13)
HEAD = Font(bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor="1F4E78")
SUB = Font(italic=True, color="555555")
BLOCK = Font(bold=True)
PCT = "0.0%"
NUM = "#,##0"

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# ------------------------------------------------------------------ helpers

def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        print(f"::warning::missing input {path}")
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def d(s: str) -> date:
    return date.fromisoformat(s[:10])


def month_end(x: date) -> date:
    nxt = date(x.year + (x.month == 12), x.month % 12 + 1, 1)
    return date.fromordinal(nxt.toordinal() - 1)


def header(ws, row: int, labels: list, col: int = 1):
    for i, lab in enumerate(labels):
        c = ws.cell(row=row, column=col + i, value=lab)
        c.font, c.fill = HEAD, HEAD_FILL
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def title(ws, text: str, sub: str):
    ws["A1"] = text
    ws["A1"].font = TITLE
    ws["A2"] = sub
    ws["A2"].font = SUB


def widths(ws, first: float, rest: float, n: int):
    ws.column_dimensions["A"].width = first
    for i in range(2, n + 1):
        ws.column_dimensions[get_column_letter(i)].width = rest


def put(ws, row, col, value, fmt=None):
    if value is None:
        return
    c = ws.cell(row=row, column=col, value=value)
    if fmt:
        c.number_format = fmt
    elif isinstance(value, date):
        c.number_format = "yyyy-mm-dd"


def exclude_note(events: list[dict], site: str, vertical: str, day: date) -> str:
    """The exclude event covering a package observation, if any (manual/events.csv)."""
    for e in events:
        if e["flag"] != "exclude" or not e["metric"].startswith("package"):
            continue
        if e["site"] not in ("*", site) or e["vertical"] not in ("*", vertical):
            continue
        if d(e["date_from"]) <= day <= d(e["date_to"] or "9999-12-31"):
            return f"{e['id']}: {e['summary']}"
    return ""


# ------------------------------------------------------------------ upstream workbooks

def run_builder(script: Path, csv_path: Path, out: Path):
    # The builder runs in its own directory (it imports workbook_config), so
    # every path handed to it must be absolute.
    r = subprocess.run([sys.executable, script.name, "--csv", str(csv_path.resolve()),
                        "--out", str(out.resolve())],
                       cwd=script.parent, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{script.name} failed:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")


DATA_REF = re.compile(r"(?<![A-Za-z0-9_'!])data!")


def copy_sheet(src, wb, name: str, table_rename: dict | None = None):
    """Copy values, formulas and formats. openpyxl has no cross-workbook copy."""
    ws = wb.create_sheet(name)
    for row in src.iter_rows():
        for c in row:
            if c.value is None and not c.has_style:
                continue
            v = c.value
            if isinstance(v, str) and v.startswith("="):
                v = DATA_REF.sub("bilinfo_data!", v)
            n = ws.cell(row=c.row, column=c.column, value=v)
            if c.has_style:
                n.font, n.fill, n.border = copy(c.font), copy(c.fill), copy(c.border)
                n.alignment, n.number_format = copy(c.alignment), c.number_format
    for k, dim in src.column_dimensions.items():
        ws.column_dimensions[k].width = dim.width
    ws.freeze_panes = src.freeze_panes
    if src.auto_filter.ref:
        ws.auto_filter.ref = src.auto_filter.ref
    for t in src.tables.values():
        nt = Table(displayName=t.displayName, ref=t.ref)
        nt.tableStyleInfo = copy(t.tableStyleInfo)
        ws.add_table(nt)
    return ws


# ------------------------------------------------------------------ package mix

def sheet_package_cars(wb, rows: list[dict], events: list[dict]):
    ws = wb.create_sheet("Package mix cars")
    title(ws, "Package mix, dealer cars — finn.no and blocket.se (weekly sample)",
          "Counts are a SAMPLE: use the % columns for trends. Until 2026-12 a random 5-10% of the "
          "stock; since then the newest 20% of each price bucket, about one week of new listings "
          "(sample_method). Shares are NOT comparable across that change. use_in_trend = no marks "
          "a week the classification failed (manual/events.csv); it is left out of the monthly averages.")
    header(ws, 4, ["month_end", "week", "site", "premium", "pluss", "basis", "total",
                   "Premium %", "Pluss %", "Basis %", "sample_fraction", "use_in_trend", "note",
                   "sample_method"])
    monthly = defaultdict(lambda: defaultdict(list))
    r = 5
    for x in sorted(rows, key=lambda x: (x["week"], x["site"] != "finn")):
        week = d(x["week"])
        tot = float(x["total"] or 0)
        site = x["site"] + (".no" if x["site"] == "finn" else ".se")
        note = exclude_note(events, site, "mobility_cars", week)
        if not note and tot == 0:
            note = "no listings classified"
        ok = not note
        pcts = [100 * float(x[k] or 0) / tot if tot else None for k in ("premium", "pluss", "basis")]
        vals = [month_end(week), week, x["site"], *(int(float(x[k] or 0)) for k in ("premium", "pluss", "basis")),
                int(tot), *pcts, float(x["sample_fraction"]), "yes" if ok else "no", note,
                x.get("sample_method") or "random"]
        for i, v in enumerate(vals):
            put(ws, r, 1 + i, v, "0.0" if i in (7, 8, 9) else None)
        if ok:
            monthly[x["site"]][month_end(week)].append(pcts)
        r += 1
    col = 16
    for site in ("finn", "blocket"):
        ws.cell(row=3, column=col, value=f"{site} dealer cars — monthly average share (%)").font = BLOCK
        header(ws, 4, ["month", "Premium", "Pluss", "Basis"], col)
        for i, (m, ps) in enumerate(sorted(monthly[site].items())):
            put(ws, 5 + i, col, m)
            for j in range(3):
                put(ws, 5 + i, col + 1 + j, statistics.mean(p[j] for p in ps), "0.0")
        col += 5
    widths(ws, 12, 11, 25)
    ws.column_dimensions["M"].width = 40
    ws.freeze_panes = "A5"


def sheet_package_homes(wb, rows: list[dict], events: list[dict]):
    ws = wb.create_sheet("Package mix homes")
    title(ws, "Package mix, finn.no used homes for sale (weekly full crawl)",
          "Full crawl of used homes, so counts are market totals. Large / Medium / Small = finn's "
          "Stor / Medium / Liten. use_in_trend = no marks partial or duplicate runs.")
    header(ws, 4, ["month_end", "run_date", "large", "medium", "small", "total",
                   "Large %", "Medium %", "Small %", "use_in_trend", "note"])
    totals = [float(x["total_count"] or 0) for x in rows]
    typical = statistics.median(totals) if totals else 0
    last_of_day = {x["run_date"]: x["run_time_utc"] for x in sorted(rows, key=lambda x: (x["run_date"], x["run_time_utc"]))}
    monthly = defaultdict(list)
    r = 5
    for x in sorted(rows, key=lambda x: (x["run_date"], x["run_time_utc"])):
        day, tot = d(x["run_date"]), float(x["total_count"] or 0)
        note = exclude_note(events, "finn.no", "real_estate_homes", day)
        if not note and tot < 0.5 * typical:
            note = "partial run: under half a typical week"
        if not note and last_of_day[x["run_date"]] != x["run_time_utc"]:
            note = "earlier of two runs that day"
        ok = not note
        counts = [int(float(x[k] or 0)) for k in ("large_count", "medium_count", "small_count")]
        pcts = [100 * c / tot if tot else None for c in counts]
        for i, v in enumerate([month_end(day), day, *counts, int(tot), *pcts, "yes" if ok else "no", note]):
            put(ws, r, 1 + i, v, "0.0" if i in (6, 7, 8) else None)
        if ok:
            monthly[month_end(day)].append(pcts)
        r += 1
    ws.cell(row=3, column=13, value="Monthly average share (%)").font = BLOCK
    header(ws, 4, ["month", "Large", "Medium", "Small"], 13)
    for i, (m, ps) in enumerate(sorted(monthly.items())):
        put(ws, 5 + i, 13, m)
        for j in range(3):
            put(ws, 5 + i, 14 + j, statistics.mean(p[j] for p in ps), "0.0")
    widths(ws, 12, 11, 16)
    ws.column_dimensions["K"].width = 40
    ws.freeze_panes = "A5"


# ------------------------------------------------------------------ Google Trends

# The second-placed site in each pair: its share of the pair is the number tracked.
CHALLENGERS = {"booli", "hjem.no", "tradera", "tradera bil"}


def sheet_trends(wb, rows: list[dict]):
    ws = wb.create_sheet("Google Trends")
    title(ws, "Google Trends — share of search interest within each pair (weekly, 5 years)",
          "Each pair is ONE Trends compare request: its two terms are relative to each other, and "
          "values never compare across pairs. Share % = challenger / (both terms). Latest fetch only.")
    pairs: dict[str, dict[str, dict[date, float]]] = defaultdict(lambda: defaultdict(dict))
    partial = set()
    for x in rows:
        wk = date.fromordinal(d(x["week_start"]).toordinal() + 1)   # Sunday -> Monday
        pairs[x["comparison"]][x["term"]][wk] = float(x["value"])
        if x["is_partial"].lower() == "true":
            partial.add(wk)
    cols, labels = [], ["month_end", "week"]
    for comp, terms in pairs.items():
        names = sorted(terms, key=lambda t: t in CHALLENGERS)
        ch = next((t for t in names if t in CHALLENGERS), names[-1])
        cols.append((comp, names, ch))
        labels += [*names, f"{ch} share %"]
    header(ws, 4, labels + ["flag"])
    weeks = sorted({w for c in pairs.values() for t in c.values() for w in t})
    monthly = defaultdict(lambda: defaultdict(list))
    for i, wk in enumerate(weeks):
        r = 5 + i
        put(ws, r, 1, month_end(wk))
        put(ws, r, 2, wk)
        col = 3
        for comp, names, ch in cols:
            vals = [pairs[comp][t].get(wk) for t in names]
            for j, v in enumerate(vals):
                put(ws, r, col + j, v)
            if all(v is not None for v in vals) and sum(vals) > 0:
                share = 100 * pairs[comp][ch][wk] / sum(vals)
                put(ws, r, col + len(names), share, "0.0")
                if wk not in partial:
                    monthly[month_end(wk)][comp].append(share)
            col += len(names) + 1
        if wk in partial:
            put(ws, r, col, "partial_week")
    mc = len(labels) + 3
    ws.cell(row=3, column=mc, value="Monthly average share of pair (%), full weeks only").font = BLOCK
    header(ws, 4, ["month"] + [f"{ch} share %" for _, _, ch in cols], mc)
    for i, (m, by) in enumerate(sorted(monthly.items())):
        put(ws, 5 + i, mc, m)
        for j, (comp, _, _) in enumerate(cols):
            if by.get(comp):
                put(ws, 5 + i, mc + 1 + j, statistics.mean(by[comp]), "0.0")
    widths(ws, 12, 12, mc + len(cols))
    ws.freeze_panes = "C5"


# Vend's own brand in each country's group, for the "share of group" column.
OWN_BRAND = {"NO": ["FINN"], "SE": ["Blocket"], "DK": ["DBA", "Bilbasen"], "FI": ["Tori", "Oikotie"]}


def sheet_search_interest(wb, rows: list[dict]):
    ws = wb.create_sheet("Search interest")
    title(ws, "Google Trends — monthly search interest for the brands in each country",
          "From the google-traffic repo, refreshed on the 2nd of each month. Each country is ONE Trends "
          "request: its topics are relative to each other (the group's peak month = 100) and never compare "
          "across countries. Every refresh rescales the whole history. Own share = Vend's brand(s) / the "
          "group excluding ChatGPT.")
    if not rows:
        ws["A4"] = ("No data yet: google-traffic writes data/google_trends_monthly.csv after its export "
                    "workflow has run on main, and the build has to be able to clone that repo.")
        return
    by = defaultdict(lambda: defaultdict(dict))
    for x in rows:
        by[x["country"]][x["topic"]][d(x["month"])] = float(x["index_value"])
    months = sorted({m for c in by.values() for t in c.values() for m in t})
    labels, cols = ["month"], []
    for c in sorted(by, key=lambda c: ["NO", "SE", "DK", "FI"].index(c) if c in ("NO", "SE", "DK", "FI") else 9):
        topics = sorted(by[c], key=lambda t: (t not in OWN_BRAND.get(c, []), t == "ChatGPT", t))
        cols.append((c, topics))
        labels += [f"{c} {t}" for t in topics] + [f"{c} own share %", f"{c} own share y/y pp"]
    header(ws, 4, labels)
    share = defaultdict(dict)
    for c, topics in cols:
        for m in months:
            own = [by[c][t].get(m) for t in topics if t in OWN_BRAND.get(c, [])]
            grp = [by[c][t].get(m) for t in topics if t != "ChatGPT"]
            if own and all(v is not None for v in grp) and sum(grp) > 0:
                share[c][m] = 100 * sum(own) / sum(grp)
    for i, m in enumerate(months):
        put(ws, 5 + i, 1, month_end(m))
        col = 2
        for c, topics in cols:
            for j, t in enumerate(topics):
                put(ws, 5 + i, col + j, by[c][t].get(m), "0.0")
            sh = share[c].get(m)
            prev = share[c].get(date(m.year - 1, m.month, 1))
            put(ws, 5 + i, col + len(topics), sh, "0.0")
            put(ws, 5 + i, col + len(topics) + 1, sh - prev if sh is not None and prev is not None else None, "0.0")
            col += len(topics) + 2
    widths(ws, 12, 13, len(labels))
    ws.freeze_panes = "B5"


# ------------------------------------------------------------------ external statistics

def series_map(ext: list[dict]) -> dict[tuple, dict[date, float]]:
    out = defaultdict(dict)
    for r in ext:
        out[(r["series"], r["country"])][d(r["date"])] = float(r["value"])
    return out


def rolling(s: dict[date, float], m: date, n: int):
    """Sum of the n months ending at m; None unless all n are present."""
    vals, y, mo = [], m.year, m.month
    for _ in range(n):
        v = s.get(month_end(date(y, mo, 1)))
        if v is None:
            return None
        vals.append(v)
        y, mo = (y - 1, 12) if mo == 1 else (y, mo - 1)
    return sum(vals)


def yoy(now, then):
    return None if now is None or not then else now / then - 1


def prev_year(m: date) -> date:
    return month_end(date(m.year - 1, m.month, 1))


def monthly_block(ws, s_by_label: list[tuple[str, dict]], months: list[date], start_col: int, top: int):
    """Tracker layout: level, then R3M, R12M, y/y, R3M y/y, R12M y/y per series."""
    groups = [("Monthly", lambda s, m: s.get(m), NUM),
              ("R3M", lambda s, m: rolling(s, m, 3), NUM),
              ("R12M", lambda s, m: rolling(s, m, 12), NUM),
              ("y/y", lambda s, m: yoy(s.get(m), s.get(prev_year(m))), PCT),
              ("R3M y/y", lambda s, m: yoy(rolling(s, m, 3), rolling(s, prev_year(m), 3)), PCT),
              ("R12M y/y", lambda s, m: yoy(rolling(s, m, 12), rolling(s, prev_year(m), 12)), PCT)]
    col = start_col
    for gname, fn, fmt in groups:
        ws.cell(row=top, column=col, value=gname).font = BLOCK
        header(ws, top + 1, [lab for lab, _ in s_by_label], col)
        for i, m in enumerate(months):
            for j, (_, s) in enumerate(s_by_label):
                put(ws, top + 2 + i, col + j, fn(s, m), fmt)
        col += len(s_by_label) + 1
    return col


def seasonal_block(ws, label: str, s: dict[date, float], top: int, col: int, years_back: int = 4):
    """Jan-Dec across, one row per year, plus the 5-year average the reports chart."""
    if not s:
        return top
    last_y = max(s).year
    ws.cell(row=top, column=col, value=label).font = BLOCK
    header(ws, top + 1, ["Year"] + MONTHS, col)
    r = top + 2
    for y in range(last_y - years_back, last_y + 1):
        put(ws, r, col, y)
        for mi in range(1, 13):
            put(ws, r, col + mi, s.get(month_end(date(y, mi, 1))), NUM)
        r += 1
    put(ws, r, col, f"{last_y - 5}-{last_y - 1} avg")
    for mi in range(1, 13):
        vals = [s.get(month_end(date(y, mi, 1))) for y in range(last_y - 5, last_y)]
        if all(v is not None for v in vals):
            put(ws, r, col + mi, statistics.mean(vals), NUM)
    r += 1
    put(ws, r, col, f"{last_y} y/y")
    for mi in range(1, 13):
        put(ws, r, col + mi, yoy(s.get(month_end(date(last_y, mi, 1))),
                                 s.get(month_end(date(last_y - 1, mi, 1)))), PCT)
    return r + 2


def months_between(series: list[dict], since: date) -> list[date]:
    ds = sorted({m for s in series for m in s if m >= since})
    return ds


def sheet_cars_market(wb, sm):
    ws = wb.create_sheet("Cars market")
    title(ws, "Car market — used car sales and new passenger car registrations (monthly)",
          "Used: Norway OFV (ownership changes), Sweden Vroom, Denmark Statistics Denmark BIL56 Ejerskift. "
          "New: OFV, Statistics Sweden, Statistics Denmark BIL51. R12M y/y is the LTM line in the reports. "
          "Source and fetch method per value: sheet external_data.")
    cs = [("NO", "Norway"), ("SE", "Sweden"), ("DK", "Denmark")]
    used = [(f"Used {n}", sm[("used_car_sales", c)]) for c, n in cs]
    new = [(f"New {n}", sm[("new_car_registrations", c)]) for c, n in cs]
    months = months_between([s for _, s in used + new], date(2011, 12, 1))
    ws.cell(row=4, column=1, value="Date").font = BLOCK
    for i, m in enumerate(months):
        put(ws, 6 + i, 1, m)
    ws.cell(row=3, column=2, value="USED CAR SALES").font = BLOCK
    nxt = monthly_block(ws, used, months, 2, 4)
    ws.cell(row=3, column=nxt + 1, value="NEW CAR REGISTRATIONS").font = BLOCK
    monthly_block(ws, new, months, nxt + 1, 4)
    widths(ws, 12, 11, 60)
    ws.freeze_panes = "B6"


def sheet_homes_market(wb, sm):
    ws = wb.create_sheet("Homes market")
    title(ws, "Homes market Norway — used homes listed and sold (Eiendom Norge, monthly)",
          "Source: Eiendom Norge, FINN and Eiendomsverdi AS. New months are read from Eiendom Norge's "
          "monthly press release. Days to sell is the national average from the same release, "
          "history from December 2024. "
          "Seasonal blocks on the right are the 'homes added for sale' chart in the reports.")
    listed, sold = sm[("homes_listed", "NO")], sm[("homes_sold", "NO")]
    net = {m: listed[m] - sold[m] for m in listed if m in sold}
    months = months_between([listed, sold], date(2003, 1, 1))
    ws.cell(row=4, column=1, value="Date").font = BLOCK
    for i, m in enumerate(months):
        put(ws, 6 + i, 1, m)
        put(ws, 6 + i, 2, net.get(m), NUM)
    ws.cell(row=4, column=2, value="Level").font = BLOCK
    header(ws, 5, ["Listed - sold"], 2)
    days = sm[("homes_days_to_sell", "NO")]
    nxt = monthly_block(ws, [("Listed", listed), ("Sold", sold)], months, 4, 4)
    # An average, so no rolling sums: the level and the change on a year, in days.
    ws.cell(row=4, column=nxt, value="Days to sell").font = BLOCK
    header(ws, 5, ["Average", "Chg y/y, days"], nxt)
    for i, m in enumerate(months):
        d0, d1 = days.get(m), days.get(prev_year(m))
        put(ws, 6 + i, nxt, d0, NUM)
        put(ws, 6 + i, nxt + 1, d0 - d1 if d0 is not None and d1 is not None else None, NUM)
    nxt += 3
    top = seasonal_block(ws, "Homes listed for sale, by month", listed, 4, nxt + 1)
    top = seasonal_block(ws, "Homes sold, by month", sold, top, nxt + 1)
    seasonal_block(ws, "Average days to sell, by month", days, top, nxt + 1)
    widths(ws, 12, 11, nxt + 14)
    ws.freeze_panes = "B6"


def sheet_jobs_market(wb, sm):
    ws = wb.create_sheet("Jobs market")
    title(ws, "Jobs market Norway — new vacancies (NAV, monthly) and FINN job positions y/y",
          "NAV: 'Tilgang ledige stillinger, i alt' (STIL020), fetched from nav.no. FINN y/y: the change in "
          "published job positions FINN reports in its monthly press release; positions, not the paid "
          "listings that drive Vend's revenue.")
    nav, finn = sm[("job_vacancies_new", "NO")], sm[("finn_job_positions_yoy", "NO")]
    months = months_between([nav], date(2018, 1, 1))
    ws.cell(row=4, column=1, value="Date").font = BLOCK
    for i, m in enumerate(months):
        put(ws, 6 + i, 1, m)
        put(ws, 6 + i, 2, finn.get(m), PCT)
    ws.cell(row=4, column=2, value="FINN").font = BLOCK
    header(ws, 5, ["FINN positions y/y"], 2)
    nxt = monthly_block(ws, [("NAV new vacancies", nav)], months, 4, 4)
    seasonal_block(ws, "NAV new vacancies, by month", nav, 4, nxt + 1)
    widths(ws, 12, 13, nxt + 14)
    ws.freeze_panes = "B6"


STOCK_LABELS = {
    ("finn.no", "real_estate_homes_all"): "finn.no homes for sale, ALL (used + new builds)",
    ("finn.no", "mobility_cars_all"): "finn.no cars for sale, all sellers",
    ("finn.no", "jobs_positions"): "finn.no job positions",
    ("blocket.se", "mobility_cars_all"): "blocket.se cars, all sellers",
    ("blocket.se", "mobility_cars_dealer"): "blocket.se cars, dealers (to 2022-10)",
    ("blocket.se", "mobility_cars_private"): "blocket.se cars, private (to 2022-10)",
    ("hjem.no", "real_estate_homes"): "hjem.no homes for sale",
    ("drive.no", "mobility_cars_all"): "drive.no cars",
}


def sheet_stock_history(wb, stock: list[dict]):
    ws = wb.create_sheet("Stock history")
    title(ws, "Live stock since 2014 — monthly average of the counts typed into the old tracker",
          "Year x month, thousands. History only (ends 2026-08): the scraper sheets carry the series on, "
          "but on different definitions (finn homes there are USED only; cars are split dealer / private), "
          "so read each block's own y/y and do not splice it onto Monthly without checking the overlap.")
    by = defaultdict(lambda: defaultdict(list))
    for x in stock:
        day = d(x["date"])
        by[(x["site"], x["series"])][(day.year, day.month)].append(float(x["value"]))
    r = 4
    for key, label in STOCK_LABELS.items():
        cells = {k: statistics.mean(v) / 1000 for k, v in by.get(key, {}).items()}
        if not cells:
            continue
        ws.cell(row=r, column=1, value=label).font = BLOCK
        header(ws, r + 1, ["Year"] + MONTHS + [""] + [f"{m} y/y" for m in MONTHS])
        r += 2
        for y in range(min(k[0] for k in cells), max(k[0] for k in cells) + 1):
            put(ws, r, 1, y)
            for mi in range(1, 13):
                put(ws, r, 1 + mi, cells.get((y, mi)), "0.0")
                put(ws, r, 14 + mi, yoy(cells.get((y, mi)), cells.get((y - 1, mi))), PCT)
            r += 1
        r += 1
    widths(ws, 14, 8.5, 26)
    ws.freeze_panes = "B4"


# ------------------------------------------------------------------ calibration, position, splice

K = lambda site, vertical, segment, metric="new_listings": (site, vertical, segment, metric)

# label, scraped series summed, (reported metric, reported segment), note
MOB = "cars + other mobility"
CALIBRATION = [
    ("finn.no mobility, professional", [K("finn.no", "mobility_cars", "dealer"), K("finn.no", "mobility_other", "dealer")],
     ("ads_mobility", "Norway Professional"), f"{MOB}, dealers"),
    ("finn.no cars only, professional", [K("finn.no", "mobility_cars", "dealer")],
     ("ads_mobility", "Norway Professional"), "cars only, dealers (reported covers all mobility)"),
    ("finn.no mobility, private", [K("finn.no", "mobility_cars", "private"), K("finn.no", "mobility_other", "private")],
     ("ads_mobility", "Norway Private"), f"{MOB}, private"),
    ("finn.no cars only, private", [K("finn.no", "mobility_cars", "private")],
     ("ads_mobility", "Norway Private"), "cars only, private (reported covers all mobility)"),
    ("blocket.se mobility, professional", [K("blocket.se", "mobility_cars", "dealer"), K("blocket.se", "mobility_other", "dealer")],
     ("ads_mobility", "Sweden Professional (like-for-like, excl. spare parts/accessories)"), f"{MOB}, dealers"),
    ("blocket.se cars only, professional", [K("blocket.se", "mobility_cars", "dealer")],
     ("ads_mobility", "Sweden Professional (like-for-like, excl. spare parts/accessories)"),
     "cars only, dealers (reported covers all mobility)"),
    ("blocket.se mobility, private", [K("blocket.se", "mobility_cars", "private"), K("blocket.se", "mobility_other", "private")],
     ("ads_mobility", "Sweden Private (like-for-like, excl. spare parts/accessories)"), f"{MOB}, private"),
    ("blocket.se cars only, private", [K("blocket.se", "mobility_cars", "private")],
     ("ads_mobility", "Sweden Private (like-for-like, excl. spare parts/accessories)"),
     "cars only, private (reported covers all mobility)"),
    ("finn.no residential for sale", [K("finn.no", "real_estate_homes", "")],
     ("naa_residential_for_sale", "Residential for sale"), "used homes, finn's published-today counter"),
    ("finn.no real estate total", [K("finn.no", "real_estate_homes", ""), K("finn.no", "real_estate_other", "")],
     ("naa_total", "Norway total excl. new construction"), "used homes + leisure, plots, abroad, rentals"),
    ("finn.no jobs", [K("finn.no", "jobs_listings", "")],
     ("naa_jobs", "Jobs Norway total (sourced ads not included)"), "job ads, finn's published-today counter"),
    ("hemnet.se published listings", [K("hemnet.se", "real_estate_homes", "")],
     ("published_listings", "Published listings during the quarter"), "for-sale; the scraped series ends 2026-10-25"),
]
BY_LABEL = {c[0]: c[1] for c in CALIBRATION}
FIRST_SEEN = "finn.no used homes, first seen"
EST_NOTE = ""
ANCHORED = "finn.no residential for sale, thin months anchored on Eiendom Norge"
ANCHORED_TOTAL = "finn.no real estate total, homes anchored on Eiendom Norge"
EN_LISTED = "Eiendom Norge homes listed (official, monthly)"
HOMES = [K("finn.no", "real_estate_homes", "")]
OTHER_RE = [K("finn.no", "real_estate_other", "")]

# pre-silent letter series (vertical, segment) -> the scraped new listings it is read against
PRE_SILENT = [
    (("Mobility", "Norway Professional"), "finn.no mobility, professional"),
    (("Mobility", "Norway Professional"), "finn.no cars only, professional"),
    (("Mobility", "Norway Private"), "finn.no mobility, private"),
    (("Mobility", "Norway Private"), "finn.no cars only, private"),
    (("Mobility", "Sweden Professional"), "blocket.se mobility, professional"),
    (("Mobility", "Sweden Professional"), "blocket.se cars only, professional"),
    (("Mobility", "Sweden Private"), "blocket.se mobility, private"),
    (("Mobility", "Sweden Private"), "blocket.se cars only, private"),
    (("Real Estate", "Norway Residential for sale"), "finn.no residential for sale"),
    (("Real Estate", "Norway Residential for sale"), ANCHORED),
    (("Real Estate", "Norway Residential for sale"), FIRST_SEEN),
    (("Real Estate", "Norway Residential for sale"), EN_LISTED),
    (("Real Estate", "Norway Total"), "finn.no real estate total"),
    (("Real Estate", "Norway Total"), ANCHORED_TOTAL),
    (("Jobs", "Norway Total"), "finn.no jobs"),
]


def first_seen_runs(src: Path) -> list[tuple]:
    """finn used homes seen for the first time in each weekly crawl, as
    [(previous run date, run date, count)]. From finn-bolig-packages:
    package_mix_new.csv when it is there (it marks partial runs), else the
    geo grid of new listings. A run after a gap of more than 8 days, or one
    marked unusable, is left out: what was listed and sold inside the gap was
    never seen."""
    data = src / "finn-bolig-packages" / "data"
    rows = []
    if (data / "package_mix_new.csv").exists():
        for x in read_csv(data / "package_mix_new.csv"):
            rows.append((d(x["run_date"]), float(x["days_since_prev"] or 7), int(float(x["total_new"])),
                         x.get("usable", "yes") == "yes"))
    elif (data / "geo_zone_new_history.csv").exists():
        tot = defaultdict(int)
        for x in read_csv(data / "geo_zone_new_history.csv"):
            tot[x["run_date"]] += int(float(x["total_count"]))
        prev = None
        for day in sorted(tot):
            rows.append((d(day), float((d(day) - prev).days) if prev else 7.0, tot[day], True))
            prev = d(day)
    return [(run - timedelta(days=round(span)), run, n) for run, span, n, ok in rows if ok and span <= 8]


def en_listed(ext: list[dict]) -> dict:
    """{(year, month): homes listed} from Eiendom Norge's monthly release."""
    return {(d(x["date"]).year, d(x["date"]).month): float(x["value"]) for x in ext
            if x["country"] == "NO" and x["series"] == "homes_listed" and x["value"] not in ("", None)}


def flow_for(label: str, series: dict, first_seen: list[tuple], en: dict):
    """label -> a function (first day, last day) -> (total, valid days, days).
    Periods are whole months (a quarter, or a letter's two months)."""
    def as_days(fn):
        # the anchored estimators count months; show the days of the period as covered
        def run(a, b):
            tot, _, _ = fn(a, b)
            days = b.toordinal() - a.toordinal() + 1
            return (tot, days if tot is not None else 0, days)
        return run
    if label == FIRST_SEEN:
        return lambda a, b: vm.interval_flow(first_seen, a, b)
    if label == EN_LISTED:
        return lambda a, b: vm.monthly_sum(en, a, b)
    homes = vm.combine(series, HOMES)
    if label == ANCHORED:
        return as_days(lambda a, b: vm.anchored_flow(homes, en, a, b))
    if label == ANCHORED_TOTAL:
        other = vm.combine(series, OTHER_RE)

        def total(a, b):
            h, o = vm.anchored_flow(homes, en, a, b)[0], vm.period_flow(other, a, b)
            ok = h is not None and o[0] is not None and o[1] / o[2] >= 0.6
            return (h + o[0] if ok else None, 0, 0)
        return as_days(total)
    s = vm.combine(series, BY_LABEL[label])
    return lambda a, b: vm.period_flow(s, a, b)


def sheet_pre_silent(wb, rows: list[dict], series: dict, first_seen: list[tuple], en: dict):
    ws = wb.create_sheet("Pre-silent volumes")
    title(ws, "Vend's pre-silent newsletters: the first two months of each quarter, combined",
          "As reported about two weeks before quarter end (facts/pre_silent.csv, read from vend.com). Ads in "
          "thousands, GMV in millions of the local currency, y/y in %. Definitions change between letters: "
          "the note column of the data rows below carries each figure's footnote.")
    if not rows:
        ws["A4"] = "No data yet: fetch_pre_silent.py has not run."
        return
    periods = sorted({(x["period_start"], x["period_end"], x["quarter"]) for x in rows})
    by = {(x["vertical"], x["metric"], x["segment"], x["quarter"]): x for x in rows}
    keys = list(dict.fromkeys((x["vertical"], x["metric"], x["segment"], x["unit"])
                              for x in sorted(rows, key=lambda x: x["period_end"], reverse=True)))
    order = ["Mobility", "Real Estate", "Jobs", "Recommerce"]
    keys.sort(key=lambda k: order.index(k[0]) if k[0] in order else 9)
    ws.cell(row=3, column=5, value="Reported").font = BLOCK
    ws.cell(row=3, column=5 + len(periods), value="y/y %").font = BLOCK
    label = lambda p: f"{d(p[0]):%b}-{d(p[1]):%b %Y}"
    header(ws, 4, ["vertical", "metric", "segment", "unit", *[label(p) for p in periods],
                   *[label(p) for p in periods]])
    r = 5
    for k in keys:
        vals = [*k]
        for field in ("value", "yoy_pct"):
            vals += [float(by[(*k[:3], p[2])][field]) if (*k[:3], p[2]) in by and by[(*k[:3], p[2])][field] != ""
                     else None for p in periods]
        for j, v in enumerate(vals):
            put(ws, r, 1 + j, v, "0.0" if j >= 4 + len(periods) else NUM if j >= 4 else None)
        r += 1
    r += 2
    ws.cell(row=r, column=1, value="Scraped new listings over the same two months").font = BLOCK
    ws.cell(row=r + 1, column=1, value=(EST_NOTE + " " if EST_NOTE else "") + "Scraped = the days in the period, a missing day filled with the mean of the "
            "same weekday; it counts renewals and bumps, so the ratio sits above 1. Reported mobility covers all "
            "vehicles: 'cars only' shows how much of it the cars are. 'First seen' counts homes new in each weekly "
            "crawl, so renewals are out. 'Anchored' replaces a month with a hole in it by Eiendom Norge's homes "
            "listed that month x the scraped / Eiendom Norge ratio of the three full months before it (finn's "
            "real estate pages were blocked 2-16 Nov 2026). Eiendom Norge's own count is shown too: it is built on "
            "finn's listings and sits within a few percent of the reported figure. A stable ratio from letter to letter means the scrape tracks the reported "
            "volume. Blank under 60% day coverage. The change columns compare each letter with the one before "
            "(a different season, so read reported against scraped, not the change itself); a gap inside the "
            "rounding band is not a miss. Compare with the quarterly ratios on Volume calibration.").font = SUB
    r += 2
    header(ws, r, ["scraped series", "reported segment", "period", "reported", "reported y/y %", "scraped", "valid days", "days",
                   "scraped / reported", "reported change vs previous letter", "scraped change vs previous letter",
                   "scraped - reported (pp)", "rounding in reported change (+/- pp)"])
    r += 1
    for (vertical, segment), slabel in PRE_SILENT:
        flow, prev = flow_for(slabel, series, first_seen, en), None
        for p in periods:
            x = by.get((vertical, "New approved ads", segment, p[2]))
            if not x:
                prev = None
                continue
            tot, n, days = flow(d(p[0]), d(p[1]))
            if tot is None:
                prev = None
                continue
            rep = float(x["value"]) * 1000
            ok = n / days >= 0.6 and rep > 0
            ratio = tot / rep if ok else None
            # change against the letter before, only when both periods are covered
            rc = rep / prev[0] - 1 if ok and prev else None
            sc = tot / prev[1] - 1 if ok and prev else None
            # the letter rounds to whole thousands: half a thousand either way at each end
            band = (500 / rep + 500 / prev[0]) * (1 + rc) * 100 if ok and prev else None
            vals = [slabel, segment, label(p), rep, float(x["yoy_pct"]) if x["yoy_pct"] != "" else None,
                    tot, n, days, ratio, rc, sc, (sc - rc) * 100 if rc is not None else None, band]
            for j, v in enumerate(vals):
                put(ws, r, 1 + j, v, NUM if j in (3, 5) else "0.0" if j in (4, 11, 12) else "0.00" if j == 8
                    else PCT if j in (9, 10) else None)
            prev = (rep, tot) if ok else None
            r += 1
        r += 1
    r += 1
    ws.cell(row=r, column=1, value="All rows as stored").font = BLOCK
    cols = ["quarter", "period_start", "period_end", "vertical", "metric", "segment", "value", "unit", "yoy_pct",
            "note", "published", "source_url"]
    header(ws, r + 1, cols)
    for i, x in enumerate(rows):
        for j, c in enumerate(cols):
            v = x[c]
            if c in ("value", "yoy_pct"):
                v = float(v) if v != "" else None
            elif c in ("period_start", "period_end", "published"):
                v = d(v) if v else None
            put(ws, r + 2 + i, 1 + j, v)
    widths(ws, 14, 13, 4 + 2 * len(periods))
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 28
    ws.column_dimensions["C"].width = 30
    ws.freeze_panes = "E5"


L = lambda site, vertical, segment: (site, vertical, segment, "listings")
# market, Vend's (or the incumbent's) site first
POSITION = [
    ("Norway, used homes", [("finn.no", [L("finn.no", "real_estate_homes", "")]),
                            ("hjem.no", [L("hjem.no", "real_estate_homes", "")])]),
    ("Sweden, dealer cars", [("blocket.se", [L("blocket.se", "mobility_cars", "dealer")]),
                             ("tradera.com", [L("tradera.com", "mobility_cars", "dealer")])]),
    ("Sweden, private cars", [("blocket.se", [L("blocket.se", "mobility_cars", "private")]),
                              ("tradera.com", [L("tradera.com", "mobility_cars", "private")])]),
    ("Denmark, dealer cars", [("bilbasen.dk", [L("bilbasen.dk", "mobility_cars", "dealer")]),
                              ("bilhandel.dk", [L("bilhandel.dk", "mobility_cars", "dealer")])]),
    ("Denmark, private cars", [("bilbasen.dk", [L("bilbasen.dk", "mobility_cars", "private")]),
                               ("bilhandel.dk", [L("bilhandel.dk", "mobility_cars", "private")])]),
    ("Finland, used homes", [("oikotie.fi", [L("oikotie.fi", "real_estate_homes", "")]),
                             ("etuovi.com", [L("etuovi.com", "real_estate_homes", "")])]),
]

# old tracker series -> the scraper series that should continue it
SPLICE = [
    ("finn.no cars, all sellers", ("finn.no", "mobility_cars_all"),
     [L("finn.no", "mobility_cars", "dealer"), L("finn.no", "mobility_cars", "private")]),
    ("finn.no homes, ALL against scraper USED only", ("finn.no", "real_estate_homes_all"),
     [L("finn.no", "real_estate_homes", "")]),
    ("finn.no homes, ALL against scraper used + new builds", ("finn.no", "real_estate_homes_all"),
     [L("finn.no", "real_estate_homes", ""), L("finn.no", "real_estate_homes_new", "")]),
    ("finn.no job positions", ("finn.no", "jobs_positions"), [L("finn.no", "jobs_positions", "")]),
    ("blocket.se cars, all sellers", ("blocket.se", "mobility_cars_all"),
     [L("blocket.se", "mobility_cars", "dealer"), L("blocket.se", "mobility_cars", "private")]),
    ("hjem.no homes", ("hjem.no", "real_estate_homes"), [L("hjem.no", "real_estate_homes", "")]),
]


def sheet_calibration(wb, series: dict, kpis: list[dict], first_seen: list[tuple], en: dict):
    ws = wb.create_sheet("Volume calibration")
    title(ws, "Scraped new listings against reported volumes, per quarter",
          (EST_NOTE + " " if EST_NOTE else "") + "Scraped = the days in the quarter, a missing day filled with the mean of the same weekday, so gaps "
          "neither shrink nor tilt it. The scrape counts every ad published that day, renewals and bumps included, "
          "so the ratio sits above 1. Reported mobility covers all vehicles; the 'cars only' rows show the cars' part "
          "of it. 'First seen' counts homes new in each weekly crawl (renewals out). What matters is "
          "whether it is STABLE: then the scrape's y/y can stand in for the reported volume's. Ratio is blank "
          "under 60% day coverage.")
    header(ws, 4, ["series", "quarter", "scraped new listings", "valid days", "days", "reported", "scraped / reported",
                   "ratio vs previous quarter", "reported series", "scraped series", "note"])
    r = 5
    quarters = sorted({vm.quarter(day) for day in vm.combine(series, HOMES)})
    res = ("naa_residential_for_sale", "Residential for sale")
    tot = ("naa_total", "Norway total excl. new construction")
    extra = {"finn.no residential for sale": [
                 (ANCHORED, res, "a month with a hole = Eiendom Norge homes listed x the scraped / EN ratio of the 3 full months before"),
                 (FIRST_SEEN, res, "homes new in each weekly crawl of finn-bolig-packages; from 2026-10"),
                 (EN_LISTED, res, "Eiendom Norge's monthly release, built on finn's listings; no renewals")],
             "finn.no real estate total": [
                 (ANCHORED_TOTAL, tot, "homes anchored as above + leisure, plots, abroad, rentals as scraped")]}
    entries = []
    for c in CALIBRATION:
        entries.append((c[0], vm.quarterly_flow(vm.combine(series, c[1])), c[2], c[3]))
        for label, rk, what in extra.get(c[0], []):
            fn = flow_for(label, series, first_seen, en)
            flows = {q: fn(*vm.quarter_bounds(q)) for q in quarters}
            entries.append((label, {q: v for q, v in flows.items() if v[0] is not None and v[1] / v[2] >= 0.3}, rk, what))
    for label, flows, (metric, segment), what in entries:
        rep = {k["period"]: float(k["value"]) * 1000 for k in kpis
               if k["metric"] == metric and k["segment"] == segment and "Q" in k["period"]
               and k["unit"].startswith("thousand")}
        rows = vm.calibrate(flows, rep)
        prev = None
        for x in rows:
            if x["scraped"] is None:
                continue
            drift = x["ratio"] / prev - 1 if x["ratio"] and prev else None
            vals = [label, x["quarter"], x["scraped"], x["valid_days"], x["days"], x["reported"], x["ratio"],
                    drift, segment, what, x["note"] or ("" if x["reported"] else "not reported yet")]
            for j, v in enumerate(vals):
                put(ws, r, 1 + j, v, NUM if j in (2, 5) else "0.00" if j == 6 else PCT if j == 7 else None)
            prev = x["ratio"] or prev
            r += 1
        r += 1
    widths(ws, 34, 13, 11)
    for col, w in (("I", 44), ("J", 40), ("K", 30)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A5"


def sheet_position(wb, series: dict, overlap: list[dict], private_se: list[dict]):
    ws = wb.create_sheet("Relative position")
    title(ws, "Relative position: share of live listings against the main competitor, monthly",
          "Monthly mean of the daily stock, for months both sites have at least 10 clean days. Share = the site's "
          "stock over the sum of the sites shown, not of the whole market. First site in each block is the "
          "incumbent. Search interest per pair is on the Google Trends sheet.")
    r = 4
    for market, members in POSITION:
        rows = vm.shares(series, members)
        if not rows:
            continue
        labels = list(rows[0]["stock"])
        ws.cell(row=r, column=1, value=market).font = BLOCK
        header(ws, r + 1, ["month"] + labels + [f"{x} share" for x in labels] + [f"{labels[0]} share, chg vs first month"])
        r += 2
        first = rows[0]["share"][labels[0]]
        for x in rows:
            y, m = x["month"]
            vals = [month_end(date(y, m, 1))] + [x["stock"][k] for k in labels] + [x["share"][k] for k in labels]
            vals.append(x["share"][labels[0]] - first)
            for j, v in enumerate(vals):
                put(ws, r, 1 + j, v, None if j == 0 else NUM if j <= len(labels) else PCT)
            r += 1
        r += 1
    if overlap:
        ws.cell(row=r, column=1, value="Norway, used homes: finn.no x hjem.no listings matched by address (monthly)").font = BLOCK
        cols = [("run_date", "run", None), ("finn_listings", "finn listings", NUM), ("hjem_listings", "hjem listings", NUM),
                ("listings_on_both", "on both", NUM), ("hjem_on_finn_pct", "% of hjem also on finn", "0.0"),
                ("finn_on_hjem_pct", "% of finn also on hjem", "0.0"), ("hjem_only_listings", "hjem only", NUM),
                ("large_on_hjem_pct", "finn Large on hjem %", "0.0"), ("medium_on_hjem_pct", "finn Medium on hjem %", "0.0"),
                ("small_on_hjem_pct", "finn Small on hjem %", "0.0")]
        header(ws, r + 1, [c[1] for c in cols])
        r += 2
        for x in overlap:
            for j, (k, _, fmt) in enumerate(cols):
                v = x.get(k, "")
                put(ws, r, 1 + j, d(v) if k == "run_date" else (float(v) if v not in ("", None) else None), fmt)
            r += 1
        r += 1
    both = defaultdict(dict)
    for x in private_se:
        if x["site"] == "tradera.com+blocket.se":
            both[x["date"]][x["metric"]] = float(x["value"])
    if both:
        ws.cell(row=r, column=1, value="Sweden, private cars: the same car on tradera.com and blocket.se (weekly census)").font = BLOCK
        ms = sorted({m for v in both.values() for m in v})
        header(ws, r + 1, ["week"] + ms)
        r += 2
        for day in sorted(both):
            put(ws, r, 1, d(day))
            for j, m in enumerate(ms):
                put(ws, r, 2 + j, both[day].get(m), "0.0" if "pct" in m else NUM)
            r += 1
    widths(ws, 14, 15, 11)
    ws.freeze_panes = "B4"


def sheet_splice(wb, series: dict, stock: list[dict]):
    ws = wb.create_sheet("Splice check")
    title(ws, "Can the old tracker's history be joined to the scraper series? Overlapping months, side by side",
          "Monthly means. Ratio = scraper / old tracker. A ratio near 1.00 that holds from month to month means the "
          "two measure the same thing and the old history can carry y/y for the scraper series; a ratio that is "
          "steady but not 1 can be rescaled; one that moves cannot be spliced.")
    old = defaultdict(lambda: defaultdict(list))
    for x in stock:
        day = d(x["date"])
        old[(x["site"], x["series"])][(day.year, day.month)].append(float(x["value"]))
    header(ws, 4, ["series", "month", "old tracker", "scraper", "scraper / old", "verdict"])
    r = 5
    for label, okey, keys in SPLICE:
        o = {ym: statistics.mean(v) for ym, v in old.get(okey, {}).items()}
        rows = vm.splice(o, vm.monthly_mean(vm.combine(series, keys), min_days=5))
        if not rows:
            continue
        ratios = [x["ratio"] for x in rows]
        spread = max(ratios) - min(ratios)
        mid = statistics.median(ratios)
        verdict = ("too few months" if len(rows) < 3 else
                   "splice as is" if spread <= 0.04 and abs(mid - 1) <= 0.03 else
                   f"rescale by {mid:.2f}" if spread <= 0.04 else "do not splice: ratio moves")
        for i, x in enumerate(rows):
            y, m = x["month"]
            for j, v in enumerate([label, month_end(date(y, m, 1)), x["old"], x["new"], x["ratio"],
                                   verdict if i == 0 else None]):
                put(ws, r, 1 + j, v, NUM if j in (2, 3) else "0.000" if j == 4 else None)
            r += 1
        r += 1
    widths(ws, 50, 14, 6)
    ws.column_dimensions["F"].width = 30
    ws.freeze_panes = "A5"


def sheet_external_data(wb, ext: list[dict]):
    ws = wb.create_sheet("external_data")
    cols = ["date", "country", "series", "value", "unit", "source", "source_url", "method", "fetched"]
    header(ws, 1, cols)
    for i, x in enumerate(ext):
        for j, c in enumerate(cols):
            v = x.get(c, "")
            put(ws, 2 + i, 1 + j, d(v) if c in ("date", "fetched") and v else float(v) if c == "value" else v)
    widths(ws, 12, 16, len(cols))
    ws.freeze_panes = "A2"


# ------------------------------------------------------------------ main

ORDER = ["Monthly", "QTD monthly avg", "QTD", "QoQ", "Charts Mobility", "Charts Real estate",
         "Charts Jobs", "Bilinfo weekly", "Bilinfo seasonal", "Bilinfo chart data",
         "Google Trends", "Search interest",
         "Cars market", "Homes market", "Jobs market", "Relative position", "Volume calibration", "Pre-silent volumes",
         "Stock history", "Splice check",
         "Coverage", "Notes", "Bilinfo notes", "Config", "data", "bilinfo_data", "raw",
         "external_data"]

BILINFO = {"Weekly": "Bilinfo weekly", "Seasonal": "Bilinfo seasonal",
           "Chart data": "Bilinfo chart data", "Notes": "Bilinfo notes", "data": "bilinfo_data"}

EXTRA_NOTES = [
    "",
    "Sheets added by vend-market-data build_market_data.py",
    "Bilinfo ...      - the bilinfo.dk weekly market report workbook, as its own builder makes it.",
    "Package mix and prices are in Price_data.xlsx (build_price_data.py), with reported ARPA.",
    "Google Trends    - weekly search interest per pair and the challenger's share of the pair.",
    "Pre-silent volumes - Vend's pre-silent newsletters (fetch_pre_silent.py): two-month ad volumes and GMV as reported, against the scrape.",
    "Search interest  - google-traffic repo: monthly brand index per country and Vend's share of the group.",
    "Cars market      - used car sales and new registrations, NO / SE / DK: level, R3M, R12M and y/y of each.",
    "Homes market     - Eiendom Norge homes listed, sold and average days to sell: the same, plus year x month blocks with the 5-year average.",
    "Jobs market      - NAV new vacancies and FINN job positions y/y.",
    "Relative position - share of live listings against the main competitor per market, plus the finn x hjem and tradera x blocket overlaps.",
    "Volume calibration - scraped new listings per quarter against the volumes Vend and Hemnet report (manual/reported_kpis.csv).",
    "Splice check     - the old tracker against the scraper series in the months both exist: whether history can be joined on.",
    "Stock history    - finn.no and blocket.se live stock back to 2014, from the old tracker (history only).",
    "external_data    - every external value with its source, and whether it was fetched (api) or typed in (seed, manual).",
    "External series are fetched by fetch_external.py (statistics APIs and monthly press releases); a month it misses is added by hand in manual/external.csv.",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", default=None, help="dir holding the source repo checkouts")
    ap.add_argument("--out", default="Market_data.xlsx")
    args = ap.parse_args()
    src = (Path(args.sources) if args.sources else ROOT / "sources").resolve()
    if not (src / "vend-scraper-v2").exists():
        src = ROOT.parent
    scraper = src / "vend-scraper-v2"
    if not (scraper / "build_workbook.py").exists():
        sys.exit(f"vend-scraper-v2 checkout not found under {src}")

    ext = read_csv(ROOT / "facts" / "external.csv")
    stock = read_csv(ROOT / "external" / "seed" / "stock_history.csv")

    with tempfile.TemporaryDirectory() as tmp:
        base, bil = Path(tmp) / "daily.xlsx", Path(tmp) / "bilinfo.xlsx"
        run_builder(scraper / "build_workbook.py", scraper / "data" / "daily_filtered.csv", base)
        run_builder(scraper / "build_bilinfo_workbook.py", scraper / "data" / "bilinfo_weekly.csv", bil)
        wb = load_workbook(base)
        bwb = load_workbook(bil)
        for old, new in BILINFO.items():
            copy_sheet(bwb[old], wb, new)

    sheet_trends(wb, read_csv(scraper / "data" / "google_trends.csv"))
    monthly_trends = src / "google-traffic" / "data" / "google_trends_monthly.csv"
    sheet_search_interest(wb, read_csv(monthly_trends) if monthly_trends.exists() else [])
    sm = series_map(ext)
    sheet_cars_market(wb, sm)
    sheet_homes_market(wb, sm)
    sheet_jobs_market(wb, sm)
    listings = read_csv(ROOT / "facts" / "listings.csv")
    series = vm.daily_series(listings)
    overlap_path = src / "finn-bolig-packages" / "data" / "hjem_overlap_history.csv"
    sheet_position(wb, series, read_csv(overlap_path) if overlap_path.exists() else [], listings)
    first_seen = first_seen_runs(src)
    en = en_listed(ext)
    # the volume sums read the flagged gap estimates; stock and position sheets stay as scraped
    est_path = ROOT / "facts" / "listings_estimates.csv"
    flows, added = vm.with_estimates(series, read_csv(est_path) if est_path.exists() else [])
    global EST_NOTE
    EST_NOTE = ("Includes estimated days from facts/listings_estimates.csv (counted as valid days): "
                + "; ".join(f"{k[0]} {k[1]} {n} days" for k, n in sorted(added.items()) if k[3] == "new_listings")
                + ". See manual/gap_estimates.csv for the method.") if added else ""
    sheet_calibration(wb, flows, read_csv(ROOT / "manual" / "reported_kpis.csv"), first_seen, en)
    ps_path = ROOT / "facts" / "pre_silent.csv"
    sheet_pre_silent(wb, read_csv(ps_path) if ps_path.exists() else [], flows, first_seen, en)
    sheet_stock_history(wb, stock)
    sheet_splice(wb, series, stock)
    sheet_external_data(wb, ext)

    notes = wb["Notes"]
    r = notes.max_row + 1
    for i, line in enumerate(EXTRA_NOTES):
        c = notes.cell(row=r + i, column=1, value=line)
        if i == 1:
            c.font = BLOCK
    wb["Config"].cell(row=wb["Config"].max_row + 2, column=1, value="Combined workbook built (UTC)")
    wb["Config"].cell(row=wb["Config"].max_row, column=2,
                      value=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"))

    wb._sheets.sort(key=lambda s: ORDER.index(s.title) if s.title in ORDER else len(ORDER))
    wb.active = 0
    wb.save(args.out)
    print(f"wrote {args.out}: {len(wb.sheetnames)} sheets")
    for n in wb.sheetnames:
        print(f"  {n:20} {wb[n].max_row} x {wb[n].max_column}")


if __name__ == "__main__":
    main()
