"""Negative controls for linked permit rounds, location changes and work-order histories."""
from copy import deepcopy
import unittest

from examples.workbench.permit_operations import cases, complete, facility, moved_equipment, permit
from servers.permit_operations import review
from servers.storage import encode


HEADER = dict(project="DEMO", scope="B", as_of="2026-07-31")


def dossier(tables):
    return review("R32", HEADER, tables)


def report(tables):
    return review("R33", HEADER, tables)


def meter_case():
    t = facility()
    order = dict(t["orders"][10], id="WO-H", unit="h", due_hours=1500, source="PH-H")
    del order["due_on"]
    t["orders"].append(order)
    t["readings"].append(dict(id="METER", asset_id="EQ-02", serial="SN02", level="L2", room="P102",
                              system="VENT", hours=1510, unit="h", date="2026-07-31", source="LOG", confirmed=True))
    return t


class Samples(unittest.TestCase):
    def test_all_expected_values_and_record_links(self):
        for code, spec in cases().items():
            for stage in ("base", "invalid", "revised"):
                tables, expected = spec[stage]
                before = encode(tables)
                doc = review(code, HEADER, tables)
                self.assertEqual(encode(tables), before)
                encode(doc)
                for path, value in expected.items():
                    node = doc
                    for part in path.split("."):
                        node = node[int(part)] if part.isdecimal() else node[part]
                    self.assertEqual(node, value, (code, stage, path))
                issues = []
                for row in doc["rows"]:
                    if row["outcome"] != "pass":
                        issues.append(row["subject"])
                    self.assertTrue(row["links"] and row["recipient"])
                    for name, key in row["links"]:
                        self.assertIn(key, {r["id"] for r in tables[name]})
                self.assertEqual(issues, [spec["key"]] if stage == "invalid" else [])

    def test_duplicate_ids_and_cutoffs(self):
        for code, t, name in (("R32", permit(), "receipts"), ("R33", facility(), "orders")):
            t[name].append(deepcopy(t[name][0]))
            with self.assertRaisesRegex(ValueError, "OPERATIONS_DUPLICATE_ID"):
                review(code, HEADER, t)
        doc = review("R32", dict(HEADER, as_of="2026-07-14"), permit())
        self.assertEqual(doc["summary"]["received"], 1)
        with self.assertRaisesRegex(ValueError, "OPERATIONS_PERIOD"):
            review("R33", dict(HEADER, scope="A"), facility())


class SupplementHistory(unittest.TestCase):
    def test_an_older_receipt_does_not_cover_a_second_dispatch_in_the_same_round(self):
        t = permit()
        t["responses"].append(dict(t["responses"][-1], id="R2B", response_id="PH-02B", sent_on="2026-07-26"))
        t["receipts"].append(dict(t["receipts"][-1], id="COPY"))
        doc = dossier(t)
        self.assertEqual(doc["summary"]["pending"], 1)
        self.assertEqual(doc["data"]["rounds"][0]["receipt_id"], "BN-01")
        second = doc["data"]["rounds"][1]
        self.assertIsNone(second["receipt_id"])
        self.assertEqual(second["response_history"][-1]["receipts"], [])
        self.assertIn("PH-02B", doc["data"]["questions"][0]["question"])
        t["receipts"].append(dict(t["receipts"][-1], id="R2B-ACK", response_id="PH-02B",
                                  receipt_id="BN-02B", received_on="2026-07-27"))
        t["responses"].reverse()
        checked = dossier(t)
        self.assertEqual(checked["summary"]["pending"], 0)
        self.assertEqual(checked["data"]["rounds"][1]["response_history"][-1]["receipts"], ["BN-02B"])

    def test_late_reply_and_repeated_receipt_for_first_round_do_not_clear_second(self):
        t = cases()["R32"]["invalid"][0]
        t["responses"].append(dict(t["responses"][0], id="LATE", response_id="PH-01B", sent_on="2026-07-25"))
        t["receipts"].append(dict(t["receipts"][0], id="COPY"))
        t["receipts"].append(dict(t["receipts"][0], id="LATEACK", response_id="PH-01B",
                                  receipt_id="BN-01B", received_on="2026-07-26"))
        t["requests"].reverse()
        t["receipts"].reverse()
        doc = dossier(t)
        self.assertEqual((doc["summary"]["pending"], doc["summary"]["received"]), (1, 1))
        first, second = doc["data"]["rounds"]
        self.assertEqual(first["receipt_id"], "BN-01")
        self.assertEqual((second["sheet_revision"], second["delta_m2"], second["receipt_id"]), ("R04", 0, None))
        self.assertEqual(doc["data"]["questions"][0]["request_id"], "YC-02")
        self.assertFalse(doc["data"]["submitted_by_tool"])

    def test_unchanged_area_and_bim_receipt_are_insufficient(self):
        for change in (dict(channel="bim"), dict(received_on="2026-07-13"), dict(confirmed=1),
                       dict(received_on="2026-08-01"), dict(sheet_revision="R03"), dict(round_no=1),
                       dict(response_id="PH-01"), dict(site="KHU-2"), dict(block="A"), dict(dossier_id="HS-02"),
                       dict(file_version="V03"), dict(indicator="NFA"), dict(package_id="P02")):
            t = permit()
            t["receipts"][1].update(change)
            doc = dossier(t)
            self.assertEqual((doc["summary"]["received"], doc["summary"]["pending"]), (1, 1), change)
            self.assertEqual(doc["data"]["rounds"][1]["delta_m2"], 0)
            self.assertEqual(doc["rows"][0]["outcome"], "pass")

    def test_unverified_basis_and_wrong_dimensions_are_not_compared(self):
        for change in (dict(verified_on="2026-08-01"), dict(checked_by=""), dict(confirmed=False),
                       dict(site="OTHER"), dict(revision="OLD"), dict(source="")):
            t = permit()
            t["basis"][0].update(change)
            self.assertEqual(dossier(t)["summary"]["pending"], 2)
        t = permit()
        t["basis"][0].update(valid_until="2026-07-09")
        self.assertEqual(dossier(t)["summary"]["pending"], 1)
        for change in (dict(unit="m"), dict(area=True), dict(area=-5), dict(method="OTHER"), dict(round_no=True)):
            t = permit()
            t["sheets"][1].update(change)
            self.assertIsNone(dossier(t)["data"]["rounds"][1]["delta_m2"])
        t = permit()
        t["sheets"][1].update(area=4880)
        doc = dossier(t)
        self.assertEqual((doc["summary"]["received"], doc["summary"]["pending"]), (2, 1))
        self.assertEqual(doc["data"]["rounds"][1]["delta_m2"], 60)
        self.assertEqual(doc["rows"][1]["outcome"], "fail")

    def test_clashing_references_and_abandoned_request(self):
        t = permit()
        t["receipts"][1]["receipt_id"] = "BN-01"
        self.assertEqual(dossier(t)["summary"]["received"], 0)
        t = permit()
        t["requests"].pop()
        with self.assertRaisesRegex(ValueError, "PERMIT_ORPHAN_DOCUMENT"):
            dossier(t)
        t = permit()
        t["requests"].append(dict(t["requests"][0], id="YC-COPY"))
        with self.assertRaisesRegex(ValueError, "PERMIT_DUPLICATE_REQUEST"):
            dossier(t)


class ShiftHistory(unittest.TestCase):
    def test_room_change_requires_register_and_correct_historic_room(self):
        t = moved_equipment()
        doc = report(t)
        a, b = doc["data"]["shift_handover"]
        self.assertEqual((a["work_id"], a["asset_id"], a["room"]), ("WO-11", "EQ-02", "P102"))
        self.assertEqual((b["work_id"], b["room"], b["register_room"], b["handover_room"]),
                         ("WO-12", None, "P101", "P201"))
        t["register"][0].update(file_version="V03", room="P201", source="SO-03")
        doc = report(t)
        self.assertEqual(doc["summary"]["carryover_overdue"], 1)
        self.assertEqual(doc["data"]["shift_handover"][1]["room"], "P201")
        self.assertEqual(len(doc["data"]["period_report"]), 11)
        self.assertEqual((doc["summary"]["open_overdue"], doc["summary"]["late"]), (1, 1))
        self.assertFalse(doc["data"]["closed_by_tool"])
        for table, change in (("moves", dict(serial="SN02")), ("moves", dict(moved_on="2026-08-01")),
                              ("assets", dict(file_version="V04")), ("register", dict(level="L2")),
                              ("register", dict(confirmed=1)), ("register", dict(source="P01-V03")),
                              ("opening", dict(room="P201"))):
            changed = deepcopy(t)
            changed[table][0].update(change)
            report_doc = report(changed)
            self.assertEqual(report_doc["summary"]["held_orders"], 1)
            self.assertEqual(report_doc["summary"]["on_time_pct"], 81.82)

    def test_reopen_and_reclose_do_not_change_july_denominator(self):
        t = moved_equipment(closed=True)
        t["events"].append(dict(t["events"][-1], id="REOPEN", status="reopened", seq=2,
                                changed_on="2026-07-26", source="RO-12"))
        doc = report(t)
        self.assertEqual(doc["summary"]["shift_handover"], 2)
        self.assertEqual(doc["summary"]["carryover_overdue"], 1)
        self.assertEqual([r["status"] for r in doc["data"]["carryover"][0]["history"]], ["completed", "reopened"])
        complete(t, "WO-12", "2026-07-29", "BB-12B")
        t["events"].reverse()
        doc = report(t)
        self.assertEqual([r["work_id"] for r in doc["data"]["shift_handover"]], ["WO-11"])
        self.assertEqual(doc["summary"]["on_time_pct"], 81.82)
        self.assertEqual(doc["data"]["carryover"][0]["history"][-1]["evidence"], "BB-12B")
        t["evidence"][-1]["ref"] = "BB-12"
        self.assertEqual(report(t)["summary"]["held_orders"], 1)

    def test_opening_and_closure_documents_require_a_unique_match(self):
        for table, change in (("evidence", dict(confirmed=False)), ("evidence", dict(work_revision="B")),
                              ("evidence", dict(done_on="2026-07-20")), ("events", dict(seq=True)),
                              ("events", dict(changed_on="2026-07-23")), ("opening", dict(as_of="2026-07-01")),
                              ("opening", dict(due_on="2026-07-01")), ("orders", dict(recipient=""))):
            t = moved_equipment(True)
            t[table][-1].update(change)
            summary = report(t)["summary"]
            self.assertEqual((summary["held_orders"], summary["on_time_pct"]), (1, 81.82), change)
        for name in ("orders", "opening", "events", "evidence", "moves"):
            t = moved_equipment(True)
            t[name].pop()
            result = report(t)
            self.assertEqual([r["work_id"] for r in result["data"]["shift_handover"]], ["WO-11", "WO-12"])
            self.assertEqual(result["data"]["carryover"][0]["state"], "hold")

    def test_day_and_meter_histories_are_independent(self):
        t = meter_case()
        doc = report(t)
        self.assertEqual((doc["summary"]["due"], doc["summary"]["hourly_due"]), (11, 1))
        self.assertEqual(doc["summary"]["shift_handover"], 3)
        complete(t, "WO-H", "2026-07-25", "BB-H", hours=1505)
        doc = report(t)
        self.assertEqual((doc["summary"]["hourly_due"], doc["summary"]["late"]), (0, 1))
        self.assertEqual(doc["data"]["hourly"][0]["state"], "late")
        for table, change in (("readings", dict(serial="SN01")), ("readings", dict(unit="day")),
                              ("readings", dict(date="2026-07-30")), ("readings", dict(hours=1499)),
                              ("evidence", dict(done_hours=True)), ("orders", dict(due_hours=-1))):
            changed = deepcopy(t)
            changed[table][-1].update(change)
            summary = report(changed)["summary"]
            self.assertEqual((summary["held_orders"], summary["on_time_pct"]), (1, 81.82))
        t["evidence"][0]["done_hours"] = 10
        self.assertIsNone(report(t)["summary"]["on_time_pct"])

    def test_duplicated_source_and_missing_identity_do_not_count_as_completions(self):
        t = facility()
        t["orders"].append(dict(t["orders"][0], id="WO-COPY"))
        summary = report(t)["summary"]
        self.assertEqual(summary["held_orders"], 2)
        self.assertEqual(summary["due"], 10)
        self.assertIsNone(summary["on_time_pct"])
        t = facility()
        t["assets"][0]["serial"] = "sn02"
        self.assertEqual(report(t)["summary"]["held_orders"], 12)
        t = facility()
        t["register"].pop(0)
        self.assertEqual(report(t)["summary"]["held_orders"], 1)
