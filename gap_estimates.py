#!/usr/bin/env python3
"""Best-guess daily values for the gaps listed in manual/gap_estimates.csv.

Writes facts/listings_estimates.csv, in the layout of facts/listings.csv, with
quality_flag `estimate:<event id>` on every row. The scraped facts are not
touched and keep their holes: an estimate never sits in the same file as a
measurement. Nothing reads this file by default; it is there for a chart or a
sum that needs the days filled, and it says how each value was made.

Per gap and series:
  listings (stock)      a straight line between the last clean day before the
                        gap and the first one after.
  new_listings (flow)   with an anchor (a monthly series in facts/external.csv
                        that moves with it): the month's total is the anchor x
                        the mean scraped/anchor ratio of the three full months
                        before; what the clean days of the month do not account
                        for is spread over the missing days by weekday.
                        Without one: each missing day takes the mean of the same
                        weekday over the clean days 28 days before the gap and
                        14 after.

A gap nobody has decided on is PROPOSED, not filled: `proposals()` lists every
run of MIN_GAP_DAYS or more missing days that has clean days on both sides and
no row in manual/gap_estimates.csv, with the values the estimator would give.
The list goes to digest/gap_proposals.md and into the weekly health issue.
Deciding is one row in manual/gap_estimates.csv: `decision` = `estimate` (fill
it) or `leave` (keep the hole, stop proposing).

Run after build.py:  python gap_estimates.py
"""
import csv
import fnmatch
import statistics
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import volume_model as vm

ROOT = Path(__file__).resolve().parent
COLS = ["date", "grain", "country", "site", "vertical", "segment", "package", "metric", "value", "unit",
        "is_sample", "quality_flag", "source"]
BEFORE, AFTER = 28, 14
MIN_GAP_DAYS = 5      # shorter holes are left to the weekday fill in the workbook
# the outside monthly series a flow can be anchored on, where one exists
ANCHORS = {("finn.no", "real_estate_homes", ""): "NO:homes_listed"}


def gap_days(first: date, last: date) -> list[date]:
    return [first + timedelta(days=i) for i in range((last - first).days + 1)]


def stock(s: dict, first: date, last: date) -> dict:
    """Straight line across the gap; {} when a side is missing."""
    before = max((d for d in s if d < first), default=None)
    after = min((d for d in s if d > last), default=None)
    if before is None or after is None:
        return {}
    span = (after - before).days
    return {d: s[before] + (s[after] - s[before]) * (d - before).days / span
            for d in gap_days(first, last) if d not in s}


def weekday_profile(s: dict, first: date, last: date) -> dict:
    """{weekday: mean} over the clean days around the gap, every weekday filled."""
    near = {d: v for d, v in s.items()
            if first - timedelta(days=BEFORE) <= d < first or last < d <= last + timedelta(days=AFTER)}
    if not near:
        return {}
    by = defaultdict(list)
    for d, v in near.items():
        by[d.weekday()].append(v)
    overall = statistics.mean(near.values())
    return {w: statistics.mean(by[w]) if by[w] else overall for w in range(7)}


def flow(s: dict, first: date, last: date, anchor: dict) -> tuple[dict, str]:
    """({day: value}, how). Anchored month by month where the anchor allows."""
    prof = weekday_profile(s, first, last)
    if not prof:
        return {}, ""
    out, how = {}, set()
    for ym in vm.months_in(first, last):
        a, b = vm.month_bounds(ym)
        missing = [d for d in gap_days(max(a, first), min(b, last)) if d not in s]
        if not missing:
            continue
        base = {d: prof[d.weekday()] for d in missing}
        est, n_est, _ = vm.anchored_flow(s, anchor, a, b) if anchor else (None, 0, 1)
        # the anchor gives the whole month; days missing outside this gap are left to the profile
        outside = sum(prof[d.weekday()] for d in gap_days(a, b) if d not in s and d not in base)
        left = (est - sum(v for d, v in s.items() if a <= d <= b) - outside) if est is not None and n_est else None
        if left is not None and left > 0:
            scale = left / sum(base.values())
            out.update({d: v * scale for d, v in base.items()})
            how.add("anchored")
        else:
            out.update(base)
            how.add("weekday")
    return out, "+".join(sorted(how))


def estimate(listings: list[dict], external: list[dict], specs: list[dict]) -> list[dict]:
    series = vm.daily_series(listings)
    meta = {}
    for r in listings:
        meta.setdefault((r["site"], r["vertical"], r["segment"], r["metric"]), r)
    rows = []
    for sp in specs:
        if sp.get("decision", "estimate") != "estimate":
            continue
        first, last = date.fromisoformat(sp["date_from"]), date.fromisoformat(sp["date_to"])
        anchor = {}
        if sp.get("anchor"):
            country, name = sp["anchor"].split(":")
            anchor = {(date.fromisoformat(x["date"]).year, date.fromisoformat(x["date"]).month): float(x["value"])
                      for x in external if x["country"] == country and x["series"] == name and x["value"] != ""}
        for metric in ("listings", "new_listings"):
            key = (sp["site"], sp["vertical"], sp["segment"], metric)
            s = series.get(key, {})
            if not s:
                continue
            if metric == "listings":
                vals, how = stock(s, first, last), "straight line between the clean days either side"
            else:
                vals, kind = flow(s, first, last, anchor)
                how = {"anchored": f"month total anchored on {sp['anchor']} x the scraped/anchor ratio of the 3 full "
                                   "months before, spread by weekday",
                       "weekday": f"mean of the same weekday, clean days {BEFORE} before and {AFTER} after the gap"
                       }.get(kind, kind)
            m = meta[key]
            for d in sorted(vals):
                rows.append({**{c: m.get(c, "") for c in COLS}, "date": d.isoformat(), "value": f"{vals[d]:.0f}",
                             "quality_flag": f"estimate:{sp['event_id']}", "source": f"gap_estimates.py: {how}"})
    return rows


def missing_runs(s: dict) -> list[tuple]:
    """(first, last) of each run of MIN_GAP_DAYS+ missing days between clean days."""
    days, out = sorted(s), []
    for a, b in zip(days, days[1:]):
        if (b - a).days - 1 >= MIN_GAP_DAYS:
            out.append((a + timedelta(days=1), b - timedelta(days=1)))
    return out


def decided(specs: list[dict], site, vertical, segment, first: date, last: date) -> bool:
    return any(fnmatch.fnmatch(site, sp["site"]) and fnmatch.fnmatch(vertical, sp["vertical"])
               and sp["segment"] in ("*", segment)
               and date.fromisoformat(sp["date_from"]) <= last and first <= date.fromisoformat(sp["date_to"])
               for sp in specs)


def proposals(listings: list[dict], external: list[dict], specs: list[dict], acks: list[dict] = ()) -> list[dict]:
    """One dict per undecided gap: the series, the days, and what the estimator
    would write. A series acknowledged as ended (manual/health_ack.csv) is skipped."""
    series = vm.daily_series(listings)
    gaps = defaultdict(set)
    for (site, vertical, segment, metric), s in series.items():
        if any(fnmatch.fnmatch(site, a["site"]) and fnmatch.fnmatch(vertical, a["vertical"])
               and a["segment"] in ("*", segment) and fnmatch.fnmatch(metric, a["metric"]) for a in acks):
            continue
        for run in missing_runs(s):
            gaps[(site, vertical, segment)].add(run)
    out = []
    for (site, vertical, segment), runs in sorted(gaps.items()):
        for first, last in sorted(runs):
            if decided(specs, site, vertical, segment, first, last):
                continue
            anchor = ANCHORS.get((site, vertical, segment), "")
            spec = {"event_id": "E??", "site": site, "vertical": vertical, "segment": segment,
                    "date_from": first.isoformat(), "date_to": last.isoformat(), "anchor": anchor}
            rows = estimate(listings, external, [spec])
            flow = [float(r["value"]) for r in rows if r["metric"] == "new_listings"]
            stock_ = [float(r["value"]) for r in rows if r["metric"] == "listings"]
            out.append({**spec, "days": (last - first).days + 1,
                        "new_listings_sum": round(sum(flow)) if flow else None,
                        "stock_mean": round(statistics.mean(stock_)) if stock_ else None,
                        "method": ("anchored on " + anchor if anchor else "weekday mean of the days around the gap")
                        if flow else "stock only: straight line"})
    return out


def proposals_md(props: list[dict]) -> str:
    lines = ["# Gaps with no decision", ""]
    if not props:
        return "\n".join(lines + ["None. Every gap of %d days or more is either estimated or left on purpose." % MIN_GAP_DAYS]) + "\n"
    lines += [f"{len(props)} gaps of {MIN_GAP_DAYS} days or more have clean data on both sides and no row in "
              "`manual/gap_estimates.csv`. The figures are what `gap_estimates.py` would write; nothing is filled "
              "until a row says so. Add the row with `decision` = `estimate` to fill the gap, or `leave` to keep "
              "the hole and stop this proposal. Give it an event id from `manual/events.csv`.", "",
              "| series | from | to | days | proposed new listings | proposed mean stock | how |",
              "|---|---|---|---:|---:|---:|---|"]
    for p in props:
        name = " / ".join(x or "-" for x in (p["site"], p["vertical"], p["segment"]))
        n = lambda v: "" if v is None else f"{v:,}"
        lines.append(f"| {name} | {p['date_from']} | {p['date_to']} | {p['days']} | {n(p['new_listings_sum'])} | "
                     f"{n(p['stock_mean'])} | {p['method']} |")
    lines += ["", "Rows to paste (set the event id and the decision):", "", "```"]
    lines += [f"E??,{p['site']},{p['vertical']},{p['segment']},{p['date_from']},{p['date_to']},{p['anchor']},estimate,"
              for p in props]
    return "\n".join(lines + ["```"]) + "\n"


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> int:
    listings, external = read(ROOT / "facts" / "listings.csv"), read(ROOT / "facts" / "external.csv")
    specs = read(ROOT / "manual" / "gap_estimates.csv")
    rows = estimate(listings, external, specs)
    props = proposals(listings, external, specs, read(ROOT / "manual" / "health_ack.csv"))
    (ROOT / "digest" / "gap_proposals.md").write_text(proposals_md(props), encoding="utf-8")
    print(f"{len(props)} gaps proposed -> digest/gap_proposals.md")
    out = ROOT / "facts" / "listings_estimates.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    by = defaultdict(lambda: [0, 0.0])
    for r in rows:
        k = (r["site"], r["vertical"], r["metric"])
        by[k][0] += 1
        by[k][1] += float(r["value"])
    for k, (n, tot) in sorted(by.items()):
        print(f"  {' / '.join(k):50s} {n:3d} days, sum {tot:,.0f}, mean {tot / n:,.0f}")
    print(f"wrote {len(rows)} estimated rows -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
