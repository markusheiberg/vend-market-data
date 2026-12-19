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


def with_estimates(series: dict, est_rows: list[dict]) -> tuple[dict, dict]:
    """(series with the estimated days added, {key: days added}). An estimate
    only fills a day the scrape has no clean value for; it never replaces one.
    est_rows are facts/listings_estimates.csv: every row flagged `estimate:`."""
    out = {k: dict(v) for k, v in series.items()}
    added = defaultdict(int)
    for r in est_rows:
        if r["grain"] != "daily" or not r["quality_flag"].startswith("estimate:"):
            continue
        key = (r["site"], r["vertical"], r["segment"], r["metric"])
        d = date.fromisoformat(r["date"])
        if d not in out.setdefault(key, {}):
            out[key][d] = float(r["value"])
            added[key] += 1
    return out, dict(added)


def combine(series: dict, keys: list[tuple]) -> dict:
    """Sum of several series, on the days every one of them has a value: a
    day with one part missing would read as a drop."""
    parts = [series.get(k, {}) for k in keys]
    if not parts or any(not p for p in parts):
        return {}
    days = set(parts[0]).intersection(*parts[1:])
    return {d: sum(p[d] for p in parts) for d in days}


def filled_total(s: dict, first: date, last: date):
    """A daily flow over [first, last] as a total, missing days filled with
    the mean of the same weekday in the period (the overall mean when that
    weekday was never scraped). New listings swing by weekday, so a plain
    mean is biased when the missing days are not an even mix. Returns
    (total, valid days, days); total None when no day was scraped."""
    days = last.toordinal() - first.toordinal() + 1
    got = {d: v for d, v in s.items() if first <= d <= last}
    if not got:
        return (None, 0, days)
    by_wd = defaultdict(list)
    for d, v in got.items():
        by_wd[d.weekday()].append(v)
    overall = statistics.mean(got.values())
    wd_mean = {w: statistics.mean(v) for w, v in by_wd.items()}
    total = 0.0
    for o in range(first.toordinal(), last.toordinal() + 1):
        d = date.fromordinal(o)
        total += got[d] if d in got else wd_mean.get(d.weekday(), overall)
    return (total, len(got), days)


def quarter_bounds(q: str) -> tuple[date, date]:
    y, n = int(q[:4]), int(q[-1])
    return date(y, 3 * n - 2, 1), date(y, 3 * n, calendar.monthrange(y, 3 * n)[1])


def quarterly_flow(s: dict) -> dict:
    """A daily flow (new listings) as a quarter total, missing days filled by
    weekday (see filled_total), so they do not shrink or tilt it. Returns
    {quarter: (total, valid days, days in quarter)}."""
    return {q: filled_total(s, *quarter_bounds(q)) for q in sorted({quarter(d) for d in s})}


def period_flow(s: dict, first: date, last: date):
    """filled_total under its older name: (total, valid days, days)."""
    return filled_total(s, first, last)


def months_in(first: date, last: date) -> list[tuple]:
    """[(year, month)] of the whole calendar months [first, last] spans."""
    out, y, m = [], first.year, first.month
    while (y, m) <= (last.year, last.month):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def month_bounds(ym: tuple) -> tuple[date, date]:
    return date(ym[0], ym[1], 1), date(ym[0], ym[1], calendar.monthrange(*ym)[1])


def monthly_sum(monthly: dict, first: date, last: date):
    """A monthly series over whole months as (total, days covered, days);
    total None unless every month is there."""
    days = last.toordinal() - first.toordinal() + 1
    months = months_in(first, last)
    have = [ym for ym in months if ym in monthly]
    covered = sum(calendar.monthrange(*ym)[1] for ym in have)
    return (sum(monthly[ym] for ym in months) if len(have) == len(months) else None, covered, days)


def anchored_flow(s: dict, anchor: dict, first: date, last: date, min_cov: float = 0.9, back: int = 3):
    """A daily flow over whole months, where a month with a hole is not filled
    from its own days but from an outside monthly series that moves with it:
    estimate = anchor of that month x the mean (scraped / anchor) of the last
    `back` well-covered months before it. A month with at least `min_cov` of
    its days is used as scraped. Returns (total, months estimated, months);
    total None when a thin month has no anchor or no earlier ratio."""
    def cov(ym):
        tot, n, days = filled_total(s, *month_bounds(ym))
        return tot, (n / days if days else 0)
    months = months_in(first, last)
    total, estimated = 0.0, 0
    for ym in months:
        tot, c = cov(ym)
        if tot is not None and c >= min_cov:
            total += tot
            continue
        ratios, y, m = [], ym[0], ym[1]
        for _ in range(24):
            y, m = (y - 1, 12) if m == 1 else (y, m - 1)
            t, c2 = cov((y, m))
            if t is not None and c2 >= min_cov and anchor.get((y, m)):
                ratios.append(t / anchor[(y, m)])
            if len(ratios) == back:
                break
        if not ratios or not anchor.get(ym):
            return (None, estimated, len(months))
        total += anchor[ym] * statistics.mean(ratios)
        estimated += 1
    return (total, estimated, len(months))


def interval_flow(runs: list[tuple], first: date, last: date):
    """A flow counted per interval (new listings between two weekly crawls)
    as a total over [first, last]. `runs` = [(previous run date, run date,
    count)]: the count is spread evenly over the days after the previous run
    up to and including the run. Days no interval covers take the mean covered
    day. Returns (total, covered days, days); total None with no cover."""
    days = last.toordinal() - first.toordinal() + 1
    rate = {}
    for prev, run, n in runs:
        span = run.toordinal() - prev.toordinal()
        if span <= 0:
            continue
        for o in range(prev.toordinal() + 1, run.toordinal() + 1):
            if first.toordinal() <= o <= last.toordinal():
                rate[o] = n / span
    if not rate:
        return (None, 0, days)
    return (statistics.mean(rate.values()) * days, len(rate), days)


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
