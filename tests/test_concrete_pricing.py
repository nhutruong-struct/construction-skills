"""Synthetic quantities and plans for offline concrete pricing."""
from copy import deepcopy
from decimal import ROUND_DOWN, localcontext
import json
import unittest

from servers.concrete_pricing import review


_CUTOFF = "2024-03-04"


def quantity(mark, volume="1", area="2"):
    return dict(mark=mark, concrete_m3=volume, formwork_m2=area)


def plan(mark, concrete=1000, formwork=150, finish="2024-03-01"):
    return dict(mark=mark, wbs="W.01", boq="BT.01", finish=finish,
                concrete_rate=concrete, formwork_rate=formwork)


class ConcretePricing(unittest.TestCase):
    def test_match_by_mark_keep_geometry_order_and_shared_codes(self):
        rows = [dict(quantity("B", "1.25", "1.5"), gross_formwork_m2="2", contact_m2="0.5"),
                quantity("A", "0.5")]
        plans = [plan("A", 11, 90, _CUTOFF), plan("B")]
        before = deepcopy((rows, plans))
        result = review(rows, plans, [], _CUTOFF)
        self.assertEqual(result, dict(items=[
            dict(plans[1], delay_days=3, concrete_vnd=1250, formwork_vnd=225, total_vnd=1475),
            dict(plans[0], delay_days=0, concrete_vnd=6, formwork_vnd=180, total_vnd=186),
        ], changes=[], total_vnd=1661))
        self.assertEqual((rows, plans), before)
        self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))

    def test_calendar_days_include_leap_day_and_weekend_never_negative(self):
        dates = ["2024-02-28", "2024-02-29", "2024-03-01", _CUTOFF, "2024-03-05"]
        rows = [quantity(str(i)) for i in range(len(dates))]
        plans = [plan(str(i), finish=day) for i, day in enumerate(dates)]
        items = review(rows, plans, [], _CUTOFF)["items"]
        self.assertEqual([item["delay_days"] for item in items], [5, 4, 3, 0, 0])

    def test_round_half_up_each_component_before_summing(self):
        rows = [quantity("A", "0.000000005", "0.005"), quantity("B", "0.499", "0.499")]
        result = review(rows, [plan("A", 100_000_000, 100), plan("B", 1, 1)], [], _CUTOFF)
        self.assertEqual([(i["concrete_vnd"], i["formwork_vnd"], i["total_vnd"])
                          for i in result["items"]], [(1, 1, 2), (0, 0, 0)])
        self.assertEqual(result["total_vnd"], 2)

    def test_exact_product_and_delta_independent_of_caller_precision(self):
        rate = 987_654_321_987_654_321
        row = quantity("A", "1234.567890123", "0")
        with localcontext(prec=2, rounding=ROUND_DOWN):
            result = review([row], [plan("A", rate)], [quantity("A", "0.1", "0")], _CUTOFF)
        expected = (1_234_567_890_123 * rate + 500_000_000) // 1_000_000_000
        self.assertEqual(result["total_vnd"], expected)
        self.assertIs(type(result["total_vnd"]), int)
        self.assertEqual(result["changes"][0]["delta_m3"], "1234.467890123")

    def test_compare_all_marks_using_net_formwork_and_signed_canonical_deltas(self):
        rows = [quantity("D", "1.05", "4.25"), quantity("C", "0.000000001", "0"),
                dict(quantity("B"), gross_formwork_m2="3", contact_m2="1"), quantity("A")]
        baseline = [quantity("E", "10", "0.000001"), quantity("D", "1.25", "3.15"),
                    quantity("B"), quantity("A", area="3")]
        before = deepcopy(baseline)
        plans = [plan(row["mark"]) for row in rows]
        result = review(rows, plans, baseline, _CUTOFF)
        self.assertEqual(baseline, before)
        self.assertEqual(result["changes"], [
            dict(mark="A", change="changed", delta_m3="0", delta_m2="-1"),
            dict(mark="B", change="unchanged", delta_m3="0", delta_m2="0"),
            dict(mark="C", change="added", delta_m3="0.000000001", delta_m2="0"),
            dict(mark="D", change="changed", delta_m3="-0.2", delta_m2="1.1"),
            dict(mark="E", change="removed", delta_m3="-10", delta_m2="-0.000001"),
        ])
        self.assertEqual(result["total_vnd"], review(rows, plans, [], _CUTOFF)["total_vnd"])

    def test_disjoint_batches_compare_up_to_128_marks_price_current_only(self):
        rows = [quantity(f"N{i}") for i in range(64)]
        baseline = [quantity(f"P{i}", "0", "0") for i in range(64)]
        result = review(rows, [plan(r["mark"]) for r in rows], baseline, _CUTOFF)
        self.assertEqual(len(result["items"]), 64)
        self.assertEqual(result["total_vnd"], 64 * 1300)
        self.assertCountEqual([r["change"] for r in result["changes"]],
                              ["removed"] * 64 + ["added"] * 64)

    def test_reject_duplicate_marks_in_each_input(self):
        a, b = quantity("A"), quantity("B")
        for rows, plans, baseline in [([a, a], [plan("A"), plan("B")], []),
                                     ([a, b], [plan("A"), plan("A")], []),
                                     ([a], [plan("A")], [b, b])]:
            with self.subTest(rows=rows, plans=plans, baseline=baseline), self.assertRaisesRegex(
                    ValueError, "DUPLICATE_MARK"):
                review(rows, plans, baseline, _CUTOFF)

    def test_reject_missing_extra_and_substituted_plan_marks(self):
        for marks in ([], ["A"], ["A", "B", "C"], ["A", "C"], ["A", "b"]):
            with self.subTest(marks=marks), self.assertRaisesRegex(ValueError, "PLAN_MARK_MISMATCH"):
                review([quantity("A"), quantity("B")], [plan(m) for m in marks], [], _CUTOFF)

    def test_case_only_difference_cannot_duplicate_or_replace_a_member(self):
        with self.assertRaisesRegex(ValueError, "DUPLICATE_MARK"):
            review([quantity("A")], [plan("A")], [quantity("B"), quantity("b")], _CUTOFF)
        with self.assertRaisesRegex(ValueError, "AMBIGUOUS_MARK"):
            review([quantity("A")], [plan("A")], [quantity("a")], _CUTOFF)

    def test_reject_invalid_mark_and_batch_size(self):
        for mark in ("", " ", "A\n", None, 1):
            with self.subTest(mark=mark), self.assertRaises(ValueError):
                review([quantity(mark)], [plan(mark)], [], _CUTOFF)
        for count in (0, 65):
            with self.subTest(count=count), self.assertRaises(ValueError):
                review([quantity(str(i)) for i in range(count)],
                       [plan(str(i)) for i in range(count)], [], _CUTOFF)

    def test_both_rates_must_be_positive_integers_even_for_zero_quantity(self):
        for field in ("concrete_rate", "formwork_rate"):
            for rate in (0, -1, 1.0, 1.5, True, "100", None):
                with self.subTest(field=field, rate=rate), self.assertRaisesRegex(ValueError, "RATE"):
                    review([quantity("A", "0", "0")], [{**plan("A"), field: rate}], [], _CUTOFF)

    def test_reject_invalid_or_noncanonical_dates_at_both_ends(self):
        for day in ("2023-02-29", "2024-04-31", "20240304", "2024-W10-1", "2024-03-04\n", None):
            for cutoff, finish in ((day, _CUTOFF), (_CUTOFF, day)):
                with self.subTest(cutoff=cutoff, finish=finish), self.assertRaisesRegex(ValueError, "DATE"):
                    review([quantity("A")], [plan("A", finish=finish)], [], cutoff)

    def test_reject_malformed_quantities_including_removed_members(self):
        for bad in ("NaN", "Infinity", "1e-3", "1.0", ".1", "01", "-0", "-1", "0\n", "１", 1, 0.1, None):
            with self.subTest(value=bad), self.assertRaisesRegex(ValueError, "QUANTITY"):
                review([quantity("A", bad)], [plan("A")], [], _CUTOFF)
            with self.subTest(previous=bad), self.assertRaisesRegex(ValueError, "QUANTITY"):
                review([quantity("A")], [plan("A")], [quantity("B", area=bad)], _CUTOFF)
