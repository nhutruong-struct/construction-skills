"""Adversarial row checks using the issued v0.26 occupation extracts, entirely in memory."""

from copy import deepcopy
from hashlib import sha256
import unittest

from examples.workbench import proof, qa_field, trial
from servers import reviews
from servers.storage import encode


def source(case, code):
    ref = next(r for r in qa_field._doc(case)["sources"] if r["source"] == code)
    return ref, case["assets"][ref["asset_id"]]


def seal(ref, value):
    ref["digest"] = sha256(encode(value)).hexdigest()


def successor(base, revised, code, reason):
    """Keep the superseded document at its original ID, register the replacement separately."""
    before, old = source(base, code)
    ref, current = source(revised, code)
    current.update(supersedes=dict(asset_id=before["asset_id"], revision=before["revision"],
                                   digest=before["digest"], reason=reason))
    ref["asset_id"] += "-next"
    revised["assets"][ref["asset_id"]] = current
    revised["assets"][before["asset_id"]] = old
    seal(ref, current)


class FieldEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.roles = list(qa_field.cases())
        cls.specs = proof.specifications()

    def case(self, role, stage="base"):
        return deepcopy(self.specs[self.roles[role - 1]][stage][0])

    def evaluate(self, case):
        role = qa_field._doc(case)["role_id"]
        return reviews.evaluate(trial.Samples(case["assets"]), self.specs[role]["tool"], case["args"])

    def test_published_cases_keep_independent_expectations(self):
        for role in self.roles:
            for stage in ("base", "invalid", "revised", "duplicate"):
                with self.subTest(role=role, stage=stage):
                    case, expected = self.specs[role][stage]
                    result = self.evaluate(case)
                    proof.verify(result, expected, role + "/" + stage)
                    self.assertFalse(result["data"]["source_checks"]["conflicts"])

    def test_e01_crew_report_conflict_and_unrelated_hours(self):
        case = self.case(1)
        self.assertEqual(self.evaluate(case)["summary"]["new_quantity_total"], 28)
        qa_field._doc(case)["work"][0]["reported"] = 132
        result = self.evaluate(case)
        self.assertIsNone(result["summary"]["new_quantity_total"])
        self.assertEqual(result["summary"]["known_person_hours"], 8)
        self.assertEqual(result["rows"][0]["state"], "CHO")
        issue, = result["data"]["source_checks"]["conflicts"]
        self.assertEqual((issue["row_id"], issue["table"], issue["issued_revision"]), ("WK-B4", "work", "R01"))
        self.assertEqual(issue["differences"], [dict(field="reported", issued=32, working=132)])
        self.assertIn("132", result["rows"][0]["detail"])
        self.assertIn("32", result["rows"][0]["detail"])

    def test_e01_same_table_mismatch_preserves_separate_item(self):
        case = self.case(1)
        data = qa_field._doc(case)
        work = data["work"][0]
        data["work"].append(dict(work, row_id="WK-B5", scope_ids=["B5"], reported=12, rework=1))
        qa_field._attach_rows(case)
        work["reported"] = 132
        result = self.evaluate(case)
        subtotal = result["data"]["by_unit"]["m2"]["new_quantity"]
        self.assertEqual(subtotal, dict(quantity=11, complete=False, counted=1, expected=2))
        self.assertIsNone(result["summary"]["new_quantity_total"])

    def test_e02_ticket_conflict_leaves_the_clock_and_another_ticket_intact(self):
        case = self.case(5, "revised")
        data = qa_field._doc(case)
        self.assertEqual(self.evaluate(case)["summary"]["trips"], 20)
        data["output"][0]["quantity"] = 118
        result = self.evaluate(case)
        summary = result["summary"]
        self.assertEqual([summary[k] for k in ("work_hours", "wait_hours", "maintenance_hours", "trips")],
                         [5, 2, 1, None])
        self.assertEqual(result["data"]["ticket_totals"], {"trip": 2})
        self.assertEqual(next(r for r in result["rows"] if r["subject"] == "CV-18")["state"], "CHO")
        self.assertEqual(next(r for r in result["rows"] if r["subject"] == "CV-20")["outcome"], "pass")

    def test_e03_count_without_a_recount_cannot_clear_prior_gap(self):
        case = self.case(9)
        self.assertEqual(self.evaluate(case)["summary"]["difference"], -1)
        qa_field._doc(case)["bundles"][0]["counted"] = 8
        result = self.evaluate(case)
        summary = result["summary"]
        self.assertEqual((summary["book"], summary["count"], summary["difference"]), (8, None, None))
        self.assertEqual((summary["held_rows"], summary["discrepancies"]), (1, 1))
        self.assertEqual((result["rows"][0]["issued_count"], result["rows"][0]["issued_difference"]), (7, -1))

    def test_e01_e02_e03_justified_new_revisions_keep_original_sources(self):
        for role, code, reason, metric, value in (
                (1, "CREW", "Đối chiếu bổ sung 4 m²", "new_quantity_total", 32),
                (5, "TICKET", "Thêm CV-20", "trips", 20),
                (9, "BUNDLE", "Đếm lại BO-11", "difference", 0)):
            with self.subTest(role=role):
                case = self.case(role, "revised")
                successor(self.case(role), case, code, reason)
                snapshot = encode(case)
                result = self.evaluate(case)
                self.assertEqual(result["summary"][metric], value)
                history, = result["data"]["source_checks"]["history"]
                self.assertEqual((history["revision"], history["current_revision"], history["reason"]),
                                 ("R01", "R02", reason))
                hashes = {r["id"]: r["sha256"] for r in result["trace"]["sources"]}
                self.assertEqual(hashes[history["asset_id"]], history["digest"])
                self.assertIn(history["current_id"], hashes)
                self.assertEqual(encode(case), snapshot)

    def test_no_overwrite_or_missing_reason_in_recount(self):
        for field, replacement in (("asset_id", "demo-rebar-shift-bundle-next"), ("revision", "R02"),
                                   ("reason", " "), ("digest", "1" * 64)):
            with self.subTest(field=field):
                case = self.case(9, "revised")
                successor(self.case(9), case, "BUNDLE", "Đếm lại")
                ref, current = source(case, "BUNDLE")
                current["supersedes"][field] = replacement
                seal(ref, current)
                result = self.evaluate(case)
                self.assertIsNone(result["summary"]["difference"])
                self.assertEqual(result["data"]["source_checks"]["history"], [])
                self.assertEqual(result["summary"]["held_rows"], 1)

    def measurements(self, required):
        case = self.case(3)
        data = qa_field._doc(case)
        if required:
            data["cases"][0].update(required_measurement=True, measurement_unit="MPa")
        template = next(item for item in data["evidence"] if item["row_id"] == "T01-material")
        data["evidence"].append(dict(template, kind="measurement", material_lot="LOT-9", document_id="TN-9",
                                     locator="T01/9", row_id="TEST-9", measurement=dict(value=28, unit="MPa"), result="fail"))
        qa_field._attach_rows(case)
        return case

    def test_e04_unrelated_failed_measurement_is_excluded_and_explained(self):
        case = self.measurements(required=False)
        result = self.evaluate(case)
        self.assertEqual(result["summary"]["excluded_evidence"], 1)
        first, second, third = result["data"]["cases"]
        self.assertEqual((first["state"], second["state"], third["state"]), ("DA_DOI_CHIEU", "CHO", "CHO"))
        issue, = first["excluded_sources"]
        self.assertEqual(issue["row_id"], "TEST-9")
        for lot in ("LOT-1", "LOT-9"):
            self.assertIn(lot, issue["reason"])
        self.assertEqual(next(r for r in result["rows"] if r["subject"] == "TEST-9")["outcome"], "warning")
        self.assertEqual(result["summary"]["historical_rounds"], 1)

    def test_e04_required_measurement_is_satisfied_only_by_correct_lot_and_unit(self):
        base = self.measurements(required=True)
        self.assertEqual(self.evaluate(base)["summary"]["reviewed_cases"], 0)
        for unit, state in (("kPa", "CHO"), ("MPa", "DA_DOI_CHIEU")):
            revised = deepcopy(base)
            evidence = qa_field._doc(revised)["evidence"]
            evidence.append(dict(evidence[-1], material_lot="LOT-1", row_id="TEST-1", document_id="TN-1",
                                 locator="T01/1", measurement=dict(value=29.8, unit=unit), result="pass"))
            qa_field._reissue(revised, "MATERIAL", "R02")
            qa_field._attach_rows(revised)
            successor(base, revised, "MATERIAL", "Bổ sung TN-1 của LOT-1")
            result = self.evaluate(revised)
            self.assertEqual(result["data"]["cases"][0]["state"], state)
            self.assertEqual(result["summary"]["pending"], 2 if unit == "MPa" else 3)

    def test_same_hash_contract_still_requires_correct_row_table_scope_revision_and_unit(self):
        for kind, field, value in (
                ("header", "project", "P-2"), ("header", "document", "OTHER"), ("header", "scope", "T05"),
                ("header", "work_day", "2027-01-01"), ("header", "revision", "R00"), ("header", "shift", "S2"),
                ("line", "table", "labor"), ("record", "unit", "m"), ("record", "revision", "R00"),
                ("record", "source", "CLOCK"), ("record", "row_id", "WK-X"), ("record", "includes_rework", 1)):
            with self.subTest(kind=kind, field=field):
                case = self.case(1)
                qa_field._doc(case)["project"] = "P-1"
                ref, packet = source(case, "CREW")
                packet["project"] = "P-1"
                line = packet["rows"][0]
                {"header": packet, "line": line, "record": line["record"]}[kind][field] = value
                seal(ref, packet)
                result = self.evaluate(case)
                self.assertIsNone(result["summary"]["new_quantity_total"])
                self.assertEqual(result["summary"]["known_person_hours"], 8)
                self.assertEqual(len(result["data"]["source_checks"]["conflicts"]), 1)

    def test_equal_units_and_exact_repeated_source_are_idempotent_but_conflicts_are_held(self):
        case = self.case(1)
        ref, packet = source(case, "CREW")
        qa_field._doc(case)["project"] = packet["project"] = "P-1"
        packet["rows"][0]["record"].update(unit="m²", reported=32.0)
        packet["rows"].append(deepcopy(packet["rows"][0]))
        seal(ref, packet)
        result = self.evaluate(case)
        self.assertEqual(result["summary"]["new_quantity_total"], 28)
        self.assertTrue(result["data"]["source_checks"]["sources"][0]["project_checked"])
        packet["rows"][1]["record"]["reported"] = 33
        seal(ref, packet)
        self.assertIsNone(self.evaluate(case)["summary"]["new_quantity_total"])

    def test_ambiguous_manifest_does_not_choose_the_first_revision(self):
        case = self.case(1)
        data = qa_field._doc(case)
        data["sources"].append(deepcopy(data["sources"][0]))
        self.assertEqual(self.evaluate(case)["summary"]["new_quantity_total"], 28)
        data["sources"][-1]["revision"] = "R03"
        self.assertIsNone(self.evaluate(case)["summary"]["new_quantity_total"])

    def test_reimports_before_original_do_not_change_totals_or_validate_a_renamed_ticket(self):
        case = self.case(5, "duplicate")
        tickets = qa_field._doc(case)["output"]
        tickets.insert(0, tickets.pop())
        result = self.evaluate(case)
        self.assertEqual((result["summary"]["trips"], result["summary"]["duplicate_tickets"]), (20, 1))
        self.assertEqual(result["data"]["source_checks"]["conflicts"], [])
        tickets.pop()
        result = self.evaluate(case)
        self.assertIsNone(result["summary"]["trips"])
        self.assertEqual(result["data"]["source_checks"]["conflicts"][0]["error"], "missing_row")

    def test_legacy_sources_expose_limits_and_support_strict_row_check(self):
        for level in ("embedded", "metadata", "file"):
            with self.subTest(level=level):
                case = self.case(1)
                ref, packet = source(case, "CREW")
                if level == "embedded":
                    ref.update(asset_id=None, digest=None)
                else:
                    packet.pop("rows")
                    if level == "file":
                        packet.clear()
                    seal(ref, packet)
                result = self.evaluate(case)
                self.assertEqual(result["summary"]["new_quantity_total"], 28)
                self.assertEqual(result["data"]["source_checks"]["sources"][0]["level"], level)
                ref["require_rows"] = True
                self.assertIsNone(self.evaluate(case)["summary"]["new_quantity_total"])


if __name__ == "__main__":
    unittest.main()
