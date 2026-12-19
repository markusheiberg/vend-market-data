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


class PressReleaseTest(unittest.TestCase):
    """Sentences copied from the releases of November / December 2026."""

    def test_ofv_statistics_page(self):
        html = ("<h2>Registreringer og eierskifter — personbiler</h2> Forrige måned <b>november 2026</b> "
                "Førstegangsregistrerte nye 20 669 +3,9 % Bruktimporterte 541 −28,1 % "
                "<td>Eierskifter</td><td>41\u00a0661</td><td>−3,5 %</td> 499 965")
        got = fx.parse_ofv_used_page(fx.page_text(html), TODAY)
        self.assertEqual(by_date(got), {"2026-11-30": 41661})
        with self.assertRaises(ValueError):
            fx.parse_ofv_used_page("ingen tabell her", TODAY)

    def test_ofv_article_and_sitemap_filter(self):
        text = "Det ble registrert 47 199 eierskifter av personbiler i oktober, 2,7 prosent færre"
        self.assertEqual(by_date(fx.parse_ofv_used_article(text, "u", TODAY)), {"2026-10-31": 47199})
        self.assertEqual(fx.parse_ofv_used_article("om fylkesveier", "u", TODAY), [])
        sm = ("<url><loc>https://ofv.no/aktuelt/elbilen-storst-i-bruktmarkedet</loc><lastmod>2026-11-10T1</lastmod></url>"
              "<url><loc>https://ofv.no/aktuelt/bruktbil-gammel</loc><lastmod>2026-03-10T1</lastmod></url>"
              "<url><loc>https://ofv.no/aktuelt/nybilsalget</loc><lastmod>2026-12-01T1</lastmod></url>")
        self.assertEqual(fx.ofv_used_articles(sm, TODAY), ["https://ofv.no/aktuelt/elbilen-storst-i-bruktmarkedet"])

    def test_vroom_takes_the_month_not_the_year_to_date(self):
        text = ("Begagnatförsäljning ÅF- bilar <10 år Juli 2026 YTD 2026 Antal bilar 34 591 223 283 "
                "Utveckling vs 2025 (%) -5% -1%")
        self.assertEqual(by_date(fx.parse_vroom(text, "u", TODAY)), {"2026-07-31": 34591})
        with self.assertRaises(ValueError):
            fx.parse_vroom("Nyregistreringar juli 2026", "u", TODAY)

    def test_vroom_links_ignore_other_releases(self):
        base = "https://www.mynewsdesk.com/se/vroom/pressreleases/"
        html = (f'<a href="{base}bilmarknaden-november-2026-3422737">a</a>'
                f'<a href="{base}bilmarknaden-november-2026-3422737">a</a>'
                f'<a href="{base}bilmarknaden-augusti-2025-3422741">b</a>'
                f'<a href="{base}stark-utveckling-foer-husbilsmarknaden-3455456">c</a>')
        self.assertEqual(len(fx.vroom_links(html)), 2)

    def test_eiendom_norge(self):
        text = ("I november ble det solgt 7.015 boliger i Norge, noe som er 6 prosent færre. Så langt i år "
                "er det solgt 98.766 boliger i Norge. I november ble det lagt ut 6.340 boliger for salg i Norge.")
        got = {r["series"]: (r["date"], float(r["value"])) for r in fx.parse_eiendom_norge(text, "u", TODAY)}
        self.assertEqual(got, {"homes_sold": ("2026-11-30", 7015), "homes_listed": ("2026-11-30", 6340)})
        with self.assertRaises(ValueError):
            fx.parse_eiendom_norge("Boligprisene falt i november.", "u", TODAY)

    def test_eiendom_norge_days_to_sell(self):
        both = fx.parse_en_days("Det tok i gjennomsnitt 55 dager å selge en bolig i november, opp fra "
                                "50 dager i oktober.", "u", TODAY)
        self.assertEqual(by_date(both), {"2026-11-30": 55, "2026-10-31": 50})
        self.assertEqual({r["series"] for r in both}, {"homes_days_to_sell"})
        jan = fx.parse_en_days("Det tok i gjennomsnitt 62 dager å selge en bolig i januar, ned fra "
                               "71 dager i desember.", "u", date(2027, 2, 4))
        self.assertEqual(by_date(jan), {"2027-01-31": 62, "2026-12-31": 71})
        alone = fx.parse_en_days("Det tok i gjennomsnitt 40 dager å selge en bolig i juni.", "u",
                                 date(2026, 7, 3))
        self.assertEqual(by_date(alone), {"2026-06-30": 40})
        for missing in ("Det tok i gjennomsnitt 23 dager å selge en bolig i Oslo i november.",
                        "Boligprisene falt i november."):
            with self.assertRaises(ValueError):
                fx.parse_en_days(missing, "u", TODAY)

    def test_finn_jobs_sign_and_december_year(self):
        down = fx.parse_finn_jobs("det ble publisert 0,6 prosent færre stillinger i november", "u", TODAY)
        self.assertEqual(by_date(down), {"2026-11-30": -0.006})
        up = fx.parse_finn_jobs("det ble publisert 3 prosent flere stillinger i desember", "u", date(2027, 1, 5))
        self.assertEqual(by_date(up), {"2026-12-31": 0.03})

    def test_ntb_links_filter_publisher_and_invitations(self):
        sm = ("<loc>https://kommunikasjon.ntb.no/pressemelding/1/nedgang-i-boligprisene-i-november?publisherId=17847466&amp;lang=no</loc>"
              "<loc>https://kommunikasjon.ntb.no/pressemelding/2/presseinvitasjon-boligprisstatistikken?publisherId=17847466&amp;lang=no</loc>"
              "<loc>https://kommunikasjon.ntb.no/pressemelding/3/venter-hoyere-boligpriser?publisherId=89317&amp;lang=no</loc>")
        got = fx.ntb_links(sm, fx.NTB_EIENDOM_NORGE, "boligpris")
        self.assertEqual(len(got), 1)
        self.assertIn("/pressemelding/1/", got[0])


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
