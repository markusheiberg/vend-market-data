import unittest
from datetime import date, timedelta

import gap_estimates as ge

D = date.fromisoformat


def listing(d, metric, value, flag=""):
    return {"date": d.isoformat(), "grain": "daily", "country": "NO", "site": "finn.no",
            "vertical": "real_estate_homes", "segment": "", "package": "", "metric": metric,
            "value": str(value), "unit": "count", "is_sample": "0", "quality_flag": flag, "source": "x"}


class StockTest(unittest.TestCase):
    def test_straight_line(self):
        s = {D("2026-11-01"): 100.0, D("2026-11-05"): 60.0}
        got = ge.stock(s, D("2026-11-02"), D("2026-11-04"))
        self.assertEqual([got[d] for d in sorted(got)], [90.0, 80.0, 70.0])

    def test_no_far_side_gives_nothing(self):
        self.assertEqual(ge.stock({D("2026-11-01"): 100.0}, D("2026-11-02"), D("2026-11-04")), {})


class FlowTest(unittest.TestCase):
    def setUp(self):
        # Aug-Oct complete at 10 a day, November 1 and 17-30 at 10 a day
        self.s = {}
        d = D("2026-08-01")
        while d <= D("2026-11-30"):
            if not D("2026-11-02") <= d <= D("2026-11-16"):
                self.s[d] = 10.0
            d += timedelta(days=1)

    def test_weekday_without_anchor(self):
        vals, how = ge.flow(self.s, D("2026-11-02"), D("2026-11-16"), {})
        self.assertEqual(how, "weekday")
        self.assertEqual(len(vals), 15)
        self.assertTrue(all(v == 10.0 for v in vals.values()))

    def test_anchor_sets_the_month_total(self):
        # anchor = half the scrape in Aug-Oct, so ratio 2; November anchor 200 -> month 400
        anchor = {(2026, 8): 155.0, (2026, 9): 150.0, (2026, 10): 155.0, (2026, 11): 200.0}
        vals, how = ge.flow(self.s, D("2026-11-02"), D("2026-11-16"), anchor)
        self.assertEqual(how, "anchored")
        self.assertAlmostEqual(sum(vals.values()), 400 - 150, places=6)


class EstimateTest(unittest.TestCase):
    def test_rows_are_flagged_and_only_fill_holes(self):
        rows = []
        d = D("2026-10-01")
        while d <= D("2026-11-30"):
            if not D("2026-11-02") <= d <= D("2026-11-16"):
                rows += [listing(d, "listings", 1000), listing(d, "new_listings", 10)]
            d += timedelta(days=1)
        spec = [{"event_id": "E21", "site": "finn.no", "vertical": "real_estate_homes", "segment": "",
                 "date_from": "2026-11-02", "date_to": "2026-11-16", "anchor": "", "note": ""}]
        out = ge.estimate(rows, [], spec)
        self.assertEqual(len(out), 30)
        self.assertEqual({r["quality_flag"] for r in out}, {"estimate:E21"})
        self.assertTrue(all(r["source"].startswith("gap_estimates.py") for r in out))
        self.assertTrue(all("2026-11-02" <= r["date"] <= "2026-11-16" for r in out))
        self.assertEqual(list(out[0]), ge.COLS)


class OverlayTest(unittest.TestCase):
    def test_estimate_fills_a_hole_and_never_replaces_a_scraped_day(self):
        import volume_model as vm
        key = ("finn.no", "real_estate_homes", "", "new_listings")
        series = {key: {D("2026-11-01"): 10.0}}
        est = [listing(D("2026-11-01"), "new_listings", 99, "estimate:E21"),
               listing(D("2026-11-02"), "new_listings", 20, "estimate:E21"),
               listing(D("2026-11-03"), "new_listings", 30)]  # not flagged: ignored
        out, added = vm.with_estimates(series, est)
        self.assertEqual(out[key], {D("2026-11-01"): 10.0, D("2026-11-02"): 20.0})
        self.assertEqual(added, {key: 1})
        self.assertEqual(series[key], {D("2026-11-01"): 10.0})


class ProposalTest(unittest.TestCase):
    def rows(self, hole):
        out, d = [], D("2026-10-01")
        while d <= D("2026-11-30"):
            if not hole[0] <= d <= hole[1]:
                out += [listing(d, "listings", 1000), listing(d, "new_listings", 10)]
            d += timedelta(days=1)
        return out

    def spec(self, decision):
        return [{"event_id": "E21", "site": "finn.no", "vertical": "real_estate_*", "segment": "",
                 "date_from": "2026-11-02", "date_to": "2026-11-16", "anchor": "", "decision": decision, "note": ""}]

    def test_an_undecided_gap_is_proposed_with_its_fill(self):
        got = ge.proposals(self.rows((D("2026-11-02"), D("2026-11-16"))), [], [])
        self.assertEqual(len(got), 1)
        self.assertEqual((got[0]["date_from"], got[0]["date_to"], got[0]["days"]), ("2026-11-02", "2026-11-16", 15))
        self.assertEqual((got[0]["new_listings_sum"], got[0]["stock_mean"]), (150, 1000))
        self.assertIn("finn.no / real_estate_homes", ge.proposals_md(got))

    def test_a_short_hole_is_not_proposed(self):
        self.assertEqual(ge.proposals(self.rows((D("2026-11-02"), D("2026-11-05"))), [], []), [])

    def test_a_decided_gap_is_not_proposed_and_leave_is_not_filled(self):
        rows = self.rows((D("2026-11-02"), D("2026-11-16")))
        for decision in ("estimate", "leave"):
            self.assertEqual(ge.proposals(rows, [], self.spec(decision)), [])
        self.assertEqual(ge.estimate(rows, [], [{**self.spec("leave")[0], "vertical": "real_estate_homes"}]), [])

    def test_an_acknowledged_series_is_skipped(self):
        acks = [{"site": "finn.no", "vertical": "real_estate_homes", "segment": "*", "metric": "*", "reason": ""}]
        self.assertEqual(ge.proposals(self.rows((D("2026-11-02"), D("2026-11-16"))), [], [], acks), [])


if __name__ == "__main__":
    unittest.main()
