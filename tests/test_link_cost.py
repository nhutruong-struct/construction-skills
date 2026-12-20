"""Synthetic BOQ and QS checks for one revision, with exact whole-đồng allocations."""
from copy import deepcopy
from decimal import Inexact, ROUND_DOWN, localcontext
import unittest

from servers.link_cost import evaluate, validate


def line(measure="M1", activity="A", quantity="12", weight="1", code="BT", unit="m3"):
    return dict(measure_id=measure, element_id="S1", basis="VOLUME", rule="NET",
                activity_id=activity, wbs_id="W.1", item_code=code, unit=unit,
                quantity=quantity, weight=weight)


def sample(price="1000000", quantity="12", amount="12000000"):
    trace = dict(source="BOQ.01", revision="A", data_date="2026-12-10", region="VN-S",
                 currency="VND", price_source="DG", price_revision="R1")
    item = dict(item_code="BT", unit="m3")
    report = dict(**trace, items=[dict(item, quantity=quantity, amount_vnd=amount)], total_vnd=amount)
    return dict(**trace, price_date="2026-12-01", valid_until="2026-12-20",
                items=[dict(item, unit_price_vnd=price)], qs_report=report)


def two_items():
    boq = sample()
    boq["items"].append(dict(item_code="VK", unit="m2", unit_price_vnd="50000"))
    boq["qs_report"]["items"].append(dict(item_code="VK", unit="m2", quantity="20", amount_vnd="1000000"))
    boq["qs_report"]["total_vnd"] = "13000000"
    return boq, [line(), dict(line("M2", quantity="20", code="VK", unit="m2"), basis="AREA")]


class LinkCost(unittest.TestCase):
    def blocked(self, boq, lines, *codes):
        result = evaluate(boq, lines)
        self.assertIsNone(result["total_vnd"])
        self.assertTrue(set(codes) <= {i["code"] for i in result["issues"]}, result["issues"])
        for issue in result["issues"]:
            self.assertRegex(issue["code"], "^[A-Z_]+$")
            self.assertTrue(0 < len(issue["subject"]) <= 100)
            self.assertTrue(0 < len(issue["message"]) <= 320)
        return result

    def test_concrete_split_and_independent_formwork(self):
        boq, lines = two_items()
        lines[:1] = [line("M1", "A", "3", "0.25"), line("M1", "B", "9", "0.75")]
        original = deepcopy((boq, lines))
        self.assertIsNone(validate(boq))
        result = evaluate(boq, lines)
        self.assertEqual((boq, lines), original)
        self.assertEqual(result["issues"], [])
        self.assertEqual(result["subtotal_vnd"], "13000000")
        self.assertEqual(result["total_vnd"], "13000000")
        self.assertEqual(result["lines"], [dict(row, amount_vnd=amount, unit_price_vnd=price)
                         for row, amount, price in zip(lines, ["3000000", "9000000", "1000000"],
                                                       ["1000000", "1000000", "50000"])])
        self.assertEqual(result["items"], [dict(row, unit_price_vnd=price) for row, price in
                         zip(boq["qs_report"]["items"], ["1000000", "50000"])])
        boq["items"].reverse()
        boq["qs_report"]["items"].reverse()
        self.assertEqual(evaluate(boq, lines[::-1]), result)

    def test_largest_fraction_then_lexical_key_on_ties(self):
        lines = [line("M2", "C", "1.5", "0.5"), line("M2", "A", "1.5", "0.5"),
                 line("M1", "B", "2.5"), line("M3", "C", "1.9"), line("M4", "D", "1.1")]
        result = evaluate(sample("1", "8.50", "9"), lines)
        self.assertEqual(result["total_vnd"], "9")
        self.assertEqual([r["amount_vnd"] for r in result["lines"]], ["3", "2", "1", "2", "1"])
        self.assertEqual(result, evaluate(sample("1", "8.5", "9"), lines[::-1]))

    def test_round_per_item_and_preserve_real_zero(self):
        boq, lines = two_items()
        for i in range(2):
            boq["items"][i]["unit_price_vnd"] = "1"
            lines[i]["quantity"] = "0.4"
            boq["qs_report"]["items"][i].update(quantity="0.40", amount_vnd="0")
        boq["qs_report"]["total_vnd"] = "0"
        result = evaluate(boq, lines)
        self.assertEqual((result["subtotal_vnd"], result["total_vnd"]), ("0", "0"))
        self.assertEqual([r["amount_vnd"] for r in result["items"]], ["0", "0"])

    def test_limits_against_independent_integer_arithmetic(self):
        rate, scale = 10**15 - 1, 10**12
        numerator = 1024 * (scale**2 - 1)
        quantity = f"{numerator // scale}.{numerator % scale:012d}"
        amount = str((numerator * rate + scale // 2) // scale)
        lines = [line(f"M{i}", quantity="999999999999.999999999999") for i in range(1024)]
        with localcontext(prec=5, rounding=ROUND_DOWN) as context:
            context.traps[Inexact] = True
            result = evaluate(sample(str(rate), quantity, amount), lines)
        self.assertEqual(result["total_vnd"], amount)
        self.assertEqual(sum(int(row["amount_vnd"]) for row in result["lines"]), int(amount))
        self.assertEqual(result["items"][0]["quantity"], quantity)

    def test_tiny_quantity_and_inclusive_price_window(self):
        boq = sample("500000000000", "0.000000000001", "1")
        boq.update(price_date=boq["data_date"], valid_until=boq["data_date"])
        result = evaluate(boq, [line(quantity="0.000000000001")])
        self.assertEqual(result["total_vnd"], "1")
        self.assertEqual(result["items"][0]["quantity"], "0.000000000001")

    def test_partial_subtotal_missing_price(self):
        boq, lines = two_items()
        boq["items"][0]["unit_price_vnd"] = None
        result = self.blocked(boq, lines, "PRICE_MISSING")
        self.assertEqual(result["subtotal_vnd"], "1000000")
        self.assertEqual(result["items"][0]["quantity"], "12")
        for row in (result["items"][0], result["lines"][0]):
            self.assertIsNone(row["amount_vnd"])
            self.assertIsNone(row["unit_price_vnd"])
        self.assertIsNone(self.blocked(sample(None), [line()], "PRICE_MISSING")["subtotal_vnd"])

    def test_unusable_price_basis(self):
        for key, value, code in (("price_date", "2026-12-11", "PRICE_FUTURE"),
                                 ("valid_until", "2026-12-09", "PRICE_EXPIRED"),
                                 ("currency", "USD", "BOQ_CURRENCY")):
            with self.subTest(field=key):
                result = self.blocked(dict(sample(), **{key: value}), [line()], code)
                self.assertIsNone(result["subtotal_vnd"])
                self.assertIsNone(result["lines"][0]["amount_vnd"])
                self.assertIsNone(result["lines"][0]["unit_price_vnd"])

    def test_empty_unused_and_unknown(self):
        boq = sample()
        result = self.blocked(boq, [], "BOQ_UNUSED")
        self.assertIsNone(result["items"][0]["amount_vnd"])
        self.assertEqual(result["items"][0]["quantity"], "0")
        boq["items"].clear()
        boq["qs_report"].update(items=[], total_vnd="0")
        self.assertIsNone(self.blocked(boq, [], "BOQ_EMPTY")["subtotal_vnd"])
        self.blocked(boq, [line()], "BOQ_EMPTY", "BOQ_UNKNOWN")

    def test_wrong_unit_and_unknown_item_do_not_pollute_totals(self):
        lines = [line(), line("M2", unit="m2"), line("M3", code="XXX")]
        result = self.blocked(sample(), lines, "BOQ_UNIT", "BOQ_UNKNOWN")
        self.assertEqual(result["subtotal_vnd"], "12000000")
        self.assertEqual(result["items"][0]["quantity"], "12")
        for row in result["lines"][1:]:
            self.assertIsNone(row["unit_price_vnd"])
            self.assertIsNone(row["amount_vnd"])

    def test_report_trace_discrepancies_keep_prices(self):
        for field in ("source", "revision", "data_date", "currency", "region", "price_source", "price_revision"):
            with self.subTest(field=field):
                boq = sample()
                boq["qs_report"][field] = "2026-12-09" if field == "data_date" else "OTHER"
                result = self.blocked(boq, [line()], "QS_" + field.upper())
                self.assertEqual(result["subtotal_vnd"], "12000000")
                self.assertEqual(result["lines"][0]["unit_price_vnd"], "1000000")

    def test_report_missing_extra_and_wrong_unit(self):
        boq, lines = two_items()
        boq["qs_report"]["items"][0]["unit"] = "kg"
        boq["qs_report"]["items"][1]["item_code"] = "OTHER"
        result = self.blocked(boq, lines, "QS_UNIT", "QS_MISSING", "QS_EXTRA")
        self.assertEqual(result["subtotal_vnd"], "13000000")

    def test_report_swapped_amounts_despite_same_total(self):
        boq, lines = two_items()
        first, second = boq["qs_report"]["items"]
        first["amount_vnd"], second["amount_vnd"] = second["amount_vnd"], first["amount_vnd"]
        first["quantity"] = "12.000000000001"
        result = self.blocked(boq, lines, "QS_AMOUNT", "QS_QUANTITY")
        self.assertEqual([r["subject"] for r in result["issues"] if r["code"] == "QS_AMOUNT"], ["BT", "VK"])

    def test_report_internal_sum_and_external_total(self):
        boq = sample()
        boq["qs_report"]["total_vnd"] = "9"
        self.blocked(boq, [line()], "QS_SUM", "QS_TOTAL")
        boq["qs_report"]["items"][0]["amount_vnd"] = "9"
        result = self.blocked(boq, [line()], "QS_AMOUNT", "QS_TOTAL")
        self.assertNotIn("QS_SUM", [row["code"] for row in result["issues"]])
        message = next(row["message"] for row in result["issues"] if row["code"] == "QS_TOTAL")
        self.assertIn("12000000 VND", message)
        self.assertIn("9 VND", message)

    def test_malformed_traces_and_shape(self):
        for part in ("boq", "report"):
            for key, value in (("revision", "x" * 49), ("source", "Đ"), ("region", "VN..S"),
                               ("price_revision", "R\n"), ("price_source", [1]), ("currency", None),
                               ("data_date", "2026-02-29"), ("data_date", "2026-W01-1"),
                               ("items", {}), ("extra", 0)):
                with self.subTest(part=part, key=key, value=value), self.assertRaises(ValueError):
                    boq = sample()
                    table = boq if part == "boq" else boq["qs_report"]
                    table[key] = value
                    validate(boq)
        for field in ("price_date", "valid_until", "qs_report"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate(dict(sample(), **{field: None}))
        boq = sample()
        del boq["items"][0]["unit_price_vnd"]
        with self.assertRaises(ValueError):
            validate(boq)

    def test_duplicates_and_size_limits(self):
        for part in ("boq", "report"):
            boq = sample()
            table = boq if part == "boq" else boq["qs_report"]
            row = table["items"][0]
            table["items"] = [dict(row, item_code=str(i)) for i in range(256)]
            validate(boq)
            table["items"].append(row)
            with self.assertRaises(ValueError):
                validate(boq)
            table["items"] = [row, dict(row, unit="kg")]
            with self.assertRaises(ValueError):
                evaluate(boq, [line()])
        with self.assertRaises(ValueError):
            evaluate(sample(), [line(), dict(line(), element_id="OTHER")])
        with self.assertRaises(ValueError):
            evaluate(sample(), [line(str(i)) for i in range(1025)])

    def test_numeric_contracts(self):
        malformed = (None, False, 1, 1.0, "", " 1", "01", "١", "1\n", "NaN", "-1", "1e2", "+1")
        for value in malformed + ("1.0", "0", "9" * 37):
            if value is not None:
                with self.subTest(price=value), self.assertRaises(ValueError):
                    validate(sample(price=value))
            if value != "0":
                for field in ("amount_vnd", "total_vnd"):
                    with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                        boq = sample()
                        report = boq["qs_report"]
                        target = report if field == "total_vnd" else report["items"][0]
                        target[field] = value
                        validate(boq)
        with self.assertRaises(ValueError):
            validate(sample(price="9" * 16))
        validate(sample(quantity="9" * 16 + "." + "9" * 12, amount="9" * 36))
        for value in malformed + ("1.", ".1", "9" * 17, "0." + "1" * 13):
            with self.subTest(qs_quantity=value), self.assertRaises(ValueError):
                validate(sample(quantity=value))

    def test_malformed_lines(self):
        for field, values in (("weight", (None, False, 1.0, "0", "1.001", "0.0000001")),
                              ("quantity", (None, "0", 1, "1e1", "9" * 13, "0." + "1" * 13)),
                              ("unit", ("m³", "M", None)), ("element_id", ("", "E..1")),
                              ("rule", (None,)), ("extra", ("x",))):
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    evaluate(sample(), [dict(line(), **{field: value})])
