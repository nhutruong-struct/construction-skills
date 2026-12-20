"""The 2024 wall readback must survive the entire pipeline, including negative controls."""
from base64 import b64decode
from copy import deepcopy
from importlib.util import find_spec
from io import BytesIO
from types import SimpleNamespace
import unittest

from examples.lots.revit_trial import public_trial, arguments, NAME
from servers import runtime


class RevitLot(unittest.TestCase):
    ctx = SimpleNamespace(mode="read_only")

    @classmethod
    def setUpClass(cls):
        cls.entry = public_trial()

    def setUp(self):
        self.args = deepcopy(self.entry["case"]["input"])

    def review(self):
        return runtime.run(self.ctx, NAME, self.args)

    def test_costs_schedule_and_observed_units(self):
        out = self.review()
        self.assertEqual(self.args, arguments())
        self.assertEqual(out["revit"]["checked_ids"], ["301589", "301590"])
        self.assertEqual([(r["net_m2"], r["net_m3"]) for r in out["quantities"]],
                         [("15.6", "2.1606"), ("13.44", "2.688")])
        self.assertEqual([r["amount_vnd"] for r in out["cost"]["lines"]], ["3900000", "4032000"])
        self.assertEqual(out["cost"]["total_vnd"], "7932000")
        self.assertEqual(out["schedule"]["late_activities"], ["XAY-02"])
        self.assertEqual(out["schedule"]["lines"][1]["finish_variance_days"], 2)
        self.assertEqual(len(out["actions"]), 4)
        self.assertEqual(out["status"], "needs_action")
        self.assertFalse(out["approved"] or out["write_allowed"])

    def test_independent_postcheck(self):
        proof = self.entry["evidence"]
        self.assertEqual(proof["operation"]["outcome"], "unknown")
        self.assertTrue(proof["wall"]["rolledBack"] and proof["after"]["unchanged"])
        self.assertEqual(proof["after"]["returned"], 0)
        self.assertCountEqual(proof["after"]["absent_ids"], [301589, 301590])
        self.assertEqual(proof["after"]["wallCount"], 0)

    def test_permutation_never_decides_identity(self):
        for name in ("bindings", "snapshots", "measurements"):
            self.args[name].reverse()
            self.assertEqual(self.review()["cost"], self.entry["case"]["output"]["cost"])

    def test_type_conflict_and_box_too_small(self):
        row = self.args["snapshots"][1]
        row["expected"]["type_id"] = row["details"]["typeId"] = row["thickness"]["typeId"] = 1738
        with self.assertRaisesRegex(ValueError, "LOT_REVIT_TYPE_WIDTH_CONFLICT"):
            self.review()
        row["expected"]["type_id"] = row["details"]["typeId"] = row["thickness"]["typeId"] = 1740
        box = row["details"]["boundingBox"]
        box["min"]["y"], box["max"]["y"] = 7499, 7501
        with self.assertRaisesRegex(ValueError, "LOT_REVIT_BOX_TOO_SMALL"):
            self.review()

    def test_diagonal_box_includes_normal_projection(self):
        data = self.args["snapshots"][0]["details"]
        data["location"]["end"].update(x=3120, y=4160)
        box = data["boundingBox"]
        box["min"].update(x=-55.4, y=-41.55)
        box["max"].update(x=3175.4, y=4201.55)
        self.assertEqual(self.review()["cost"]["total_vnd"], "7932000")
        box["max"]["x"] -= 1
        with self.assertRaisesRegex(ValueError, "LOT_REVIT_BOX_TOO_SMALL"):
            self.review()

    def test_incompatible_sources_never_produce_cost(self):
        for path, value, reason in [
            (("bindings", 1, "wall_id"), "301589", "BINDING_IDS"),
            (("bindings", 0, "schedule_code"), "01.02|XAY-02", "SCHEDULE_MISMATCH"),
            (("bindings", 1, "boq_code"), "TUONG.200|m2", "BOQ_MISMATCH"),
            (("snapshots", 0, "revision"), "TEST-02", "REVISION_MISMATCH"),
            (("measurements", 1, "volume_m3"), "2.687998", "VOLUME_MISMATCH"),
            (("measurements", 1, "area_m2"), "13.440002", "AREA_MISMATCH"),
            (("measurements", 1, "opening_count"), 1, "NONZERO_OPENING_COUNT"),
            (("lot", "links"), [], "LINK_IDS"),
            (("lot", "qs", "walls", 1, "boq"), None, "MISSING_BOQ"),
            (("lot", "qa", "scope"), "OTHER", "SCOPE_MISMATCH"),
        ]:
            with self.subTest(path=path):
                self.args = deepcopy(self.entry["case"]["input"])
                row = self.args
                for field in path[:-1]:
                    row = row[field]
                row[path[-1]] = value
                with self.assertRaisesRegex(ValueError, reason):
                    self.review()

    def test_even_tiny_openings_block_revit_solid_review(self):
        self.args["lot"]["qs"]["walls"][1]["openings"] = [
            dict(opening_id="H", width_mm=100, height_mm=100, position=dict(x_mm=10, y_mm=10))]
        with self.assertRaisesRegex(ValueError, "OPENINGS_UNSUPPORTED"):
            self.review()

    def test_missing_price_has_no_lot_total(self):
        self.args["lot"]["prices"]["items"].pop()
        out = self.review()
        self.assertIsNone(out["cost"]["total_vnd"])
        self.assertEqual(out["cost"]["subtotal_vnd"], "3900000")

    def test_enabled_modes_and_explicit_snapshot_route(self):
        self.assertNotIn(NAME, runtime.registry("mock_mode"))
        args = dict(statement="Tôi là QS, đối chiếu lô tường 4D/5D từ bản trích Revit",
                    role_id="", client_tools=[])
        for mode in ("read_only", "plan_and_approve"):
            ctx = SimpleNamespace(mode=mode)
            route = runtime.run(ctx, "work_route", args)
            self.assertEqual((route["provider"], route["tools"]), ("Hub", [NAME]))
            self.assertFalse(runtime.run(ctx, NAME, self.args)["write_allowed"])

    @unittest.skipUnless(find_spec("openpyxl"), "Requires the Excel extra")
    def test_downloaded_workbook_contains_the_readback(self):
        from openpyxl import load_workbook
        from examples.lots.workbook import build
        raw = b64decode(self.entry["data"], validate=True)
        self.assertEqual(raw, build(self.review()))
        book = load_workbook(BytesIO(raw))
        self.assertEqual(len(book.sheetnames), 4)
        evidence = book["Đọc từ Revit"]
        self.assertEqual([evidence[f"{col}9"].value for col in "BCDEFG"],
                         ["301589", 15.6, 2.1606, 0, "01.01|VACH-01", "VACH.1385|m2"])
        self.assertEqual(book.worksheets[0]["N10"].value, 4032000)
        self.assertFalse(any(c.data_type == "f" for page in book for row in page for c in row))
        book.close()
