"""Commercial acceptance cases. No Autodesk, network or user project dependencies."""
from copy import deepcopy
import csv
from io import BytesIO, StringIO
import json
import unittest

from examples.workbench.commercial import cases
from examples.workbench.trial import Samples
from servers.commercial_review import contracts, review
from servers.review_export import draft_csv, draft_workbook
from servers.reviews import Sources, public_result


TENDER = "tender_addendum_review"
BUY = "procurement_delivery_review"
QS = "qs_period_review"
PAY = "contract_period_review"
ADV = "site_advance_review"


def document(name):
    case = cases()[name]
    return case["assets"][case["args"]["source_id"]]


def evaluate(name, raw):
    args = {"source_id": "test-commercial"}
    sources = Sources(Samples({args["source_id"]: raw}))
    result = review(name, args, sources)
    result["trace"] = sources.trace(name, args)
    return result


def summary(name, raw):
    return evaluate(name, raw)["summary"]


class CommercialTest(unittest.TestCase):
    def test_examples_and_exports(self):
        suite = cases()
        self.assertEqual(set(suite), set(contracts()))
        self.assertEqual(len({case["args"]["source_id"] for case in suite.values()}), 5)
        for name, case in suite.items():
            with self.subTest(name=name):
                schema = contracts()[name][2]
                self.assertFalse(schema["additionalProperties"])
                self.assertEqual(schema["required"], ["source_id"])
                raw = document(name)
                result = evaluate(name, raw)
                self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
                self.assertEqual(result, evaluate(name, raw))
                self.assertEqual({k: result["summary"][k] for k in case["expect"]}, case["expect"])
                self.assertEqual(public_result(result)["status"], "hold")
                csv_data = draft_csv(result["rows"]).decode("utf-8-sig")
                self.assertEqual(len(list(csv.DictReader(StringIO(csv_data)))), len(result["rows"]))
                book = draft_workbook(result)
                if book:
                    import openpyxl
                    workbook = openpyxl.load_workbook(BytesIO(book), read_only=True)
                    try:
                        self.assertEqual(workbook["Đối chiếu"].max_row, len(result["rows"]) + 4)
                        self.assertEqual(workbook["Nguồn"]["C5"].value, result["trace"]["sources"][0]["sha256"])
                    finally:
                        workbook.close()

    def test_missing_sources_never_become_zero(self):
        for name, field, metric in ((TENDER, "addendum", "revised_vnd"), (BUY, "stock", "required"),
                                    (QS, "current", "accepted"), (PAY, "receipts", "received_vnd"),
                                    (PAY, "deductions", "proposal_vnd"), (ADV, "vouchers", "balance_vnd")):
            with self.subTest(field=field):
                raw = document(name)
                del raw[field]
                result = evaluate(name, raw)
                self.assertIsNone(result["summary"][metric])
                self.assertTrue(any(r["rule"] == field and r["outcome"] == "unknown" for r in result["rows"]))

    def test_reject_bad_headers_and_number_types(self):
        for value in ("2026-07-24", "2026-07-24T10:00", "2026-07-24T10:00+07:61"):
            raw = document(QS)
            raw["as_of"] = value
            with self.assertRaises(ValueError):
                evaluate(QS, raw)
        for value in (True, "500", -2, 0.123, 10**18):
            raw = document(TENDER)
            raw["rate"]["unit_price_vnd"] = value
            self.assertIsNone(summary(TENDER, raw)["revised_vnd"])
        for value in (True, "1e99", "-1", 1.25, "01.1", "0.1234567"):
            raw = document(QS)
            raw["current"]["cumulative"] = value
            self.assertIsNone(summary(QS, raw)["accepted"])

    def test_form_conflict_points_to_both_sources(self):
        result = evaluate(TENDER, document(TENDER))
        self.assertEqual({row["ref"] for row in result["rows"] if row["rule"] == "form_conflict"},
                         {"TH-02", "DDT-01"})

    def test_tender_revision_and_timezone(self):
        raw = document(TENDER)
        raw["addendum"]["deadline"] = "2026-07-24T09:59Z"
        result = evaluate(TENDER, raw)
        self.assertTrue(any(r["rule"] == "deadline" and r["outcome"] == "fail" for r in result["rows"]))
        raw["addendum"]["previous_revision"] = "unknown"
        self.assertIsNone(summary(TENDER, raw)["new_quantity"])

    def test_tender_procurement_link(self):
        raw = document(BUY)
        demand = evaluate(TENDER, document(TENDER))["data"]["requirement"]
        raw["demand"] = dict(demand, need_by="2026-07-30")
        self.assertEqual(summary(BUY, raw)["required"], 0)
        raw["deliveries"][0]["arrival"] = "2026-07-31"
        self.assertEqual(summary(BUY, raw)["required"], 85)

    def test_stock_and_delivery_reimport(self):
        raw = document(BUY)
        data = evaluate(BUY, raw)["data"]
        self.assertEqual(data["offers_vnd"], {"A": 26100000, "B": 25800000})
        self.assertEqual(data["stock_check"][0]["lot_id"], "LO-11")
        self.assertEqual(data["delivery_check"][0]["eligible_quantity"], 220)
        raw.update(stock=data["stock_check"] * 2, deliveries=data["delivery_check"] * 2)
        self.assertEqual(summary(BUY, raw)["required"], 600)
        raw["stock"][0]["available"] = 220
        self.assertIsNone(summary(BUY, raw)["required"])

    def test_ineligible_deliveries_and_conflict(self):
        for key, value in (("arrival", "2026-07-31"), ("arrival", "2026-07-23"), ("confirmed", False),
                           ("allocated", False), ("on_hold", True)):
            raw = document(BUY)
            raw["deliveries"][0][key] = value
            self.assertEqual(summary(BUY, raw)["required"], 820)
        raw["deliveries"].append(dict(raw["deliveries"][0], received=0))
        self.assertIsNone(summary(BUY, raw)["required"])

    def test_procurement_scope_and_ranking(self):
        for key, value in (("freight_vnd", None), ("tax_basis", "after_tax"), ("unit", "kg"),
                           ("pack", 0), ("arrival", "2026-07-31"), ("spec", "OTHER")):
            raw = document(BUY)
            raw["quotes"][0][key] = value
            result = summary(BUY, raw)
            self.assertEqual(result["required"], 600)
            self.assertIsNone(result["lowest_vendor"])
            self.assertIsNone(result["lowest_vnd"])
        raw = document(BUY)
        raw["quotes"][0]["freight_vnd"] = 600000
        self.assertIsNone(summary(BUY, raw)["lowest_vendor"])
        self.assertEqual(summary(BUY, raw)["difference_vnd"], 0)

    def test_pack_ceiling_and_exact_money(self):
        raw = document(BUY)
        raw["reserve"]["quantity"] = "0.001"
        result = evaluate(BUY, raw)
        self.assertEqual(result["summary"]["required"], "600.001")
        self.assertEqual(result["data"]["offers_vnd"]["B"], 606 * 43000)
        raw = document(TENDER)
        raw["rate"]["unit_price_vnd"] = 9007199254740993
        self.assertEqual(summary(TENDER, raw)["difference_vnd"], 25 * 9007199254740993)
        raw["addendum"]["quantity"] = "265.5"
        self.assertIsNone(summary(TENDER, raw)["revised_vnd"])

    def test_scope_and_revision_checks(self):
        for name, field, key, value, metric in (
                (TENDER, "rate", "applies_to", "R00", "revised_vnd"),
                (BUY, "stock", "spec", "DN150", "required"),
                (BUY, "stock", "date", "2026-07-23", "required"),
                (QS, "records", "unit", "m2", "accepted"),
                (QS, "records", "drawing_revision", "R01", "accepted"),
                (PAY, "current", "clause_revision", "R03", "proposal_vnd"),
                (PAY, "current", "period", "K4", "proposal_vnd"),
                (ADV, "vouchers", "party", "NV-10", "balance_vnd"),
                (ADV, "vouchers", "currency", "USD", "balance_vnd"),
                (ADV, "vouchers", "project", "OTHER", "balance_vnd"),
                (ADV, "vouchers", "date", "2026-07-25", "balance_vnd")):
            with self.subTest(field=field, key=key):
                raw = document(name)
                row = raw[field][0] if isinstance(raw[field], list) else raw[field]
                row[key] = value
                self.assertIsNone(summary(name, raw)[metric])

    def test_records_repeat_and_partial_confirmation(self):
        raw = document(QS)
        raw["records"].append(deepcopy(raw["records"][0]))
        self.assertEqual(summary(QS, raw)["accepted"], 16)
        raw["records"][-1]["quantity"] = 5
        self.assertIsNone(summary(QS, raw)["accepted"])
        raw["records"].pop()
        raw["records"][0]["accepted"] = False
        self.assertIsNone(summary(QS, raw)["accepted"])
        raw["current"]["cumulative"] = 46
        self.assertEqual(summary(QS, raw)["accepted"], 6)

    def test_cumulative_reduction_requires_confirmed_correction(self):
        raw = document(QS)
        raw["records"] = []
        raw["current"]["cumulative"] = 38
        self.assertIsNone(summary(QS, raw)["accepted"])
        raw["correction"] = dict(raw["current"], ref="DC-01", decrease=2, confirmed=True, previous_ref="KL-04")
        self.assertEqual(summary(QS, raw)["accepted"], -2)
        raw["correction"]["confirmed"] = False
        self.assertIsNone(summary(QS, raw)["accepted"])

    def test_qs_to_contract_two_versions(self):
        raw = document(PAY)
        self.assertEqual(raw["qs"], document(QS))
        raw["qs"]["records"][1]["quantity"] = 5
        self.assertIsNone(summary(PAY, raw)["proposal_vnd"])
        raw["qs"]["current"]["cumulative"] = 55
        self.assertEqual(summary(PAY, raw)["qs_vnd"], 30000000)
        self.assertIsNone(summary(PAY, raw)["proposal_vnd"])
        raw["current"]["certified_vnd"] = 2398000000
        self.assertEqual(summary(PAY, raw)["proposal_vnd"], 413000000)
        raw["qs"]["project"] = "OTHER"
        self.assertIsNone(summary(PAY, raw)["proposal_vnd"])

    def test_early_certificate_rejects_later_qs_and_each_later_record(self):
        raw = document(PAY)
        raw["current"]["date"] = "2026-07-01"
        for align_other_sources in (False, True):
            with self.subTest(align_other_sources=align_other_sources):
                if align_other_sources:
                    for row in (raw["deductions"], raw["receipts"][0], raw["rate"]):
                        row["date"] = raw["current"]["date"]
                doc = evaluate(PAY, raw)
                rejected = {r["subject"] for r in doc["rows"] if r["rule"] == "qs_link" and r["outcome"] == "fail"}
                self.assertEqual(rejected, {"BB-11", "BB-14", "QS-05"})
                self.assertIsNone(doc["summary"]["proposal_vnd"])
                self.assertIsNone(doc["summary"]["qs_vnd"])
                self.assertEqual(doc["summary"]["received_vnd"], 200000000 if align_other_sources else None)

    def test_linked_qs_dates_and_rate_must_support_certificates(self):
        for field, date in (("previous", "2026-07-01"), ("current", "2026-07-25"),
                            ("drawing", "2026-07-25"), ("measurement", "2026-07-25"),
                            ("qs", "2026-07-23"), ("rate", "2026-07-25")):
            with self.subTest(field=field):
                raw = document(PAY)
                raw["as_of"] = raw["qs"]["as_of"] = "2026-07-26T17:00:00+07:00"
                row = raw[field] if field in ("qs", "rate") else raw["qs"][field]
                row["date"] = date
                result = summary(PAY, raw)
                self.assertIsNone(result["proposal_vnd"])
                self.assertIsNone(result["qs_vnd"])
                self.assertEqual(result["received_vnd"], 200000000)

    def test_earlier_qs_close_does_not_authorize_overlap(self):
        raw = document(PAY)
        raw["qs"]["previous"]["date"] = "2026-06-29"
        self.assertEqual(summary(PAY, raw)["proposal_vnd"], 415000000)
        raw["qs"]["records"][0]["date"] = "2026-06-30"
        self.assertEqual(summary(QS, raw["qs"])["accepted"], 16)
        self.assertIsNone(summary(PAY, raw)["proposal_vnd"])
        raw["qs"]["records"][0]["date"] = "2026-07-11"
        raw["qs"]["correction"] = dict(raw["qs"]["current"], ref="DC-01", date="2026-06-30",
                                       decrease=1, confirmed=True, previous_ref="KL-04")
        raw["qs"]["current"]["cumulative"] = 55
        raw["current"]["certified_vnd"] = 2398000000
        self.assertEqual(summary(QS, raw["qs"])["accepted"], 15)
        self.assertIsNone(summary(PAY, raw)["proposal_vnd"])
        raw["qs"]["correction"]["date"] = "2026-07-01"
        self.assertEqual(summary(PAY, raw)["proposal_vnd"], 413000000)

    def test_missing_notice_basis_and_pending_event(self):
        raw = document(PAY)
        del raw["events"][0]["notice_basis"]
        result = evaluate(PAY, raw)
        self.assertIsNone(result["data"]["events"][0]["notice_due"])
        self.assertEqual(result["summary"]["proposal_vnd"], 415000000)
        raw["events"][0]["included"] = True
        self.assertIsNone(summary(PAY, raw)["proposal_vnd"])

    def test_certificate_must_follow_included_event_and_precede_register(self):
        raw = document(PAY)
        raw["as_of"] = raw["qs"]["as_of"] = "2026-07-26T17:00:00+07:00"
        raw["events"][0].update(included=True, approved=True, date="2026-07-25")
        doc = evaluate(PAY, raw)
        self.assertIsNone(doc["summary"]["proposal_vnd"])
        self.assertTrue(any(r["rule"] == "events" and r["outcome"] == "fail" for r in doc["rows"]))
        raw["events"][0]["date"] = "2026-07-24"
        self.assertEqual(summary(PAY, raw)["proposal_vnd"], 415000000)
        raw["date"] = "2026-07-23"
        self.assertIsNone(summary(PAY, raw)["proposal_vnd"])

    def test_adjustments_and_receipts(self):
        raw = document(PAY)
        adj = dict(raw["receipts"][0], ref="PL-08", amount_vnd=500000, direction="subtract", basis="PL-08")
        raw["adjustments"] = [adj, deepcopy(adj)]
        raw["receipts"] *= 2
        result = summary(PAY, raw)
        self.assertEqual(result["received_vnd"], 200000000)
        self.assertEqual(result["proposal_vnd"], 414500000)
        raw["receipts"][0]["confirmed"] = False
        self.assertEqual(summary(PAY, raw)["received_vnd"], 0)
        adj["confirmed"] = False
        self.assertIsNone(summary(PAY, raw)["proposal_vnd"])

    def test_receipt_date_requires_open_left_closed_right_period(self):
        for date, valid in (("2026-06-29", False), ("2026-06-30", False), ("2026-07-01", True),
                            ("2026-07-24", True), ("2026-07-25", False)):
            with self.subTest(date=date):
                raw = document(PAY)
                raw["as_of"] = raw["qs"]["as_of"] = "2026-07-26T17:00:00+07:00"
                raw["receipts"][0]["date"] = date
                doc = evaluate(PAY, raw)
                self.assertEqual(doc["summary"]["received_vnd"], 200000000 if valid else None)
                self.assertEqual(doc["summary"]["proposal_vnd"], 415000000)
                rows = [r for r in doc["rows"] if r["rule"] == "receipts"]
                self.assertEqual([(r["subject"], r["date"], r["outcome"]) for r in rows],
                                 [("PT-05", date, "info" if valid else "fail")])
                self.assertEqual(rows[0].get("received_vnd"), 200000000 if valid else None)

    def test_receipt_conflict_across_dates_or_periods(self):
        for conflict in ({"date": "2026-06-30"}, {"period": "K4"}, {"date": "2026-07-01"}):
            with self.subTest(conflict=conflict):
                raw = document(PAY)
                raw["receipts"].append(dict(raw["receipts"][0], **conflict))
                result = evaluate(PAY, raw)
                self.assertIsNone(result["summary"]["received_vnd"])
                self.assertEqual(result["summary"]["proposal_vnd"], 415000000)
                rows = [r for r in result["rows"] if r["rule"] == "receipts"]
                self.assertEqual([(r["outcome"], r["duplicate_lines"]) for r in rows], [("fail", [1, 2])])

    def test_distinct_receipts_same_amount_and_partial_conflict(self):
        raw = document(PAY)
        raw["receipts"].append(dict(raw["receipts"][0], ref="PT-06"))
        self.assertEqual(summary(PAY, raw)["received_vnd"], 400000000)
        raw["receipts"][1]["date"] = "2026-06-29"
        result = evaluate(PAY, raw)
        self.assertIsNone(result["summary"]["received_vnd"])
        self.assertEqual([(r["subject"], r["outcome"]) for r in result["rows"] if r["rule"] == "receipts"],
                         [("PT-05", "info"), ("PT-06", "fail")])

    def test_missing_or_ambiguous_certificates_do_not_define_a_period(self):
        for conflict in ({"date": "2026-07-24"}, {"date": "2026-07-25"}, {"ref": "XN-05"}, None):
            with self.subTest(conflict=conflict):
                raw = document(PAY)
                raw["as_of"] = raw["qs"]["as_of"] = "2026-07-26T17:00:00+07:00"
                if conflict is None:
                    del raw["previous"]
                    raw["receipts"] = []
                else:
                    raw["previous"].update(conflict)
                doc = evaluate(PAY, raw)
                for metric in ("received_vnd", "change_vnd", "proposal_vnd"):
                    self.assertIsNone(doc["summary"][metric])
                self.assertFalse(any(r["rule"] == "receipts" and r["outcome"] == "info" for r in doc["rows"]))
                line = next(r for r in doc["rows"] if r["rule"] == "period_value")
                self.assertEqual(line["previous_vnd"], 1900000000 if conflict else None)
                self.assertEqual(line["current_vnd"], 2400000000)

    def test_payment_deductions_and_adjustments_must_apply_in_period(self):
        for table in ("deductions", "adjustments"):
            with self.subTest(table=table):
                raw = document(PAY)
                raw["adjustments"] = [dict(raw["receipts"][0], ref="PL-08", direction="add", basis="PL-08")]
                row = raw["deductions"] if table == "deductions" else raw["adjustments"][0]
                row["date"] = "2026-06-30"
                doc = evaluate(PAY, raw)
                self.assertEqual(doc["summary"]["received_vnd"], 200000000)
                self.assertIsNone(doc["summary"]["proposal_vnd"])
                self.assertTrue(any(r["rule"] == table and r["outcome"] == "fail" for r in doc["rows"]))

    def test_advance_pending_does_not_reduce_balance(self):
        for field in ("confirmed", "invoice_no", "seller_tax_id"):
            raw = document(ADV)
            del raw["vouchers"][1][field]
            result = summary(ADV, raw)
            self.assertEqual(result["balance_vnd"], 26000000)
            self.assertEqual(result["pending_vnd"], 24000000)
            self.assertEqual(result["unexplained_vnd"], 2000000)

    def test_repeated_voucher_and_invoice(self):
        raw = document(ADV)
        raw["vouchers"].append(deepcopy(raw["vouchers"][1]))
        self.assertEqual(summary(ADV, raw)["balance_vnd"], 5000000)
        raw["vouchers"][-1].update(ref="HD-09", invoice_series="ky-a")
        result = evaluate(ADV, raw)
        self.assertIsNone(result["summary"]["balance_vnd"])
        self.assertEqual(sum(row["outcome"] == "fail" for row in result["rows"]), 2)

    def test_receivable_must_be_contemporaneous_with_closing_balance(self):
        for when in ("2026-06-01", "2026-07-23", "2026-07-24"):
            raw = document(ADV)
            raw["receivable"]["date"] = when
            doc = evaluate(ADV, raw)
            self.assertEqual(doc["summary"]["balance_vnd"], 5000000)
            ledger = next(row for row in doc["rows"] if row["rule"] == "receivable")
            self.assertEqual(ledger["outcome"], "pass" if when == raw["date"] else "fail")
            self.assertEqual("difference_vnd" in ledger, when == raw["date"])
        raw["date"] = "2026-07-23"
        self.assertIsNone(summary(ADV, raw)["balance_vnd"])
