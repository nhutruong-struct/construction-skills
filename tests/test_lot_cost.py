"""Lot valuation using current outputs of qs_wall_boq and independent VND prices."""
from copy import deepcopy
from decimal import ROUND_DOWN, localcontext
import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator as Schema

from servers import lot_cost, qs_wall_boq


def book(*rows):
    return dict(source="DG-LOT", revision="R01", currency="VND", items=[
        dict(item_code=code, unit=unit, unit_price_vnd=rate) for code, unit, rate in rows
    ])


def measure(*walls):
    return qs_wall_boq.run(dict(source="A-01", revision="R02", walls=list(walls),
                                deduction=dict(mode="all", threshold_m2=None), previous_boq=None))


def wall(wall_id, code="A", unit="m2", **kwargs):
    result = dict(wall_id=wall_id, length_mm=1000, height_mm=500, thickness_mm=200,
                  count=1, openings=[], boq=dict(item_code=code, unit=unit) if code else None)
    return dict(result, **kwargs)


class LotCost(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prices = Schema(lot_cost.prices_schema())
        cls.result = Schema(lot_cost.output_schema())

    def checked(self, qs, prices):
        self.prices.validate(prices)
        before = deepcopy((qs, prices))
        output = lot_cost.evaluate(qs, prices)
        self.assertEqual((qs, prices), before)
        self.result.validate(output)
        self.assertEqual(json.loads(json.dumps(output, allow_nan=False)), output)
        return output

    def test_bounded_strict_contracts(self):
        def check(schema):
            if schema.get("type") == "object":
                self.assertIs(schema["additionalProperties"], False)
                self.assertCountEqual(schema["required"], schema["properties"])
                for prop in schema["properties"].values():
                    check(prop)
            if schema.get("type") == "array":
                self.assertLessEqual(schema["maxItems"], 64)
                check(schema["items"])
            for prop in schema.get("anyOf", []):
                check(prop)

        for validator in (self.prices, self.result):
            Schema.check_schema(validator.schema)
            check(validator.schema)

    def test_public_qs_example_uses_net_quantities_with_counts_already_applied(self):
        path = Path(__file__).resolve().parents[1] / "skills/qs-wall-boq/examples/case.json"
        qs = qs_wall_boq.run(json.loads(path.read_bytes())["input"])
        prices = book(("XAY.200", "m3", "1234567"), ("XAY.150", "m2", "1000"))
        result = self.checked(qs, prices)
        self.assertEqual([line["wall_id"] for line in result["lines"]], ["T01", "T02", "T03", "T04"])
        self.assertEqual([(line["status"], line["amount_vnd"]) for line in result["lines"]],
                         [("priced", "6474069"), ("priced", "2222221"),
                          ("missing_price", ""), ("unmapped", "")])
        self.assertEqual(result["subtotal_vnd"], "8696290")
        self.assertFalse(result["complete"])
        self.assertIsNone(result["total_vnd"])

    def test_missing_and_unmapped_are_distinct_from_zero(self):
        result = self.checked(measure(wall("W2", None), wall("W1")), book())
        self.assertEqual(result, dict(complete=False, subtotal_vnd="0", total_vnd=None, lines=[
            dict(wall_id="W2", item_code="", unit="", quantity="", unit_price_vnd="",
                 amount_vnd="", status="unmapped"),
            dict(wall_id="W1", item_code="A", unit="m2", quantity="0.5", unit_price_vnd="",
                 amount_vnd="", status="missing_price")]))

    def test_wrong_unit_never_prices_even_if_code_matches(self):
        qs = measure(wall("W3", "A", "m3"), wall("W2"), wall("W1", "B"))
        result = self.checked(qs, book(("A", "m2", "2000"), ("C", "m3", "9000")))
        self.assertEqual(result["lines"][0], dict(wall_id="W3", item_code="A", unit="m3",
                         quantity="0.1", unit_price_vnd="", amount_vnd="", status="unit_mismatch"))
        self.assertEqual(result["lines"][2]["status"], "missing_price")
        self.assertEqual(result["subtotal_vnd"], "1000")
        self.assertIsNone(result["total_vnd"])

    def test_match_by_code_and_unit_independent_of_price_order(self):
        qs = measure(wall("W2", "A", "m3"), wall("W1"), wall("W3", "B"))
        rates = book(("B", "m2", "8200"), ("A", "m2", "3000"), ("A", "m3", "14000"))
        priced = self.checked(qs, rates)
        rates["items"].reverse()
        self.assertEqual(priced, self.checked(qs, rates))
        self.assertEqual([line["amount_vnd"] for line in priced["lines"]], ["1400", "1500", "4100"])
        self.assertTrue(priced["complete"])
        self.assertEqual(priced["total_vnd"], "7000")
        self.assertEqual(priced["subtotal_vnd"], priced["total_vnd"])

    def test_half_up_per_line_before_summing(self):
        qs = measure(wall("W1"), wall("W2"), wall("W3", height_mm=499))
        with localcontext(prec=2, rounding=ROUND_DOWN):
            result = self.checked(qs, book(("A", "m2", "1")))
        self.assertEqual([row["amount_vnd"] for row in result["lines"]], ["1", "1", "0"])
        self.assertEqual(result["total_vnd"], "2")

    def test_zero_after_rounding_is_a_complete_total(self):
        qs = measure(wall("W1", unit="m3"))
        out = self.checked(qs, book(("A", "m3", "1")))
        self.assertTrue(out["complete"])
        self.assertEqual(out["total_vnd"], "0")

    def test_twelve_decimal_places_with_large_rates_and_low_context_precision(self):
        rate = 997_654_321_987_654_321
        qs = measure(wall("W", unit="m3", length_mm=1001, height_mm=1001, thickness_mm=101.001))
        with localcontext(prec=2, rounding=ROUND_DOWN):
            result = self.checked(qs, book(("A", "m3", str(rate))))
        expected = (1001 * 1001 * 101001 * rate + 500_000_000_000) // 1_000_000_000_000
        self.assertEqual(result["lines"][0]["quantity"], "0.101203103001")
        self.assertEqual(result["total_vnd"], str(expected))

    def test_largest_batch_preserves_whole_dong_without_exponents(self):
        walls = [wall(f"W{i}", f"A{i}", "m3", length_mm=1_000_000, height_mm=100_000,
                      thickness_mm=5000, count=1000) for i in range(64)]
        price = 10**18 - 1
        rates = book(*[(f"A{i}", "m3", str(price)) for i in range(64)])
        result = self.checked(measure(*walls), rates)
        self.assertEqual(result["total_vnd"], str(price * 500_000_000 * 64))

    def test_reject_bad_prices_even_when_unused(self):
        qs = measure(wall("W1"))
        for rate in ("", "0", "-1", "+1", "01", "1.0", "1e6", "1 000", "1,000", "1\n",
                     " 1", "1 ", "２", "9" * 19, 1, 1.0, False, None, [], {}):
            with self.subTest(rate=rate), self.assertRaises(ValueError):
                lot_cost.evaluate(qs, book(("X", "m3", rate)))

    def test_refuse_duplicate_or_ambiguous_spelling(self):
        qs = measure(wall("W1"))
        row = ("B", "m2", "4")
        for rates, reason in [
            (book(row, row), "DUPLICATE_PRICE"),
            (book(row, ("B", "m2", "5")), "DUPLICATE_PRICE"),
            (book(row, ("b", "m3", "4")), "AMBIGUOUS_CODE"),
            (book(("a", "m2", "4")), "AMBIGUOUS_CODE"),
        ]:
            with self.subTest(rates=rates), self.assertRaisesRegex(ValueError, reason):
                lot_cost.evaluate(qs, rates)

    def test_invalid_price_book_does_not_pass_direct_calls(self):
        qs = measure(wall("W"))
        for rates in (None, {}, [], dict(book(), currency="USD"), dict(book(), execute=True),
                      dict(book(), source="A\n"), dict(book(), revision=".."), book(("A\n", "m2", "1")),
                      book(("A", "m", "1")), book(*[(f"A{i}", "m2", "1") for i in range(65)])):
            with self.subTest(rates=rates), self.assertRaises(ValueError):
                lot_cost.evaluate(qs, rates)

    def test_inconsistent_or_partial_qs_output_never_prices(self):
        rates = book(("A", "m2", "2000"))
        qs = measure(wall("W1"), wall("W2"))
        for bad in (None, {}, dict(qs, unmapped=["W1"]), dict(qs, lines=[]), dict(qs, totals=[]),
                    dict(qs, totals=qs["totals"] * 2), dict(qs, totals=[dict(qs["totals"][0], current="2")])):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                lot_cost.evaluate(bad, rates)
        for changes in (dict(wall_id="w2"), dict(revision="OLD"), dict(source="OTHER"),
                        dict(net_m2="0.4"), dict(boq=dict(item_code="A", unit="m2", quantity="NaN")),
                        dict(boq=dict(item_code="A", unit="m2", quantity="0.7"))):
            invalid = deepcopy(qs)
            invalid["lines"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                lot_cost.evaluate(invalid, rates)
