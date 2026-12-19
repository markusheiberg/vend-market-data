"""Which series have stopped arriving? Read from the committed facts, so it
needs no network and no source checkout.

A scraper that fails prints an alert nobody reads; a series that goes quiet
shows up here as data that stopped. Run weekly by .github/workflows/health.yml,
which opens a GitHub issue when anything is listed.

    python health_check.py            # markdown report; exit 1 if anything is stale

A gap that has closed but that nobody has decided on (estimate it or leave it)
is listed too, with the proposed fill: see gap_estimates.py.

A series known to be dead goes in manual/health_ack.csv (`*` matches anything)
and is then left out.
"""
import csv
import fnmatch
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import gap_estimates as ge

ROOT = Path(__file__).resolve().parent
DAILY_DAYS = 3        # a daily series this far behind the newest daily value
WEEKLY_DAYS = 16      # a weekly one: a missed week plus the export lag
MONTHLY_DAYS = 75     # an external monthly statistic
PRICE_DAYS = 3        # a price list not re-read


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def acked(acks: list[dict], site, vertical, segment, metric) -> bool:
    return any(fnmatch.fnmatch(site, a["site"]) and fnmatch.fnmatch(vertical, a["vertical"])
               and (a["segment"] == "*" or a["segment"] == segment) and fnmatch.fnmatch(metric, a["metric"])
               for a in acks)


def stale_listings(rows: list[dict], acks: list[dict], today: date) -> list[tuple]:
    """(series, grain, last clean value, days behind). A value flagged outlier,
    excluded or blank does not count as arriving."""
    last = defaultdict(lambda: date.min)
    for r in rows:
        if r["grain"] not in ("daily", "weekly") or r["quality_flag"] not in ("", "interpolated") or r["value"] == "":
            continue
        k = (r["grain"], r["site"], r["vertical"], r["segment"], r["metric"])
        last[k] = max(last[k], date.fromisoformat(r["date"]))
    newest_daily = max((v for k, v in last.items() if k[0] == "daily"), default=today)
    out = []
    for (grain, site, vertical, segment, metric), day in sorted(last.items()):
        if acked(acks, site, vertical, segment, metric):
            continue
        ref, limit = (newest_daily, DAILY_DAYS) if grain == "daily" else (today, WEEKLY_DAYS)
        if (ref - day).days > limit:
            out.append((f"{site} / {vertical} / {segment or '-'} / {metric}", grain, day, (ref - day).days))
    # the whole daily feed stopping moves every series together, so check it against the calendar too
    if (today - newest_daily).days > DAILY_DAYS:
        out.insert(0, ("ALL daily series (vend-scraper-v2 export or this build stopped)", "daily",
                       newest_daily, (today - newest_daily).days))
    return out


def stale_external(rows: list[dict], today: date) -> list[tuple]:
    last = defaultdict(lambda: date.min)
    for r in rows:
        last[(r["series"], r["country"])] = max(last[(r["series"], r["country"])], date.fromisoformat(r["date"]))
    return [(f"{s} / {c}", "monthly", day, (today - day).days)
            for (s, c), day in sorted(last.items()) if (today - day).days > MONTHLY_DAYS]


def stale_prices(rows: list[dict], today: date) -> list[tuple]:
    last = defaultdict(lambda: date.min)
    for r in rows:
        if r.get("last_scraped_at"):
            last[r["source"]] = max(last[r["source"]], date.fromisoformat(r["last_scraped_at"][:10]))
    return [(f"price list {s}", "daily", day, (today - day).days)
            for s, day in sorted(last.items()) if (today - day).days > PRICE_DAYS]


def report(today: date) -> tuple[str, int]:
    acks = read(ROOT / "manual" / "health_ack.csv")
    found = (stale_listings(read(ROOT / "facts" / "listings.csv"), acks, today)
             + stale_external(read(ROOT / "facts" / "external.csv"), today)
             + stale_prices(read(ROOT / "reference" / "price_list_latest.csv"), today))
    lines = [f"# Data health, {today}", ""]
    if not found:
        lines.append("Every series is arriving.")
    else:
        lines += [f"{len(found)} series have stopped arriving. A series that is meant to be dead goes in "
                  "`manual/health_ack.csv`.", "", "| series | grain | last clean value | days behind |", "|---|---|---|---:|"]
        lines += [f"| {s} | {g} | {d} | {n} |" for s, g, d, n in found]
    listings = read(ROOT / "facts" / "listings.csv")
    props = ge.proposals(listings, read(ROOT / "facts" / "external.csv"),
                         read(ROOT / "manual" / "gap_estimates.csv"), acks)
    if props:
        lines += ["", ge.proposals_md(props).replace("# Gaps", "## Gaps", 1).rstrip()]
    if acks:
        lines += ["", f"{len(acks)} series are acknowledged as ended and not checked (`manual/health_ack.csv`)."]
    return "\n".join(lines) + "\n", len(found) + len(props)


if __name__ == "__main__":
    text, n = report(date.today())
    print(text)
    sys.exit(1 if n else 0)
