"""Check both stock workbook revisions in memory against the public outputs."""
from collections import Counter
from copy import deepcopy
from importlib.util import find_spec
from io import BytesIO
import unittest
from unittest.mock import patch

from examples.lots.bbs_stock import cases
from examples.lots.bbs_stock_book import build


def _rows(sheet, last):
    return list(sheet.iter_rows(min_row=9, max_row=last, min_col=2, values_only=True))


@unittest.skipUnless(find_spec("openpyxl"), "Requires the Excel extra")
class BbsStockBook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from openpyxl import load_workbook

        cls.cases = cases()
        cls.books = {revision: load_workbook(BytesIO(build(modes)))
                     for revision, modes in cls.cases.items()}

    def test_stable_bytes_without_staging_or_input_changes(self):
        for revision, modes in self.cases.items():
            with self.subTest(revision=revision):
                before = deepcopy(modes)
                with patch("openpyxl.worksheet._writer.create_temporary_file", side_effect=AssertionError):
                    raw = build(modes)
                self.assertEqual(raw, build(dict(reversed(list(modes.items())))))
                self.assertEqual(modes, before)

    def test_summary_cases_sources_and_missing_price(self):
        for revision, book in self.books.items():
            with self.subTest(revision=revision):
                sheet = book["Tổng hợp"]
                values = {key: rest for key, *rest in _rows(sheet, sheet.max_row)}
                for index, mode in enumerate(("stock", "empty", "missing")):
                    output = self.cases[revision][mode]["output"]
                    for heading, field in (("Cây dùng từ tồn", "inventory_count"),
                                           ("Cây mới cần mua", "new_count"),
                                           ("Tổng dài đầu vào (mm)", "input_mm"),
                                           ("Tổng dài thanh cắt (mm)", "cut_mm"),
                                           ("Hao đường cắt (mm)", "loss_mm"),
                                           ("Dư cuối cây (mm)", "offcut_mm")):
                        self.assertEqual(values[heading][index], output["balance"][field])
                    for heading, field in (("Tiền mua cây mới (VND)", "purchase_vnd"),
                                           ("Tiền cắt (VND)", "cutting_vnd"),
                                           ("Tổng tiền (VND)", "total_vnd")):
                        self.assertEqual(values[heading][index], output["cost"][field])
                    self.assertEqual(values["Nguồn tồn"][index], output["inventory_source"])
                    self.assertEqual(values["Nguồn giá"][index], output["price_source"])
                self.assertIsNone(values["Tổng tiền (VND)"][2])
                self.assertGreater(values["Tiền cắt (VND)"][2], 0)
                self.assertEqual(values["Căn cứ tính tiền"][2], "Thiếu giá cây mới")

    def test_detail_preserves_lot_ledger_cut_balance_and_cost(self):
        for revision, book in self.books.items():
            with self.subTest(revision=revision):
                stock = self.cases[revision]["stock"]["output"]
                lots, cuts, cost = (book[name] for name in
                                    ("Lô tồn", "Phương án cắt", "Tiền theo quy cách"))
                used = Counter()
                plan = _rows(cuts, cuts.max_row - 1)
                for row, bar in zip(plan, stock["patterns"], strict=True):
                    _, lot_id, grade, diameter, length, marks, cut, loss, scrap = row
                    self.assertEqual(length, cut + loss + scrap)
                    self.assertEqual((grade, diameter), (bar["grade"], float(bar["diameter_mm"])))
                    self.assertEqual(marks.split(" | "), [f"{mark} · {n}" for mark, n in
                                     zip(bar["marks"], bar["cuts_mm"], strict=True)])
                    used[lot_id] += 1
                self.assertEqual(used["Cây mới"], stock["balance"]["new_count"])
                for row, ledger in zip(_rows(lots, lots.max_row), stock["balance"]["lots"], strict=True):
                    self.assertEqual(row[0], ledger["lot_id"])
                    self.assertEqual(row[-3:], (ledger["quantity"], ledger["used"], ledger["remaining"]))
                    self.assertEqual(row[-2], used[row[0]])
                self.assertEqual(cuts.cell(cuts.max_row, 6).value, stock["balance"]["input_mm"])
                for row, group in zip(_rows(cost, cost.max_row - 1), stock["cost"]["by_size"], strict=True):
                    self.assertEqual(row[5:], tuple(group[k] for k in
                                     ("bar_vnd", "purchase_vnd", "cutting_vnd", "total_vnd")))
                self.assertEqual(cost.cell(cost.max_row, 10).value, stock["cost"]["total_vnd"])

    def test_print_bounds_and_draft_notes(self):
        from openpyxl.utils.cell import absolute_coordinate

        for revision, book in self.books.items():
            with self.subTest(revision=revision):
                self.assertEqual(book.sheetnames, ["Tổng hợp", "Lô tồn", "Phương án cắt", "Tiền theo quy cách"])
                for sheet in book:
                    self.assertIn(f"lần sửa {revision}", sheet["B5"].value)
                    self.assertIn("18/12/2026", sheet["B5"].value)
                    self.assertIn("giả định", sheet["B5"].value)
                    self.assertIn("Chờ QS kiểm", sheet["B6"].value)
                    self.assertIn("Không ghi kho", sheet["B6"].value)
                    self.assertEqual(sheet.freeze_panes, "C9")
                    self.assertEqual(sheet.page_setup.fitToWidth, 1)
                    self.assertEqual(sheet.print_title_rows, "$1:$8")
                    end = sheet.cell(sheet.max_row, sheet.max_column).coordinate
                    self.assertTrue(sheet.print_area.endswith(f"$A$1:{absolute_coordinate(end)}"))
                    self.assertFalse(any(cell.data_type == "f" for row in sheet for cell in row))

    def test_rejects_scenarios_from_different_revisions(self):
        mixed = dict(self.cases["B"], empty=self.cases["A"]["empty"])
        with self.assertRaisesRegex(ValueError, "EXPECTED_ONE_DRAFT_BBS_REVISION"):
            build(mixed)
