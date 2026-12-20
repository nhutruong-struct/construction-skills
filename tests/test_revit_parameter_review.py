"""Synthetic snapshots only. No Revit session or Hub project is needed."""
from copy import deepcopy
import unittest

from servers.revit_parameter_review import review


def wall(element_id, *marks):
    return {"element_id": element_id, "category": "Walls",
            "parameters": [{"name": "Mark", "value": value} for value in marks]}


class ParameterReview(unittest.TestCase):
    def setUp(self):
        self.rule = {"category": "Walls", "name": "Mark", "allowed_values": ["A1", "A2"]}

    def test_exact_match_and_presence_only(self):
        elements = [wall("1", "A1"), wall("2", "A2"), dict(wall("3"), category="Doors")]
        for element in elements[:2]:
            element["parameters"].append({"name": "Ghi chú", "value": "0"})
        rules = [self.rule, {"category": "Walls", "name": "Ghi chú", "allowed_values": []}]
        before = deepcopy((elements, rules))
        self.assertEqual(review(elements, rules), [])
        self.assertEqual((elements, rules), before)

    def test_missing_blank_and_outside_list(self):
        elements = [wall("1"), wall("2", ""), wall("3", " \t"), wall("4", "a1"), wall("5", "A1 ")]
        rows = review(elements, [self.rule])
        self.assertEqual([(r["subject"], r["rule"]) for r in rows], [
            ("1", "parameter_missing"), ("2", "parameter_blank"), ("3", "parameter_blank"),
            ("4", "parameter_not_allowed"), ("5", "parameter_not_allowed")])
        for row in rows:
            self.assertEqual(set(row), {"subject", "rule", "outcome", "detail"})
            self.assertTrue(all(isinstance(v, str) and v for v in row.values()))
            self.assertEqual(row["outcome"], "warning")
            self.assertIn("Mark", row["detail"])
        self.assertIn("a1", rows[3]["detail"])
        presence = dict(self.rule, allowed_values=[])
        self.assertEqual(review(elements, [presence]), rows[:3])

    def test_ambiguous_names_even_if_values_agree(self):
        rows = review([wall("1", "A1", "X"), wall("2", "", ""), wall("3", "A1", "A1")], [self.rule])
        self.assertEqual([r["rule"] for r in rows], ["parameter_ambiguous"] * 3)
        self.assertEqual([r["outcome"] for r in rows], ["warning"] * 3)

    def test_same_name_has_independent_rules_per_category(self):
        elements = [wall("1", "B1"), dict(wall("2", "B1"), category="Doors")]
        rules = [self.rule, dict(self.rule, category="Doors", allowed_values=["B1"])]
        rows = review(elements, rules)
        self.assertEqual([(r["subject"], r["rule"]) for r in rows], [("1", "parameter_not_allowed")])

    def test_duplicate_id_skips_every_copy(self):
        elements = [wall("1"), wall("2", ""), wall("1", "X"), dict(wall("1", "A2"), category="Doors")]
        rows = review(elements, [self.rule])
        self.assertEqual([(r["subject"], r["rule"], r["outcome"]) for r in rows],
                         [("1", "duplicate_element", "warning"), ("2", "parameter_blank", "warning")])

    def test_no_matching_category_is_a_scope_limit(self):
        rules = [self.rule, dict(self.rule, name="Code"), dict(self.rule, category="Doors")]
        for elements, missing in [([], ["Walls", "Doors"]), ([wall("1", "A1")], ["Doors"])]:
            with self.subTest(elements=elements):
                rows = review(elements, rules)
                self.assertEqual([r["subject"] for r in rows if r["outcome"] == "info"], missing)
                self.assertTrue(all("phạm vi" in r["detail"] for r in rows if r["outcome"] == "info"))
                self.assertEqual([r["subject"] for r in rows if r["outcome"] == "warning"],
                                 ["1"] if elements else [])

    def test_invalid_elements_and_parameters(self):
        element = wall("1")
        for bad in (None, {}, [False], [{}], [dict(element, element_id=1)], [dict(element, category=" ")],
                    [dict(element, parameters={})], [wall("1", None)], [wall("1", 0)], [wall("1", False)],
                    [element, dict(element, category="Doors", parameters=[{"name": "Mark"}])],
                    [dict(element, parameters=[{"name": [], "value": "A1"}])]):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "^INVALID_[A-Z_]+$"):
                review(bad, [self.rule])

    def test_invalid_project_rules(self):
        for bad in (None, {}, [], [None], [{"category": "Walls", "name": "Mark"}],
                    [dict(self.rule, name="")], [dict(self.rule, category=5)],
                    [dict(self.rule, allowed_values="A1")], [dict(self.rule, allowed_values=[{}])],
                    [dict(self.rule, allowed_values=[" "])]):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "^INVALID_[A-Z_]+$"):
                review([], bad)
        with self.assertRaisesRegex(ValueError, "^DUPLICATE_RULE$"):
            review([], [self.rule, dict(self.rule, allowed_values=[])])

    def test_report_limits(self):
        row, = review([wall("1", "X" * 600)], [self.rule])
        self.assertEqual(len(row["detail"]), 512)
        self.assertTrue(row["detail"].endswith("…"))
        with self.assertRaisesRegex(ValueError, "^REPORT_TOO_LARGE_SPLIT_SCOPE$"):
            review([wall(str(i)) for i in range(201)], [dict(self.rule, name=str(i)) for i in range(100)])
