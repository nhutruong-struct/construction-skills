"""Integration from measured BBS through finite lots to an auditable draft."""
from copy import deepcopy
import csv
from io import StringIO
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from examples.lots import bbs_stock
from servers import bbs_stock_cut, coach, runtime
from servers.bbs_stock_review import NAME
from servers.catalog import ROOT


class StockStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples = bbs_stock.public_stock()
        cls.ctx = SimpleNamespace(mode="read_only")

    def setUp(self):
        self.args = deepcopy(self.samples["B"]["stock"]["case"]["input"])

    def evaluate(self):
        return runtime.run(self.ctx, NAME, self.args)

    def test_verified_sample_totals(self):
        for rev, figures in (("A", (4, 1, 33450, 31291, 33, 2126, 346500, 1134500)),
                             ("B", (3, 2, 40250, 36279, 39, 3932, 471500, 1137500))):
            full, empty, missing = (self.samples[rev][m]["case"]["output"] for m in ("stock", "empty", "missing"))
            self.assertTrue(full["optimal"])
            self.assertFalse(full["write_allowed"])
            self.assertEqual(full["status"], "review_required")
            self.assertEqual(tuple(full["balance"][k] for k in (
                "inventory_count", "new_count", "input_mm", "cut_mm", "loss_mm", "offcut_mm")) +
                (full["cost"]["total_vnd"], empty["cost"]["total_vnd"]), figures)
            self.assertEqual(empty["balance"]["new_count"], 5)
            self.assertEqual(full["patterns"], missing["patterns"])
            self.assertIsNone(missing["cost"]["total_vnd"])
            self.assertEqual(missing["cost"]["cutting_vnd"], full["cost"]["cutting_vnd"])
            self.assertIn("Thiếu", missing["explanation"])

    def test_no_overdraw_across_alternative_runs(self):
        original = deepcopy(self.args)
        one = self.evaluate()
        self.assertEqual(self.args, original)
        self.assertEqual(one, self.evaluate())
        used = {lot["lot_id"] for lot in one["balance"]["lots"] if lot["used"]}
        self.assertEqual(used, {"K09-01", "K12-01", "K15-01"})
        for item in self.args["inventory"]:
            item["status"] = "blocked"
        blocked = self.evaluate()
        self.assertEqual(blocked["balance"]["inventory_count"], 0)
        self.assertEqual(blocked["cost"]["total_vnd"], 1137500)

    def test_exact_t02_inventory_and_full_new_length(self):
        bbs = self.args["bbs"]
        bbs.update(bars=[bar for bar in bbs["bars"] if bar["mark"] == "T02"],
                   baseline=[], baseline_revision=None, laps=[])
        self.args["inventory"] = [dict(self.args["inventory"][3], length_mm=2150)]
        result = self.evaluate()
        self.assertEqual((result["balance"]["new_count"], result["balance"]["inventory_count"]), (0, 1))
        self.assertEqual((result["balance"]["loss_mm"], result["balance"]["offcut_mm"]), (0, 0))
        self.assertEqual(result["cost"]["total_vnd"], self.args["cut_vnd"])
        self.assertIn("vừa khít", result["explanation"])
        bbs["stock_mm"] = 2150
        self.args.update(inventory=[], rates=[])
        result = self.evaluate()
        self.assertEqual(result["balance"]["new_count"], 1)
        self.assertEqual(result["balance"]["loss_mm"], 0)

    def test_no_charge_for_existing_bars_and_no_implicit_rate(self):
        self.args["inventory"] = [dict(lot, quantity=10, length_mm=11700)
                                  for lot in self.args["inventory"] if lot["lot_id"] in {"K09-01","K12-01","K15-01"}]
        self.args["rates"] = []
        cost = self.evaluate()["cost"]
        self.assertTrue(cost["complete"])
        self.assertEqual((cost["purchase_vnd"], cost["total_vnd"]), (0, 19500))

    def test_requires_evidence_and_rejects_untrusted_totals(self):
        for field, value in (("as_of", "2026-02-29"), ("price_source", " "), ("inventory_source", "=1"),
                             ("cut_vnd", True), ("approved", True), ("total_vnd", 1), ("inventory", None)):
            with self.subTest(field=field), patch.dict(self.args, {field: value}):
                with self.assertRaisesRegex(ValueError, "INVALID_INPUT"):
                    self.evaluate()
        self.args["bbs"]["bars"][0]["revit_total_mm"] = "16930"
        with self.assertRaisesRegex(ValueError, "BBS_REVIT_TOTAL_MISMATCH"):
            self.evaluate()

    def test_budget_and_audit_before_price(self):
        with patch.object(bbs_stock_cut, "_MAX_STEPS", 0):
            trial = self.evaluate()
            self.assertFalse(trial["optimal"])
            self.assertIn("chưa chứng minh", trial["explanation"])
        broken = deepcopy(trial["patterns"])
        broken[0]["offcut_mm"] += 1
        with patch.object(bbs_stock_cut, "plan", return_value=dict(patterns=broken, optimal=True)), \
                patch("servers.bbs_stock_cost.price", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "BALANCE"):
                self.evaluate()

    def test_csv_balances_money_and_missing_prices(self):
        for modes in self.samples.values():
            for item in modes.values():
                out = item["case"]["output"]
                rows = list(csv.DictReader(StringIO(item["csv"].removeprefix("\ufeff"))))
                self.assertEqual(len(rows), len(out["patterns"]))
                for row in rows:
                    self.assertEqual(int(row["length_mm"]), sum(int(row[k]) for k in ("cut_mm","loss_mm","offcut_mm")))
                if out["cost"]["complete"]:
                    self.assertEqual(sum(int(r["total_vnd"]) for r in rows), out["cost"]["total_vnd"])
                else:
                    self.assertTrue(any(r["total_vnd"] == r["purchase_vnd"] == "" for r in rows))

    def test_offline_guide_matches_all_six_replays(self):
        html = (ROOT/"index.html").read_text(encoding="utf8")
        data = json.loads(html.split('id="catalog">', 1)[1].split("</script>", 1)[0])["bbs"]
        self.assertEqual(data["stock"], self.samples)
        self.assertEqual(data["stockBooks"], bbs_stock.workbooks(self.samples))

    def test_stock_routing_is_read_only(self):
        for role in ("vn-quantity-surveyor", "vn-site-storekeeper"):
            self.assertIn(NAME, coach.step(role, "verify", runtime.enabled(self.ctx))["tools"])
        self.assertNotIn(NAME, runtime.registry("mock_mode"))
        for msg, status in (("Đối chiếu BBS với tồn kho từ bản trích Revit", "ready"),
                            ("Chi phí thép từ bản trích Revit và sổ kho", "ready"),
                            ("BBS từ bản trích, thiếu giá cây mới", "ready"),
                            ("Kiểm chi phí cốt thép từ bản trích Revit", "ready"),
                            ("Tính chi phí cho BBS từ bản trích, thiếu giá", "ready"),
                            ("BBS từ bản trích và sổ kho, không ghi kho", "ready"),
                            ("Đối chiếu BBS và tồn kho", "needs_input"),
                            ("Tồn kho BBS trên Revit đang mở", "needs_input"),
                            ("Tạo đơn mua thép từ bản trích BBS và tồn kho", "unavailable")):
            task = dict(statement=msg, role_id="vn-quantity-surveyor", client_tools=[])
            res = runtime.run(self.ctx, "work_route", task)
            self.assertEqual((res["status"], res["intent"]), (status, NAME), msg)
            self.assertEqual(res["tools"], [NAME] if status == "ready" else [])
            self.assertFalse(res["client_tools"])
