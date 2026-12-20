"""Offline shopdrawing checks on synthetic, bounded XY extracts."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator as Schema

from servers.cad_shopdrawing import run, spec


SKILL = Path(__file__).resolve().parents[1] / "skills" / "cad-shopdrawing"
CASE = json.loads((SKILL / "examples/case.json").read_text(encoding="utf-8"))


def line(key, a, b, kind="feature"):
    return dict(id=key, kind=kind, start=dict(x=a[0], y=a[1]), end=dict(x=b[0], y=b[1]))


def ring(*points, prefix="P"):
    return [line(f"{prefix}{i}", a, b, "outline")
            for i, (a, b) in enumerate(zip(points, points[1:] + points[:1]))]


class Shopdrawing(unittest.TestCase):
    def setUp(self):
        self.args = deepcopy(CASE["input"])
        self.detail = self.args["details"][0]
        self.paper = self.args["paper"]

    def result(self, status="review_required"):
        output = run(self.args)
        Schema(spec()["outputSchema"]).validate(output)
        self.assertEqual(output["status"], status)
        self.assertIs(output["write_allowed"], False)
        return output["details"][0]

    def test_closed_bounded_schemas_and_example(self):
        contract = spec()
        self.assertEqual(contract["name"], CASE["tool"])

        def check(node):
            self.assertNotIn("$ref", node)
            if node["type"] == "object":
                self.assertIs(node["additionalProperties"], False)
                self.assertCountEqual(node["required"], node["properties"])
                for child in node["properties"].values():
                    check(child)
            elif node["type"] == "array":
                self.assertLessEqual(node["minItems"], node["maxItems"])
                check(node["items"])
            elif node["type"] == "string":
                self.assertTrue(node.get("enum") or node.get("maxLength"))
            elif node["type"] in ("number", "integer"):
                self.assertLess(node["minimum"], node["maximum"])

        for key in ("input", "output"):
            schema = contract[key + "Schema"]
            check(schema)
            Schema.check_schema(schema)
            Schema(schema).validate(CASE[key])
        original = deepcopy(self.args)
        output = run(self.args)
        self.assertEqual(output, CASE["output"])
        self.assertEqual(json.loads(json.dumps(output, allow_nan=False)), run(self.args))
        self.assertEqual(self.args, original)
        self.assertFalse(Schema(contract["outputSchema"]).is_valid(dict(output, write_allowed=True)))

    def test_unordered_reversed_concave_outline_and_witnesses(self):
        lines = self.detail["lines"]
        lines[2]["start"], lines[2]["end"] = lines[2]["end"], lines[2]["start"]
        lines[0], lines[4] = lines[4], lines[0]
        plan = self.result()
        self.assertEqual((plan["area_mm2"], plan["perimeter_mm"]), (12_240_000, 15_600))
        self.assertEqual(plan["chains"], CASE["output"]["details"][0]["chains"])
        self.assertEqual(plan["model_origin"], {"x": 1000, "y": 2000})
        self.assertEqual(plan["paper_origin"], {"x": 32, "y": 32})
        for chain in plan["chains"]:
            axis = chain["axis"].lower()
            for dim in [*chain["parts"], chain["overall"]]:
                self.assertEqual((dim["p2"][axis] - dim["p1"][axis]) * 20, dim["measured_mm"])
            self.assertEqual(chain["sum_mm"], sum(p["measured_mm"] for p in chain["parts"]))
            self.assertEqual(chain["sum_mm"], chain["overall"]["measured_mm"])

    def test_diagonal_length_is_not_projected_length(self):
        self.detail.update(lines=ring((-4000, -3000), (0, 0), (0, -3000)),
                           x=dict(parts_mm=[4000], total_mm=4000),
                           y=dict(parts_mm=[3000], total_mm=3000))
        plan = self.result()
        self.assertEqual(plan["lines"][0]["length_mm"], 5000)
        self.assertEqual(plan["area_mm2"], 6_000_000)
        self.assertEqual(plan["perimeter_mm"], 12_000)
        self.assertEqual(plan["chains"][0]["overall"]["measured_mm"], 4000)
        self.assertEqual(plan["lines"][0]["end"], dict(x=232, y=182))

    def test_offsetting_errors_and_inclusive_tolerance(self):
        self.detail["x"]["parts_mm"] = [1200.5, 1799.5, 1800]
        self.assertEqual(self.result()["issues"], [])
        self.detail["x"]["parts_mm"] = [1200.501, 1799.499, 1800]
        plan = self.result("hold")
        self.assertEqual(plan["issues"], ["X_PART_DEVIATION"])
        x = plan["chains"][0]
        self.assertEqual([d["delta_mm"] for d in x["parts"]], [-0.501, 0.501, 0])
        self.assertEqual(x["closure_mm"], 0)
        self.assertEqual(x["sum_delta_mm"], 0)

    def test_independent_total_and_accumulated_errors(self):
        self.detail["x"]["parts_mm"] = [1200.25, 1800.25, 1800.25]
        self.detail["y"]["total_mm"] = 2997
        plan = self.result("hold")
        self.assertCountEqual(plan["issues"], ["X_CLOSURE", "X_SUM_DEVIATION",
                                               "Y_CLOSURE", "Y_TOTAL_DEVIATION"])
        x, y = plan["chains"]
        self.assertEqual((x["closure_mm"], x["sum_delta_mm"]), (0.75, -0.75))
        self.assertEqual((y["closure_mm"], y["overall"]["delta_mm"]), (3, 3))

    def test_packing_breaks_rows_and_includes_title_and_dimensions(self):
        self.paper.update(width_mm=557, height_mm=389)
        self.args["details"] = [dict(self.detail, code=f"D{i}") for i in range(4)]
        plans = run(self.args)["details"]
        self.assertEqual([p["bounds"]["min"] for p in plans],
                         [dict(x=12, y=12), dict(x=281, y=12), dict(x=12, y=197), dict(x=281, y=197)])
        for plan in plans:
            self.assertEqual(plan["issues"], [])
            for axis in "xy":
                self.assertLess(plan["title_at"][axis], plan["bounds"]["max"][axis])
                for chain in plan["chains"]:
                    self.assertGreater(chain["overall"]["base"][axis], plan["bounds"]["min"][axis])
        self.paper["height_mm"] = 388.999
        self.result("hold")
        self.assertEqual([p["issues"] for p in run(self.args)["details"]],
                         [[], [], ["OUT_OF_FRAME"], ["OUT_OF_FRAME"]])

    def test_overflow_and_confined_text_do_not_auto_rescale(self):
        self.paper["width_mm"] = 287.999
        self.assertEqual(self.result("hold")["issues"], ["OUT_OF_FRAME"])
        self.paper["scale"] = 200
        plan = self.result("hold")
        self.assertEqual(plan["issues"], ["X_TEXT_CONFLICT", "Y_TEXT_CONFLICT"])
        self.assertEqual(plan["lines"][0]["end"]["x"] - plan["paper_origin"]["x"], 24)

    def test_intersection_and_outside_in_concave_notch(self):
        lines = self.detail["lines"]
        lines.append(line("B2", (1000, 3800), (4000, 3800)))
        self.assertEqual(self.result("hold")["issues"], ["FEATURE_CONFLICT"])
        lines[-1] = line("B2", (4000, 5000), (5800, 3800))
        self.assertEqual(self.result("hold")["issues"], ["FEATURE_OUTSIDE"])
        lines[-1] = line("B2", (2200, 2000), (4000, 2000))
        self.assertIn("FEATURE_CONFLICT", self.result("hold")["issues"])

    def test_midpoint_just_outside_near_collinear_edges(self):
        # A floating-point cross product loses the small notch between the two edges.
        a, b = (0, 0), (10_000_000, 9_999_999.999)
        c = (9_999_999.999, 9_999_999.998)
        self.detail.update(lines=ring(a, c, b, (b[0], 0)) + [line("N", a, b)],
                           x=dict(parts_mm=[c[0], 0.001], total_mm=b[0]),
                           y=dict(parts_mm=[c[1], 0.001], total_mm=b[1]))
        self.assertIn("FEATURE_OUTSIDE", self.result("hold")["issues"])

    def test_invalid_rings_never_repaired(self):
        edges = self.detail["lines"]
        cases = [
            (edges[1:], "OPEN_OR_BRANCHED"),
            (edges + [line("B2", (1000, 2000), (1000, 2000))], "ZERO_OR_DUPLICATE_LINE"),
            (edges + [line("B2", (5800, 2000), (1000, 2000))], "ZERO_OR_DUPLICATE_LINE"),
            (ring((0, 0), (10, 10), (0, 10), (10, 0)), "OUTLINE_INTERSECTION"),
            (ring((0, 0), (10, 0), (5, 0), (5, 5)), "OUTLINE_INTERSECTION"),
            (ring((0, 0), (1, 0), (1, 1)) + ring((3, 0), (4, 0), (4, 1), prefix="Q"),
             "MULTIPLE_OUTLINES"),
        ]
        for lines, error in cases:
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, f"^{error}$"):
                self.detail["lines"] = lines
                run(self.args)

    def test_invalid_payloads_and_limits(self):
        args, detail, paper = self.args, self.detail, self.paper
        lines = detail["lines"]
        cases = [None, [], {}, dict(args, units="m"), dict(args, details=[]), dict(args, path="a"),
                 dict(args, details=[detail] * 7), dict(args, details=[detail, dict(detail, code="ct-01")])]
        for value in ("", "a\nb", "A" * 65, "A ", "a/b", "..", "A()", False):
            cases.extend([dict(args, source=value), dict(args, revision=value)])
        for value in (None, True, "1", -1, 11, 1e-5, float("nan"), float("inf"), 10 ** 500):
            cases.append(dict(args, tolerance_mm=value))
        for changes in (dict(scale=True), dict(scale=0), dict(scale=501), dict(width_mm=5000),
                        dict(height_mm=80, margin_mm=40), dict(margin_mm=-1), dict(title="A")):
            cases.append(dict(args, paper=dict(paper, **changes)))
        for changes in (dict(x=None), dict(y=dict(parts_mm=[1], total_mm=1)),
                        dict(x=dict(parts_mm=[1, 2, 0], total_mm=3)), dict(lines=lines * 2),
                        dict(lines=lines + [dict(lines[0], id="a1")]), dict(code="CT;01")):
            cases.append(dict(args, details=[dict(detail, **changes)]))
        for changes in (dict(kind="arc"), dict(id="a2"), dict(command="A"), dict(start=None),
                        dict(start=dict(x=1, y=1, z=0)), dict(start=dict(x=True, y=1)),
                        dict(end=dict(x=1, y=10_000_001)), dict(end=dict(x=0.0001, y=1))):
            cases.append(dict(args, details=[dict(detail, lines=[dict(lines[0], **changes), *lines[1:]])]))
        for i, case in enumerate(cases):
            with self.subTest(index=i), self.assertRaisesRegex(ValueError, "^[A-Z_]+$"):
                run(case)

    def test_large_legal_batch_has_bounded_json_even_when_it_cannot_fit(self):
        bound = 10_000_000
        self.paper.update(scale=1)
        self.detail.update(lines=ring((-bound, -bound), (bound, -bound), (bound, bound), (-bound, bound)),
                           x=dict(parts_mm=[2 * bound], total_mm=2 * bound),
                           y=dict(parts_mm=[2 * bound], total_mm=2 * bound))
        self.args["details"] = [dict(self.detail, code=f"D{i}") for i in range(6)]
        self.assertEqual(self.result("hold")["area_mm2"], (2 * bound) ** 2)


if __name__ == "__main__":
    unittest.main()
