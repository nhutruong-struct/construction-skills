"""End-point checks for the v0.35 dossier. Application dispatch is always offline."""
from base64 import b64decode
from copy import deepcopy
import csv
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from examples.workbench import assurance as audit
from servers.catalog import ROOT
from servers.storage import encode


class Assurance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = json.loads(audit.proof.PUBLIC.read_bytes())
        cls.new = json.loads(audit.assignments.PUBLIC.read_bytes())
        cls.links = audit.changes()
        cls.report = audit.summarize(cls.old, cls.new, cls.links)
        cls.labels = cls.report["labels"]

    def test_frozen_data_site_and_totals(self):
        self.assertEqual(encode(self.report) + b"\n", audit.PUBLIC.read_bytes())
        self.assertEqual(self.report["counts"], dict(roles=36, original=216, additional=144, cases=360,
                         queries=108, guards=324, paths=6, calls=76, variations=6,
                         changed=23, unchanged=30, awaiting_field=36))
        site = (ROOT / "index.html").read_text("utf8")
        web = json.loads(site.split('id="catalog">', 1)[1].split("</script>", 1)[0])["assurance"]
        self.assertEqual(web, audit.public())
        self.assertEqual(web["report"], json.loads(audit.PUBLIC.read_bytes()))
        self.assertEqual(b64decode(web["workbook"], validate=True), audit.BOOK.read_bytes())
        self.assertTrue(self.report["synthetic"])
        self.assertFalse(self.report["issued"])

    def test_every_prompt_is_separate_from_the_ten_occupational_checks(self):
        for code, job in self.report["roles"].items():
            questions = [q for q in self.report["queries"] if q["code"] == code]
            self.assertEqual([q["group"] for q in questions], ["original", "alternate", "extra"])
            self.assertEqual([q["tool"] for q in questions], [job["base"], job["base"], job["extra"]])
            self.assertEqual((job["original"], job["additional"]), (6, 4))
            self.assertEqual(job["profile"], "review-" + code.lower() + "-v1")
            self.assertEqual(job["field_status"], "awaiting_evidence")
            for q in questions:
                self.assertEqual(q["guards"], ["needs_input", "unavailable", "needs_input"])

    def test_independent_before_after_and_fixed_values(self):
        samples = {
            "L01": ("M01_accepted_m2", [32, 33], "accepted_m2", 72),
            "L02": ("B5_shortage_with_receipts_m", [43, 70], "D2_available_at_24jul_m", 27),
            "L03": ("P7_E2_dz_mm", [1, 11], "BH02_E2_water_m", 99),
            "L04": ("B5_required_hours", [16, 12], "B6_S2_hours", 2),
            "L05": ("reopened_packages", [0, 2], "july_on_time_pct", 81.82),
            "L06": ("pending_rounds", [2, 1], "drawing_m2", 4820),
        }
        for key, (name, expected, stable, value) in samples.items():
            self.assertEqual(self.links[key]["changed"][name], expected)
            self.assertEqual(self.links[key]["unchanged"][stable], value)

    def test_partial_or_tampered_links_do_not_pass_on_the_counts_alone(self):
        for change in ({"sender": "R11"}, {"recipient": "R31"}, {"checks": {"recipient": False}},
                       {"changed": {"M01_accepted_m2": [32, 32]}}, {"unchanged": {}}, {"sources": []}):
            link = dict(self.links["L01"], **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit.validate_links(self.old, dict(self.links, L01=link), self.labels)
        bad = deepcopy(self.old)
        bad["calls"][0]["tool"] = "unrelated"
        with self.assertRaisesRegex(ValueError, "UNVERIFIED_BASE_LINK"):
            audit.validate_links(bad, self.links, self.labels)

    def test_forged_approval_and_missing_digests_stop_publication(self):
        job = audit.practice.jobs()["R18"]
        base = self.old["roles"][job.role_id]
        for update in ({"approved": True}, {"versions": 1}, {"isolated": False}, {"recipient_versions": 2}):
            data = deepcopy(self.new["assignments"]["R18"])
            data["checks"][-1]["outcome"].update(update)
            with self.assertRaisesRegex(ValueError, "UNVERIFIED_RETURN"):
                audit.validate_role(job, base, data)
        data = deepcopy(self.new["assignments"]["R18"])
        data["checks"][0]["result_sha256"] = ""
        with self.assertRaisesRegex(ValueError, "BAD_DIGEST"):
            audit.validate_role(job, base, data)

    def test_source_files_and_waiting_list_are_not_editable_web_inputs(self):
        for data in (dict(self.report, issued=True), dict(self.report, synthetic=False), deepcopy(self.report)):
            if data["synthetic"] and not data["issued"]:
                data["roles"]["R18"]["field_status"] = "approved"
            with patch.object(audit, "PUBLIC") as file:
                file.read_bytes.return_value = encode(data)
                with self.assertRaisesRegex(ValueError, "PRIVATE_RECORD"):
                    audit.public()

    def test_plain_csv_dossier_without_excel_and_no_overwrite(self):
        with TemporaryDirectory() as tmp, patch.dict("sys.modules", {"openpyxl": None}):
            root = Path(tmp) / "output"
            tables = audit.tables(self.report)
            audit.replay.publish(root, self.report, tables)
            self.assertEqual(len(list(root.glob("*.csv"))), 6)
            self.assertFalse((root / "review.xlsx").exists())
            with (root / "field.csv").open(encoding="utf-8-sig", newline="") as stream:
                private = list(csv.DictReader(stream))
            self.assertEqual(len(private), 36)
            for row in private:
                self.assertEqual(row["Trạng thái"], "Chờ kiểm trực tiếp")
                self.assertEqual(row["Phạm vi kiểm riêng tại đơn vị"], self.report["roles"][row["Mã"]]["field"])
                self.assertTrue(all(v == "" for v in list(row.values())[4:]))
            with self.assertRaises(FileExistsError):
                audit.replay.publish(root, self.report, tables)

    def test_public_workbook_matches_every_cell_and_has_no_external_links(self):
        try:
            from openpyxl import load_workbook
        except ImportError:
            self.skipTest("Excel is optional")
        book = load_workbook(BytesIO(audit.BOOK.read_bytes()))
        try:
            tabs = audit.tables(self.report)
            self.assertEqual(book.sheetnames, [item[0] for item in tabs.values()])
            self.assertEqual([s.max_row - 4 for s in book], [36, 108, 12, 53, 32, 36])
            for sheet, (name, _, records) in zip(book, tabs.values(), strict=True):
                self.assertEqual(sheet.title, name)
                self.assertEqual(sheet.freeze_panes, "B5")
                self.assertTrue(sheet.auto_filter.ref)
                self.assertEqual([c.value for c in sheet[4]], list(records[0]))
                for cells, row in zip(sheet.iter_rows(min_row=5), records, strict=True):
                    self.assertEqual([c.value for c in cells], [None if v == "" else v for v in row.values()])
                    self.assertFalse(any(c.hyperlink or c.data_type == "f" for c in cells))
        finally:
            book.close()


if __name__ == "__main__":
    unittest.main()
