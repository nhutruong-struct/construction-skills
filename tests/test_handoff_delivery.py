"""Independent controls for changes to IFC content and the receipt of historical supplements."""
from base64 import b64decode
from copy import deepcopy
from hashlib import sha256
import unittest

from examples.workbench import delivery_versions as demo, handoff_delivery as links, permit_operations as fm, replay
from servers import delivery_versions, permit_operations
from servers.storage import encode


def _worker(role, stage, **tables):
    header = dict(project="DEMO", scope="B", as_of="2026-07-31", mode="sample",
                  revision={"base": "A", "invalid": "B", "revised": "C"}[stage])
    worker = delivery_versions if role == "R31" else permit_operations
    return worker.review(role, header, tables)


class Handoffs(unittest.TestCase):
    def test_control_totals_and_reproducibility(self):
        docs = {"L05": links._file_change(_worker), "L06": links._older_round(_worker)}
        self.assertEqual(docs["L05"]["changed"],
                         dict(moved_assets=[0, 1], reopened_packages=[0, 2], held_orders=[0, 1]))
        self.assertEqual(docs["L05"]["unchanged"],
                         dict(july_due=11, july_on_time=9, july_on_time_pct=81.82, shift_handover=2))
        self.assertEqual(docs["L06"]["changed"],
                         dict(permit_receipts=[0, 1], pending_rounds=[2, 1], unmatched_sheet_links=[0, 1]))
        self.assertEqual(docs["L06"]["unchanged"], dict(drawing_m2=4820, delta_m2=0, bim_packages_ready=2))
        for route in docs.values():
            self.assertTrue(route["checks"] and all(v is True for v in route["checks"].values()))
            self.assertGreaterEqual(len({s["sha256"] for s in route["sources"]}), 2)
            for row in route["sources"]:
                self.assertRegex(row["sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(encode(docs), encode(dict(L05=links._file_change(_worker), L06=links._older_round(_worker))))
        if {"R31", "R32", "R33"} <= replay.practice.jobs().keys():
            self.assertEqual(encode(links.run()), encode(docs))

    def test_same_name_wrong_copy_stops_location_export(self):
        tables = demo.changed_file()
        original, current = [r for r in tables["files"] if r["package"] == "P01"]
        verified = _worker("R31", "revised", **tables)
        self.assertEqual(original["name"], current["name"])
        self.assertEqual(original["revision"], current["revision"])
        fingerprint = sha256(b64decode(current["content_base64"], validate=True)).hexdigest()
        self.assertEqual(links._file_change(_worker)["sources"][1]["sha256"], fingerprint)
        current.update(content_base64=original["content_base64"])
        corrupted = _worker("R31", "revised", **tables)
        self.assertFalse(any(r["package"] == "P01" for r in corrupted["data"]["assets"]))
        self.assertTrue(replay.one(corrupted["data"]["files"], package="P02")["verified"])
        for doc in (corrupted, verified):
            with self.assertRaisesRegex(ValueError, "L05_UNVERIFIED_FILE"):
                links._facility_tables(doc, tables, "V03", fm.moved_equipment())

    def test_receiver_requires_its_own_evidence_and_preserves_equipment_identity(self):
        tables = demo.changed_file()
        result = _worker("R31", "revised", **tables)
        receiver = fm.moved_equipment()
        receiver["assets"].clear()
        pending, _ = links._facility_tables(result, tables, "V03", receiver)
        self.assertFalse(receiver["assets"])
        a, b = pending["assets"]
        self.assertEqual((a["room"], a["serial"], a["entity"]), ("P201", "SN01", "#13"))
        self.assertEqual((b["room"], b["serial"], b["entity"]), ("P102", "SN02", "#23"))
        doc = _worker("R33", "invalid", **pending)
        held = replay.one(doc["data"]["shift_handover"], work_id="WO-12")
        self.assertEqual((held["state"], held["register_room"], held["handover_room"]), ("hold", "P101", "P201"))
        stale = deepcopy(result)
        stale["data"]["assets"][0]["receipt_id"] = "RC-P01-V02"
        with self.assertRaisesRegex(ValueError, "L05_WRONG_ASSET_SOURCE"):
            links._facility_tables(stale, tables, "V03", receiver)
        result["data"]["assets"][0]["asset_id"] = "EQ-02"
        with self.assertRaisesRegex(ValueError, "L05_ASSET_IDS"):
            links._facility_tables(result, tables, "V03", receiver)

    def test_late_document_keeps_both_receipt_numbers_separate(self):
        before, after = links._late_reply()
        self.assertEqual(len(before["receipts"]), 0)
        self.assertGreater(after["responses"][0]["sent_on"], after["responses"][1]["sent_on"])
        self.assertEqual(links._older_round(_worker)["sources"][1]["sha256"], sha256(encode(after)).hexdigest())
        permit = _worker("R32", "invalid", **after)
        old, new = permit["data"]["rounds"]
        self.assertEqual((old["receipt_id"], new["receipt_id"]), ("BN-01", None))
        original = demo.cases()["R31"]["base"][0]
        t = links._recipient_links(original, permit)
        self.assertEqual(len(original["sheet_links"]), 1)
        self.assertEqual(replay.one(t["sheet_links"], permit_request="YC-01")["version"], "V01")
        self.assertEqual(replay.one(t["sheet_links"], permit_request="YC-02")["version"], "V02")
        reviewed = _worker("R31", "revised", **t)
        self.assertEqual(reviewed["data"]["sheet_links"][0]["receipt_id"], "RC-P01-V02")
        self.assertEqual(reviewed["data"]["pending_sheets"], ["CHECK-YC-01"])
        replay.one(t["sheet_links"], permit_request="YC-02")["receipt_id"] = old["receipt_id"]
        refused = _worker("R31", "invalid", **t)
        self.assertFalse(refused["data"]["sheet_links"])
        self.assertEqual(refused["summary"]["ready"], 2)

    def test_old_response_linked_to_new_round_does_not_supply_a_receipt(self):
        _, after = links._late_reply()
        after["receipts"][0]["request_id"] = "YC-02"
        held = _worker("R32", "invalid", **after)
        self.assertEqual(held["summary"]["received"], 0)
        self.assertEqual(held["summary"]["pending"], 2)
        self.assertEqual(held["data"]["rounds"][1]["delta_m2"], 0)
