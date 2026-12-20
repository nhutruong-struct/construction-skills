"""Reconcile shift records independently of the host, store and tool registry."""
from copy import deepcopy
import unittest

from examples.workbench.trade_trace import at, cases
from servers.storage import encode
from servers.trade_trace import review


HEADER = dict(scope="B", project="DEMO", as_of="2026-07-31")


def run(code, tables, **kwargs):
    return review(code, dict(HEADER, **kwargs), tables)


class ShiftDocuments(unittest.TestCase):
    def test_cases_and_source_links(self):
        for code, spec in cases().items():
            for stage in ("base", "invalid", "revised"):
                with self.subTest(role=code, stage=stage):
                    tables, expected = spec[stage]
                    original = encode(tables)
                    doc = run(code, tables)
                    self.assertEqual(encode(tables), original)
                    for path, value in expected.items():
                        item = doc
                        for key in path.split("."):
                            item = item[int(key)] if key.isdecimal() else item[key]
                        self.assertEqual(item, value, path)
                    held = []
                    seen = set()
                    for row in doc["rows"]:
                        self.assertNotIn((row["subject"], row["rule"]), seen)
                        seen.add((row["subject"], row["rule"]))
                        self.assertTrue(row["links"] and row["recipient"])
                        for table, key in row["links"]:
                            self.assertIn(key, {r["id"] for r in tables[table]})
                        if row["outcome"] != "pass":
                            held.append(row["subject"])
                    self.assertEqual(held, [spec["key"]] if stage == "invalid" else [])

    def test_wrong_shift_scope_repeated_id_and_premature_cutoff(self):
        for code, spec in cases().items():
            with self.subTest(role=code):
                tables = spec["revised"][0]
                with self.assertRaisesRegex(ValueError, "TRACE_SHIFT"):
                    run(code, tables, scope="C")
                early = run(code, tables, as_of="2026-07-24")
                self.assertTrue(any(r["outcome"] == "unknown" for r in early["rows"]))
                tables["shifts"].append(dict(tables["shifts"][0]))
                with self.assertRaisesRegex(ValueError, "TRACE_DUPLICATE_ID"):
                    run(code, tables)

    def test_two_rooms_hold_two_positions_for_one_serial(self):
        tables = cases()["R08"]["invalid"][0]
        result = run("R08", tables)
        first, second = result["rows"]
        self.assertEqual((first["subject"], first["pending_positions"], first["test_id"]), ("SN01", 2, None))
        self.assertEqual((second["current_room"], second["test_id"]), ("R42", "TEST-P21"))
        self.assertEqual([r["state"] for r in result["data"]["history"]], ["hold", "hold", "current"])

    def test_only_the_current_installation_can_supply_a_current_test(self):
        tables = cases()["R08"]["revised"][0]
        first, second, _ = run("R08", tables)["data"]["history"]
        self.assertEqual((first["removed_at"], first["test_id"]), (at("23:30"), "TEST-P11"))
        self.assertEqual((second["installed_at"], second["test_id"]), (at("00:15"), "TEST-P12"))
        for change in (None, dict(placement_issue="A"), dict(room="R41"), dict(tested_at=at("00:04")),
                       dict(received_at=at("00:55")), dict(confirmed=1), dict(shift="S1"),
                       dict(received_at="2026-08-01T07:00:00+07:00")):
            values = deepcopy(tables)
            if change is None:
                values["tests"].pop()
            else:
                values["tests"][-1].update(change)
            doc = run("R08", values)
            self.assertEqual(doc["summary"]["current_positions"], 2)
            self.assertEqual(doc["summary"]["tested_current"], 1)
            self.assertEqual(doc["rows"][0]["current_room"], "R51")
            self.assertIsNone(doc["rows"][0]["test_id"])

    def test_installation_cannot_move_without_matching_handover(self):
        for key, change in (("stock", {"verified": False}), ("stock", {"quantity": True}),
                            ("placements", {"label_ref": "PHOTO-X"}), ("placements", {"zone": "B6"}),
                            ("transfers", {"origin_issue": "B"}), ("transfers", {"to_zone": "B6"}),
                            ("transfers", {"removed_at": at("00:10")}),
                            ("transfers", {"delivered_at": at("00:20")}),
                            ("transfers", {"removed_at": "2026-07-24T22:00:00+08:00"})):
            tables = cases()["R08"]["revised"][0]
            tables[key][0].update(change)
            first, other = run("R08", tables)["rows"]
            self.assertEqual(first["pending_positions"], 2)
            self.assertEqual(other["outcome"], "pass")

    def test_bars_count_does_not_establish_length(self):
        for value in (None, "", True, -1, 0, "6000"):
            tables = cases()["R09"]["base"][0]
            tables["cards"][1]["length"] = value
            doc = run("R09", tables)
            self.assertEqual(doc["summary"]["counted_bars"], 15)
            self.assertIsNone(doc["rows"][1]["delta_mm"])
            self.assertEqual(doc["rows"][1]["outcome"], "unknown")

    def test_bar_identity_grade_and_diameter(self):
        for change, expected in ((dict(bbs_id="BBS-11"), "unknown"), (dict(revision="K05"), "unknown"),
                                 (dict(grade="G2"), "fail"), (dict(diameter=14), "fail"),
                                 (dict(unit="m"), "unknown"), (dict(bbs_source="wrong"), "unknown")):
            tables = cases()["R09"]["base"][0]
            tables["cards"][1].update(change)
            first, second = run("R09", tables)["rows"]
            self.assertEqual((first["outcome"], second["outcome"]), ("pass", expected))
        t = cases()["R09"]["base"][0]
        t["bbs"].append(dict(t["bbs"][0], id="BBS-duplicate"))
        self.assertEqual(run("R09", t)["summary"]["unresolved"], 1)

    def test_repeated_replacement_does_not_double_count_receipts(self):
        for name, changes in (("cards", {"replaces": "C11"}), ("receipts", {"card_issue": "A"}),
                              ("receipts", {"received_at": at("21:00")}),
                              ("receipts", {"pieces": True}), ("receipts", {"count_unit": "kg"})):
            tables = cases()["R09"]["revised"][0]
            tables[name][-1].update(changes)
            result = run("R09", tables)
            self.assertEqual(result["summary"]["counted_bars"], 7)
            self.assertEqual(result["summary"]["uncounted_bundles"], 1)
        tables = cases()["R09"]["revised"][0]
        tables["receipts"].append(dict(tables["receipts"][-1], id="COPY"))
        result = run("R09", tables)
        self.assertEqual(result["summary"]["counted_bars"], 7)
        self.assertEqual([r["current"] for r in result["data"]["history"]], [True, False, True])

    def test_weld_repair_keeps_prior_material_and_requires_exact_allocation(self):
        for stage, wanted in (("base", "L2"), ("invalid", None), ("revised", "L3")):
            tables = cases()["R10"][stage][0]
            tables["issues"].reverse()
            tables["passes"].reverse()
            doc = run("R10", tables)
            self.assertEqual([e["lot"] for e in doc["data"]["history"]], ["L1", "L1", wanted, "L2", "L3"])
            self.assertEqual(doc["rows"][0]["last_lot"], wanted)
        for field, change in (("repair", True), ("repair", 1), ("weld", "W21"), ("lot", "L2"),
                              ("confirmed", False), ("issue_revision", "B"), ("pass_revision", "B")):
            tables = cases()["R10"]["revised"][0]
            tables["allocations"][-1][field] = change
            self.assertEqual(run("R10", tables)["summary"]["traced"], 2)

    def test_issue_return_windows_and_reporting_times(self):
        for change in (dict(returned_at=at("00:30")), dict(returned_at=at("04:01")),
                       dict(lot="L9"), dict(welder="P3"), dict(crew="T2"), dict(confirmed=False)):
            tables = cases()["R10"]["revised"][0]
            tables["returns"][-1].update(change)
            self.assertIsNone(run("R10", tables)["rows"][0]["last_lot"])
        tables = cases()["R10"]["revised"][0]
        tables["returns"][-1]["returned_at"] = at("04:00")
        self.assertEqual(run("R10", tables)["summary"]["traced"], 3)
        report = tables["reports"][2]
        report["received_at"] = "2026-08-01T07:05:00+07:00"
        self.assertEqual(run("R10", tables)["summary"]["traced"], 2)
        self.assertEqual(run("R10", tables, as_of="2026-08-01")["summary"]["traced"], 3)
        report["inspected_at"] = at("00:29")
        self.assertEqual(run("R10", tables, as_of="2026-08-01")["summary"]["traced"], 2)

    def test_duplicate_weld_pass_and_replaced_report(self):
        t = cases()["R10"]["base"][0]
        t["passes"].append(dict(t["passes"][2], id="DUPLICATE"))
        result = run("R10", t)
        self.assertEqual((result["summary"]["traced"], result["summary"]["traced_passes"]), (2, 4))
        t = cases()["R10"]["base"][0]
        report = t["reports"][2]
        t["reports"].append(dict(report, id="NDT-NEW", received_at=at("03:00")))
        self.assertIsNone(run("R10", t)["rows"][0]["last_lot"])
        t["reports"][-1]["replaces"] = report["id"]
        self.assertEqual(run("R10", t)["rows"][0]["last_lot"], "L2")
