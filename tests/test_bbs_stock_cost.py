"""Synthetic stock tariffs and whole-piece cutting charges, in VND."""
from copy import deepcopy
import unittest

from servers.bbs_stock_cost import price


STOCK_MM = 11_700


def pattern(diameter="12", *, grade="CB400-V", lot_id="", pieces=1):
    length = 3_000 if lot_id else STOCK_MM
    return dict(grade=grade, diameter_mm=diameter, origin="inventory" if lot_id else "new",
                lot_id=lot_id, length_mm=length, marks=["T01"] * pieces, cuts_mm=[500] * pieces,
                loss_mm=3 * pieces, offcut_mm=length - 503 * pieces)


def rate(diameter="12", **overrides):
    fields = dict(grade="CB400-V", diameter_mm=diameter, stock_mm=STOCK_MM, bar_vnd=120_000)
    fields.update(overrides)
    return fields


class BbsStockCost(unittest.TestCase):
    def test_charge_whole_new_bars_and_every_piece(self):
        patterns = [pattern(lot_id="L01", pieces=2), pattern(), pattern(pieces=3)]
        self.assertEqual(price(patterns, [rate()], STOCK_MM, 700), dict(
            complete=True, purchase_vnd=240_000, cutting_vnd=4_200, total_vnd=244_200,
            by_size=[dict(grade="CB400-V", diameter_mm="12", new_count=2, inventory_count=1,
                          pieces=6, bar_vnd=120_000, purchase_vnd=240_000, cutting_vnd=4_200,
                          total_vnd=244_200)]))

    def test_inventory_only_with_and_without_a_new_bar_quote(self):
        for rates, bar_vnd in (([], None), ([rate()], 120_000)):
            with self.subTest(rates=rates):
                self.assertEqual(price([pattern(lot_id="L01", pieces=2)], rates, STOCK_MM, 500), dict(
                    complete=True, purchase_vnd=0, cutting_vnd=1_000, total_vnd=1_000,
                    by_size=[dict(grade="CB400-V", diameter_mm="12", new_count=0, inventory_count=1,
                                  pieces=2, bar_vnd=bar_vnd, purchase_vnd=0, cutting_vnd=1_000,
                                  total_vnd=1_000)]))

    def test_missing_purchase_price_retains_cutting_and_known_groups(self):
        patterns = [pattern("8"), pattern("12", lot_id="L01"), pattern("15.9", pieces=2)]
        result = price(patterns, [rate("8")], STOCK_MM, 700)
        self.assertIs(result["complete"], False)
        self.assertIsNone(result["purchase_vnd"])
        self.assertIsNone(result["total_vnd"])
        self.assertEqual(result["cutting_vnd"], 2_800)
        self.assertEqual([row["purchase_vnd"] for row in result["by_size"]], [120_000, 0, None])
        self.assertEqual([row["total_vnd"] for row in result["by_size"]], [120_700, 700, None])

    def test_quotes_match_grade_and_decimal_diameter_and_sort_deterministically(self):
        patterns = [pattern("16.1"), pattern("8"), pattern("16.1", grade="CB300-V")]
        rates = [rate("16.1", bar_vnd=200_000), rate("8", bar_vnd=80_000),
                 rate("16.1", grade="CB300-V", bar_vnd=160_000), rate("22")]
        original = deepcopy((patterns, rates))
        result = price(patterns, rates, STOCK_MM, 0)
        self.assertEqual((patterns, rates), original)
        self.assertEqual(result, price(patterns[::-1], rates[::-1], STOCK_MM, 0))
        self.assertEqual(result["total_vnd"], 440_000)
        self.assertEqual([(p["grade"], p["diameter_mm"], p["bar_vnd"]) for p in result["by_size"]],
                         [("CB300-V", "16.1", 160_000), ("CB400-V", "8", 80_000),
                          ("CB400-V", "16.1", 200_000)])

    def test_empty_plan_is_complete(self):
        self.assertEqual(price([], [], STOCK_MM, 0), dict(
            complete=True, purchase_vnd=0, cutting_vnd=0, total_vnd=0, by_size=[]))

    def test_amount_limits_inclusive_and_exact(self):
        self.assertEqual(price([pattern()], [rate(bar_vnd=1)], STOCK_MM, 0)["total_vnd"], 1)
        result = price([pattern(pieces=2)] * 10, [rate(bar_vnd=10**9)], STOCK_MM, 10**7)
        self.assertEqual(result["total_vnd"], 10_200_000_000)
        for value in (False, True, 0, -1, 10**9 + 1, "3", 3.0, None):
            with self.subTest(bar_vnd=value), self.assertRaisesRegex(ValueError, "BBS_INVALID_BAR_VND"):
                price([], [rate(bar_vnd=value)], STOCK_MM, 0)
        for value in (False, True, -1, 10**7 + 1, "3", 3.0, None):
            with self.subTest(cut_vnd=value), self.assertRaisesRegex(ValueError, "BBS_INVALID_CUT_VND"):
                price([], [], STOCK_MM, value)

    def test_reject_duplicate_price_and_lengths(self):
        with self.assertRaisesRegex(ValueError, "BBS_DUPLICATE_STOCK_RATE"):
            price([], [rate(), rate(bar_vnd=110_000)], STOCK_MM, 0)
        for stock_mm in (False, 0, -1, "11700", 11_700.0):
            with self.subTest(stock_mm=stock_mm), self.assertRaisesRegex(ValueError, "BBS_INVALID_STOCK_MM"):
                price([], [], stock_mm, 0)
            with self.subTest(rate_stock_mm=stock_mm), self.assertRaisesRegex(ValueError, "BBS_INVALID_STOCK_MM"):
                price([], [rate(stock_mm=stock_mm)], STOCK_MM, 0)
        with self.assertRaisesRegex(ValueError, "BBS_STOCK_RATE_LENGTH_MISMATCH"):
            price([], [rate(stock_mm=6_000)], STOCK_MM, 0)
        with self.assertRaisesRegex(ValueError, "BBS_STOCK_PATTERN_LENGTH_MISMATCH"):
            price([pattern()], [], 6_000, 0)

    def test_rate_rows_require_exact_fields_and_bbs_size_codes(self):
        for invalid in (None, {}, (rate(),), [None], [{}], [rate(currency="VND")]):
            with self.subTest(rates=invalid), self.assertRaisesRegex(ValueError, "BBS_INVALID_STOCK_RATE"):
                price([], invalid, STOCK_MM, 0)
        for invalid in (None, 12, "0", "01", "12.0", "1e1", "12\n", "１２", "1000.000001", "0.0000001"):
            with self.subTest(diameter=invalid), self.assertRaisesRegex(ValueError, "BBS_INVALID_DIAMETER"):
                price([], [rate(invalid)], STOCK_MM, 0)
        for invalid in (None, "", "CB400..V", " CB400", "CĐ", "C" * 49):
            with self.subTest(grade=invalid), self.assertRaisesRegex(ValueError, "BBS_INVALID_GRADE"):
                price([], [rate(grade=invalid)], STOCK_MM, 0)

    def test_quote_count_and_diameter_boundaries(self):
        rates = [rate("1000", grade=f"G{i}") for i in range(64)]
        rates[-1] = rate("0.000001", grade="G63")
        self.assertTrue(price([], rates, STOCK_MM, 0)["complete"])
        with self.assertRaisesRegex(ValueError, "BBS_INVALID_STOCK_RATES"):
            price([], rates + [rate()], STOCK_MM, 0)


if __name__ == "__main__":
    unittest.main()
