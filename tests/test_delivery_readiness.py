"""Five-source worker only. The coordinator binds the optional schema branch in the Hub."""
import csv
from copy import deepcopy
from io import BytesIO, StringIO
from importlib.util import find_spec
import unittest

from examples.workbench.delivery import cases, delivery_case, ifc_case
from servers import delivery_readiness as delivery, tables
from servers.catalog import Schema
from servers.review_export import draft_csv, draft_workbook
from servers.reviews import Sources
from servers.storage import encode
from tests.test_site_design import MemoryProject


def _file(rows, fmt):
    if fmt == "xlsx":
        from openpyxl import Workbook
        book = Workbook()
        book.active.append(list(rows[0]))
        for row in rows:
            book.active.append(list(row.values()))
        buffer = BytesIO()
        book.save(buffer)
        book.close()
        return buffer.getvalue()
    text = StringIO()
    out = csv.DictWriter(text, fieldnames=list(rows[0]))
    out.writeheader()
    out.writerows(rows)
    return text.getvalue().encode("utf-8-sig")


class Readiness(unittest.TestCase):
    def project(self, job, fmt=None):
        ctx = MemoryProject()
        self.addCleanup(ctx.connection.close)
        for name, value in job["assets"].items():
            if fmt and name in ("dl-manifest", "dl-matrix"):
                ctx.put(fmt, _file(value["rows"], fmt), name)
            else:
                ctx.put("json", value, name)
        return ctx

    def run_case(self, job, fmt=None):
        ctx = Sources(self.project(job, fmt))
        doc = delivery.review(delivery.NAME, job["args"], ctx)
        doc["trace"] = ctx.trace(delivery.NAME, job["args"])
        encode(doc)
        return doc

    def test_contract_and_workbook(self):
        name = delivery.NAME
        kind, _, schema = delivery.contracts()[name]
        self.assertEqual(kind, "coordination")
        self.assertFalse(schema["additionalProperties"])
        job = cases()[name]
        self.assertEqual(len(schema["required"]), 5)
        Schema(schema).validate(job["args"])
        result = self.run_case(job)
        self.assertTrue(job["expect"].items() <= result["summary"].items())
        self.assertEqual(len(result["trace"]["sources"]), 5)
        self.assertIn(b"received_file", draft_csv(result["rows"]))
        book = draft_workbook(result)
        if find_spec("openpyxl"):
            self.assertTrue(book.startswith(b"PK"))
        else:
            self.assertIsNone(book)
        self.assertFalse(result["data"]["released"])

    def test_three_master_packages_two_team_packages(self):
        doc = self.run_case(delivery_case())
        self.assertEqual([r["subject"] for r in doc["rows"]], ["P01", "P02", "P03"])
        missing = doc["rows"][-1]
        self.assertEqual((missing["discipline"], missing["unassigned"]), ("MEP", True))
        self.assertIn("người duyệt", missing["detail"])
        self.assertIn("PM", missing["recipient"])
        self.assertIsNone(missing["received_file"])

    def test_ifc_format_and_review_revision(self):
        job = ifc_case()
        doc = self.run_case(job)
        self.assertTrue(job["expect"].items() <= doc["summary"].items())
        self.assertEqual(doc["data"]["pending_packages"], ["P04", "P05"])
        self.assertEqual((doc["rows"][3]["expected_format"], doc["rows"][3]["received_format"]), ("IFC4", "RVT"))
        self.assertEqual((doc["rows"][4]["received_revision"], doc["rows"][4]["checked_revision"]), ("R2", "R1"))

    def test_legacy_tables_and_bep_readback(self):
        for fmt in ("csv", "xlsx"):
            if fmt == "xlsx" and not (find_spec("openpyxl") and find_spec("defusedxml")):
                continue
            job = ifc_case()
            job["assets"]["dl-manifest"]["rows"][0]["state"] = "Wrong"
            job["assets"]["dl-manifest"]["rows"][1]["owner"] = ""
            legacy_args = {k: job["args"][k] for k in ("manifest_id", "bep_id", "matrix_id")}
            old = tables.run(delivery.NAME, legacy_args, self.project(job, fmt))
            self.assertEqual(set(old), {"violations", "unassigned", "report_id"})
            result = self.run_case(job, fmt)
            for k in ("violations", "unassigned"):
                self.assertEqual(old[k], result["summary"]["bep_" + k])
            self.assertEqual(result["summary"]["ready"], 1)
            self.assertEqual(self.run_case(job)["summary"], result["summary"])

    def test_no_plan_or_unlinked_package(self):
        job = delivery_case()
        job["assets"]["dl-expected"]["packages"].clear()
        doc = self.run_case(job)
        self.assertEqual(doc["summary"]["ready"], 0)
        self.assertTrue(any(r["rule"] == "delivery_empty" for r in doc["rows"]))
        job = delivery_case()
        manifest = job["assets"]["dl-manifest"]["rows"]
        manifest.append(dict(manifest[0], filename="DEMO-ARC-extra.ifc"))
        doc = self.run_case(job)
        self.assertEqual(doc["summary"]["extra"], 1)
        self.assertEqual(doc["rows"][-1]["rule"], "delivery_unlinked")

    def test_wrong_scope_and_revision_are_hard_failures(self):
        for field in ("scope", "milestone", "as_of", "plan_revision", "expected_id", "manifest_id"):
            job = delivery_case()
            job["assets"]["dl-evidence"][field] = "other"
            with self.assertRaisesRegex(ValueError, "SCOPE_OR_REVISION"):
                self.run_case(job)

    def test_bad_units_missing_witness_or_changed_plan(self):
        for source, field, patch in [
            ("dl-evidence", "checks", dict(unit="m")), ("dl-evidence", "checks", dict(record_id="")),
            ("dl-evidence", "checks", dict(outcome="unknown")), ("dl-evidence", "checks", dict(locator="")),
            ("dl-evidence", "received", dict(unit="m")), ("dl-evidence", "checks", dict(checked_on="2026-07-20")),
            ("dl-evidence", "received", dict(received_on="2026-07-25")),
            ("dl-expected", "team_plan", dict(confirmed=False)), ("dl-expected", "team_plan", dict(revision="R1")),
            ("dl-expected", "team_plan", dict(due="2026-07-21")),
            ("dl-expected", "team_plan", dict(approver="")), ("dl-expected", "packages", dict(reviewer="")),
        ]:
            job = delivery_case()
            job["assets"][source][field][0].update(patch)
            doc = self.run_case(job)
            self.assertEqual(doc["data"]["pending_packages"], ["P01", "P03"], (source, field, patch))

    def test_late_and_deadline_boundary(self):
        for due, late in (("2026-07-22", 0), ("2026-07-21", 1)):
            job = delivery_case()
            for field in ("packages", "team_plan"):
                job["assets"]["dl-expected"][field][0]["due"] = due
            doc = self.run_case(job)
            self.assertEqual(doc["summary"]["late"], late)
            self.assertEqual(doc["summary"]["ready"], 2 - late)

    def test_duplicated_identity_blocks_only_affected_package(self):
        for asset, field in [("dl-expected", "packages"), ("dl-expected", "team_plan"),
                             ("dl-evidence", "checks"), ("dl-evidence", "received"),
                             ("dl-manifest", "rows"), ("dl-matrix", "rows")]:
            job = delivery_case()
            records = job["assets"][asset][field]
            records.append(deepcopy(records[0]))
            doc = self.run_case(job)
            self.assertEqual(doc["summary"]["ready"], 1, (asset, field))
            self.assertNotIn("P02", doc["data"]["pending_packages"])

    def test_duplicate_review_reference_or_filename(self):
        for field, key in (("checks", "record_id"), ("received", "filename")):
            job = delivery_case()
            records = job["assets"]["dl-evidence"][field]
            records[1][key] = records[0][key]
            self.assertEqual(self.run_case(job)["summary"]["ready"], 0)

    def test_independent_rows_of_one_review_record(self):
        job = delivery_case()
        records = job["assets"]["dl-evidence"]["checks"]
        records[1].update(record_id=records[0]["record_id"], locator="Dòng 2")
        self.assertEqual(self.run_case(job)["summary"]["ready"], 2)

    def test_missing_manifest_or_absent_evidence(self):
        for asset, field in [("dl-manifest", "rows"), ("dl-evidence", "received"), ("dl-evidence", "checks")]:
            job = delivery_case()
            job["assets"][asset][field].clear()
            result = self.run_case(job)
            self.assertEqual((result["summary"]["ready"], result["summary"]["pending"]), (0, 3))

    def test_linked_requirement_change_affects_only_mep_asset(self):
        job = delivery_case(linked=True)
        result = self.run_case(job)
        self.assertEqual(result["summary"]["ready"], 3)
        self.assertTrue(result["data"]["asset_requirements"][0]["ready"])
        job["assets"]["demo-eir"]["requirements"][3]["target_revision"] = "R03"
        result = self.run_case(job)
        self.assertEqual(result["data"]["pending_packages"], ["P03"])
        impact = result["data"]["asset_requirements"][0]
        self.assertEqual(impact["current_requirement"], "R03")
        self.assertEqual((impact["asset_id"], impact["requirement_id"], impact["ready"]),
                         ("AS-001", "EIR-04", False))

    def test_team_asset_requirement_must_match_master(self):
        for key, value in (("target_revision", "R03"), ("asset_id", "AS-002"),
                           ("requirements_revision", "E01"), ("requirement_id", "EIR-05"),
                           ("criterion", "Khác"), ("target_revision", None)):
            with self.subTest(key=key, value=value):
                job = delivery_case(linked=True)
                team = job["assets"]["dl-expected"]["team_plan"][2]
                if value is None:
                    del team[key]
                else:
                    team[key] = value
                result = self.run_case(job)
                self.assertEqual(result["summary"]["ready"], 2)
                self.assertEqual(result["data"]["pending_packages"], ["P03"])
                self.assertFalse(result["data"]["asset_requirements"][0]["ready"])

    def test_orphan_asset_in_team_or_evidence_cannot_be_ignored(self):
        for packet, table in (("dl-expected", "team_plan"), ("dl-evidence", "checks")):
            job = delivery_case(linked=True)
            job["assets"][packet][table][0]["asset_id"] = "AS-OTHER"
            self.assertEqual(self.run_case(job)["data"]["pending_packages"], ["P01"])
