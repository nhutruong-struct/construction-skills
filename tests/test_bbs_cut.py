"""Synthetic schedules only. All dimensions are in millimetres."""
from collections import Counter
from copy import deepcopy
from functools import cache
from itertools import combinations_with_replacement
import unittest
from unittest.mock import patch

from servers.bbs_cut import review


def row(mark="A", cut=4, quantity=1, grade="CB400-V", diameter="15.9", **fields):
    return dict(mark=mark, cut_mm=cut, quantity=quantity, grade=grade, diameter_mm=diameter, **fields)


def tricky(grade="A"):
    # With a kerf of 1 the effective sizes are 6, 5, 3, 2, 2, 2.
    return [row(grade + str(i), cut, count, grade)
            for i, (cut, count) in enumerate(((5, 1), (4, 1), (2, 1), (1, 3)))]


class BbsCut(unittest.TestCase):
    def assert_balanced(self, rows, result):
        expected = Counter((r["grade"], r["diameter_mm"], r["mark"], r["cut_mm"])
                           for r in rows for _ in range(r["quantity"]))
        actual = Counter()
        self.assertEqual(result["stock_count"], len(result["patterns"]))
        for p in result["patterns"]:
            self.assertTrue(p["marks"])
            for mark, cut in zip(p["marks"], p["cuts_mm"], strict=True):
                actual[p["grade"], p["diameter_mm"], mark, cut] += 1
            n = len(p["marks"])
            exact = result["stock_mm"] - sum(p["cuts_mm"]) == (n - 1) * result["kerf_mm"]
            self.assertEqual(p["loss_mm"], (n - int(exact)) * result["kerf_mm"])
            self.assertGreaterEqual(p["offcut_mm"], 0)
            self.assertEqual(sum(p["cuts_mm"]) + p["loss_mm"] + p["offcut_mm"], result["stock_mm"])
        self.assertEqual(actual, expected)
        for key in ("loss_mm", "offcut_mm"):
            self.assertEqual(result[key], sum(p[key] for p in result["patterns"]))
        self.assertEqual(result["stock_mm"] * result["stock_count"],
                         sum(r["quantity"] * r["cut_mm"] for r in rows)
                         + result["loss_mm"] + result["offcut_mm"])

    def test_empty(self):
        self.assertEqual(review([], 10, 0), dict(stock_mm=10, kerf_mm=0, patterns=[],
                         stock_count=0, loss_mm=0, offcut_mm=0, optimal=True))

    def test_per_piece_ceil_and_last_kerf(self):
        rows = [row("B", 4, 2, unit_mm="3.01", length_mm="6.02", hooks=2), row("A", 5, unit_mm="5")]
        self.assertEqual(review(rows, 11, 1), dict(
            stock_mm=11, kerf_mm=1, stock_count=2, loss_mm=3, offcut_mm=6, optimal=True,
            patterns=[dict(grade="CB400-V", diameter_mm="15.9", marks=["A", "B"], cuts_mm=[5, 4],
                           loss_mm=2, offcut_mm=0),
                      dict(grade="CB400-V", diameter_mm="15.9", marks=["B"], cuts_mm=[4],
                           loss_mm=1, offcut_mm=6)]))

    def test_single_piece_including_kerf_must_fit(self):
        for cut, kerf in ((10, 0), (10, 1), (1, 9)):
            self.assertEqual(review([row(cut=cut)], 10, kerf)["offcut_mm"], 0)
            with self.assertRaisesRegex(ValueError, "TOO_LONG"):
                review([row(cut=cut + 1)], 10, kerf)

    def test_exact_end_saves_one_cut_but_a_short_gap_still_requires_a_full_kerf(self):
        for lengths, count, loss in (((11700,), 1, 0), ((5850, 5845), 1, 5),
                                     ((5850, 5844), 2, 10), ((5850, 5840), 1, 10)):
            rows = [row(str(i), size) for i, size in enumerate(lengths)]
            result = review(rows, 11700, 5)
            self.assertEqual((result["stock_count"], result["loss_mm"]), (count, loss))
            self.assert_balanced(rows, result)

    def test_no_mixing_or_splitting_and_stable_order(self):
        rows = [row("D", 2, grade="G1", diameter="8", host_mark="X"),
                row("B", 2, grade="G1", diameter="8", host_mark="Y"),
                row("A", 2, grade="G2", diameter="8"),
                row("C", 2, grade="G1", diameter="8.1")]
        original = deepcopy(rows)
        result = review(rows, 10, 0)
        self.assertEqual(rows, original)
        self.assertEqual(result, review(rows[::-1], 10, 0))
        self.assertEqual(result["stock_count"], 3)
        self.assertIs(result["optimal"], True)
        self.assert_balanced(rows, result)

    def test_exact_search_improves_first_fit(self):
        rows = tricky()
        result = review(rows, 9, 1)
        self.assertEqual(result["stock_count"], 2)
        self.assertIs(result["optimal"], True)
        self.assert_balanced(rows, result)
        self.assertEqual(result, review(rows[::-1], 9, 1))

    def test_exact_search_proves_lower_bound_unattainable(self):
        rows = [row(str(i), cut) for i, cut in enumerate((8, 7, 4, 1))]
        result = review(rows, 10, 0)
        self.assertEqual(result["stock_count"], 3)
        self.assertIs(result["optimal"], True)
        self.assert_balanced(rows, result)

    def test_exhausted_budget_retains_feasible_result_across_groups(self):
        rows = tricky() + [row("Z", 9, grade="Z")]
        with patch("servers.bbs_cut._MAX_STEPS", 3):
            result = review(rows, 9, 1)
        self.assertIs(result["optimal"], False)
        self.assertEqual(result["stock_count"], 4)
        self.assert_balanced(rows, result)

    def test_prefix_bound_proves_count_without_search(self):
        # Only two pieces fit per stock despite the smaller total-length bound.
        rows = [row(cut=4, quantity=256)]
        with patch("servers.bbs_cut._MAX_STEPS", 0):
            result = review(rows, 10, 0)
        self.assertEqual(result["stock_count"], 128)
        self.assertIs(result["optimal"], True)
        self.assert_balanced(rows, result)

    def test_full_batch_with_many_alternatives(self):
        # 42 copies of (6+2+2, 5+3+2), plus four full lengths, attain the bound of 88.
        rows = [row(str(size), size, count)
                for size, count in ((6, 42), (5, 42), (3, 42), (2, 126), (10, 4))]
        result = review(rows, 10, 0)
        self.assert_balanced(rows, result)
        self.assertEqual(result["stock_count"], 88)
        self.assertIs(result["optimal"], True)
        self.assertEqual(result, review(rows[::-1], 10, 0))

    def test_small_instances_against_exhaustive_subsets(self):
        @cache
        def minimum(sizes):
            if sum(sizes) <= 10:
                return int(bool(sizes))
            # Enumerate the contents of one stock containing the first piece.
            tail = sizes[1:]
            remaining = [tuple(s for j, s in enumerate(tail) if mask & (1 << j))
                         for mask in range(1 << len(tail))]
            return 1 + min(minimum(rest) for rest in remaining if sum(sizes) - sum(rest) <= 10)

        for sizes in combinations_with_replacement(range(2, 9), 6):
            rows = [row(str(i), size) for i, size in enumerate(sizes)]
            result = review(rows, 10, 0)
            self.assertIs(result["optimal"], True, sizes)
            self.assertEqual(result["stock_count"], minimum(sizes), sizes)
            self.assert_balanced(rows, result)

    def test_batch_limits_before_expansion(self):
        rows = [row(str(i), 1, 4) for i in range(64)]
        self.assert_balanced(rows, review(rows, 10, 1))
        for invalid in (rows + [row()], [row(str(i)) for i in range(65)],
                        [row(quantity=256), row("B")], [row(quantity=10**100)]):
            with self.assertRaises(ValueError):
                review(invalid, 10, 0)

    def test_invalid_dimensions_and_counts(self):
        for bad in (True, False, -1, "1", 1.0, None, []):
            with self.subTest(value=bad):
                with self.assertRaises(ValueError):
                    review([row()], 10, bad)
                with self.assertRaises(ValueError):
                    review([row()], bad, 0)
                for invalid in (row(cut=bad), row(quantity=bad)):
                    with self.assertRaises(ValueError):
                        review([invalid], 10, 0)
        for stock, kerf in ((0, 0), (10, 10), (10, 11)):
            with self.assertRaises(ValueError):
                review([], stock, kerf)
        for invalid in (row(cut=0), row(quantity=0)):
            with self.assertRaises(ValueError):
                review([invalid], 10, 0)

    def test_invalid_rows_codes_and_duplicate_marks(self):
        for invalid in (None, {}, [None], [{}], [row(), row()], [row(), row("a")],
                        [row(mark=[])], [row(mark="Đ")], [row(grade="")], [row(grade="A\n")]):
            with self.assertRaises(ValueError):
                review(invalid, 10, 0)
        for field in row():
            invalid = row()
            del invalid[field]
            with self.assertRaises(ValueError):
                review([invalid], 10, 0)

    def test_invalid_decimal_and_inconsistent_cut(self):
        for invalid in (None, 4, True, "0", "04", "-4", "4.0", "4e0", "٤", "NaN", "4\n"):
            for bad in (row(diameter=invalid), row(unit_mm=invalid)):
                with self.assertRaises(ValueError):
                    review([bad], 10, 0)
        for unit in ("3", "4.0000000000000000001"):
            with self.assertRaisesRegex(ValueError, "MISMATCH"):
                review([row(unit_mm=unit)], 10, 0)
