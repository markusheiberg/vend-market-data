"""analysis/marketplace_comparison.py must refuse to write a partial CSV.

Until 2026-12-14 a missing --trends file printed "section skipped" and the
script still overwrote the output without any Google Trends rows. These run the
script as a person would (subprocess) and check it exits non-zero and leaves an
existing output file byte-for-byte untouched.
"""
import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "analysis" / "marketplace_comparison.py"
sys.path.insert(0, str(SCRIPT.parent))
import marketplace_comparison as mc  # noqa: E402

TRENDS_HEADER = ["comparison", "geo", "term", "week_start", "value", "is_partial",
                 "timeframe", "fetched_at", "fetch_id"]


def _trends(path: Path, comparisons) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(TRENDS_HEADER)
        for comp in comparisons:
            for term, v in (("a", 60), ("b", 40)):
                w.writerow([comp, "SE", term, "2024-01-07", v, "false", "today 5-y",
                            "2026-12-14 14:10:32", "x"])


class MarketplaceComparisonInputs(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.out = self.tmp / "out.csv"
        self.out.write_text("previous good file\n", encoding="utf-8")

    def run_script(self, trends):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--trends", str(trends), "--out", str(self.out)],
            capture_output=True, text=True)

    def test_missing_trends_file_fails_and_writes_nothing(self):
        r = self.run_script(self.tmp / "no_such_dir" / "google_trends.csv")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--trends", r.stderr)
        self.assertEqual(self.out.read_text(encoding="utf-8"), "previous good file\n")

    def test_trends_file_missing_a_pair_fails_and_writes_nothing(self):
        trends = self.tmp / "google_trends.csv"
        _trends(trends, sorted(mc.TREND_PAIRS)[1:])        # one configured pair absent
        r = self.run_script(trends)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(sorted(mc.TREND_PAIRS)[0], r.stderr)
        self.assertEqual(self.out.read_text(encoding="utf-8"), "previous good file\n")

    def test_complete_inputs_write_every_trends_section(self):
        trends = self.tmp / "google_trends.csv"
        _trends(trends, mc.TREND_PAIRS)
        r = self.run_script(trends)
        self.assertEqual(r.returncode, 0, r.stderr)
        with self.out.open(encoding="utf-8") as f:
            sections = {row["section"] for row in csv.DictReader(f) if row["site"] == "google_trends"}
        self.assertEqual(sections, set(mc.TREND_PAIRS.values()))


if __name__ == "__main__":
    unittest.main()
