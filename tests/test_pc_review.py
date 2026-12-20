"""Independent control totals, scope changes and malformed extracts, all offline."""
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from importlib.util import find_spec
import unittest

from examples.workbench.pc import cases, requests, sources
from servers import pc_review as pc
from servers.storage import Project


class Packet:
    def __init__(self):
        self.assets = sources()
        self.files = {}

    def json(self, key):
        return deepcopy(self.assets[key])

    def kind(self, key):
        return self.files[key][0]

    def read(self, key):
        return self.files[key][1]

    def bind(self, asset, kind, raw, **config):
        key = asset + "-file"
        self.files[key] = kind, raw
        table = self.assets[asset]
        table.pop("rows", None)
        table.update(table_id=key, **config)

    def run(self, through=pc.REPORT):
        results = requests()[pc.REPORT]
        for i, (name, args) in enumerate(requests().items()):
            result = pc.review(name, args, self)
            json.dumps(result, allow_nan=False)
            if name == through:
                return result
            self.assets[results[pc.PREVIOUS[i]]] = result


class ProjectControls(unittest.TestCase):
    def setUp(self):
        self.ctx = Packet()
        self.assets = self.ctx.assets
        self.tasks = self.assets["pc-tasks"]["rows"]
        self.diary = self.assets["pc-diary"]["rows"]
        self.hours = self.assets["pc-hours"]["rows"]
        self.shifts = self.assets["pc-options"]["calendar"]["rows"]

    def test_csv_quantities_require_an_unambiguous_decimal_separator(self):
        raw = "TaskUID,BOQ,Area,Unit,Approved\n001,W01,B,m²,{}\n"
        for value in ("300.000", "1.250", '"300,000"'):
            self.ctx.bind("pc-boq", "csv", raw.format(value).encode())
            with self.assertRaisesRegex(ValueError, "AMBIGUOUS_DECIMAL_SEPARATOR.*dòng 2, cột Approved"):
                self.ctx.run(pc.PROGRESS)
        self.ctx.bind("pc-boq", "csv", raw.format("1.500").encode(), number_format=dict(decimal=",", thousands="."))
        self.assertEqual(self.ctx.run(pc.PROGRESS)["summary"]["approved"], 1500)

    def test_inline_quantities_follow_the_same_text_rules_as_csv(self):
        table = self.assets["pc-boq"]
        table["rows"][0]["Approved"] = "300.000"
        with self.assertRaisesRegex(ValueError, "AMBIGUOUS_DECIMAL_SEPARATOR.*dòng 1, cột Approved"):
            self.ctx.run(pc.PROGRESS)
        table["number_format"] = dict(decimal=",", thousands=".")
        self.assertEqual(self.ctx.run(pc.PROGRESS)["summary"]["approved"], 300000)
        table["rows"][0]["Approved"] = 3000.125
        self.assertEqual(self.ctx.run(pc.PROGRESS)["summary"]["approved"], 3000.125)

    def test_standalone_and_storage_roundtrip(self):
        sample = cases()
        self.assertEqual(set(sample), set(pc.contracts()))
        for name, spec in sample.items():
            ctx = Packet()
            ctx.assets = spec["assets"]
            result = pc.review(name, spec["args"], ctx)
            self.assertLessEqual(spec["expect"].items(), result["summary"].items())
            schema = pc.contracts()[name][2]
            self.assertFalse(schema["additionalProperties"])
            self.assertEqual(set(schema["required"]), spec["args"].keys())
        with TemporaryDirectory(prefix=".test-pc-") as folder:
            store = Project(folder)
            for key, value in sources().items():
                store.put("json", value, key)
            for i, (name, args) in enumerate(requests().items()):
                result = pc.review(name, args, store)
                self.assertLessEqual(sample[name]["expect"].items(), result["summary"].items())
                report = store.report([{k: r[k] for k in ("subject", "rule", "outcome", "detail")}
                                       for r in result["rows"]])
                self.assertEqual(len(store.rows(report)), len(result["rows"]))
                if i < 4:
                    store.put("json", result, requests()[pc.REPORT][pc.PREVIOUS[i]])
            self.assertEqual(pc.review(pc.REPORT, requests()[pc.REPORT], store), result)

    def test_workbench_with_live_result_ids(self):
        from servers.reviews import ALIASES, run

        with TemporaryDirectory(prefix=".test-pc-") as folder:
            store = Project(folder)
            for key, value in sources().items():
                store.put("json", value, key)
            chain = {}
            for name, args in requests().items():
                result = run(store, name, {**args, **chain})
                self.assertEqual(len(store.rows(result["report_id"])), result["total"])
                self.assertEqual(store.kind(result["csv_id"]), "csv")
                if find_spec("openpyxl"):
                    self.assertEqual(store.kind(result["workbook_id"]), "xlsx")
                else:
                    self.assertIsNone(result["workbook_id"])
                if name in ALIASES:
                    field = ALIASES[name]
                    chain[field] = result[field]
                    self.assertEqual(chain[field], result["result_id"])
            doc = store.json(result["result_id"])
            self.assertEqual({r["id"] for r in doc["trace"]["sources"]}, set(chain.values()))
            self.assertEqual(doc["data"]["inputs"], chain)
            self.assertEqual(doc["summary"]["remaining"], 400)
            if not find_spec("openpyxl"):
                return
            from openpyxl import load_workbook
            book = load_workbook(BytesIO(store.read(result["workbook_id"])))
            try:
                self.assertEqual(book["Lũy kế"]["G9"].value, 600)
            finally:
                book.close()

    def test_forecast_deltas(self):
        result = self.ctx.run()
        a, b = [row for row in result["rows"] if row["rule"] == "scenario"]
        self.assertEqual((a["people"], a["shifts"], a["late_shifts"], a["forecast_finish"]),
                         (8, 5, 1, "2026-07-31"))
        self.assertEqual((b["people"], b["shifts"], b["added_hours_by_due"], b["forecast_finish"]),
                         (10, 4, 64, "2026-07-30"))
        self.assertEqual(result["summary"]["open_items"], 2)
        self.assertTrue(all(row["status"] == "CHO" for row in result["data"]["draft_changes"]))

    @unittest.skipUnless(find_spec("openpyxl"), "Requires openpyxl")
    def test_workbook_evidence_and_missing_acceptance(self):
        from openpyxl import load_workbook
        from servers.review_export import draft_workbook

        def render():
            document = self.ctx.run()
            document["trace"] = dict(tool=pc.REPORT, sources=[])
            return draft_workbook(document)

        raw = render()
        self.assertEqual(render(), raw)
        book = load_workbook(BytesIO(raw))
        try:
            self.assertEqual([book["Lũy kế"][f"{c}9"].value for c in "FGH"], [650, 600, 540])
            self.assertEqual(sum(book["Nhân lực"][f"H{i}"].value for i in range(5, 10)), 480)
            self.assertEqual(book["Phương án"]["I6"].value, 64)
            self.assertEqual(book["Dự thảo điều chỉnh"]["A5"].value, "001")
            self.assertEqual(book["Dự thảo điều chỉnh"]["F5"].value, "2026-07-30")
            self.assertEqual(book["Việc mở"].max_row, 6)
            for title in ("Lũy kế", "Nhân lực", "Phương án", "Tiến độ"):
                self.assertEqual(len(book[title]._charts), 1)
        finally:
            book.close()
        self.assets["pc-qa"]["rows"].clear()
        book = load_workbook(BytesIO(render()))
        try:
            self.assertIsNone(book["Lũy kế"]["H9"].value)
            self.assertEqual(book["Lũy kế"]["G9"].value, 600)
        finally:
            book.close()

    @unittest.skipUnless(find_spec("openpyxl") and find_spec("defusedxml"), "Requires openpyxl defusedxml")
    def test_csv_xlsx_roundtrip_and_formulas(self):
        from datetime import time
        from openpyxl import Workbook

        self.ctx.bind("pc-tasks", "csv", b"ID,Summary,Milestone,BLStart,BLFinish\n"
                      b"001,0,0,2026-07-20,2026-07-30\n", columns={"TaskUID": "ID"}, expected_rows=1)
        for key in ("pc-hours", "pc-boq", "pc-qa", "pc-plan", "pc-resources", "pc-options", "pc-diary"):
            wb = Workbook()
            rows = self.assets[key]["rows"]
            if key == "pc-hours":
                for row in rows:
                    row.update(Start=time(8), End=time(16))
            wb.active.append(list(rows[0]))
            for row in rows:
                wb.active.append(list(row.values()))
            buf = BytesIO()
            wb.save(buf)
            self.ctx.bind(key, "xlsx", buf.getvalue(), expected_rows=len(rows))
        result = self.ctx.run()
        self.assertEqual(result["summary"]["actual"], 600)
        self.assertEqual(result["summary"]["required_hours"], 320)
        self.assertEqual(result["summary"]["feasible_by_due"], 1)
        wb.active["A2"] = "=1+1"
        buf = BytesIO()
        wb.save(buf)
        self.ctx.bind("pc-diary", "xlsx", buf.getvalue())
        with self.assertRaises(ValueError):
            self.ctx.run()

    def test_excel_time_does_not_silently_truncate_seconds(self):
        self.shifts[0]["Start"] = "08:00:00"
        self.assertEqual(self.ctx.run()["summary"]["feasible_by_due"], 1)
        self.shifts[0]["Start"] = "08:00:01"
        result = self.ctx.run()
        self.assertEqual(result["summary"]["feasible_by_due"], 0)
        self.assertTrue(any(row["rule"] == "bad_shift" for row in result["rows"]))

    @unittest.skipUnless(find_spec("defusedxml"), "Requires defusedxml")
    def test_xml_subset_and_unsafe_input(self):
        raw = b"""<Project xmlns="http://schemas.microsoft.com/project">
            <StatusDate>2026-07-24T17:00:00</StatusDate><Tasks>
            <Task><UID>0</UID><Summary>1</Summary></Task>
            <Task><UID>001</UID><Name>Wall</Name><Summary>0</Summary><Milestone>0</Milestone>
            <Baseline><Number>0</Number><Start>2026-07-20T08:00:00</Start>
            <Finish>2026-07-30T16:00:00</Finish></Baseline></Task></Tasks></Project>"""
        self.ctx.bind("pc-tasks", "txt", raw, baseline_index=0)
        result = self.ctx.run()
        self.assertEqual(result["summary"]["feasible_by_due"], 1)
        self.assertEqual(self.assets["pc-schedule"]["summary"]["excluded"], 1)
        for wrong in (b"<!DOCTYPE Project>" + raw, b"<Project/>", raw.replace(b"07-24", b"07-25"),
                      raw.replace(b"17:00:00", b"17:00:00+08:00"), raw[:50]):
            self.ctx.bind("pc-tasks", "xml", wrong, baseline_index=0)
            with self.assertRaises(ValueError):
                self.ctx.run()

    def test_source_scope_and_chain(self):
        for key, bad in (("as_of", "2026-07-25"), ("utc_offset", "+09:00"), ("project", "C"),
                         ("revision", "R04"), ("baseline_id", "BL02"), ("period_start", "2026-07-21")):
            ctx = Packet()
            ctx.assets["pc-diary"]["scope"][key] = bad
            with self.assertRaisesRegex(ValueError, "SCOPE"):
                ctx.run()
        self.ctx.run()
        self.assets["pc-labor"]["data"]["inputs"]["progress_id"] = "other"
        with self.assertRaisesRegex(ValueError, "CHAIN"):
            pc.review(pc.REPORT, requests()[pc.REPORT], self.ctx)
        self.assets["pc-labor"]["data"]["scope"]["as_of"] = "2026-07-23"
        with self.assertRaisesRegex(ValueError, "SCOPE"):
            pc.review(pc.REPORT, requests()[pc.REPORT], self.ctx)

    def test_uid_and_actual_date(self):
        self.tasks.append(self.tasks[0].copy())
        with self.assertRaisesRegex(ValueError, "DUPLICATE_UID"):
            self.ctx.run()
        self.tasks.pop()
        self.tasks[0]["TaskUID"] = "002"
        result = self.ctx.run()
        self.assertEqual(result["summary"]["work_items"], 0)
        self.assertTrue(any(row["rule"] == "unmapped_boq" for row in result["rows"]))
        self.tasks[0].update(TaskUID="001", ActualStart="2026-07-25")
        result = self.ctx.run(pc.IMPORT)
        self.assertEqual(result["summary"]["tasks"], 0)
        self.assertEqual(result["rows"][0]["rule"], "after_cutoff")

    def test_missing_shift_vs_explicit_zero(self):
        self.diary[0].update(Gross=0)
        self.assertEqual(self.ctx.run()["summary"]["actual"], 480)
        self.diary.pop(0)
        result = self.ctx.run()
        self.assertIsNone(result["summary"]["actual"])
        self.assertIsNone(result["summary"]["productivity"])
        self.assertTrue(any(row["rule"] == "missing_shift" for row in result["rows"]))

    def test_delta_rework_and_conflicting_revisions(self):
        self.diary[0].update(Gross=32, Rework=4)
        self.diary[1].update(Gross=12)
        for row in self.diary[2:]:
            row.update(Gross=0)
        self.diary.append(self.diary[1].copy())
        result = self.ctx.run()
        self.assertEqual(result["summary"]["actual"], 40)
        self.assertIsNone(result["summary"]["pending"])
        self.assertIsNone(result["summary"]["productivity"])
        self.diary[-1]["Revision"] = "B"
        self.assertIsNone(self.ctx.run()["summary"]["actual"])
        self.diary.pop()
        self.diary[1]["Mode"] = "cumulative"
        self.assertIsNone(self.ctx.run()["summary"]["actual"])

    def test_date_and_period(self):
        self.tasks[0]["ActualStart"] = "2026-07-19"
        self.diary.append(dict(self.diary[-1], Ticket="new", Day="2026-07-25"))
        self.diary.append(dict(self.diary[0], Ticket="old", Day="2026-07-19", Gross=50))
        result = self.ctx.run()
        self.assertEqual(result["summary"]["actual"], 650)
        self.assertEqual(result["summary"]["period_actual"], 600)
        self.assertEqual(result["summary"]["productivity"], 1.25)
        self.assertEqual(result["summary"]["required_hours"], 280)
        self.assertTrue(any(row["rule"] == "after_cutoff" for row in result["rows"]))

    def test_acceptance_before_actual_start_holds_only_its_work_item(self):
        original = self.assets["pc-qa"]["rows"][0]
        original["Day"] = "2026-07-19"
        other = dict(BOQ="W02")
        self.assets["pc-boq"]["rows"].append(dict(self.assets["pc-boq"]["rows"][0], **other, Approved=24))
        self.assets["pc-plan"]["rows"].append(dict(self.assets["pc-plan"]["rows"][0], **other, Planned=12))
        self.diary.append(dict(self.diary[0], **other, Ticket="OTHER-DIARY", Gross=12))
        self.assets["pc-qa"]["rows"].append(dict(original, **other, Day="2026-07-20", Record="OTHER-QA", Accepted=10))
        result = self.ctx.run(pc.PROGRESS)
        lines = {row["BOQ"]: row for row in result["data"]["lines"]}
        self.assertIsNone(lines["W01"]["accepted"])
        self.assertEqual((lines["W01"]["actual"], lines["W01"]["remaining"]), (600, 400))
        self.assertEqual((lines["W02"]["actual"], lines["W02"]["accepted"]), (12, 10))
        warning = next(row for row in result["rows"] if row["rule"] == "acceptance_before_start")
        self.assertEqual((warning["outcome"], warning["Record"], warning["Day"], warning["actual_start"], warning["qty"]),
                         ("fail", "BB20", "2026-07-19", "2026-07-20", 108))
        self.assertFalse(any(row.get("Record") == "BB20" and row["rule"] == "source_quantity" for row in result["rows"]))

    def test_remaining_balance_is_checked_before_labor_forecast_and_weekly_report(self):
        self.ctx.run()
        progress = self.assets["pc-progress"]
        progress["data"]["lines"][0]["remaining"] = 100
        labor = pc.review(pc.LABOR, requests()[pc.LABOR], self.ctx)
        self.assertEqual(labor["summary"]["actual_hours"], 480)
        self.assertIsNone(labor["summary"]["required_hours"])
        problem = next(row for row in labor["rows"] if row["rule"] == "progress_balance")
        self.assertEqual((problem["TaskUID"], problem["BOQ"], problem["declared_remaining"], problem["approved"], problem["actual"]),
                         ("001", "W01", 100, 1000, 600))
        forecast = pc.review(pc.FORECAST, requests()[pc.FORECAST], self.ctx)
        self.assertTrue(forecast["data"]["lines"])
        self.assertTrue(all(line["forecast_finish"] is None for line in forecast["data"]["lines"]))
        report = pc.review(pc.REPORT, requests()[pc.REPORT], self.ctx)
        self.assertEqual(report["summary"]["actual"], 600)
        self.assertIsNone(report["summary"]["remaining"])
        self.assertIsNone(report["summary"]["required_hours"])
        self.assertEqual((report["summary"]["feasible_by_due"], report["summary"]["draft_changes"]), (0, 0))
        self.assertTrue(all(row["forecast_finish"] is None for row in report["data"]["scenarios"]))
        self.assertEqual(progress["data"]["lines"][0]["remaining"], 100)

    def test_early_overacceptance_cannot_be_hidden_by_later_production(self):
        for row, accepted in zip(self.assets["pc-qa"]["rows"], (300, 60, 60, 60, 60)):
            row["Accepted"] = accepted
        doc = self.ctx.run()
        warning = next(row for row in doc["rows"] if row["rule"] == "acceptance_ahead")
        self.assertEqual((warning["Day"], warning["accepted"], warning["actual"]), ("2026-07-20", 300, 120))
        self.assertEqual(doc["summary"]["actual"], 600)
        self.assertEqual(doc["summary"]["productivity"], 1.25)
        for field in ("accepted", "period_accepted", "pending"):
            self.assertIsNone(doc["summary"][field])
        self.assertTrue(all("accepted" not in point for point in doc["data"]["curve"]))
        for row, accepted in zip(self.assets["pc-qa"]["rows"], (0, 240, 60, 120, 120)):
            row["Accepted"] = accepted
        self.assertEqual(self.ctx.run()["summary"]["accepted"], 540)

    def test_matching_copies_still_cannot_bypass_remaining_formula(self):
        self.ctx.run()
        progress = self.assets["pc-progress"]
        progress["summary"]["remaining"] = 100
        progress["data"]["lines"][0]["remaining"] = 100
        next(row for row in progress["rows"] if row["rule"] == "quantity")["remaining"] = 100
        doc = pc.review(pc.LABOR, requests()[pc.LABOR], self.ctx)
        self.assertIsNone(doc["summary"]["required_hours"])
        self.assertTrue(any(row["rule"] == "progress_balance" and row["mismatched_fields"] == ["remaining"] for row in doc["rows"]))

    def test_second_work_item_keeps_its_labor_and_forecast(self):
        other = dict(TaskUID="002", BOQ="W02", Area="C")
        self.tasks.append(dict(self.tasks[0], TaskUID="002", Area="C"))
        self.assets["pc-boq"]["rows"].append(dict(self.assets["pc-boq"]["rows"][0], **other, Approved=24))
        self.assets["pc-plan"]["rows"].append(dict(self.assets["pc-plan"]["rows"][0], **other, Planned=12))
        self.diary.append(dict(self.diary[0], **other, Ticket="T-C", Gross=12))
        self.assets["pc-qa"]["rows"].append(dict(self.assets["pc-qa"]["rows"][0], **other, Record="QA-C", Accepted=10))
        self.assets["pc-resources"]["rows"].append(dict(ResourceUID="N2", Capacity=2))
        self.hours.append(dict(self.hours[0], **other, ResourceUID="N2", AssignmentUID="AH-C", People=2, ActualHours=12, PlannedHours=16))
        self.assets["pc-options"]["rows"].append(dict(self.assets["pc-options"]["rows"][0], **other, People=2))
        self.shifts.append(dict(self.shifts[0], **other, Available=2, SiteLimit=2))
        self.ctx.run()
        self.assets["pc-progress"]["data"]["lines"][0]["remaining"] = 100
        forecast = pc.review(pc.FORECAST, requests()[pc.FORECAST], self.ctx)
        scenarios = [row for row in forecast["data"]["lines"] if row["BOQ"] == "W02"]
        self.assertEqual([(row["forecast_finish"], row["shifts"]) for row in scenarios], [("2026-07-27", 1)])
        self.assertTrue(all(row["forecast_finish"] is None for row in forecast["data"]["lines"] if row["BOQ"] == "W01"))
        report = pc.review(pc.REPORT, requests()[pc.REPORT], self.ctx)
        self.assertEqual((report["summary"]["measured"], report["summary"]["feasible_by_due"]), (1, 1))

    def test_forecast_rechecks_required_hours_in_saved_labor_result(self):
        self.ctx.run()
        labor = self.assets["pc-labor"]
        labor["summary"]["required_hours"] = 80
        labor["data"]["lines"][0]["required_hours"] = 80
        next(row for row in labor["rows"] if row["rule"] == "productivity")["required_hours"] = 80
        result = pc.review(pc.FORECAST, requests()[pc.FORECAST], self.ctx)
        self.assertEqual(result["summary"]["feasible_by_due"], 0)
        self.assertTrue(any(row["rule"] == "labor_balance" and row["BOQ"] == "W01" for row in result["rows"]))

    def test_matching_labor_and_production_totals_must_reconcile_to_source_shifts(self):
        self.ctx.run()
        labor = self.assets["pc-labor"]
        for entry in (labor["summary"], labor["data"]["lines"][0],
                      next(row for row in labor["rows"] if row["rule"] == "productivity")):
            entry.update(actual_hours=240, hour_variance=-240, productivity=2.5, required_hours=160)
        result = pc.review(pc.REPORT, requests()[pc.REPORT], self.ctx)
        self.assertIsNone(result["summary"]["actual_hours"])
        self.assertIsNone(result["summary"]["required_hours"])
        self.assertEqual(result["summary"]["draft_changes"], 0)
        self.assertTrue(any(row["rule"] == "labor_balance" for row in result["rows"]))
        self.ctx.run()
        work = self.assets["pc-progress"]
        for entry in (work["summary"], work["data"]["lines"][0],
                      next(row for row in work["rows"] if row["rule"] == "quantity")):
            entry.update(period_actual=650, actual=650, remaining=350)
        result = pc.review(pc.LABOR, requests()[pc.LABOR], self.ctx)
        self.assertIsNone(result["summary"]["productivity"])
        issue = next(row for row in result["rows"] if row["rule"] == "progress_balance")
        self.assertEqual(issue["mismatched_fields"], ["actual", "period_actual"])

    def test_multiple_units(self):
        self.assets["pc-boq"]["rows"].append(dict(self.assets["pc-boq"]["rows"][0], BOQ="M", Unit="m³"))
        result = self.ctx.run()
        self.assertEqual(result["summary"]["units"], 2)
        self.assertNotIn("actual", result["summary"])
        self.assertEqual([row["actual"] for row in result["rows"] if row["rule"] == "quantity"], [600, None])

    def test_shift_overlap_and_adjacent(self):
        self.hours.append(dict(self.hours[0], AssignmentUID="more", Shift="S2", Start="16:00", End="18:00",
                               People=1, ActualHours=2))
        self.diary.append(dict(self.diary[0], Ticket="more", Shift="S2", Gross=1))
        self.assertEqual(self.ctx.run()["summary"]["actual_hours"], 482)
        self.hours[-1]["Start"] = "15:59"
        summary = self.ctx.run()["summary"]
        self.assertEqual(summary["overloaded_crew_days"], 1)
        self.assertEqual(summary["peak_crew_people"], 13)
        self.assertIsNone(summary["productivity"])

    def test_duplicate_and_missing_hours(self):
        self.hours.append(self.hours[0].copy())
        self.assertEqual(self.ctx.run()["summary"]["actual_hours"], 480)
        self.hours.pop()
        self.hours[0]["ActualHours"] = None
        summary = self.ctx.run()["summary"]
        self.assertIsNone(summary["actual_hours"])
        self.assertIsNone(summary["productivity"])
        self.assertEqual(summary["feasible_by_due"], 0)

    def test_positive_production_needs_positive_hours_on_that_shift(self):
        self.hours[0]["ActualHours"] = 0
        result = self.ctx.run()
        row = next(r for r in result["rows"] if r["rule"] == "work_without_hours")
        self.assertEqual((row["subject"], row["Ticket"], row["gross"]), ("A20", "T20", 120))
        self.assertEqual(result["summary"]["actual"], 600)
        for field in ("actual_hours", "required_hours", "productivity"):
            self.assertIsNone(result["summary"][field])
        self.assertEqual(result["summary"]["draft_changes"], 0)
        self.diary[0]["Gross"] = self.assets["pc-qa"]["rows"][0]["Accepted"] = 0
        self.assertEqual(self.ctx.run()["summary"]["productivity"], 1.25)

    def test_forecast_counts_are_recomputed_even_for_legacy_packets(self):
        self.ctx.run()
        packet = self.assets["pc-forecast"]
        original = packet["data"].pop("basis")
        for legacy in (True, False):
            if not legacy:
                packet["data"]["basis"] = original
            packet["summary"].update(feasible_by_due=99, late=0, scenarios=99, blocked=42, actual=12345)
            report = pc.review(pc.REPORT, requests()[pc.REPORT], self.ctx)
            self.assertEqual([report["summary"][key] for key in ("scenarios", "feasible_by_due", "late",
                                                                  "blocked", "actual")], [2, 1, 1, 0, 600])
            self.assertTrue(any(row["rule"] == "forecast_totals" for row in report["rows"]))
            self.assertEqual(packet["summary"]["feasible_by_due"], 99)

    def test_forged_forecast_is_checked_against_shift_capacity_before_draft(self):
        self.ctx.run()
        packet = self.assets["pc-forecast"]
        # 10 workers × 8 hours × 3 days = 240 hours, short of the required 320.
        scenario = next(r for r in packet["rows"] if r["rule"] == "scenario" and r["option"] == "B")
        for row in (scenario, packet["data"]["lines"][1]):
            row.update(forecast_finish="2026-07-29", shifts=3, added_hours_by_due=48)
        report = pc.review(pc.REPORT, requests()[pc.REPORT], self.ctx)
        self.assertEqual(report["summary"]["draft_changes"], 0)
        self.assertEqual(report["summary"]["feasible_by_due"], 0)
        self.assertEqual(report["summary"]["late"], 1)
        self.assertTrue(any(row["rule"] == "forecast_balance" and row["option"] == "B" for row in report["rows"]))
        self.assertEqual([row["forecast_finish"] for row in report["data"]["scenarios"]], ["2026-07-31", None])

    def test_other_activity_uses_same_crew(self):
        self.hours.append(dict(self.hours[0], AssignmentUID="other", TaskUID="002", BOQ="other"))
        result = self.ctx.run()
        self.assertEqual(result["summary"]["overloaded_crew_days"], 1)
        self.assertIsNone(result["summary"]["productivity"])

    def test_invalid_data_does_not_fill_in_estimates(self):
        self.diary[0].update(Gross=float("nan"))
        self.assertIsNone(self.ctx.run()["summary"]["actual"])
        self.diary[0].update(Gross=120)
        self.assets["pc-plan"]["rows"][0]["Planned"] = 999
        result = self.ctx.run()
        self.assertTrue(any(row["rule"] == "quantity" and row["outcome"] == "fail" for row in result["rows"]))
        self.assertIsNone(result["summary"]["productivity"])

    def test_blocked_or_missing_future_shifts(self):
        self.shifts[0]["SiteLimit"] = 9
        self.assertEqual(self.ctx.run()["summary"]["blocked"], 1)
        self.shifts[0]["Ready"] = False
        self.assertEqual(self.ctx.run()["summary"]["blocked"], 2)
        self.shifts.append(dict(self.shifts[0], Shift="other"))
        result = self.ctx.run()
        self.assertTrue(any(row["rule"] == "shift_overlap" for row in result["rows"]))
        self.shifts.clear()
        self.assertEqual(self.ctx.run()["summary"]["draft_changes"], 0)

    def test_completed_and_missing_baseline(self):
        self.tasks[0].update(BLStart=None, BLFinish=None)
        result = self.ctx.run()
        self.assertEqual(result["summary"]["feasible_by_due"], 0)
        self.assertTrue(all(r["meets_deadline"] is None for r in result["rows"] if r["rule"] == "scenario"))
        self.tasks[0].update(ActualFinish="2026-07-24", RemainingMin=0)
        self.assertEqual(self.ctx.run()["summary"]["blocked"], 2)
        self.assets["pc-boq"]["rows"][0]["Approved"] = 600
        result = self.ctx.run()
        self.assertEqual(result["summary"]["draft_changes"], 0)
        self.assertTrue(all(r["forecast_finish"] == "2026-07-24" for r in result["rows"]
                            if r["rule"] == "scenario"))


if __name__ == "__main__":
    unittest.main()
