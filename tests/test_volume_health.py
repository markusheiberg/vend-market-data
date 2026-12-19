"""Volume model and the weekly health check. Offline, stdlib only."""
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import health_check as hc  # noqa: E402
import volume_model as vm  # noqa: E402


def row(day, site, metric, value, segment="dealer", grain="daily", flag="", vertical="mobility_cars"):
    return {"date": day.isoformat(), "grain": grain, "site": site, "vertical": vertical, "segment": segment,
            "metric": metric, "value": str(value), "quality_flag": flag}


class VolumeTest(unittest.TestCase):
    def setUp(self):
        days = [date(2026, 7, 1) + timedelta(days=i) for i in range(92)]
        rows = [row(d, "a.no", "new_listings", 100) for d in days[:46]]          # half the quarter scraped
        rows += [row(d, "a.no", "listings", 300) for d in days] + [row(d, "b.no", "listings", 100) for d in days[:31]]
        rows += [row(days[0], "a.no", "new_listings", 9999, flag="outlier")]
        self.s = vm.daily_series(rows)

    def test_flow_is_grossed_to_the_full_quarter_and_flagged_values_dropped(self):
        tot, n, days = vm.quarterly_flow(self.s[("a.no", "mobility_cars", "dealer", "new_listings")])["2026Q3"]
        self.assertEqual((tot, n, days), (9200, 46, 92))

    def test_calibration_blanks_the_ratio_on_thin_coverage(self):
        flow = vm.quarterly_flow(self.s[("a.no", "mobility_cars", "dealer", "new_listings")])
        got = vm.calibrate(flow, {"2026Q3": 4600, "2026Q2": 5000})
        self.assertEqual([x["quarter"] for x in got], ["2026Q2", "2026Q3"])
        self.assertIsNone(got[1]["ratio"])                      # 46 of 92 days is under 60%
        self.assertEqual(vm.calibrate(flow, {"2026Q3": 4600}, min_coverage=0.5)[0]["ratio"], 2.0)

    def test_shares_only_for_months_both_sites_have(self):
        got = vm.shares(self.s, [("a", [("a.no", "mobility_cars", "dealer", "listings")]),
                                 ("b", [("b.no", "mobility_cars", "dealer", "listings")])])
        self.assertEqual([x["month"] for x in got], [(2026, 7)])
        self.assertAlmostEqual(got[0]["share"]["a"], 0.75)

    def test_combine_needs_every_part(self):
        both = vm.combine(self.s, [("a.no", "mobility_cars", "dealer", "listings"),
                                   ("b.no", "mobility_cars", "dealer", "listings")])
        self.assertEqual((len(both), set(both.values())), (31, {400}))
        self.assertEqual(vm.combine(self.s, [("a.no", "mobility_cars", "dealer", "listings"), ("x", "", "", "")]), {})

    def test_splice_ratio(self):
        self.assertEqual(vm.splice({(2026, 7): 100, (2026, 6): 90}, {(2026, 7): 105})[0]["ratio"], 1.05)


class HealthTest(unittest.TestCase):
    def test_stale_series_are_listed_unless_acknowledged(self):
        today = date(2026, 12, 19)
        rows = [row(today - timedelta(days=1), "live.no", "listings", 5),
                row(today - timedelta(days=60), "dead.no", "listings", 5),
                row(today - timedelta(days=60), "retired.no", "listings", 5),
                row(today - timedelta(days=1), "blanked.no", "listings", 5, flag="outlier"),
                row(today - timedelta(days=9), "blanked.no", "listings", 5),
                row(today - timedelta(days=12), "weekly.no", "package_share", 5, grain="weekly"),
                row(today - timedelta(days=40), "census.se", "median_price", 5, grain="weekly")]
        acks = [{"site": "retired.no", "vertical": "*", "segment": "*", "metric": "*"}]
        got = [s.split(" / ")[0] for s, *_ in hc.stale_listings(rows, acks, today)]
        self.assertEqual(got, ["blanked.no", "dead.no", "census.se"])

    def test_the_whole_feed_stopping_is_reported(self):
        today = date(2026, 12, 19)
        got = hc.stale_listings([row(today - timedelta(days=8), "a.no", "listings", 5)], [], today)
        self.assertTrue(got[0][0].startswith("ALL daily series"))

    def test_external_and_prices(self):
        today = date(2026, 12, 19)
        ext = [{"series": "x", "country": "NO", "date": "2026-11-30"}, {"series": "y", "country": "SE", "date": "2026-07-31"}]
        self.assertEqual([s for s, *_ in hc.stale_external(ext, today)], ["y / SE"])
        prices = [{"source": "a", "last_scraped_at": "2026-12-19T04:00"}, {"source": "b", "last_scraped_at": "2026-12-04T04:00"}]
        self.assertEqual([s for s, *_ in hc.stale_prices(prices, today)], ["price list b"])


if __name__ == "__main__":
    unittest.main()
