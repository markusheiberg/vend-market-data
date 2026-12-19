"""Vend's pre-silent newsletters -> facts/pre_silent.csv.

About two weeks before each quarter ends Vend publishes the ad volumes of the
quarter's first two months, combined, with y/y: new approved ads per country
for Mobility, Real Estate and Jobs, and Recommerce GMV. This keeps them as
reported, one row per figure, for reference against the scraped volumes.

Source: the release list on vend.com (its robots.txt allows everything). The
figures are in the release text or, for most letters, in a PDF attached to it
on kommunikasjon.ntb.no. A letter already in the file is not fetched again, so
a normal night costs one request for the list.

A letter whose volume section cannot be found, or that yields too few rows,
raises: nothing is guessed. Rows already stored are kept whatever happens.

    python fetch_pre_silent.py            # fetch new letters
    python fetch_pre_silent.py --offline  # rewrite the file from itself
"""
import argparse
import calendar
import csv
import html
import io
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "facts" / "pre_silent.csv"
LIST_URL = "https://vend.com/ir/releases?query=Pre+silent&year=&month=&category="
BASE = "https://vend.com"
UA = "vend-market-data/1.0 (investor releases, quarterly)"
PAUSE = 1.5

COLS = ["quarter", "period_start", "period_end", "vertical", "metric", "segment", "value", "unit",
        "yoy_pct", "note", "published", "source_url", "fetched"]
KEY = ("quarter", "vertical", "metric", "segment")

MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
SECTIONS = {"mobility": "Mobility", "real estate": "Real Estate", "jobs": "Jobs", "recommerce": "Recommerce"}
METRICS = ("New approved ads", "Transacted GMV", "Take rate", "Number of offices")
SUPER = str.maketrans("¹²³⁴⁵⁶⁷⁸⁹", "123456789")

HEAD_RE = re.compile(r"Overview of ad volume data (?:from|for) ([A-Za-z]+)(?:\s*(?:-|\u2013|and)\s*([A-Za-z]+))?"
                     r" (\d{4})", re.I)
DATA_RE = re.compile(
    r"^(Norway|Sweden|Denmark|Finland)(?: ([A-Za-z ]+?))?:\s*(?:(NOK|SEK|EUR|DKK)\s*)?"
    r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(k|m|bn|%)?"
    r"(?:,\s*([+\-\u2212\u2013]?\d+(?:\.\d+)?)\s*%\s*YoY)?,?\s*([1-9])?$")
NOTE_RE = re.compile(r"^([1-9])\s+([A-Z].*)$")
BULLET_RE = re.compile(r"^(?:[\u25cf\u25cb\u2022\u00b7o\-]\s+)+")


def clean(line: str) -> str:
    line = line.replace("\u200b", "").replace("\u00a0", " ").translate(SUPER)
    return BULLET_RE.sub("", re.sub(r"\s+", " ", line).strip())


def period(m: re.Match) -> tuple[date, date]:
    a, b, year = m.group(1).lower(), (m.group(2) or m.group(1)).lower(), int(m.group(3))
    if a not in MONTHS or b not in MONTHS:
        raise ValueError(f"cannot read the period in {m.group(0)!r}")
    return date(year, MONTHS[a], 1), date(year, MONTHS[b], calendar.monthrange(year, MONTHS[b])[1])


def parse(text: str) -> list[dict]:
    """Rows from one letter's text (release page or PDF, one item per line)."""
    lines = [clean(x) for x in text.splitlines()]
    start = next((i for i, x in enumerate(lines) if HEAD_RE.search(x) and "combined" in x.lower()), None)
    if start is None:
        raise ValueError("no 'Overview of ad volume data ... (combined)' heading")
    first, last = period(HEAD_RE.search(lines[start]))
    q = f"{last.year}Q{(last.month - 1) // 3 + 1}"
    rows, notes, section, metric, open_note = [], {}, None, None, None
    for x in lines[start + 1:]:
        if not x:
            open_note = None
            continue
        if x.lower() in ("contacts", "attachments"):
            break
        n = NOTE_RE.match(x)
        if n and not DATA_RE.match(x):
            open_note = n.group(1)
            notes[open_note] = n.group(2)
            continue
        d = DATA_RE.match(x)
        if x.lower() in SECTIONS:
            section, metric, open_note = SECTIONS[x.lower()], None, None
        elif any(x.startswith(m) for m in METRICS):
            metric = re.sub(r"\s*\d$", "", x)
            mark = re.search(r"(\d)$", x)
            metric_mark, open_note = (mark.group(1) if mark else ""), None
        elif d and section and metric:
            country, what, cur, value, suffix, yoy, mark = d.groups()
            unit = {"k": "thousand_ads", "%": "pct"}.get(suffix or "", "")
            if cur:
                unit = f"{cur}_{suffix or 'units'}"
            elif not unit:
                unit = "offices" if metric.startswith("Number of offices") else "count"
            rows.append({"quarter": q, "period_start": first.isoformat(), "period_end": last.isoformat(),
                         "vertical": section, "metric": metric,
                         "segment": f"{country} {what.strip().replace('total', 'Total')}" if what else country,
                         "value": value.replace(",", ""), "unit": unit,
                         "yoy_pct": yoy.replace("\u2212", "-").replace("\u2013", "-").lstrip("+") if yoy else "",
                         "_mark": mark or metric_mark})
            open_note = None
        elif open_note:
            notes[open_note] += " " + x            # a footnote that wraps
    for r in rows:
        r["note"] = notes.get(r.pop("_mark"), "")
    got = {r["vertical"] for r in rows}
    if len(rows) < 8 or not {"Mobility", "Real Estate", "Jobs"} <= got:
        raise ValueError(f"only {len(rows)} rows in {sorted(got)}: the layout has changed")
    return rows


# ------------------------------------------------------------------ network

def http(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def page_text(raw: str) -> str:
    raw = re.sub(r"<script.*?</script>|<style.*?</style>", "", raw, flags=re.S)
    raw = re.sub(r"</(p|div|li|tr|h\d|table)>|<br\s*/?>", "\n", raw)
    return html.unescape(re.sub(r"<[^>]+>", "", raw))


def pdf_text(data: bytes) -> str:
    import pypdf
    return "\n".join(p.extract_text(extraction_mode="layout") for p in pypdf.PdfReader(io.BytesIO(data)).pages)


def letter_links(listing: str) -> list[str]:
    hrefs = re.findall(r'href="(/ir/releases/[^"]*pre-silent[^"]*)"', listing, flags=re.I)
    return [BASE + h for h in dict.fromkeys(hrefs)]


def published(text: str) -> str:
    m = re.search(r"\b(\d{1,2})\.(\d{1,2})\.(20\d{2}) \d{2}:\d{2}:\d{2}", text)
    return date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat() if m else ""


def read_letter(url: str) -> list[dict]:
    raw = http(url).decode("utf-8", "replace")
    text = page_text(raw)
    try:
        rows = parse(text)
    except ValueError:
        pdfs = [html.unescape(h) for h in re.findall(r'href="([^"]+\.pdf[^"]*)"', raw)
                if "newsletter" in urllib.parse.unquote(h).lower()]
        if not pdfs:
            raise
        time.sleep(PAUSE)
        rows = parse(pdf_text(http(pdfs[0])))
    for r in rows:
        r.update(published=published(text), source_url=url)
    return rows


def read_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def merge(old: list[dict], new: list[dict]) -> list[dict]:
    by = {tuple(r[k] for k in KEY): r for r in old}
    by.update({tuple(r[k] for k in KEY): r for r in new})
    return sorted(by.values(), key=lambda r: (r["period_end"], list(SECTIONS.values()).index(r["vertical"])
                                              if r["vertical"] in SECTIONS.values() else 9))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    out = Path(args.out)
    old, new, failed = read_rows(out), [], []
    if not args.offline:
        have = {r["source_url"] for r in old}
        stamp = datetime.now(timezone.utc).date().isoformat()
        links = letter_links(http(LIST_URL).decode("utf-8", "replace"))
        if not links:
            sys.exit("no pre-silent letters on the release list: the page has changed")
        for url in links:
            if url in have:
                continue
            time.sleep(PAUSE)
            try:
                got = read_letter(url)
                for r in got:
                    r["fetched"] = stamp
                new += got
                print(f"  {got[0]['quarter']}: {len(got)} rows  {url}")
            except Exception as e:  # one letter must not cost the others
                failed.append(url)
                print(f"::warning::pre-silent letter not read: {url}: {type(e).__name__}: {e}")
    rows = merge(old, new)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows, {len({r['quarter'] for r in rows})} letters -> {out}")
    if failed and not new and not old:
        sys.exit("no letter could be read")


if __name__ == "__main__":
    main()
