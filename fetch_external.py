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
            "value": str(int(value)) if float(value) == int(float(value)) else f"{float(value):g}", "unit": unit, "source": source,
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


# ---------------------------------------------------------------- press releases
#
# Four series exist only as a sentence in a monthly press release. Each parser
# anchors on the sentence the publisher has used every month, and raises when it
# is not there: a reworded release is a warning and a STALE flag, never a guess.
# All are read from pages whose robots.txt allows it, a few requests per run.

import html as _html
import time

NO_MONTHS = NAV_MONTHS
SE_MONTHS = ["januari", "februari", "mars", "april", "maj", "juni", "juli",
             "augusti", "september", "oktober", "november", "december"]
PAUSE = 1.5          # seconds between requests to the same host
NUM = r"(\d{1,3}(?:[ .\u00a0\u202f]\d{3})+|\d+)"


def page_text(raw: str) -> str:
    raw = re.sub(r"<(script|style)\b.*?</\1>", " ", raw, flags=re.S | re.I)
    raw = _html.unescape(re.sub(r"<!--.*?-->|<[^>]+>", " ", raw, flags=re.S))
    return re.sub(r"\s+", " ", raw)


def num(s: str) -> int:
    return int(re.sub(r"\D", "", s))


def recent_year(mi: int, today: date) -> int:
    """Year of the latest complete month number `mi`: a release is about the
    month just ended, so no year needs to be read off the page."""
    return today.year if mi < today.month else today.year - 1


def get_text(url: str) -> str:
    time.sleep(PAUSE)
    return page_text(http(url).decode("utf-8", "replace"))


# -- Norway, used cars: OFV. The statistics page carries the month just ended;
#    the monthly used-car article carries the same figure and lets a missed
#    month be picked up later.

OFV_STAT = "https://ofv.no/statistikk"
OFV_SITEMAP = "https://ofv.no/sitemap.xml"
OFV_PAGE_RE = re.compile(
    r"eierskifter\s+[—–-]\s+personbiler\s+Forrige måned\s+([a-zæøå]+)\s+(\d{4}).*?"
    r"Eierskifter\s+" + NUM, re.I | re.S)
OFV_ART_RE = re.compile(r"registrert\s+" + NUM + r"\s+eierskifter av personbiler i\s+([a-zæøå]+)", re.I)


def ofv_row(y, mi, value, url, today):
    if not complete(y, mi, today):
        return []
    return [row(month_end(y, mi), "NO", "used_car_sales", value, "cars", "OFV", url)]


def parse_ofv_used_page(text: str, today: date) -> list[dict]:
    m = OFV_PAGE_RE.search(text)
    if not m:
        raise ValueError("no 'Eierskifter' row for personbiler on the OFV statistics page")
    return ofv_row(int(m.group(2)), NO_MONTHS.index(m.group(1).lower()) + 1,
                   num(m.group(3)), OFV_STAT, today)


def parse_ofv_used_article(text: str, url: str, today: date) -> list[dict]:
    m = OFV_ART_RE.search(text)
    if not m or m.group(2).lower() not in NO_MONTHS:
        return []
    mi = NO_MONTHS.index(m.group(2).lower()) + 1
    return ofv_row(recent_year(mi, today), mi, num(m.group(1)), url, today)


def ofv_used_articles(sitemap: str, today: date, days: int = 100) -> list[str]:
    out = []
    for block in re.findall(r"<url>(.*?)</url>", sitemap, re.S):
        loc = re.search(r"<loc>(.*?)</loc>", block)
        mod = re.search(r"<lastmod>(\d{4}-\d{2}-\d{2})", block)
        if (loc and mod and "/aktuelt/" in loc.group(1) and "brukt" in loc.group(1)
                and (today - date.fromisoformat(mod.group(1))).days <= days):
            out.append(loc.group(1))
    return out


def fetch_ofv_used(today):
    """Both routes, independently: the page failing must not cost the article's
    month, and the other way round. Raises only when neither gives a row."""
    out, problems = [], []
    try:
        for url in ofv_used_articles(http(OFV_SITEMAP).decode("utf-8", "replace"), today):
            out += parse_ofv_used_article(get_text(url), url, today)
    except Exception as e:
        problems.append(f"articles: {e}")
    try:
        time.sleep(PAUSE)
        raw = http(OFV_STAT).decode("utf-8", "replace")
        try:
            out += parse_ofv_used_page(page_text(raw), today)   # the page wins
        except ValueError as e:
            # What was served instead: tells a block page from a changed layout.
            raise ValueError(f"{e} ({len(raw)} bytes, 'Eierskifter' x{raw.count('Eierskifter')}, "
                             f"'Forrige' x{raw.count('Forrige')})")
    except Exception as e:
        problems.append(f"page: {e}")
    for msg in problems:
        print(f"::warning::OFV used cars, {msg}")
    if not out:
        raise ValueError("; ".join(problems) or "no rows")
    return out


# -- Sweden, used cars: Vroom's monthly "Bilmarknaden" release (dealer sales of
#    cars up to ten years old, the series the tracker has always used).

VROOM_LIST = "https://www.mynewsdesk.com/se/vroom/pressreleases"
VROOM_RE = re.compile(r"Begagnatförsäljning[^.]{0,40}?<\s*10 år\s+([A-Za-zåäö]+)\s+(\d{4})\s+YTD\s+\d{4}\s+"
                      # month, then year to date: each number spelled out, or the two run together
                      r"Antal bilar\s+(\d{1,3}[ \u00a0\u202f]\d{3})\s+\d")


def vroom_links(listing_html: str, n: int = 8) -> list[str]:
    """Every monthly release on the first listing page (about seven). The slug
    cannot order them: ids are created in advance and one slug has the wrong
    year (bilmarknaden-augusti-2025 is August 2026). The month and year are
    read from the table inside each release instead."""
    links = re.findall(
        r'href="(https://www\.mynewsdesk\.com/se/vroom/pressreleases/bilmarknaden-[a-z]+-\d{4}-\d+)"',
        listing_html)
    return list(dict.fromkeys(links))[:n]


def parse_vroom(text: str, url: str, today: date) -> list[dict]:
    m = VROOM_RE.search(text)
    if not m or m.group(1).lower() not in SE_MONTHS:
        raise ValueError(f"no used car table in the Vroom release {url}")
    y, mi = int(m.group(2)), SE_MONTHS.index(m.group(1).lower()) + 1
    if not complete(y, mi, today):
        return []
    return [row(month_end(y, mi), "SE", "used_car_sales", num(m.group(3)), "cars", "Vroom", url)]


def fetch_vroom(today):
    out = []
    for url in vroom_links(http(VROOM_LIST).decode("utf-8", "replace")):
        out += parse_vroom(get_text(url), url, today)
    return out


# -- Norway, homes and FINN jobs: the publishers' own press releases as
#    distributed by NTB Kommunikasjon. Eiendom Norge's own site is NOT read (its
#    terms and robots.txt say no); the press release is what it sends out for
#    quoting, and each row carries the release as its source.

NTB_SITEMAP = "https://kommunikasjon.ntb.no/sitemap-months/{i}.xml"
NTB_EIENDOM_NORGE, NTB_FINN = "17847466", "4138954"
EN_SOLD_RE = re.compile(r"I ([a-zæøå]+) ble det solgt " + NUM + r" boliger i Norge", re.I)
EN_LISTED_RE = re.compile(r"I ([a-zæøå]+) ble det lagt ut " + NUM + r" boliger for salg i Norge", re.I)
# "Det tok i gjennomsnitt 55 dager å selge en bolig i november, opp fra 50 dager
# i oktober." National only: a city release says "... en bolig i Bergen i ...".
EN_DAYS_RE = re.compile(r"Det tok i gjennomsnitt (\d+) dager å selge en bolig i ([a-zæøå]+)"
                        r"(?:,? (?:opp|ned) fra (\d+) dager i ([a-zæøå]+))?", re.I)
FINN_RE = re.compile(r"publisert\s+(\d+(?:,\d+)?)\s+prosent\s+(færre|flere)\s+stillinger i\s+([a-zæøå]+)", re.I)


def ntb_links(sitemap: str, publisher: str, word: str) -> list[str]:
    out = []
    for loc in re.findall(r"<loc>(.*?)</loc>", sitemap):
        loc = _html.unescape(loc)
        slug = loc.split("/")[-1].split("?")[0]
        if f"publisherId={publisher}&" in loc + "&" and word in slug and "presseinvitasjon" not in slug:
            out.append(loc)
    return out


def parse_eiendom_norge(text: str, url: str, today: date) -> list[dict]:
    out = []
    for rx, series in ((EN_LISTED_RE, "homes_listed"), (EN_SOLD_RE, "homes_sold")):
        m = rx.search(text)
        if not m or m.group(1).lower() not in NO_MONTHS:
            raise ValueError(f"no '{series}' sentence in the Eiendom Norge release {url}")
        mi = NO_MONTHS.index(m.group(1).lower()) + 1
        out.append(row(month_end(recent_year(mi, today), mi), "NO", series, num(m.group(2)),
                       "homes", "Eiendom Norge (press release)", url))
    return out


def parse_en_days(text: str, url: str, today: date) -> list[dict]:
    """Average days to sell a home, nationally: the release's month and, where
    the sentence names it, the month before."""
    m = EN_DAYS_RE.search(text)
    if not m or m.group(2).lower() not in NO_MONTHS:
        raise ValueError(f"no time-to-sell sentence in the Eiendom Norge release {url}")
    pairs = [(m.group(2), m.group(1))]
    if m.group(3) and m.group(4).lower() in NO_MONTHS:
        pairs.append((m.group(4), m.group(3)))
    mi0 = NO_MONTHS.index(m.group(2).lower()) + 1
    y0 = recent_year(mi0, today)
    out = []
    for name, days in pairs:
        mi = NO_MONTHS.index(name.lower()) + 1
        y = y0 if mi <= mi0 else y0 - 1      # "opp fra ... i desember" in a January release
        out.append(row(month_end(y, mi), "NO", "homes_days_to_sell", int(days), "days",
                       "Eiendom Norge (press release)", url))
    return out


def parse_finn_jobs(text: str, url: str, today: date) -> list[dict]:
    m = FINN_RE.search(text)
    if not m or m.group(3).lower() not in NO_MONTHS:
        raise ValueError(f"no y/y sentence in the FINN jobs release {url}")
    mi = NO_MONTHS.index(m.group(3).lower()) + 1
    v = float(m.group(1).replace(",", ".")) / 100 * (-1 if m.group(2).lower() == "færre" else 1)
    return [row(month_end(recent_year(mi, today), mi), "NO", "finn_job_positions_yoy", v,
                "fraction", "FINN (press release)", url)]


def fetch_ntb(publisher, word, parse, today):
    """The newest matching release. NTB's sitemap 0 is the last month, 1 the one before."""
    for i in (0, 1):
        links = ntb_links(http(NTB_SITEMAP.format(i=i)).decode("utf-8", "replace"), publisher, word)
        if links:
            return parse(get_text(links[0]), links[0], today)
        time.sleep(PAUSE)
    raise ValueError("no matching release in NTB's last two months")


def fetch_eiendom_norge(today):
    return fetch_ntb(NTB_EIENDOM_NORGE, "boligpris", parse_eiendom_norge, today)


def fetch_en_days(today):
    # Its own fetcher, so a reworded sentence costs this series and not the
    # listed / sold figures read from the same release.
    return fetch_ntb(NTB_EIENDOM_NORGE, "boligpris", parse_en_days, today)


def fetch_finn_jobs(today):
    return fetch_ntb(NTB_FINN, "stilling", parse_finn_jobs, today)


FETCHERS = [("OFV", fetch_ofv), ("Statistics Denmark", fetch_dst),
            ("Statistics Sweden", fetch_scb), ("NAV", fetch_nav),
            ("OFV used cars", fetch_ofv_used), ("Vroom", fetch_vroom),
            ("Eiendom Norge", fetch_eiendom_norge),
            ("Eiendom Norge time to sell", fetch_en_days), ("FINN jobs", fetch_finn_jobs)]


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
