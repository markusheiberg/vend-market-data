"""External market statistics -> facts/external.csv.

Monthly series that put the scraped listing counts in context: new car
registrations and used car sales (NO, SE, DK), homes listed and sold in Norway,
new job vacancies in Norway. See CATALOG.md -> `facts/external.csv`.

Three kinds of input, merged in this order (later wins on the same
date/country/series):

  seed    external/seed/monthly_history.csv   history typed in by hand over the
                                              years, extracted once from the
                                              analyst's tracker workbook
  manual  external/manual.csv                 series with no open source; add a
                                              row a month by hand
  api     the fetchers below                  official open sources

Fetched automatically:
  OFV export.json (CC-BY-4.0)      new passenger cars, Norway, this year and last
  Statistics Denmark BIL51, BIL56  new passenger cars; used cars (Ejerskift)
  Statistics Sweden TK1001A        new passenger cars
  NAV STIL020 (monthly Excel)      new job vacancies, Norway, current year

NOT fetched, on purpose (stay seed + manual):
  Eiendom Norge   homes listed / sold. Its terms require written consent for
                  compiling the statistics, and its robots.txt shuts crawlers out.
  OFV used cars   ownership changes are behind OFV's subscription.
  Vroom           Swedish used car sales are a press release, not a data source.
  FINN            the y/y change in job positions FINN publishes each month.

A fetcher that fails prints a warning and keeps the rows already on file, so one
source being down never costs the others. Only complete months are written.

    python fetch_external.py            # fetch, merge, write facts/external.csv
    python fetch_external.py --offline  # seed + manual + what is already on file
"""
import argparse
import calendar
import csv
import io
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "facts" / "external.csv"
SEED = ROOT / "external" / "seed" / "monthly_history.csv"
MANUAL = ROOT / "external" / "manual.csv"

COLS = ["date", "country", "series", "value", "unit", "source", "source_url",
        "method", "fetched"]
UA = "vend-market-data/1.0 (official statistics, monthly)"
TIMEOUT = 60

# A series is STALE when its latest month is older than this many days. Monthly
# statistics land within about two weeks of month end, so a healthy series is
# never more than ~45 days behind its latest month end.
STALE_DAYS = 75


def month_end(y: int, m: int) -> str:
    return date(y, m, calendar.monthrange(y, m)[1]).isoformat()


def complete(y: int, m: int, today: date) -> bool:
    return (y, m) < (today.year, today.month)


def http(url: str, data: bytes | None = None) -> bytes:
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA})
    if data is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read()


def row(d, country, series, value, unit, source, url):
    return {"date": d, "country": country, "series": series,
            "value": f"{float(value):g}", "unit": unit, "source": source,
            "source_url": url, "method": "api"}


# ---------------------------------------------------------------- fetchers

OFV_URL = "https://ofv.no/api/statistikk/export.json"
OFV_MONTHS = ["jan", "feb", "mar", "apr", "mai", "jun", "jul", "aug", "sep",
              "okt", "nov", "des"]


def parse_ofv(payload: dict, today: date) -> list[dict]:
    pb = payload["data"]["personbiler"]
    this_y, prev_y = int(pb["thisYearLabel"]), int(pb["prevYearLabel"])
    out = []
    for m in pb["monthly"]:
        mi = OFV_MONTHS.index(m["label"].strip().lower()[:3]) + 1
        for y, key in ((this_y, "current"), (prev_y, "previous")):
            if m.get(key) is not None and complete(y, mi, today):
                out.append(row(month_end(y, mi), "NO", "new_car_registrations",
                               m[key], "cars", "OFV", "https://ofv.no/statistikk"))
    return out


def fetch_ofv(today):
    return parse_ofv(json.loads(http(OFV_URL)), today)


DST = "https://api.statbank.dk/v1/data/{table}/CSV?{q}"


def parse_dst(text: str, series: str, table: str, today: date) -> list[dict]:
    out = []
    for r in csv.DictReader(io.StringIO(text.lstrip("\ufeff")), delimiter=";"):
        y, m = int(r["TID"][:4]), int(r["TID"][5:])
        if r["INDHOLD"].strip().isdigit() and complete(y, m, today):
            out.append(row(month_end(y, m), "DK", series, r["INDHOLD"], "cars",
                           "Statistics Denmark", f"https://www.statbank.dk/{table}"))
    return out


def fetch_dst(today):
    new = http(DST.format(table="BIL51", q="EJER=1000&DRIV=20200&Tid=*")).decode("utf-8")
    # ENHED 620 = Ejerskift (ownership changes), the series the tracker has used
    # since 2011. 656 (Samlet brugtvognshandel) also counts re-registrations.
    used = http(DST.format(table="BIL56", q="ENHED=620&EJER=1000&DRIV=20200&Tid=*")).decode("utf-8")
    return (parse_dst(new, "new_car_registrations", "BIL51", today)
            + parse_dst(used, "used_car_sales", "BIL56", today))


SCB_URL = "https://api.scb.se/OV0104/v1/doris/sv/ssd/TK/TK1001/TK1001A/PersBilarDrivMedel"


def parse_scb(payload: dict, today: date) -> list[dict]:
    names = [c["code"] for c in payload["columns"]]
    ti = names.index("Tid")
    totals: dict[str, float] = {}
    for d in payload["data"]:
        v = d["values"][0]
        if v not in ("..", "", None):
            totals[d["key"][ti]] = totals.get(d["key"][ti], 0) + float(v)
    out = []
    for tid, v in sorted(totals.items()):
        y, m = int(tid[:4]), int(tid[5:])
        if complete(y, m, today):
            out.append(row(month_end(y, m), "SE", "new_car_registrations", v, "cars",
                           "Statistics Sweden", "https://www.statistikdatabasen.scb.se"))
    return out


def fetch_scb(today):
    # Whole country, every fuel (summed here: the table has no total row).
    q = {"query": [{"code": "Region", "selection": {"filter": "item", "values": ["00"]}}],
         "response": {"format": "json"}}
    return parse_scb(json.loads(http(SCB_URL, json.dumps(q).encode())), today)


NAV_PAGE = ("https://www.nav.no/no/nav-og-samfunn/statistikk/"
            "arbeidssokere-og-stillinger-statistikk/ledige-stillinger")
NAV_MONTHS = ["januar", "februar", "mars", "april", "mai", "juni", "juli",
              "august", "september", "oktober", "november", "desember"]


def nav_link(page_html: str) -> tuple[str, int]:
    """The monthly 'Kilde' time series (STIL020). Its URL changes every month,
    so it is read off the page; the year is the YYYYMM prefix of the file name."""
    for href in re.findall(r'href="(/_/attachment/download/[^"]+)"', page_html):
        name = urllib.parse.unquote(href.rsplit("/", 1)[-1])
        m = re.match(r"(\d{4})\d{2}_STIL020.*\.xlsx$", name)
        if m:
            return "https://www.nav.no" + href, int(m.group(1))
    raise ValueError("no STIL020 .xlsx link on the NAV page (page layout changed?)")


def parse_nav(xlsx: bytes, year: int, today: date) -> list[dict]:
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(xlsx), read_only=True, data_only=True)
    ws = next(w for w in wb.worksheets if "antall" in w.title.lower())
    grid = [list(r) for r in ws.iter_rows(values_only=True)]
    head = next(r for r in grid if any(str(c).strip().lower() == "januar" for c in r if c))
    total = next(r for r in grid if any(str(c).strip().lower() == "i alt" for c in r if c))
    out = []
    for i, c in enumerate(head):
        name = str(c).strip().lower() if c else ""
        if name in NAV_MONTHS and total[i] not in (None, ""):
            mi = NAV_MONTHS.index(name) + 1
            if complete(year, mi, today):
                out.append(row(month_end(year, mi), "NO", "job_vacancies_new",
                               float(total[i]), "positions", "NAV", NAV_PAGE))
    return out


def fetch_nav(today):
    url, year = nav_link(http(NAV_PAGE).decode("utf-8", "replace"))
    return parse_nav(http(url), year, today)


FETCHERS = [("OFV", fetch_ofv), ("Statistics Denmark", fetch_dst),
            ("Statistics Sweden", fetch_scb), ("NAV", fetch_nav)]


# ---------------------------------------------------------------- merge

def read_rows(path: Path, method: str | None = None) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r.get("date") and r.get("value")]
    for r in rows:
        if method:
            r["method"] = method
    return rows


def merge(*layers: list[dict]) -> list[dict]:
    """Later layers win. `fetched` is kept from the row on file when the value
    did not change, so a rerun on an unchanged source is not a diff."""
    out: dict[tuple, dict] = {}
    for layer in layers:
        for r in layer:
            k = (r["date"], r["country"], r["series"])
            old = out.get(k)
            if (old and float(old["value"]) == float(r["value"])
                    and old.get("method") == r.get("method")):
                continue
            out[k] = r
    return sorted(out.values(), key=lambda r: (r["series"], r["country"], r["date"]))


def status(rows: list[dict], today: date) -> list[str]:
    last: dict[tuple, dict] = {}
    for r in rows:
        last[(r["series"], r["country"])] = r
    lines = []
    for (series, country), r in sorted(last.items()):
        age = (today - date.fromisoformat(r["date"])).days
        flag = "STALE" if age > STALE_DAYS else "ok"
        lines.append(f"{series:26} {country}  latest {r['date']}  {r['method']:6} "
                     f"{r['source']:20} {flag}")
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="no network: seed + manual + file")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    today = datetime.now(timezone.utc).date()
    stamp = today.isoformat()

    fetched, warnings = [], []
    if not args.offline:
        for name, fn in FETCHERS:
            try:
                got = fn(today)
                if not got:
                    raise ValueError("returned no rows")
                for r in got:
                    r["fetched"] = stamp
                fetched += got
                print(f"  {name}: {len(got)} rows")
            except Exception as e:  # one source down must not cost the others
                warnings.append(f"{name}: {type(e).__name__}: {e}")
                print(f"::warning::external source {name} failed: {e}")

    out_path = Path(args.out)
    rows = merge(read_rows(SEED, "seed"), read_rows(out_path),
                 read_rows(MANUAL, "manual"), fetched)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows({c: r.get(c, "") for c in COLS} for r in rows)
    print(f"wrote {len(rows)} rows -> {out_path}")
    print("\n".join(status(rows, today)))
    if warnings and len(warnings) == len(FETCHERS):
        sys.exit("every external source failed")


if __name__ == "__main__":
    main()
