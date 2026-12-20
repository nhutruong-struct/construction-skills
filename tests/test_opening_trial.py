"""Revit 2024 openings: replay the real six-element capture against draft-only fixture rates."""
from base64 import b64decode
from copy import deepcopy
from decimal import Decimal
from importlib.util import find_spec
from io import BytesIO
from types import SimpleNamespace
import unittest

from examples.lots.opening_trial import MODES, NAME, public_trials
from servers import runtime


class OpeningTrial(unittest.TestCase):
    ctx = SimpleNamespace(mode="read_only")

    @classmethod
    def setUpClass(cls):
        cls.archive = public_trials()
        cls.trials = cls.archive["rules"]
        cls.case = cls.trials["above"]["case"]

    def setUp(self):
        self.args = deepcopy(self.case["input"])

    def run_check(self):
        return runtime.run(self.ctx, NAME, self.args)

    def test_revit_area_volume_and_door(self):
        self.assertEqual(self.args["inserts"][0], dict(
            host_id="301591", insert_id="301593", kind="door", width_mm=864,
            height_mm=2134, x_mm=1168, y_mm=0))
        out = self.run_check()
        self.assertEqual(self.args, self.case["input"])
        self.assertEqual([(r["physical_m2"], r["physical_m3"]) for r in out["reconciliation"]],
                         [("13.506224", "1.870612024"), ("12.08", "2.416")])
        self.assertEqual([r["deducted_ids"] for r in out["reconciliation"]], [["301593"], ["301595"]])
        self.assertEqual(out["revit"]["checked_ids"], ["301591", "301592"])
        self.assertFalse(out["write_allowed"] or out["approved"])

    def test_rule_changes_only_commercial_quantities(self):
        totals = []
        for key in MODES:
            c = self.trials[key]["case"]
            out = runtime.run(SimpleNamespace(mode="plan_and_approve"), NAME, c["input"])
            self.assertEqual(out, c["output"])
            for k in ("revit", "schedule", "actions", "inserts"):
                self.assertEqual(out[k], self.case["output"][k])
            self.assertEqual(out["schedule"]["late_activities"], ["XAY-02"])
            totals.append(int(out["cost"]["total_vnd"]))
        self.assertEqual(totals, [7111056, 7048556, 7000556])
        self.assertEqual(totals[0] - totals[1], Decimal("0.25") * 250000)
        self.assertEqual(totals[1] - totals[2], Decimal("0.16") * Decimal("0.2") * 1500000)
        self.args["lot"]["qs"]["deduction"] = dict(mode="none", threshold_m2=None)
        self.assertEqual(self.run_check()["cost"]["total_vnd"], "7932000")

    def test_reread_and_rollback(self):
        proof = self.archive["evidence"]
        self.assertEqual(proof["operation"]["outcome"], "unknown")
        self.assertEqual(proof["after"]["absent_ids"], list(range(301591, 301597)))
        self.assertTrue(proof["wall"]["rolledBack"] and proof["after"]["unchanged"])
        self.assertEqual(proof["after"]["returned"], 0)
        self.assertFalse(proof["after"]["symbolActive"])

    def test_readback_must_be_physical_even_if_boq_is_larger(self):
        self.args["measurements"][0]["area_m2"] = "13.756224"
        with self.assertRaisesRegex(ValueError, "LOT_AREA_MISMATCH"):
            self.run_check()

    def test_host_identity_cannot_be_forged_by_editing_the_qs_too(self):
        for wrong in ("355", "1738", "1740", "9223372036854775808"):
            with self.subTest(wrong=wrong):
                self.args["inserts"][0]["insert_id"] = wrong
                self.args["hosts"][0]["door_ids"][0] = wrong
                self.args["lot"]["qs"]["walls"][0]["openings"][0]["opening_id"] = wrong
                with self.assertRaisesRegex(ValueError, "LOT_INVALID_OBSERVED_INSERT"):
                    self.run_check()

    def test_dimensions_and_classification_cannot_drift(self):
        for path, new in [
            (("inserts", 0, "width_mm"), 900), (("inserts", 0, "x_mm"), 1167),
            (("inserts", 0, "host_id"), "301592"), (("inserts", 0, "kind"), "opening"),
            (("hosts", 0, "door_ids"), []), (("hosts", 0, "wall_id"), "301592"),
            (("measurements", 1, "opening_count"), 1),
            (("bindings", 0, "boq_code"), "VACH.1385|m3"),
            (("lot", "qs", "walls", 1, "openings", 0, "position"), None),
        ]:
            with self.subTest(path=path):
                self.args = deepcopy(self.case["input"])
                row = self.args
                for key in path[:-1]:
                    row = row[key]
                row[path[-1]] = new
                with self.assertRaises(ValueError):
                    self.run_check()

    def test_incompatible_axis_offset(self):
        line = self.args["snapshots"][0]["details"]["location"]
        line["start"]["z"] = line["end"]["z"] = 99999
        with self.assertRaisesRegex(ValueError, "LOT_UNSUPPORTED_AXIS_OFFSET"):
            self.run_check()

    def test_links_keyed_by_id_and_not_order(self):
        for field in ("hosts", "measurements", "snapshots", "bindings", "inserts"):
            self.args[field].reverse()
        self.assertEqual(self.run_check()["cost"], self.case["output"]["cost"])
        self.args.pop("hosts")
        with self.assertRaisesRegex(ValueError, "INVALID_INPUT"):
            self.run_check()

    def test_read_only_worker_never_falls_back_to_solid_wall(self):
        self.assertNotIn(NAME, runtime.registry("mock_mode"))
        stored = "Tôi là QS, đối chiếu lô tường có cửa và lỗ mở 4D/5D từ bản trích Revit"
        args = dict(statement=stored, role_id="", client_tools=[])
        r = runtime.run(self.ctx, "work_route", args)
        self.assertEqual((r["status"], r["tools"], r["provider"]), ("ready", [NAME], "Hub"))
        with self.assertRaisesRegex(ValueError, "REVIT_LOT_OPENINGS_UNSUPPORTED"):
            runtime.run(self.ctx, "revit_wall_lot_review", {k: self.args[k] for k in
                        ("measurements", "snapshots", "bindings", "lot")})

    @unittest.skipUnless(find_spec("openpyxl"), "Install Excel extra to read the sheets")
    def test_three_independent_workbooks(self):
        from examples.lots.opening_workbook import build
        from openpyxl import load_workbook
        for mode, rule in zip(MODES, ("> 0,25", "≥ 0,25", "Trừ tất cả"), strict=True):
            item = self.trials[mode]
            data = b64decode(item["data"], validate=True)
            out = item["case"]["output"]
            book = load_workbook(BytesIO(data))
            self.assertEqual(data, build(out))
            self.assertEqual(len(book.sheetnames), 6)
            self.assertIn(rule, book.active["B6"].value)
            self.assertEqual(book.active["N9"].value + book.active["N10"].value, int(out["cost"]["total_vnd"]))
            self.assertEqual(book["Cửa và lỗ mở"]["I10"].value, "Không" if mode == "above" else "Có")
            self.assertEqual(book["Đối soát khối lượng"]["G9"].value, 13.506224)
            self.assertFalse(any(c.data_type == "f" for page in book for row in page for c in row))
            book.close()
