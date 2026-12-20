"""Read back two synthetic handoffs using the same tools as their recipients."""

import unittest

from examples.workbench import handoff_scope
from examples.workbench.replay import one


class ScopeHandoffs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = handoff_scope.run()

    def test_late_batch_uses_actual_receipt_and_availability_by_need_date(self):
        route = self.report["L02"]
        values = route["changed"]
        self.assertEqual((route["sender"], route["recipient"]), ("R13", "R11"))
        self.assertEqual(values["D2_arrival"], ["2026-07-18", "2026-07-21"])
        self.assertEqual(values["GR02_received_on"], ["2026-07-19", "2026-07-22"])
        self.assertEqual(values["D2_received_at_need_m"], [30, 0])
        self.assertEqual(values["D2_available_at_need_m"], [27, 0])
        self.assertEqual(values["B5_planned_shortage_m"], [40, 70])
        self.assertEqual(values["B5_shortage_with_receipts_m"], [43, 70])
        self.assertEqual(route["unchanged"], dict(B4_covered_m=100, C1_covered_m=10, D1_available_m=50,
                                                  D2_received_at_24jul_m=30, D2_available_at_24jul_m=27))

    def test_wrong_receipt_lot_cannot_be_used_for_plan(self):
        ledger = handoff_scope._stock_ledger(True, wrong_lot=True)
        doc = handoff_scope._review("R11", "l02-bad-lot", ledger)
        self.assertEqual(one(doc["rows"], subject="D2")["outcome"], "unknown")
        self.assertFalse(any(r["receipt"] == "GR-02" for r in doc["data"]["receipts"]))
        self.assertEqual(one(doc["data"]["receipts"], receipt="GR-09")["available"], 10)
        with self.assertRaisesRegex(ValueError, "^HANDOFF_SCOPE_RECEIPT$"):
            handoff_scope._delivery_phase(True, wrong_lot=True)

    def test_a_new_e2_benchmark_recalculates_e2_and_holds_old_foundation(self):
        route = self.report["L03"]
        values = route["changed"]
        self.assertEqual((route["sender"], route["recipient"]), ("R21", "R23"))
        self.assertEqual(values["BM1_E2_height_m"], [100, 100.01])
        self.assertEqual(values["L1_closure_mm"], [2, 12])
        self.assertEqual(values["P7_E2_dz_mm"], [1, 11])
        self.assertEqual(values["BH01_E2_08_water_m"], [98.8, 98.81])
        self.assertEqual(values["BH01_E2_14_water_m"], [98.7, 98.71])
        self.assertEqual(values["affected_foundation_calculations"], [0, 2])
        self.assertEqual(route["unchanged"], dict(P7_E1_dz_mm=2, P7_E2_dx_mm=3, P7_E2_dy_mm=-2,
                                                  L2_E1_closure_mm=3, point_007_E2_dz_mm=1,
                                                  BH01_E1_water_m=98.6, BH02_E2_water_m=99))

    def test_unamended_head_version_holds_only_the_dependent_readings(self):
        survey, _, mark, _ = handoff_scope._survey_results("l03-bad-datum", True)
        tables = handoff_scope._water_inputs(survey, mark, True, wrong_revision=True)
        doc = handoff_scope._review("R23", "l03-bad-datum", tables)
        for key in ("OBS-01", "OBS-02"):
            row = one(doc["rows"], subject=key)
            self.assertEqual(row["outcome"], "unknown")
            self.assertIsNone(row["water_m"])
        for key, height in (("OBS-03", 98.6), ("OBS-04", 99)):
            row = one(doc["rows"], subject=key)
            self.assertEqual((row["outcome"], row["water_m"]), ("pass", height))
        with self.assertRaisesRegex(ValueError, "^HANDOFF_SCOPE_WATER_RECALCULATED$"):
            handoff_scope._water_phase(True, wrong_revision=True)

    def test_handoffs_have_stable_real_and_distinct_source_hashes(self):
        self.assertEqual(handoff_scope.run(), self.report)
        for route in self.report.values():
            self.assertTrue(all(v is True for v in route["checks"].values()))
            self.assertGreaterEqual(len({row["sha256"] for row in route["sources"]}), 2)
            self.assertEqual(len(route["sources"]), len({row["id"] for row in route["sources"]}))
            for row in route["sources"]:
                self.assertRegex(row["sha256"], "^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
