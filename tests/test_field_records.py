"""R01–04 · Evidence, revision, shift boundaries and cross-checks with both QA workers."""
from copy import deepcopy
import unittest

from examples.workbench import extended, field_records as examples, trial
from servers import field_records, runtime


HEADER = dict(project="DEMO", scope="B", as_of="2026-07-31", mode="sample")
at = examples._at


def run(code, tables):
    return field_records.review(code, HEADER, tables)


class FieldRecords(unittest.TestCase):
    def setUp(self):
        self.samples = examples.cases()

    def table(self, code, stage="revised"):
        return deepcopy(self.samples[code][stage][0])

    def test_reference_cases_and_links(self):
        for code, spec in self.samples.items():
            for stage in ("base", "invalid", "revised"):
                with self.subTest(code=code, stage=stage):
                    tables, expected = spec[stage]
                    snapshot = deepcopy(tables)
                    result = run(code, tables)
                    self.assertEqual(snapshot, tables)
                    for path, value in expected.items():
                        item = result
                        for part in path.split("."):
                            item = item[int(part) if part.isdecimal() else part]
                        self.assertEqual(item, value, path)
                    held = [row for row in result["rows"] if row["subject"] == spec["key"]
                            and row["outcome"] == "unknown"]
                    self.assertEqual(len(held), int(stage == "invalid"))
                    self.assertTrue(any(row["outcome"] == "pass" for row in result["rows"]))
                    for row in result["rows"]:
                        self.assertTrue(row["recipient"] and row["links"])
                        for table, key in row["links"]:
                            self.assertIn(key, {r["id"] for r in tables[table]})

    def test_transfer_and_break_replay(self):
        tables = self.table("R01")
        for key in ("breaks", "labor", "transfers"):
            tables[key].append(dict(tables[key][0], id="COPY"))
        result = run("R01", tables)
        self.assertEqual(result["summary"]["repeated"], 3)
        self.assertEqual(result["summary"]["transfer_hours"], 8)
        self.assertEqual(result["data"]["people"][0]["by_crew_minutes"], {"TO-A": 240, "TO-B": 240})
        self.assertEqual(result["summary"]["late_documents"], 1)
        for key, value in (("at", at("12:01")), ("from_front", "B5"), ("to_crew", "TO-A"),
                           ("received_at", at("17:00", "2026-08-01")), ("confirmed", 1)):
            changed = self.table("R01")
            changed["transfers"][0][key] = value
            summary = run("R01", changed)["summary"]
            self.assertEqual(summary["pending"], 1)
            self.assertEqual(summary["known_person_hours"], 10)
        changed = self.table("R01")
        changed["breaks"][0].update(start=at("11:05"), end=at("11:50"))
        person = run("R01", changed)["data"]["people"][0]
        self.assertEqual(person["unexplained_minutes"], 15)
        self.assertEqual(len(person["gaps"]), 2)

    def test_overlapping_shifts_isolate_one_person(self):
        tables = self.table("R01")
        tables["shifts"].append(dict(id="S2", start=at("15:00"), end=at("19:00")))
        tables["labor"].append(dict(tables["labor"][1], id="HX", ref="CLOCK-X", shift="S2",
                                    start=at("15:00"), end=at("19:00")))
        report = run("R01", tables)
        self.assertEqual(report["summary"]["labor_overlaps"], 2)
        self.assertEqual(report["summary"]["known_person_hours"], 2)
        self.assertIn(["labor", "HX"], report["rows"][0]["links"])
        tables["labor"][-1]["start"] = at("16:00")
        self.assertEqual(run("R01", tables)["summary"]["known_person_hours"], 13)

    def test_night_shift_plus_seven_and_malformed_time(self):
        t = self.table("R01")
        tomorrow = lambda clock: at(clock, "2026-07-25")
        t["shifts"][0].update(start=at("19:00"), end=tomorrow("04:00"))
        t["labor"][0].update(start=at("19:00"), end=at("23:00"))
        t["labor"][1].update(start=tomorrow("00:00"), end=tomorrow("04:00"))
        t["labor"][2].update(start=at("20:00"), end=at("22:00"))
        t["transfers"][0].update(at=at("23:00"), received_at=tomorrow("00:00"))
        t["breaks"][0].update(start=at("23:00"), end=tomorrow("00:00"), received_at=tomorrow("04:15"))
        result = run("R01", t)["summary"]
        self.assertEqual((result["known_person_hours"], result["pending"], result["late_documents"]), (10, 0, 1))
        for bad in ("2026-07-25T00:00:00", "2026-07-25T00:00:00+00:00", "2026-07-24T24:00:00+07:00"):
            t["labor"][1]["start"] = bad
            self.assertEqual(run("R01", t)["summary"]["known_person_hours"], 2)
        t["shifts"][0].update(end=at("04:00"))
        with self.assertRaisesRegex(ValueError, "FIELD_SHIFT_WINDOW"):
            run("R01", t)

    def test_receipt_does_not_decide_effective_issue(self):
        t = self.table("R02")
        report = run("R02", t)
        self.assertEqual(report["data"]["changes"][0]["delta_mm"], 20)
        self.assertEqual([r["applicable_issue"] for r in report["rows"]], ["R02", "R02", "R02"])
        self.assertEqual(report["summary"]["late_records"], 1)
        t["issues"][-1].update(effective_at=at("13:00"))
        self.assertEqual(run("R02", t)["data"]["blocked"], ["WK-B4-2"])
        t["diary"][1].update(issue="R03", width=520)
        self.assertEqual(run("R02", t)["data"]["blocked"], ["WK-B4-2"])
        t["issues"][-1].update(confirmed_at=at("13:00"))
        self.assertEqual(run("R02", t)["data"]["inspection_pending"], ["WK-B4-2"])
        t["issues"][-1].update(effective_at=at("14:00"))
        self.assertEqual(run("R02", t)["data"]["blocked"], ["WK-B4-2"])
        t["issues"][-1].update(width_unit="cm")
        report = run("R02", t)
        self.assertEqual(report["summary"]["new_quantity_total"], 5)
        self.assertIsNone(report["data"]["changes"][0]["delta_mm"])

    def test_drawing_confirmation_is_a_separate_time_gate(self):
        tables = self.table("R02")
        tables["issues"][-1]["effective_at"] = at("12:00")
        tables["diary"][1].update(issue="R03", width=520)
        tables["inspections"] = [r for r in tables["inspections"] if r["work_id"] != "WK-B4-2"]
        for confirmation, held in (("17:00", True), ("13:01", True), ("13:00", False), ("12:59", False)):
            with self.subTest(confirmation=confirmation):
                tables["issues"][-1]["confirmed_at"] = at(confirmation)
                report = run("R02", tables)
                work = report["rows"][1]
                self.assertEqual(report["data"]["blocked"], ["WK-B4-2"] if held else [])
                self.assertEqual(work["outcome"], "unknown" if held else "pass")
                self.assertEqual(work["applicable_issue"], None if held else "R03")
                self.assertEqual(work["new_quantity"], None if held else 10)
                self.assertIn(["issues", "D3"], work["links"])
                self.assertEqual(report["rows"][0]["new_quantity"], 18)
                self.assertEqual(report["rows"][2]["new_quantity"], 5)
                summary = report["summary"]
                self.assertEqual((summary["new_quantity_total"], summary["rework_total"],
                                  summary["accepted_total"], summary["awaiting_check_total"]),
                                 (23, 2, 20, 3) if held else (33, 4, 20, 13))

    def test_conflicting_diary_references_hold_both_directions(self):
        for quantity, reverse in ((20, False), (20, True), (21, False)):
            tables = self.table("R02")
            tables["diary"].append(dict(tables["diary"][0], id="COPY", ref="REIMPORT-NK1", quantity=quantity))
            if reverse:
                tables["diary"].reverse()
            report = run("R02", tables)
            summary = report["summary"]
            self.assertEqual((summary["held_rows"], summary["repeated"], summary["new_quantity_total"],
                              summary["rework_total"], summary["documented_total"], summary["accepted_total"]),
                             (2, 0, 15, 2, 15, 14))
            self.assertCountEqual(report["data"]["blocked"], ["WK-B4-1", "COPY"])
            rows = {r["subject"]: r for r in report["rows"]}
            for key in ("WK-B4-1", "COPY"):
                self.assertIsNone(rows[key]["new_quantity"])
                self.assertIsNone(rows[key]["accepted"])
                self.assertIn(["diary", "WK-B4-1"], rows[key]["links"])
                self.assertIn(["diary", "COPY"], rows[key]["links"])
            self.assertEqual(rows["WK-B4-2"]["accepted"], 9)
            self.assertEqual(rows["WK-B5-3"]["accepted"], 5)

    def test_diary_reimport_and_distinct_work(self):
        tables = self.table("R02")
        tables["diary"].append(dict(tables["diary"][0], id="COPY"))
        summary = run("R02", tables)["summary"]
        self.assertEqual((summary["repeated"], summary["new_quantity_total"], summary["rework_total"]), (1, 33, 4))
        tables["diary"][-1].update(ref="NK4", start=at("10:00"), end=at("12:00"))
        self.assertEqual(run("R02", tables)["summary"]["new_quantity_total"], 51)
        tables["diary"][-1].update(start=at("08:00"), end=at("10:00"), opening="SECOND")
        tables["issues"].append(dict(tables["issues"][0], id="D4", ref="PH-4", opening="SECOND"))
        summary = run("R02", tables)["summary"]
        self.assertEqual((summary["held_rows"], summary["new_quantity_total"], summary["rework_total"]), (0, 51, 6))

    def test_late_acceptance_and_conflicting_documents(self):
        t = self.table("R02")
        t["inspections"].append(dict(t["inspections"][-1], id="ALIAS"))
        result = run("R02", t)["summary"]
        self.assertEqual((result["documented_total"], result["accepted_total"], result["repeated"]), (30, 29, 1))
        for key, value in (("authorization", None), ("accepted", 11), ("unit", "m³"),
                           ("received_at", at("13:00", "2026-08-01")), ("front", "B5"), ("replaces", "BB-11-A")):
            changed = self.table("R02")
            changed["inspections"][-1][key] = value
            result = run("R02", changed)["summary"]
            self.assertEqual((result["record_holds"], result["accepted_total"], result["awaiting_check_total"]),
                             (1, 20, 13), key)
            self.assertEqual(result["new_quantity_total"], 33)

    def test_qa_excerpt_is_reproducible(self):
        reqs, packet = examples.qa_inputs()
        ctx = extended.Scratch("read_only")
        self.addCleanup(ctx.connection.close)
        trial.import_packet(ctx, trial.packet("site_evidence_review", packet))
        response = runtime.run(ctx, "site_evidence_review", packet["args"])
        site = ctx.json(response["result_id"])
        self.assertEqual(site["summary"]["reviewed_cases"], 2)
        t = self.table("R03")
        for req, c, record in zip(reqs, t["citations"], site["data"]["cases"], strict=True):
            self.assertEqual(runtime.run(ctx, "qa_inspection_dossier", req), c["dossier"])
            self.assertEqual(c["record"], record["record_id"])
            self.assertIn(c["site"]["record"], record["evidence"])
            self.assertIn(c["site"]["measurement"], record["evidence"])
        result = run("R03", t)
        self.assertEqual(result["data"]["recheck_records"], ["BB-11", "BB-12"])
        self.assertEqual(result["data"]["history"][0]["delta"], 0.6)
        t["citations"][0]["site"]["measurement"]["material_lot"] = "LOT-2"
        self.assertEqual(run("R03", t)["data"]["recheck_records"], ["BB-12"])

    def test_sample_lot_age_unit_and_replacement(self):
        for key, value in (("lot", "LOT-2"), ("batch", "DOT-2"), ("age_days", 27), ("unit", "kPa"),
                           ("tested_at", at("09:00", "2026-07-23")), ("replaces_revision", "R02"),
                           ("authorization", ""), ("confirmed", False), ("front", "B5"), ("value", True)):
            t = self.table("R03")
            t["tests"][-1][key] = value
            doc = run("R03", t)
            self.assertIsNone(doc["rows"][0]["delta"], key)
            self.assertEqual(doc["rows"][1]["outcome"], "pass")
            self.assertEqual(doc["summary"]["recheck_count"], 0)
        t = self.table("R03")
        t["samples"][1].update(sample_code="M01", batch="DOT-2")
        t["tests"][1].update(sample_code="M01", batch="DOT-2")
        t["tests"].append(dict(t["tests"][2], id="COPY-TN2"))
        self.assertEqual(run("R03", t)["summary"]["pending"], 0)
        t["samples"][1]["batch"] = "DOT-1"
        self.assertEqual(run("R03", t)["summary"]["pending"], 2)

    def test_replacement_citations_require_confirmed_report_at_both_times(self):
        tables = self.table("R03")
        citation = tables["citations"][0]
        citation["report"] = "TN2"
        draft = citation["dossier"]["draft"]
        draft["attachments"][-1]["id"] = "TN2"
        draft["checks"][0]["rule"]["document"] = "TN2"
        draft["checks"][0]["result"].update(document="TN2", value=30.4)
        site = citation["site"]
        site["measurement"].update(document_id="TN2", locator="T01/TN2")
        site["measurement"]["measurement"]["value"] = 30.4
        for measured, recorded, held in (("17:10", "17:15", True), ("17:29", "17:31", True),
                                         ("17:30", "17:29", True), ("17:30", "17:30", False),
                                         ("17:31", "17:32", False)):
            with self.subTest(measured=measured, recorded=recorded):
                site["measurement"]["reviewed_at"] = at(measured)
                citation["at"] = site["record"]["reviewed_at"] = at(recorded)
                result = run("R03", tables)
                expected = ["BB-11", "BB-12"] if held else ["BB-12"]
                self.assertEqual(result["data"]["recheck_records"], expected)
                self.assertEqual(result["rows"][0]["recheck_records"], expected)
                self.assertEqual(result["summary"]["recheck_count"], len(expected))
                self.assertEqual(result["rows"][0]["outcome"], "unknown" if held else "pass")
                self.assertEqual(result["rows"][0]["delta"], 0.6)
                self.assertEqual(result["rows"][1]["outcome"], "pass")

    def test_briefing_difference_moves_and_duplicates(self):
        t = self.table("R04", "invalid")
        result = run("R04", t)
        session, = result["data"]["sessions"]
        self.assertEqual((session["raw_briefings"], session["briefed"], session["present"], session["common"]),
                         (16, 15, 15, 14))
        self.assertEqual((session["only_briefed"], session["only_present"]), (["P15"], ["P16"]))
        for key, value in (("at", at("11:30")), ("front", "B4"), ("crew", "TO-A"), ("topic", "PB-02"),
                           ("transfer_ref", "MOVE-1"), ("confirmed", False)):
            t = self.table("R04")
            t["handoffs"][0][key] = value
            result = run("R04", t)["summary"]
            self.assertEqual((result["transfer_pending"], result["common"]), (1, 15), key)
        t = self.table("R04")
        t["briefings"][-1]["front"] = "B5"
        self.assertEqual(run("R04", t)["summary"]["pending"], 1)
        t["briefings"][-1]["person_id"] = "Tên thật"
        with self.assertRaisesRegex(ValueError, "FIELD_ANONYMOUS_IDS_ONLY"):
            run("R04", t)

    def test_identity_bounds(self):
        t = self.table("R01")
        t["labor"][0]["project"] = "ANOTHER"
        self.assertEqual(run("R01", t)["summary"]["known_person_hours"], 2)
        t["transfers"].append(t["transfers"][0])
        with self.assertRaisesRegex(ValueError, "FIELD_DUPLICATE_ID"):
            run("R01", t)
        t.pop("labor")
        with self.assertRaisesRegex(ValueError, "FIELD_TABLES"):
            run("R01", t)
