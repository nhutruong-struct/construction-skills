"""Acceptance and boundary tests for the first four field-shift roles."""

from copy import deepcopy
import unittest

from examples.workbench import shifts
from examples.workbench.trial import Samples
from servers import reviews, shift_review
from servers.catalog import Schema
from servers.storage import encode, valid_id


OUTPUT, TRANSFER, EVIDENCE = shift_review.OUTPUT, shift_review.TRANSFER, shift_review.EVIDENCE


class FieldShiftReviews(unittest.TestCase):
    def setUp(self):
        self.samples = shifts.cases()
        self.roles = shifts.role_cases()

    def source(self, case):
        return case["assets"][case["args"]["source_id"]]

    def run_case(self, name, case=None):
        case = case or self.samples[name]
        ctx = reviews.Sources(Samples(case["assets"]))
        out = shift_review.review(name, case["args"], ctx)
        encode(out)
        for item in out["rows"]:
            valid_id(item["rule"])
            self.assertTrue(item["subject"].strip())
            self.assertIn(item["outcome"], {"pass", "fail", "unknown", "warning", "info"})
        self.assertIn(case["args"]["source_id"], {item["id"] for item in ctx.trace(name, case["args"])["sources"]})
        return out

    def test_tool_and_role_samples(self):
        self.assertEqual(set(self.samples), set(shift_review.contracts()))
        self.assertEqual(set(self.roles), {"vn-foreman", "vn-site-engineer", "vn-site-qa-qc", "vn-hse-engineer"})
        pairs = [*self.samples.items(), *((case["tool"], case) for case in self.roles.values())]
        for name, case in pairs:
            with self.subTest(tool=name, source=case["args"]["source_id"]):
                _, _, schema = shift_review.contracts()[name]
                Schema.check_schema(schema)
                self.assertEqual(schema["required"], ["source_id"])
                self.assertIs(schema["additionalProperties"], False)
                out = self.run_case(name, case)
                self.assertEqual({key: out["summary"][key] for key in case["expect"]}, case["expect"])

    def test_site_engineer_has_separate_shift_and_qa_queues(self):
        out = self.run_case(OUTPUT)
        remaining, qa = out["data"]["next_shift"], out["data"]["qa_queue"]
        self.assertEqual((remaining[0]["quantity"], qa[0]["quantity"]), (15, 15))
        self.assertEqual((remaining[0]["recipient"], qa[0]["recipient"]), ("Chỉ huy trưởng", "Kỹ sư QA/QC"))
        self.assertEqual(out["data"]["blockers"][0]["location"], "Trục B4")

    def test_no_plan_still_returns_waiting_measure(self):
        self.source(self.samples[OUTPUT])["work"][0]["planned"] = None
        out = self.run_case(OUTPUT)
        summary = out["summary"]
        self.assertIsNone(summary["not_done_total"])
        self.assertEqual(summary["awaiting_check_total"], 15)
        self.assertEqual(out["rows"][0]["pending"][0]["code"], "plan")
        self.assertEqual(out["data"]["next_shift"], [])

    def test_two_crews_in_same_scope_are_not_added(self):
        doc = self.source(self.samples[OUTPUT])
        doc["work"].append(dict(doc["work"][0], row_id="WK-B4-2", crew_id="TO-B", reported=25))
        out = self.run_case(OUTPUT)
        self.assertEqual(out["summary"]["overlapping_work_rows"], 2)
        self.assertIsNone(out["summary"]["reported_total"])
        self.assertTrue(all(item["outcome"] == "unknown" for item in out["rows"] if item["rule"] == "SHIFT_OUTPUT"))

    def test_alias_with_missing_task_uid_must_not_double_a_wbs_claim(self):
        doc = self.source(self.samples[OUTPUT])
        doc["task_map"].append(dict(doc["task_map"][0], row_id="MAP-ALIAS", task_id="ALIAS", TaskUID=None))
        doc["work"].append(dict(doc["work"][0], row_id="WK-ALIAS", task_id="ALIAS", crew_id="TO-B"))
        doc["work"].append(dict(doc["work"][0], row_id="WK-SAFE", scope_ids=["B4-WALL-02"], reported=7))
        out = self.run_case(OUTPUT)
        self.assertEqual(out["summary"]["overlapping_work_rows"], 2)
        self.assertIsNone(out["summary"]["new_quantity_total"])
        self.assertEqual(out["data"]["by_unit"]["m2"]["new_quantity"]["quantity"], 7)
        doc["task_map"][-1].update(TaskUID="123", wbs="OTHER")
        self.assertEqual(self.run_case(OUTPUT)["summary"]["overlapping_work_rows"], 2)
        doc["task_map"][-1].update(TaskUID="124", wbs="2.1.04")
        self.assertEqual(self.run_case(OUTPUT)["summary"]["overlapping_work_rows"], 0)

    def test_non_overlapping_scope_preserves_known_raw_subtotals_by_unit(self):
        case = self.roles["vn-foreman"]
        doc = self.source(case)
        doc["work"].append(dict(doc["work"][0], row_id="WK-DIFF", task_id="LENGTH", crew_id="TO-B",
                                unit="m", scope_ids=["B4-L01"], reported=12, rework=2, includes_rework=False))
        out = self.run_case(OUTPUT, case)
        self.assertIsNone(out["summary"]["new_quantity_total"])
        self.assertEqual(out["data"]["by_unit"]["m"]["new_quantity"]["quantity"], 12)
        self.assertEqual(out["data"]["by_unit"]["m2"]["new_quantity"]["quantity"], 28)

    def test_missing_rework_does_not_turn_into_zero(self):
        case = self.roles["vn-foreman"]
        self.source(case)["work"][0]["rework"] = None
        out = self.run_case(OUTPUT, case)
        self.assertEqual(out["summary"]["reported_total"], 32)
        self.assertIsNone(out["summary"]["new_quantity_total"])

    def test_duplicate_qa_record_counts_once_and_conflict_is_not_counted(self):
        doc = self.source(self.samples[OUTPUT])
        original = doc["inspections"][0]
        doc["inspections"].append(dict(original, row_id="QA-11-DUP"))
        summary = self.run_case(OUTPUT)["summary"]
        self.assertEqual((summary["documented_total"], summary["duplicate_inspections"]), (50, 1))
        doc["inspections"][-1]["documented"] = 52
        summary = self.run_case(OUTPUT)["summary"]
        self.assertIsNone(summary["documented_total"])
        self.assertEqual(summary["not_done_total"], 15)

    def test_qa_scope_unit_and_date_mismatch_leave_production_intact(self):
        doc = self.source(self.samples[OUTPUT])
        source = deepcopy(doc["inspections"][0])
        for field, bad in (("scope_ids", ["B4-WALL-02"]), ("unit", "m"), ("checked_on", "2026-07-25")):
            with self.subTest(field=field):
                doc["inspections"] = [dict(source, **{field: bad})]
                summary = self.run_case(OUTPUT)["summary"]
                self.assertIsNone(summary["accepted_total"])
                self.assertIsNone(summary["awaiting_check_total"])
                self.assertEqual(summary["reported_total"], 65)

    def test_planning_map_wrong_revision_blocks_assignment_without_duplication(self):
        doc = self.source(self.samples[OUTPUT])
        doc["task_map"][0]["revision"] = "P01"
        out = self.run_case(OUTPUT)
        self.assertIsNone(out["summary"]["new_quantity_total"])
        self.assertEqual(out["rows"][0]["received_work"][0]["reported"], 65)

    def test_two_inspection_records_that_overlap_are_not_summed(self):
        doc = self.source(self.samples[OUTPUT])
        doc["inspections"].append(dict(doc["inspections"][0], row_id="QA-12", qa_row_id="POS-2", record_id="BB-12",
                                        documented=10, accepted=10, conclusion="accepted"))
        self.assertIsNone(self.run_case(OUTPUT)["summary"]["documented_total"])

    def test_labor_overlap_keeps_other_hours_and_accepts_a_midnight_shift(self):
        doc = self.source(self.samples[OUTPUT])
        extra = dict(doc["labor"][0], row_id="B4-ALT", crew_id="TO-B", end="2026-07-24T08:00:00+07:00")
        doc["labor"].append(extra)
        summary = self.run_case(OUTPUT)["summary"]
        self.assertEqual((summary["known_person_hours"], summary["labor_overlaps"]), (4, 2))
        doc.update(shift_start="2026-07-24T20:00:00+07:00", shift_end="2026-07-25T04:00:00+07:00", as_of="2026-07-25")
        doc["labor"] = [dict(doc["labor"][0], start=doc["shift_start"], end=doc["shift_end"])]
        self.assertEqual(self.run_case(OUTPUT)["summary"]["known_person_hours"], 8)

    def test_source_replaced_under_id_blocks_the_affected_rows_only(self):
        case = self.samples[OUTPUT]
        case["assets"]["demo-site-output-qa"]["revision"] = "R02"
        out = self.run_case(OUTPUT)
        self.assertIsNone(out["summary"]["documented_total"])
        self.assertEqual(out["summary"]["known_person_hours"], 8)

    def test_tool_transfer_requires_two_distinct_matched_receipts(self):
        doc = self.source(self.samples[TRANSFER])
        incoming = doc["movements"].pop()
        summary = self.run_case(TRANSFER)["summary"]
        self.assertEqual((summary["transferred"], summary["held"], summary["unreconciled"]), (0, 1, 2))
        incoming["line_id"] = "02"
        doc["movements"].append(incoming)
        self.assertEqual(self.run_case(TRANSFER)["summary"]["transferred"], 0)

    def test_tool_duplicate_receipt_is_counted_once(self):
        doc = self.source(self.samples[TRANSFER])
        doc["movements"].append(dict(doc["movements"][-1], row_id="copied-receipt"))
        summary = self.run_case(TRANSFER)["summary"]
        self.assertEqual((summary["transferred"], summary["duplicate_movements"]), (1, 1))

    def test_return_and_transfer_of_the_same_tool_requires_warehouse_review(self):
        doc = self.source(self.samples[TRANSFER])
        returned = dict(doc["movements"][6], row_id="additional-return", ticket_id="additional-return", tool_id="MC-5")
        doc["movements"].append(returned)
        summary = self.run_case(TRANSFER)["summary"]
        self.assertEqual((summary["returned"], summary["transferred"], summary["held"]), (4, 0, 1))

    def test_qa_older_round_cannot_supply_current_confirmation(self):
        doc = self.source(self.samples[EVIDENCE])
        next(item for item in doc["evidence"] if item["row_id"] == "T01-supervisor_confirm")["round"] = 1
        out = self.run_case(EVIDENCE)
        t01 = next(item for item in out["data"]["cases"] if item["case_id"] == "T01")
        self.assertIn("xác nhận giám sát", t01["missing"])
        self.assertEqual(t01["official_result"], "accepted")
        self.assertFalse(t01["supervisor_confirmed"])
        self.assertTrue(t01["qa_confirmed"])

    def test_qa_material_revision_and_hold_point_remain_separate(self):
        doc = self.source(self.samples[EVIDENCE])
        doc["cases"][0]["hold_status"] = "released"
        next(item for item in doc["evidence"] if item["row_id"] == "T01-material")["material_lot"] = "LOT-2"
        out = self.run_case(EVIDENCE)
        t01 = next(item for item in out["data"]["cases"] if item["case_id"] == "T01")
        self.assertTrue({"xác nhận xử lý điểm dừng", "phiếu vật tư đúng mã lô"} <= set(t01["missing"]))

    def test_hse_photo_and_stale_closure_do_not_close(self):
        case = self.roles["vn-hse-engineer"]
        doc = self.source(case)
        next(item for item in doc["evidence"] if item["row_id"] == "H01-closure")["case_revision"] = "H00"
        out = self.run_case(EVIDENCE, case)
        self.assertEqual((out["summary"]["closed"], out["summary"]["pending"]), (0, 3))
        h03 = next(item for item in out["data"]["cases"] if item["case_id"] == "H03")
        self.assertEqual(h03["recipient"], "Phụ trách HSE")

    def test_emergency_stops_before_reading_ordinary_checklist_or_external_sources(self):
        case = self.roles["vn-hse-engineer"]
        doc = self.source(case)
        doc.update(emergency_active=True, evidence="Hồ sơ tổng hợp chưa chuẩn bị")
        ctx = reviews.Sources(Samples(case["assets"]))
        out = shift_review.review(EVIDENCE, case["args"], ctx)
        self.assertEqual(out["data"]["status"], "emergency_escalation")
        self.assertEqual(out["rows"][0]["recipient"], "Đầu mối khẩn cấp dự án")
        self.assertEqual(out["summary"]["cases"], 0)
        trace = ctx.trace(EVIDENCE, case["args"])
        self.assertEqual([source["id"] for source in trace["sources"]], [case["args"]["source_id"]])


if __name__ == "__main__":
    unittest.main()
