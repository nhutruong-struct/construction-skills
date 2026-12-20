"""Cross-discipline invariants on the published Revit-derived wall lot."""
from base64 import b64decode
from copy import deepcopy
from importlib.util import find_spec
from types import SimpleNamespace
import unittest

from examples.lots.generate import SCENARIOS, TOOL, inputs, public_lots
from servers import coach, runtime


class WallLot(unittest.TestCase):
    ctx = SimpleNamespace(mode="read_only")

    def review(self, args):
        return runtime.run(self.ctx, TOOL, args)

    def test_wall_construction_wording(self):
        out = self.route("Đối chiếu khối lượng, tiến độ và chi phí công tác xây tường (4D/5D) từ bản trích")
        self.assertEqual(out["tools"], [TOOL])
        self.assertEqual(out["client_tools"], [])

    def route(self, statement, role_id="vn-quantity-surveyor", mode="read_only"):
        args = dict(statement=statement, role_id=role_id, client_tools=[])
        return runtime.run(SimpleNamespace(mode=mode), "work_route", args)

    def test_cross_check_both_walls(self):
        data = inputs("priced")
        before = deepcopy(data)
        out = self.review(data)
        self.assertEqual(data, before)
        self.assertEqual(out["status"], "needs_action")
        self.assertEqual([r["net_m3"] for r in out["quantities"]], ["1.9944", "2.88"])
        self.assertEqual([r["amount_vnd"] for r in out["cost"]["lines"]], ["3600000", "4320000"])
        self.assertEqual(out["cost"]["total_vnd"], "7920000")
        self.assertEqual(out["schedule"]["late_activities"], ["XAY-02"])
        late = out["schedule"]["lines"][1]
        self.assertEqual((late["forecast_finish"], late["finish_variance_days"]), ("2026-08-04", 2))
        self.assertCountEqual([(a["subject"], a["owner"]) for a in out["actions"]],
                              [("XN-04", "QA-QC"), ("NCR-08", "DOI-01"), ("M2", "QA-QC"), ("XAY-02", "PLANNING")])

    def test_missing_remains_partial_and_link_does_not_imply_price(self):
        args = inputs("missing")
        self.assertFalse(self.review(args)["schedule"]["complete"])
        args["links"] = inputs("priced")["links"]
        out = self.review(args)
        self.assertTrue(out["schedule"]["complete"])
        self.assertEqual(out["cost"]["subtotal_vnd"], "3600000")
        self.assertIsNone(out["cost"]["total_vnd"])
        self.assertIn("missing_price", [r["code"] for r in out["actions"]])

    def test_clean_metadata_cannot_authorize_work(self):
        out = self.review(inputs("review"))
        self.assertEqual(out["status"], "ready_for_review")
        self.assertEqual(out["actions"], [])
        self.assertIs(out["approved"], False)
        self.assertIs(out["write_allowed"], False)
        with self.assertRaisesRegex(ValueError, "INVALID_INPUT"):
            self.review(dict(inputs("review"), approved=True))

    def test_recompute_instead_of_trusting_caller(self):
        args = inputs("review")
        args["qs"]["walls"][1]["openings"] = [dict(opening_id="V01", width_mm=500, height_mm=800, position=None)]
        out = self.review(args)
        self.assertEqual(out["cost"]["total_vnd"], "7800000")
        self.assertEqual(out["status"], "needs_action")
        self.assertEqual(out["actions"][0]["code"], "unlocated_opening")
        args["prices"]["items"][1]["unit"] = "m2"
        self.assertIsNone(self.review(args)["cost"]["total_vnd"])
        args["qs"]["walls"][1]["boq"] = None
        self.assertIn("unmapped", [a["code"] for a in self.review(args)["actions"]])

    def test_reject_mismatches_before_review(self):
        for path, value in [(("records", 0, "scope"), "L9-W01"), (("records", 3, "revision"), "G09"),
                            (("qa", "request", "source"), "OTHER"), (("planning", "data_date"), "2026-08-01"),
                            (("links", 0, "wbs_id"), "02.02"), (("links", 1, "wall_id"), "301587"),
                            (("qs", "walls", 0, "length_mm"), 0), (("prices", "currency"), "USD")]:
            with self.subTest(path=path):
                args = inputs("review")
                row = args
                for key in path[:-1]:
                    row = row[key]
                row[path[-1]] = value
                with self.assertRaises(ValueError):
                    self.review(args)

    def test_roles_and_routing_in_both_modes(self):
        for role in ("vn-quantity-surveyor", "vn-site-qa-qc", "vn-planning-engineer", "vn-site-manager"):
            self.assertIn(TOOL, coach.step(role, "draft", runtime.enabled(self.ctx))["tools"])
            self.assertNotIn(TOOL, coach.step(role, "practice", runtime.enabled(self.ctx))["tools"])
            self.assertEqual(self.route("Đối chiếu bản trích lô tường 4D/5D", role)["tools"], [TOOL])
        self.assertEqual(self.route("Tôi là QS mới nhận bản trích lô tường. Kiểm tổng tiền, dự báo và bàn giao.",
                                    "")["tools"], [TOOL])
        self.assertEqual(self.route("Tôi là QS mới nhận lô L1-W01. Kiểm tổng tiền, dự báo và bàn giao.")["status"],
                         "clarify")
        self.assertEqual(self.route("Đối chiếu lô tường liên ngành")["status"], "needs_input")
        self.assertEqual(self.route("Bóc khối lượng tường từ bản trích")["tools"], ["qs_wall_boq"])
        self.assertNotIn(TOOL, runtime.registry("mock_mode"))
        self.assertEqual(self.route("Đối chiếu lô tường liên ngành từ bản trích", mode="mock_mode")["intent"],
                         "practice")
        self.assertEqual(self.route("Chưa có quyền kiểm lô tường 4D/5D từ bản trích")["intent"], "blocked")

    def test_public_workbooks_and_modes(self):
        records = public_lots()
        self.assertEqual(tuple(records), SCENARIOS)
        for key, item in records.items():
            with self.subTest(key=key):
                case = item["case"]
                expected = runtime.run(SimpleNamespace(mode="plan_and_approve"), TOOL, case["input"])
                self.assertEqual(case["output"], expected)
                if find_spec("openpyxl"):
                    from examples.lots.workbook import build
                    self.assertEqual(b64decode(item["data"]), build(expected))
