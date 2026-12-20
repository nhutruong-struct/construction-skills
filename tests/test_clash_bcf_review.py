"""Synthetic clash extracts only. No Navisworks, IFC engine or project session."""
from copy import deepcopy
import json
import unittest

from servers.version import VERSION

from jsonschema import Draft202012Validator as Schema

from servers.catalog import ROOT, load, package
from servers.clash_bcf_review import run, spec


FOLDER = ROOT / "skills/clash-bcf-review"
NAVIS_A = "aa000001-0000-0000-0000-000000000001"
NAVIS_B = "bb000002-0000-0000-0000-000000000002"


class ClashReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = load(FOLDER / "examples/case.json")
        cls.tool = spec()
        cls.inputs = Schema(cls.tool["inputSchema"])
        cls.outputs = Schema(cls.tool["outputSchema"])

    def setUp(self):
        self.args = deepcopy(self.case["input"])
        self.hit = self.args["clashes"][0]
        self.old = self.args["previous_issues"][0]

    def review(self, **changes):
        args = dict(self.args, **changes)
        before = deepcopy(args)
        self.inputs.validate(args)
        result = run(args)
        self.assertEqual(args, before)
        self.outputs.validate(result)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        return result

    def test_closed_bounded_contract(self):
        def check(node):
            if isinstance(node, list):
                for child in node:
                    check(child)
            if isinstance(node, dict):
                self.assertNotIn("$ref", node)
                if node.get("type") == "object":
                    self.assertIs(node["additionalProperties"], False)
                    self.assertCountEqual(node["properties"], node["required"])
                elif node.get("type") == "array":
                    self.assertLessEqual(node["maxItems"], 100)
                elif node.get("type") in ("integer", "number"):
                    self.assertLessEqual(node["minimum"], node["maximum"])
                elif node.get("type") == "string":
                    self.assertTrue("enum" in node or "maxLength" in node)
                for child in node.values():
                    check(child)

        self.assertEqual(self.tool["name"], "clash_bcf_review")
        for key in ("inputSchema", "outputSchema"):
            Schema.check_schema(self.tool[key])
            check(self.tool[key])

    def test_package_and_replay_both_directions(self):
        entry, prompt = package(FOLDER, {self.tool["name"]: dict(self.tool, effect="read")})
        self.assertEqual(prompt, FOLDER.name)
        self.assertEqual(entry["frontmatter"]["metadata"]["version"], VERSION)
        expected = self.case["output"]
        self.assertEqual(self.review(), expected)
        for key in ("clashes", "previous_issues"):
            self.args[key].reverse()
            for row in self.args[key]:
                row["a"], row["b"] = row["b"], row["a"]
        self.assertEqual(self.review(), expected)
        first, second = expected["draft_topics"]
        self.assertEqual((first["result_ids"], first["action"], first["issue_id"]),
                         (["C02", "C01"], "update", "BCF-17"))
        self.assertEqual((second["action"], second["navis_ids"], second["issue_id"]), ("create", [], None))
        self.assertEqual(first["ifc_guids"], sorted((self.hit["a"], self.hit["b"])))

    def test_duplicate_numeric_representations_are_order_independent(self):
        for whole, decimal in [(-8, -8.0), (0, -0.0), (25, 25.0), (-3, -3.0)]:
            with self.subTest(distance=whole):
                a = dict(self.hit, signed_distance_mm=whole)
                b = dict(self.hit, signed_distance_mm=decimal, a=a["b"], b=a["a"])
                first = self.review(clashes=[a, b])
                reverse = self.review(clashes=[b, a])
                self.assertEqual(first["summary"]["duplicates"], 1)
                self.assertEqual(json.dumps(first), json.dumps(reverse))
                self.assertIsInstance(b["signed_distance_mm"], float)
        exact = self.review(clashes=[dict(self.hit, signed_distance_mm=-3.000001)])
        self.assertEqual(exact["draft_topics"][0]["signed_distance_mm"], -3.000001)

    def test_boundaries_and_zero_clearance(self):
        for distance, gap, expected in [
                (-3.01, 50, "hard"), (-3, 50, "within_tolerance"), (-0.5, 50, "within_tolerance"),
                (0, 50, "clearance"), (49.999, 50, "clearance"), (50, 50, "within_tolerance"),
                (51, 50, "within_tolerance"), (0, 0, "within_tolerance")]:
            with self.subTest(distance=distance, gap=gap):
                result = self.review(clashes=[dict(self.hit, signed_distance_mm=distance)],
                                     previous_issues=[], clearance_mm=gap)
                self.assertEqual(result["summary"][expected], 1)
                self.assertEqual(len(result["draft_topics"]), int(expected != "within_tolerance"))

    def test_duplicate_priority_tie_break_and_group_total(self):
        def hit(code, d):
            return dict(self.hit, result_id=code, signed_distance_mm=d)

        hits = [hit("B", 1), hit("C", -2), hit("A", 1), hit("D", 3), hit("A", 1)]
        other = dict(self.args["clashes"][2], signed_distance_mm=-7,
                     storey=self.hit["storey"], system=self.hit["system"])
        result = self.review(clashes=[*hits, other], previous_issues=[])
        self.assertEqual(result["summary"]["duplicates"], 4)
        self.assertEqual(result["draft_topics"][0]["result_ids"], ["A", "B", "D", "C"])
        self.assertEqual(result["groups"], [dict(storey="T02", system="KC+DHKK", hard=1, clearance=1)])
        result = self.review(clashes=[*hits, hit("E", -4)], previous_issues=[])
        self.assertEqual(result["draft_topics"][0]["kind"], "hard")
        self.assertEqual(result["draft_topics"][0]["result_ids"][0], "E")

    def test_navisworks_ids_stay_native(self):
        hit = dict(self.hit, a=NAVIS_A.upper(), b=NAVIS_B)
        old = dict(self.old, a=NAVIS_B.upper(), b=NAVIS_A)
        result = self.review(origin="navisworks", clashes=[hit], previous_issues=[old])
        topic, = result["draft_topics"]
        self.assertEqual((topic["action"], topic["navis_ids"], topic["ifc_guids"]),
                         ("update", [NAVIS_A, NAVIS_B], []))
        self.assertIn(NAVIS_A, topic["description"])
        self.assertNotIn("IFC", topic["description"])

    def test_ifc_ids_are_case_sensitive(self):
        hit = dict(self.hit, b=self.hit["a"].lower())
        result = self.review(clashes=[hit], previous_issues=[self.old])
        self.assertEqual(result["draft_topics"][0]["ifc_guids"], [hit["a"], hit["b"]])
        self.assertEqual(result["summary"]["update"], 0)

    def test_incomplete_scope_keeps_all_eight_open(self):
        old = [dict(self.old, issue_id=f"I{i}", b=f"1{i:021d}") for i in range(8)]
        result = self.review(scope_complete=False, clashes=[], previous_issues=old)
        self.assertEqual(result["summary"]["not_checked"], 8)
        self.assertEqual(result["summary"]["close_candidate"], 0)
        self.assertTrue(all(r["reason"] == "incomplete_scope" for r in result["follow_up"]))
        self.assertEqual(result["draft_topics"], [])

    def test_scope_and_pair_evidence_gate_close_candidates(self):
        for change, action, reason in [
                (dict(scope="OTHER"), "not_checked", "different_scope"),
                (dict(rechecked=False), "not_checked", "not_rechecked"),
                ({}, "close_candidate", "not_reported")]:
            with self.subTest(change=change):
                result = self.review(clashes=[], previous_issues=[dict(self.old, **change)])
                self.assertEqual(result["follow_up"], [dict(issue_id="BCF-17", action=action, reason=reason)])
        changed = self.review(clashes=[self.hit], previous_issues=[dict(self.old, scope="OTHER")])
        self.assertEqual(changed["summary"]["create"], 1)
        self.assertEqual(changed["summary"]["not_checked"], 1)
        partial = self.review(scope_complete=False)
        self.assertEqual(partial["summary"]["update"], 1)
        self.assertEqual(partial["summary"]["close_candidate"], 0)

    def test_malformed_and_ambiguous_evidence(self):
        invalid = [None, [], {}, dict(self.args, command="x")]
        for field in self.args:
            invalid.append({k: v for k, v in self.args.items() if k != field})
        for changes in [
                dict(source="../demo"), dict(revision="D:\\x"), dict(scope=""), dict(origin=[]),
                dict(hard_tolerance_mm=-1), dict(clearance_mm=True), dict(scope_complete=1),
                dict(clashes=[self.hit] * 101), dict(previous_issues=[self.old] * 101),
                dict(clashes=[None]), dict(previous_issues={}), dict(origin="navisworks"),
                dict(previous_issues=[self.old, dict(self.old, issue_id="OTHER")]),
                dict(previous_issues=[self.old, dict(self.old, scope="OTHER")]),
                dict(previous_issues=[dict(self.old, rechecked="yes")]),
                dict(clashes=[self.hit, dict(self.hit, signed_distance_mm=-10)])]:
            invalid.append(dict(self.args, **changes))
        for changes in [
                dict(a=NAVIS_A), dict(b="0" * 22), dict(a="4" * 22), dict(b=self.hit["a"]),
                dict(a=None), dict(system="file:///bad"), dict(storey=" "), dict(result_id="X" * 65),
                dict(system="A\nB"), dict(extra=True)]:
            invalid.append(dict(self.args, clashes=[dict(self.hit, **changes)]))
        for d in (True, "12", None, float("inf"), float("-inf"), float("nan"), 10**500, -1_000_001):
            invalid.append(dict(self.args, clashes=[dict(self.hit, signed_distance_mm=d)]))
        for i, args in enumerate(invalid):
            with self.subTest(i=i), self.assertRaisesRegex(ValueError, "^[A-Z_]+$"):
                run(args)

    def test_maximum_batch_and_text_lengths(self):
        hits = [dict(self.hit, result_id=str(i).zfill(64), storey="T" * 48, system="S" * 48,
                     a=NAVIS_A, b=f"bb000002-0000-0000-0000-{i:012d}", signed_distance_mm=-1_000_000)
                for i in range(100)]
        result = self.review(source="S" * 64, revision="R" * 64, scope="X" * 64,
                             origin="navisworks", clashes=hits, previous_issues=[])
        self.assertEqual(result["groups"][0]["hard"], 100)
        self.assertEqual(result["summary"]["create"], 100)
