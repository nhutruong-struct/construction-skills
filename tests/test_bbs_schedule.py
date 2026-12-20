"""Synthetic bar schedules, independent of any live model."""
from copy import deepcopy
from decimal import ROUND_DOWN, localcontext
import json
import unittest

from servers.bbs_schedule import review


def line(i=1, **fields):
    row = dict(mark=f"B{i}", element_id=str(100 + i), host_id="10", host_mark="C01",
               level="L1", role="main", grade="CB400-V", shape="00", diameter_mm="16",
               quantity=1, unit_mm="1000", bends=0, hooks=0, profile="L1000")
    return dict(row, **fields)


class BbsSchedule(unittest.TestCase):
    def test_developed_length_once_and_ceil_per_piece(self):
        lines = [line(role="stirrup", shape="M_T1", diameter_mm="15.9", quantity=3,
                      unit_mm="1000.01", bends=4, hooks=2, profile="L-A-L-A-L-A-L-A-L")]
        original = deepcopy(lines)
        result = review(lines, [])
        self.assertEqual(result, dict(
            rows=[dict(lines[0], length_mm="3000.03", mass_kg="4.676", cut_mm=1001)],
            groups=[dict(level="L1", host_mark="C01", grade="CB400-V", diameter_mm="15.9",
                         shape="M_T1", pieces=3, length_mm="3000.03", mass_kg="4.676")],
            pieces=3, total_length_mm="3000.03", total_mass_kg="4.676", changes=[]))
        self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
        self.assertEqual(lines, original)

    def test_round_once_per_mark_then_sum_groups_and_total(self):
        lines = [line(2, quantity=2), line(1, quantity=2, role="distribution")]
        result = review(lines, [])
        self.assertEqual(result["rows"], [dict(r, length_mm="2000", mass_kg="3.157", cut_mm=1000)
                                          for r in lines])
        # Rounding each piece gives 6.312, rounding the whole group gives 6.313.
        self.assertEqual(result["groups"], [dict(level="L1", host_mark="C01", grade="CB400-V",
                                                  diameter_mm="16", shape="00", pieces=4,
                                                  length_mm="4000", mass_kg="6.314")])
        self.assertEqual(result["total_mass_kg"], "6.314")

    def test_keep_decimal_precision_at_rounding_boundary_and_in_deltas(self):
        before = line(unit_mm="1000.1038123827897592")
        after = line(unit_mm="1000.1038123827897593")
        with localcontext(prec=2, rounding=ROUND_DOWN):
            old = review([before], [])["rows"]
            result = review([after], old)
        self.assertEqual(old[0]["mass_kg"], "1.578")
        self.assertEqual(result["total_mass_kg"], "1.579")
        self.assertEqual(result["changes"], [dict(mark="B1", change="changed", delta_pieces=0,
                                                  delta_mm="0.0000000000000001", delta_kg="0.001")])

    def test_separate_each_group_dimension(self):
        lines = [line(), line(2, host_id="20", level="L2"), line(3, host_id="30", host_mark="C02"),
                 line(4, grade="CB300-V"), line(5, diameter_mm="8"), line(6, shape="01")]
        result = review(lines, [])
        keys = ("level", "host_mark", "grade", "diameter_mm", "shape")
        self.assertCountEqual(result["groups"], [
            dict({k: row[k] for k in keys}, pieces=1, length_mm="1000",
                 mass_kg="0.395" if row["diameter_mm"] == "8" else "1.578") for row in lines])
        self.assertEqual((result["pieces"], result["total_length_mm"], result["total_mass_kg"]),
                         (6, "6000", "8.285"))

    def test_signed_changes_by_mark_ignore_internal_ids_and_input_order(self):
        baseline = review([line(3, diameter_mm="8"), line(1, quantity=2), line(4)], [])["rows"]
        original = deepcopy(baseline)
        lines = [line(4, element_id="300", host_id="9"), line(2, diameter_mm="8", unit_mm="500"),
                 line(1)]
        result = review(lines, baseline)
        self.assertEqual(result["changes"], [
            dict(mark="B1", change="changed", delta_pieces=-1, delta_mm="-1000", delta_kg="-1.579"),
            dict(mark="B2", change="added", delta_pieces=1, delta_mm="500", delta_kg="0.197"),
            dict(mark="B3", change="removed", delta_pieces=-1, delta_mm="-1000", delta_kg="-0.395"),
            dict(mark="B4", change="unchanged", delta_pieces=0, delta_mm="0", delta_kg="0"),
        ])
        self.assertEqual(baseline, original)

    def test_equal_quantities_can_hide_detail_changes(self):
        baseline = review([line()], [])["rows"]
        for key, value in dict(shape="01", grade="CB300-V", profile="L-A-L", host_mark="C02",
                               role="distribution", level="L2", bends=1, hooks=1,
                               diameter_mm="16.00001").items():
            with self.subTest(key=key):
                result = review([line(**{key: value})], baseline)
                self.assertEqual(result["changes"], [dict(mark="B1", change="changed",
                                                          delta_pieces=0, delta_mm="0", delta_kg="0")])

    def test_recompute_even_removed_baseline_rows(self):
        old = review([line(unit_mm="1")], [])["rows"][0]
        for override in (dict(length_mm="1.0"), dict(length_mm="2"), dict(mass_kg="0.001"),
                         dict(cut_mm=2), dict(cut_mm=True), dict(cut_mm=1.0), dict(quantity=2)):
            with self.subTest(override=override), self.assertRaisesRegex(ValueError, "BASELINE"):
                review([line(2)], [dict(old, **override)])

    def test_exact_fields_and_list_types(self):
        full = review([line()], [])["rows"][0]
        for invalid in (None, {}, (), [None], [{}], [line(extra=1)]):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                review(invalid, [])
            with self.subTest(old=invalid), self.assertRaises(ValueError):
                review([line()], invalid)
        with self.assertRaises(ValueError):
            review([full], [])
        with self.assertRaises(ValueError):
            review([line()], [line()])

    def test_limits_per_revision(self):
        lines = [line(i, quantity=4) for i in range(1, 65)]
        old = review(lines, [])["rows"]
        self.assertEqual(review(lines, old)["pieces"], 256)
        self.assertEqual(review([line(quantity=256)], [])["pieces"], 256)
        for invalid in ([], [line(i) for i in range(65)], [line(quantity=256), line(2)]):
            with self.assertRaises(ValueError):
                review(invalid, [])
        with self.assertRaises(ValueError):
            review([line()], old + [dict(old[0], element_id="200", mark="X")])
        with self.assertRaises(ValueError):
            review([line()], review([line(quantity=256)], [])["rows"] + old[1:2])

    def test_no_duplicate_or_ambiguous_mark_or_element(self):
        for other in (line(2, mark="B1"), line(2, mark="b1"), line(2, element_id="101"),
                      line(2, host_id="101"), line(2, element_id="10")):
            with self.subTest(other=other), self.assertRaisesRegex(ValueError, "DUPLICATE"):
                review([line(), other], [])
        old = review([line()], [])["rows"]
        with self.assertRaisesRegex(ValueError, "DUPLICATE"):
            review([line()], old + old)
        with self.assertRaisesRegex(ValueError, "AMBIGUOUS"):
            review([line(mark="b1")], old)

    def test_host_id_must_agree_with_mark_and_level_in_each_revision(self):
        for field in ("host_mark", "level"):
            other = line(2, **{field: "X"})
            with self.assertRaisesRegex(ValueError, "HOST_MISMATCH"):
                review([line(), other], [])
            old = review([line()], [])["rows"] + review([other], [])["rows"]
            with self.assertRaisesRegex(ValueError, "HOST_MISMATCH"):
                review([line()], old)

    def test_canonical_positive_dimensions(self):
        for field in ("diameter_mm", "unit_mm"):
            for bad in (None, 1.0, True, 1, "0", "-1", "01", "1.0", ".5", "1.", "1e3",
                        "NaN", "Infinity", "１", "1\n", "1" * 65):
                with self.subTest(field=field, bad=bad), self.assertRaisesRegex(ValueError, "DIMENSION"):
                    review([line(**{field: bad})], [])

    def test_positive_ascii_ids(self):
        for field in ("element_id", "host_id"):
            for bad in (None, [], 2, True, "-1", "0", "01", "١", "1\n", str(2**63)):
                with self.subTest(field=field, bad=bad), self.assertRaisesRegex(ValueError, "INVALID_ID"):
                    review([line(**{field: bad})], [])

    def test_integer_counts_and_text_fields(self):
        for field in ("quantity", "bends", "hooks"):
            for bad in (False, -1, 1.0, "2", None):
                with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                    review([line(**{field: bad})], [])
        for invalid in (dict(quantity=0), dict(mark=""), dict(mark=" R"), dict(role="unknown"),
                        dict(grade="Thép"), dict(shape=1), dict(profile=[]), dict(level="L1\n")):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                review([line(**invalid)], [])
