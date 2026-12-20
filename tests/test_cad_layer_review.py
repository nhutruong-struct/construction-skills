"""Layer review against synthetic snapshots and project rules."""
from copy import deepcopy
import unittest

from servers.cad_layer_review import review


def layer(name="A-TRỤC", color_index=3, is_locked=False, is_frozen=False, is_off=False):
    return dict(name=name, color_index=color_index, is_locked=is_locked,
                is_frozen=is_frozen, is_off=is_off)


class CadLayerReview(unittest.TestCase):
    def test_matching_layers_ignore_case_order_and_bridge_metadata(self):
        layers = [layer("0", 255, True, True, True), dict(layer("a-trục", 1), is_current=True)]
        rules = [layer("A-TRỤC", 1), layer("0", 255, True, True, True)]
        self.assertEqual(review(layers, rules), [])
        self.assertEqual(review([], []), [])

    def test_each_difference_reports_actual_and_expected_without_mutation(self):
        layers = [layer("a-trục", 7, True, False, True)]
        rules = [layer(is_frozen=True)]
        original = deepcopy((layers, rules))
        rows = review(layers, rules)
        self.assertEqual(review(layers, rules), rows)
        self.assertEqual((layers, rules), original)
        self.assertCountEqual([row["rule"] for row in rows],
                              ["LAYER_ACI", "LAYER_LOCKED", "LAYER_FROZEN", "LAYER_OFF"])
        for row in rows:
            self.assertEqual(set(row), {"subject", "rule", "outcome", "detail"})
            self.assertTrue(all(isinstance(v, str) and v for v in row.values()))
            self.assertEqual((row["subject"], row["outcome"]), ("a-trục", "warning"))
        details = {row["rule"]: row["detail"] for row in rows}
        self.assertIn("7, yêu cầu 3", details["LAYER_ACI"])
        self.assertIn("khóa, yêu cầu không khóa", details["LAYER_LOCKED"])
        self.assertIn("không đóng băng, yêu cầu đóng băng", details["LAYER_FROZEN"])
        self.assertIn("tắt, yêu cầu bật", details["LAYER_OFF"])

    def test_missing_and_unlisted_are_distinct(self):
        rows = review([layer("0")], [layer("A-TƯỜNG")])
        self.assertCountEqual([(r["subject"], r["rule"], r["outcome"]) for r in rows],
                              [("A-TƯỜNG", "LAYER_MISSING", "warning"),
                               ("0", "LAYER_UNLISTED", "info")])
        self.assertEqual(review([], [layer()])[0]["rule"], "LAYER_MISSING")
        self.assertEqual(review([layer()], [])[0]["outcome"], "info")

    def test_duplicate_names_on_either_side_do_not_pick_a_winner(self):
        layers = [layer("A", 1), layer("a", 2), layer("B"), layer("C", is_off=True)]
        rules = [layer("A"), layer("b", 1), layer("B", 2), layer("C")]
        rows = review(layers, rules)
        self.assertCountEqual([(r["subject"], r["rule"]) for r in rows],
                              [("A", "LAYER_DUPLICATE"), ("b", "LAYER_DUPLICATE_RULE"),
                               ("C", "LAYER_OFF")])
        self.assertTrue(all(row["outcome"] == "warning" for row in rows))

    def test_bad_container_or_incomplete_record(self):
        for value in (None, {}, "layers", (layer(),), [None], ["A"], [{"name": "A"}]):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "^BAD_LAYERS?$"):
                    review(value, [])
                with self.assertRaisesRegex(ValueError, "^BAD_RULES?$"):
                    review([], value)
        with self.assertRaisesRegex(ValueError, "^BAD_RULE$"):
            review([], [dict(layer(), lineweight=1)])

    def test_invalid_values_on_either_side_are_never_coerced(self):
        cases = [
            ("name", ("", "   ", None, 0, "A\nB", "A" * 513), "BAD_LAYER_NAME"),
            ("color_index", (0, 256, 1.0, "3", True, None), "BAD_ACI"),
            ("is_locked", (1, "true"), "BAD_LAYER_STATE"),
            ("is_frozen", (0, None), "BAD_LAYER_STATE"),
            ("is_off", ("false", []), "BAD_LAYER_STATE"),
        ]
        for field, values, code in cases:
            for value in values:
                with self.subTest(field=field, value=value):
                    bad = {**layer(), field: value}
                    with self.assertRaisesRegex(ValueError, f"^{code}$"):
                        review([layer(), bad], [])
                    with self.assertRaisesRegex(ValueError, f"^{code}$"):
                        review([], [layer(), bad])
