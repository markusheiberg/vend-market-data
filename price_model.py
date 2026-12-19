"""List-price ARPA: what an average ad would cost at the published price list,
given the package mix we measure. Pure functions, no I/O, no network.

Reported ARPA minus this is what the list and the mix do not explain: extra
products sold on top of the package (upsell) net of volume and negotiated
discounts. The two cannot be split from public data; the sign and size of the
gap say which one dominates.
"""
import re
import statistics
from collections import defaultdict
from datetime import date

PACKAGES = ("large", "medium", "small")
BANDS = ("LAV", "UNDER", "VANLIG", "OVER", "HOY")


def quarter(day: date) -> str:
    return f"{day.year}Q{(day.month - 1) // 3 + 1}"


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ homes

def home_prices(rows: list[dict]) -> dict:
    """(year, 'Geo N', band, package) -> price ex. VAT."""
    return {(int(r["year"]), f"Geo {r['geo_zone']}", r["price_band"], r["package"]):
            float(r["price_nok_ex_vat"]) for r in rows}


def price_year(prices: dict, year: int):
    """The price year to use for a run: its own, else the nearest one on file."""
    years = sorted({k[0] for k in prices})
    if not years:
        return None
    return year if year in years else min(years, key=lambda y: (abs(y - year), y))


def homes_cells(history: list[dict], prices: dict) -> list[dict]:
    """One row per run x zone x band, priced. Cells with no zone or no band
    (UNKNOWN) cannot be priced and are left out."""
    out = []
    for r in history:
        day = date.fromisoformat(r["run_date"])
        py = price_year(prices, day.year)
        p = {k: prices.get((py, r["geo_zone"], r["price_bracket"], k)) for k in PACKAGES}
        if any(v is None for v in p.values()):
            continue
        n = {k: int(float(r[f"{k}_count"] or 0)) for k in PACKAGES}
        tot = sum(n.values())
        if not tot:
            continue
        out.append({"run_date": day, "geo_zone": r["geo_zone"], "zone": r.get("zone_description", ""),
                    "band": r["price_bracket"], "n": n, "total": tot, "price": p, "price_year": py,
                    "revenue": sum(n[k] * p[k] for k in PACKAGES)})
    return out


def homes_runs(cells: list[dict]) -> list[dict]:
    """Per run: list-price ARPA of the stock, the average list price of each
    package (its zone and band spread) and the package shares."""
    by = defaultdict(list)
    for c in cells:
        by[c["run_date"]].append(c)
    out = []
    for day in sorted(by):
        cs = by[day]
        tot = sum(c["total"] for c in cs)
        n = {k: sum(c["n"][k] for c in cs) for k in PACKAGES}
        avg = {k: (sum(c["n"][k] * c["price"][k] for c in cs) / n[k] if n[k] else None) for k in PACKAGES}
        out.append({"run_date": day, "total": tot, "n": n,
                    "share": {k: n[k] / tot for k in PACKAGES}, "avg_price": avg,
                    "arpa": sum(c["revenue"] for c in cs) / tot,
                    # the same listings, every one on one package: the range the mix moves within
                    "all": {k: sum(c["total"] * c["price"][k] for c in cs) / tot for k in PACKAGES},
                    "price_year": cs[0]["price_year"]})
    return out


def reprice(cells: list[dict], prices: dict, year: int):
    """List-price ARPA of one run's cells at another year's price list."""
    rev = tot = 0
    for c in cells:
        p = [prices.get((year, c["geo_zone"], c["band"], k)) for k in PACKAGES]
        if any(v is None for v in p):
            return None
        rev += sum(c["n"][k] * v for k, v in zip(PACKAGES, p))
        tot += c["total"]
    return rev / tot if tot else None


def mix_arpa(share: dict, avg_price: dict):
    """Package shares x average list price per package."""
    if any(avg_price.get(k) is None for k in PACKAGES):
        return None
    s = sum(share[k] for k in PACKAGES)
    return sum(share[k] * avg_price[k] for k in PACKAGES) / s if s else None


def homes_quarters(runs: list[dict], national: list[dict], new_mix: list[dict]) -> list[dict]:
    """Per quarter. Where the geo grid exists the estimate is exact for the
    stock (mean of that quarter's runs). Before it, the national package mix is
    priced at the average list price per package of the FIRST geo run: the
    assumption is that each package's spread over zones and bands was the same.
    `new` prices the new-listings mix the same way, with the quarter's own
    package prices where there are any."""
    typical = statistics.median([_f(x["total_count"]) or 0 for x in national]) if national else 0
    nat = defaultdict(list)
    for x in national:
        tot = _f(x["total_count"]) or 0
        if tot < 0.5 * typical:
            continue                      # partial run
        nat[quarter(date.fromisoformat(x["run_date"]))].append(
            {k: (_f(x[f"{k}_count"]) or 0) / tot for k in PACKAGES})
    new = defaultdict(list)
    for x in new_mix:
        tot = _f(x.get("total_new")) or 0
        if x.get("usable", "yes") != "yes" or not tot:
            continue
        new[quarter(date.fromisoformat(x["run_date"]))].append(
            {k: (_f(x[f"{k}_new"]) or 0) / tot for k in PACKAGES})
    geo = defaultdict(list)
    for r in runs:
        geo[quarter(r["run_date"])].append(r)
    first = runs[0] if runs else None
    mean = lambda ds: {k: statistics.mean(x[k] for x in ds) for k in PACKAGES}
    out = []
    for q in sorted(set(nat) | set(geo)):
        row = {"quarter": q, "share": mean(nat[q]) if nat.get(q) else None, "arpa": None,
               "basis": "", "new_arpa": None, "new_share": mean(new[q]) if new.get(q) else None}
        if geo.get(q):
            row["arpa"] = statistics.mean(r["arpa"] for r in geo[q])
            row["avg_price"] = {k: statistics.mean(r["avg_price"][k] for r in geo[q]) for k in PACKAGES}
            row["share"] = row["share"] or mean([r["share"] for r in geo[q]])
            row["basis"] = f"zone x band x package grid, {len(geo[q])} runs"
        elif first and row["share"]:
            row["avg_price"] = first["avg_price"]
            row["arpa"] = mix_arpa(row["share"], first["avg_price"])
            row["basis"] = f"national mix x package list price of the {first['run_date']} grid"
        if row["new_share"] and row.get("avg_price"):
            row["new_arpa"] = mix_arpa(row["new_share"], row["avg_price"])
        out.append(row)
    return out


# ------------------------------------------------------------------ tiered price lists (cars)

def tier_floor(unit_range: str) -> int:
    """Lower bound of a volume tier: '201-500', '1 001 - 5 000', '15001+', 'Fler än 100 000'."""
    s = re.sub(r"(?<=\d)[\s\u00a0\u202f](?=\d)", "", unit_range or "")
    m = re.search(r"\d+", s)
    if not m:
        raise ValueError(f"no number in volume tier {unit_range!r}")
    v = int(m.group())
    return v + 1 if re.search(r"fler|mer|over|\bän\b", s, re.I) and "-" not in s else v


def list_at(history: list[dict], source: str, day: date) -> dict:
    """The price list of `source` in force on `day`, from the price history:
    (package, unit_range) -> price. If the history starts after `day`, the
    first list on file is used (the monitor cannot know earlier prices).
    Keys carry the list's year, so a relabelled list replaces the old one."""
    rows = sorted((r for r in history if r["source"] == source), key=lambda r: r["observed_at"])
    if not rows:
        return {}
    cut = max(day.isoformat(), rows[0]["observed_date"])
    state = {}
    for r in rows:
        if r["observed_date"] > cut:
            break
        if "exclude" in (r.get("quality_flag") or ""):
            continue                      # a recorded glitch, not a price
        key = (r["year"], r["subcategory"], r["package"], r["unit_range"])
        if r["event"] == "removed":
            state.pop(key, None)
        else:
            p = next((_f(r[f]) for f in ("price_from_nok", "price_to_nok", "price_per_month_nok")
                      if _f(r.get(f)) is not None), None)
            if p is not None:
                state[key] = p
    return state


def tier_table(state: dict, packages: tuple) -> list[tuple]:
    """[(tier label, {package: price})] from the lowest volume tier up; only
    tiers that carry a price for every package."""
    tiers = defaultdict(dict)
    for (_, _, pk, rng), p in state.items():
        if pk in packages and rng:
            tiers[rng][pk] = p
    full = [(rng, pp) for rng, pp in tiers.items() if all(k in pp for k in packages)]
    return sorted(full, key=lambda t: tier_floor(t[0]))


def weighted(shares: dict, prices: dict):
    s = sum(shares.values())
    return sum(shares[k] * prices[k] for k in shares) / s if s else None


def quarterly_shares(rows: list[dict], site: str, cols: dict) -> dict:
    """Mean weekly share per quarter. `cols` maps a price-list package name to
    its share column. Weeks with an empty sample are skipped. Also returns the
    sampling methods seen in the quarter, since shares are not comparable
    across the 2026-12 change."""
    by, methods = defaultdict(list), defaultdict(set)
    for r in rows:
        if r["site"] != site or not (_f(r.get("total")) or 0):
            continue
        q = quarter(date.fromisoformat(r["week"]))
        by[q].append({pk: (_f(r[c]) or 0) / 100 for pk, c in cols.items()})
        methods[q].add(r.get("sample_method") or "random")
    return {q: {"share": {pk: statistics.mean(x[pk] for x in v) for pk in cols},
                "weeks": len(v), "methods": sorted(methods[q])} for q, v in by.items()}


def bracket(value: float, tiers: list[tuple]) -> str:
    """Where a reported ARPA sits against mix-weighted prices that fall as volume rises."""
    if not tiers or value is None:
        return ""
    if value > tiers[0][1]:
        return f"above the highest list price (tier {tiers[0][0]})"
    if value < tiers[-1][1]:
        return f"below the lowest list price (tier {tiers[-1][0]})"
    for (a, pa), (b, pb) in zip(tiers, tiers[1:]):
        if pb <= value <= pa:
            return f"between tier {a} and tier {b}"
    return ""


def quarter_end(q: str) -> date:
    y, n = int(q[:4]), int(q[-1])
    first_of_next = date(y + (n == 4), n * 3 % 12 + 1, 1)
    return date.fromordinal(first_of_next.toordinal() - 1)


def tier_top(unit_range: str):
    """Upper bound of a closed tier ('201-500' -> 500); None for an open one."""
    s = re.sub(r"(?<=\d)[\s\u00a0\u202f](?=\d)", "", unit_range or "")
    m = re.search(r"\d+\s*[-\u2013\u2014]\s*(\d+)", s)
    return int(m.group(1)) if m else None


def ladder_average(tiers: list[tuple]) -> list[tuple]:
    """A marginal price ladder (each tier's price applies to the ads inside
    it) turned into the average price per ad for a buyer whose volume is the
    top of each tier. The open top tier has no top and is left out."""
    out, spent, prev_top = [], defaultdict(float), 0
    for rng, prices in tiers:
        top = tier_top(rng)
        if top is None:
            break
        for k, p in prices.items():
            spent[k] += (top - prev_top) * p
        out.append((rng, {k: spent[k] / top for k in prices}))
        prev_top = top
    return out
