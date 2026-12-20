"""Exercise the documented handover path through local, registered assets."""
from hashlib import sha256
from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from examples.handover import source, trial
from servers import fm_exchange, runtime, work_router
from servers.storage import Project


class HandoverWorkflow(unittest.TestCase):
    @unittest.skipUnless(find_spec("ifcopenshell"), "requires IfcOpenShell")
    def test_extract_directly_from_ifc_and_recreate_fixture(self):
        raw = source.SOURCE.read_bytes()
        self.assertEqual(source.build(), raw)
        model = source.extract(raw)
        self.assertEqual(model["source_sha256"], sha256(raw).hexdigest())
        self.assertEqual(model, json.loads(source.MODEL.read_bytes()))
        self.assertEqual(sum(map(len, model["tables"].values())), 17)
        self.assertEqual([c["asset_id"] for c in model["tables"]["Component"]],
                         [c["asset_id"] for c in trial.sample()["model"]["tables"]["Component"]])
        self.assertTrue(trial.evaluate(dict(trial.sample(), model=model))["fm"]["complete"])

    def test_scope_registry_and_input_boundaries(self):
        for mode in ("read_only", "plan_and_approve", "mock_mode"):
            self.assertEqual("bim_handover" in runtime.registry(mode), mode != "mock_mode")
        with TemporaryDirectory() as folder:
            ctx = Project(folder, project=trial.PROJECT)
            args = json.loads((trial.HERE / "request.json").read_bytes())
            for name in ("model", "requirements"):
                ctx.put("json", (trial.HERE / (name + ".json")).read_bytes(), name)
            ctx.put("ifc", source.SOURCE.read_bytes(), "raw")
            for changes, error in (({"model_id": "requirements"}, "DISTINCT_SOURCE_IDS_REQUIRED"),
                                   ({"model_id": "raw"}, "EXPECTED_JSON"),
                                   ({"profile": "twin"}, "INVALID_INPUT"),
                                   ({"target_url": "invalid"}, "INVALID_INPUT")):
                with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, error):
                    runtime.run(ctx, "bim_handover", dict(args, **changes))
            other = Project(folder, project="other")
            for name, doc in trial.sample().items():
                other.put("json", doc, name)
            with self.assertRaisesRegex(ValueError, "HANDOVER_SCOPE_MISMATCH"):
                runtime.run(other, "bim_handover", args)

    def test_route_fm_cobie_mixed_missing_and_blocked(self):
        def route(text, mode="read_only", enabled=True):
            args = dict(role_id="vn-facility-manager", statement=text, client_tools=[])
            tools = runtime.registry(mode).copy()
            if not enabled:
                tools.pop("bim_handover", None)
            return work_router.run(SimpleNamespace(mode=mode), "work_route", args, tools)
        for text in ("Kiểm tra bản trích FM", "Đối chiếu bản trích COBie", "Bàn giao tài sản vận hành đã có bản trích"):
            card = route(text)
            self.assertEqual((card["status"], card["tools"]), ("ready", ["bim_handover", "read_report"]))
            self.assertEqual(card["client_tools"], [])
            self.assertEqual(route(text, enabled=False)["status"], "unavailable")
            self.assertEqual(route(text, "mock_mode")["intent"], "practice")
        self.assertEqual(route("Kiểm tra COBie chưa có bản trích")["status"], "needs_input")
        self.assertEqual(route("Kiểm bản trích FM bị từ chối quyền")["intent"], "blocked")
        mixed = route("Kiểm bản trích COBie và đối soát biên nhận CDE")
        self.assertEqual((mixed["status"], mixed["tools"], mixed["question"].count("?")), ("clarify", [], 1))
        self.assertEqual(route("Đối soát biên nhận từ bản chụp CDE")["intent"], "cde_reconcile_delivery")

    def test_documented_local_import_call_report_export(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        def local(*args):
            command = [sys.executable, "-B", "-m", "servers.local", "--root", str(folder),
                       "--project", trial.PROJECT, "--mode", "read_only", *args]
            return json.loads(subprocess.run(command, capture_output=True, check=True, timeout=60).stdout)

        for name in ("model", "requirements"):
            path = trial.HERE / (name + ".json")
            receipt = local("add", name, str(path))
            self.assertEqual(receipt["revision"], sha256(path.read_bytes()).hexdigest())
        review = local("call", "bim_handover", "@" + str(trial.HERE / "request.json"))
        self.assertEqual(review["invalid"], 0)
        request = folder / "read.json"
        request.write_text(json.dumps(dict(report_id=review["report_id"], cursor=None, limit=50)), encoding="utf8")
        evidence = local("call", "read_report", "@" + str(request))
        self.assertEqual([row["rule"] for row in evidence["rows"]], ["HANDOVER", "HANDOVER_SHA256", "HANDOVER_SHA256"])
        output = folder / "package.json"
        receipt = local("export", review["package_id"], str(output))
        self.assertEqual(receipt["sha256"], sha256(output.read_bytes()).hexdigest())
        package = json.loads(output.read_bytes())
        self.assertEqual(package, trial.evaluate(trial.sample())["fm"]["package"])
        self.assertEqual({row["subject"]: row["detail"] for row in evidence["rows"][1:]}, package["fingerprints"])
        data = fm_exchange.export(package)
        self.assertTrue(fm_exchange.compare(package, data)["matched"])
