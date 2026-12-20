"""Check steel worksheet values and literal text after an in-memory round trip."""
from copy import deepcopy
from importlib.util import find_spec
from io import BytesIO
import unittest

from examples.lots.concrete_bar_sheet import append_bars
from servers.concrete_steel import review


SOURCE = "Tài liệu DEMO (lần sửa R2). Ngày chốt 2026-01-01. Cần rà soát."


def sample():
    member = dict(element_id="9223372036854775807", mark="C01",
                  min_mm=[-150, -225, 0], max_mm=[150, 225, 3000])
    bars = [dict(element_id=str(9223372036854775806 - i), host_id=member["element_id"],
                 start_mm=[x, 0, 50], end_mm=[x, 0, 1050],
                 diameter_mm="16", length_mm="1000") for i, x in enumerate((-50, 50))]
    return review([member], bars)


def reopen(data, source=SOURCE):
    from openpyxl import Workbook, load_workbook

    book = Workbook()
    book.active.title = "Cấu kiện"
    append_bars(book, source, data)
    buf = BytesIO()
    book.save(buf)
    buf.seek(0)
    return load_workbook(buf, data_only=False)


@unittest.skipUnless(find_spec("openpyxl"), "Requires the Excel extra")
class ConcreteBarSheet(unittest.TestCase):
    def test_no_bars_key_keeps_existing_sheets(self):
        self.assertEqual(reopen({}).sheetnames, ["Cấu kiện"])

    def test_source_limitations_and_layout(self):
        data = sample()
        book = reopen(data)
        self.assertEqual(data, sample())
        self.assertEqual(book.sheetnames, ["Cấu kiện", "Cốt thép"])
        sheet = book["Cốt thép"]
        self.assertIn("bản nháp", sheet["B2"].value)
        self.assertEqual(sheet["B5"].value, SOURCE)
        for phrase in ("thanh thẳng", "7850 kg/m³", "0,001 kg", "chưa nằm trong tổng tiền"):
            self.assertIn(phrase, sheet["B6"].value)
        self.assertFalse(sheet.sheet_view.showGridLines)
        self.assertEqual(sheet.page_setup.fitToWidth, 1)
        self.assertEqual(sheet.auto_filter.ref, "B8:I10")

    def test_ids_coordinates_numbers_and_total_of_rounded_kg(self):
        sheet = reopen(sample())["Cốt thép"]
        self.assertEqual([c.value for c in sheet[9][1:]],
                         ["C01", "9223372036854775807", "9223372036854775806",
                          "-50, 0, 50", "-50, 0, 1050", 16, 1000, 1.578])
        self.assertEqual(sheet["D9"].data_type, "s")
        self.assertEqual(sheet["B11"].value, "Tổng 2 thanh")
        self.assertEqual(sheet["H11"].value, 2000)
        self.assertEqual(sheet["I11"].value, 3.156)
        self.assertEqual(sheet["I11"].number_format, "#,##0.000")

    def test_empty_schedule_is_not_an_assertion_of_zero_steel(self):
        sheet = reopen(review([], []))["Cốt thép"]
        self.assertEqual(sheet.max_row, 8)
        self.assertIsNone(sheet.auto_filter.ref)
        self.assertIn("chưa có dữ liệu", sheet["B6"].value)

    def test_formula_and_error_codes_remain_literal(self):
        data = sample()
        formula = '=HYPERLINK("https://example.invalid", "x")'
        data["bars"][0]["mark"] = formula
        data["bars"][1]["mark"] = "#REF!"
        sheet = reopen(data, "=1+1")["Cốt thép"]
        self.assertEqual(sheet["B5"].value, "=1+1")
        self.assertEqual(sheet["B9"].value, formula)
        self.assertEqual(sheet["B10"].value, "#REF!")
        self.assertFalse(any(c.data_type in {"e", "f"} or c.hyperlink for row in sheet for c in row))

    def test_inconsistent_bar_schedules_fail_before_export(self):
        data = sample()
        bad = deepcopy(data)
        bad["bars"][0]["element_id"] = bad["bars"][1]["element_id"]
        for invalid in (bad, dict(data, total_mass_kg="3.157"), dict(data, total_length_mm="2001"),
                        dict(data, rows=[dict(element_id=data["bars"][0]["host_id"], mark="D2")])):
            with self.assertRaises(ValueError):
                reopen(invalid)
