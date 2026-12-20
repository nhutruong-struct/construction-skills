"""Regressions for ambiguous human-entered quantities on direct JSON paths."""
from copy import deepcopy
import unittest

from examples.workbench import commercial, management, operations
from servers import link_allocation, link_cost, qs_wall_boq, runtime
from servers.commercial_sources import quantity
from tests import test_commercial_review, test_link_cost, test_link_allocation, test_qs_wall_boq
from tests.test_site_design import MemoryProject


LEADING_ZERO_QUANTITIES = ("01.250", "012.500", "0300.000", "00", "01", "00.1", "01234.560")


class CommercialNumbers(unittest.TestCase):
    def test_no_total_from_ambiguous_quantities_even_when_nested(self):
        samples = commercial.cases() | management.cases() | operations.cases()
        cases = {
            "qs_period_review": ("records", 0, "quantity"),
            "tender_addendum_review": ("invitation", "quantity"),
            "contract_period_review": ("qs", "records", 0, "quantity"),
            "project_forecast_review": ("qs", "records", 0, "quantity"),
            "procurement_delivery_review": ("demand", "quantity"),
            "permit_dossier_review": ("application", 0, "value"),
            "site_shift_review": ("logs", 0, "reported"),
        }
        for name, path in cases.items():
            for value in ("300.000", "1.250"):
                with self.subTest(tool=name, column=path[-1], value=value):
                    packet = deepcopy(samples[name])
                    source = packet["assets"][packet["args"]["source_id"]]
                    if name == "project_forecast_review":
                        source = packet["assets"][source["contract_id"]]
                    for key in path[:-1]:
                        source = source[key]
                    source[path[-1]] = value
                    store = MemoryProject()
                    self.addCleanup(store.connection.close)
                    for key, raw in packet["assets"].items():
                        store.put("json", raw, key)
                    with self.assertRaisesRegex(ValueError, "AMBIGUOUS_DECIMAL_SEPARATOR.*cột " + path[-1]):
                        runtime.run(store, name, packet["args"])
                    with store.db() as con:
                        self.assertEqual(con.execute("SELECT count(*) FROM reports").fetchone()[0], 0)

    def test_optional_quantity_errors_point_to_original_rows(self):
        samples = management.cases() | operations.cases()
        cases = (
            ("rfi_revision_review", "issues", "baseline"),
            ("rfi_revision_review", "issues", "value"),
            ("site_shift_review", "logs", "accepted"),
            ("fm_workorder_review", "orders", "due_hours"),
            ("fm_workorder_review", "readings", "hours"),
            ("fm_workorder_review", "evidence", "done_hours"),
        )
        for name, table, column in cases:
            for value in ("300.000", "1.250"):
                with self.subTest(tool=name, column=column, value=value):
                    packet = deepcopy(samples[name])
                    source = packet["assets"][packet["args"]["source_id"]]
                    if table == "issues":
                        source["issues"][0].update(indicator="Diện tích", unit="m2", basis_ref="B1",
                                                   baseline=1, value=2)
                    if name == "fm_workorder_review":
                        order = source["orders"][0]
                        del order["due_on"]
                        order.update(unit="h", due_hours=500)
                        source["readings"].append(dict(source["assets"][0], ref="M-1", unit="h", hours=550))
                        source["evidence"][0].update(unit="h", done_hours=480)
                    source[table][0][column] = value
                    source[table].insert(0, {})  # Skipped, but counted in the source position.
                    store = MemoryProject()
                    self.addCleanup(store.connection.close)
                    for key, raw in packet["assets"].items():
                        store.put("json", raw, key)
                    error = f"AMBIGUOUS_DECIMAL_SEPARATOR.*{table}, dòng 2, cột {column}"
                    with self.assertRaisesRegex(ValueError, error):
                        runtime.run(store, name, packet["args"])
                    with store.db() as con:
                        self.assertEqual(con.execute("SELECT count(*) FROM reports").fetchone()[0], 0)

    def test_previous_quantities_measurements_and_qs_report(self):
        for value in ("1.250", "300.000", *LEADING_ZERO_QUANTITIES):
            with self.subTest(value=value):
                code = "LEADING_ZERO_QUANTITY" if value in LEADING_ZERO_QUANTITIES else "AMBIGUOUS_DECIMAL_SEPARATOR"
                walls = test_qs_wall_boq.sample()
                walls["previous_boq"] = test_qs_wall_boq.baseline(("M.01", "m3", value))
                with self.assertRaisesRegex(ValueError, code + r".*previous_boq\.items, dòng 1, cột quantity"):
                    qs_wall_boq.run(walls)
                with self.assertRaisesRegex(ValueError, code + ".*measurements, dòng 1, cột quantity"):
                    link_allocation.evaluate([test_link_allocation.measure(quantity=value)],
                                             [test_link_allocation.link()], test_link_allocation.TASKS,
                                             test_link_allocation.ITEMS, [])
                with self.assertRaisesRegex(ValueError, code + r".*qs_report\.items, dòng 1, cột quantity"):
                    link_cost.validate(test_link_cost.sample(quantity=value))
                with self.assertRaisesRegex(ValueError, code + ".*lines, dòng 1, cột quantity"):
                    link_cost.evaluate(test_link_cost.sample(), [test_link_cost.line(quantity=value)])
                walls = test_qs_wall_boq.sample()
                walls["deduction"] = dict(mode="above", threshold_m2=value)
                with self.assertRaisesRegex(ValueError, code + r".*deduction\.threshold_m2"):
                    qs_wall_boq.run(walls)

    def test_commercial_packets_still_isolate_leading_zero_rows(self):
        for value in LEADING_ZERO_QUANTITIES:
            with self.subTest(value=value):
                self.assertIsNone(quantity(value))
                name = test_commercial_review.QS
                source = test_commercial_review.document(name)
                source["records"][0]["quantity"] = value
                result = test_commercial_review.evaluate(name, source)
                outcomes = {row["subject"]: row["outcome"] for row in result["rows"] if row["rule"] == "records"}
                self.assertEqual(outcomes, {"BB-11": "fail", "BB-14": "pass"})
                self.assertEqual(result["summary"]["records"], 1)
                self.assertIsNone(result["summary"]["accepted"])

    def test_fixed_dot_quantities_keep_real_precision(self):
        for value in ("300000", "1.25", "12.375", "0.000001", "300.00",
                      "0.250", "0.500", "1234.560", "1.234", "300.125", "0.000", "1000.000"):
            self.assertEqual(str(quantity(value)), value)
        for value in ("1.250", "300.000", "999.990"):
            with self.assertRaisesRegex(ValueError, "AMBIGUOUS_DECIMAL_SEPARATOR"):
                quantity(value)
        self.assertIsNone(quantity(12.375))
        self.assertEqual(quantity(300000), 300000)

    def test_decimal_quantities_reach_boq_allocation_and_cost_without_rescaling(self):
        for value, expected, amount in (
            ("0.250", "0.25", "250000"),
            ("0.500", "0.5", "500000"),
            ("1234.560", "1234.56", "1234560000"),
            ("1.234", "1.234", "1234000"),
            ("300.125", "300.125", "300125000"),
        ):
            with self.subTest(value=value):
                walls = test_qs_wall_boq.sample()
                walls["previous_boq"] = test_qs_wall_boq.baseline(("M.01", "m3", value))
                walls["deduction"] = dict(mode="above", threshold_m2=value)
                self.assertEqual(qs_wall_boq.run(walls)["totals"][0]["previous"], expected)
                allocation = link_allocation.evaluate(
                    [test_link_allocation.measure(quantity=value)], [test_link_allocation.link()],
                    test_link_allocation.TASKS, test_link_allocation.ITEMS, [])
                self.assertEqual(allocation["lines"][0]["quantity"], expected)
                cost = link_cost.evaluate(test_link_cost.sample(quantity=value),
                                          [test_link_cost.line(quantity=value)])
                self.assertEqual(cost["items"][0]["amount_vnd"], amount)

    def test_normalization_marks_are_local_and_bound_to_one_immutable_asset(self):
        store = MemoryProject()
        self.addCleanup(store.connection.close)
        data = {"type": "estimate-v1", "total": "300.000"}
        key = store.put("json", data, normalized=True)
        imported = store.put("json", store.read(key), "other")
        self.assertTrue(store.is_normalized(key))
        self.assertFalse(store.is_normalized(imported))
        with self.assertRaisesRegex(ValueError, "INVALID_NORMALIZED_ASSET"):
            store.put("json", data, imported, normalized=True)
        with store.db() as con:
            con.execute("UPDATE private SET data='wrong' WHERE id=?", (key,))
        self.assertFalse(store.is_normalized(key))
