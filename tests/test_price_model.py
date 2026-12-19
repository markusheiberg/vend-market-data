"""List-price ARPA arithmetic. Offline, stdlib only."""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import price_model as pm  # noqa: E402

PRICES = pm.home_prices([
    {"year": y, "geo_zone": "1", "price_band": b, "package": k, "price_nok_ex_vat": p * f}
    for y, f in (("2026", 1), ("2027", 1.1))
    for b, base in (("LAV", 1000), ("HOY", 2000))
    for k, p in (("large", base * 3), ("medium", base * 2), ("small", base))])


def grid(run, band, large, medium, small, zone="Geo 1"):
    return {"run_date": run, "geo_zone": zone, "zone_description": "z", "price_bracket": band,
            "large_count": large, "medium_count": medium, "small_count": small,
            "total_count": large + medium + small}


class HomesTest(unittest.TestCase):
    def setUp(self):
        self.cells = pm.homes_cells([grid("2026-09-11", "LAV", 1, 1, 2), grid("2026-09-11", "HOY", 2, 0, 0),
                                     grid("2026-09-11", "UNKNOWN", 5, 5, 5),
                                     grid("2026-09-11", "LAV", 9, 9, 9, zone="UNKNOWN")], PRICES)

    def test_unpriceable_cells_are_left_out(self):
        self.assertEqual([c["band"] for c in self.cells], ["LAV", "HOY"])

    def test_run_arpa_is_revenue_over_listings(self):
        run = pm.homes_runs(self.cells)[0]
        # LAV: 3000 + 2000 + 2*1000 = 7000; HOY: 2*6000 = 12000; 6 listings
        self.assertAlmostEqual(run["arpa"], 19000 / 6)
        self.assertAlmostEqual(run["avg_price"]["large"], (3000 + 12000) / 3)
        self.assertAlmostEqual(run["share"]["small"], 2 / 6)
        self.assertAlmostEqual(run["all"]["small"], (4 * 1000 + 2 * 2000) / 6)

    def test_reprice_at_next_years_list(self):
        self.assertAlmostEqual(pm.reprice(self.cells, PRICES, 2027), 1.1 * 19000 / 6)
        self.assertIsNone(pm.reprice(self.cells, PRICES, 2030))

    def test_price_year_falls_back_to_the_nearest(self):
        self.assertEqual(pm.price_year(PRICES, 2026), 2026)
        self.assertEqual(pm.price_year(PRICES, 2029), 2027)
        self.assertEqual(pm.price_year(PRICES, 2024), 2026)

    def test_quarters_use_the_grid_then_the_national_mix(self):
        runs = pm.homes_runs(self.cells)
        national = [{"run_date": "2026-05-17", "large_count": 50, "medium_count": 50, "small_count": 0,
                     "total_count": 100},
                    {"run_date": "2026-05-24", "large_count": 1, "medium_count": 0, "small_count": 0,
                     "total_count": 1}]            # partial run, ignored
        new = [{"run_date": "2026-09-13", "large_new": 0, "medium_new": 0, "small_new": 10, "total_new": 10,
                "usable": "yes"},
               {"run_date": "2026-09-20", "large_new": 10, "medium_new": 0, "small_new": 0, "total_new": 10,
                "usable": "no"}]
        q2, q3 = pm.homes_quarters(runs, national, new)
        self.assertEqual((q2["quarter"], q3["quarter"]), ("2026Q2", "2026Q3"))
        self.assertAlmostEqual(q2["arpa"], 0.5 * 5000 + 0.5 * 2000)   # avg list: large 5000, medium 2000
        self.assertIn("national mix", q2["basis"])
        self.assertAlmostEqual(q3["arpa"], 19000 / 6)
        self.assertAlmostEqual(q3["new_arpa"], 1000)                  # all Small, at Small's average list price


def price(source, day, pk, rng, p, event="new", year="2026", flag=""):
    return {"source": source, "observed_date": day, "observed_at": day + "T04:00:00", "event": event,
            "year": year, "subcategory": "bilannonser", "package": pk, "unit_range": rng,
            "price_from_nok": p, "price_to_nok": "", "price_per_month_nok": "", "quality_flag": flag}


class TierTest(unittest.TestCase):
    def test_tier_bounds(self):
        self.assertEqual([pm.tier_floor(x) for x in ("0-30", "1 001 - 5 000", "15001+", "Fler än 100 000")],
                         [0, 1001, 15001, 100001])
        self.assertEqual([pm.tier_top(x) for x in ("0-30", "1 001 - 5 000", "15001+", "Fler än 100 000")],
                         [30, 5000, None, None])

    def test_list_at_follows_changes_removals_and_ignores_glitches(self):
        h = [price("s", "2026-07-12", "A", "0-30", 100),
             price("s", "2026-10-02", "A", "0-30", 5, event="changed", flag="exclude:E15"),
             price("s", "2026-11-01", "A", "0-30", 120, event="changed"),
             price("s", "2026-12-08", "A", "0-30", 120, event="removed"),
             price("s", "2026-12-08", "A", "0-30", 130, year="2027"),
             price("other", "2026-07-12", "A", "0-30", 999)]
        at = lambda day: list(pm.list_at(h, "s", date.fromisoformat(day)).values())
        self.assertEqual(at("2026-03-31"), [100])     # before the history starts: the first list on file
        self.assertEqual(at("2026-10-15"), [100])
        self.assertEqual(at("2026-11-30"), [120])
        self.assertEqual(at("2026-12-31"), [130])

    def test_ladder_average_and_bracket(self):
        h = [price("s", "2026-07-12", pk, rng, p) for pk, mult in (("A", 1), ("B", 2))
             for rng, p in (("0-10", 100 * mult), ("11-20", 50 * mult), ("21+", 10 * mult))]
        tiers = pm.tier_table(pm.list_at(h, "s", date(2026, 9, 30)), ("A", "B"))
        self.assertEqual([t for t, _ in tiers], ["0-10", "11-20", "21+"])
        avg = pm.ladder_average(tiers)
        self.assertEqual([t for t, _ in avg], ["0-10", "11-20"])        # the open tier has no top
        self.assertAlmostEqual(avg[1][1]["A"], (10 * 100 + 10 * 50) / 20)
        mixed = [(t, pm.weighted({"A": 0.5, "B": 0.5}, p)) for t, p in avg]
        self.assertAlmostEqual(mixed[0][1], 150)
        self.assertIn("between tier 0-10 and tier 11-20", pm.bracket(130, mixed))
        self.assertIn("above", pm.bracket(200, mixed))
        self.assertIn("below", pm.bracket(50, mixed))

    def test_quarterly_shares(self):
        rows = [{"week": "2026-07-06", "site": "finn", "total": "10", "basis_pct": "40", "premium_pct": "60"},
                {"week": "2026-07-13", "site": "finn", "total": "10", "basis_pct": "20", "premium_pct": "80",
                 "sample_method": "newest"},
                {"week": "2026-07-20", "site": "finn", "total": "0", "basis_pct": "", "premium_pct": ""},
                {"week": "2026-07-06", "site": "blocket", "total": "10", "basis_pct": "90", "premium_pct": "10"}]
        q = pm.quarterly_shares(rows, "finn", {"Basis": "basis_pct", "Premium": "premium_pct"})["2026Q3"]
        self.assertAlmostEqual(q["share"]["Basis"], 0.3)
        self.assertEqual((q["weeks"], q["methods"]), (2, ["newest", "random"]))
        self.assertEqual(pm.quarter_end("2026Q4"), date(2026, 12, 31))


class NewInputsTest(unittest.TestCase):
    TIERS = [("0-30", {"B": 100.0, "P": 200.0}), ("31-100", {"B": 80.0, "P": 160.0}),
             ("101+", {"B": 50.0, "P": 100.0})]

    def test_price_at_volume(self):
        m = pm.price_at_volume(self.TIERS, 52, True)
        self.assertAlmostEqual(m["B"], (30 * 100 + 22 * 80) / 52)
        self.assertAlmostEqual(pm.price_at_volume(self.TIERS, 200, True)["P"],
                               (30 * 200 + 70 * 160 + 100 * 100) / 200)
        self.assertEqual(pm.price_at_volume(self.TIERS, 52, False)["B"], 80.0)     # read off, not walked
        self.assertEqual(pm.price_at_volume(self.TIERS, 5000, False)["B"], 50.0)
        self.assertEqual(pm.tier_of(self.TIERS, 52), "31-100")
        self.assertEqual(pm.price_at_volume([], 52, True), {})

    def test_dealer_arpa(self):
        hist = [{"package": "basis", "annual_listings": "52", "runs_in_window": "40", "dealers": "10"},
                {"package": "premium", "annual_listings": "208", "dealers": "1"},
                {"package": "unknown", "annual_listings": "468", "dealers": "9"}]      # not on the price list
        got = pm.dealer_arpa(hist, self.TIERS, {"basis": "B", "premium": "P"}, True)
        small = (30 * 100 + 22 * 80) / 52                       # 52 ads a year
        big = (30 * 200 + 70 * 160 + 108 * 100) / 208           # 208 a year
        self.assertAlmostEqual(got["arpa"], (520 * small + 208 * big) / 728)
        self.assertEqual((got["ads"], got["dealers"]), (728, 11))
        self.assertEqual(got["weeks"], 40)
        self.assertAlmostEqual(got["tier_share"]["101+"], 208 / 728)
        self.assertIsNone(pm.dealer_arpa([], self.TIERS, {"basis": "B"}, True))

    def test_homes_new_quarters_pools_and_skips_unusable(self):
        runs = [{"run_date": date(2026, 10, 4), "total": 300, "arpa": 5000.0, "n": {"large": 200, "medium": 90, "small": 10}},
                {"run_date": date(2026, 10, 11), "total": 100, "arpa": 6000.0, "n": {"large": 80, "medium": 20, "small": 0}},
                {"run_date": date(2026, 10, 18), "total": 999, "arpa": 1.0, "n": {"large": 999, "medium": 0, "small": 0}}]
        q = pm.homes_new_quarters(runs, {date(2026, 10, 18)})["2026Q4"]
        self.assertAlmostEqual(q["arpa"], (300 * 5000 + 100 * 6000) / 400)
        self.assertEqual((q["runs"], q["listings"]), (2, 400))
        self.assertAlmostEqual(q["share"]["large"], 0.7)

    def test_job_mix_and_arpa(self):
        facets = [{"run_date": "2026-12-19", "facet": "extent", "label": "Heltid", "listings": "800"},
                  {"run_date": "2026-12-19", "facet": "extent", "label": "Deltid", "listings": "200"},
                  {"run_date": "2026-12-19", "facet": "occupation", "label": "Sykepleier", "listings": "300"},
                  {"run_date": "2026-12-19", "facet": "occupation", "label": "Ingeniør", "listings": "100"},
                  {"run_date": "2026-12-19", "facet": "occupation", "label": "Ledelse", "listings": "100"},
                  {"run_date": "2026-12-19", "facet": "industry", "label": "IT", "listings": "5"},
                  {"run_date": "2026-12-20", "facet": "occupation", "label": "Ledelse", "listings": "100"}]
        mix = pm.job_mix(facets)
        self.assertEqual(len(mix), 1)                            # a day without the extent pair is left out
        self.assertAlmostEqual(mix[0]["full_share"], 0.8)
        prices = {("full", "K2"): 100.0, ("part", "K2"): 50.0, ("full", "K4"): 200.0, ("part", "K4"): 100.0}
        a = pm.job_arpa(0.8, mix[0]["occupation"], {"Sykepleier": "K2", "Ingeniør": "K4"}, prices)
        self.assertAlmostEqual(a["low"], 90.0)
        self.assertAlmostEqual(a["high"], 180.0)
        self.assertAlmostEqual(a["arpa"], (300 * 90 + 100 * 180) / 400)
        self.assertAlmostEqual(a["coverage"], 0.8)
        self.assertIsNone(pm.job_arpa(0.8, {}, {}, {("full", "K2"): 1.0}))          # no part-time price
        self.assertIsNone(pm.job_arpa(0.8, {"x": 1}, {}, prices)["arpa"])           # nothing mapped


if __name__ == "__main__":
    unittest.main()
