"""Independent checks for warehouse evidence and release dates across fronts."""
from copy import deepcopy
import unittest

from examples.workbench import supply_dates as examples
from servers import supply_dates


HEADER = dict(project="DEMO", scope="B", as_of="2026-07-31")


def store(tables):
    return supply_dates.review("R11", HEADER, tables)


def supply(tables):
    return supply_dates.review("R13", HEADER, tables)


class SupplyDates(unittest.TestCase):
    def setUp(self):
        self.cases = examples.cases()

    def case(self, code, stage="revised"):
        return deepcopy(self.cases[code][stage][0])

    def test_all_states_unchanged_sources_and_links(self):
        for code, sample in self.cases.items():
            for stage in ("base", "invalid", "revised"):
                with self.subTest(code=code, stage=stage):
                    tables, expected = sample[stage]
                    original = deepcopy(tables)
                    doc = supply_dates.review(code, HEADER, tables)
                    self.assertEqual(tables, original)
                    for path, value in expected.items():
                        item = doc
                        for step in path.split("."):
                            item = item[int(step) if step.isdecimal() else step]
                        self.assertEqual(item, value, path)
                    failed = [r for r in doc["rows"] if r["subject"] == sample["key"] and r["outcome"] != "pass"]
                    self.assertEqual(len(failed), int(stage == "invalid"))
                    self.assertTrue(any(r["subject"] != sample["key"] and r["outcome"] == "pass" for r in doc["rows"]))
                    for r in doc["rows"]:
                        self.assertTrue(r["recipient"] and r["links"])
                        for table, key in r["links"]:
                            self.assertIn(key, [line["id"] for line in tables[table]])

    def test_gate_vs_receipt_and_makeup(self):
        doc = store(self.case("R11"))
        batches = {r["batch"]: r for r in doc["data"]["batches"]}
        first = batches["D1"]
        self.assertEqual((first["gate_qty"], first["received"], first["unentered"], first["gate_returned"]),
                         (80, 76, 4, 4))
        self.assertEqual((first["available"], first["held"], first["compensated"], first["missing"]), (70, 6, 4, 0))
        self.assertEqual((batches["D2"]["compensates"], batches["D2"]["net"]), ("D1", 4))
        self.assertEqual(doc["summary"]["repeated"], 1)
        self.assertEqual(doc["data"]["orders"][0]["balance"], 0)
        original, = [r for r in doc["rows"] if r["subject"] == "D1"]
        for link in (["deliveries", "D2"], ["receipts", "GR-01-copy"], ["receipts", "GR-02"], ["returns", "RT1"]):
            self.assertIn(link, original["links"])
        for field, replacement in (("authorization", ""), ("compensates", "DX"), ("date", "2026-07-13"),
                                   ("lot_id", "MIXED")):
            tables = self.case("R11")
            tables["deliveries"][-1][field] = replacement
            doc = store(tables)
            self.assertEqual(doc["data"]["batches"][0]["missing"], 4, field)
            self.assertEqual(doc["data"]["batches"][1]["available"], 10)

    def test_repeat_with_new_locator_and_conflicting_copy(self):
        t = self.case("R11", "invalid")
        t["receipts"][-1]["ref"] = "another-export/01"
        doc = store(t)
        self.assertEqual(doc["data"]["batches"][0]["received"], 76)
        self.assertEqual(doc["summary"]["repeated"], 1)
        t["receipts"][-1]["quantity"] = 75
        doc = store(t)
        self.assertIsNone(doc["data"]["batches"][0]["available"])
        self.assertEqual([rec["receipt"] for rec in doc["data"]["receipts"]], ["GR-09"])

    def test_required_weighing_and_skipped_or_bad_records(self):
        for table, field, value in (("weighing", "gross_kg", 6999), ("weighing", "mass_unit", "t"),
                                    ("receipts", "quantity", 76.5), ("receipts", "held", -1),
                                    ("receipts", "reserved", 75), ("receipts", "unit", "kg"),
                                    ("receipts", "line", "L99"), ("receipts", "project", "OTHER"),
                                    ("receipts", "date", "2026-07-13"), ("receipts", "date", "2026-08-01"),
                                    ("orders", "require_weighing", 1), ("deliveries", "gate", "G-88")):
            with self.subTest(table=table, field=field):
                t = self.case("R11", "base")
                t[table][0][field] = value
                doc = store(t)
                self.assertIsNone(doc["data"]["batches"][0]["available"])
                self.assertTrue(doc["data"]["batches"][1]["verified"])
        t = self.case("R11", "base")
        t["weighing"] = []
        self.assertEqual(store(t)["summary"]["pending"], 1)
        t["receipts"][0]["delivery_id"] = "MISSING"
        self.assertIn("orphan_receipts", [r["rule"] for r in store(t)["rows"]])

    def test_invoice_split_and_return_after_posting(self):
        t = examples.invoice_deliveries()
        raw = store(t)
        self.assertEqual(raw["summary"]["pending"], 0)
        self.assertEqual([(x["receipt"], x["date"], x["net"]) for x in raw["data"]["receipts"]],
                         [("GR-01", "2026-07-12", 60), ("GR-02", "2026-07-14", 40)])
        t["returns"].append(dict(t["receipts"][1], id="RET1", ref="RT-2", quantity=10, stage="warehouse",
                                 reason="Hoàn trả có biên bản.", date="2026-07-16"))
        after = store(t)
        self.assertEqual([r["net"] for r in after["data"]["receipts"]], [60, 30])
        self.assertEqual(after["data"]["orders"][0]["returned"], 10)
        self.assertEqual(after["data"]["orders"][0]["net"], 90)
        self.assertEqual(after["data"]["batches"][1]["missing"], 10)
        for field, value in (("receipt", "GR-01"), ("quantity", 41), ("reason", ""),
                             ("date", "2026-07-13"), ("confirmed", False)):
            changed = deepcopy(t)
            changed["returns"][0][field] = value
            self.assertEqual([r["net"] for r in store(changed)["data"]["receipts"]], [60], field)

    def test_demand_one_source_only_once(self):
        for stage, short, late, rounded in (("base", 70, True, 72), ("revised", 40, False, 48)):
            doc = supply(self.case("R13", stage))
            b4, b5, _ = doc["data"]["allocations"]
            self.assertEqual([r["quantity"] for r in b4["used"]], [60, 40])
            self.assertEqual([r["quantity"] for r in b5["used"]], [10] if late else [10, 30])
            self.assertEqual((b4["shortage"], b5["shortage"]), (0, short))
            self.assertEqual(doc["data"]["by_date"][1]["rounded"], rounded)
            pipe = [s for s in doc["data"]["sources"] if s["warehouse"] == "K1"]
            self.assertEqual(sum(s["used"] for s in pipe), 180-short)
            self.assertEqual(sum(s["left"] for s in pipe), 30 if late else 0)
            self.assertEqual(pipe[-1]["late"], late)
            self.assertTrue(all(s["left"] + s["used"] == s["available"] for s in pipe))

    def test_no_priority_only_pool_totals(self):
        for field, value in (("confirmed", False), ("need_date", "2026-07-19"), ("rank", 1),
                             ("date", "2026-07-16"), ("front", "B4"), ("unit", "kg")):
            t = self.case("R13", "base")
            t["priorities"][1][field] = value
            doc = supply(t)
            self.assertEqual(doc["summary"]["shortage"], 70)
            self.assertFalse(doc["data"]["by_date"][0]["assigned"], field)
            self.assertEqual([a["front"] for a in doc["data"]["allocations"]], ["C1"])
        same_day = self.case("R13", "base")
        same_day["demands"][1]["need_date"] = same_day["priorities"][1]["need_date"] = "2026-07-15"
        a, b = same_day["priorities"][:2]
        a["rank"], b["rank"] = 2, 1
        result = supply(same_day)["data"]["allocations"]
        self.assertEqual([(r["front"], r["shortage"]) for r in result[:2]], [("B5", 0), ("B4", 70)])

    def test_later_delivery_does_not_backfill_past_due_shortage(self):
        t = self.case("R13")
        t["deliveries"][0].update(date="2026-07-16", quantity=100)
        result = supply(t)
        self.assertEqual([r["shortage"] for r in result["data"]["by_date"][:2]], [40, 0])
        self.assertEqual(result["summary"]["shortage"], 40)
        t["deliveries"][0]["date"] = "2026-07-15"
        self.assertEqual(supply(t)["summary"]["shortage"], 0)
        t["deliveries"][0].update(quantity=50, reserved=10, held=1)
        self.assertEqual(supply(t)["summary"]["shortage"], 51)

    def test_bad_or_duplicate_sources_hold_only_the_affected_pool(self):
        for table, field, value in (("stock", "reserved", 0), ("stock", "date", "2026-07-15"),
                                    ("stock", "available", True), ("stock", "confirmed", False),
                                    ("deliveries", "date", "2026-07-10"), ("deliveries", "held", 51),
                                    ("deliveries", "warehouse", "K2"), ("deliveries", "available", 0),
                                    ("demands", "unit", "m²"), ("demands", "need_date", "2026-02-29")):
            t = self.case("R13")
            t[table][0][field] = value
            doc = supply(t)
            self.assertIsNone(doc["summary"]["shortage"], field)
            self.assertEqual([r["front"] for r in doc["data"]["allocations"]], ["C1"])
        for table in ("stock", "deliveries", "demands"):
            t = self.case("R13")
            t[table].append(dict(t[table][0], id="COPY"))
            self.assertEqual(supply(t)["summary"]["shortage"], 40)
            t[table][-1].update(ref="different-source")
            self.assertIsNone(supply(t)["summary"]["shortage"])

    def test_fractional_quantity_and_invalid_schema(self):
        t = self.case("R13")
        t["deliveries"][1].update(quantity=30.1)
        t["deliveries"][0].update(quantity=50.2)
        self.assertEqual(supply(t)["summary"]["shortage"], 39.7)
        t["deliveries"].append(dict(t["deliveries"][0]))
        with self.assertRaisesRegex(ValueError, "SUPPLY_DUPLICATE_ID"):
            supply(t)
        t.pop("demands")
        with self.assertRaisesRegex(ValueError, "SUPPLY_TABLES"):
            supply(t)
