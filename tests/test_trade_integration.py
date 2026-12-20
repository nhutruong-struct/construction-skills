"""Cross-check routes, read boundaries and all six published inputs against Hub output."""
from base64 import b64decode
from copy import deepcopy
from types import SimpleNamespace
import unittest

from examples.trades.generate import samples
from servers import coach, guide, runtime, trades


class TradeIntegration(unittest.TestCase):
    ctx = SimpleNamespace(mode="read_only")

    def route(self, text, role="", peers=()):
        return runtime.run(self.ctx, "work_route", dict(
            statement=text, role_id=role, client_tools=list(peers)))

    def test_contracts_and_published_samples(self):
        page = guide.public_library()
        files = list(samples())
        self.assertEqual(len(files), 6)
        for (t, case, filename, data), record in zip(files, page["trades"], strict=True):
            with self.subTest(trade=t.code):
                self.assertEqual(record["filename"], filename)
                self.assertEqual(b64decode(record["data"], validate=True), data)
                self.assertEqual(record["case"], case)
                self.assertEqual(page["skills"][t.slug]["manifest"]["tools"], [t.name])
                args = deepcopy(case["input"])
                self.assertEqual(runtime.run(self.ctx, t.name, args), case["output"])
                self.assertEqual(args, case["input"])
                self.assertNotIn(t.name, runtime.registry("mock_mode"))
                self.assertIn(t.name, runtime.registry("plan_and_approve"))
                with self.assertRaisesRegex(ValueError, "INVALID_INPUT"):
                    runtime.run(self.ctx, t.name, dict(args, execute=True))

    def test_read_only_assignments(self):
        for t in trades.TRADES:
            with self.subTest(trade=t.code):
                for role in t.roles:
                    response = coach.step(role, "draft", runtime.enabled(self.ctx))
                    self.assertIn(t.slug, response["skills"])
                    self.assertIn(t.name, response["tools"])
                    self.assertNotIn(t.name, coach.step(role, "practice", runtime.enabled(self.ctx))["tools"])
                job = "Tôi là " + coach.profile(t.roles[0])["title"] + ". "
                route = self.route(job + t.ask)
                self.assertEqual((route["status"], route["role_id"], route["provider"], route["tools"]),
                                 ("ready", t.roles[0], "Hub", [t.name]))
                self.assertEqual(self.route(job + "Làm thử " + t.ask)["intent"], "practice")
                self.assertEqual(self.route(job + "Mất kết nối " + t.ask)["intent"], "blocked")

    def test_unverified_inputs_and_competing_work(self):
        role = "vn-quantity-surveyor"
        self.assertEqual(self.route("Bóc khối lượng tường", role)["status"], "needs_input")
        self.assertEqual(self.route("Bóc khối lượng tường và lập lookahead", role)["status"], "clarify")

    def test_live_bridge_first_then_review(self):
        for job, prefix, info, provider, specialist in (
                ("Lập shopdrawing từ AutoCAD đang mở", "dwg", "drawing_info", "AutoCADBridge", "cad_shopdrawing"),
                ("Rà Family và sheet từ Revit đang mở", "revit", "document_state", "RevitBridge", "revit_model_package")):
            peers = [prefix + "_" + op for op in ("list_available_targets", "get_current_target", "get_" + info)]
            result = self.route(job, "vn-bim-modeler", peers)
            self.assertEqual((result["provider"], result["status"]), (provider, "ready"))
            self.assertEqual(result["client_tools"], peers)
            self.assertIn(specialist, result["tools"])
            denied = self.route(job, "vn-bim-modeler", peers[:1])
            self.assertEqual(denied["status"], "unavailable")
            self.assertFalse(denied["tools"])
