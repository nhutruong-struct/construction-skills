from copy import deepcopy
from decimal import Decimal, localcontext
import json
from pathlib import Path
import unittest

from servers.version import VERSION

from jsonschema import Draft202012Validator as Schema

from servers.qs_wall_boq import run, spec


SKILL = Path(__file__).resolve().parents[1] / "skills" / "qs-wall-boq"


def sample():
    openings = [
        dict(opening_id="D", width_mm=1000, height_mm=1500, position=dict(x_mm=0, y_mm=0)),
        dict(opening_id="V", width_mm=500, height_mm=500, position=dict(x_mm=1000, y_mm=0)),
    ]
    wall = dict(wall_id="W1", length_mm=4000, height_mm=3000, thickness_mm=200,
                count=2, openings=openings, boq=dict(item_code="M.01", unit="m3"))
    return dict(source="DEMO", revision="R2", deduction=dict(mode="all", threshold_m2=None),
                walls=[wall], previous_boq=None)


def baseline(*items):
    return dict(source="BOQ", revision="R1", items=[
        dict(item_code=code, unit=unit, quantity=quantity) for code, unit, quantity in items
    ])


class WallBoq(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = spec()
        cls.inputs = Schema(cls.tool["inputSchema"])
        cls.outputs = Schema(cls.tool["outputSchema"])

    def checked(self, args):
        self.inputs.validate(args)
        result = run(args)
        self.outputs.validate(result)
        return result

    def invalid(self, args, code, schema=False):
        if schema:
            self.assertFalse(self.inputs.is_valid(args))
        with self.assertRaisesRegex(ValueError, f"^{code}$"):
            run(args)

    def test_strict_bounded_contract(self):
        def visit(node):
            if isinstance(node, list):
                for value in node:
                    visit(value)
            if not isinstance(node, dict):
                return
            self.assertNotIn("$ref", node)
            kind = node.get("type")
            if kind == "object":
                self.assertIs(node["additionalProperties"], False)
                self.assertCountEqual(node["required"], node["properties"])
            elif kind == "array":
                self.assertLessEqual(0, node["minItems"])
                self.assertLessEqual(node["maxItems"], 128)
            elif kind in ("integer", "number"):
                self.assertLessEqual(node["minimum"], node["maximum"])
            elif kind == "string" and "enum" not in node:
                self.assertLessEqual(node["minLength"], node["maxLength"])
            for value in node.values():
                visit(value)

        self.assertEqual(set(self.tool), {"name", "description", "inputSchema", "outputSchema"})
        self.assertEqual(self.tool["name"], "qs_wall_boq")
        for key in ("inputSchema", "outputSchema"):
            Schema.check_schema(self.tool[key])
            visit(self.tool[key])

    def test_skill_and_replay(self):
        from servers.catalog import load, package

        entry, prompt = package(SKILL, {"qs_wall_boq": dict(self.tool, effect="read")})
        self.assertEqual(prompt, "qs-wall-boq")
        self.assertEqual(entry["frontmatter"]["metadata"]["version"], VERSION)
        case = load(SKILL / "examples/case.json")
        self.assertEqual(case["tool"], self.tool["name"])
        original = deepcopy(case["input"])
        out = self.checked(case["input"])
        self.assertEqual(out, case["output"])
        self.assertEqual(out, json.loads(json.dumps(run(case["input"]), allow_nan=False)))
        self.assertEqual(case["input"], original)
        self.assertEqual(out["unmapped"], ["T04"])
        self.assertEqual(out["totals"][-1]["current"], "7.044")
        self.assertEqual(out["totals"][-1]["delta"], "0.144")
        self.assertEqual(out["lines"][2]["unlocated_ids"], ["C01"])
        for line in out["lines"]:
            self.assertEqual((line["source"], line["revision"]), ("DEMO-A101", "R03"))

    def test_threshold_is_per_opening_before_repetition(self):
        for mode, threshold, ids, deducted, net, volume in [
            ("all", None, ["D", "V"], "3.5", "20.5", "4.1"),
            ("none", None, [], "0", "24", "4.8"),
            ("above", "0.25", ["D"], "3", "21", "4.2"),
            ("at_least", "0.250000", ["D", "V"], "3.5", "20.5", "4.1"),
            ("above", "1.5", [], "0", "24", "4.8"),
        ]:
            with self.subTest(mode=mode, threshold=threshold):
                args = sample()
                args["deduction"] = dict(mode=mode, threshold_m2=threshold)
                out = self.checked(args)
                line = out["lines"][0]
                self.assertEqual(out["deduction"], args["deduction"])
                self.assertEqual(line["deducted_ids"], ids)
                self.assertEqual((line["gross_m2"], line["openings_m2"]), ("24", "3.5"))
                self.assertEqual((line["deducted_m2"], line["net_m2"]), (deducted, net))
                self.assertEqual((line["gross_m3"], line["net_m3"]), ("4.8", volume))
                self.assertEqual(line["boq"]["quantity"], volume)

    def test_exact_volume_and_delta_in_low_precision_context(self):
        args = sample()
        args["walls"][0].update(length_mm=1001, height_mm=1001, thickness_mm=101, count=3, openings=[])
        args["previous_boq"] = baseline(("M.01", "m3", "0.303606304"))
        with localcontext(prec=2):
            out = self.checked(args)
        self.assertEqual(out["lines"][0]["net_m2"], "3.006003")
        self.assertEqual(out["lines"][0]["net_m3"], "0.303606303")
        self.assertEqual(out["totals"][0]["delta"], "-0.000000001")

    def test_revit_wall_uses_reported_thickness_without_rounding(self):
        args = sample()
        args["walls"][0].update(length_mm=4800, height_mm=3000, thickness_mm=138.5,
                                count=1, openings=[])
        args["previous_boq"] = baseline(("M.01", "m3", "1.9872"))
        out = self.checked(json.loads(json.dumps(args)))
        line = out["lines"][0]
        self.assertEqual((line["gross_m2"], line["net_m3"]), ("14.4", "1.9944"))
        self.assertEqual(line["boq"]["quantity"], "1.9944")
        self.assertEqual(out["totals"][0]["delta"], "0.0072")

    def test_micron_thickness_preserves_all_twelve_decimal_places(self):
        args = sample()
        args["walls"][0].update(length_mm=1001, height_mm=1001, thickness_mm=101.001,
                                count=1, openings=[])
        args["previous_boq"] = baseline(("M.01", "m3", "0.101203103002"))
        with localcontext(prec=2):
            out = self.checked(args)
        self.assertEqual(out["lines"][0]["gross_m3"], "0.101203103001")
        self.assertEqual(out["totals"][0]["previous"], "0.101203103002")
        self.assertEqual(out["totals"][0]["delta"], "-0.000000000001")
        args["walls"][0]["openings"] = [dict(opening_id="U", width_mm=1, height_mm=2, position=None)]
        out = self.checked(args)
        self.assertEqual(out["lines"][0]["deducted_m3"], "0.000000202002")
        self.assertEqual(out["totals"][0]["current"], "0.101202900999")
        self.assertEqual(out["totals"][0]["delta"], "-0.000000202003")

    def test_thickness_is_bounded_numeric_and_never_rounded(self):
        args = sample()
        wall = args["walls"][0]
        wall.update(length_mm=5000, height_mm=5000, count=1, openings=[])
        for value in (1, 1.001, 138.5, 4999.999, 5000, 5000.0):
            with self.subTest(value=value):
                wall["thickness_mm"] = value
                volume = self.checked(args)["lines"][0]["net_m3"]
                self.assertEqual(Decimal(volume), Decimal(str(value)) * 25 / 1000)
        for value in (0.999, 5000.001, 5001, "138.5", False, None):
            with self.subTest(value=value):
                wall["thickness_mm"] = value
                self.invalid(args, "BAD_THICKNESS", schema=True)
        for value in (138.5001, 1.000000001, float("nan"), float("inf")):
            with self.subTest(value=value):
                wall["thickness_mm"] = value
                self.invalid(args, "BAD_THICKNESS")
        wall.update(height_mm=138, thickness_mm=138.001)
        self.invalid(args, "BAD_THICKNESS")

    def test_fractional_areas_and_volume_use_each_walls_own_depth(self):
        args = sample()
        wall = args["walls"][0]
        wall.update(length_mm=1001, height_mm=2003, thickness_mm=101)
        wall["openings"][0].update(width_mm=43, height_mm=101)
        wall["openings"][1].update(width_mm=42, height_mm=101, position=dict(x_mm=43, y_mm=0))
        args["walls"].append(dict(wall, wall_id="W2", thickness_mm=177, count=3))
        args["deduction"] = dict(mode="above", threshold_m2="0.004242")
        out = self.checked(args)
        self.assertEqual(out["lines"][0]["deducted_ids"], ["D"])
        self.assertEqual(out["lines"][1]["deducted_m2"], "0.013029")
        cubic_mm = (1001 * 2003 - 43 * 101) * (101 * 2 + 177 * 3)
        self.assertEqual(Decimal(out["totals"][0]["current"]) * 1_000_000_000, cubic_mm)

    def test_group_by_code_and_unit_only_and_keep_previous_only(self):
        args = sample()
        wall = args["walls"][0]
        args["walls"].extend([dict(wall, wall_id="W2", count=1),
                              dict(wall, wall_id="W3", boq=dict(item_code="M.01", unit="m2")),
                              dict(wall, wall_id="W4", boq=None)])
        args["previous_boq"] = baseline(("M.02", "m2", "1.50"), ("M.01", "m3", "6.15"))
        out = self.checked(args)
        self.assertEqual(out["previous_boq"], dict(source="BOQ", revision="R1"))
        self.assertEqual(out["totals"], [
            dict(item_code="M.01", unit="m2", current="20.5", previous="0",
                 delta="20.5", status="current_only"),
            dict(item_code="M.01", unit="m3", current="6.15", previous="6.15",
                 delta="0", status="both"),
            dict(item_code="M.02", unit="m2", current="0", previous="1.5",
                 delta="-1.5", status="previous_only"),
        ])
        self.assertEqual(out["unmapped"], ["W4"])
        self.assertIsNone(out["lines"][-1]["boq"])
        self.assertEqual(out["lines"][-1]["net_m3"], "4.1")
        args["walls"].reverse()
        self.assertEqual(self.checked(args)["totals"], out["totals"])

    def test_absent_baseline_empty_baseline_and_no_mapping(self):
        args = sample()
        row = self.checked(args)["totals"][0]
        self.assertEqual((row["status"], row["previous"], row["delta"]), ("no_baseline", None, None))
        args["previous_boq"] = baseline()
        row = self.checked(args)["totals"][0]
        self.assertEqual((row["status"], row["previous"], row["delta"]), ("current_only", "0", "4.1"))
        args["walls"][0]["boq"] = None
        out = self.checked(args)
        self.assertEqual(out["totals"], [])
        self.assertEqual(out["unmapped"], ["W1"])

    def test_opening_edges_and_partial_locations(self):
        args = sample()
        openings = args["walls"][0]["openings"]
        openings.append(dict(openings[1], opening_id="U", position=None))
        openings.append(dict(openings[1], opening_id="E", position=dict(x_mm=3500, y_mm=2500)))
        line = self.checked(args)["lines"][0]
        self.assertEqual(line["unlocated_ids"], ["U"])
        self.assertEqual(line["deducted_ids"], ["D", "V", "U", "E"])
        self.assertEqual(line["net_m2"], "19.5")
        args["deduction"]["mode"] = "none"
        for x, y, code in [(3501, 2500, "OUTSIDE_WALL"), (3500, 2501, "OUTSIDE_WALL"),
                           (999, 1499, "OPENING_OVERLAP"), (10, 10, "OPENING_OVERLAP")]:
            with self.subTest(x=x, y=y):
                openings[-1]["position"] = dict(x_mm=x, y_mm=y)
                self.invalid(args, code)

    def test_unlocated_openings_still_must_fit(self):
        args = sample()
        openings = args["walls"][0]["openings"]
        for width, height, reason in [(4001, 1, "OUTSIDE_WALL"), (1, 3001, "OUTSIDE_WALL"),
                                      (4000, 3000, "OPENINGS_FILL_WALL")]:
            openings[:] = [dict(opening_id="O", width_mm=width, height_mm=height, position=None)]
            self.invalid(args, reason)
        openings[0]["height_mm"] = 1600
        openings.append(dict(openings[0], opening_id="P"))
        self.invalid(args, "OPENINGS_FILL_WALL")

    def test_unlocated_pair_forced_to_overlap_despite_free_area(self):
        args = sample()
        wall = args["walls"][0]
        wall.update(length_mm=3000, count=1)
        wall["openings"] = [dict(opening_id=name, width_mm=1700, height_mm=1800, position=None)
                            for name in ("O1", "O2")]
        self.invalid(args, "OPENING_OVERLAP")
        args["deduction"]["mode"] = "none"
        self.invalid(args, "OPENING_OVERLAP")
        # Touching edges along either axis is allowed.
        for width, height in ((1300, 1800), (1700, 1200)):
            wall["openings"][1].update(width_mm=width, height_mm=height)
            self.assertEqual(self.checked(args)["lines"][0]["unlocated_ids"], ["O1", "O2"])

    def test_unlocated_opening_must_fit_beside_fixed_opening(self):
        args = sample()
        fixed, unknown = args["walls"][0]["openings"]
        fixed.update(position=dict(x_mm=1500, y_mm=750))
        unknown.update(width_mm=1501, height_mm=751, position=None)
        self.invalid(args, "OPENING_OVERLAP")
        args["walls"][0]["openings"].reverse()
        self.invalid(args, "OPENING_OVERLAP")
        unknown["width_mm"] = 1500
        self.assertEqual(self.checked(args)["lines"][0]["unlocated_ids"], ["V"])

    def test_duplicates_and_ambiguous_code(self):
        args = sample()
        wall = args["walls"][0]
        args["walls"].append(dict(wall, wall_id="w1"))
        self.invalid(args, "DUPLICATE_WALL")
        args["walls"].pop()
        wall["openings"][1]["opening_id"] = "d"
        self.invalid(args, "DUPLICATE_OPENING")
        args = sample()
        args["previous_boq"] = baseline(("M.01", "m3", "1"), ("M.01", "m3", "2"))
        self.invalid(args, "DUPLICATE_PREVIOUS_ITEM")
        args["previous_boq"] = baseline(("m.01", "m3", "1"))
        self.invalid(args, "AMBIGUOUS_CODE")

    def test_reject_invalid_sizes_and_batches(self):
        for field, invalid in [("length_mm", 0), ("length_mm", 1000001), ("height_mm", -1),
                               ("length_mm", 4800.1), ("count", True), ("count", 0),
                               ("count", "2"), ("height_mm", 2.5), ("count", 1001)]:
            with self.subTest(field=field, value=invalid):
                args = sample()
                args["walls"][0][field] = invalid
                self.invalid(args, "BAD_INTEGER", schema=True)
        args = sample()
        args["walls"][0]["thickness_mm"] = 3001
        self.invalid(args, "BAD_THICKNESS")
        args = sample()
        args["walls"][0]["openings"][0]["position"]["x_mm"] = -1
        self.invalid(args, "BAD_INTEGER", schema=True)
        args["walls"][0]["openings"] *= 17
        self.invalid(args, "BAD_BATCH", schema=True)
        self.invalid(dict(sample(), walls=[]), "BAD_BATCH", schema=True)
        self.invalid(dict(sample(), walls=sample()["walls"] * 65), "BAD_BATCH", schema=True)
        args = sample()
        args["previous_boq"] = baseline(*([("A", "m3", "0")] * 65))
        self.invalid(args, "BAD_BATCH", schema=True)

    def test_reject_bad_rules_units_and_decimals(self):
        args = sample()
        for mode, threshold, error in [
            ("all", "0", "UNUSED_THRESHOLD"), ("other", None, "BAD_MODE"),
            ("above", None, "BAD_DECIMAL"), ("at_least", "0.0000001", "BAD_DECIMAL"),
        ]:
            args["deduction"] = dict(mode=mode, threshold_m2=threshold)
            self.invalid(args, error, schema=True)
        args = sample()
        for value in (1.25, False, "NaN", "1e3", "0,5", "-1", "1.0000000000001", "9" * 13, " 2"):
            with self.subTest(value=value):
                args["previous_boq"] = baseline(("M.01", "m3", value))
                self.invalid(args, "BAD_DECIMAL", schema=True)
        args = sample()
        args["walls"][0]["boq"]["unit"] = "m"
        self.invalid(args, "BAD_UNIT", schema=True)

    def test_reject_paths_commands_and_missing_fields(self):
        for value in ("", "../x", "a..b", "D:\\file", "x()", "=1+2", "A" * 49, None):
            self.invalid(dict(sample(), source=value), "BAD_CODE", schema=True)
        args = sample()
        args["walls"][0]["openings"][0]["position"].pop("y_mm")
        self.invalid(args, "BAD_FIELDS", schema=True)
        args = sample()
        args["walls"][0]["boq"]["command"] = "save"
        self.invalid(args, "BAD_FIELDS", schema=True)
        args = sample()
        del args["revision"]
        self.invalid(args, "BAD_FIELDS", schema=True)
        self.invalid(dict(sample(), approved=True), "BAD_FIELDS", schema=True)

    def test_upper_bounds_fit_output(self):
        args = sample()
        wall = args["walls"][0]
        wall.update(length_mm=1_000_000, height_mm=100_000, thickness_mm=5000, count=1000, openings=[])
        args["walls"] = [dict(wall, wall_id=f"W{i}") for i in range(64)]
        args["previous_boq"] = baseline(("M.01", "m3", "999999999999.999999999999"))
        row = self.checked(args)["totals"][0]
        self.assertEqual(row["current"], "32000000000")
        self.assertEqual(row["delta"], "-967999999999.999999999999")


if __name__ == "__main__":
    unittest.main()
