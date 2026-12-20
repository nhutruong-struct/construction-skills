"""Exercise dossier and work order evidence, including changes carried across roles."""
from copy import deepcopy
from importlib.util import find_spec
import unittest

from examples.handover import trial as handover
from examples.workbench import management
from examples.workbench.operations import cases, fm_case, permit_case
from servers import controls_management, operations_review
from servers.review_export import draft_csv, draft_workbook
from servers.reviews import Sources
from servers.storage import encode
from tests.test_site_design import MemoryProject


PERMIT = "permit_dossier_review"
FM = "fm_workorder_review"


def source(job):
    return job["assets"][job["args"]["source_id"]]


class Operations(unittest.TestCase):
    def evaluate(self, job, name=PERMIT):
        project = MemoryProject()
        self.addCleanup(project.connection.close)
        for key, obj in job["assets"].items():
            project.put("json", obj, key)
        ctx = Sources(project)
        worker = operations_review if name in (PERMIT, FM) else controls_management
        doc = worker.review(name, job["args"], ctx)
        doc["trace"] = ctx.trace(name, job["args"])
        encode(doc)
        return doc

    def test_cases(self):
        tools = operations_review.contracts()
        self.assertEqual(cases().keys(), tools.keys())
        for name, job in cases().items():
            self.assertFalse(tools[name][2]["additionalProperties"])
            self.assertEqual(job["args"].keys(), set(tools[name][2]["required"]))
            doc = self.evaluate(job, name)
            self.assertTrue(job["expect"].items() <= doc["summary"].items())
            self.assertTrue(doc["data"]["draft_only"])
            self.assertTrue(all(r.get("recipient") for r in doc["rows"]))
            self.assertIn(b"recipient", draft_csv(doc["rows"]))
            book = draft_workbook(doc)
            if find_spec("openpyxl"):
                self.assertTrue(book.startswith(b"PK"))
            else:
                self.assertIsNone(book)

    def test_gfa_issue_keys_and_evidence(self):
        data = self.evaluate(permit_case())["data"]
        self.assertFalse(data["submitted"])
        r = data["open_items"][0]
        self.assertEqual((r["application_value"], r["drawing_value"], r["delta"]), (4820, 4880, 60))
        self.assertEqual((r["issue_id"], r["issue_revision"], r["drawing_ref"]), ("RFI-17", "R03", "KT-01"))
        self.assertEqual((r["application_locator"], r["drawing_locator"]), ("Trang 2", "Tờ 3"))
        self.assertFalse(r["response_matched"])

    def test_unverified_source_wrong_locality_and_expiration(self):
        for section, patch in [("procedure", dict(verified=False)), ("procedure", dict(locality="Khác")),
                               ("procedure", dict(checked_on="2026-07-25")),
                               ("authorization", dict(valid_until="2026-07-23")),
                               ("authorization", dict(confirmed=False)),
                               ("authorization", dict(procedure_revision="R01"))]:
            job = permit_case()
            source(job)[section].update(patch)
            doc = self.evaluate(job)
            self.assertFalse(doc["summary"]["procedure_evidence"])
            self.assertIsNone(doc["data"]["open_items"][0]["delta"])
            self.assertFalse(doc["data"]["rfi_inputs"])

    def test_wrong_drawing_revision_unit_method_or_missing(self):
        for patch in [dict(unit="m"), dict(method="Phủ bì"), dict(revision="R02"), dict(ref="KT-02"),
                      dict(value=None), dict(block="B")]:
            job = permit_case()
            source(job)["drawing"][0].update(patch)
            doc = self.evaluate(job)
            self.assertIsNone(doc["data"]["comparisons"][0]["delta"])
            self.assertFalse(doc["data"]["rfi_inputs"])
        job = permit_case()
        source(job)["indicator_table"].clear()
        self.assertEqual(self.evaluate(job)["summary"]["open_items"], 1)

    def test_duplicate_and_extra_indicator(self):
        job = permit_case()
        sheets = source(job)["drawing"]
        sheets.append(deepcopy(sheets[0]))
        self.assertEqual(self.evaluate(job)["summary"]["discrepancies"], 1)
        sheets[1]["value"] = 0
        self.assertFalse(self.evaluate(job)["data"]["rfi_inputs"])
        sheets[1]["indicator"] = "OTHER"
        self.assertEqual(self.evaluate(job)["summary"]["extra_indicators"], 1)

    def test_changed_area_reaches_current_rfi_and_pm(self):
        for value in (4880, 4900):
            job = permit_case()
            source(job)["drawing"][0]["value"] = value
            change = self.evaluate(job)["data"]["rfi_inputs"][0]
            forecast = management.forecast_case(permit=True)
            register = forecast["assets"][source(forecast)["rfi_id"]]
            register["issues"][1] = change
            decisions = self.evaluate(forecast, "project_forecast_review")["data"]["decisions"]
            rfi = next(d for d in decisions if d.get("issue_id") == "RFI-17")
            self.assertEqual((rfi["issue_revision"], rfi["difference"]), ("R03", value - 4820))

    def test_rfi_correct_answer_and_receipt_required(self):
        job = permit_case()
        packet = source(job)
        packet["drawing"][0]["value"] = 4820
        linked = job["assets"][packet["rfi_id"]]
        linked["issues"][1]["value"] = 4820
        self.assertEqual(self.evaluate(job)["summary"]["open_items"], 1)
        response = dict(linked["responses"][0], ref="PH-03", revision="R03", issue_revision="R03",
                        transmittal="PC-03", date="2026-07-24", answer="Đối chiếu xong diện tích")
        linked["responses"].append(response)
        self.assertEqual(self.evaluate(job)["summary"]["open_items"], 1)
        packet["receipts"][0]["resubmission"] = True
        self.assertEqual(self.evaluate(job)["summary"]["open_items"], 0)
        packet["receipts"][0]["issue_revision"] = "R02"
        self.assertEqual(self.evaluate(job)["summary"]["open_items"], 1)
        packet["receipts"].clear()
        self.assertEqual(self.evaluate(job)["summary"]["open_items"], 1)

    def test_wrong_rfi_project_or_future_snapshot(self):
        for patch in (dict(project="Other"), dict(as_of="2026-07-25T09:00:00+07:00")):
            job = permit_case()
            job["assets"][source(job)["rfi_id"]].update(patch)
            with self.assertRaisesRegex(ValueError, "PERMIT_RFI"):
                self.evaluate(job)

    def test_overdue_dossier_and_negative_delta(self):
        job = permit_case()
        packet = source(job)
        packet["drawing"][0]["value"] = 4800
        packet["requests"][0].update(date="2026-07-20", due="2026-07-23")
        doc = self.evaluate(job)
        self.assertEqual(doc["summary"]["overdue"], 1)
        self.assertEqual(doc["data"]["open_items"][0]["delta"], -20)

    def test_shift_handover_and_inclusive_day(self):
        doc = self.evaluate(fm_case(), FM)
        self.assertEqual([r["work_id"] for r in doc["data"]["shift_handover"]], ["WO-11", "WO-12"])
        self.assertFalse(doc["data"]["closed_by_tool"])
        job = fm_case()
        source(job)["orders"][-1]["due_on"] = "2026-07-24"
        summary = self.evaluate(job, FM)["summary"]
        self.assertEqual((summary["open_overdue"], summary["due_today"]), (1, 1))

    def test_missing_asset_and_reused_serial(self):
        job = fm_case()
        assets = source(job)["assets"]
        first = assets.pop(0)
        summary = self.evaluate(job, FM)["summary"]
        self.assertEqual((summary["held_orders"], summary["affected_assets"]), (1, 1))
        self.assertIsNone(summary["on_time_pct"])
        assets.append(dict(first, serial=assets[0]["serial"]))
        self.assertEqual(self.evaluate(job, FM)["summary"]["held_orders"], 2)

    def test_invalid_order_keys_or_units(self):
        for patch in [dict(serial="Other"), dict(asset_id="AS-002"), dict(space_name="P007"),
                      dict(system_name="Other"), dict(procedure_revision="A"), dict(unit="minute"),
                      dict(asset_revision="older"), dict(due_on="")]:
            job = fm_case()
            source(job)["orders"][0].update(patch)
            summary = self.evaluate(job, FM)["summary"]
            self.assertEqual((summary["on_time"], summary["held_orders"]), (8, 1))
            self.assertIsNone(summary["on_time_pct"])

    def test_completion_requires_matching_dated_proof(self):
        for patch in [dict(asset_id="AS-009"), dict(serial="SN-002"), dict(confirmed=False),
                      dict(work_revision="R01"), dict(done_on="2026-08-01"), dict(done_on=None)]:
            job = fm_case()
            source(job)["evidence"][0].update(patch)
            summary = self.evaluate(job, FM)["summary"]
            self.assertEqual((summary["held_orders"], summary["on_time"]), (1, 8))
            self.assertIsNone(summary["on_time_pct"])

    def test_completion_cannot_predate_installation(self):
        job = fm_case()
        asset = source(job)["assets"][0]
        asset["installed_on"] = "2026-07-15"
        doc = self.evaluate(job, FM)
        summary = doc["summary"]
        self.assertEqual((summary["held_orders"], summary["on_time"], summary["due"]), (1, 8, 12))
        self.assertIsNone(summary["on_time_pct"])
        order = next(r for r in doc["rows"] if r["subject"] == "WO-01")
        self.assertEqual(order["state"], "hold")
        self.assertIn("lắp đặt", order["detail"])
        asset["installed_on"] = "2026-07-10"
        self.assertEqual(self.evaluate(job, FM)["summary"]["on_time_pct"], 75)

    def test_reused_completion_row_holds_both_orders(self):
        job = fm_case()
        proof = source(job)["evidence"]
        proof[1]["ref"] = proof[0]["ref"]
        summary = self.evaluate(job, FM)["summary"]
        self.assertEqual((summary["on_time"], summary["held_orders"]), (7, 2))
        self.assertIsNone(summary["on_time_pct"])
        proof[1]["locator"] = "Dòng 2"
        self.assertEqual(self.evaluate(job, FM)["summary"]["on_time"], 9)

    def test_repeated_order_distinct_or_conflicting_content(self):
        job = fm_case()
        items = source(job)["orders"]
        items.append(deepcopy(items[0]))
        self.assertEqual(self.evaluate(job, FM)["summary"]["due"], 12)
        items[-1]["asset_id"] = "AS-012"
        result = self.evaluate(job, FM)
        self.assertIsNone(result["summary"]["on_time_pct"])
        self.assertTrue(any(row["rule"] == "orders" and row["outcome"] == "fail" for row in result["rows"]))

    def test_meter_does_not_change_day_denominator(self):
        job = fm_case()
        packet = source(job)
        item = packet["orders"][-1]
        del item["due_on"]
        item.update(unit="h", due_hours=500)
        meter = dict(packet["assets"][-1], ref="M-12", unit="h", hours=550)
        packet["readings"].append(meter)
        summary = self.evaluate(job, FM)["summary"]
        self.assertEqual((summary["due"], summary["open_overdue"], summary["hourly_due"]), (11, 1, 1))
        self.assertEqual(summary["on_time_pct"], 81.82)
        meter["date"] = "2026-07-20"
        self.assertEqual(self.evaluate(job, FM)["summary"]["held_orders"], 1)

    def test_changed_requirement_isolated_to_one_asset(self):
        job = fm_case(linked=True)
        self.assertEqual(self.evaluate(job, FM)["summary"]["affected_assets"], 0)
        requirement = job["assets"]["demo-eir"]["requirements"][3]
        requirement["target_revision"] = "R03"
        doc = self.evaluate(job, FM)
        affected = doc["data"]["affected_assets"]
        self.assertEqual([(r["asset_id"], r["work_ids"]) for r in affected], [("AS-001", ["WO-01"])])
        self.assertEqual(affected[0]["current_requirement"], "R03")
        self.assertEqual(doc["summary"]["held_orders"], 1)
        self.assertIsNone(doc["summary"]["on_time_pct"])

    def test_missing_new_asset_field_and_extra_proof(self):
        job = fm_case()
        packet = source(job)
        packet["requirements"][0]["required_fields"].append("manufacturer")
        packet["evidence"].append(dict(packet["evidence"][0], work_id="WO-OTHER", ref="EXTRA"))
        doc = self.evaluate(job, FM)
        self.assertIn("manufacturer", doc["data"]["affected_assets"][0]["reason"])
        self.assertTrue(any(r["rule"] == "fm_extra_evidence" for r in doc["rows"]))
        packet["assets"][0]["manufacturer"] = "demo"
        self.assertEqual(self.evaluate(job, FM)["summary"]["held_orders"], 0)

    def test_validated_fm_handover_and_changed_digest(self):
        package = handover.evaluate(handover.sample())["fm"]["package"]
        job = fm_case()
        packet = source(job)
        del packet["assets"]
        packet.update(project=package["project_id"], fm_package_id="fm-approved")
        job["assets"]["fm-approved"] = package
        for table in ("orders", "requirements", "evidence"):
            packet[table] = packet[table][:3]
            for r, asset in zip(packet[table], package["assets"]):
                r.update(project=packet["project"], asset_id=asset["asset_id"], serial=asset["serial"],
                         space_name=asset["space_name"], system_name=asset["system_name"],
                         target_revision=asset["revision"], asset_revision=asset["revision"])
        self.assertEqual(self.evaluate(job, FM)["summary"]["on_time"], 3)
        package["assets"][0]["serial"] = "changed"
        with self.assertRaisesRegex(ValueError, "FM_REVIEW_MISMATCH"):
            self.evaluate(job, FM)
