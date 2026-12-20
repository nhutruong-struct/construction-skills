"""Verify changed documents propagate across roles. Deliberately corrupt individual handoffs too."""
from copy import deepcopy
import json
import unittest

from examples.workbench import links_business
from examples.workbench.trial import Samples
from servers import commercial_review, controls_management, operations_review, reviews, site_design, trade_shift_review


WORKERS = {name: worker
           for worker in (commercial_review, controls_management, operations_review, site_design, trade_shift_review)
           for name in worker.contracts()}


def _review(name, case):
    ctx = reviews.Sources(Samples(case["assets"]))
    result = WORKERS[name].review(name, case["args"], ctx)
    return dict(result, trace=ctx.trace(name, case["args"]))


def _alter(tool, edit):
    return _alter_assets(tool, lambda case: edit(case["assets"][case["args"]["source_id"]]))


def _alter_assets(tool, edit):
    def review(name, case):
        if name == tool:
            case = deepcopy(case)
            edit(case)
        return _review(name, case)
    return review


class BusinessHandoffs(unittest.TestCase):
    def test_full_run_and_declared_steps(self):
        calls = []

        def review(name, case):
            doc = _review(name, case)
            self.assertTrue(doc["trace"]["sources"])
            calls.append(name)
            return doc

        links = links_business.run(review)
        self.assertEqual([row["id"] for row in links], [1, 2, 6])
        self.assertEqual(links, json.loads(json.dumps(links, allow_nan=False)))
        self.assertEqual(len(calls), 30)
        self.assertEqual(calls, [step["tool"] for route in links for _ in range(2) for step in route["steps"]])
        for route in links:
            self.assertEqual(route["before"].keys(), route["after"].keys())
            self.assertNotEqual(route["before"], route["after"])
            self.assertTrue(all(step["role"].startswith("vn-") and step["key"] for step in route["steps"]))
        self.assertEqual(links[0]["after"]["paid_vnd"], 200000000)
        self.assertEqual(links[0]["after"]["proposal_vnd"], 413000000)
        self.assertEqual(links[0]["after"]["forecast_vnd"], 10498000000)
        self.assertEqual(links[1]["after"]["required_m"], 85)
        self.assertEqual(links[1]["after"]["available_m"], 168)
        self.assertEqual(links[2]["after"]["difference_m2"], 0)
        self.assertEqual(links[2]["after"]["open_revisions"], 2)

    def test_wrong_qa_record_or_wrong_unit_stops_before_qs(self):
        for key in ("record", "measurement", "supervisor"):
            def edit(doc):
                record = next(r for r in doc["evidence"] if r["kind"] == "record")
                if key == "record":
                    record["document_id"] = "BB-99"
                elif key == "measurement":
                    record["measurement"]["unit"] = "m2"
                else:
                    doc["evidence"] = [r for r in doc["evidence"] if r["kind"] != "supervisor_confirm"]

            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "LINK_(UNCONFIRMED|MEASUREMENT)"):
                links_business._production(_alter("site_evidence_review", edit), False)

    def test_mismatched_certificate_and_missing_payment_receipt(self):
        wrong_total = _alter("contract_period_review", lambda d: d["current"].update(certified_vnd=2400000000))
        with self.assertRaisesRegex(ValueError, "LINK_CERTIFICATE"):
            links_business._production(wrong_total, True)
        missing = _alter("contract_period_review", lambda d: d.update(receipts=[]))
        with self.assertRaisesRegex(ValueError, "LINK_EXPECTED_ONE"):
            links_business._production(missing, False)
        wrong_payment = _alter("contract_period_review", lambda d: d["receipts"][0].update(amount_vnd=415000000))
        with self.assertRaisesRegex(ValueError, "LINK_PAYMENT"):
            links_business._production(wrong_payment, False)

    def test_changed_advance_source_is_detected_by_pm(self):
        altered = _alter("project_forecast_review", lambda d: d.update(advance_id="missing-ledger"))
        # Missing cross-references must fail before reporting the planned total.
        with self.assertRaisesRegex(ValueError, "LINK_PM_COST"):
            links_business._production(altered, True)

    def test_qs_must_match_both_records_even_if_total_is_unchanged(self):
        for tool, code in (("qs_period_review", "LINK_QS_RECORDS"), ("contract_period_review", "LINK_CERTIFICATE")):
            def edit(raw):
                records = raw.get("qs", raw)["records"]
                records[0]["quantity"] += 1
                records[1]["quantity"] -= 1

            with self.subTest(tool=tool), self.assertRaisesRegex(ValueError, code):
                links_business._production(_alter(tool, edit), True)

    def test_separate_contract_payment_is_read_twice_and_kept_out_of_advance(self):
        reads = []

        def inspect(name, case):
            doc = _review(name, case)
            if name in ("site_advance_review", "project_forecast_review"):
                key = case["assets"]["demo-advance"]["contract_payment_id"]
                self.assertEqual(case["assets"][key]["ref"], "PC-05")
                reads.append(next(s for s in doc["trace"]["sources"] if s["id"] == key))
                if name == "site_advance_review":
                    payment = next(r for r in doc["rows"] if r["rule"] == "contract_payment")
                    self.assertEqual((payment["ref"], payment["receipt_ref"], payment["paid_vnd"]),
                                     ("PC-05", "PT-05", 200000000))
                    self.assertEqual(doc["summary"]["balance_vnd"], 5000000)
            return doc

        self.assertEqual(links_business._production(inspect, True)["paid_vnd"], 200000000)
        self.assertEqual(len(reads), 2)
        self.assertEqual(*reads)

    def test_payment_cannot_be_replaced_by_proposal_or_unrelated_voucher(self):
        missing = _alter_assets("site_advance_review", lambda case: case["assets"].pop("link1-payment-pc-05"))
        with self.assertRaisesRegex(ValueError, "LINK_PAYMENT"):
            links_business._production(missing, True)
        for change in (dict(ref="PC-99"), dict(receipt_ref="PT-99"), dict(receipt_revision="R01"),
                       dict(confirmed=False), dict(date="2026-07-23"), dict(contract="HD-16"),
                       dict(amount_vnd=415000000), dict(currency="USD")):
            def edit(case):
                key = case["assets"]["demo-advance"]["contract_payment_id"]
                case["assets"][key].update(change)

            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "LINK_PAYMENT"):
                links_business._production(_alter_assets("site_advance_review", edit), False)

    def test_pm_cannot_substitute_same_value_receipt_or_payment(self):
        for key in ("demo-contract", "link1-payment-pc-05"):
            def edit(case):
                doc = case["assets"][key]
                if key == "demo-contract":
                    doc["receipts"][0]["ref"] = "PT-99"
                else:
                    doc["ref"] = "PC-99"

            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "LINK_PM_COST"):
                links_business._production(_alter_assets("project_forecast_review", edit), True)

    def test_stale_receivable_holds_accounts_handoff(self):
        altered = _alter("site_advance_review", lambda d: d["receivable"].update(date="2026-06-01"))
        with self.assertRaisesRegex(ValueError, "LINK_ADVANCE_CLOSING"):
            links_business._production(altered, False)

    def test_held_wrong_spec_and_late_deliveries(self):
        wrong = _alter("procurement_delivery_review", lambda d: d["deliveries"][0].update(spec="SCH80"))
        with self.assertRaisesRegex(ValueError, "LINK_PROCUREMENT"):
            links_business._supply(wrong, False)
        held = _alter("procurement_delivery_review", lambda d: d["deliveries"][0].update(on_hold=True))
        self.assertEqual(links_business._supply(held, False)["required_m"], 85)
        changed = _alter("procurement_delivery_review", lambda d: d["stock"][0].update(available=220))
        with self.assertRaisesRegex(ValueError, "LINK_PROCUREMENT"):
            links_business._supply(changed, False)

    def test_wrong_lot_and_wrong_crew_evidence(self):
        wrong = _alter("stock_movement_review", lambda d: d["movements"][1].update(lot_id="OTHER"))
        with self.assertRaisesRegex(ValueError, "LINK_STOCK_COUNT"):
            links_business._supply(wrong, False)
        wrong = _alter("stock_movement_review", lambda d: d["movements"][0].update(ticket_id="PN-OTHER"))
        with self.assertRaisesRegex(ValueError, "LINK_STOCK_RECEIPT"):
            links_business._supply(wrong, False)

        def swap_ticket(doc):
            row = next(r for r in doc["evidence"] if r["kind"] == "material")
            row.update(document_id="PX-99")

        with self.assertRaisesRegex(ValueError, "LINK_EXPECTED_ONE"):
            links_business._supply(_alter("site_evidence_review", swap_ticket), True)

    def test_permit_wrong_revision_and_open_boundary(self):
        wrong = _alter("permit_dossier_review", lambda d: d["requests"][0].update(issue_revision="R02"))
        with self.assertRaisesRegex(ValueError, "LINK_EXPECTED_ONE"):
            links_business._permit(wrong, True)

        def unclosed(name, case):
            if name == "design_room_reconcile":
                case["assets"][case["args"]["plans_id"]]["rows"][-1]["closed"] = False
            return _review(name, case)

        with self.assertRaisesRegex(ValueError, "LINK_ARCHITECTURE"):
            links_business._permit(unclosed, False)

    def test_stale_response_cannot_resolve_new_issue(self):
        def change_source(doc):
            doc["responses"][0].update(issue_revision="R04")

        with self.assertRaisesRegex(ValueError, "LINK_EXPECTED_ONE"):
            links_business._permit(_alter("rfi_revision_review", change_source), True)

    def test_same_delta_from_different_area_or_application_is_not_the_same_rfi(self):
        for tool, code in (("rfi_revision_review", "LINK_RFI_SOURCE"), ("project_forecast_review", "LINK_PERMIT_PM")):
            def change_source(case):
                raw = case["assets"][case["args"]["source_id"]]
                if tool == "project_forecast_review":
                    raw = case["assets"][raw["rfi_id"]]
                item = raw["issues"][-1]
                item.update(value=item["value"] + 100, baseline=item["baseline"] + 100, basis_ref="DON-OTHER")

            with self.subTest(tool=tool), self.assertRaisesRegex(ValueError, code):
                links_business._permit(_alter_assets(tool, change_source), True)
