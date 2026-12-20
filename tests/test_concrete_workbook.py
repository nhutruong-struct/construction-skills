"""Round-trip fictional concrete reviews in memory, without a model or a saved file."""
from copy import deepcopy
from datetime import datetime
from decimal import localcontext
from importlib.util import find_spec
from io import BytesIO
import unittest
from zipfile import ZipFile

from examples.lots.concrete_workbook import build


def sample():
    # Two adjacent columns on a footing. Only the vertical interface is deducted.
    return dict(
        document="DEMO-BTCT", revision="R02", as_of="2026-01-05",
        status="review_required", write_allowed=False,
        rows=[
            dict(element_id="9223372036854775807", mark="C1", level="T1", kind="column",
                 concrete_m3="0.75", gross_formwork_m2="6", contact_m2="1.5", formwork_m2="4.5"),
            dict(element_id="2", mark="C2", level="T1", kind="column",
                 concrete_m3="0.75", gross_formwork_m2="6", contact_m2="1.5", formwork_m2="4.5"),
            dict(element_id="3", mark="M1", level="T0", kind="footing",
                 concrete_m3="1", gross_formwork_m2="4", contact_m2="0", formwork_m2="4")],
        contacts=[dict(a="C1", b="C2", area_m2="1.5"), dict(a="M1", b="C1", area_m2="0.25"),
                  dict(a="M1", b="C2", area_m2="0.25")],
        items=[
            dict(mark="M1", wbs="01", boq="BT-M", finish="2026-01-04", delay_days=1,
                 concrete_rate=1000000, formwork_rate=100000, concrete_vnd=1000000,
                 formwork_vnd=400000, total_vnd=1400000),
            dict(mark="C2", wbs="02", boq="BT-C", finish="2026-01-05", delay_days=0,
                 concrete_rate=1000000, formwork_rate=80000, concrete_vnd=750000,
                 formwork_vnd=360000, total_vnd=1110000),
            dict(mark="C1", wbs="01", boq="BT-C", finish="2026-01-02", delay_days=3,
                 concrete_rate=1200000, formwork_rate=100000, concrete_vnd=900000,
                 formwork_vnd=450000, total_vnd=1350000)],
        changes=[dict(mark="M1", change="added", delta_m3="1", delta_m2="4"),
                 dict(mark="D0", change="removed", delta_m3="-0.1", delta_m2="-2.3"),
                 dict(mark="C1", change="changed", delta_m3="-0.25", delta_m2="0.5"),
                 dict(mark="C2", change="unchanged", delta_m3="0", delta_m2="0")],
        concrete_m3="2.5", formwork_m2="13", total_vnd=3860000)


def reopen(raw):
    from openpyxl import load_workbook

    return load_workbook(BytesIO(raw), data_only=False)


def values(sheet, row):
    return [cell.value for cell in sheet[row][1:]]


@unittest.skipUnless(find_spec("openpyxl"), "Requires the Excel extra")
class ConcreteWorkbook(unittest.TestCase):
    def setUp(self):
        self.data = sample()

    def test_stable_bytes_and_unchanged_input(self):
        raw = build(self.data)
        self.assertIsInstance(raw, bytes)
        self.assertEqual(self.data, sample())
        self.assertEqual(raw, build(sample()))
        with ZipFile(BytesIO(raw)) as archive:
            self.assertEqual(archive.namelist(), sorted(archive.namelist()))
            self.assertEqual({x.date_time for x in archive.infolist()}, {(1980, 1, 1, 0, 0, 0)})
            self.assertEqual(archive.read("docProps/core.xml").count(b"2000-01-01T00:00:00"), 2)

    def test_six_printable_sheets_identify_draft_and_source(self):
        book = reopen(build(self.data))
        self.assertEqual(book.sheetnames, ["Theo tầng", "Cấu kiện", "Tiếp xúc", "Giá và tiến độ",
                                          "Theo WBS", "Thay đổi"])
        for sheet in book:
            self.assertEqual(sheet.freeze_panes, "C9")
            self.assertTrue(sheet.auto_filter.ref.startswith("B8:"))
            self.assertEqual(sheet.page_setup.fitToWidth, 1)
            self.assertFalse(sheet.sheet_view.showGridLines)
            self.assertIn("bản nháp", sheet["B2"].value)
            for term in ("DEMO-BTCT", "R02", "2026-01-05", "Cần rà soát", "Chưa phê duyệt",
                         "Không ghi vào Revit"):
                self.assertIn(term, sheet["B5"].value)

    def test_group_by_level_and_wbs_without_counting_shared_codes_twice(self):
        book = reopen(build(self.data))
        levels, codes = book.active, book["Theo WBS"]
        self.assertEqual(values(levels, 9), ["T1", 2, 1.5, 9, 1650000, 810000, 2460000, 3])
        self.assertEqual(values(levels, 10), ["T0", 1, 1, 4, 1000000, 400000, 1400000, 1])
        self.assertEqual(values(codes, 9), ["01", 2, 1.75, 8.5, 1900000, 850000, 2750000, 3])
        self.assertEqual(values(codes, 10), ["02", 1, 0.75, 4.5, 750000, 360000, 1110000, 0])
        for sheet in (levels, codes):
            self.assertEqual(sheet.auto_filter.ref, "B8:I10")
            self.assertEqual(values(sheet, 11), ["Toàn lô", 3, 2.5, 13, 2650000, 1210000, 3860000, 3])

    def test_faces_contacts_and_full_revit_id(self):
        book = reopen(build(self.data))
        members, contacts = book["Cấu kiện"], book["Tiếp xúc"]
        self.assertEqual(values(members, 9), ["C1", "9223372036854775807", "Cột", "T1", 0.75, 6, 1.5, 4.5])
        self.assertEqual(members["C9"].data_type, "s")
        self.assertEqual(values(members, 11), ["M1", "3", "Móng", "T0", 1, 4, 0, 4])
        self.assertEqual(contacts.max_row, 11)
        self.assertEqual(values(contacts, 9), ["C1", "T1", "C2", "T1", 1.5])
        self.assertEqual(values(contacts, 10), ["M1", "T0", "C1", "T1", 0.25])
        for phrase in ("bốn mặt bên", "Dầm tính đáy và hai mặt bên dọc", "Sàn tính đáy", "trừ tiếp xúc"):
            self.assertIn(phrase, members["B6"].value)

    def test_reordered_prices_weekend_delay_and_due_today(self):
        sheet = reopen(build(self.data))["Giá và tiến độ"]
        self.assertEqual(values(sheet, 9), ["C1", "01", "BT-C", datetime(2026, 1, 2), 3,
                                           1200000, 100000, 900000, 450000, 1350000])
        self.assertEqual(sheet["E9"].number_format, "dd/mm/yyyy")
        self.assertEqual(sheet["F10"].value, 0)
        self.assertNotEqual(sheet["F9"].fill.fgColor, sheet["F10"].fill.fgColor)
        self.assertIn("ngày lịch", sheet["B6"].value)
        self.assertIn("mọi việc còn mở", sheet["B6"].value)

    def test_four_change_types_restore_prior_values_and_keep_signed_numbers(self):
        with localcontext() as ctx:
            ctx.prec = 1
            sheet = reopen(build(self.data))["Thay đổi"]
        self.assertEqual(values(sheet, 9), ["M1", "Thêm mới", 0, 1, 1, 0, 4, 4])
        self.assertEqual(values(sheet, 10), ["D0", "Đã bỏ", 0.1, 0, -0.1, 2.3, 0, -2.3])
        self.assertEqual(values(sheet, 11), ["C1", "Thay đổi", 1, 0.75, -0.25, 4, 4.5, 0.5])
        self.assertEqual(values(sheet, 12), ["C2", "Không đổi", 0.75, 0.75, 0, 4.5, 4.5, 0])
        self.assertEqual(sheet["F10"].data_type, "n")
        self.assertIn("[Red]", sheet["I10"].number_format)

    def test_no_contact_or_prior_records_does_not_invent_entries(self):
        self.data.update(rows=self.data["rows"][2:], items=self.data["items"][:1],
                         contacts=[], changes=[], total_vnd=1400000, concrete_m3="1", formwork_m2="4")
        book = reopen(build(self.data))
        for name, phrase in (("Tiếp xúc", "Không có cặp"), ("Thay đổi", "Chưa có bản chốt trước")):
            self.assertEqual(book[name].max_row, 8)
            self.assertIsNone(book[name].auto_filter.ref)
            self.assertIn(phrase, book[name]["B6"].value)

    def test_large_amounts_and_overprecision_quantities_do_not_lose_digits(self):
        volume, area = "18814694.273230725", "4572222.180615"
        total = 18814694730452943062
        self.data.update(rows=self.data["rows"][2:], items=self.data["items"][:1], contacts=[],
                         changes=[], total_vnd=total, concrete_m3=volume, formwork_m2=area)
        self.data["rows"][0].update(kind="beam", concrete_m3=volume, gross_formwork_m2=area,
                                    formwork_m2=area)
        self.data["items"][0].update(concrete_rate=10**12, concrete_vnd=18814694273230725000,
                                     formwork_vnd=457222218062, total_vnd=total)
        book = reopen(build(self.data))
        self.assertEqual(book["Cấu kiện"]["F9"].value, volume)
        self.assertEqual(book["Giá và tiến độ"]["K9"].value, str(total))
        for sheet in (book.active, book["Theo WBS"]):
            for row in (9, 10):
                self.assertEqual(sheet.cell(row, 4).value, volume)
                self.assertEqual(sheet.cell(row, 5).value, 4572222.180615)
                self.assertEqual(sheet.cell(row, 8).value, str(total))

    def test_formula_and_error_like_codes_are_literal_without_external_links(self):
        formula = '=HYPERLINK("https://example.invalid","click")'
        self.data.update(document=formula, revision="#REF!")
        self.data["rows"][0].update(mark=formula, level="#REF!")
        self.data["items"][2].update(mark=formula, wbs="=1+1", boq="@SUM(A1)")
        self.data["contacts"][0]["a"] = self.data["contacts"][1]["b"] = formula
        self.data["changes"][2]["mark"] = formula
        raw = build(self.data)
        book = reopen(raw)
        for sheet in ("Cấu kiện", "Tiếp xúc", "Giá và tiến độ"):
            self.assertEqual(book[sheet]["B9"].value, formula)
        self.assertEqual(book["Thay đổi"]["B11"].value, formula)
        self.assertEqual(book["Theo WBS"]["B9"].value, "=1+1")
        self.assertEqual(book.active["B9"].value, "#REF!")
        self.assertFalse(any(c.data_type in {"f", "e"} or c.hyperlink for s in book for row in s for c in row))
        with ZipFile(BytesIO(raw)) as archive:
            for path in archive.namelist():
                if path.endswith(".rels"):
                    self.assertNotIn(b'TargetMode="External"', archive.read(path))

    def test_refuse_approved_writable_or_inconsistent_totals(self):
        for key, value in (("approved", True), ("status", "approved"), ("write_allowed", True),
                           ("total_vnd", 1), ("concrete_m3", "1"), ("formwork_m2", "1")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                build({**self.data, key: value})

    def test_duplicate_or_missing_references_fail(self):
        for table, field, value in (("rows", "mark", "C2"), ("items", "mark", "missing"),
                                    ("items", "mark", "C2"), ("changes", "mark", "missing"),
                                    ("contacts", "a", "C2"), ("contacts", "b", "missing")):
            data = deepcopy(self.data)
            data[table][0][field] = value
            with self.subTest(table=table, field=field, value=value), self.assertRaises(ValueError):
                build(data)
