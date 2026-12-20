"""Offline acceptance and corruption tests for the published BBS readbacks."""
from copy import deepcopy
import json
import unittest

from examples.lots.bbs_crosscheck import verify
from examples.lots.bbs_trial import cases, evidence


class TestCrosscheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = cases()
        cls.captures = {rev: f["readback"]["capture"] for rev, f in evidence()["files"].items()}

    def setUp(self):
        self.raw = deepcopy(self.captures["B"])
        self.case = deepcopy(self.cases["B"])
        self.by_mark = {t["mark"]: t for t in self.raw}
        self.bars = {t["mark"]: t for t in self.case["input"]["bars"]}
        self.out = self.case["output"]

    def reject(self, pattern):
        with self.assertRaisesRegex(ValueError, pattern):
            verify(self.raw, self.case)

    def test_both_revisions(self):
        for rev, expected in (("A", (11, "31285.683775", "31290", "4.316225", "32.813", "400")),
                              ("B", (13, "36271.947029", "36280", "8.052971", "35.738", "550"))):
            report = verify(self.captures[rev], self.cases[rev])
            self.assertEqual((report["pieces"], report["total_length_mm"], report["revit_total_mm"],
                              report["difference_mm"], report["total_mass_kg"], report["laps"][0]["overlap_mm"]),
                             expected)
            self.assertEqual(report["status"], "review_required")
            self.assertEqual(json.loads(json.dumps(report, allow_nan=False)), report)

    def test_measured_center_distance_rechecked_against_original_coordinates(self):
        self.out["laps"][0]["measured_center_distance_mm"] = "49"
        self.reject("T01/T02.*measured center distance")

    def test_geometry_by_mark_independent_of_order(self):
        self.raw.reverse()
        self.out["reconciliation"].reverse()
        expected = {"D01": (5, 135), "M01": (2, 90), "U01": (2, 0), "T01": (0, 0)}
        report = verify(self.raw, self.case)
        self.assertEqual(len(report["rows"]), 7)
        for row in report["rows"]:
            bends, angle = expected.get(row["mark"], (0, 0))
            self.assertEqual((row["bends"], row["hook_angles_deg"]), (bends, [angle, angle]))
            self.assertAlmostEqual(float(row["measured_unit_mm"]), float(row["unit_mm"]), delta=.000003)
        self.assertEqual(report["rows"][0]["difference_mm"], "13.078611")

    def test_missing_or_repeated_position(self):
        d = self.by_mark["D01"]
        d["pos"] += 1
        self.reject("D01.*position")
        d["pos"] -= 1
        d["offsets"][1] = d["offsets"][0]
        self.reject("D01.*position")

    def test_varying_set(self):
        d = self.by_mark["D01"]
        d["curveSum"] += 1
        self.reject("D01.*varying")
        d["varying"] = True
        self.reject("unsupported capture fields.*varying")

    def test_path_leaves_plane(self):
        self.by_mark["U01"]["segments"][-1]["b"][1] += 10
        self.reject("U01.*nonplanar")

    def test_false_arc_even_when_exported_lengths_match(self):
        for obj in (self.by_mark, self.bars):
            obj["M01"]["segments"][1]["mid"][0] -= 1
        self.reject("M01.*arc midpoint")

    def test_forged_straight_length(self):
        t = self.by_mark["T01"]
        t["segments"][0]["length"] = t["curveSum"] = 2450
        self.reject("T01.*segment 1 length")

    def test_hook_mismatch(self):
        self.by_mark["M01"]["hookNames"][0] = "Stirrup/Tie - 135 deg."
        self.reject("M01.*hook type")

    def test_round_per_piece(self):
        self.by_mark["D01"]["total_mm"] = 16930  # Incorrectly rounded the set.
        self.reject("D01.*per-bar rounding")

    def test_reconciliation_mismatch(self):
        self.out["reconciliation"][0]["difference_mm"] = "0"
        self.reject("D01.*difference_mm")

    def test_moved_lap_same_length(self):
        for obj in (self.by_mark, self.bars):
            for key in ("a", "mid", "b"):
                obj["T02"]["segments"][0][key][2] += 10
        self.reject("T01/T02.*overlap")

    def test_lap_missing_from_both_tables(self):
        self.case["input"]["laps"] = self.out["laps"] = []
        self.reject("T01/T02.*declared lap")

    def test_mass_per_mark(self):
        self.out["rows"][0]["mass_kg"] = "9.42"
        self.out["total_mass_kg"] = "35.739"
        self.reject("D01.*mass_kg")

    def test_total_count(self):
        self.out["pieces"] = len(self.raw)
        self.reject("totals.*pieces")

    def test_corrupted_profile(self):
        self.out["rows"][0]["profile"] = "L2418.132"
        self.reject("D01.*profile")

    def test_repeated_mark(self):
        self.out["rows"].append(self.out["rows"][0])
        self.reject("duplicate Mark")
