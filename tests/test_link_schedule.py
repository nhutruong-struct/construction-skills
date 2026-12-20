from copy import deepcopy
import json
import unittest

from jsonschema import Draft202012Validator, FormatChecker

from servers import link_schedule, planning_lookahead


THU, FRI = "2026-07-30", "2026-07-31"
HOLIDAY, TUE, WED, NEXT_THU = ("2026-08-03", "2026-08-04", "2026-08-05", "2026-08-06")


def snapshot():
    # Friday close. Monday is a holiday, so Friday and Tuesday absorb the two days of FS lag.
    done = dict(activity_id="A", wbs_id="W.1", baseline_start=THU, baseline_finish=FRI,
                status="completed", actual_start=THU, actual_finish=THU,
                remaining_days=0, predecessors=[])
    pending = dict(activity_id="B", wbs_id="W.2", baseline_start=TUE, baseline_finish=WED,
                   status="not_started", actual_start=None, actual_finish=None, remaining_days=2,
                   predecessors=[dict(activity_id="A", relation="FS", lag_days=2)])
    report = dict(source="P6", revision="A", data_date=FRI, baseline_id="BL", calendar_id="C",
                  activities=[dict(activity_id="A", wbs_id="W.1", forecast_start=THU,
                                   forecast_finish=THU, finish_variance_days=-1),
                              dict(activity_id="B", wbs_id="W.2", forecast_start=WED,
                                   forecast_finish=NEXT_THU, finish_variance_days=1)])
    return dict(source="P6", revision="A", baseline_id="BL", data_date=FRI, lookahead_days=5,
                calendar=dict(weekdays=[1, 2, 3, 4, 5], holidays=[HOLIDAY]),
                activities=[pending, done], calendar_id="C", timezone="Asia/Ho_Chi_Minh",
                wbs=[dict(wbs_id="W", kind="summary"), dict(wbs_id="W.1", kind="work"),
                     dict(wbs_id="W.2", kind="work")], planning_report=report)


class LinkSchedule(unittest.TestCase):
    def check(self, schedule, blocked=()):
        before = deepcopy(schedule)
        schema = link_schedule.input_schema()
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(schedule)
        result = link_schedule.evaluate(schedule)
        self.assertEqual(schedule, before)
        self.assertEqual(set(result), {"issues", "blocked_activities", "forecast"})
        self.assertEqual(result["blocked_activities"], list(blocked))
        fields = planning_lookahead.spec()["inputSchema"]["properties"]
        self.assertEqual(result["forecast"], planning_lookahead.run({k: before[k] for k in fields}))
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        for row in result["issues"]:
            self.assertEqual(set(row), {"code", "subject", "message"})
            self.assertRegex(row["code"], r"^[A-Z_]+$")
            self.assertTrue(0 < len(row["subject"]) <= 100)
            self.assertTrue(0 < len(row["message"]) <= 320)
        return result

    def invalid(self, schedule, error):
        before = deepcopy(schedule)
        with self.assertRaisesRegex(ValueError, f"^{error}$"):
            link_schedule.evaluate(schedule)
        self.assertEqual(schedule, before)

    def test_closed_schema_and_independent_workday_forecast(self):
        Draft202012Validator.check_schema(link_schedule.input_schema())
        result = self.check(snapshot())
        self.assertEqual(result["issues"], [])
        forecast = result["forecast"]
        self.assertEqual(forecast["window_start"], TUE)
        self.assertEqual(forecast["forecast_finish"], NEXT_THU)
        self.assertEqual(forecast["finish_variance_days"], 1)
        self.assertEqual(forecast["late_count"], 1)

    def test_block_only_missing_and_summary_assignments(self):
        data = snapshot()
        data["wbs"][1]["kind"] = "summary"
        data["wbs"][2]["wbs_id"] = "w.2"
        result = self.check(data, ["A", "B"])
        self.assertCountEqual([(x["subject"], x["code"]) for x in result["issues"]],
                              [("A", "SUMMARY_WBS"), ("B", "MISSING_WBS"), ("w.2", "EXTRA_WBS")])
        data["wbs"].reverse()
        data["activities"].reverse()
        data["planning_report"]["activities"].reverse()
        self.assertEqual(link_schedule.evaluate(data), result)

    def test_empty_register_and_empty_report_preserve_all_tasks(self):
        data = snapshot()
        data["wbs"] = []
        data["planning_report"]["activities"] = []
        result = self.check(data, ["A", "B"])
        self.assertCountEqual([x["code"] for x in result["issues"]],
                              ["MISSING_WBS", "MISSING_PLANNING_ACTIVITY"] * 2)

    def test_report_presence_is_case_sensitive(self):
        data = snapshot()
        data["planning_report"]["activities"][0]["activity_id"] = "a"
        result = self.check(data)
        self.assertCountEqual([(x["subject"], x["code"]) for x in result["issues"]],
                              [("A", "MISSING_PLANNING_ACTIVITY"), ("a", "EXTRA_PLANNING_ACTIVITY")])

    def test_trace_mismatches_are_reported_separately(self):
        data = snapshot()
        data["planning_report"].update(source="p6", revision="B", baseline_id="BL-2",
                                       calendar_id="c", data_date=THU)
        result = self.check(data)
        self.assertCountEqual([row["code"] for row in result["issues"]],
                              [f"PLANNING_{name}_MISMATCH" for name in
                               ("SOURCE", "REVISION", "BASELINE", "CALENDAR", "DATE")])

    def test_report_discrepancies_do_not_override_computed_values(self):
        data = snapshot()
        data["planning_report"]["activities"][1].update(
            wbs_id="W", forecast_start=HOLIDAY, forecast_finish=TUE, finish_variance_days=-1)
        result = self.check(data)
        self.assertEqual({row["subject"] for row in result["issues"]}, {"B"})
        self.assertCountEqual([row["code"] for row in result["issues"]],
                              [f"PLANNING_{name}_MISMATCH" for name in
                               ("WBS", "START", "FINISH", "VARIANCE")])

    def test_duplicate_ids_in_each_table(self):
        data = snapshot()
        for rows, error in ((data["wbs"], "DUPLICATE_WBS"),
                            (data["activities"], "DUPLICATE_ACTIVITY"),
                            (data["planning_report"]["activities"], "DUPLICATE_PLANNING_ACTIVITY")):
            with self.subTest(error=error):
                rows.append(deepcopy(rows[0]))
                self.invalid(data, error)
                rows.pop()

    def test_registered_work_node_can_have_multiple_activities(self):
        data = snapshot()
        data["wbs"].pop()
        data["activities"][0]["wbs_id"] = "W.1"
        data["planning_report"]["activities"][1]["wbs_id"] = "W.1"
        self.assertEqual(self.check(data)["issues"], [])

    def test_size_limits_are_inclusive(self):
        data = snapshot()
        report = data["planning_report"]["activities"]
        for i in range(62):
            key = f"B.{i}"
            data["activities"].append(dict(data["activities"][0], activity_id=key))
            report.append(dict(report[1], activity_id=key))
        data["wbs"].extend(dict(wbs_id=f"S.{i}", kind="summary") for i in range(125))
        self.assertEqual(self.check(data)["issues"], [])
        for rows in (data["wbs"], data["activities"], report):
            rows.append(rows[0])
            self.invalid(data, "BAD_SIZE")
            rows.pop()

    def test_no_truncation_at_maximum_mismatch_count(self):
        data = snapshot()
        data["wbs"] = [dict(wbs_id=f"S{i}", kind="work") for i in range(128)]
        report = data["planning_report"]
        report.update(source="x" * 48, revision="B", baseline_id="BL2", calendar_id="D", data_date=THU)
        ids = [str(i).zfill(48) for i in range(64)]
        data["activities"] = [dict(data["activities"][1], activity_id=k, wbs_id="z" * 48) for k in ids]
        report["activities"] = [dict(report["activities"][1], activity_id=k, wbs_id="y" * 48) for k in ids]
        result = self.check(data, ids)
        self.assertEqual(len(result["issues"]), 5 + 128 + 64 * 5)

    def test_closed_raw_contract(self):
        self.invalid(None, "BAD_FIELDS")
        for field in snapshot():
            data = snapshot()
            del data[field]
            self.invalid(data, "BAD_FIELDS")
        data = snapshot()
        report = data["planning_report"]
        validator = Draft202012Validator(link_schedule.input_schema())
        for row in (data, report, data["wbs"][0], report["activities"][0]):
            row["extra"] = True
            self.invalid(data, "BAD_FIELDS")
            self.assertFalse(validator.is_valid(data))
            del row["extra"]

    def test_unsafe_codes_and_invalid_kinds(self):
        for value in ("", "Á", "B..2", "B\n", "B" * 49, "../a", 12, None, []):
            data = snapshot()
            report = data["planning_report"]
            for row, key in ((data, "calendar_id"), (data["wbs"][0], "wbs_id"),
                             (report, "source"), (report, "revision"), (report, "baseline_id"),
                             (report, "calendar_id"), (report["activities"][1], "activity_id"),
                             (report["activities"][1], "wbs_id")):
                original, row[key] = row[key], value
                self.invalid(data, "BAD_CODE")
                row[key] = original
            data["wbs"][0]["kind"] = value
            self.invalid(data, "BAD_WBS_KIND")

    def test_report_dates_and_day_count(self):
        for value in ("2026-W31-5", "20260731", "2026-02-29", FRI + "T23:59:59", [], None):
            data = snapshot()
            report = data["planning_report"]
            for row, key in ((report, "data_date"), (report["activities"][0], "forecast_start"),
                             (report["activities"][0], "forecast_finish")):
                original, row[key] = row[key], value
                self.invalid(data, "BAD_DATE")
                row[key] = original
        for value in (True, False, 1.0, -7321, 7321, "1", None):
            data = snapshot()
            data["planning_report"]["activities"][0]["finish_variance_days"] = value
            self.invalid(data, "BAD_INTEGER")

    def test_invalid_timezone_calendar_actuals_and_network(self):
        data = snapshot()
        self.invalid(dict(data, timezone="UTC"), "BAD_TIMEZONE")
        self.invalid(dict(data, data_date=FRI + "T16:59:59Z"), "BAD_DATE")
        self.invalid(dict(data, calendar=dict(weekdays=[True], holidays=[])), "BAD_INTEGER")
        self.invalid(dict(data, calendar=dict(weekdays=[1, 1], holidays=[])), "DUPLICATE_CALENDAR_ENTRY")
        self.invalid(dict(data, data_date="2026-07-29"), "FUTURE_ACTUAL")
        data["activities"][0]["predecessors"][0]["activity_id"] = "B"
        self.invalid(data, "CYCLE")


if __name__ == "__main__":
    unittest.main()
