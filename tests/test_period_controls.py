"""Two dated snapshots, checked through the assignment and the original controls workers."""
from copy import deepcopy
import unittest

from examples.workbench import pc, period_controls as sample, practice, proof
from servers import pc_review, period_controls
from servers.storage import encode


HEADER = dict(project="DEMO", scope="B", as_of="2026-07-31")


def review(tables):
    return period_controls.review("R18", HEADER, tables)


def rename(tables, uid):
    for records in tables.values():
        for row in records:
            if row.get("period") == "W31":
                row["TaskUID"] = uid


def second_front(tables):
    """Same position, independent BOQ, different unit and different crew."""
    for key in ("tasks", "plan", "diary", "acceptance", "hours"):
        for row in sample.sources()[key]:
            row.update(id="B"+row["id"], TaskUID="002", BOQ="W02", Unit="m")
            for field in ("Ticket", "Record", "AssignmentUID", "ResourceUID", "WBS"):
                if field in row:
                    row[field] = "B"+row[field]
            tables[key].append(row)
    return tables


class PeriodControls(unittest.TestCase):
    def test_saved_results_and_evidence(self):
        spec = sample.cases()["R18"]
        for stage in ("base", "invalid", "revised"):
            with self.subTest(stage=stage):
                case = practice.case("R18", stage)
                doc = proof.invoke(case["tool"], case)
                tables, expected = spec[stage]
                for path, value in expected.items():
                    self.assertEqual(doc["summary"][path.split(".")[1]], value)
                errors = []
                seen = set()
                for row in doc["rows"]:
                    self.assertTrue(row["recipient"] and row["links"] and row["evidence_rows"])
                    self.assertNotIn((row["subject"], row["rule"]), seen)
                    seen.add((row["subject"], row["rule"]))
                    for table, key in row["links"]:
                        self.assertIn(key, {r["id"] for r in tables[table]})
                    if row["outcome"] not in ("pass", "info"):
                        errors.append(row["subject"])
                self.assertEqual(errors, ["T24"] if stage == "invalid" else [])
                if stage == "invalid":
                    self.assertFalse(doc["data"]["progress_inputs"])
                    self.assertIsNone(doc["summary"]["required_hours"])

    def test_two_modes_produce_the_same_checked_hub_inputs(self):
        for make, actual, pending, remaining, needed in (
                (sample.sources, 700, 70, 300, 240), (sample.corrected, 695, 65, 305, 244)):
            delta = review(make("delta"))["data"]
            full = review(make("full"))["data"]
            for key in ("opening_inputs", "progress_inputs", "schedule_inputs"):
                self.assertEqual(delta[key], full[key])
            for opening in (True, False):
                packets = (delta["opening_inputs"] if opening else
                           {**delta["progress_inputs"], **delta["schedule_inputs"]})
                for key in ("pc-plan", "pc-diary", "pc-qa"):
                    self.assertEqual(packets[key]["history_mode"], "full")
                for name, args in pc.requests().items():
                    result = proof.invoke(name, dict(args=args, expect={},
                                                    assets={k: packets[k] for k in args.values()}))
                    if name == pc_review.IMPORT:
                        packets["pc-schedule"] = result
                    elif name == pc_review.PROGRESS:
                        line = result["summary"]
                        if opening:
                            self.assertEqual((line["actual"], line["accepted"]), (600, 540))
                            break
                        self.assertEqual((line["actual"], line["accepted"], line["pending"], line["remaining"]),
                                         (actual, 630, pending, remaining))
                        packets["pc-progress"] = result
                    elif name == pc_review.LABOR:
                        line = result["summary"]
                        self.assertEqual((line["actual_hours"], line["productivity"], line["required_hours"]),
                                         (80, 1.25, needed))
                        break

    def test_history_gaps_never_become_nine_hundred_remaining(self):
        for field, value in (("previous", None), ("previous_revision", "R01"),
                             ("history", "unknown"), ("history", "full")):
            values = sample.sources()
            values["periods"][1][field] = value
            report = review(values)
            line = report["summary"]
            self.assertEqual((line["period_actual"], line["period_accepted"]), (100, 90))
            for metric in ("actual", "pending", "remaining", "required_hours"):
                self.assertIsNone(line[metric])
            self.assertFalse(report["data"]["progress_inputs"])
        values = sample.sources()
        values["diary"][1]["Gross"] = 121
        self.assertIsNone(review(values)["summary"]["opening_actual"])

    def test_repeated_and_conflicting_documents(self):
        values = sample.corrected()
        replacement = values["diary"][-1]
        values["diary"].append(dict(replacement, id="COPY"))
        values["acceptance"].append(dict(values["acceptance"][-1], id="COPY"))
        saved = encode(values)
        report = review(values)
        self.assertEqual(saved, encode(values))
        m = report["summary"]
        self.assertEqual((m["actual"], m["actual_adjustment"], m["repeated"], m["corrections"]), (695, -5, 2, 1))
        self.assertEqual(report["data"]["corrections"][0]["links"], [["diary", "P24"], ["diary", "Q24"]])
        values["diary"][-1]["Gross"] = 118
        self.assertIsNone(review(values)["summary"]["actual"])
        values = sample.sources()
        values["diary"].append(dict(values["diary"][-1], id="COPY", Ticket="T27-COPY"))
        self.assertIsNone(review(values)["summary"]["period_actual"])

    def test_uid_change_must_be_confirmed_at_the_correct_exports(self):
        for mode in ("full", "delta"):
            values = sample.corrected(mode)
            rename(values, "1001")
            for mapping in ([], [dict(values["uid_map"][0], to_uid="1001", from_export="R02")],
                            [dict(values["uid_map"][0], to_uid="1001", confirmed_by="")], values["uid_map"]):
                changed = dict(values, uid_map=mapping)
                self.assertIsNone(review(changed)["summary"]["actual"])
            values["uid_map"][0]["to_uid"] = "1001"
            doc = review(values)
            self.assertEqual(doc["summary"]["actual"], 695)
            self.assertEqual({r["TaskUID"] for r in doc["data"]["progress_inputs"]["pc-diary"]["rows"]},
                             {"1001"})
            values["uid_map"].append(dict(values["uid_map"][0], id="M02", to_uid="1002"))
            self.assertIsNone(review(values)["summary"]["remaining"])

    def test_revision_and_spatial_limits(self):
        for field, change in (("periods", {"baseline_id": "BL02"}), ("periods", {"utc_offset": "+08:00"}),
                              ("tasks", {"BLFinish": "2026-07-29"}), ("tasks", {"CalendarRevision": "V2"}),
                              ("tasks", {"Area": "C"}), ("tasks", {"WBS": "7"}), ("plan", {"Unit": "m"}),
                              ("acceptance", {"export": "R03"}), ("acceptance", {"Day": "2026-07-28"}),
                              ("acceptance", {"Accepted": 200}), ("diary", {"Gross": True}),
                              ("diary", {"Mode": "cumulative"}), ("diary", {"Gross": -1}),
                              ("diary", {"TaskUID": "1"}), ("diary", {"Unit": "m³"})):
            with self.subTest(field=field, change=change):
                values = sample.sources()
                values[field][-1].update(change)
                self.assertFalse(review(values)["data"]["progress_inputs"])
        values = sample.sources()
        values["periods"][0]["project"] = "OTHER"
        with self.assertRaisesRegex(ValueError, "PERIOD_PROJECT"):
            review(values)
        with self.assertRaisesRegex(ValueError, "PERIOD_ORDER"):
            period_controls.review("R18", dict(HEADER, as_of="2026-07-26"), sample.sources())

    def test_old_record_cannot_change_silently(self):
        for fields in (dict(confirmed_by=""), dict(Revision="A"), dict(Day="2026-07-23"),
                       dict(replaces="T24@C"), dict(Shift="S2")):
            values = sample.corrected()
            values["diary"][-1].update(fields)
            self.assertIsNone(review(values)["summary"]["actual"])
        values = sample.sources("full")
        next(r for r in values["diary"] if r["id"] == "Q20")["Gross"] += 1
        self.assertIsNone(review(values)["summary"]["actual"])
        values = sample.corrected("full")
        next(r for r in values["acceptance"] if r["id"] == "Q24").update(
            Revision="B", replaces="BB24@A", confirmed_by="QA-2", Accepted=107)
        m = review(values)["summary"]
        self.assertEqual((m["accepted_adjustment"], m["accepted"], m["actual"], m["pending"]), (-1, 629, 695, 66))

    def test_quantity_remains_visible_when_hours_or_productivity_are_held(self):
        for changes in (None, dict(HourUnit="min"), dict(ActualHours=97), dict(People=0),
                        dict(TaskUID="1"), dict(ActualHours=0), dict(Capacity=10), dict(Day="2026-07-28")):
            values = sample.sources()
            if changes is None:
                values["hours"].clear()
            else:
                values["hours"][0].update(changes)
            m = review(values)["summary"]
            self.assertEqual(m["actual"], 700)
            self.assertEqual((m["hours_held"], m["productivity"], m["required_hours"]), (1, None, None))
        values = sample.sources()
        values["diary"][-1].update(Gross=100, Rework=5)
        m = review(values)["summary"]
        self.assertEqual((m["actual"], m["rework"], m["period_actual"], m["productivity"]), (695, 5, 95, None))

    def test_independent_line_and_shared_crew(self):
        values = second_front(deepcopy(sample.cases()["R18"]["invalid"][0]))
        result = review(values)
        self.assertNotIn("actual", result["summary"])
        first, second = result["data"]["lines"]
        self.assertIsNone(first["actual"])
        self.assertEqual((second["actual"], second["Unit"], second["required_hours"]), (700, "m", 240))
        self.assertEqual([r["BOQ"] for r in result["data"]["progress_inputs"]["pc-boq"]["rows"]], ["W02"])
        values["hours"][-1]["ResourceUID"] = "N1"
        self.assertIsNone(review(values)["data"]["lines"][1]["required_hours"])
