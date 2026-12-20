from copy import deepcopy
import json
from pathlib import Path
import unittest

from servers.version import VERSION

from jsonschema import Draft202012Validator as Schema, FormatChecker

from servers.planning_lookahead import run, spec


SKILL = Path(__file__).resolve().parents[1] / "skills" / "planning-lookahead"
MON, TUE, WED, THU, FRI = [f"2026-07-{d}" for d in range(27, 32)]


def link(key, lag=0):
    return dict(activity_id=key, relation="FS", lag_days=lag)


def task(key, days=1, *preds, start=MON, finish=MON, **changes):
    row = dict(activity_id=key, wbs_id="01.01", baseline_start=start, baseline_finish=finish,
               status="not_started", actual_start=None, actual_finish=None, remaining_days=days,
               predecessors=list(preds))
    return {**row, **changes}


def snapshot(*activities, **changes):
    data = dict(source="DEMO-01", revision="R.2", baseline_id="BL-1", data_date="2026-07-26",
                calendar=dict(weekdays=[1, 2, 3, 4, 5], holidays=[]), lookahead_days=5,
                activities=list(activities))
    return {**data, **changes}


def index(rows):
    return {r["activity_id"]: r for r in rows}


class PlanningLookahead(unittest.TestCase):
    def forecast(self, args):
        contract = spec()
        Schema(contract["inputSchema"], format_checker=FormatChecker()).validate(args)
        before = deepcopy(args)
        result = run(args)
        self.assertEqual(args, before)
        Schema(contract["outputSchema"], format_checker=FormatChecker()).validate(result)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        return result

    def invalid(self, args, code):
        with self.assertRaisesRegex(ValueError, f"^{code}$"):
            run(args)

    def test_closed_bounded_schema(self):
        def check(node):
            if isinstance(node, dict):
                self.assertNotIn("$ref", node)
                if node.get("type") == "object":
                    self.assertIs(node["additionalProperties"], False)
                    self.assertCountEqual(node["required"], node["properties"])
                if node.get("type") == "array":
                    self.assertLessEqual(node["minItems"], node["maxItems"])
                if node.get("type") == "integer":
                    self.assertLessEqual(node["minimum"], node["maximum"])
                if node.get("type") == "string" and "enum" not in node:
                    self.assertLessEqual(node["minLength"], node["maxLength"])
                for child in node.values():
                    check(child)
            elif isinstance(node, list):
                for child in node:
                    check(child)

        contract = spec()
        self.assertEqual(contract["name"], "planning_lookahead")
        check(contract)
        for direction in ("inputSchema", "outputSchema"):
            Schema.check_schema(contract[direction])
        validator = Schema(contract["inputSchema"], format_checker=FormatChecker())
        for args in (snapshot(task("A", extra=True)), snapshot(task("A"), source="../log"),
                     snapshot(task("A", 1, link("A", -1))), snapshot(task("A"), data_date="2026-02-29")):
            self.assertFalse(validator.is_valid(args))

    def test_skill_example_and_delay(self):
        from servers.catalog import package

        case = json.loads((SKILL / "examples/case.json").read_text(encoding="utf-8"))
        self.assertEqual(set(case), {"tool", "input", "output"})
        self.assertEqual(case["tool"], spec()["name"])
        entry, prompt = package(SKILL, {case["tool"]: {**spec(), "effect": "read"}})
        self.assertEqual(prompt, "planning-lookahead")
        self.assertEqual(entry["frontmatter"]["metadata"]["version"], VERSION)
        result = self.forecast(case["input"])
        self.assertEqual(result, case["output"])
        self.assertEqual(result["critical_path"], ["THEP-01", "NT-01"])
        self.assertEqual((result["forecast_finish"], result["finish_variance_days"]), ("2026-08-06", 2))
        self.assertEqual(result["late_count"], 3)
        rows = index(result["activities"])
        self.assertIsNone(rows["BG-01"]["float_days"])
        self.assertEqual(rows["THEP-01"]["forecast_start"], WED)
        self.assertEqual(rows["THEP-01"]["early_start"], "2026-08-03")
        self.assertEqual(rows["MEP-01"]["float_days"], 2)
        alerts = index(result["lookahead"])
        self.assertNotIn("BG-01", alerts)
        self.assertEqual(alerts["NT-01"]["signal"], "pushed_out")
        self.assertEqual([b["activity_id"] for b in alerts["NT-01"]["blockers"]], ["THEP-01", "MEP-01"])
        self.assertIn("THEP-01", alerts["NT-01"]["recommendation"])

    def test_diamond_backward_pass_and_independent_branch(self):
        data = snapshot(task("D", 1, link("B"), link("C"), start=THU, finish=THU),
                        task("C", 1, link("A"), start=TUE, finish=TUE), task("A"),
                        task("B", 2, link("A"), start=TUE, finish=WED), task("Z", 1))
        result = self.forecast(data)
        self.assertEqual(result["critical_path"], ["A", "B", "D"])
        self.assertEqual(result["forecast_finish"], THU)
        self.assertEqual(result["finish_variance_days"], 0)
        rows = index(result["activities"])
        self.assertEqual([rows[k]["float_days"] for k in "ABCDZ"], [0, 0, 1, 0, 3])
        self.assertEqual(rows["C"]["late_start"], WED)
        self.assertEqual(rows["B"]["late_finish"], WED)
        self.assertEqual(rows["D"]["critical_predecessors"], ["B"])
        self.assertEqual(index(result["lookahead"])["C"]["signal"], "on_track")

    def test_equal_drivers_with_lag_and_shuffled_input(self):
        args = snapshot(task("C", 2), task("B"), task("D", 1, link("C"), link("B", 1)))
        result = self.forecast(args)
        rows = index(result["activities"])
        self.assertEqual(rows["D"]["critical_predecessors"], ["B", "C"])
        self.assertEqual(rows["B"]["late_finish"], MON)
        self.assertEqual(result["critical_path"], ["B", "D"])
        self.assertEqual(result["forecast_finish"], WED)
        args["activities"][-1]["predecessors"].reverse()
        args["activities"].reverse()
        args["calendar"]["weekdays"].reverse()
        self.assertEqual(run(args), result)

    def test_completed_predecessor_consumes_lag_before_cut(self):
        done = task("A", 0, status="completed", actual_start=MON, actual_finish=MON)
        args = snapshot(done, task("B", 1, link("A", 2), start=THU, finish=THU), data_date=TUE)
        result = self.forecast(args)
        self.assertEqual(result["forecast_finish"], THU)
        self.assertEqual(result["critical_path"], ["B"])
        self.assertEqual(result["lookahead"][0]["blockers"],
                         [dict(activity_id="A", reason="lag", lag_days=2, release_date=THU)])
        args["data_date"] = WED
        self.assertEqual(run(args)["lookahead"][0]["blockers"], [])

    def test_no_remaining_work_and_actual_early_finish(self):
        data = snapshot(task("A", 0, finish=THU, status="completed", actual_start=MON, actual_finish=TUE),
                        data_date=FRI)
        result = self.forecast(data)
        self.assertEqual(result["forecast_finish"], TUE)
        self.assertEqual(result["finish_variance_days"], -2)
        self.assertEqual(result["critical_path"], [])
        self.assertEqual(result["lookahead"], [])
        for key in ("early_start", "late_start", "late_finish", "float_days"):
            self.assertIsNone(result["activities"][0][key])

    def test_window_boundaries_and_baseline_not_a_constraint(self):
        args = snapshot(task("A", 2, start=THU, finish=FRI),
                        task("B", 1, link("A"), start=WED, finish=WED),
                        task("C", 1, link("A"), start=FRI, finish=FRI), lookahead_days=2)
        result = self.forecast(args)
        self.assertEqual(result["window_end"], TUE)
        self.assertEqual([r["activity_id"] for r in result["lookahead"]], ["A"])
        self.assertEqual(result["finish_variance_days"], -2)
        args["lookahead_days"] = 3
        self.assertEqual(set(index(run(args)["lookahead"])), set("ABC"))

    def test_custom_week_leap_day_and_holiday(self):
        config = dict(weekdays=[4, 6], holidays=["2024-03-02"])
        args = snapshot(task("A", 2, start="2024-02-29", finish="2024-03-07"),
                        calendar=config, data_date="2024-02-28", lookahead_days=2)
        result = self.forecast(args)
        self.assertEqual(result["window_start"], "2024-02-29")
        self.assertEqual(result["forecast_finish"], "2024-03-07")
        self.assertEqual(result["window_end"], result["forecast_finish"])

    def test_invalid_network(self):
        self.invalid(snapshot(task("A"), task("A")), "DUPLICATE_ACTIVITY")
        self.invalid(snapshot(task("A", 1, link("B"))), "MISSING_PREDECESSOR")
        self.invalid(snapshot(task("A", 1, link("A"))), "CYCLE")
        self.invalid(snapshot(task("A", 1, link("B")), task("B", 1, link("A")), task("C")), "CYCLE")
        self.invalid(snapshot(task("A"), task("B", 1, link("A"), link("A", 2))), "DUPLICATE_PREDECESSOR")
        self.invalid(snapshot(task("A"), task("B", 1, {**link("A"), "relation": "SS"})), "UNSUPPORTED_RELATION")
        self.invalid(snapshot(task("A"), task("B", 1, link("A", -1))), "BAD_INTEGER")

    def test_invalid_actuals_and_status(self):
        for row in (task("A", 0), task("A", status="other"), task("A", actual_start=MON),
                    task("A", status="in_progress"), task("A", status="in_progress", actual_start=MON,
                                                           actual_finish=TUE),
                    task("A", 0, status="completed", actual_finish=MON),
                    task("A", 1, status="completed", actual_start=MON, actual_finish=TUE)):
            with self.subTest(row=row):
                self.invalid(snapshot(row, data_date=WED), "STATUS_CONFLICT")
        self.invalid(snapshot(task("A", status="in_progress", actual_start=MON)), "FUTURE_ACTUAL")
        self.invalid(snapshot(task("A", 0, status="completed", actual_start=TUE, actual_finish=MON),
                              data_date=TUE), "ACTUAL_ORDER")
        b = task("B", 1, link("A", 1), status="in_progress", actual_start=TUE)
        self.invalid(snapshot(task("A"), b, data_date=TUE), "ACTUAL_FS_CONFLICT")
        done = task("A", 0, status="completed", actual_start=MON, actual_finish=MON)
        self.invalid(snapshot(done, b, data_date=TUE), "ACTUAL_FS_CONFLICT")
        b["actual_start"] = WED
        self.assertEqual(self.forecast(snapshot(done, b, data_date=WED))["forecast_finish"], THU)

    def test_invalid_dates_calendar_and_horizon(self):
        for day in ("20260201", "2026-02-29", "2026-W30-1", None, 20260727):
            self.invalid(snapshot(task("A"), data_date=day), "BAD_DATE")
        self.invalid(snapshot(task("A", start=TUE)), "BASELINE_ORDER")
        self.invalid(snapshot(task("A", finish="2026-08-01")), "NONWORKING_DATE")
        self.invalid(snapshot(task("A"), calendar=dict(weekdays=[1], holidays=[MON])), "NONWORKING_DATE")
        for week, holidays, code in (([], [], "BAD_SIZE"), ([0], [], "BAD_INTEGER"),
                                     ([True], [], "BAD_INTEGER"), ([1, 1], [], "DUPLICATE_CALENDAR_ENTRY"),
                                     ([1], [TUE, TUE], "DUPLICATE_CALENDAR_ENTRY")):
            self.invalid(snapshot(task("A"), calendar=dict(weekdays=week, holidays=holidays)), code)
        self.invalid(snapshot(task("A"), data_date="9999-12-31"), "DATE_HORIZON")
        self.invalid(snapshot(task("A", 365), task("B", 365, link("A")),
                              calendar=dict(weekdays=[1], holidays=[])), "DATE_HORIZON")

    def test_raw_input_boundaries_and_unsafe_fields(self):
        self.invalid(None, "BAD_FIELDS")
        self.invalid(snapshot(), "BAD_SIZE")
        self.invalid(snapshot(*[task(str(i)) for i in range(65)]), "BAD_SIZE")
        self.invalid(snapshot(task("A", extra="x")), "BAD_FIELDS")
        self.invalid(snapshot(task("A", predecessors=[{"activity_id": "A"}])), "BAD_FIELDS")
        self.invalid(snapshot(task("A"), command="extra"), "BAD_FIELDS")
        for value in ("", " ", "../p", "D:\\file", "=1+1", "X\n", "X" * 49, None, 3):
            self.invalid(snapshot(task("A"), source=value), "BAD_CODE")
            self.invalid(snapshot(task("A"), revision=value), "BAD_CODE")
            self.invalid(snapshot(task(value)), "BAD_CODE")
        for value in (False, -1, 366, 1.5, "2"):
            self.invalid(snapshot(task("A", value)), "BAD_INTEGER")
        for value in (True, 0, 43):
            self.invalid(snapshot(task("A"), lookahead_days=value), "BAD_INTEGER")


if __name__ == "__main__":
    unittest.main()
