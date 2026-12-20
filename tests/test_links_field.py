"""Exercise two linked field routes with the same worker dispatch as isolated releases."""

from copy import deepcopy
from hashlib import sha256
import json
import unittest

from examples.workbench import links_field, trial
from servers import (controls_management, design_coordination, package_review, pc_review, reviews,
                     schedule_analysis, site_design, trade_shift_review)
from servers.storage import encode


WORKERS = {name: worker for worker in (controls_management, design_coordination, package_review, pc_review,
                                       site_design, trade_shift_review) for name in worker.contracts()}


class ScenarioStore(trial.Samples):
    def json(self, key):
        return json.loads(self.read(key))

    def put(self, kind, data):
        if kind != "json":
            raise ValueError("Unexpected scenario format")
        self._assets["scenario-test"] = encode(data)
        return "scenario-test"

    def report(self, rows):
        encode(list(rows))
        return "report-test"


def review(name, case):
    if name == schedule_analysis.OPTIMIZE:
        ctx = ScenarioStore(case["assets"])
        response = schedule_analysis.run(name, case["args"], ctx)
        return ctx.json(response["scenario_id"])
    ctx = reviews.Sources(trial.Samples(case["assets"]))
    result = WORKERS[name].review(name, case["args"], ctx)
    return dict(result, trace=ctx.trace(name, case["args"]))


class LinkedFieldRoutes(unittest.TestCase):
    def test_routes_have_independently_calculated_values_and_same_keys(self):
        survey, shift = links_field.run(review)
        self.assertEqual((survey["id"], shift["id"]), (3, 4))
        for route in (survey, shift):
            self.assertEqual(set(route), {"id", "title", "change", "before", "after", "steps", "reviewer", "outcome"})
            self.assertEqual(set(route["before"]), set(route["after"]))
            self.assertTrue(all(step["role"].startswith("vn-") for step in route["steps"]))
        self.assertEqual(survey["before"]["opening_mm"], (1500 - 1000))
        self.assertEqual(survey["after"]["opening_mm"], (1520 - 1000))
        self.assertEqual((survey["before"]["as_built_dx_mm"], survey["after"]["as_built_dx_mm"]), (1501 - 1500, 1501 - 1520))
        people = ("monday_people", "tuesday_people", "wednesday_people")
        self.assertEqual(tuple(shift["before"][k] for k in people), (4 + 2, 4, 0))
        self.assertEqual(tuple(shift["after"][k] for k in people), (2, 4, 4))
        self.assertEqual(shift["after"]["required_person_hours"], (84 - 28) * 28 / 28)

    def test_design_width_handoff_reaches_bim_and_draft_dimensions(self):
        calls = []

        def trace(name, case):
            result = review(name, case)
            calls.append((name, case, result))
            return result

        links_field._route3(trace)
        pass_to_bim = [case for name, case, result in calls if name == "revit_change_reconcile" and result["summary"]["verified"]]
        self.assertEqual([case["assets"][case["args"]["ticket_id"]]["rows"][0]["value"] for case in pass_to_bim], [500, 520])
        self.assertEqual([case["assets"][case["args"]["before_id"]]["revision"] for case in pass_to_bim], ["R00", "R01"])
        for _, case, result in [item for item in calls if item[0] == "shopdrawing_package_review"]:
            dimension = case["assets"]["link3-checks"]["dimensions"][0]
            bim = next(r for r in case["assets"]["link3-bim"]["rows"] if r["subject"] == "LO-D5")
            self.assertEqual((dimension["object_id"], dimension["unit"], dimension["segments"][0]["expected"]),
                             (bim["subject"], bim["unit"], bim["after"]))
            citation = next(r for r in result["rows"] if r["rule"] == "SHOP_TECHNICAL_CHECK")["evidence"]["source"]
            self.assertEqual(citation["asset_id"], "link3-bim")
            self.assertEqual(citation["digest"], sha256(encode(case["assets"]["link3-bim"])).hexdigest())
        negative = [result for name, _, result in calls if name == "survey_point_compare" and result["summary"]["blocked_surveys"]]
        self.assertEqual(len(negative), 1)
        self.assertEqual(negative[0]["summary"]["unresolved"], 2)

    def test_fractional_millimetres_survive_design_bim_shop_and_as_built(self):
        metrics, _, evidence = links_field._route3_version(review, "R01", "2026-07-23", 1500.9)
        self.assertEqual(metrics["opening_mm"], 500.9)
        self.assertEqual(evidence[-1]["after"], 500.9)
        self.assertEqual(metrics["as_built_dx_mm"], 0.1)

    def test_changed_borehole_or_host_reference_stops_before_the_next_worker(self):
        for tool, arg, field, value in (
                ("geo_sample_trace", "boreholes_id", "collar_point", "P-X"),
                ("geo_sample_trace", "boreholes_id", "survey_ref", "UNKNOWN"),
                ("mep_connection_reconcile", "schematic_id", "host_id", "D6"),
                ("mep_connection_reconcile", "schematic_id", "geotech_report", "TN-99")):
            called = []

            def swapped(name, case):
                called.append(name)
                if name == tool:
                    case = deepcopy(case)
                    case["assets"][case["args"][arg]]["rows"][0][field] = value
                return review(name, case)

            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "FIELD_SOURCE_MISMATCH " + tool):
                links_field._route3(swapped)
            self.assertEqual(called[-1], tool)

    def test_missing_or_mismatched_receipt_is_not_valid_provenance(self):
        for field in ("sources", "inputs_sha256", "tool"):
            def altered(name, case):
                doc = review(name, case)
                if name == "geo_sample_trace":
                    doc["trace"][field] = [] if field == "sources" else "unrelated"
                return doc
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "FIELD_SOURCE_MISMATCH geo_sample_trace"):
                links_field._route3(altered)

    def test_calendar_and_assignment_must_preserve_times_even_with_the_same_duration(self):
        for tool, expected in (("schedule_optimize", "FIELD_ROUTE4_SHIFT_CALENDAR"),
                               ("labor_capacity_review", "FIELD_SOURCE_MISMATCH labor_capacity_review"),
                               ("schedule_update_review", "FIELD_SOURCE_MISMATCH schedule_update_review")):
            called = []

            def shifted(name, case):
                called.append(name)
                if name == tool:
                    case = deepcopy(case)
                    if tool == "schedule_optimize":
                        case["assets"]["field4-calendar"]["start"] = "10:00"
                    elif tool == "labor_capacity_review":
                        case["assets"]["field4-labor-table"]["rows"][0].update(Start="15:00", End="22:00")
                    else:
                        case["assets"]["field4-options"]["calendar"]["rows"][0].update(Start="10:00", End="18:00")
                return review(name, case)

            with self.subTest(tool=tool), self.assertRaisesRegex(ValueError, expected):
                links_field._route4(shifted)
            self.assertNotIn("project_controls_report", called)

    def test_final_report_must_preserve_the_crew_clock_entries(self):
        def shifted(name, case):
            doc = review(name, case)
            if name == "project_controls_report":
                doc["data"]["crew_shifts"][0].update(Start="15:00", End="22:00")
            return doc

        with self.assertRaisesRegex(ValueError, "FIELD_ROUTE4_LABOR_TIMES"):
            links_field._route4(shifted)

    def test_replacing_source_between_shift_and_schedule_stops_handoff(self):
        for mutation in ("machine", "crew", "project", "ticket"):
            seen = []

            def replaced(name, case):
                seen.append(name)
                if name == "site_shift_review":
                    case = deepcopy(case)
                    if mutation == "machine":
                        doc = case["assets"]["demo-management-machine"]
                        for row in (doc, *doc["intervals"], *doc["output"]):
                            row["machine_id"] = "MX99"
                    elif mutation == "crew":
                        doc = case["assets"]["demo-crew-output"]
                        for row in (*doc["work"], *doc["labor"]):
                            row["crew_id"] = "OTHER"
                    elif mutation == "ticket":
                        case["assets"]["demo-equipment-shift-ticket"]["ref"] = "OTHER"
                    else:
                        doc = case["assets"]["field4-site"]
                        for row in (doc, *doc["slots"], *doc["handovers"], *doc["links"]):
                            row["project"] = "OTHER"
                return review(name, case)

            with self.subTest(mutation=mutation), self.assertRaisesRegex(ValueError, "FIELD_ROUTE4_PROVENANCE"):
                links_field._route4(replaced)
            self.assertNotIn("schedule_optimize", seen)

    def test_wrong_shop_sheet_in_returned_result_stops_as_built_handoff(self):
        visited = []

        def bad_result(name, case):
            result = review(name, case)
            if name == "shopdrawing_package_review":
                result = deepcopy(result)
                next(r for r in result["rows"] if r["rule"] == "SHOP_SEGMENT")["sheet_id"] = "S-INVALID"
            visited.append((name, case["args"].get("mode")))
            return result

        with self.assertRaisesRegex(ValueError, "FIELD_HANDOFF_MISMATCH S-05"):
            links_field._route3(bad_result)
        self.assertNotIn(("survey_point_compare", "as_built"), visited)

    def test_handover_closes_only_first_shift_and_retains_prior_day_work(self):
        scenarios, outputs, negative = [], [], []

        def trace(name, case):
            result = review(name, case)
            if name == "schedule_optimize":
                scenarios.append(case["assets"][case["args"]["constraints_id"]]["area_unavailable_slots"])
            elif name == "project_controls_report":
                outputs.append(result)
            elif name == "site_shift_review" and (result["summary"].get("linked_sources") == 2
                                                   or result["summary"]["emergency_blocked"]):
                negative.append(result)
            return result

        links_field._route4(trace)
        self.assertEqual(scenarios, [{"T04-B": []}, {"T04-B": [0]}])
        self.assertEqual([out["data"]["scenarios"][0]["forecast_finish"] for out in outputs], ["2026-07-28", "2026-07-29"])
        for doc in outputs:
            self.assertEqual(doc["data"]["scope"]["project"], "DEMO-CS")
            line, = doc["data"]["crew_shifts"]
            self.assertEqual((line["TaskUID"], line["Area"], line["Unit"], line["Day"], line["Shift"]),
                             ("001", "T04-B", "m²", "2026-07-24", "S1"))
        self.assertEqual(negative[0]["summary"]["independent"], 0)
        self.assertTrue(negative[1]["summary"]["emergency_blocked"])

    def test_wrong_task_mapping_does_not_reach_the_weekly_report(self):
        called = []

        def wrong_task(name, case):
            result = review(name, case)
            if name == "schedule_optimize":
                result["solution"]["activities"]["001"]["area"] = "T04-C"
            called.append(name)
            return result

        with self.assertRaisesRegex(ValueError, "FIELD_ROUTE4_TASK_BRIDGE"):
            links_field._route4(wrong_task)
        self.assertNotIn("project_controls_report", called)


if __name__ == "__main__":
    unittest.main()
