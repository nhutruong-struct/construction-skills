"""Independent checks of the six site/design roles and the original layout-ranking contract."""
from contextlib import contextmanager
from copy import deepcopy
import csv
from io import BytesIO, StringIO
from pathlib import Path
import sqlite3
from importlib.util import find_spec
import unittest

from examples.workbench.design import as_built_case, cases, landscape_case, layout_case
from servers.catalog import load, ROOT, validate_case
from servers.reviews import Sources, public_result
from servers.review_export import draft_csv, draft_workbook
from servers.site_design import contracts, rank_layouts, review
from servers.storage import Project, encode

SURVEY = "survey_point_compare"
GEO = "geo_sample_trace"
ROOMS = "design_room_reconcile"
FINISH = "design_finish_reconcile"
LAND = "landscape_interface_review"


class MemoryProject(Project):
    """Exercise the real Project schema, immutable inputs and reports without a disk database."""
    def __init__(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.row_factory = sqlite3.Row
        super().__init__(Path.cwd())

    @contextmanager
    def db(self, lock=False):
        with self.connection:
            if lock:
                self.connection.execute("BEGIN IMMEDIATE")
            yield self.connection


def rows(case, field):
    return case["assets"][case["args"][field + "_id"]]["rows"]


class SiteDesign(unittest.TestCase):
    def setUp(self):
        self.jobs = cases()

    def project(self, case):
        ctx = MemoryProject()
        self.addCleanup(ctx.connection.close)
        for key, value in case["assets"].items():
            ctx.put("json", value, key)
        return ctx

    def run_case(self, name, case=None):
        case = case or self.jobs[name]
        sources = Sources(self.project(case))
        doc = review(name, case["args"], sources)
        encode(doc)
        return doc

    def test_samples_and_export(self):
        self.assertEqual(self.jobs.keys(), contracts().keys())
        for name, job in self.jobs.items():
            schema = contracts()[name][2]
            self.assertFalse(schema["additionalProperties"])
            self.assertEqual(set(schema["required"]), job["args"].keys())
            ctx = Sources(self.project(job))
            doc = review(name, job["args"], ctx)
            doc["trace"] = ctx.trace(name, job["args"])
            self.assertEqual(len(doc["trace"]["sources"]), 4)
            self.assertEqual(public_result(doc)["status"], "hold")
            self.assertTrue(job["expect"].items() <= doc["summary"].items())
            self.assertTrue(all(r["recipient"] and r["detail"] for r in doc["rows"]))
            self.assertIn(b"recipient", draft_csv(doc["rows"]))
            book = draft_workbook(doc)
            if find_spec("openpyxl"):
                self.assertTrue(book.startswith(b"PK"))
            else:
                self.assertIsNone(book)

    def test_control_signs_boundary_and_missing_frame(self):
        doc = self.run_case(SURVEY)
        self.assertEqual([r["dz_mm"] for r in doc["rows"]], [0, 5, -10, 12, None])
        self.assertEqual([r["outcome"] for r in doc["rows"]], ["pass"] * 3 + ["fail", "unknown"])
        self.assertEqual(doc["rows"][-1]["zone"], "Sân đông")
        rows(self.jobs[SURVEY], "tolerance")[0]["inclusive"] = False
        self.assertEqual(self.run_case(SURVEY)["summary"]["differences"], 2)

    def test_axis_swap_disables_only_that_campaign(self):
        observed = rows(self.jobs[SURVEY], "observed")
        observed[-1]["datum"] = "D1"
        observed[2]["axes"] = "YXZ"
        doc = self.run_case(SURVEY)
        self.assertEqual([r["dz_mm"] for r in doc["rows"]], [None] * 4 + [1])

    def test_independent_control_and_duplicate_source(self):
        rows(self.jobs[SURVEY], "transform")[0]["fit_points"].append("P01")
        observed = rows(self.jobs[SURVEY], "observed")
        observed.append(dict(observed[1], x=99))
        result = self.run_case(SURVEY)["rows"]
        self.assertEqual(len(result), 6)
        self.assertEqual(len({r["observation"] for r in result}), 6)
        self.assertTrue(all(r["dx_mm"] is None for r in result[:3]))

    def test_sources_cannot_validate_themselves(self):
        for name, first, second in ((SURVEY, "observed", "control"), (GEO, "usage", "lab_reports"),
                                    (ROOMS, "room_schedule", "brief"), (FINISH, "approvals", "drawings"),
                                    (LAND, "grading", "details")):
            with self.subTest(tool=name):
                job = self.jobs[name]
                job["args"][first + "_id"] = job["args"][second + "_id"]
                with self.assertRaisesRegex(ValueError, "DESIGN_DISTINCT_SOURCES"):
                    self.run_case(name)

    def test_identical_measurements_from_distinct_sources(self):
        job = self.jobs[SURVEY]
        rows(job, "observed")[:] = deepcopy(rows(job, "control"))
        doc = self.run_case(SURVEY)
        self.assertEqual(doc["summary"]["matched"], 5)
        self.assertTrue(all(r["dx_mm"] == 0 and r["observation"] != r["control"] for r in doc["rows"]))

    def test_two_revision_envelopes_point_to_one_survey_table(self):
        job = as_built_case()
        point = rows(job, "observed")[0]
        for field, revision in (("observed", "R2"), ("control", "R1")):
            packet = job["assets"][job["args"][field + "_id"]]
            del packet["rows"]
            packet.update(table_id="same-points", revision=revision)
        ctx = self.project(job)
        stream = StringIO()
        csv.writer(stream).writerows((point.keys(), point.values()))
        ctx.put("csv", stream.getvalue().encode(), "same-points")
        with self.assertRaisesRegex(ValueError, "DESIGN_DISTINCT_SOURCES"):
            review(SURVEY, job["args"], Sources(ctx))

    def test_as_built_missing_point_and_tolerance(self):
        job = as_built_case()
        doc = self.run_case(SURVEY, job)
        self.assertTrue(job["expect"].items() <= doc["summary"].items())
        p7, p8 = doc["rows"]
        self.assertEqual([p7[k] for k in ("dx_mm", "dy_mm", "dz_mm")], [3, -2, 1])
        self.assertIsNone(p8["dx_mm"])
        self.assertEqual(p8["outcome"], "unknown")
        rows(job, "tolerance").pop()
        p7 = self.run_case(SURVEY, job)["rows"][0]
        self.assertEqual((p7["outcome"], p7["dx_mm"]), ("unknown", 3))

    def test_as_built_different_units_and_incomplete_xyz(self):
        job = as_built_case()
        point = rows(job, "observed")[0]
        point.update(unit="m", x="1.003", y="1.998", z="3.001")
        with self.assertRaisesRegex(ValueError, "AMBIGUOUS_DECIMAL_SEPARATOR.*dòng 1, cột x"):
            self.run_case(SURVEY, job)
        job["assets"][job["args"]["observed_id"]]["number_format"] = dict(decimal=".", thousands=None)
        self.assertEqual(self.run_case(SURVEY, job)["rows"][0]["dy_mm"], -2)
        point["y"] = ""
        self.assertIsNone(self.run_case(SURVEY, job)["rows"][0]["dx_mm"])

    def test_survey_csv_ambiguous_coordinates_need_a_declaration(self):
        for value in ("1.250", "300.000"):
            job = as_built_case()
            packet = job["assets"][job["args"]["observed_id"]]
            point = dict(packet.pop("rows")[0], x=value)
            packet["table_id"] = "points"
            text = StringIO()
            csv.writer(text).writerows([point.keys(), point.values()])
            ctx = self.project(job)
            ctx.put("csv", text.getvalue().encode(), "points")
            with self.assertRaisesRegex(ValueError, "AMBIGUOUS_DECIMAL_SEPARATOR.*dòng 2, cột x"):
                review(SURVEY, job["args"], Sources(ctx))
            packet["number_format"] = dict(decimal=",", thousands=".")
            ctx = self.project(job)
            ctx.put("csv", text.getvalue().encode(), "points")
            doc = review(SURVEY, job["args"], Sources(ctx))
            self.assertEqual(doc["rows"][0]["dx_mm"], int(value.replace(".", ""))-1000)

    def test_flat_files_match_json_and_preserve_negative_numbers(self):
        for fmt in ("csv", "xlsx"):
            job = as_built_case()
            point = rows(job, "observed")[0]
            point["x"] = -1
            if fmt == "csv":
                text = StringIO()
                writer = csv.writer(text)
                writer.writerow(point.keys())
                writer.writerow(point.values())
                raw = text.getvalue().encode()
            else:
                if not (find_spec("openpyxl") and find_spec("defusedxml")):
                    continue
                from openpyxl import Workbook
                book = Workbook()
                book.active.append(list(point))
                book.active.append(list(point.values()))
                buf = BytesIO()
                book.save(buf)
                book.close()
                raw = buf.getvalue()
            packet = job["assets"][job["args"]["observed_id"]]
            del packet["rows"]
            packet["table_id"] = "points"
            ctx = self.project(job)
            ctx.put(fmt, raw, "points")
            doc = review(SURVEY, job["args"], Sources(ctx))
            self.assertEqual(doc["rows"][0]["dx_mm"], -1001)

    def test_geo_duplicate_sample_and_replacement(self):
        result = self.run_case(GEO)["rows"]
        m07 = [r for r in result if r["subject"] == "M07"]
        self.assertEqual([(r["hole"], r["layer"]) for r in m07], [("HK-02", "L2"), ("HK-03", "L3")])
        self.assertTrue(all("Phòng thí nghiệm" in r["recipient"] and r["delta"] is None for r in m07))
        m02 = next(r for r in result if r["subject"] == "M02")
        self.assertEqual((m02["delta"], m02["affected_tables"]), (1.5, "B01, B03"))
        self.assertEqual((m02["previous_report"], m02["current_report"]), ("TN2", "TN2B"))

    def test_geo_wrong_depth_method_and_unit(self):
        for patch in [dict(from_m=1), dict(method="PP2"), dict(unit="kPa"), dict(condition="Khác"),
                      dict(issue="A"), dict(replaces="unknown")]:
            job = deepcopy(self.jobs[GEO])
            rows(job, "lab_reports")[2].update(patch)
            record = self.run_case(GEO, job)["rows"][1]
            self.assertIsNone(record["delta"])
            self.assertEqual(record["outcome"], "unknown")
            self.assertEqual(record["current_value"], "19.5")

    def test_geo_updated_usage_and_missing_log(self):
        for r in rows(self.jobs[GEO], "usage"):
            if r["sample_id"] == "M02":
                r.update(report_id="TN2B", issue="B", value="19.5")
        self.assertEqual(self.run_case(GEO)["summary"]["affected_tables"], 2)
        rows(self.jobs[GEO], "boreholes")[0]["collar_m"] = None
        self.assertEqual(self.run_case(GEO)["summary"]["matched"], 0)

    def test_geo_mismatched_layer_is_local(self):
        rows(self.jobs[GEO], "samples")[0]["layer"] = "L2"
        doc = self.run_case(GEO)
        self.assertEqual(doc["rows"][0]["outcome"], "unknown")
        self.assertEqual(doc["summary"]["matched"], 2)

    def test_room_split_and_stale_code(self):
        split, stale = self.run_case(ROOMS)["rows"]
        self.assertEqual((split["old_rooms"], split["new_rooms"], split["measured_m2"]),
                         ("P301", "P301A, P301B", 30))
        self.assertEqual((stale["subject"], stale["rule"]), ("P301", "room_stale"))
        schedule = rows(self.jobs[ROOMS], "room_schedule")
        schedule[0]["area_m2"], schedule[1]["area_m2"] = 18, 12
        self.assertEqual(self.run_case(ROOMS)["summary"]["differences"], 2)

    def test_room_open_boundary_changed_method_and_duplicate_ticket(self):
        for patch in [dict(closed=False), dict(method="Phủ bì"), dict(issue="A")]:
            job = deepcopy(self.jobs[ROOMS])
            rows(job, "plans")[1].update(patch)
            doc = self.run_case(ROOMS, job)
            self.assertIsNone(doc["rows"][0]["delta_m2"])
            self.assertNotIn("delta_m2", doc["summary"])
        changes = rows(self.jobs[ROOMS], "changes")
        changes.append(dict(changes[0]))
        self.assertEqual(self.run_case(ROOMS)["summary"]["matched"], 0)

    def test_room_changed_use_and_area_are_separate(self):
        job = self.jobs[ROOMS]
        for packet in job["assets"].values():
            packet["rows"].clear()
        for i, area in enumerate([12, 20, 16, 18, 10, 14], 1):
            code = f"P20{i}"
            prior = dict(level="L2", room_id=code, purpose="Kho", method="Net", issue="A", area_m2=area)
            new = dict(prior, purpose="Phòng in" if i == 1 else "Kho", area_m2=23 if i == 2 else area, issue="B")
            rows(job, "plans").extend([dict(prior, phase="before", closed=True, sheet="A20"),
                                       dict(new, phase="after", closed=True, sheet="A21")])
            rows(job, "brief").append(new)
            rows(job, "room_schedule").append(new)
            if i < 3:
                rows(job, "changes").append(dict(level="L2", from_rooms=[code], to_rooms=[code],
                                                 ticket=f"PC0{i}", confirmed=i == 2, from_issue="A", to_issue="B"))
        doc = self.run_case(ROOMS)
        self.assertEqual((doc["summary"]["changes"], doc["summary"]["delta_m2"]), (2, 3))
        self.assertEqual(doc["rows"][0]["outcome"], "unknown")
        self.assertEqual(doc["rows"][1]["delta_m2"], 3)

    def test_finish_expires_measurement_missing_and_material_conflict(self):
        result = {r["subject"]: r for r in self.run_case(FINISH)["rows"]}
        self.assertEqual((result["V01"]["drawn"], result["V01"]["approved"]), ("VL07", "VL09"))
        self.assertEqual(result["T02"]["outcome"], "unknown")
        self.assertEqual((result["T03"]["planned"], result["T03"]["measured"]), (12, None))
        rows(self.jobs[FINISH], "approvals")[1]["valid_until"] = "2026-07-01"
        self.assertEqual(self.run_case(FINISH)["summary"]["ready_m2"], 88)

    def test_finish_mep_confirmation_and_count_units(self):
        job = self.jobs[FINISH]
        rows(job, "finishes")[0].update(needs_mep=True, unit="cái")
        measured = rows(job, "measurements")[0]
        measured.update(unit="cái", quantity=1)
        self.assertIn("Cơ điện", self.run_case(FINISH)["rows"][0]["recipient"])
        measured["mep_confirmed"] = True
        self.assertEqual(self.run_case(FINISH)["summary"]["ready_pieces"], 1)
        measured["quantity"] = 1.5
        self.assertEqual(self.run_case(FINISH)["summary"]["ready_pieces"], 0)

    def test_finish_duplicate_approval_never_double_counts(self):
        approvals = rows(self.jobs[FINISH], "approvals")
        approvals.append(dict(approvals[0]))
        self.assertEqual(self.run_case(FINISH)["summary"]["ready_m2"], 0)

    def test_landscape_hold_two_pits_then_one_missing_elevation(self):
        doc = self.run_case(LAND)
        self.assertEqual([r["subject"] for r in doc["rows"] if r["outcome"] == "unknown"], ["CT05", "CT06"])
        rows(self.jobs[LAND], "grading")[1]["z"] = None
        self.assertEqual(self.run_case(LAND)["summary"]["trees"], 13)

    def test_landscape_door_offsets_and_datum(self):
        job = landscape_case(False)
        doc = self.run_case(LAND, job)
        self.assertEqual([r["dz_mm"] for r in doc["rows"]], [0, 5, 12, 20])
        self.assertEqual(doc["summary"]["differences"], 1)
        rows(job, "details")[0]["sheet"] = None
        self.assertEqual(self.run_case(LAND, job)["summary"]["matched"], 2)
        rows(job, "grading")[3]["benchmark"] = "M02"
        self.assertEqual(self.run_case(LAND, job)["summary"]["unresolved"], 4)

    def test_landscape_duplicate_tree_never_counted_twice(self):
        for name in ("grading", "details"):
            rows(self.jobs[LAND], name)[1]["tree_id"] = "T01"
        self.assertEqual(self.run_case(LAND)["summary"]["trees"], 12)

    def test_landscape_separate_linear_and_area_totals(self):
        job = landscape_case(False)
        for i, unit in enumerate(("m²", "m", "m²", "m")):
            rows(job, "grading")[i].update(material="VL1", quantity=4, quantity_unit=unit)
            rows(job, "details")[i]["material"] = "VL1"
        summary = self.run_case(LAND, job)["summary"]
        self.assertEqual((summary["area_m2"], summary["length_m"]), (8, 4))

    def test_packet_scope_isolation(self):
        for name, job in self.jobs.items():
            first = next(iter(job["assets"].values()))
            first["scope"] = "other"
            with self.assertRaisesRegex(ValueError, "DIFFERENT_SCOPE"):
                self.run_case(name)

    def rank(self, job):
        ctx = self.project(job)
        result = rank_layouts(job["args"], ctx)
        tool = "design_rank_layouts"
        validate_case(dict(tool=tool, input=job["args"], output=result),
                      {r["name"]: r for r in load(ROOT / "schemas/tools.json")})
        doc = ctx.json(result["options_id"])
        self.assertEqual(len(ctx.rows(result["report_id"])), len(doc["options"]))
        return result, doc

    def test_layout_original_contract_ties_and_unknown(self):
        self.assertNotIn("design_rank_layouts", contracts())
        result, doc = self.rank(layout_case())
        self.assertEqual((result["feasible"], result["rejected"], doc["unknown"]), (3, 1, 1))
        self.assertEqual([o["rank"] for o in doc["options"]], [1, 1, 3, None, None])
        self.assertEqual([o.get("score") for o in doc["options"]], [100, 100, 62.5, None, None])
        self.assertTrue(doc["options"][0]["sketch"])
        self.assertEqual(doc["weights"]["area"], 50)

    def test_layout_mandatory_checks_before_ranking(self):
        for patch in [dict(x_m=2), dict(width_m=1), dict(y_m=3)]:
            job = layout_case()
            rows(job, "spaces")[0]["sketch"][1].update(patch)
            result, doc = self.rank(job)
            self.assertEqual(result["rejected"], 2)
            pa1 = next(r for r in doc["options"] if r["layout_id"] == "PA1")
            self.assertNotIn("score", pa1)
        job = layout_case()
        rows(job, "spaces")[0]["clear_m"] = "0.99"
        self.assertEqual(self.rank(job)[0]["rejected"], 2)

    def test_layout_invalid_weight_and_duplicated_candidate(self):
        job = layout_case()
        rows(job, "spaces")[1]["layout_id"] = "PA1"
        self.assertEqual(self.rank(job)[1]["unknown"], 3)
        rows(job, "constraints")[0]["weights"]["area"] = -1
        with self.assertRaisesRegex(ValueError, "WEIGHTS"):
            self.rank(job)
