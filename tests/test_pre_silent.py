"""Offline tests for fetch_pre_silent.py: the letter parser on text shaped like
the release page and like the PDF, and the failures that must not be guessed past."""
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import fetch_pre_silent as ps  # noqa: E402
import volume_model as vm  # noqa: E402

LETTER = """Vend pre-silent newsletter
Some text about the quarter.
Overview of ad volume data for October and November 2026 (combined)
Mobility
New approved ads
Norway Professional: 116k, 8% YoY
Norway Private: 51k, -1% YoY
Sweden Professional: 155k, -5% YoY
Sweden Private: 65k, -8% YoY
Denmark Professional: 50k1
Denmark Private: 25k, 28% YoY
Real Estate
New approved ads
Norway total: 32k, -8% YoY
Norway Residential for sale: 17k, -4% YoY
Number of offices (monthly average over the period)
Finland: 1,537
Jobs
New approved ads
Norway total: 19k, -3% YoY
Recommerce
Transacted GMV
Norway: NOK 536m, 25% YoY
Sweden: SEK 149m, 21% YoY

1 Not comparable with last year after a change
of definition.
Contacts
Someone
"""


class ParseTest(unittest.TestCase):
    def setUp(self):
        self.rows = {(r["vertical"], r["metric"], r["segment"]): r for r in ps.parse(LETTER)}

    def test_period_and_quarter(self):
        r = self.rows[("Mobility", "New approved ads", "Norway Professional")]
        self.assertEqual((r["quarter"], r["period_start"], r["period_end"]), ("2026Q4", "2026-10-01", "2026-11-30"))
        self.assertEqual((r["value"], r["unit"], r["yoy_pct"]), ("116", "thousand_ads", "8"))

    def test_negative_yoy_and_one_spelling_of_total(self):
        r = self.rows[("Real Estate", "New approved ads", "Norway Total")]
        self.assertEqual((r["value"], r["yoy_pct"]), ("32", "-8"))
        self.assertIn(("Jobs", "New approved ads", "Norway Total"), self.rows)

    def test_footnote_attaches_and_no_yoy_is_blank(self):
        r = self.rows[("Mobility", "New approved ads", "Denmark Professional")]
        self.assertEqual((r["value"], r["yoy_pct"]), ("50", ""))
        self.assertEqual(r["note"], "Not comparable with last year after a change of definition.")

    def test_currency_and_offices(self):
        r = self.rows[("Recommerce", "Transacted GMV", "Norway")]
        self.assertEqual((r["value"], r["unit"], r["yoy_pct"]), ("536", "NOK_m", "25"))
        r = self.rows[("Real Estate", "Number of offices (monthly average over the period)", "Finland")]
        self.assertEqual((r["value"], r["unit"]), ("1537", "offices"))

    def test_stops_at_contacts(self):
        self.assertEqual(len(self.rows), 12)

    def test_missing_heading_raises(self):
        with self.assertRaises(ValueError):
            ps.parse(LETTER.replace("Overview of ad volume data", "Volumes"))

    def test_too_few_rows_raises(self):
        cut = LETTER.split("Real Estate")[0]
        with self.assertRaises(ValueError):
            ps.parse(cut)

    def test_merge_keeps_stored_rows_and_replaces_by_key(self):
        new = ps.parse(LETTER)
        old = [dict(new[0], value="1"), dict(new[0], quarter="2025Q4", value="107")]
        got = {(r["quarter"], r["segment"]): r["value"] for r in ps.merge(old, new)
               if r["segment"] == "Norway Professional"}
        self.assertEqual(got, {("2026Q4", "Norway Professional"): "116", ("2025Q4", "Norway Professional"): "107"})


class PeriodFlowTest(unittest.TestCase):
    def test_mean_day_times_days(self):
        s = {date(2026, 10, 1): 10.0, date(2026, 10, 2): 20.0, date(2026, 12, 1): 99.0}
        self.assertEqual(vm.period_flow(s, date(2026, 10, 1), date(2026, 11, 30)), (15.0 * 61, 2, 61))
        self.assertEqual(vm.period_flow({}, date(2026, 10, 1), date(2026, 11, 30)), (None, 0, 61))


class FillTest(unittest.TestCase):
    def test_missing_days_take_their_weekday_mean(self):
        # two weeks: weekdays 100, weekends 10. The second weekend is missing.
        first = date(2026, 10, 5)                                   # a Monday
        s = {date.fromordinal(first.toordinal() + i): (10.0 if i % 7 >= 5 else 100.0) for i in range(12)}
        tot, n, days = vm.filled_total(s, first, date(2026, 10, 18))
        self.assertEqual((tot, n, days), (10 * 100 + 4 * 10, 12, 14))      # a plain mean would give 1,190

    def test_weekday_never_scraped_takes_the_overall_mean(self):
        s = {date(2026, 10, 5): 100.0, date(2026, 10, 6): 50.0}
        self.assertEqual(vm.filled_total(s, date(2026, 10, 5), date(2026, 10, 7))[0], 225.0)

    def test_quarterly_flow_uses_it(self):
        s = {date(2026, 7, 1): 10.0}
        self.assertEqual(vm.quarterly_flow(s)["2026Q3"], (920.0, 1, 92))

    def test_interval_flow_spreads_runs_and_skips_gaps(self):
        runs = [(date(2026, 9, 27), date(2026, 10, 4), 700),        # 3 of its 7 days fall in September
                (date(2026, 10, 4), date(2026, 10, 11), 1400)]
        tot, n, days = vm.interval_flow(runs, date(2026, 10, 1), date(2026, 10, 31))
        self.assertEqual((n, days), (11, 31))
        self.assertAlmostEqual(tot, (4 * 100 + 7 * 200) / 11 * 31)
        self.assertEqual(vm.interval_flow([], date(2026, 10, 1), date(2026, 10, 31)), (None, 0, 31))


class AnchorTest(unittest.TestCase):
    def setUp(self):
        # Aug-Oct fully scraped at 15, 16, 17 a day; November only its first 10 days
        self.s = {}
        for m, v, last in ((8, 15.0, 31), (9, 16.0, 30), (10, 17.0, 31), (11, 99.0, 10)):
            for day in range(1, last + 1):
                self.s[date(2026, m, day)] = v
        self.anchor = {(2026, 8): 310.0, (2026, 9): 300.0, (2026, 10): 310.0, (2026, 11): 200.0}

    def test_thin_month_takes_the_anchor_times_the_recent_ratio(self):
        ratio = (15 * 31 / 310 + 16 * 30 / 300 + 17 * 31 / 310) / 3
        tot, est, months = vm.anchored_flow(self.s, self.anchor, date(2026, 10, 1), date(2026, 11, 30))
        self.assertEqual((est, months), (1, 2))
        self.assertAlmostEqual(tot, 17 * 31 + 200 * ratio)

    def test_full_months_are_left_as_scraped(self):
        self.assertEqual(vm.anchored_flow(self.s, self.anchor, date(2026, 9, 1), date(2026, 10, 31)),
                         (16.0 * 30 + 17.0 * 31, 0, 2))

    def test_no_anchor_for_the_thin_month_gives_nothing(self):
        del self.anchor[(2026, 11)]
        self.assertIsNone(vm.anchored_flow(self.s, self.anchor, date(2026, 10, 1), date(2026, 11, 30))[0])

    def test_monthly_sum_needs_every_month(self):
        self.assertEqual(vm.monthly_sum(self.anchor, date(2026, 10, 1), date(2026, 11, 30)), (510.0, 61, 61))
        self.assertEqual(vm.monthly_sum(self.anchor, date(2026, 11, 1), date(2026, 12, 31)), (None, 30, 61))


if __name__ == "__main__":
    unittest.main()
