"""Field trade acceptance and handoffs between transfer, stock and procurement."""

from copy import deepcopy
from hashlib import sha256
import unittest

from examples.workbench import qa_field, shifts, trade_shift
from examples.workbench.trial import Samples
from servers import reviews, shift_review, trade_shift_review
from servers.catalog import Schema
from servers.storage import encode


EQUIPMENT, WELD, STOCK = (trade_shift_review.EQUIPMENT, trade_shift_review.WELD, trade_shift_review.STOCK)
OUTPUT, TRANSFER, EVIDENCE = shift_review.OUTPUT, shift_review.TRANSFER, shift_review.EVIDENCE


class TradeShiftReviews(unittest.TestCase):
    def setUp(self):
        self.cases = trade_shift.cases()
        self.roles = trade_shift.role_cases()

    @staticmethod
    def packet(case):
        return case["assets"][case["args"]["source_id"]]

    def run_case(self, name, case=None):
        case = case or self.cases[name]
        ctx = reviews.Sources(Samples(case["assets"]))
        out = trade_shift_review.review(name, case["args"], ctx)
        encode(out)
        return out

    def test_three_new_tools_and_seven_role_packets(self):
        self.assertEqual(set(self.cases), {EQUIPMENT, WELD, STOCK})
        self.assertEqual(set(self.roles), {"vn-equipment-operator", "vn-formwork-worker", "vn-mason", "vn-mep-installer",
                                          "vn-rebar-worker", "vn-welder", "vn-site-storekeeper"})
        packets = [*self.cases.items(), *((case["tool"], case) for case in self.roles.values())]
        for name, case in packets:
            with self.subTest(name=name, source=case["args"]["source_id"]):
                _, _, schema = trade_shift_review.contracts()[name]
                Schema.check_schema(schema)
                self.assertEqual(schema["required"], ["source_id"])
                self.assertIs(schema["additionalProperties"], False)
                summary = self.run_case(name, case)["summary"]
                self.assertEqual({key: summary[key] for key in case["expect"]}, case["expect"])

    def test_legacy_shift_worker_outputs_match_exactly(self):
        for name, case in shifts.cases().items():
            with self.subTest(name=name):
                ctx = reviews.Sources(Samples(case["assets"]))
                self.assertEqual(self.run_case(name, case), shift_review.review(name, case["args"], ctx))

    def test_role_evidence_contains_issued_rows_and_does_not_change_on_reimport(self):
        for role, spec in qa_field.cases().items():
            with self.subTest(role=role):
                revised, duplicate = spec["revised"][0], spec["duplicate"][0]
                for case in (spec["base"][0], spec["invalid"][0], revised):
                    doc = self.packet(case)
                    self.assertTrue(case["assets"][spec["missing"]]["rows"])
                    for source in doc["sources"]:
                        asset = case["assets"][source["asset_id"]]
                        self.assertEqual(sha256(encode(asset)).hexdigest(), source["digest"])
                        for line in asset["rows"]:
                            records = doc[line["table"]]
                            self.assertIn(line["record"], records if isinstance(records, list) else [records])
                            self.assertEqual(line["record"]["revision"], source["revision"])
                for source in self.packet(revised)["sources"]:
                    key = source["asset_id"]
                    self.assertEqual(revised["assets"][key], duplicate["assets"][key])

    def test_equipment_overlap_isolated_and_unclassified_hours_not_silently_idle(self):
        packet = self.packet(self.cases[EQUIPMENT])
        packet["intervals"][1]["start_at"] = "2026-07-25T00:55:00+07:00"
        review = self.run_case(EQUIPMENT)
        self.assertEqual(review["summary"]["overlapping_intervals"], 2)
        self.assertIsNone(review["summary"]["work_hours"])
        self.assertEqual(review["data"]["known_hours"]["maintenance"], 1)
        self.assertEqual((review["summary"]["shift_hours"], review["summary"]["unverified_hours"]), (8, 7))

    def test_equipment_same_instant_cannot_bypass_shift_date_cutoff(self):
        packet = self.packet(self.cases[EQUIPMENT])
        for end in ("2026-07-25T04:00:00+07:00", "2026-07-24T21:00:00Z"):
            with self.subTest(end=end):
                packet.update(as_of="2026-07-24", end_at=end)
                out = self.run_case(EQUIPMENT)
                self.assertEqual(out["rows"][0]["rule"], "EQUIPMENT_SHIFT_SOURCE")
                self.assertFalse(out["summary"]["time_complete"])
                self.assertIsNone(out["summary"]["trips"])
                packet.update(as_of="2026-07-25")
                summary = self.run_case(EQUIPMENT)["summary"]
                self.assertEqual((summary["shift_hours"], summary["trips"]), (8, 18))

    def test_equipment_meter_reset_and_alert_are_held_without_converting_trips(self):
        packet = self.packet(self.cases[EQUIPMENT])
        packet.update(meter_end=3, safety_alert=True)
        review = self.run_case(EQUIPMENT)
        self.assertIsNone(review["summary"]["meter_delta"])
        self.assertIsNone(review["summary"]["volume_m3"])
        self.assertEqual(review["summary"]["trips"], 18)
        self.assertEqual(review["data"]["status"], "hold")
        self.assertEqual(next(r for r in review["rows"] if r["rule"] == "EQUIPMENT_SAFETY")["recipient"], "Phụ trách HSE")

    def test_equipment_requires_explicit_signed_volume_ticket(self):
        packet = self.packet(self.cases[EQUIPMENT])
        volume_row = dict(packet["output"][0], row_id="M3-01", line_id="02", unit="m3", quantity=36)
        packet["output"].append(volume_row)
        self.assertEqual(self.run_case(EQUIPMENT)["summary"]["volume_m3"], 36)
        volume_row["confirmed_by"] = None
        self.assertIsNone(self.run_case(EQUIPMENT)["summary"]["volume_m3"])

    def test_wrong_role_or_unknown_action_cannot_request_a_machine_operation(self):
        packet = self.packet(self.cases[EQUIPMENT])
        packet["role_id"] = "vn-foreman"
        with self.assertRaisesRegex(ValueError, "role_id"):
            self.run_case(EQUIPMENT)
        with self.assertRaisesRegex(ValueError, "UNKNOWN_TRADE_SHIFT_OPERATION"):
            trade_shift_review.review("start_machine", {"source_id": "demo-equipment-shift"}, None)

    def test_formwork_pending_panels_and_accessories_stay_separate(self):
        case = self.roles["vn-formwork-worker"]
        out = self.run_case(TRANSFER, case)
        closure = [item for item in out["rows"] if item["rule"] == "FORMWORK_BALANCE"]
        self.assertEqual((closure[0]["received"], closure[0]["pending_check"], closure[0]["state"]), (40, 2, "CHO"))
        self.assertEqual((closure[1]["received"], closure[1]["item_kind"]), (42, "accessory"))
        self.assertEqual(out["summary"]["received_panels"], 40)

    def test_formwork_missing_receipt_and_wrong_units_deny_verified_transfer(self):
        case = self.roles["vn-formwork-worker"]
        packet = self.packet(case)
        original = deepcopy(packet["transfers"])
        packet["transfers"] = [original[0]]
        self.assertEqual(self.run_case(TRANSFER, case)["summary"]["matched_transfers"], 0)
        packet["transfers"] = [original[0], dict(original[1], unit="ea")]
        out = self.run_case(TRANSFER, case)
        self.assertEqual(out["summary"]["held_transfers"], 1)
        self.assertIsNone(out["summary"]["transferred_panels"])

    def test_formwork_changed_receipt_quantity_does_not_count_partial(self):
        case = self.roles["vn-formwork-worker"]
        packet = self.packet(case)
        packet["transfers"] = packet["transfers"][:2]
        packet["transfers"][1]["quantity"] = 9
        self.assertEqual(self.run_case(TRANSFER, case)["summary"]["matched_transfers"], 0)

    def test_masonry_missing_rules_and_wrong_wall_face_preserve_gross_only(self):
        case = self.roles["vn-mason"]
        packet = self.packet(case)
        original = deepcopy(packet)
        for mode in ("rule", "face"):
            packet.clear()
            packet.update(deepcopy(original))
            if mode == "rule":
                packet["work"][0]["deduction_rule"] = None
            else:
                packet["openings"][0]["face"] = "EXTERIOR"
            out = self.run_case(OUTPUT, case)
            m12 = out["rows"][0]
            self.assertEqual(m12["gross_m2"], 24)
            self.assertIsNone(m12["new_m2"])
            self.assertEqual(out["summary"]["known_rework_m2"], 2)

    def test_masonry_named_threshold_applies_only_to_qualifying_opening(self):
        case = self.roles["vn-mason"]
        packet = self.packet(case)
        rule = packet["rules"][0]
        rule.update(method="at_least", minimum_m2=3)
        self.assertEqual(self.run_case(OUTPUT, case)["rows"][0]["new_m2"], 21)
        rule["minimum_m2"] = 4
        self.assertEqual(self.run_case(OUTPUT, case)["rows"][0]["new_m2"], 24)

    def test_masonry_conflicting_or_orphaned_opening_does_not_change_credit(self):
        for mode in ("conflict", "orphan", "repair"):
            case = deepcopy(self.roles["vn-mason"])
            packet = self.packet(case)
            opening = packet["openings"][0]
            if mode == "conflict":
                packet["openings"].append(dict(opening, opening_id="D2"))
            else:
                opening["work_row_id"] = "NO-WORK" if mode == "orphan" else "MA-09"
            result = self.run_case(OUTPUT, case)
            self.assertEqual(result["rows"][0]["state"], "CHO")
            self.assertIsNone(result["rows"][0]["new_m2"])
            self.assertEqual(result["rows"][1]["rework_m2"], 2)
        case = self.roles["vn-mason"]
        packet = self.packet(case)
        packet["openings"].append(dict(packet["openings"][0], row_id="OP-13", wall_id="M13", work_row_id="OTHER"))
        self.assertEqual(self.run_case(OUTPUT, case)["rows"][0]["new_m2"], 21)

    def test_mep_wrong_circuit_keeps_original_proof_and_units_visible(self):
        out = self.run_case(EVIDENCE, self.roles["vn-mep-installer"])
        n3, e3 = out["data"]["runs"]
        self.assertEqual((n3["quantity"], n3["unit"], n3["test_documents"]), (12, "m", ["TEST-N3"]))
        self.assertEqual((e3["quantity"], e3["unit"], e3["state"]), (4, "point", "CHO"))
        self.assertEqual(e3["excluded_evidence"][0]["route_id"], "E2")

    def test_mep_requires_confirmed_route_change_before_acceptance(self):
        case = self.roles["vn-mep-installer"]
        packet = self.packet(case)
        test = next(item for item in packet["evidence"] if item["row_id"] == "N3-test")
        packet["cases"][0]["route_changed"] = True
        packet["evidence"].append(dict(test, row_id="N3-BB", document_id="BB-N3", kind="acceptance", conclusion="accepted"))
        self.assertEqual(self.run_case(EVIDENCE, case)["summary"]["accepted_runs"], 0)
        packet["evidence"].append(dict(test, row_id="N3-C", document_id="RFI-N3", kind="change_authorization"))
        self.assertEqual(self.run_case(EVIDENCE, case)["summary"]["accepted_runs"], 1)

    def test_mep_negative_evidence_or_late_change_blocks_acceptance(self):
        for mode in ("photo", "test", "authorization"):
            with self.subTest(mode=mode):
                case = qa_field.cases()["vn-mep-installer"]["revised"][0]
                packet = self.packet(case)
                tests = packet["evidence"]
                proof = next(item for item in tests if item["row_id"] == "N3-test")
                if mode == "photo":
                    next(item for item in tests if item["kind"] == "photo" and item["route_id"] == "N3")["conclusion"] = "rejected"
                elif mode == "test":
                    tests.append(dict(proof, row_id="N3-fail", document_id="TEST-BAD", conclusion="rejected"))
                else:
                    packet["cases"][0]["route_changed"] = True
                    tests.append(dict(proof, row_id="N3-change", document_id="RFI-3", kind="change_authorization",
                                      reviewed_at="2026-07-24T16:00:00+07:00"))
                doc = self.run_case(EVIDENCE, case)
                self.assertEqual(doc["summary"]["accepted_runs"], 0)
                self.assertEqual(doc["summary"]["tested_runs"], 0 if mode == "test" else 1)
                self.assertEqual(doc["data"]["runs"][0]["quantity"], 12)

    def test_rebar_fabricated_quantity_is_never_deducted_a_second_time(self):
        case = self.roles["vn-rebar-worker"]
        packet = self.packet(case)
        next(item for item in packet["movements"] if item["event"] == "fabricated")["quantity"] = 32
        summary = self.run_case(TRANSFER, case)["summary"]
        self.assertEqual((summary["fabricated"], summary["book"], summary["difference"]), (32, 8, -1))

    def test_rebar_bbs_revision_or_wrong_bar_id_keeps_balance_unassigned(self):
        case = self.roles["vn-rebar-worker"]
        self.packet(case)["bbs"][0]["bbs_revision"] = "B01"
        out = self.run_case(TRANSFER, case)
        self.assertIsNone(out["summary"]["book"])
        self.assertEqual(out["rows"][0]["count"], 7)

    def test_rebar_return_ledger_cannot_repeat_either_leg_of_transfer(self):
        for side in (0, 1):
            with self.subTest(side=side):
                case = deepcopy(self.roles["vn-rebar-worker"])
                packet = self.packet(case)
                packet["areas"].append("KHO")
                bundle = packet["bundles"][0]
                bundle["counted"] = 6
                item = {key: bundle[key] for key in ("item_code", "spec", "lot_id", "unit")}
                legs = trade_shift.transfer_ticket(item, "X1", "B4", "KHO", 2, holder="BO-11", kind="return")
                for leg in legs:
                    leg["source"] = "RECORD"
                legs[side]["ticket_id"] = "returned-R12"
                packet["transfers"] = legs
                out = self.run_case(TRANSFER, case)
                self.assertEqual((out["summary"]["held_transfers"], out["summary"]["held_rows"]), (1, 1))
                self.assertIsNone(out["summary"]["book"])
                self.assertIsNone(out["summary"]["difference"])
                self.assertEqual(out["data"]["transfers"][0]["status"], "CHO")
                # With a single return posting, the correct balance is 8, leaving 2 unexplained.
                packet["movements"] = [m for m in packet["movements"] if m["event"] != "returned"]
                corrected = self.run_case(TRANSFER, case)["summary"]
                self.assertEqual((corrected["book"], corrected["difference"]), (8, -2))

    def test_transfer_ticket_line_cannot_be_reused_on_opposite_side(self):
        case = trade_shift.store_transfer()
        legs = self.packet(case)["transfers"]
        item = {k: legs[0][k] for k in ("item_code", "spec", "lot_id", "unit")}
        second = trade_shift.transfer_ticket(item, "LC-8", "T08", "WH-A", 5)
        second[0]["ticket_id"] = legs[1]["ticket_id"]
        legs.extend(second)
        legs.extend(trade_shift.transfer_ticket(item, "LC-9", "WH-A", "T08", 3))
        out = self.run_case(TRANSFER, case)
        self.assertEqual([t["status"] for t in out["data"]["transfers"]], ["CHO", "CHO", "DA_DOI_CHIEU"])
        self.assertEqual(out["summary"]["matched_transfers"], 1)

    def test_weld_photo_or_wrong_repair_number_never_proves_test(self):
        packet = self.packet(self.cases[WELD])
        event = packet["inspections"][0]
        event["kind"] = "photo"
        self.assertEqual(self.run_case(WELD)["summary"]["inspected"], 0)
        event.update(kind="ndt", repair_no=1)
        out = self.run_case(WELD)
        self.assertEqual(out["summary"]["unmatched_inspection_groups"], 1)
        self.assertEqual(out["summary"]["inspected"], 0)

    def test_weld_report_row_reused_for_another_joint_is_not_a_second_test(self):
        packet = self.packet(self.cases[WELD])
        packet["inspections"].append(dict(packet["inspections"][0], weld_id="W22"))
        doc = self.run_case(WELD)
        self.assertEqual((doc["summary"]["inspected"], doc["summary"]["pending"]), (0, 3))
        self.assertTrue(all(r["excluded"] for r in doc["data"]["history"][:2]))
        packet["inspections"][-1]["row_id"] = "KT-5-02"
        self.assertEqual(self.run_case(WELD)["summary"]["inspected"], 2)

    def test_weld_reimport_does_not_duplicate_one_report(self):
        packet = self.packet(self.cases[WELD])
        packet["inspections"].append(dict(packet["inspections"][0], row_id="KT-5-COPY"))
        result = self.run_case(WELD)
        self.assertEqual(result["summary"]["inspected"], 1)
        self.assertEqual(result["data"]["history"][0]["reports"], ["KT-5"])

    def test_weld_old_shift_keeps_history_without_new_production_credit(self):
        packet = self.packet(self.cases[WELD])
        packet["welds"][0]["reported_shift"] = "S0"
        out = self.run_case(WELD)
        self.assertEqual(out["summary"]["new_welds"], 1)
        self.assertEqual(out["rows"][0]["reports"], ["KT-5"])

    def test_stock_emits_the_declared_procurement_row_shape(self):
        stock = self.run_case(STOCK, trade_shift.stock_handoff_case())["data"]["stock_check"]
        self.assertEqual(set(stock[0]), {"project", "ref", "revision", "date", "locator", "item_code", "spec", "area", "unit",
                                         "lot_id", "quantity", "held", "reserved", "available"})
        self.assertEqual((stock[0]["quantity"], stock[0]["held"], stock[0]["reserved"], stock[0]["available"]), (220, 10, 30, 180))

    def _with_transfer(self, *, matched=True, stored=False):
        case = trade_shift.stock_handoff_case()
        doc = self.packet(case)
        receiving = doc["lots"][0]
        item = {key: receiving[key] for key in ("item_code", "spec", "lot_id", "unit")}
        transfer_doc = dict(profile="site-transfer-stock-v1", **trade_shift._base("WH-A", "T08"), project=doc["project"],
                            role_id="vn-site-storekeeper", warehouse_contact="Kho", foreman="Đội phủ trách",
                            transfers=trade_shift.transfer_ticket(item, "LC-7", "WH-A", "T08", 10)[:2 if matched else 1])
        transfer = trade_shift._sample("demo-store-transfer", transfer_doc, {}, [("TRANSFER", "R01")])
        case["assets"].update(transfer["assets"])
        doc["lots"].append(dict(receiving, row_id="FIRST", area="WH-A", opening=100, counted=90))
        receiving.update(opening=220, counted=230)
        doc.update(transfer_state="recorded", areas=["T08", "WH-A"])
        if stored:
            source = reviews.Sources(Samples(case["assets"]))
            args = transfer["args"]
            result = trade_shift_review.review(TRANSFER, args, source)
            case["assets"]["result-demo-transfer"] = dict(result, trace=source.trace(TRANSFER, args))
            doc["transfer_review_id"] = "result-demo-transfer"
        else:
            doc["transfer_source_id"] = transfer["args"]["source_id"]
        return case

    def test_stock_transfers_conserve_quantity_in_two_warehouses(self):
        for stored in (False, True):
            with self.subTest(reuse_saved_result=stored):
                case = self._with_transfer(stored=stored)
                out = self.run_case(STOCK, case)
                by_area = {lot["area"]: lot["book"] for lot in out["data"]["lots"]}
                self.assertEqual(by_area, {"T08": 230, "WH-A": 90})
                self.assertEqual(sum(by_area.values()), 320)
                self.assertEqual(out["summary"]["procurement_rows"], 2)

    def test_stock_incomplete_transfer_stops_credit_to_both_ends(self):
        out = self.run_case(STOCK, self._with_transfer(matched=False))
        self.assertTrue(all(item["book"] is None for item in out["data"]["lots"]))
        self.assertEqual(out["data"]["stock_check"], [])

    def test_stock_detects_same_ticket_in_movements_and_transfers(self):
        case = self._with_transfer()
        doc = self.packet(case)
        x = doc["lots"][0]
        doc["movements"].append(dict(**trade_shift._line("COPY", "PAPER"), area="T08", **{k: x[k] for k in ("item_code", "spec", "lot_id", "unit")},
                                     ticket_id="LC-7-in", line_id="01", date="2026-07-24", quantity=10,
                                     event="receipt", confirmed_by="Thủ kho"))
        out = self.run_case(STOCK, case)
        self.assertIsNone(out["data"]["lots"][0]["book"])
        self.assertEqual([item["area"] for item in out["data"]["stock_check"]], ["WH-A"])

    def test_stock_conflict_across_lots_blocks_both_legs_and_only_related_lots(self):
        for stored in (False, True):
            with self.subTest(reuse_saved_result=stored):
                case = self._with_transfer(stored=stored)
                doc = self.packet(case)
                other = dict(doc["lots"][0], lot_id="LO-12", row_id="LOT-2", locator="Dòng 2",
                             opening=0, counted=10, hold=0, pending_check=0, reserved=0, qa_status="cleared")
                independent = dict(other, lot_id="LO-13", row_id="LOT-3", locator="Dòng 3", opening=15, counted=15)
                doc["lots"].extend([other, independent])
                material = {k: other[k] for k in ("item_code", "spec", "lot_id", "unit")}
                doc["movements"].append(dict(**trade_shift._line("COPY", "PAPER"), **material, area="T08",
                                             ticket_id="LC-7-in", line_id="01", date="2026-07-24", quantity=10,
                                             event="receipt", confirmed_by="Thủ kho"))
                out = self.run_case(STOCK, case)
                self.assertEqual([r["book"] for r in out["data"]["lots"]], [None, None, None, 15])
                self.assertEqual([(r["lot_id"], r["available"]) for r in out["data"]["stock_check"]], [("LO-13", 15)])
                # A distinct ticket line is independent of the transfer.
                doc["movements"][0]["line_id"] = "02"
                restored = self.run_case(STOCK, case)
                self.assertEqual([r["book"] for r in restored["data"]["lots"]], [230, 90, 10, 15])

    def test_stock_replays_transfer_trace_and_rejects_changed_source_or_proof(self):
        for field in ("source", "result", "trace"):
            with self.subTest(field=field):
                case = self._with_transfer(stored=True)
                saved = case["assets"]["result-demo-transfer"]
                if field == "source":
                    # The contact is not in data.transfers but belongs to the reviewed input.
                    case["assets"]["demo-store-transfer"]["warehouse_contact"] = "Kho khác"
                elif field == "result":
                    saved["data"]["transfers"][0]["receipt"]["quantity"] = 11
                else:
                    saved["trace"]["inputs_sha256"] = "0" * 64
                out = self.run_case(STOCK, case)
                self.assertEqual(out["data"]["stock_check"], [])
                self.assertEqual(out["summary"]["held_rows"], 2)

    def test_stock_requires_count_reservation_and_matched_day(self):
        case = trade_shift.stock_handoff_case()
        lot = self.packet(case)["lots"][0]
        for name, value in (("counted", None), ("counted_on", "2026-07-23"), ("reservations_confirmed", False), ("hold", 225)):
            with self.subTest(name=name):
                before, lot[name] = lot[name], value
                self.assertEqual(self.run_case(STOCK, case)["data"]["stock_check"], [])
                lot[name] = before


if __name__ == "__main__":
    unittest.main()
