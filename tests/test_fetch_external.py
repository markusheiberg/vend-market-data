"""Offline tests for fetch_external.py: each source's parser on a small payload
shaped like the real response, and the merge rules."""
import io
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import fetch_external as fx  # noqa: E402

TODAY = date(2026, 12, 19)


def by_date(rows):
    return {r["date"]: float(r["value"]) for r in rows}


class ParserTest(unittest.TestCase):
    def test_ofv_both_years_and_drops_the_running_month(self):
        payload = {"data": {"personbiler": {
            "thisYearLabel": "2026", "prevYearLabel": "2025",
            "monthly": [{"label": "Okt", "current": 15725, "previous": 14000},
                        {"label": "Nov", "current": 20669, "previous": 15000},
                        {"label": "Des", "current": 9000, "previous": 16000}]}}}
        got = by_date(fx.parse_ofv(payload, TODAY))
        self.assertEqual(got["2026-11-30"], 20669)
        self.assertEqual(got["2025-12-31"], 16000)
        self.assertNotIn("2026-12-31", got)      # December is not over

    def test_dst_skips_missing_values(self):
        text = "\ufeffEJER;DRIV;TID;INDHOLD\nI alt;I alt;2026M10;27477\nI alt;I alt;2026M11;21756\nI alt;I alt;2026M12;..\n"
        rows = fx.parse_dst(text, "new_car_registrations", "BIL51", TODAY)
        self.assertEqual(by_date(rows), {"2026-10-31": 27477, "2026-11-30": 21756})
        self.assertEqual(rows[0]["country"], "DK")

    def test_scb_sums_fuels(self):
        payload = {"columns": [{"code": "Region"}, {"code": "Drivmedel"}, {"code": "Tid"},
                               {"code": "TK1001AA"}],
                   "data": [{"key": ["00", "100", "2026M11"], "values": ["100"]},
                            {"key": ["00", "120", "2026M11"], "values": ["250"]},
                            {"key": ["00", "130", "2026M11"], "values": [".."]}]}
        self.assertEqual(by_date(fx.parse_scb(payload, TODAY)), {"2026-11-30": 350})

    def test_nav_link_reads_year_from_file_name(self):
        html = ('<a href="/_/attachment/download/abc/202611_STIL030_x.xlsx">a</a>'
                '<a href="/_/attachment/download/def/202611_STIL020_Tidsserie%20maaned.xlsx">b</a>')
        url, year = fx.nav_link(html)
        self.assertTrue(url.endswith("202611_STIL020_Tidsserie%20maaned.xlsx"))
        self.assertEqual(year, 2026)
        with self.assertRaises(ValueError):
            fx.nav_link("<a href='/nothing'>x</a>")

    def test_nav_reads_the_total_row(self):
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "1. Antall"
        ws.append(["Tilgang ledige stillinger"])
        ws.append(["Yrke", "Januar", "Februar", "Desember"])
        ws.append(["Ledelse", 10, 20, 5])
        ws.append(["I alt", 40000, 38000, 1])
        buf = io.BytesIO()
        wb.save(buf)
        got = by_date(fx.parse_nav(buf.getvalue(), 2026, TODAY))
        self.assertEqual(got, {"2026-01-31": 40000, "2026-02-28": 38000})


class MergeTest(unittest.TestCase):
    def r(self, value, method, fetched=""):
        return {"date": "2026-11-30", "country": "NO", "series": "x", "value": value,
                "method": method, "fetched": fetched}

    def test_api_beats_seed_and_manual(self):
        out = fx.merge([self.r("1", "seed")], [self.r("2", "manual")], [self.r("3", "api")])
        self.assertEqual((out[0]["value"], out[0]["method"]), ("3", "api"))

    def test_unchanged_value_keeps_its_first_fetch_date(self):
        out = fx.merge([self.r("3", "api", "2026-12-01")], [self.r("3.0", "api", "2026-12-19")])
        self.assertEqual(out[0]["fetched"], "2026-12-01")

    def test_stale_flag(self):
        row = dict(self.r("1", "seed"), date="2026-07-31", source="Vroom")
        self.assertIn("STALE", fx.status([row], TODAY)[0])
        self.assertIn("ok", fx.status([dict(row, date="2026-11-30")], TODAY)[0])


if __name__ == "__main__":
    unittest.main()
