from copy import deepcopy
import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator as Schema, FormatChecker

from servers import lot_schedule, planning_lookahead, qs_wall_boq


def example(skill):
    path = Path(__file__).resolve().parents[1] / "skills" / skill / "examples" / "case.json"
    return json.loads(path.read_bytes())


def link(wall="T01", activity="THEP-01", wbs="01.02"):
    return dict(wall_id=wall, activity_id=activity, wbs_id=wbs)


class LotSchedule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = Schema(lot_schedule.links_schema())
        cls.outputs = Schema(lot_schedule.output_schema(), format_checker=FormatChecker())
        cls.qs_case = example("qs-wall-boq")
        cls.planning_case = example("planning-lookahead")

    def setUp(self):
        self.qs = deepcopy(self.qs_case["output"])
        self.planning = deepcopy(self.planning_case["output"])

    def check(self, links):
        self.inputs.validate(links)
        before = deepcopy((self.qs, self.planning, links))
        result = lot_schedule.evaluate(self.qs, self.planning, links)
        self.assertEqual(before, (self.qs, self.planning, links))
        self.outputs.validate(result)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        return result

    def invalid(self, links, error):
        with self.assertRaisesRegex(ValueError, f"^{error}$"):
            lot_schedule.evaluate(self.qs, self.planning, links)

    def test_computed_skill_examples_preserve_wall_order_and_count(self):
        self.qs = qs_wall_boq.run(self.qs_case["input"])
        self.planning = planning_lookahead.run(self.planning_case["input"])
        self.assertEqual(self.qs["lines"][0]["count"], 2)
        self.assertEqual(self.qs["unmapped"], ["T04"])
        out = self.check([link("T04", "MEP-01", "01.03"), link("T02"),
                          link("T03", "BG-01", "01.01"), link("T01")])
        self.assertTrue(out["complete"])
        self.assertEqual(out["late_activities"], ["THEP-01", "MEP-01"])
        self.assertEqual([l["wall_id"] for l in out["lines"]], ["T01", "T02", "T03", "T04"])
        self.assertEqual(out["lines"][0], dict(**link(), forecast_finish="2026-08-04",
                                               finish_variance_days=2, status="mapped"))
        self.assertEqual(out["lines"][-1]["forecast_finish"], "2026-08-03")
        self.assertEqual(out["lines"][2]["finish_variance_days"], 0)

    def test_empty_links_leave_every_wall_visible(self):
        out = self.check([])
        self.assertFalse(out["complete"])
        self.assertEqual(out["late_activities"], [])
        self.assertEqual(out["lines"], [
            dict(wall_id=w["wall_id"], activity_id="", wbs_id="", forecast_finish="",
                 finish_variance_days=None, status="unmapped") for w in self.qs["lines"]])

    def test_shared_late_job_counted_once_even_when_coverage_incomplete(self):
        out = self.check([link("T03"), link("T01")])
        self.assertFalse(out["complete"])
        self.assertEqual(out["late_activities"], ["THEP-01"])
        self.assertEqual([l["status"] for l in out["lines"]],
                         ["mapped", "unmapped", "mapped", "unmapped"])

    def test_early_completed_work_and_unrelated_delays_are_not_late(self):
        args = deepcopy(self.planning_case["input"])
        args["activities"][0]["baseline_finish"] = "2026-07-29"
        self.planning = planning_lookahead.run(args)
        self.assertGreater(self.planning["late_count"], 0)
        out = self.check([link(activity="BG-01", wbs="01.01")])
        self.assertEqual(out["lines"][0]["finish_variance_days"], -1)
        self.assertEqual(out["late_activities"], [])

    def test_duplicate_mapping_rejected_even_if_same_activity(self):
        for second in (link(), link(activity="MEP-01", wbs="01.03")):
            self.invalid([link(), second], "DUPLICATE_WALL_LINK")

    def test_exact_reference_checks_and_no_wbs_fallback(self):
        for wall in ("T99", "t01"):
            self.invalid([link(wall)], "UNKNOWN_WALL")
        for activity in ("THIEU", "thep-01"):
            self.invalid([link(activity=activity)], "UNKNOWN_ACTIVITY")
        self.invalid([link(wbs="01.03")], "WBS_MISMATCH")

    def test_closed_schemas_and_wrong_link_fields(self):
        for schema in (lot_schedule.links_schema(), lot_schedule.output_schema()):
            Schema.check_schema(schema)
        for bad in (None, {}, "text", [link()] * 65):
            self.assertFalse(self.inputs.is_valid(bad))
            self.invalid(bad, "BAD_SCHEDULE_LINKS")
        for bad in (None, {}, {**link(), "execute": True}, {"wall_id": "T01"}):
            self.assertFalse(self.inputs.is_valid([bad]))
            self.invalid([bad], "BAD_SCHEDULE_LINK")
        for bad in (None, [], 1, "", "T01 ", "../T01", "a" * 49):
            self.assertFalse(self.inputs.is_valid([link(bad)]))
            self.invalid([link(bad)], "BAD_SCHEDULE_CODE")

    def test_schema_separates_unmapped_from_measured_zero(self):
        result = self.check([link()])
        for index, edits in ((0, {"forecast_finish": ""}), (0, {"finish_variance_days": None}),
                             (1, {"finish_variance_days": 0}), (1, {"wbs_id": "01.01"}),
                             (0, {"extra": True})):
            altered = deepcopy(result)
            altered["lines"][index].update(edits)
            self.assertFalse(self.outputs.is_valid(altered))
        self.assertFalse(self.outputs.is_valid({**result, "late_activities": ["THEP-01"] * 2}))

    def test_ambiguous_sources_fail_before_mapping(self):
        self.qs["lines"][1]["wall_id"] = "t01"
        self.invalid([link()], "DUPLICATE_WALL")
        self.qs = self.qs_case["output"]
        self.planning["activities"].append(self.planning["activities"][0])
        self.invalid([], "DUPLICATE_ACTIVITY")

    def test_missing_or_invalid_source_rows_do_not_report_complete(self):
        for bad in (None, {}, {"lines": []}, {"lines": [None]}):
            self.qs = bad
            self.invalid([], "BAD_SCHEDULE_SOURCE")

    def test_invalid_finish_or_boolean_variance_rejected(self):
        task = next(t for t in self.planning["activities"] if t["activity_id"] == "THEP-01")
        for bad in (True, False, None, 1.5, 7321):
            task["finish_variance_days"] = bad
            self.invalid([link()], "BAD_FINISH_VARIANCE")
        task["finish_variance_days"] = 2
        for bad in (None, "2026-02-30", "20260804"):
            task["forecast_finish"] = bad
            self.invalid([link()], "BAD_FORECAST_FINISH")

    def test_full_lot_uses_one_shared_activity(self):
        self.qs["lines"] = [dict(self.qs["lines"][0], wall_id=f"T{i}") for i in range(64)]
        out = self.check([link(f"T{i}") for i in reversed(range(64))])
        self.assertTrue(out["complete"])
        self.assertEqual(len(out["lines"]), 64)
        self.assertEqual(out["late_activities"], ["THEP-01"])
