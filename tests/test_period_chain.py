"""R18 through two dated controls reviews and one isolated scheduling store."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from examples.workbench import period_chain as chain, practice
from servers.storage import Project, encode


class PeriodChain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.folder = Path(cls.tmp.name) / "draft"
        cls.base = chain.run(practice.case("R18"))
        cls.amendment = chain.run(practice.case("R18", "revised"), output=cls.folder)
        cls.ctx = Project(cls.folder, "demo-roles")
        cls.steps = {s["stage"]: s for s in cls.amendment["steps"]}

    def test_saved_history_and_retroactive_correction(self):
        for doc, delta in ((self.base, 0), (self.amendment, -5)):
            opening, closing = doc["opening"], doc["summary"]
            self.assertEqual((opening["planned"], opening["actual"], opening["accepted"]), (650, 600, 540))
            self.assertEqual(doc["adjustment"], delta)
            self.assertEqual((closing["planned"], closing["actual"], closing["accepted"],
                              closing["remaining"], closing["pending"]), (780, 700+delta, 630, 300-delta, 70+delta))
            self.assertEqual([r["actual"] for r in doc["curve"]], [120, 240, 360, 480, 600+delta, 700+delta])
            self.assertEqual([r["accepted"] for r in doc["curve"]], [108, 216, 324, 432, 540, 630])
            self.assertEqual((closing["planned_hours"], closing["actual_hours"], closing["productivity"],
                              closing["required_hours"]), (96, 80, 1.25, 240-delta*4//5))
            self.assertEqual(doc["task"]["RemainingMin"], 2400)
        self.assertEqual(self.amendment["corrections"][0]["confirmed_by"], "BB-DC24")
        self.assertEqual(self.base["files"], [])

    def test_reopen_and_follow_every_result(self):
        doc = self.amendment
        self.assertEqual(len(self.steps), 16)
        self.assertEqual(json.loads((self.folder / "chain.json").read_bytes()), doc)
        period = self.ctx.json(doc["period_id"])
        self.assertEqual(json.loads((self.folder / "period.json").read_bytes()), period)
        self.assertEqual(json.loads((self.folder / "controls.json").read_bytes()), self.ctx.json(doc["controls_id"]))
        for step in doc["steps"]:
            receipt = step["response"]
            if "report_id" in receipt:
                self.assertEqual(sha256(encode(self.ctx.rows(receipt["report_id"]))).hexdigest(), step["report_sha256"])
            for key in ("scenario_id", "schedule_id", "result_id"):
                if key in receipt:
                    self.assertEqual(step[key + "_sha256"], self.ctx.revision(receipt[key]))
        for section, ids in (("opening_inputs", "opening_ids"), ("progress_inputs", "current_ids"),
                             ("schedule_inputs", "current_ids")):
            for k, asset in period["data"][section].items():
                self.assertEqual(asset, self.ctx.json(doc[ids][k]))
        report = self.steps["W31/project_controls_report"]
        self.assertEqual(report["args"], {
            key: self.steps["W31/" + tool]["response"]["result_id"] for key, tool in (
                ("schedule_id", "project_schedule_import"), ("progress_id", "progress_quantity_track"),
                ("labor_id", "labor_capacity_review"), ("forecast_id", "schedule_update_review"))})
        self.assertNotEqual(report["args"]["schedule_id"], self.steps["cpm"]["args"]["schedule_id"])
        self.assertEqual(self.steps["cpm"]["args"]["schedule_id"], self.steps["network"]["response"]["schedule_id"])
        forward = self.ctx.json(self.steps["risk"]["args"]["schedule_id"])
        self.assertEqual(forward["controls_report_id"], report["response"]["result_id"])
        self.assertEqual(forward["rows"][0]["duration_work_min"], "from_report")
        for scenario in doc["scenarios"].values():
            self.assertEqual(scenario["controls_report_id"], doc["controls_id"])
        with (self.folder / "decisions.csv").open(encoding="utf-8-sig", newline="") as f:
            self.assertEqual([row["source"] for row in csv.DictReader(f)], [d["source"] for d in doc["decisions"]])

    def test_holiday_cost_staffing_and_replay(self):
        for doc, finish, peak, cost, total in (
                (self.base, "2026-07-31", 12, 9300000, [12, 10, 10, 0, 0]),
                (self.amendment, "2026-08-03", 10, 8500000, [10, 8, 8, 8, 0])):
            self.assertEqual([d["day"] for d in doc["daily"]],
                             ["2026-07-28", "2026-07-30", "2026-07-31", "2026-08-03", "2026-08-04"])
            self.assertEqual([d["finish"] for d in doc["daily"]], total)
            self.assertEqual([d["peak"] for d in doc["daily"]], [8, 8, 8, 8, 2])
            plans = doc["scenarios"]
            fast, low = plans["finish"]["solution"], plans["peak"]["solution"]
            self.assertEqual((fast["finish"][:10], fast["peak"], fast["cost_vnd"]), (finish, peak, cost))
            self.assertEqual((low["finish"][:10], low["peak"], low["cost_vnd"]), ("2026-08-04", 8, 8500000))
            self.assertIsNone(plans["blocked"]["solution"])
            self.assertGreater(plans["blocked"]["rejections"]["001"]["people"], 0)
            self.assertEqual(doc["risk"]["target"], "2026-08-03T16:00:00+07:00")
            self.assertEqual((doc["risk"]["trials"], doc["risk"]["seed"], doc["risk"]["late_trials"]),
                             (1000, 42, 489))
            self.assertEqual(doc["risk"]["p80"], "2026-08-04T10:47:00+07:00")
            self.assertEqual([r["reason"] for r in doc["unsupported"]],
                             ["PERIOD_UNSUPPORTED_SHIFT", "PERIOD_MIXED_CALENDARS", "PERIOD_UNSUPPORTED_RELATION"])
        self.assertEqual(self.steps["risk"]["report_sha256"], self.steps["risk-repeat"]["report_sha256"])

    def test_read_actual_charts(self):
        try:
            from openpyxl import load_workbook
        except ImportError:
            self.assertNotIn("weekly.xlsx", self.amendment["files"])
            return
        book = load_workbook(self.folder / "weekly.xlsx")
        self.addCleanup(book.close)
        self.assertEqual(book.active.title, "Chốt hai tuần")
        self.assertEqual([c.value for c in book.active[6][1:5]], [600, -5, 100, 695])
        self.assertEqual([c.value for c in book["Lũy kế"][10][5:8]], [780, 695, 630])
        self.assertEqual(book["Lũy kế"]["B10"].value, "001")
        self.assertEqual(book["Nhân lực ngày"]["C9"].value, 2)
        self.assertEqual(book["So lịch hai mũi"]["E5"].value, 8500000)
        self.assertIsNone(book["So lịch hai mũi"]["E7"].value)
        for name, columns, last in (("Lũy kế", "FGH", 10), ("Nhân lực ngày", "BC", 9)):
            chart, = book[name]._charts
            self.assertEqual([s.val.numRef.f for s in chart.series],
                             [f"'{name}'!${col}$5:${col}${last}" for col in columns])
        self.assertEqual(book["Chuỗi lệnh"].max_row, 20)
        self.assertTrue(all(c.data_type != "f" for ws in book for row in ws for c in row))

    def test_reject_incomplete_tampered_or_overwritten_handoff(self):
        new = self.folder / "rejected"
        with self.assertRaisesRegex(ValueError, "PERIOD_SOURCE_ON_HOLD"):
            chain.run(practice.case("R18", "invalid"), output=new)
        self.assertFalse(new.exists())
        with self.assertRaises(FileExistsError):
            chain.run(practice.case("R18"), output=self.folder)
        self.assertEqual(json.loads((self.folder / "chain.json").read_bytes()), self.amendment)
        packet = practice.case("R18")
        packet["assets"][packet["args"]["source_id"]]["mode"] = "project"
        with self.assertRaisesRegex(ValueError, "PERIOD_EXPECTED_SAMPLE"):
            chain.run(packet)
        for table, field, value, error in (("pc-plan", "Day", "2026-07-17", "PERIOD_PLAN_LINK"),
                ("pc-diary", "Revision", "C", "PERIOD_DIARY_LINK"),
                ("pc-qa", "Record", "BBXX", "PERIOD_ACCEPTANCE_LINK")):
            data = self.ctx.json(self.amendment["period_id"])["data"]
            data["progress_inputs"][table]["rows"][0][field] = value
            with self.assertRaisesRegex(ValueError, error):
                chain._ledger(data["opening_inputs"], data["progress_inputs"])

    def test_no_excel_dependency(self):
        folder = Path(self.tmp.name) / "without-excel"
        with patch.dict(sys.modules, {"openpyxl": None}):
            result = chain.run(practice.case("R18"), output=folder)
        self.assertEqual(result["summary"], self.base["summary"])
        self.assertNotIn("weekly.xlsx", result["files"])
        self.assertTrue((folder / "decisions.csv").is_file())
