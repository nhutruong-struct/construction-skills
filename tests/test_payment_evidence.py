"""Check event dates, receipt allocation, credits and independent cash records in memory."""
from copy import deepcopy
import unittest

from examples.workbench.payment_evidence import cases, events, materials, returned
from servers.payment_evidence import review
from servers.storage import encode


HEADER = dict(scope="B", project="DEMO", as_of="2026-07-31")


def timeline(tables, cutoff="2026-07-31"):
    return review("R15", dict(HEADER, as_of=cutoff), tables)


def invoice(tables):
    return review("R16", HEADER, tables)


def split():
    t = materials()
    first = t["invoices"][0]
    first.update(quantity=70, amount_vnd=26_600_000)
    t["invoices"].append(dict(first, id="IN-3", invoice_id="INV-03", quantity=20, amount_vnd=7_600_000))
    t["allocations"][1].update(quantity=10)
    t["allocations"].append(dict(t["allocations"][1], id="A4", allocation_id="AL-04",
                                 invoice_id="INV-03", quantity=20))
    return t


def two_lines():
    t = materials()
    first = t["invoices"][0]
    first.update(quantity=60, amount_vnd=22_800_000)
    t["invoices"].append(dict(first, id="IN-4", invoice_id="INV-04", quantity=30, amount_vnd=11_400_000))
    t["allocations"][1].update(invoice_id="INV-04")
    return t


class PaymentEvidence(unittest.TestCase):
    def test_read_only_cases_real_references_and_independent_lines(self):
        for code, spec in cases().items():
            for stage in ("base", "invalid", "revised"):
                with self.subTest(role=code, stage=stage):
                    tables, expected = spec[stage]
                    saved = encode(tables)
                    result = review(code, HEADER, tables)
                    self.assertEqual(encode(tables), saved)
                    held = []
                    for path, expected_value in expected.items():
                        node = result
                        for step in path.split("."):
                            node = node[int(step)] if step.isdecimal() else node[step]
                        self.assertEqual(node, expected_value, path)
                    for row in result["rows"]:
                        self.assertTrue(row["recipient"] and row["links"])
                        for table, key in row["links"]:
                            self.assertIn(key, {v["id"] for v in tables[table]})
                        if row["outcome"] != "pass":
                            held.append(row["subject"])
                    self.assertEqual(held, [spec["key"]] if stage == "invalid" else [])
                    self.assertEqual(result["rows"][1]["outcome"], "pass")

    def test_elapsed_time_uses_receipt_not_issue_or_book_dates(self):
        t = cases()["R15"]["revised"][0]
        row = timeline(t)["data"]["timeline"][0]
        self.assertEqual([row[k] for k in ("issued_on", "received_on", "recorded_on", "responded_on",
                                         "receipt_recorded_on", "elapsed_days")],
                         ["2026-07-01", "2026-07-02", "2026-07-04", "2026-07-05", "2026-07-06", 3])
        t["receipts"][0]["received_on"] = "2026-07-03"
        self.assertEqual(timeline(t)["data"]["timeline"][0]["elapsed_days"], 2)
        t["receipts"][0]["recorded_on"] = "2026-08-01"
        self.assertEqual(timeline(t)["summary"]["dated"], 2)
        self.assertEqual(timeline(t, "2026-08-01")["summary"]["dated"], 3)

    def test_notices_and_rules_do_not_supply_missing_receipt_dates(self):
        for name, change in (("receipts", dict(received_on=None)), ("receipts", dict(received_on="2026-07-04")),
                             ("receipts", dict(instruction_issue="B")), ("receipts", dict(confirm=False, confirmed=1)),
                             ("responses", dict(notice_issue="B")), ("responses", dict(notice_id="NT-2")),
                             ("responses", dict(recorded_on="2026-07-04")), ("notices", dict(contract_id="other")),
                             ("events", dict(page=True)), ("diary", dict(work_id=""))):
            t = events()
            t[name][0].update(change)
            doc = timeline(t)
            self.assertEqual(doc["summary"]["dated"], 2, (name, change))
            self.assertIsNone(doc["data"]["timeline"][0]["elapsed_days"])
        t = events()
        t["receipts"].append(dict(t["receipts"][0], id="RC-1B", channel="C02"))
        self.assertEqual(timeline(t)["summary"]["dated"], 2)
        t = events()
        t["receipts"][0]["proof"] = t["receipts"][1]["proof"]
        self.assertEqual(timeline(t)["summary"]["dated"], 1)

    def test_calendar_working_days_require_a_confirmed_day_list(self):
        t = events()
        t["rules"][0]["basis"] = "working_days"
        self.assertEqual([r["elapsed_days"] for r in timeline(t)["rows"]], [1, 1, 0])
        t["calendar"].pop(0)
        self.assertEqual([r["elapsed_days"] for r in timeline(t)["rows"]], [None, None, 0])
        t["rules"][0]["basis"] = "unspecified"
        self.assertEqual(timeline(t)["summary"]["dated"], 0)

    def test_unallocated_quantity_does_not_identify_a_receipt(self):
        d = invoice(cases()["R16"]["invalid"][0])["data"]
        line = d["lines"][0]
        self.assertEqual((line["received"], line["invoiced"], line["balance"], line["allocated"]),
                         (100, 90, 10, None))
        self.assertEqual([r["remaining"] for r in d["receipts"]], [None, None, 0])
        self.assertEqual(d["lines"][1]["unit"], "ea")
        self.assertIsNone(d["lines"][1]["paid_vnd"])

    def test_many_to_many_limits_on_both_sides(self):
        t = split()
        line = invoice(t)["data"]["lines"][0]
        self.assertEqual((line["invoice_vnd"], line["allocated"], line["paid_vnd"]), (34_200_000, 90, 20_000_000))
        self.assertEqual([r["remaining"] for r in invoice(t)["data"]["receipts"][:2]], [0, 10])
        for q1, q2, q3 in ((61, 9, 20), (60, 11, 19), (60, 9, 20)):
            t = split()
            for i, qty in ((0, q1), (1, q2), (3, q3)):
                t["allocations"][i]["quantity"] = qty
            row = invoice(t)["rows"][0]
            self.assertIsNone(row["allocated"])
            self.assertEqual(row["balance"], 10)
            self.assertEqual(row["paid_vnd"], 20_000_000)

    def test_no_duplicate_invoice_payment_or_allocation(self):
        t = materials()
        for field in ("receipts", "invoices", "allocations", "payments"):
            t[field].append(dict(t[field][0], id="COPY"))
        doc = invoice(t)
        self.assertEqual(doc["summary"]["duplicates"], 4)
        line = doc["rows"][0]
        self.assertEqual((line["received"], line["invoiced"], line["allocated"], line["paid_vnd"]),
                         (100, 90, 90, 20_000_000))
        t["payments"][-1]["amount_vnd"] = 21_000_000
        self.assertIsNone(invoice(t)["rows"][0]["paid_vnd"])
        t["invoices"][-1].update(quantity=91, amount_vnd=34_580_000)
        self.assertIsNone(invoice(t)["rows"][0]["invoiced"])
        t = materials()
        t["allocations"].append(dict(t["allocations"][0], id="COPY", allocation_id="AL-99"))
        self.assertIsNone(invoice(t)["rows"][0]["allocated"])

    def test_return_is_not_a_credit_or_a_refund(self):
        for t, expected in ((materials(), (100, 90, 10, 34_200_000, 0)),
                            (returned(), (60, 90, -30, 34_200_000, 0)),
                            (returned(adjusted=True), (60, 60, 0, 22_800_000, -11_400_000))):
            result = invoice(t)
            line = result["rows"][0]
            self.assertEqual(tuple(line[k] for k in ("net_received", "invoiced", "balance", "invoice_vnd",
                                                     "adjustment_vnd")), expected)
            self.assertEqual(line["paid_vnd"], 20_000_000)
            self.assertEqual(result["data"]["payments"][0]["payment_id"], "PAY-01")
        t = returned()
        self.assertEqual(invoice(t)["rows"][0]["outcome"], "fail")
        t["returns"][0].update(quantity=41)
        self.assertIsNone(invoice(t)["rows"][0]["net_received"])

    def test_credit_and_receipts_must_refer_to_exact_lines(self):
        for field, change in (("adjustments", dict(invoice_revision="B")), ("returns", dict(receipt_revision="X")),
                              ("returns", dict(returned_on="2026-07-11")), ("receipts", dict(received_on="2026-08-01")),
                              ("receipts", dict(store="K2")), ("invoices", dict(quantity=False)),
                              ("invoices", dict(unit="kg")), ("invoices", dict(spec="DN125")),
                              ("allocations", dict(order_issue="old")), ("allocations", dict(quantity=-1)),
                              ("allocations", dict(receipt_id="GR-03")), ("allocations", dict(invoice_line="02"))):
            t = returned(adjusted=True)
            t[field][0].update(change)
            first, other = invoice(t)["rows"]
            self.assertIsNone(first["allocated"], (field, change))
            self.assertEqual(other["outcome"], "pass")

    def test_amount_and_payment_are_independent_of_quantity(self):
        for name, change in (("invoices", dict(amount_vnd=1)), ("invoices", dict(unit_price_vnd=379999)),
                             ("invoices", dict(currency="USD")), ("adjustments", dict(amount_vnd=True))):
            t = returned(adjusted=True)
            t[name][0].update(change)
            line = invoice(t)["rows"][0]
            self.assertEqual((line["allocated"], line["invoice_vnd"], line["paid_vnd"]), (60, None, 20_000_000))
        for change in (None, dict(confirmed=1), dict(invoice_id="INV-02"), dict(paid_on="2026-07-10"),
                       dict(amount_vnd=True), dict(currency="USD")):
            t = materials()
            if change is None:
                t["payments"].clear()
            else:
                t["payments"][0].update(change)
            line = invoice(t)["rows"][0]
            self.assertIsNone(line["paid_vnd"])
            self.assertEqual((line["allocated"], line["invoice_vnd"]), (90, 34_200_000))

    def test_overpayment_remains_visible_on_the_specific_invoice_line(self):
        t = two_lines()
        first = invoice(t)["rows"][0]
        self.assertEqual((first["outcome"], first["paid_vnd"], first["payment_overages"]), ("pass", 20_000_000, []))
        t["payments"][0].update(invoice_id="INV-04", amount_vnd=12_000_000)
        t["payments"].append(dict(t["payments"][0], id="PAY-02", payment_id="PAY-02", amount_vnd=8_000_000))
        t["invoices"].append(dict(t["invoices"][-1], id="COPY-INVOICE"))
        t["payments"].append(dict(t["payments"][1], id="COPY-CASH"))
        result = invoice(t)
        first, other = result["rows"]
        self.assertEqual((first["outcome"], first["paid_vnd"], first["invoice_vnd"], first["allocated"]),
                         ("warning", 20_000_000, 34_200_000, 90))
        self.assertEqual(first["payment_overages"], [dict(invoice_id="INV-04", invoice_line="01", invoice_revision="A",
                                                          invoice_vnd=11_400_000, paid_vnd=20_000_000, excess_vnd=8_600_000)])
        self.assertIn("PAYMENT_OVER_INVOICE", first["issues"])
        self.assertEqual(other["outcome"], "pass")
        self.assertEqual(result["summary"]["duplicates"], 2)
        self.assertEqual({r["payment_id"] for r in result["data"]["payments"]}, {"PAY-01", "PAY-02"})

    def test_credit_changes_the_invoice_limit_while_goods_return_does_not(self):
        t = two_lines()
        good = {k: v for k, v in t["receipts"][0].items() if k not in ("id", "received_on", "delivery_id")}
        t["returns"].append(dict(good, id="RT-04", return_id="RT-04", return_line="01", quantity=10,
                                 returned_on="2026-07-17"))
        first = invoice(t)["rows"][0]
        self.assertEqual((first["net_received"], first["invoice_vnd"], first["paid_vnd"], first["payment_overages"]),
                         (90, 34_200_000, 20_000_000, []))
        t["adjustments"].append(dict(t["invoices"][0], id="CR-04", adjustment_id="CR-04", adjustment_line="01",
                                     direction="credit", quantity=10, amount_vnd=3_800_000, issued_on="2026-07-18"))
        t["allocations"][0].update(quantity=50, allocated_on="2026-07-19")
        result = invoice(t)
        first = result["rows"][0]
        self.assertEqual((first["outcome"], first["net_received"], first["invoice_vnd"], first["paid_vnd"], first["balance"]),
                         ("warning", 90, 30_400_000, 20_000_000, 10))
        self.assertEqual(first["payment_overages"][0]["invoice_id"], "INV-01")
        self.assertEqual(first["payment_overages"][0]["excess_vnd"], 1_000_000)
        self.assertEqual(result["data"]["payments"][0]["payment_id"], "PAY-01")

    def test_countable_ea_requires_whole_numbers_and_m_allows_fractions(self):
        for field in ("orders", "receipts", "invoices", "allocations"):
            with self.subTest(field=field):
                t = materials()
                item, = [r for r in t[field] if r["line_id"] == "L02"]
                item["quantity"] = 1.5
                if field == "invoices":
                    item["amount_vnd"] = 750_000
                other, valve = invoice(t)["rows"]
                self.assertEqual(other["outcome"], "pass")
                self.assertEqual(valve["outcome"], "unknown")
                self.assertIn("INVOICE_QUANTITY", valve["issues"])
        t = materials()
        t["invoices"][0].update(quantity=90.5, amount_vnd=34_390_000)
        t["allocations"][1].update(quantity=30.5)
        first = invoice(t)["rows"][0]
        self.assertEqual((first["outcome"], first["allocated"], first["balance"]), ("pass", 90.5, 9.5))

    def test_source_integrity_and_scope(self):
        t = materials()
        t["invoices"][0]["scope"] = "OTHER"
        with self.assertRaisesRegex(ValueError, "EVIDENCE_SCOPE"):
            invoice(t)
        t = events()
        t["receipts"].append(deepcopy(t["receipts"][0]))
        with self.assertRaisesRegex(ValueError, "EVIDENCE_DUPLICATE_ID"):
            timeline(t)
