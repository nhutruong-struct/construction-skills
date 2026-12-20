"""Synthetic Revit references for a single BBS revision."""
from copy import deepcopy
from itertools import permutations
import unittest

from servers.bbs_source import verify


def bar(i=1, **fields):
    record = dict(mark=f"B-{i}", element_id=str(100 + i), type_id="10", shape_id="20",
                  shape="M_00", host_id="30", host_mark="C.01", level="40",
                  grade="CB400-V", diameter_mm="15.9", quantity=1, hook_ids=[None, None])
    return dict(record, **fields)


class BbsSource(unittest.TestCase):
    def test_shared_type_with_different_shapes_and_optional_hooks(self):
        bars = [bar(segments=[{"extra": True}]),
                bar(2, shape_id="21", shape="M_01", hook_ids=["50", "50"]),
                bar(3, hook_ids=[None, "50"]),
                bar(4, hook_ids=["50", None], host_id="31", host_mark="C.02"),
                bar(5, type_id="11", grade="CB300-V", diameter_mm="8", hook_ids=["50", "51"])]
        original = deepcopy(bars)
        self.assertIs(verify(bars), True)
        self.assertEqual(bars, original)

    def test_list_and_mark_count_limits(self):
        bars = [bar(i, quantity=4) for i in range(64)]
        self.assertIs(verify(bars), True)
        for value in (None, {}, [], (bar(),), [None], [[]], [bar(i) for i in range(65)]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                verify(value)

    def test_each_source_field_required(self):
        for field in bar():
            record = bar()
            del record[field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify([record])

    def test_piece_limits_per_mark_and_overall(self):
        self.assertIs(verify([bar(quantity=256)]), True)
        for quantity in (None, True, False, "1", 1.0, [], -1, 0, 257):
            with self.subTest(quantity=quantity), self.assertRaisesRegex(ValueError, "QUANTITY"):
                verify([bar(quantity=quantity)])
        with self.assertRaisesRegex(ValueError, "QUANTITY"):
            verify([bar(quantity=128), bar(2, quantity=129)])

    def test_each_id_is_a_canonical_positive_signed_int64_string(self):
        def sample(field, value):
            return [bar(**{field: [None, value] if field == "hook_ids" else value})]

        maximum = str(2**63 - 1)
        for field in ("element_id", "type_id", "shape_id", "host_id", "level", "hook_ids"):
            self.assertIs(verify(sample(field, "1")), True)
            self.assertIs(verify(sample(field, maximum)), True)
            for value in ("", "0", "01", " 1", "1\n", "-1", "+1", "1.0", "1e2", "1２",
                          str(2**63), "1" * 5000, 1, True, [], {}):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    verify(sample(field, value))

    def test_hook_slots_are_an_ordered_pair(self):
        for value in (None, [], [None], [None] * 3, "12", (None, None), [0, None], [None, "0"]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                verify([bar(hook_ids=value)])

    def test_all_pairs_of_id_kinds_are_disjoint_even_across_bars(self):
        fields = ("element_id", "type_id", "shape_id", "host_id", "level", "hook_ids")
        for left, right in permutations(fields, 2):
            first = bar(hook_ids=["50", None])
            second = bar(2, type_id="11", shape_id="21", host_id="31", host_mark="C.02",
                         level="41", hook_ids=[None, "51"])
            shared = "50" if left == "hook_ids" else first[left]
            second[right] = [None, shared] if right == "hook_ids" else shared
            with self.subTest(left=left, right=right):
                with self.assertRaisesRegex(ValueError, "ID_KIND_MISMATCH"):
                    verify([first, second])
        with self.assertRaises(ValueError):
            verify([bar(hook_ids=["101", None])])

    def test_bar_ids_and_case_insensitive_marks_are_unique(self):
        for change in (dict(mark="B-1"), dict(mark="b-1"), dict(element_id="101")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify([bar(), bar(2, **change)])

    def test_type_requires_consistent_grade_and_diameter(self):
        for change in (dict(grade="CB300-V"), dict(diameter_mm="16")):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "TYPE_MISMATCH"):
                verify([bar(), bar(2, **change)])

    def test_shared_shape_keeps_its_code_even_for_different_types(self):
        with self.assertRaisesRegex(ValueError, "SHAPE_MISMATCH"):
            verify([bar(), bar(2, type_id="11", shape="M_01")])

    def test_host_id_and_mark_must_agree_in_both_directions(self):
        for change in (dict(host_mark="C.02"), dict(level="41"), dict(host_id="31"),
                       dict(host_id="31", host_mark="c.01", level="41")):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "HOST"):
                verify([bar(), bar(2, **change)])

    def test_ascii_codes(self):
        for field in ("mark", "host_mark", "shape", "grade"):
            for value in ("", " C1", "C1\n", "CỘT", "../X", 1, []):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    verify([bar(**{field: value})])

    def test_positive_canonical_diameter(self):
        self.assertIs(verify([bar(diameter_mm="0.01")]), True)
        for value in ("", "0", "-1", "+1", "08", ".1", "1.", "1.0", "1e2", "NaN", 16, []):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "DIAMETER"):
                verify([bar(diameter_mm=value)])
