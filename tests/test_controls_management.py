"""Offline checks for the site, document and cost reviews and their cross-team handoffs."""
from copy import deepcopy
import csv
from io import BytesIO, StringIO
import json
import unittest

from examples.workbench import management
from examples.workbench.trial import Samples
from servers import controls_management, reviews
from servers.review_export import draft_csv, draft_workbook


SITE = "site_shift_review"
RFI = "rfi_revision_review"
PM = "project_forecast_review"


def source(case):
    return case["assets"][case["args"]["source_id"]]


def result(name, case):
    ctx = reviews.Sources(Samples(case["assets"]))
    doc = controls_management.review(name, case["args"], ctx)
    return {**doc, "trace": ctx.trace(name, case["args"])}


class ManagementTests(unittest.TestCase):
    def test_cases_and_round_trip(self):
        suite = management.cases()
        self.assertEqual(suite.keys(), controls_management.contracts().keys())
        for name, case in suite.items():
            with self.subTest(tool=name):
                schema = controls_management.contracts()[name][2]
                self.assertEqual(schema["required"], ["source_id"])
                self.assertFalse(schema["additionalProperties"])
                doc = result(name, case)
                self.assertEqual(doc, result(name, case))
                self.assertEqual(doc, json.loads(json.dumps(doc, allow_nan=False)))
                self.assertEqual(case["expect"], {key: doc["summary"][key] for key in case["expect"]})
                self.assertEqual(reviews.public_result(doc)["status"], "hold")
                records = csv.DictReader(StringIO(draft_csv(doc["rows"]).decode("utf-8-sig")))
                self.assertEqual(len(list(records)), len(doc["rows"]))
                book = draft_workbook(doc)
                if book:
                    from openpyxl import load_workbook
                    wb = load_workbook(BytesIO(book), read_only=True)
                    try:
                        self.assertEqual(wb["Đối chiếu"].max_row, len(doc["rows"]) + 4)
                        self.assertEqual(wb["Nguồn"].max_row, len(doc["trace"]["sources"]) + 4)
                    finally:
                        wb.close()

    def test_site_touching_times_and_machine(self):
        case = management.cases()[SITE]
        first, second, third = source(case)["slots"]
        second["start"] = first["end"]
        self.assertEqual(result(SITE, case)["summary"]["conflicts"], 0)
        first["machine_id"] = third["machine_id"] = "MX-17"
        doc = result(SITE, case)
        self.assertEqual(doc["summary"]["conflicts"], 1)
        self.assertEqual(doc["data"]["conflicts"][0]["resources"], {"machine_id": "MX-17"})
        self.assertEqual(doc["summary"]["independent"], 1)

    def test_site_duplicate_registration(self):
        case = management.cases()[SITE]
        slots = source(case)["slots"]
        slots.append(deepcopy(slots[0]))
        self.assertEqual(result(SITE, case)["summary"]["conflicts"], 1)
        slots[-1]["crew_id"] = "OTHER"
        self.assertIsNone(result(SITE, case)["summary"]["conflicts"])

    def test_site_records_and_wrong_revision(self):
        case = management.cases()[SITE]
        raw = source(case)
        raw["handovers"][2]["drawing_revision"] = "R02"
        del raw["logs"][1]["record_id"]
        doc = result(SITE, case)
        self.assertEqual(doc["summary"]["missing_handovers"], 2)
        self.assertEqual(doc["summary"]["independent"], 0)
        self.assertEqual(doc["data"]["slots"][1]["reported"], 14)
        self.assertIsNone(doc["data"]["slots"][1]["accepted"])

    def test_site_invalid_time_or_quantity(self):
        case = management.cases()[SITE]
        raw = source(case)
        raw["slots"][0]["end"] = "2026-07-24T08:00"
        raw["logs"][2]["accepted"] = 20
        doc = result(SITE, case)
        self.assertIsNone(doc["summary"]["conflicts"])
        self.assertIsNone(doc["data"]["slots"][-1]["accepted"])
        raw["end"] = raw["start"]
        with self.assertRaises(ValueError):
            result(SITE, case)

    def test_site_inspection_requires_allocation(self):
        case = management.cases()[SITE]
        logs = source(case)["logs"]
        logs[0]["record_id"] = logs[1]["record_id"]
        doc = result(SITE, case)
        self.assertEqual([row["accepted"] for row in doc["data"]["slots"]], [None, None, 10])
        self.assertEqual(sum(row["rule"] == "record_duplicate" for row in doc["rows"]), 2)

    def test_linked_shift_replays_sources(self):
        case = management.linked_shift()
        doc = result(SITE, case)
        self.assertEqual(case["expect"], {key: doc["summary"][key] for key in case["expect"]})
        linked = {r["source_id"]: r for r in doc["data"]["linked"]}
        self.assertEqual(linked["demo-crew-tools"]["tools"], ["MC-6"])
        self.assertEqual(linked["demo-site-output"]["next_shift"][0]["quantity"], 15)
        self.assertEqual(linked["demo-site-output"]["qa_queue"][0]["quantity"], 15)
        self.assertEqual(linked["demo-site-hse"]["observations"], ["H02", "H03"])
        self.assertEqual(linked["demo-management-machine"]["summary"]["trips"], 18)
        self.assertEqual(linked["demo-management-machine"]["summary"]["work_hours"], 5)
        self.assertGreater(len(doc["trace"]["sources"]), len(linked))
        case["assets"]["demo-management-machine"]["safety_alert"] = True
        doc = result(SITE, case)
        self.assertTrue(any(row.get("source_rule") == "EQUIPMENT_SAFETY" for row in doc["rows"]))

    def test_linked_scope_mismatch_keeps_hold(self):
        case = management.linked_shift()
        source(case)["links"][0]["shift"] = "OTHER"
        doc = result(SITE, case)
        self.assertEqual(doc["summary"]["linked_sources"], 4)
        self.assertEqual(doc["summary"]["independent"], 0)

    def test_emergency_overrides_usual_report(self):
        case = management.linked_shift()
        case["assets"]["demo-site-hse"]["emergency_active"] = True
        for flag in (False, True):
            source(case)["emergency_active"] = flag
            doc = result(SITE, case)
            self.assertTrue(doc["summary"]["emergency_blocked"])
            self.assertIsNone(doc["summary"]["conflicts"])
            self.assertNotIn("slots", doc["data"])

    def test_rfi_revisions_not_overwritten(self):
        case = management.rfi_case()
        raw = source(case)
        doc = result(RFI, case)
        current = doc["data"]["open_items"][0]
        self.assertEqual(current["issue_revision"], "R03")
        self.assertIsNone(current["response_ref"])
        self.assertIsNone(current["due"])
        self.assertEqual(doc["data"]["register"][0]["due"], "2026-07-22")
        raw["minutes"][0]["confirmed"] = True
        self.assertEqual(result(RFI, case)["summary"]["open_items"], 1)
        raw["responses"].append(dict(raw["responses"][0], issue_revision="R03", ref="PH-03", date="2026-07-24"))
        self.assertEqual(result(RFI, case)["summary"]["open_items"], 1)
        raw["responses"][-1]["transmittal"] = "PC-03"
        self.assertEqual(result(RFI, case)["summary"]["open_items"], 0)

    def test_rfi_conflicting_duplicates_and_early_response(self):
        case = management.rfi_case()
        rows = source(case)["responses"]
        rows.append(deepcopy(rows[0]))
        self.assertEqual(result(RFI, case)["summary"]["answered"], 1)
        rows[-1]["answer"] = "Khác nội dung."
        self.assertEqual(result(RFI, case)["summary"]["answered"], 0)
        rows.pop()
        rows[0]["date"] = "2026-07-16"
        doc = result(RFI, case)
        self.assertEqual(doc["summary"]["answered"], 0)
        self.assertEqual(doc["summary"]["overdue"], 1)

    def test_rfi_missing_transfer_and_submittal(self):
        case = management.rfi_case()
        raw = source(case)
        raw["issues"][0]["kind"] = "submittal"
        self.assertEqual(result(RFI, case)["summary"]["answered"], 1)
        del raw["transfers"]
        doc = result(RFI, case)
        self.assertEqual(doc["summary"]["open_items"], 2)
        self.assertTrue(all(row["due"] is None for row in doc["data"]["open_items"]))

    def test_indicator_handoff_changes_only_pm_decision(self):
        case = management.forecast_case(permit=True)
        doc = result(PM, case)
        self.assertEqual(doc["data"]["decisions"][1]["difference"], 60)
        self.assertEqual(doc["data"]["decisions"][1]["unit"], "m2")
        case["assets"]["demo-management-rfi"]["issues"][1]["value"] = 4820
        updated = result(PM, case)
        self.assertEqual(updated["data"]["decisions"][1]["difference"], 0)
        self.assertEqual(updated["summary"], doc["summary"])
        self.assertNotEqual(updated["trace"], doc["trace"])

    def test_forecast_two_periods_and_cash(self):
        case = management.forecast_case()
        contract = case["assets"]["demo-contract"]
        contract["qs"]["records"][1]["quantity"] = 5
        self.assertIsNone(result(PM, case)["summary"]["forecast_vnd"])
        contract["qs"]["current"]["cumulative"] = 55
        contract["current"]["certified_vnd"] = 2398000000
        doc = result(PM, case)
        self.assertEqual(doc["summary"]["forecast_vnd"], 10498000000)
        self.assertEqual(doc["data"]["contract_change"]["summary"]["proposal_vnd"], 413000000)
        contract["receipts"][0]["amount_vnd"] = 300000000
        after = result(PM, case)
        self.assertEqual(after["summary"], doc["summary"])
        self.assertEqual(after["data"]["contract_change"]["summary"]["received_vnd"], 300000000)
        case["assets"]["demo-advance"]["vouchers"][1]["amount_vnd"] = 20000000
        self.assertEqual(result(PM, case)["summary"]["forecast_vnd"], 10497000000)

    def test_forecast_period_and_basis_isolation(self):
        for table, key, value in (("remaining", "cutoff", "2026-07-12"), ("actuals", "period", "K4"),
                                  ("actuals", "tax_basis", "after_tax"), ("commitments", "package", "B"),
                                  ("actuals", "currency", "USD"), ("actuals", "amount_vnd", True)):
            case = management.forecast_case()
            source(case)[table][0][key] = value
            self.assertIsNone(result(PM, case)["summary"]["forecast_vnd"])
        for key in ("demo-advance", "demo-contract"):
            case = management.forecast_case()
            case["assets"][key]["project"] = "OTHER"
            self.assertIsNone(result(PM, case)["summary"]["forecast_vnd"])

    def test_forecast_cost_identity(self):
        case = management.forecast_case()
        raw = source(case)
        raw["changes"][0]["cost_id"] = "PO-01"
        raw["changes"] *= 2
        raw["actuals"] *= 2
        self.assertEqual(result(PM, case)["summary"]["scenario_vnd"], 10500000000)
        raw["commitments"][0].update(cost_id="PO-02", included=False)
        self.assertEqual(result(PM, case)["summary"]["forecast_vnd"], 11000000000)
        raw["actuals"].append(dict(raw["actuals"][1], cost_id="SAME-SOURCE"))
        self.assertIsNone(result(PM, case)["summary"]["forecast_vnd"])

    def test_forecast_missing_table_localizes_unknowns(self):
        case = management.forecast_case()
        del source(case)["changes"]
        doc = result(PM, case)
        self.assertIsNone(doc["summary"]["scenario_vnd"])
        self.assertEqual(doc["summary"]["forecast_vnd"], 10500000000)
        source(case)["budget"]["approved"] = False
        self.assertIsNone(result(PM, case)["summary"]["variance_vnd"])

    def test_cost_id_change_cannot_count_same_source_twice(self):
        for table in ("remaining", "commitments", "changes", "actuals"):
            with self.subTest(table=table):
                case = management.forecast_case()
                costs = source(case)[table]
                copy = dict(costs[0], cost_id="COPY")
                if table == "commitments":
                    copy.update(included=False)
                costs.append(copy)
                doc = result(PM, case)
                self.assertIsNone(doc["summary"]["scenario_vnd"])
                if table == "changes":
                    self.assertIsNone(doc["summary"]["pending_vnd"])
                    self.assertEqual(doc["summary"]["forecast_vnd"], 10500000000)
                else:
                    self.assertIsNone(doc["summary"]["forecast_vnd"])
                self.assertTrue(any(row["rule"] == table and row["outcome"] == "fail" and
                                    row["original_cost_id"] == costs[0]["cost_id"] for row in doc["rows"]))
                self.assertFalse(any("COPY" in doc["data"][key] for key in ("actuals", "remaining", "pending")))

    def test_allocation_needs_distinct_source_line_even_across_tables(self):
        case = management.forecast_case()
        raw = source(case)
        raw["commitments"].append(dict(raw["remaining"][0], cost_id="PO-03", confirmed=True, included=False,
                                       revision="R03"))
        self.assertIsNone(result(PM, case)["summary"]["forecast_vnd"])
        raw["commitments"][-1]["locator"] = "Dòng 2"
        self.assertEqual(result(PM, case)["summary"]["forecast_vnd"], 11000000000)
