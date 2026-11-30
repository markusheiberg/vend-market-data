"""Everything in facts/, reference/ and events.csv as ONE Excel workbook.

    pip install openpyxl
    python build_workbook.py [--out vend_market_data.xlsx]

A reader's copy of this repo, nothing more: it reads the files build.py writes
and never recomputes a number. Two wide sheets (Weekly, Daily) put each series
on one row with dates across, for eyeballing and charting; every other sheet is
a source file as a filterable Excel table, unchanged.

The wide sheets apply the catalog's trend rules visibly rather than silently:

  * exclude:E## values are BLANKED and the cell tinted grey, with the event id
    in a cell comment. listings_weekly.csv has no quality_flag column, so the
    weekly-grain rows E02 and E09 cover would otherwise show their glitch
    values unmarked; the flags are looked up from listings.csv.
  * outlier (daily only) keeps the raw value, tinted orange: the upstream filter
    blanked it, and on a trending series it may be genuine (E16).
  * interpolated (bilinfo) keeps the value, tinted blue: fine for trends.

finn homes package rows carry their run date, not the Monday (CATALOG). Weekly
places them in their ISO week; when two runs share a week the later is kept,
the same rule build.py applies to two runs on one day.

Not part of the nightly build (build.yml is stdlib-only); the .xlsx is
gitignored.
"""

import argparse
import csv
import datetime as dt
import subprocess
from collections import defaultdict
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

ROOT = Path(__file__).resolve().parent

FILL_EXCLUDE = PatternFill("solid", fgColor="D9D9D9")
FILL_OUTLIER = PatternFill("solid", fgColor="FCE4D6")
FILL_INTERP = PatternFill("solid", fgColor="DDEBF7")
FILL_NOTE = PatternFill("solid", fgColor="FFF2CC")
FILL_HEAD = PatternFill("solid", fgColor="1F3864")
BOLD, WHITE = Font(bold=True), Font(bold=True, color="FFFFFF")

UNIT_FORMAT = {"pct": "0.0", "days": "0.0", "fraction": "0.00", "SEK": "#,##0"}
DEFAULT_FORMAT = "#,##0"

VERTICAL_ORDER = ["mobility_cars", "mobility_other", "real_estate_homes",
                  "real_estate_homes_incl_upcoming", "real_estate_homes_upcoming",
                  "real_estate_homes_new", "real_estate_other",
                  "jobs_positions", "jobs_listings"]

# The catalog's "rules that are easy to get wrong", attached to the rows they
# apply to. First match wins, so the most specific rule comes first.
NOTES = [
    (lambda k: k["metric"] == "package_sample_count",
     "SAMPLE, not a market count. Doubled 2026-07-20 (5% -> 10%, E07): use package_share for trends"),
    (lambda k: k["site"] == "tradera.com" and k["segment"] == "dealer",
     "Syndicated from Wayke since May 2026 (E18): never add to wayke.se. Excluded before 2026-05-13"),
    (lambda k: k["site"] == "hemnet.se" and k["vertical"] == "real_estate_homes_incl_upcoming",
     "NEW DEFINITION from 2026-11-19: for-sale + upcoming over hemnet's wider Apartments + Houses "
     "groups. Not comparable with real_estate_homes"),
    (lambda k: k["site"] == "hemnet.se" and k["vertical"] == "real_estate_homes",
     "Ends 2026-10-25 (hemnet redesign). 2026-10-06 to 10-25 ~16% high: already included upcoming"),
    (lambda k: k["site"] == "hemnet.se" and k["vertical"] == "real_estate_homes_upcoming",
     "Ends 2026-10-05: hemnet folded upcoming into the for-sale count"),
    (lambda k: k["site"] == "finn.no" and k["vertical"] == "real_estate_homes"
     and k["metric"] in ("listings", "new_listings"),
     "USED homes only, on purpose: the revenue signal. Do not add new builds by default"),
    (lambda k: k["vertical"] == "real_estate_homes_new",
     "New builds: context only. Do not add to used homes by default"),
    (lambda k: k["metric"] == "avg_days_to_sell",
     "Definition changed 2026-06-08 (41 -> 56, E17): use adj_days_to_sell"),
    (lambda k: k["metric"].startswith("implied_"),
     "Estimate from whole-day days-to-sell: read as a multi-week trend, not week to week"),
    (lambda k: k["metric"] == "median_days_since_published" and k["site"] == "blocket.se",
     "ESTIMATED from the ad-ID sequence (Blocket shows no publish date)"),
    (lambda k: k["metric"] == "median_days_since_renewed",
     "Time since published OR renewed: never compare with Tradera's days since published"),
    (lambda k: k["metric"] == "package_share" and k["vertical"] == "real_estate_homes",
     "Homes packages are large / medium / small (finn's Stor / Medium / Liten)"),
]

SERIES_COLS = ["country", "site", "vertical", "segment", "package", "metric", "unit"]

# Source files that become tables, in sheet order: (sheet, path, table name).
TABLES = [
    ("Listings (long)", "facts/listings.csv", "ListingsLong"),
    ("Weekly (long)", "facts/listings_weekly.csv", "WeeklyLong"),
    ("Private cars SE", "facts/private_cars_se.csv", "PrivateCarsSE"),
    ("Prices", "facts/prices.csv", "Prices"),
    ("Price changes", "facts/price_changes.csv", "PriceChanges"),
    ("Price list latest", "reference/price_list_latest.csv", "PriceListLatest"),
    ("Finn homes prices", "reference/finn_homes_package_prices.csv", "FinnHomesPrices"),
    ("Finn homes geo", "reference/finn_homes_geo_zone_latest.csv", "FinnHomesGeo"),
    ("News", "facts/news.csv", "News"),
    ("Events", "events.csv", "Events"),
]
DATE_COLS = {"date", "observed_date", "seen_date", "date_from", "date_to", "price_since"}


def read(rel):
    with open(ROOT / rel, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def monday(s):
    d = dt.date.fromisoformat(s)
    return d - dt.timedelta(days=d.weekday())


def note_for(k):
    return next((text for match, text in NOTES if match(k)), "")


def series_sort(k):
    v = k["vertical"]
    return (VERTICAL_ORDER.index(v) if v in VERTICAL_ORDER else len(VERTICAL_ORDER),
            k["country"], k["site"], k["segment"], k["metric"], k["package"])


def head(ws, row, values):
    for c, v in enumerate(values, 1):
        cell = ws.cell(row=row, column=c, value=v)
        cell.font, cell.fill = WHITE, FILL_HEAD
        cell.alignment = Alignment(vertical="center", wrap_text=isinstance(v, str))


def wide_sheet(wb, title, intro, cells, dates, flags):
    """cells: {series_key_tuple: {date: value}}; flags: {(key, date): flag}."""
    ws = wb.create_sheet(title)
    ws["A1"] = intro
    ws["A1"].font = BOLD
    ws["A2"] = ("Grey = excluded by an event (value blanked; see the cell comment and Events). "
                "Orange = upstream outlier, raw value kept. Blue = interpolated (bilinfo). "
                "Yellow Note = a rule that applies to the whole row.")
    hdr = [c.capitalize() for c in SERIES_COLS] + ["Note"] + dates
    head(ws, 4, hdr)
    first_date_col = len(SERIES_COLS) + 2
    for c in range(first_date_col, len(hdr) + 1):
        ws.cell(row=4, column=c).number_format = "yyyy-mm-dd"

    r = 5
    for key in sorted(cells, key=lambda t: series_sort(dict(zip(SERIES_COLS, t)))):
        k = dict(zip(SERIES_COLS, key))
        for c, v in enumerate(key, 1):
            ws.cell(row=r, column=c, value=v or None)
        note = note_for(k)
        if note:
            ws.cell(row=r, column=len(SERIES_COLS) + 1, value=note).fill = FILL_NOTE
        fmt = UNIT_FORMAT.get(k["unit"], DEFAULT_FORMAT)
        for c, d in enumerate(dates, first_date_col):
            flag = flags.get((key, d), "")
            v = cells[key].get(d)
            if v is None and not flag:
                continue
            cell = ws.cell(row=r, column=c)
            if flag.startswith("exclude"):
                cell.fill = FILL_EXCLUDE
                cell.comment = Comment(f"{flag}: value {v} blanked. See the Events sheet.", "build_workbook")
                continue
            cell.value, cell.number_format = v, fmt
            if flag == "outlier":
                cell.fill = FILL_OUTLIER
            elif flag == "interpolated":
                cell.fill = FILL_INTERP
        r += 1

    widths = [8, 22, 30, 9, 9, 28, 16, 60]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for c in range(first_date_col, len(hdr) + 1):
        ws.column_dimensions[get_column_letter(c)].width = 11
    ws.freeze_panes = ws.cell(row=5, column=first_date_col)
    ws.auto_filter.ref = f"A4:{get_column_letter(len(SERIES_COLS) + 1)}{max(r - 1, 4)}"
    return r - 5


def weekly(wb, listings, weekly_rows):
    # quality flags live only in listings.csv; weekly-grain rows are copied as-is
    flag_of = {}
    for row in listings:
        if row["grain"] == "weekly" and row["quality_flag"]:
            k = tuple(row[c] for c in SERIES_COLS)
            flag_of[(k, monday(row["date"]))] = row["quality_flag"]

    cells, chosen = defaultdict(dict), {}
    for row in weekly_rows:
        k, m = tuple(row[c] for c in SERIES_COLS), monday(row["date"])
        if (k, m) in chosen and chosen[(k, m)] >= row["date"]:
            continue                    # two finn homes runs in one week: keep the later
        chosen[(k, m)] = row["date"]
        cells[k][m] = float(row["value"]) if row["value"] != "" else None
    dates = sorted({m for v in cells.values() for m in v} | {m for _, m in flag_of})
    return wide_sheet(wb, "Weekly",
                      "Weekly - every series, one row each, ISO weeks across (Monday dates). "
                      "Daily series are the mean of their clean days; weekly series as reported.",
                      cells, dates, flag_of)


def daily(wb, listings):
    cells, flags = defaultdict(dict), {}
    for row in listings:
        if row["grain"] != "daily":
            continue
        k, d = tuple(row[c] for c in SERIES_COLS), dt.date.fromisoformat(row["date"])
        cells[k][d] = float(row["value"]) if row["value"] != "" else None
        if row["quality_flag"]:
            flags[(k, d)] = row["quality_flag"]
    dates = sorted({d for v in cells.values() for d in v})
    return wide_sheet(wb, "Daily",
                      "Daily - every daily-scraped series, one row each, scrape dates across (Oslo).",
                      cells, dates, flags)


def typed(col, values):
    """Convert a column to dates or numbers only when EVERY non-blank value parses."""
    present = [v for v in values if v != ""]
    if col in DATE_COLS:
        try:
            parsed = [dt.date.fromisoformat(v) for v in present]
            it = iter(parsed)
            return [next(it) if v != "" else None for v in values], "yyyy-mm-dd"
        except ValueError:
            pass
    try:
        parsed = [float(v) for v in present]
    except ValueError:
        return [v if v != "" else None for v in values], None
    it = iter(parsed)
    out = [(lambda x: int(x) if x.is_integer() else x)(next(it)) if v != "" else None
           for v in values]
    return out, None


def table_sheet(wb, title, rel, name):
    rows = read(rel)
    ws = wb.create_sheet(title)
    if not rows:
        ws["A1"] = f"{rel}: no rows"
        return 0
    cols = list(rows[0])
    columns = [typed(c, [r[c] for r in rows]) for c in cols]
    ws.append(cols)
    for i in range(len(rows)):
        ws.append([columns[j][0][i] for j in range(len(cols))])
    for j, (_, fmt) in enumerate(columns, 1):
        if fmt:
            for i in range(2, len(rows) + 2):
                ws.cell(row=i, column=j).number_format = fmt
        width = max(len(cols[j - 1]), *(len(str(rows[i][cols[j - 1]])) for i in range(min(len(rows), 200))))
        ws.column_dimensions[get_column_letter(j)].width = min(max(width + 2, 8), 60)
    tab = Table(displayName=name, ref=f"A1:{get_column_letter(len(cols))}{len(rows) + 1}")
    tab.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    ws.add_table(tab)
    ws.freeze_panes = "A2"
    return len(rows)


def readme(ws, counts, as_of, commit, built):
    ws.title = "README"
    lines = [
        ("Vend market data - everything in one workbook", "title"),
        (f"Built {built} from vend-market-data {commit}. Daily data up to {as_of}.", ""),
        ("A reader's copy: every number comes from the repo's files unchanged. "
         "Read Events before trusting a jump.", ""),
        ("", ""),
        ("Sheet", "head"),
    ]
    guide = {
        "Weekly": "every series on one row, ISO weeks across - the place to start",
        "Daily": "every daily-scraped series on one row, scrape dates across",
        "Listings (long)": "facts/listings.csv - every count series, one row per date, with quality_flag",
        "Weekly (long)": "facts/listings_weekly.csv - as the Weekly sheet, long, with valid_days",
        "Private cars SE": "facts/private_cars_se.csv - Tradera vs Blocket census, distributions by band",
        "Prices": "facts/prices.csv - price lists over time (new / changed / removed)",
        "Price changes": "facts/price_changes.csv - old, new, % change",
        "Price list latest": "reference/price_list_latest.csv - every tracked price today",
        "Finn homes prices": "reference/finn_homes_package_prices.csv - what finn charges per home listing",
        "Finn homes geo": "reference/finn_homes_geo_zone_latest.csv - used-home listings by zone and price band",
        "News": "facts/news.csv - finn and blocket B2B posts",
        "Events": "events.csv - outages, glitches, methodology breaks. Read before trusting a jump",
    }
    for sheet, desc in guide.items():
        lines.append((f"{sheet}\t{desc}  ({counts.get(sheet, 0):,} rows)", "row"))
    lines += [("", ""), ("Rules that are easy to get wrong (from CATALOG.md)", "head")]
    lines += [(f"- {t}", "") for t in [
        "For trends, keep quality_flag blank or interpolated. The Weekly and Daily sheets already "
        "blank excluded values (grey) and mark outliers (orange) and interpolation (blue).",
        "finn.no real_estate_homes is USED homes only, on purpose: the revenue signal. "
        "real_estate_homes_new is context; do not add them by default.",
        "Tradera dealer cars are syndicated from Wayke since May 2026 (E18): never add tradera.com "
        "dealer to wayke.se.",
        "Car package counts are a SAMPLE (is_sample = 1) and doubled on 2026-07-20 (5% -> 10%): "
        "use package_share for trends.",
        "Package names differ by vertical. Cars: premium / pluss / basis. Homes: large / medium / small.",
        "bilinfo days to sell changed definition on 2026-06-08: use adj_days_to_sell. The implied "
        "flows are estimates; read them over several weeks.",
        "Private car listing age is measured differently: Tradera exact, Blocket estimated from ad "
        "IDs. Compare Tradera with median_days_since_published, never _renewed.",
        "hemnet changed its page in 2026-10. real_estate_homes ends 2026-10-25 and runs ~16% high "
        "from 10-06; real_estate_homes_incl_upcoming (from 2026-11-19) is a different measure.",
        "leboncoin.fr's total segment overlaps dealer + private, and it is two manual points (E12).",
        "Weekly dates are Mondays. finn homes package rows carry their run date in the long sheets; "
        "the Weekly sheet places them in their week (two runs in week 2026-05-11: the later is kept).",
        "Prices are in the site's own currency (see the currency column) despite the price_*_nok "
        "names, and ex. VAT for finn. Price history starts 2026-07-12 (E08).",
    ]]
    for i, (text, kind) in enumerate(lines, 1):
        if kind == "row":
            sheet, desc = text.split("\t")
            ws.cell(row=i, column=1, value=sheet).font = BOLD
            ws.cell(row=i, column=2, value=desc)
            continue
        cell = ws.cell(row=i, column=1, value=text)
        if kind == "title":
            cell.font = Font(bold=True, size=14)
        elif kind == "head":
            cell.font = BOLD
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 110


def git_commit():
    try:
        return subprocess.run(["git", "-C", str(ROOT), "log", "-1", "--format=%h (%cI)"],
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "unknown commit"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="vend_market_data.xlsx")
    a = ap.parse_args()

    listings = read("facts/listings.csv")
    weekly_rows = read("facts/listings_weekly.csv")
    as_of = max(r["date"] for r in listings if r["grain"] == "daily")

    wb = Workbook()
    counts = {"Weekly": weekly(wb, listings, weekly_rows), "Daily": daily(wb, listings)}
    for title, rel, name in TABLES:
        counts[title] = table_sheet(wb, title, rel, name)
    readme(wb.worksheets[0], counts, as_of,
           git_commit(), dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
    wb.save(a.out)
    print(f"wrote {a.out}: data up to {as_of}")
    for sheet in ["Weekly", "Daily"] + [t for t, _, _ in TABLES]:
        print(f"  {sheet:<20} {counts[sheet]:>6,} rows")


if __name__ == "__main__":
    main()
