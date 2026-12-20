"""Reopen and reconcile the checked public COBie review workbook."""
from copy import deepcopy
from hashlib import sha256
from importlib.util import find_spec
from io import BytesIO
import json
import unittest
from unittest.mock import patch
from zipfile import ZIP_STORED, ZipFile

from examples.handover.workbook import WORKBOOK, build, verify
from servers.handover_review import COLUMNS, evaluate


@unittest.skipUnless(find_spec("openpyxl"), "Requires the Excel extra")
class HandoverBook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from openpyxl import load_workbook

        cls.model = json.loads(WORKBOOK.with_name("model.json").read_bytes())
        cls.requirements = json.loads(WORKBOOK.with_name("requirements.json").read_bytes())
        cls.review = evaluate(cls.model, cls.requirements, "cobie", project="demo-vn")
        cls.raw = WORKBOOK.read_bytes()
        cls.book = load_workbook(BytesIO(cls.raw), data_only=False)
        cls.addClassCleanup(cls.book.close)

    def test_rebuild_matches_snapshot_and_leaves_the_review_intact(self):
        original = deepcopy(self.review)
        reordered = dict(reversed(tuple(self.review.items())))
        with patch("openpyxl.worksheet._writer.create_temporary_file", side_effect=AssertionError):
            first = build(self.review)
            self.assertEqual(first, build(reordered))
        self.assertEqual(self.review, original)
        verify(self.raw)

    def test_only_builds_the_checked_cobie_sample(self):
        changed = deepcopy(self.model)
        changed["tables"]["Component"][0]["warranty_until"] = "2026-05-01"
        expired = evaluate(changed, self.requirements, "cobie", project="demo-vn")
        self.assertTrue(expired["complete"])
        self.assertEqual(len(expired["warnings"]), 1)
        for review in (expired, dict(self.review, complete=False),
                       evaluate(self.model, self.requirements, "fm", project="demo-vn")):
            with self.assertRaisesRegex(ValueError, "EXPECTED_CHECKED_PUBLIC_HANDOVER_REVIEW"):
                build(review)

    def test_all_rows_and_columns_match_the_source_in_order(self):
        self.assertEqual(self.book.sheetnames, ["Summary", *COLUMNS])
        self.assertEqual(self.book.active.title, "Summary")
        for name, columns in COLUMNS.items():
            with self.subTest(table=name):
                sheet = self.book[name]
                self.assertEqual(tuple(cell.value for cell in sheet[4]), columns)
                rows = self.model["tables"][name]
                self.assertEqual(sheet.max_row, 4 + len(rows))
                self.assertEqual(sheet.max_column, len(columns))
                for cells, row in zip(sheet.iter_rows(min_row=5), rows, strict=True):
                    for cell, key in zip(cells, columns, strict=True):
                        value = row[key]
                        if key == "component_names":
                            self.assertEqual(cell.value.split(", "), value)
                            value = ", ".join(value)
                        self.assertEqual(cell.value, value)
                        self.assertIs(type(cell.value), type(value))
                        if type(value) is str:
                            self.assertEqual((cell.data_type, cell.number_format), ("s", "@"))
                        else:
                            self.assertEqual((cell.data_type, cell.number_format), ("b", "General"))
        self.assertEqual(self.book["System"]["B6"].value, "P-01, P-02")
        self.assertIn("dấu phẩy và một khoảng trắng", self.book["System"]["A3"].value)

    def test_summary_displays_exact_sources_and_scope(self):
        sheet = self.book["Summary"]
        rows = dict(sheet.iter_rows(min_row=5, values_only=True))
        self.assertEqual(rows["Kết quả đối chiếu"], "3/3 tài sản khớp phạm vi. 0 lỗi, 0 cảnh báo.")
        self.assertEqual(rows["Cơ sở"], "CS-HN")
        self.assertEqual(rows["Bản trích · model.json"], "MEP-DEMO · R03 · Ngày trích 2026-05-06")
        self.assertEqual(rows["Yêu cầu · requirements.json"], "Ngày hiệu lực 2026-05-07")
        self.assertEqual(rows["SHA-256 của equipment.ifc"],
                         sha256(WORKBOOK.with_name("equipment.ifc").read_bytes()).hexdigest())
        self.assertEqual(rows["Dấu băm bản trích JSON"], self.review["fingerprints"]["model"])
        self.assertEqual(rows["Dấu băm yêu cầu JSON"], self.review["fingerprints"]["requirements"])
        self.assertEqual(rows["Số dòng theo bảng"], "Facility 1 · Level 1 · Space 2 · Type 2\n"
                         "Component 3 · System 2 · Document 6")
        self.assertIn("Tập con COBie", sheet["A3"].value)
        self.assertIn("Chưa phê duyệt hoặc nhập hệ vận hành", sheet["A3"].value)

    def test_print_settings_and_package_have_no_active_content(self):
        from openpyxl.utils.cell import absolute_coordinate

        for sheet in self.book:
            with self.subTest(sheet=sheet.title):
                corner = sheet.cell(sheet.max_row, sheet.max_column).coordinate
                self.assertIn("Bản nháp · CS-FM-1 · demo-vn", sheet["A2"].value)
                self.assertEqual(str(sheet.page_setup.paperSize), sheet.PAPERSIZE_A4)
                self.assertEqual(sheet.page_setup.orientation,
                                 "landscape" if sheet.title == "Component" else "portrait")
                self.assertTrue(sheet.sheet_properties.pageSetUpPr.fitToPage)
                self.assertEqual((sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight), (1, 1))
                self.assertTrue(sheet.print_area.endswith(f"$A$1:{absolute_coordinate(corner)}"))
                self.assertTrue(all(any(cell.value is not None for cell in row) for row in sheet.rows))
                self.assertTrue(all(cell.data_type != "f" and not cell.hyperlink for row in sheet.rows for cell in row))
                if sheet.title != "Summary":
                    self.assertEqual(sheet.freeze_panes, "A5")
                    pane = sheet.sheet_view.pane.activePane
                    self.assertIn(pane, [selection.pane for selection in sheet.sheet_view.selection])
                    self.assertEqual(sheet.auto_filter.ref, f"A4:{corner}")
        with ZipFile(BytesIO(self.raw)) as archive:
            for part in archive.namelist():
                self.assertNotIn("externallink", part.lower())
                self.assertNotIn("vbaproject", part.lower())
                if part.endswith(".rels"):
                    self.assertNotIn(b'TargetMode="External"', archive.read(part))

    def test_verify_accepts_recompression_and_detects_edit_to_a_single_cell(self):
        repacked = BytesIO()
        edited = BytesIO()
        with (ZipFile(BytesIO(self.raw)) as source, ZipFile(repacked, "w", ZIP_STORED) as rebuilt,
              ZipFile(edited, "w") as target):
            for entry in source.infolist():
                content = source.read(entry)
                rebuilt.writestr(entry.filename, content)
                if entry.filename == "xl/worksheets/sheet6.xml":
                    self.assertEqual(content.count(b">2400</t>"), 1)
                    content = content.replace(b">2400</t>", b">2500</t>")
                target.writestr(entry, content)
        self.assertNotEqual(repacked.getvalue(), self.raw)
        verify(repacked.getvalue())
        with self.assertRaisesRegex(ValueError, "HANDOVER_WORKBOOK_DRIFT"):
            verify(edited.getvalue())


if __name__ == "__main__":
    unittest.main()
