"""Volumes: scraped counts against what the companies report, shares between
competing sites, and the overlap between the old tracker and the scrapers.
Pure functions over facts/listings.csv rows; no I/O.
"""
import calendar
import statistics
from collections import defaultdict
from datetime import date


def quarter(day: date) -> str:
    return f"{day.year}Q{(day.month - 1) // 3 + 1}"


def quarter_days(q: str) -> int:
    y, n = int(q[:4]), int(q[-1])
    return sum(calendar.monthrange(y, m)[1] for m in range(3 * n - 2, 3 * n + 1))


def daily_series(rows: list[dict]) -> dict:
    """(site, vertical, segment, metric) -> {date: value}, clean daily values only."""
    out = defaultdict(dict)
    for r in rows:
        if r["grain"] != "daily" or r["quality_flag"] or r["metric"] not in ("listings", "new_listings"):
            continue
        try:
            out[(r["site"], r["vertical"], r["segment"], r["metric"])][date.fromisoformat(r["date"])] = float(r["value"])
        except ValueError:
            continue
    return out


def combine(series: dict, keys: list[tuple]) -> dict:
    """Sum of several series, on the days every one of them has a value: a
    day with one part missing would read as a drop."""
    parts = [series.get(k, {}) for k in keys]
    if not parts or any(not p for p in parts):
        return {}
    days = set(parts[0]).intersection(*parts[1:])
    return {d: sum(p[d] for p in parts) for d in days}


def quarterly_flow(s: dict) -> dict:
    """A daily flow (new listings) as a quarter total: the mean valid day times
    the days in the quarter, so missing days do not shrink it. Returns
    {quarter: (total, valid days, days in quarter)}."""
    by = defaultdict(list)
    for d, v in s.items():
        by[quarter(d)].append(v)
    return {q: (statistics.mean(v) * quarter_days(q), len(v), quarter_days(q)) for q, v in by.items()}


def period_flow(s: dict, first: date, last: date):
    """A daily flow over [first, last] as a total: the mean valid day times the
    days in the period. Returns (total, valid days, days), total None when no
    day in the period was scraped."""
    days = last.toordinal() - first.toordinal() + 1
    vals = [v for d, v in s.items() if first <= d <= last]
    return (statistics.mean(vals) * days if vals else None, len(vals), days)


def monthly_mean(s: dict, min_days: int = 10) -> dict:
    """{(year, month): mean}, for months with at least `min_days` valid days."""
    by = defaultdict(list)
    for d, v in s.items():
        by[(d.year, d.month)].append(v)
    return {k: statistics.mean(v) for k, v in by.items() if len(v) >= min_days}


def calibrate(flow: dict, reported: dict, min_coverage: float = 0.6) -> list[dict]:
    """Scraped quarter totals against reported ones (same unit). The ratio is
    what matters: a stable one means the scrape tracks the reported volume and
    its y/y can stand in for it; a drifting one means it cannot."""
    out = []
    for q in sorted(set(flow) | set(reported)):
        tot, n, days = flow.get(q, (None, 0, quarter_days(q)))
        rep = reported.get(q)
        ok = tot is not None and n / days >= min_coverage
        out.append({"quarter": q, "scraped": tot, "valid_days": n, "days": days, "reported": rep,
                    "ratio": tot / rep if ok and rep else None,
                    "note": "" if ok or tot is None else f"only {n} of {days} days scraped"})
    return out


def shares(series: dict, members: list[tuple]) -> list[dict]:
    """Monthly mean stock per member and each one's share of the group, for
    the months every member has. `members` = [(label, [series keys])]."""
    monthly = [(label, monthly_mean(combine(series, keys))) for label, keys in members]
    if any(not m for _, m in monthly):
        monthly = [(lab, m) for lab, m in monthly if m]
    if len(monthly) < 2:
        return []
    months = sorted(set(monthly[0][1]).intersection(*[set(m) for _, m in monthly[1:]]))
    out = []
    for ym in months:
        vals = {lab: m[ym] for lab, m in monthly}
        tot = sum(vals.values())
        out.append({"month": ym, "stock": vals, "share": {k: v / tot for k, v in vals.items()}})
    return out


def splice(old: dict, new: dict) -> list[dict]:
    """Old tracker monthly means against the scraper's, month by month."""
    return [{"month": ym, "old": old[ym], "new": new[ym], "ratio": new[ym] / old[ym]}
            for ym in sorted(set(old) & set(new)) if old[ym]]
