"""Regression tests for local reporting, source lines and upstream policies."""
import unittest
from unittest.mock import patch

from whatshipped import periods
from whatshipped.model import proximity
from whatshipped.source import evidence, lines

ZONE = "America/New_York"


class TestPeriods(unittest.TestCase):
    def test_activity_is_not_assigned_to_week_start(self):
        prs = [{"merged": f"2026-12-12T01:{i:02d}:00Z"} for i in range(7, 13)]
        key = "weekly-2026-12-07"
        self.assertEqual(periods.span(key), "Dec 7–13, 2026")
        self.assertEqual([d["count"] for d in periods.days(key, prs, ZONE)], [0, 0, 0, 0, 6, 0, 0])
        self.assertEqual(periods.days("daily-2026-12-11", prs, ZONE), [{"date": "2026-12-11", "count": 6}])
        with self.assertRaises(ValueError):
            periods.days("daily-2026-12-07", prs, ZONE)

    def test_period_boundaries(self):
        self.assertEqual(periods.span("weekly-2026-12-28"), "Dec 28, 2026–Jan 3, 2027")
        self.assertEqual(periods.span("weekly-2026-11-30"), "Nov 30–Dec 6, 2026")
        self.assertEqual(periods.span("daily-2026-12-11"), "Dec 11, 2026")
        self.assertEqual(periods.days("daily-2026-12-07", [], ZONE)[0]["count"], 0)

    def test_fall_back_and_new_york_midnight(self):
        merges = [{"merged": s} for s in ("2026-11-01T03:59:59Z", "2026-11-01T04:00:00Z",
                                          "2026-11-01T05:30:00Z", "2026-11-01T06:30:00Z")]
        self.assertEqual([d["count"] for d in periods.days("weekly-2026-10-26", merges, ZONE)][-2:], [1, 3])

    def test_upstream_time_and_overlap_are_only_hints(self):
        def change(n, clock, path):
            return {"number": n, "merged": f"2026-12-11T{clock}Z", "clips": [{"path": path}]}
        prs = {1: change(1, "00:00:00", "a"), 2: change(2, "04:00:00", "a"),
               3: change(3, "04:00:01", "a"), 4: change(4, "04:00:01", "b")}
        self.assertEqual(proximity(prs), [[1, 2, ["a"]], [2, 3, ["a"]]])
        cards = [{"prs": [n]} for n in range(7)] + [{"prs": [1, 2]}]
        weekly = periods.highlights({"period": "weekly-2026-12-07", "cards": cards})
        self.assertEqual(len(weekly), 5)
        self.assertEqual(weekly[0]["prs"], [1, 2])
        self.assertEqual(len(periods.highlights({"period": "daily-2026-12-11", "cards": cards})), 8)

    def test_patch_numbering_ignores_headers_and_unicode_line_breaks(self):
        body = "--- a/lib.py\n+++ b/lib.py\n@@ -7 +7,2 @@\n-old()\n+new('\u2028')\n+keep()\n@@ -16 +17,0 @@\n-drop()"
        self.assertEqual(list(lines(body)), [("L", 7, "old()"), ("R", 7, "new('\u2028')"),
                                             ("R", 8, "keep()"), ("L", 16, "drop()")])
        files = [{"patch": body, "filename": "lib.py"}]
        self.assertEqual(len(evidence(files, "url", 1)[0]), 4)
        with patch("whatshipped.source.patches.decouple_and_convert_to_hunks_with_lines_numbers", return_value=""):
            clips, gaps = evidence(files, "url", 1)
            self.assertEqual(clips, [])
            self.assertIn("patch numbering mismatch", gaps[0])
