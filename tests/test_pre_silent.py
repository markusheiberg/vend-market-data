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


if __name__ == "__main__":
    unittest.main()
