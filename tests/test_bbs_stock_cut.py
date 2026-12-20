"""Independent checks of the finite-lot cutting objective on tiny integer cases."""
from collections import Counter
from copy import deepcopy
from functools import cache
from itertools import combinations_with_replacement
import unittest
from unittest.mock import patch

from servers import bbs_cut
from servers.bbs_stock_cut import plan


def row(mark="A", cut=4, count=1, **fields):
    return dict(dict(mark=mark, cut_mm=cut, quantity=count, grade="CB400-V", diameter_mm="15.9"), **fields)


def lot(code="K", length=8, count=1, **fields):
    return dict(dict(lot_id=code, length_mm=length, quantity=count, grade="CB400-V",
                     diameter_mm="15.9", status="available"), **fields)


def score(result):
    return (sum(p["origin"] == "new" for p in result["patterns"]),
            sum(p["length_mm"] for p in result["patterns"]))


@cache
def exhaustive(sizes, lengths, stock, kerf=1):
    """Enumerate all subsets sharing the first piece, then remove that entire bar."""
    if not sizes:
        return 0, 0
    choices = []
    for mask in range(1, 1 << len(sizes), 2):
        rest = tuple(size for i, size in enumerate(sizes) if not mask & (1 << i))
        used = sum(sizes) - sum(rest)
        for j, length in enumerate(lengths + (stock,)):
            if used <= length or used - kerf == length:
                count, material = exhaustive(rest, lengths[:j] + lengths[j + 1:], stock, kerf)
                choices.append((count + int(j == len(lengths)), material + length))
    return min(choices)


class StockCut(unittest.TestCase):
    def balanced(self, rows, inventory, stock, kerf, result):
        self.assertEqual(result.keys(), {"patterns", "optimal"})
        expected = Counter((r["mark"], r["cut_mm"], r["grade"], r["diameter_mm"])
                           for r in rows for _ in range(r["quantity"]))
        remaining = Counter({(r["lot_id"], r["length_mm"], r["grade"], r["diameter_mm"]): r["quantity"]
                             for r in inventory if r["status"] == "available"})
        actual = Counter()
        for p in result["patterns"]:
            self.assertEqual(p.keys(), {"grade", "diameter_mm", "origin", "lot_id", "length_mm",
                                        "marks", "cuts_mm", "loss_mm", "offcut_mm"})
            if p["origin"] == "new":
                self.assertEqual((p["lot_id"], p["length_mm"]), ("", stock))
            else:
                self.assertEqual(p["origin"], "inventory")
                key = p["lot_id"], p["length_mm"], p["grade"], p["diameter_mm"]
                self.assertGreater(remaining[key], 0)
                remaining[key] -= 1
            self.assertTrue(p["marks"])
            n = len(p["marks"])
            exact = p["length_mm"] - sum(p["cuts_mm"]) == (n - 1) * kerf
            self.assertEqual(p["loss_mm"], kerf * (n - int(exact)))
            self.assertGreaterEqual(p["offcut_mm"], 0)
            self.assertEqual(sum(p["cuts_mm"]) + p["loss_mm"] + p["offcut_mm"], p["length_mm"])
            for mark, size in zip(p["marks"], p["cuts_mm"], strict=True):
                actual[mark, size, p["grade"], p["diameter_mm"]] += 1
        self.assertEqual(actual, expected)

    def test_exhaustive_small_instances(self):
        # 126 multisets x 15 pairs of lengths, plus sub-kerf gaps below.
        for sizes in combinations_with_replacement(range(2, 8), 4):
            rows = [row(str(i), size - 1) for i, size in enumerate(sizes)]
            for lengths in combinations_with_replacement((2, 4, 5, 7, 9), 2):
                inventory = [lot(str(i), length) for i, length in enumerate(lengths)]
                result = plan(rows, inventory, 7, 1)
                self.assertIs(result["optimal"], True, (sizes, lengths))
                self.assertEqual(score(result), exhaustive(sizes, lengths, 7), (sizes, lengths))
                self.balanced(rows, inventory, 7, 1, result)

    def test_multimillimetre_kerfs_against_exhaustive_subsets(self):
        for kerf in (2, 3):
            for cuts in combinations_with_replacement((1, 2, 3, 5, 8), 4):
                rows = [row(str(i), cut) for i, cut in enumerate(cuts)]
                for lengths in combinations_with_replacement((2, 4, 5, 7, 9), 2):
                    inventory = [lot(str(i), length) for i, length in enumerate(lengths)]
                    result = plan(rows, inventory, 8, kerf)
                    sizes = tuple(cut + kerf for cut in cuts)
                    self.assertIs(result["optimal"], True, (cuts, lengths))
                    self.assertEqual(score(result), exhaustive(sizes, lengths, 8, kerf), (cuts, lengths, kerf))
                    self.balanced(rows, inventory, 8, kerf, result)

    def test_new_count_before_total_length(self):
        for inventory, expected in (([lot(length=20)], (0, 20)),
                                    ([lot(length=3)], (1, 10)),
                                    ([lot("A", 5), lot("B", 6), lot("C", 9)], (0, 9))):
            rows = [row("X", 3), row("Y", 5)]
            result = plan(rows, inventory, 10, 0)
            self.assertEqual(score(result), expected)
            self.assertIs(result["optimal"], True)
            self.balanced(rows, inventory, 10, 0, result)

    def test_lots_grades_diameters_and_status(self):
        inventory = [lot("B", 5, 2), lot("A", 5), lot("C", 5, status="reserved"),
                     lot("D", 5, status="blocked"), lot("E", 4), lot("F", 5, diameter_mm="16")]
        rows = [row("R", 4, 4), row("S", 4, grade="CB500-V"), row("T", 4, diameter_mm="16")]
        original = deepcopy((rows, inventory))
        result = plan(rows, inventory, 7, 1)
        self.assertEqual((rows, inventory), original)
        self.assertEqual(result, plan(rows[::-1], inventory[::-1], 7, 1))
        self.assertEqual(score(result), (1, 31))
        self.assertIs(result["optimal"], True)
        self.balanced(rows, inventory, 7, 1, result)

    def test_budget_and_repacking(self):
        rows = [row("X", 2, 2), row("Y", 3), row("Z", 4), row("W", 10, grade="Z")]
        inventory = [lot("B", 3), lot("A", 8)]
        with patch("servers.bbs_stock_cut._MAX_STEPS", 3):
            fallback = plan(rows, inventory, 10, 0)
            self.assertIs(fallback["optimal"], False)
            self.assertEqual(score(fallback), (2, 31))
            self.assertEqual(fallback, plan(rows[::-1], inventory[::-1], 10, 0))
            self.balanced(rows, inventory, 10, 0, fallback)
        result = plan(rows, inventory, 10, 0)
        self.assertIs(result["optimal"], True)
        self.assertEqual(score(result), (1, 21))
        self.assertEqual(result, plan(rows[::-1], inventory[::-1], 10, 0))
        self.balanced(rows, inventory, 10, 0, result)

    def test_budget_stop_never_worse_than_original_new_bar_plan(self):
        # First fit opens four new bars. The original solver needs only three.
        rows = [row(str(i), size) for i, size in enumerate((1, 2, 2, 2, 3, 5, 6, 9))]
        inventory = [lot(length=1)]
        original = bbs_cut.review(rows, 10, 0)
        self.assertEqual(original["stock_count"], 3)
        with patch("servers.bbs_stock_cut._MAX_STEPS", 0):
            result = plan(rows, inventory, 10, 0)
        self.assertEqual(score(result), (original["stock_count"], 30))
        self.balanced(rows, inventory, 10, 0, result)

    def test_limits_and_bounds(self):
        rows = [row(str(i), 4, 4) for i in range(64)]
        inventory = [lot(str(i), 10, 4) for i in range(64)]
        with patch("servers.bbs_stock_cut._MAX_STEPS", 0):
            result = plan(rows, inventory, 10, 1)
            self.assertIs(result["optimal"], True)
            self.assertEqual(score(result), (0, 1280))
            self.balanced(rows, inventory, 10, 1, result)
        for invalid in (rows + [row()], [row(count=257)], [row(count=256), row("B")]):
            with self.assertRaises(ValueError):
                plan(invalid, [], 10, 0)
        for invalid in (inventory + [lot()], [lot(count=10**100)],
                        [lot(count=256, status="blocked"), lot("B")]):
            with self.assertRaises(ValueError):
                plan(rows, invalid, 10, 0)

    def test_invalid_lots_even_when_unavailable(self):
        for invalid in (None, {}, [None], [{}], [lot(extra=True)], [lot(), lot("k")],
                        [lot(status="Available")], [lot(status=[])], [lot("")], [lot(" A")],
                        [lot(grade="bad\n")], [lot(length=100001)], [lot(count=0, status="blocked")]):
            with self.assertRaises(ValueError):
                plan([row()], invalid, 10, 0)

    def test_invalid_numeric_types_and_ranges(self):
        for bad in (True, None, [], "1", 1.0, -1, 0):
            for bad_lot in (lot(length=bad), lot(count=bad)):
                with self.assertRaises(ValueError):
                    plan([row()], [bad_lot], 10, 0)
            for bad_row in (row(cut=bad), row(count=bad)):
                with self.assertRaises(ValueError):
                    plan([bad_row], [], 10, 0)
        for stock, kerf in ((True, 0), (10, False), (100001, 1), (10, 10), (10, -1), (3, 1), (1500, 1001)):
            with self.assertRaises(ValueError):
                plan([row()], [], stock, kerf)
        for bad in (1, "0", "05", "5.0", "1e2", "NaN", "0.0000001", "1001"):
            with self.assertRaises(ValueError):
                plan([row(diameter_mm=bad)], [], 10, 0)
            with self.assertRaises(ValueError):
                plan([row()], [lot(diameter_mm=bad)], 10, 0)

    def test_schedule_consistency(self):
        for invalid in ([], [row(), row("a")], [row(unit_mm="4.01")], [row(unit_mm="3.0000001")],
                        [row(grade="")], [row("A B")]):
            with self.assertRaises(ValueError):
                plan(invalid, [], 10, 0)
