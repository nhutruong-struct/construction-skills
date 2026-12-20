from copy import deepcopy
from decimal import Decimal, localcontext
import json
import unittest

from servers.link_allocation import evaluate


def measure(key="M", **changes):
    row = dict(measure_id=key, element_id="S-01", basis="volume", rule="net", quantity="12", unit="m3")
    return {**row, **changes}


def link(key="M", activity="A", item="BT", weight="1", **changes):
    row = dict(measure_id=key, activity_id=activity, wbs_id="01.01", item_code=item, weight=weight)
    return {**row, **changes}


TASKS = [dict(activity_id=key, wbs_id="01.01") for key in ("A", "B", "C")]
ITEMS = [dict(item_code=code, unit=unit, unit_price_vnd=None)
         for code, unit in (("BT", "m3"), ("BT2", "m3"), ("VK", "m2"), ("DOOR", "ea"))]


class LinkAllocation(unittest.TestCase):
    def check(self, measurements, allocations, *, tasks=TASKS, items=ITEMS, blocked=(),
              unmatched=(), ambiguous=(), codes=()):
        data = (measurements, allocations, tasks, items, list(blocked))
        before = deepcopy(data)
        result = evaluate(*data)
        self.assertEqual(data, before)
        self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
        self.assertEqual(result, evaluate(*(rows[::-1] for rows in data)))
        self.assertEqual(result["unmatched"], sorted(unmatched))
        self.assertEqual(result["ambiguous"], sorted(ambiguous))
        rejected = set(unmatched) | set(ambiguous)
        self.assertFalse(rejected.intersection(row["measure_id"] for row in result["lines"]))
        self.assertEqual({issue["subject"] for issue in result["issues"]}, rejected)
        self.assertCountEqual([issue["code"] for issue in result["issues"]], codes)
        for issue in result["issues"]:
            self.assertRegex(issue["code"], "^[A-Z_]+$")
            self.assertLessEqual(len(issue["subject"]), 100)
            self.assertTrue(0 < len(issue["message"]) <= 320)
        return result

    def test_slab_has_independent_volume_and_formwork(self):
        volume = measure(quantity="12.000000")
        area = measure("F", basis="formwork", quantity="40.20", unit="m2")
        result = self.check([volume, area], [link(weight="0.250000"), link(activity="B", weight="0.75"),
                                             link("F", item="VK")])
        self.assertEqual(result["lines"], [
            {**area, **link("F", item="VK"), "quantity": "40.2"},
            {**volume, **link(weight="0.25"), "quantity": "3"},
            {**volume, **link(activity="B", weight="0.75"), "quantity": "9"}])

    def test_distinct_items_per_activity_allowed(self):
        result = self.check([measure()], [link(weight="0.1"), link(item="BT2", weight="0.9")])
        self.assertEqual([row["quantity"] for row in result["lines"]], ["1.2", "10.8"])

    def test_exact_products_and_sums_with_small_ambient_precision(self):
        measurements = [measure(quantity="999999999999.999999"),
                        measure("m", element_id="s-01", quantity="0.000001")]
        links = [link(key, act, weight=weight) for key in ("M", "m")
                 for act, weight in (("A", "0.000001"), ("B", "0.999999"))]
        with localcontext() as ctx:
            ctx.prec = 3
            result = self.check(measurements, links)
            self.assertEqual(ctx.prec, 3)
        self.assertEqual([row["quantity"] for row in result["lines"]],
                         ["999999.999999999999", "999998999999.999999000001",
                          "0.000000000001", "0.000000999999"])

    def test_units_and_case_sensitive_codes(self):
        for unit in ("m", "m2", "m3", "kg", "t", "ea"):
            with self.subTest(unit=unit):
                rows = [measure(unit=unit), measure("m", unit=unit, basis="Volume")]
                items = [dict(item_code="bt", unit=unit, unit_price_vnd="10")]
                result = self.check(rows, [link(item="bt"), link("m")], items=items,
                                    unmatched=["m"], codes=["UNKNOWN_ITEM"])
                self.assertEqual(result["lines"][0]["unit"], unit)

    def test_gross_net_same_basis_reject_both(self):
        result = self.check([measure(), measure("M2", rule="gross"), measure("M3", element_id="S2")],
                            [link(), link("M2"), link("M3")], ambiguous=["M", "M2"],
                            codes=["DUPLICATE_BASIS"] * 2)
        self.assertEqual([row["measure_id"] for row in result["lines"]], ["M3"])

    def test_missing_and_orphan_links(self):
        self.check([measure()], [], unmatched=["M"], codes=["MISSING_ALLOCATION"])
        self.check([measure()], [link("X")], unmatched=["M", "X"],
                   codes=["MISSING_ALLOCATION", "UNKNOWN_MEASURE"])

    def test_bad_reference_invalidates_entire_measure_only(self):
        for change, code in ((dict(activity_id="b"), "UNKNOWN_ACTIVITY"),
                             (dict(item_code="X"), "UNKNOWN_ITEM"),
                             (dict(wbs_id="01"), "WBS_MISMATCH"),
                             (dict(item_code="VK"), "UNIT_MISMATCH"),
                             (dict(activity_id="C"), "BLOCKED_ACTIVITY")):
            with self.subTest(code=code):
                result = self.check([measure(), measure("M2", element_id="S2")],
                                    [link(weight="0.3"), link(activity="B", weight="0.7", **change), link("M2")],
                                    blocked=["C"], unmatched=["M"], codes=[code])
                self.assertEqual([row["measure_id"] for row in result["lines"]], ["M2"])
                self.assertIn(next(iter(change.values())), result["issues"][0]["message"])

    def test_duplicate_composite_key_even_if_wbs_changed(self):
        self.check([measure()], [link(weight="0.2"), link(weight="0.8")],
                   ambiguous=["M"], codes=["DUPLICATE_ALLOCATION"])
        self.check([measure()], [link(weight="0.2"), link(weight="0.8", wbs_id="02")],
                   unmatched=["M"], codes=["DUPLICATE_ALLOCATION", "WBS_MISMATCH"])

    def test_weight_sum_has_no_tolerance_or_renormalization(self):
        for last in ("0.333333", "0.333335"):
            result = self.check([measure()], [link(weight="0.333333"), link(activity="B", weight="0.333333"),
                                              link(activity="C", weight=last)],
                                ambiguous=["M"], codes=["WEIGHT_SUM"])
            self.assertIn(str(Decimal("0.666666") + Decimal(last)), result["issues"][0]["message"])

    def test_invalid_weights(self):
        for weight in (None, True, 1, 0.5, [], "", "0", "0.000000", "-1", "1.000001", "2", "1e0",
                       "NaN", "0.1234567", "١", " 1", "1\n", "0,5"):
            with self.subTest(weight=weight):
                self.check([measure()], [link(weight=weight), link(activity="B", weight="0.5")],
                           ambiguous=["M"], codes=["INVALID_WEIGHT"])

    def test_each_is_indivisible(self):
        links = [link(item="DOOR", weight="0.25"), link(activity="B", item="DOOR", weight="0.75")]
        self.check([measure(unit="ea", quantity="2")], links, ambiguous=["M"], codes=["FRACTIONAL_EA"] * 2)
        self.check([measure(unit="ea", quantity="1.5")], [link(item="DOOR")],
                   ambiguous=["M"], codes=["FRACTIONAL_EA"])
        with self.assertRaisesRegex(ValueError, "AMBIGUOUS_DECIMAL_SEPARATOR"):
            self.check([measure(unit="ea", quantity="4.000")], links)
        result = self.check([measure(unit="ea", quantity="4")], links)
        self.assertEqual([row["quantity"] for row in result["lines"]], ["1", "3"])

    def test_closed_rows_and_duplicate_measure_id(self):
        bad = [([], []), (None, []), ([measure()], None), ([None], []), ([measure()], [[]]),
               ([{}], []), ([measure()], [{}]), ([measure(extra=1)], []), ([measure()], [link(extra=1)]),
               ([measure(unit="M3")], []), ([measure(unit=[])], []), ([measure(), measure(basis="other")], [])]
        for rows, links in bad:
            with self.subTest(rows=rows, links=links), self.assertRaises(ValueError):
                evaluate(rows, links, TASKS, ITEMS, [])

    def test_invalid_codes_on_both_tables(self):
        for row in (measure(), link()):
            for field in row.keys() - {"weight", "quantity", "unit"}:
                for value in ("", "A..1", "x\n", "a" * 49, "Đ", None, [], 2):
                    invalid = {**row, field: value}
                    rows = ([invalid], []) if "basis" in row else ([measure()], [invalid])
                    with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                        evaluate(*rows, TASKS, ITEMS, [])

    def test_invalid_quantities(self):
        for value in (None, 12, False, 0.5, [], "0", "0.000000", "0.0000001", "-2", "1e2", "NaN",
                      "Infinity", "1,0", "1\n", "١", "1000000000000"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "BAD_QUANTITY"):
                evaluate([measure(quantity=value)], [link()], TASKS, ITEMS, [])

    def test_batch_boundaries(self):
        measurements = [measure(str(i), element_id=str(i)) for i in range(256)]
        links = [link(str(i), act, item, "0.25") for i in range(256)
                 for act in ("A", "B") for item in ("BT", "BT2")]
        self.assertEqual(len(self.check(measurements, links)["lines"]), 1024)
        for rows, allocations in ((measurements + [measure()], links), (measurements, links + [link()])):
            with self.assertRaisesRegex(ValueError, "BAD_SIZE"):
                evaluate(rows, allocations, TASKS, ITEMS, [])

    def test_maximum_codes_in_diagnostics(self):
        code = "X" * 48
        self.check([measure(code)], [link(code, code, code, "0", wbs_id=code)],
                   tasks=[dict(activity_id=code, wbs_id="W" * 48)], blocked=[code], unmatched=[code],
                   codes=["WBS_MISMATCH", "BLOCKED_ACTIVITY", "UNKNOWN_ITEM", "INVALID_WEIGHT"])
