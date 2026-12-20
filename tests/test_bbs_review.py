"""QS acceptance from a role introduction to two traceable, still-open items."""
from copy import deepcopy
import csv
from io import StringIO
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from examples.lots import bbs_review, bbs_trial
from servers import coach, work_router
from servers.catalog import ROOT


class QsReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.public = bbs_trial.public_bbs()
        cls.practice = bbs_review.exercise(cls.public)

    def setUp(self):
        self.a, self.b = (dict(deepcopy(data["case"]["input"]), source=f"trích {rev}", scope="339/C01")
                          for rev, data in self.public["revisions"].items())

    def test_onboarding_to_open_register(self):
        intro = coach.start("Tôi là QS")
        self.assertEqual(intro["role_id"], "vn-quantity-surveyor")
        task = dict(statement="Lập BBS từ bản trích Revit", role_id=intro["role_id"], client_tools=[])
        route = work_router.run(SimpleNamespace(mode="read_only"), "work_route", task, {"revit_bbs_review": {}})
        self.assertEqual((route["tools"], route["client_tools"]), (["revit_bbs_review"], []))
        rows = list(csv.reader(StringIO(self.practice["csv"].removeprefix("\ufeff"))))
        header, tie, bar = rows
        self.assertEqual(header, next(csv.reader(StringIO(self.public["handover"]))))
        for row in (tie, bar):
            self.assertEqual(len(row), 26)
            self.assertTrue(all(row))
            self.assertIn("files.A", row[1])
            self.assertIn("files.B", row[3])
            self.assertEqual(row[21:24], ["Kỹ sư kết cấu (giả định)", "2026-12-22", "Chờ kỹ sư kiểm"])
            self.assertIn("Chưa kiểm bản vẽ", row[-1])
        self.assertEqual(tie[16:20], ["thanh", "5", "7", "2"])
        self.assertEqual(bar[16:20], ["mm", "2250", "2400", "150"])
        self.assertEqual(bar[9:13], ["T01", "T01", "421967", "421972"])

    def test_guide_matches_cli_and_checked_csv(self):
        html = (ROOT / "index.html").read_text(encoding="utf8")
        data = json.loads(html.split('id="catalog">', 1)[1].split("</script>", 1)[0])
        self.assertEqual(data["bbs"]["qs"], self.practice)
        self.assertEqual(self.practice["csv"].encode(), bbs_review.SAMPLE.read_bytes())
        self.assertIn('id="qsSolution" hidden', html)

    def test_references_resolve_to_the_original_unsorted_capture(self):
        for link in self.practice["report"]["rows"]:
            for side, rev in (("before", "A"), ("after", "B")):
                ref, = link[side]
                rows = self.public["evidence"]["files"][rev]["readback"]["capture"]
                actual = rows[ref["row"] - 1]
                self.assertEqual((actual["mark"], str(actual["id"])), (link["mark"], ref["element_id"]))

    def test_current_pair_recomputed_without_baseline(self):
        self.b.pop("baseline")
        self.b.pop("baseline_revision")
        self.b["bars"].reverse()
        report = bbs_review.compare(self.a, self.b)
        self.assertTrue(report["comparable"])
        self.assertFalse(report["write_allowed"])
        self.assertEqual(report["delta"]["delta_kg"], "2.925")
        self.assertEqual([r["mark"] for r in report["rows"] if r["change"] == "changed"], ["D01", "T01"])

    def test_ambiguous_pair_never_reports_a_delta(self):
        with patch.object(bbs_review, "run", side_effect=AssertionError):
            for change in (dict(scope="340"), dict(bars=self.b["bars"][1:]), dict(source="")):
                result = bbs_review.compare(self.a, dict(self.b, **change))
                self.assertTrue(result["issues"])
                self.assertFalse(result["comparable"])
                self.assertNotIn("delta", result)

    def test_stale_baseline_and_wrong_kerf_rejected(self):
        self.b["baseline"].reverse()
        self.assertTrue(bbs_review.compare(self.a, self.b)["comparable"])
        with self.assertRaisesRegex(ValueError, "BBS_STALE_BASELINE"):
            bbs_review.compare(self.a, dict(self.b, baseline_revision="P"))
        with self.assertRaisesRegex(ValueError, "BBS_DELTA_STOCK_INPUT"):
            bbs_review.compare(self.a, dict(self.b, kerf_mm=2))
        self.b["baseline"][0]["element_id"] = "99999"
        with self.assertRaisesRegex(ValueError, "BBS_STALE_BASELINE"):
            bbs_review.compare(self.a, self.b)

    def test_chart_data_and_register_cannot_go_stale(self):
        with patch.object(bbs_review, "SAMPLE", ROOT / "templates/bbs-handover.csv"):
            with self.assertRaisesRegex(ValueError, "STALE_BBS_HANDOVER"):
                bbs_review.exercise(self.public)
        copy = deepcopy(self.public)
        copy["revisions"]["B"]["case"]["output"]["rows"][0]["mass_kg"] = "1"
        with self.assertRaisesRegex(ValueError, "D01"):
            bbs_review.exercise(copy)
