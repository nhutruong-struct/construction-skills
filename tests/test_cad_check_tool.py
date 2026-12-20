"""Offline contract checks for the public AutoCAD line snapshots."""
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

from jsonschema import Draft202012Validator

from servers import cad_check_tool, runtime


FIELD = Path(__file__).resolve().parents[1] / "examples" / "field"
TOOL = "cad_check_rectangle"


def snapshot(year=2024, *, raw=True):
    suffix = "-raw" if raw else ""
    return json.loads((FIELD / f"cad-{year}{suffix}.json").read_bytes())


class CadCheckTool(unittest.TestCase):
    ctx = SimpleNamespace(mode="read_only")

    def test_closed_contracts_including_both_entity_shapes(self):
        def check(node):
            if isinstance(node, dict):
                if node.get("type") == "object":
                    self.assertIs(node["additionalProperties"], False)
                    self.assertCountEqual(node["required"], node["properties"])
                for child in node.values():
                    check(child)
            elif isinstance(node, list):
                for child in node:
                    check(child)

        spec = cad_check_tool.spec()
        self.assertEqual(spec["name"], TOOL)
        for key in ("inputSchema", "outputSchema"):
            Draft202012Validator.check_schema(spec[key])
            check(spec[key])

    def test_original_and_compact_snapshots_give_the_same_measurements(self):
        for year in (2024, 2025):
            with self.subTest(year=year):
                raw, compact = snapshot(year), snapshot(year, raw=False)
                before = deepcopy(raw)
                for row, short in zip(raw["entities"], compact["entities"], strict=True):
                    self.assertEqual(set(row) - set(short), {"color_index", "extents"})
                    self.assertEqual(row["color_index"], 256)
                result = runtime.run(self.ctx, TOOL, raw)
                self.assertEqual(raw, before)
                self.assertEqual(result, runtime.run(self.ctx, TOOL, compact))
                self.assertEqual((result["source"], result["revision"]), (raw["source"], raw["revision"]))
                self.assertEqual((result["area_mm2"], result["perimeter_mm"]), (14_400_000, 15_600))
                self.assertEqual(result["status"], "review_required")
                self.assertIs(result["write_allowed"], False)

    def assert_invalid(self, args):
        with self.assertRaisesRegex(ValueError, "^INVALID_INPUT"):
            runtime.run(self.ctx, TOOL, args)
        with self.assertRaises(ValueError):
            cad_check_tool.run(args)

    def test_color_index_is_an_entity_value_and_does_not_change_measurements(self):
        args = snapshot()
        expected = runtime.run(self.ctx, TOOL, args)
        for row, color in zip(args["entities"], (0, 1, 255, 256), strict=True):
            row["color_index"] = color
        self.assertEqual(runtime.run(self.ctx, TOOL, args), expected)

    def test_extra_commands_are_rejected_at_every_level(self):
        for raw in (False, True):
            args = snapshot(raw=raw)
            row = args["entities"][1]
            targets = [args, row, row["start"], row["end"]]
            if raw:
                bounds = row["extents"]
                targets.extend([bounds, bounds["min"], bounds["max"]])
            for i, target in enumerate(targets):
                with self.subTest(raw=raw, target=i):
                    target["command"] = "unexpected"
                    self.assert_invalid(args)
                    del target["command"]

    def test_no_partial_rows_or_bound_points(self):
        for key in snapshot()["entities"][0]:
            with self.subTest(missing=key):
                args = snapshot()
                del args["entities"][0][key]
                self.assert_invalid(args)
        for side in ("min", "max"):
            for axis in (None, "x", "y", "z"):
                with self.subTest(side=side, missing=axis):
                    args = snapshot()
                    bounds = args["entities"][2]["extents"]
                    if axis is None:
                        del bounds[side]
                    else:
                        del bounds[side][axis]
                    self.assert_invalid(args)

    def test_malformed_color_or_extents_are_rejected(self):
        for value in (-1, 257, True, 1.25, "256", None):
            with self.subTest(color=value):
                args = snapshot()
                args["entities"][3]["color_index"] = value
                self.assert_invalid(args)
        for value in (None, [], "unexpected", {}):
            with self.subTest(extents=value):
                args = snapshot()
                args["entities"][3]["extents"] = value
                self.assert_invalid(args)
        for value in (True, "0", None, 1e13):
            with self.subTest(coordinate=value):
                args = snapshot()
                args["entities"][3]["extents"]["max"]["y"] = value
                self.assert_invalid(args)

    def test_only_four_entities_are_accepted(self):
        args = snapshot()
        rows = args["entities"]
        for invalid in (rows[:-1], rows + rows[:1], {"entities": rows}):
            with self.subTest(shape=type(invalid), count=len(invalid)):
                self.assert_invalid(dict(args, entities=invalid))

    def test_nonfinite_extents_cannot_bypass_json_checks_in_python(self):
        args = snapshot()
        args["entities"][0]["extents"]["min"]["x"] = float("nan")
        with self.assertRaises(ValueError):
            runtime.run(self.ctx, TOOL, args)
        with self.assertRaises(ValueError):
            cad_check_tool.run(args)

    def test_extents_cannot_substitute_for_geometry(self):
        args = snapshot()
        args["entities"][0]["end"]["x"] -= 1
        with self.assertRaisesRegex(ValueError, "INCONSISTENT_LENGTH"):
            runtime.run(self.ctx, TOOL, args)
