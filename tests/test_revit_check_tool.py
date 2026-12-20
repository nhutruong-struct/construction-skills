"""Offline checks on synthetic walls and the two public RevitBridge excerpts."""
from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator

from servers import qs_wall_boq, revit_check_tool


class WallTool(unittest.TestCase):
    def setUp(self):
        self.spec = revit_check_tool.spec()
        self.args = dict(
            source="DEMO-RVT", revision="R03",
            expected=dict(element_id=61, type_id=19, level_id=7, length_mm=4800,
                          height_mm=3000, thickness_mm=200),
            details=dict(elementId=61, category="Walls", typeId=19, levelId=7,
                         location=dict(type="curve", unit="mm", length=4800,
                                       start=dict(x=100, y=0, z=150),
                                       end=dict(x=4900, y=0, z=150)),
                         boundingBox=dict(unit="mm", min=dict(x=100, y=-100, z=150),
                                          max=dict(x=4900, y=100, z=3150))),
            thickness=dict(typeId=19, canonicalUnit="mm", canonicalValue=200))

    def execute(self):
        before = deepcopy(self.args)
        Draft202012Validator(self.spec["inputSchema"]).validate(self.args)
        result = revit_check_tool.run(self.args)
        Draft202012Validator(self.spec["outputSchema"]).validate(result)
        self.assertEqual(self.args, before)
        self.assertFalse(result["write_allowed"])
        return result

    def assert_wall_blocked(self, issue):
        result = self.execute()
        self.assertIn(issue, result["issues"])
        self.assertFalse(result["wall_ok"])
        self.assertFalse(result["qs_ready"])
        for field in ("gross_m2", "gross_m3", "qs_wall"):
            self.assertIsNone(result[field])

    def test_closed_schemas(self):
        def check(schema):
            if isinstance(schema, list):
                for value in schema:
                    check(value)
            if isinstance(schema, dict):
                if schema.get("type") == "object":
                    self.assertFalse(schema["additionalProperties"])
                    self.assertCountEqual(schema["required"], schema["properties"])
                for value in schema.values():
                    check(value)

        self.assertEqual(self.spec["name"], "revit_check_wall")
        for key in ("inputSchema", "outputSchema"):
            Draft202012Validator.check_schema(self.spec[key])
            check(self.spec[key])

    def test_verified_row_passes_qs_without_assigning_a_code(self):
        result = self.execute()
        self.assertTrue(result["wall_ok"] and result["qs_ready"])
        self.assertEqual(result["issues"], [])
        self.assertEqual((result["source"], result["revision"], result["element_id"]),
                         ("DEMO-RVT", "R03", 61))
        self.assertEqual((result["gross_m2"], result["gross_m3"]), ("14.4", "2.88"))
        payload = dict(source=result["source"], revision=result["revision"],
                       deduction=dict(mode="none", threshold_m2=None),
                       walls=[result["qs_wall"]], previous_boq=None)
        Draft202012Validator(qs_wall_boq.spec()["inputSchema"]).validate(payload)
        report = qs_wall_boq.run(payload)
        self.assertEqual(report["unmapped"], ["61"])
        self.assertEqual(report["lines"][0]["gross_m3"], result["gross_m3"])

    def test_public_readbacks_and_clipped_1740_box(self):
        folder = Path(__file__).resolve().parents[1] / "examples" / "field"
        for type_id, width, volume in ((1738, 138.5, "1.9944"), (1740, 200, "2.88")):
            with self.subTest(type_id=type_id):
                path = folder / f"revit-{type_id}.json"
                self.args = json.loads(path.read_text(encoding="utf-8"))
                result = self.execute()
                self.assertTrue(result["wall_ok"] and result["qs_ready"])
                self.assertEqual(result["qs_wall"]["thickness_mm"], width)
                self.assertEqual((result["gross_m2"], result["gross_m3"]), ("14.4", volume))
                if type_id == 1740:
                    self.args["details"]["boundingBox"]["max"]["x"] = 100
                    self.assert_wall_blocked("details.boundingBox.max.x.excludes_end")

    def test_inverted_and_empty_box_ranges_are_reported(self):
        box = self.args["details"]["boundingBox"]
        for key, issue in (("x", "boundingBox.x.invalid_range"),
                           ("y", "boundingBox.y.invalid_range"), ("z", "height_mm")):
            original = box["max"][key]
            for gap in (0, -70):
                with self.subTest(key=key, gap=gap):
                    box["max"][key] = box["min"][key] + gap
                    self.assert_wall_blocked("details." + issue)
            box["max"][key] = original

    def test_parallel_box_shift_is_detected_even_when_spans_match(self):
        details = self.args["details"]
        details["location"]["start"].update(x=0, y=4900)
        details["location"]["end"].update(x=0, y=100)
        box = details["boundingBox"]
        box["min"].update(x=-100, y=100)
        box["max"].update(x=100, y=4900)
        self.assertTrue(self.execute()["qs_ready"])
        box["min"]["x"], box["max"]["x"] = 1, 201
        self.assert_wall_blocked("details.boundingBox.min.x.excludes_start")

    def test_fractional_type_width_cannot_be_rounded_for_qs(self):
        self.args["expected"]["thickness_mm"] = None
        # Keep the larger 200 mm box. Width must come from the type alone.
        self.args["thickness"]["canonicalValue"] = 138.501
        result = self.execute()
        self.assertTrue(result["wall_ok"])
        self.assertEqual(Decimal(result["gross_m3"]), Decimal("1.9944144"))
        self.assertTrue(result["qs_ready"])
        self.assertEqual(result["qs_wall"]["thickness_mm"], 138.501)

    def test_missing_wrong_or_mismatched_type_width(self):
        for width, reason in ((None, "thickness.missing"),
                              (dict(self.args["thickness"], typeId=92), "thickness.type_id"),
                              (dict(self.args["thickness"], canonicalValue=201), "thickness.mismatch")):
            with self.subTest(reason=reason):
                self.args["thickness"] = width
                result = self.execute()
                self.assertIn(reason, result["issues"])
                self.assertEqual(result["gross_m2"], "14.4")
                self.assertIsNone(result["gross_m3"])
                self.assertFalse(result["qs_ready"])
                self.assertIsNone(result["qs_wall"])

    def test_mismatches_block_gross_and_qs(self):
        details = self.args["details"]
        for changes in (dict(elementId=62), dict(levelId=3), dict(category="Doors"),
                        dict(typeId=5), dict(location=dict(details["location"], length=4700))):
            with self.subTest(changes=changes):
                self.args["details"] = dict(details, **changes)
                result = self.execute()
                self.assertFalse(result["wall_ok"])
                self.assertIsNone(result["gross_m2"])
                self.assertIsNone(result["qs_wall"])

    def test_reject_malformed_or_untrusted_inputs(self):
        original = self.args
        for path, value in ((("commit",), True), (("source",), "../private"),
                            (("revision",), " "), (("expected", "type_id"), True),
                            (("details", "location", "unit"), "ft"),
                            (("details", "location", "start"), {"z": 150}),
                            (("details", "boundingBox", "max"), {"x": 4900, "z": 3150}),
                            (("thickness", "display"), "139"),
                            (("thickness", "canonicalUnit"), "in")):
            with self.subTest(path=path):
                payload = deepcopy(original)
                target = payload
                for part in path[:-1]:
                    target = target[part]
                target[path[-1]] = value
                with self.assertRaises(ValueError):
                    revit_check_tool.run(payload)
