"""Regression tests for approved drawing extracts and one simulated clash list."""
from base64 import b64decode
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from types import SimpleNamespace
import unittest
from zipfile import ZipFile

from examples.field.replay import public_field
from servers import runtime, workflow


class FieldTrial(unittest.TestCase):
    ctx = SimpleNamespace(mode="read_only")

    @classmethod
    def setUpClass(cls):
        cls.page = public_field()
        cls.records = cls.page["records"]

    def test_measured_outlines_and_captures(self):
        checks = {"2024": "6386faef4ae2e24a3ae1cdf2ed1996d71f8abef6599d89a41aceb82401faedf1",
                  "2025": "374808970c4baa41a15f41f9a8912059915f343d2810cf179728cd643f2b434c"}
        for year, digest in checks.items():
            raw = b64decode(self.page["captures"][year], validate=True)
            self.assertEqual(sha256(raw).hexdigest(), digest)
            out = self.records["cad-" + year]["output"]
            self.assertEqual((out["line_count"], out["area_mm2"], out["perimeter_mm"]), (4, 14400000, 15600))
            self.assertTrue(out["closed"])
            self.assertFalse(out["write_allowed"])

    def test_wall_to_unmapped_boq(self):
        for type_id, thickness, volume in [("1738", 138.5, "1.9944"), ("1740", 200, "2.88")]:
            out = self.records["revit-" + type_id]["output"]
            self.assertTrue(out["wall_ok"] and out["qs_ready"])
            self.assertFalse(out["write_allowed"])
            self.assertEqual(out["qs_wall"]["thickness_mm"], thickness)
            self.assertEqual((out["gross_m2"], out["gross_m3"]), ("14.4", volume))
        result = self.records["walls-qs"]["output"]
        self.assertEqual(result["unmapped"], ["301587", "301588"])
        self.assertEqual([r["net_m3"] for r in result["lines"]], ["1.9944", "2.88"])
        self.assertFalse(result["totals"])

    def test_simulation_never_closes_saved_issues(self):
        demo = self.records["navis-simulated"]
        self.assertEqual(demo["evidence"], "synthetic")
        self.assertEqual(demo["output"]["summary"]["close_candidate"], 0)
        with ZipFile(BytesIO(b64decode(self.page["bcf"], validate=True))) as bundle:
            xml = [bundle.read(path) for path in bundle.namelist() if path.endswith("markup.bcf")]
            self.assertEqual(len(xml), 2)
            for topic in demo["output"]["draft_topics"]:
                self.assertTrue(any(topic["title"].encode() in item and b'TopicStatus="Open"' in item
                                    for item in xml))

    def test_missing_or_incompatible_inputs_are_blocked(self):
        self.assertFalse(workflow.BRIDGE_CHECKS.keys() & runtime.registry("mock_mode").keys())
        for key in ("cad-2024", "revit-1738", "navis-simulated"):
            case = self.records[key]
            for k, v in [("source", "../private"), ("execute", True)]:
                with self.assertRaises(ValueError):
                    runtime.run(self.ctx, case["tool"], {**case["input"], k: v})
        cad = self.records["cad-2025"]
        for k, v in [("width_mm", 5000), ("insunits", "Inches"), ("space", "paper")]:
            with self.assertRaises(ValueError):
                runtime.run(self.ctx, cad["tool"], {**cad["input"], k: v})
        broken = deepcopy(cad["input"])
        broken["entities"].pop()
        with self.assertRaises(ValueError):
            runtime.run(self.ctx, cad["tool"], broken)

    def test_work_route_keeps_snapshots_offline(self):
        for phrase, tool in [
            ("Kiểm hình chữ nhật trong bản trích AutoCAD", "cad_check_rectangle"),
            ("Đối chiếu tường Revit từ bản trích", "revit_check_wall"),
            ("So bản trích va chạm Navisworks với bảng kiểm Clash Detective", "navis_reconcile_saved"),
            ("Đọc bản trích clash đã lưu Navisworks", "navis_check_saved_clashes")]:
            reply = runtime.run(self.ctx, "work_route", dict(
                statement=phrase, role_id="vn-bim-modeler", client_tools=["dwg_create_line"]))
            self.assertEqual(reply["tools"], [tool])
            self.assertEqual(reply["provider"], "Hub")
            self.assertFalse(reply["client_tools"])
