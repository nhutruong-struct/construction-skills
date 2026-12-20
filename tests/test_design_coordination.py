"""Coordination regression suite using the real project schema against in-memory SQLite."""
from copy import deepcopy
from importlib.util import find_spec
import unittest

from examples.workbench.coordination import cases, change_case, federation_case, mep_case, options_case
from servers.catalog import ROOT, load, validate_case
from servers.design_coordination import contracts, review, structural_options
from servers.review_export import draft_csv, draft_workbook
from servers.reviews import Sources, public_result
from servers.storage import encode
from tests.test_site_design import MemoryProject


MEP = "mep_connection_reconcile"
MODEL = "revit_change_reconcile"
FEDERATION = "bim_federation_preflight"


def records(job, field):
    return job["assets"][job["args"][field + "_id"]]["rows"]


def complete_federation():
    job = federation_case(True)
    records(job, "control")[-1]["x"] = "140.000"
    return job


class Coordination(unittest.TestCase):
    def project(self, job):
        ctx = MemoryProject()
        self.addCleanup(ctx.connection.close)
        for key, value in job["assets"].items():
            ctx.put("json", value, key)
        return ctx

    def run_case(self, name, job):
        ctx = Sources(self.project(job))
        result = review(name, job["args"], ctx)
        result["trace"] = ctx.trace(name, job["args"])
        self.assertEqual(len(result["trace"]["sources"]), 4)
        encode(result)
        return result

    def test_contracts_and_workbook_examples(self):
        self.assertEqual(contracts().keys(), cases().keys())
        for name, make in [(MEP, mep_case), (MODEL, change_case), (FEDERATION, federation_case)]:
            schema = contracts()[name][2]
            self.assertFalse(schema["additionalProperties"])
            for alt in (False, True):
                job = make(alt)
                self.assertEqual(set(schema["required"]), job["args"].keys())
                doc = self.run_case(name, job)
                self.assertTrue(job["expect"].items() <= doc["summary"].items())
                self.assertTrue(all(r["recipient"] for r in doc["rows"]))
                self.assertIn(b"recipient", draft_csv(doc["rows"]))
                book = draft_workbook(doc)
                if find_spec("openpyxl"):
                    self.assertTrue(book.startswith(b"PK"))
                else:
                    self.assertIsNone(book)

    def test_mep_vendor_change_two_old_sheets(self):
        result = self.run_case(MEP, mep_case())
        opened = [r for r in result["rows"] if r["outcome"] != "pass"]
        self.assertEqual({r["sheet"] for r in opened}, {"P-01", "E-01"})
        self.assertEqual({r["parameter"] for r in opened}, {"power", "drain"})
        self.assertTrue(all(r["sheet_issue"] == "A" and r["vendor"] == "H2"
                            and r["original_vendor"] == "H1" for r in opened))

    def test_mep_airflow_signs_and_system_totals(self):
        doc = self.run_case(MEP, mep_case(True))
        self.assertEqual([r["model_delta"] for r in doc["rows"]], [0, 10, 0, 0])
        self.assertEqual([r["schedule_delta"] for r in doc["rows"]], [0] * 4)
        self.assertEqual(doc["rows"][1]["subject"], "D02")
        self.assertEqual(doc["data"]["flow_totals"], [
            dict(system="SA1", direction="supply", points=4, unit="L/s", schematic=230, schedule=230, model=240)])

    def test_missing_airflow_source_never_yields_a_partial_system_total(self):
        for table in ("schematic", "schedule", "model_extract"):
            with self.subTest(table=table):
                job = mep_case(True)
                records(job, table).pop(0)
                doc = self.run_case(MEP, job)
                self.assertEqual(doc["rows"][0]["outcome"], "unknown")
                self.assertEqual(doc["data"]["flow_totals"], [
                    dict(system="SA1", direction="supply", points=4, unit="L/s")])

    def test_unclear_direction_blocks_only_the_affected_system(self):
        job = mep_case(True)
        for field in ("schematic", "schedule", "model_extract"):
            records(job, field)[0].pop("direction")
            records(job, field)[-1].update(system="SA2")
        totals = self.run_case(MEP, job)["data"]["flow_totals"]
        self.assertTrue(all("model" not in group for group in totals if group["system"] == "SA1"))
        self.assertEqual([group["model"] for group in totals if group["system"] == "SA2"], [70])

    def test_unnamed_point_is_not_silently_dropped_from_all_three_sources(self):
        job = mep_case(True)
        for field in ("schematic", "schedule", "model_extract"):
            records(job, field)[0].pop("point")
            records(job, field)[-1].update(system="SA2")
        totals = {r["system"]: r for r in self.run_case(MEP, job)["data"]["flow_totals"]}
        self.assertNotIn("model", totals["SA1"])
        self.assertEqual(totals["SA2"]["model"], 70)

    def test_model_sources_must_be_independent(self):
        for name, source, other in ((MEP, "schematic_id", "schedule_id"), (MEP, "schedule_id", "model_extract_id"),
                                    (MODEL, "before_id", "after_id"), (MODEL, "ticket_id", "after_id")):
            with self.subTest(tool=name, field=source):
                job = cases()[name]
                job["args"][source] = job["args"][other]
                with self.assertRaisesRegex(ValueError, "DESIGN_DISTINCT_SOURCES"):
                    self.run_case(name, job)

    def test_missing_system_duplicate_or_return_keeps_values_out_of_totals(self):
        for patch in (dict(system=""), dict(direction="return"), dict(value=None), dict(unit="kW")):
            job = mep_case(True)
            records(job, "model_extract")[1].update(patch)
            doc = self.run_case(MEP, job)
            self.assertEqual(doc["summary"]["matched"], 3)
            self.assertNotIn("model", doc["data"]["flow_totals"][0])
        job = mep_case(True)
        schedule = records(job, "schedule")
        schedule.append(dict(schedule[0]))
        result = self.run_case(MEP, job)
        self.assertIsNone(result["rows"][0]["model_delta"])
        self.assertIn("trùng", result["rows"][0]["detail"])

    def test_missing_or_wrong_mep_vendor_and_circuit(self):
        for patch in (dict(vendor_ref=""), dict(panel="X"), dict(circuit="1"), dict(manufacturer="Other")):
            job = mep_case()
            records(job, "schedule")[1].update(patch)
            result = self.run_case(MEP, job)
            self.assertEqual(result["summary"]["open_items"], 3)
            self.assertEqual(next(r["outcome"] for r in result["rows"] if r["parameter"] == "voltage"), "unknown")

    def test_mep_rule_confirmation_and_threshold(self):
        job = mep_case(True)
        rules = records(job, "unit_rules")
        rules[0]["tolerance"] = 10
        self.assertEqual(self.run_case(MEP, job)["summary"]["open_items"], 0)
        rules[0]["confirmed"] = False
        self.assertEqual(self.run_case(MEP, job)["summary"]["unresolved"], 4)

    def test_revit_reordered_and_changed_internal_id(self):
        job = change_case()
        after = records(job, "after")
        after.reverse()
        after[0]["internal_id"] = 919191
        doc = self.run_case(MODEL, job)
        self.assertEqual(doc["summary"]["outside_unchanged"], 15)
        self.assertEqual(doc["summary"]["target_changed"], 3)
        self.assertTrue(doc["summary"]["verified"])
        self.assertEqual(public_result(doc)["status"], "review_required")

    def test_revit_change_outside_scope(self):
        job = change_case()
        records(job, "after")[-1]["value"] = 951
        doc = self.run_case(MODEL, job)
        self.assertFalse(doc["summary"]["verified"])
        self.assertEqual(doc["summary"]["outside_changed"], 1)
        self.assertEqual(doc["summary"]["outside_unchanged"], 14)
        self.assertEqual(doc["rows"][-1]["outcome"], "fail")

    def test_revit_type_change_flags_every_same_type(self):
        for spread in (True, False):
            job = change_case()
            for i, r in enumerate(records(job, "after")):
                if spread or i == 0:
                    r.update(binding="type", value=950)
            result = self.run_case(MODEL, job)
            self.assertEqual(result["summary"]["type_impact"], 18)
            self.assertFalse(result["summary"]["verified"])
            self.assertEqual(result["summary"]["outside_unchanged"], 0)

    def test_revit_truncated_duplicate_and_unknown_element(self):
        for source in ("before", "after"):
            job = change_case()
            rows = records(job, source)
            row = rows.pop()
            doc = self.run_case(MODEL, job)
            self.assertEqual(doc["summary"]["missing"], 1)
            self.assertFalse(doc["summary"]["complete"])
            self.assertEqual(doc["rows"][-1]["rule"], "model_coverage")
            rows.extend([row, dict(row)])
            self.assertFalse(self.run_case(MODEL, job)["summary"]["complete"])
            rows[-1]["element_id"] = "X"
            self.assertFalse(self.run_case(MODEL, job)["summary"]["verified"])

    def test_revit_incomplete_marker_bad_document_and_frame(self):
        for patch in (dict(complete=False), dict(axes="YXZ"), dict(crs="other"), dict(group="L3"),
                      dict(document_id="RVT-A"), dict(unit="m"), dict(value_unit="m"), dict(value=None)):
            job = change_case()
            records(job, "after")[0].update(patch)
            doc = self.run_case(MODEL, job)
            self.assertFalse(doc["summary"]["complete"])
            self.assertFalse(doc["summary"]["verified"])
        job = change_case()
        job["assets"][job["args"]["before_id"]]["revision"] = "R0"
        self.assertFalse(self.run_case(MODEL, job)["summary"]["verified"])

    def test_revit_lights_delta_and_host(self):
        job = change_case(True)
        doc = self.run_case(MODEL, job)
        self.assertEqual([r["dx_mm"] for r in doc["rows"]], [150, 150, 150, 130, 0, 0])
        self.assertEqual(doc["rows"][3]["error_x_mm"], -20)
        self.assertEqual(doc["rows"][3]["outcome"], "fail")
        records(job, "after")[0]["host"] = "C-02"
        item = self.run_case(MODEL, job)["rows"][0]
        self.assertEqual((item["after_host"], item["outcome"]), ("C-02", "unknown"))

    def test_revit_ticket_confirmation_and_missing_group(self):
        job = change_case()
        records(job, "ticket")[0]["confirmed"] = False
        self.assertFalse(self.run_case(MODEL, job)["summary"]["verified"])
        job = change_case()
        records(job, "scope")[0]["elements"].pop()
        for field in ("before", "after"):
            records(job, field).pop()
        doc = self.run_case(MODEL, job)
        self.assertFalse(doc["summary"]["complete"])
        self.assertFalse(doc["summary"]["verified"])

    def test_federation_zero_clashes_with_missing_model(self):
        doc = self.run_case(FEDERATION, federation_case())
        self.assertEqual(doc["summary"]["issues_on_hold"], 8)
        pair = next(r for r in doc["rows"] if r["rule"] == "federation_pair")
        self.assertEqual((pair["clashes"], pair["outcome"]), (0, "unknown"))
        self.assertTrue(all(r["outcome"] == "unknown" for r in doc["rows"] if r["rule"] == "federation_issue"))
        job = federation_case()
        records(job, "manifest").pop()
        self.assertEqual(self.run_case(FEDERATION, job)["summary"]["missing_models"], 1)

    def test_federation_control_sign_and_equal_threshold(self):
        job = federation_case(True)
        doc = self.run_case(FEDERATION, job)
        wrong = [r for r in doc["rows"] if r["outcome"] == "fail"]
        self.assertEqual([(r["subject"], r["point"], r["dx_mm"]) for r in wrong], [("MEP", "M03", 30)])
        records(job, "control")[-1]["x"] = "139.990"
        result = self.run_case(FEDERATION, job)
        self.assertEqual(result["summary"]["models_ready"], 3)
        self.assertEqual(result["summary"]["issues_for_review"], 8)
        self.assertTrue(all(r["outcome"] == "info" for r in result["rows"] if r["rule"] == "federation_issue"))

    def test_federation_matrix_changed_selection_and_missing_result_pages(self):
        for patch in (dict(selection="S2"), dict(zone="L3"), dict(run_id="W30"), dict(complete=False),
                      dict(revision_b="A"), dict(clashes=-1)):
            job = complete_federation()
            records(job, "clash_matrix")[0].update(patch)
            self.assertEqual(self.run_case(FEDERATION, job)["summary"]["issues_on_hold"], 8)

    def test_federation_missing_duplicate_or_wrong_frame(self):
        for patch in (dict(datum="D2"), dict(unit="mm"), dict(revision="A"), dict(axes="YXZ"),
                      dict(x=None), dict(point_id="")):
            job = complete_federation()
            records(job, "control")[-1].update(patch)
            self.assertEqual(self.run_case(FEDERATION, job)["summary"]["models_ready"], 2)
        job = complete_federation()
        points = records(job, "control")
        point = points.pop()
        self.assertEqual(self.run_case(FEDERATION, job)["summary"]["models_ready"], 2)
        points.extend([point, deepcopy(point)])
        self.assertEqual(self.run_case(FEDERATION, job)["summary"]["models_ready"], 2)

    def options(self, job):
        ctx = self.project(job)
        result = structural_options(job["args"], ctx)
        name = "design_structural_options"
        validate_case(dict(tool=name, input=job["args"], output=result),
                      {item["name"]: item for item in load(ROOT / "schemas/tools.json")})
        return ctx.json(result["options_id"]), ctx.json(result["assumptions_id"]), ctx.rows(result["report_id"])

    def test_structural_options_contract_no_selection(self):
        self.assertNotIn("design_structural_options", contracts())
        options, assumptions, notes = self.options(options_case())
        self.assertEqual(len(options["options"]), 2)
        self.assertEqual([r["span_m"] for r in options["options"][0]["comparison"]], [6, 7])
        self.assertTrue(all("rank" not in o and "score" not in o for o in options["options"]))
        self.assertEqual(len(assumptions["documents"]), 3)
        self.assertIn("Ổn định", assumptions["basis"][0]["not_checked"])
        self.assertTrue(all(r["outcome"] == "info" for r in notes))

    def test_structural_options_unapproved_or_missing_basis(self):
        for patch in (dict(approved=False), dict(approved_by=""), dict(assumptions=[]), dict(not_checked=[])):
            job = options_case()
            records(job, "basis")[0].update(patch)
            options, _, notes = self.options(job)
            self.assertEqual(options["options"][0]["comparison"], [])
            self.assertEqual([r["outcome"] for r in notes], ["unknown", "info"])

    def test_structural_options_invalid_span_load_and_duplicates(self):
        for name, patch in (("grid", dict(length=0)), ("loads", dict(unit="mm")), ("loads", dict(confirmed=False)),
                            ("grid", dict(axis_b="A")), ("loads", dict(value=None))):
            job = options_case()
            records(job, name)[0].update(patch)
            self.assertTrue(all(r["outcome"] == "unknown" for r in self.options(job)[2]))
        job = options_case()
        records(job, "loads").append(deepcopy(records(job, "loads")[0]))
        self.assertTrue(all(r["outcome"] == "unknown" for r in self.options(job)[2]))
