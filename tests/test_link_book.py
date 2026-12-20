"""Read the public 4D/5D workbook back and reconcile the tables."""
from copy import deepcopy
from datetime import datetime
from decimal import Decimal
from importlib.util import find_spec
from io import BytesIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from examples.link.workbook import build
from servers.link_review import SOURCES, evaluate


_DIR = Path(__file__).resolve().parents[1] / "examples" / "link"


def _rows(sheet):
    return list(sheet.iter_rows(min_row=9, min_col=2, values_only=True))


@unittest.skipUnless(find_spec("openpyxl"), "Requires the Excel extra")
class LinkBook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from openpyxl import load_workbook

        cls.sources = {key: json.loads((_DIR / f"{key}.json").read_text(encoding="utf-8"))
                       for key in SOURCES}
        cls.review = evaluate(cls.sources)
        cls.raw = build(cls.review)
        cls.book = load_workbook(_DIR / "review.xlsx", data_only=True)
        cls.built = load_workbook(BytesIO(cls.raw), data_only=True)
        cls.addClassCleanup(cls.book.close)
        cls.addClassCleanup(cls.built.close)

    def test_snapshot_matches_rebuild_without_staging_or_input_changes(self):
        before = deepcopy(self.review)
        reordered = dict(reversed(list(self.review.items())))
        with patch("openpyxl.worksheet._writer.create_temporary_file", side_effect=AssertionError):
            self.assertEqual(self.raw, build(reordered))
        self.assertEqual(self.review, before)
        self.assertEqual(self.book.sheetnames, self.built.sheetnames)
        for sheet in self.book:
            rebuilt = self.built[sheet.title]
            self.assertEqual(list(sheet.values), list(rebuilt.values))
            self.assertEqual(sheet.print_area, rebuilt.print_area)

    def test_only_accepts_the_checked_public_example(self):
        for update in ({"complete": False}, {"scope": "Khác"}, {"delta_vnd": "1"}):
            with self.subTest(update=update):
                with self.assertRaisesRegex(ValueError, "EXPECTED_CHECKED_PUBLIC_LINK_REVIEW"):
                    build(dict(self.review, **update))

    def test_summary_reconciles_cost_effects_and_keeps_source_dates(self):
        sheet = self.book["Tổng hợp"]
        summary = {label: (before, after, delta) for label, before, after, delta, _ in _rows(sheet)}
        self.assertEqual(summary["Tổng tiền (VND)"], (25_860_000, 31_025_000, 5_165_000))
        effects = [summary[label][2] for label in
                   ("Do đổi khối lượng (VND)", "Do đổi đơn giá (VND)", "Do thêm hoặc bỏ mã (VND)")]
        self.assertEqual(effects, [4_080_000, 720_000, 365_000])
        self.assertEqual(sum(effects), summary["Tổng tiền (VND)"][2])
        self.assertEqual(summary["Ngày chốt chung"][:2], (datetime(2026, 4, 24), datetime(2026, 4, 28)))
        self.assertEqual(summary["Ngày bảng giá"][:2], (datetime(2026, 4, 1), datetime(2026, 4, 27)))
        self.assertEqual(summary["Giá hiệu lực đến"][:2], (datetime(2026, 5, 31),) * 2)
        self.assertEqual(summary["Nguồn / lần sửa giá"][:2], ("DEMO-RATES / P01", "DEMO-RATES / P02"))
        self.assertEqual(summary["Vùng giá / tiền tệ"][:2], ("HCM / VND", "HCM / VND"))
        self.assertEqual(summary["Công việc trễ (số việc)"], (0, 3, None))

    def test_planning_matches_the_two_independent_reports(self):
        rows = {(row[0], row[1]): row for row in _rows(self.book["Tiến độ"])}
        self.assertEqual(len(rows), 6)
        for stage in ("before", "after"):
            schedule = self.sources["schedule"][stage]
            for expected in schedule["planning_report"]["activities"]:
                actual = rows[schedule["revision"], expected["activity_id"]]
                self.assertEqual(actual[2], expected["wbs_id"])
                self.assertEqual(actual[6:8], tuple(datetime.fromisoformat(expected[key])
                                                   for key in ("forecast_start", "forecast_finish")))
                self.assertEqual(actual[9], expected["finish_variance_days"])
        self.assertEqual(rows["B", "C1"][9:11], (1, 5))  # Working days late and calendar days shifted.

    def test_boq_and_allocations_tie_back_to_each_report(self):
        boq = self.book["So sánh BOQ"]
        links = self.book["Dòng liên kết"]
        by_code = {row[0]: row for row in _rows(boq)}
        self.assertEqual(list(by_code), ["001", "002", "003", "004"])
        self.assertEqual(by_code["003"][4:9:2], (None, None, None))
        self.assertEqual(by_code["004"][3:8:2], (None, None, None))
        self.assertEqual([row[-1] for row in by_code.values()], [3_720_000, 1_080_000, -60_000, 425_000])
        for row in by_code.values():
            self.assertEqual(sum(row[-4:-1]), row[-1])
        self.assertEqual(len(_rows(links)), 8)
        for idx, stage in enumerate(("before", "after")):
            boq_source = self.sources["boq"][stage]
            items = boq_source["qs_report"]["items"]
            revision = boq_source["revision"]
            rows = [row for row in _rows(links) if row[0] == revision]
            self.assertEqual(len(rows), 4)
            for item in items:
                code = item["item_code"]
                selected = [row for row in rows if row[7] == code]
                amount = int(item["amount_vnd"])
                self.assertEqual(sum(row[12] for row in selected), amount)
                self.assertEqual(by_code[code][7 + idx], amount)
                self.assertEqual(sum(Decimal(str(row[10])) for row in selected), Decimal(item["quantity"]))
            self.assertEqual(sum(row[12] for row in rows), int(boq_source["qs_report"]["total_vnd"]))
        for sheet, coordinates in [(boq, ("B9", "B12")), (links, ("C9", "D9", "H9", "I9"))]:
            for coordinate in coordinates:
                self.assertEqual(sheet[coordinate].data_type, "s")
        self.assertEqual((links["H9"].value, links["I9"].value), ("02.02", "001"))
        self.assertEqual((links["K13"].value, links["L13"].value), (0.4, 5.76))
        self.assertEqual(links["K13"].number_format, "0%")

    def test_print_layout_and_no_active_content(self):
        from openpyxl.utils.cell import absolute_coordinate

        self.assertEqual(self.book.sheetnames, ["Tổng hợp", "Tiến độ", "So sánh BOQ", "Dòng liên kết"])
        for sheet in self.book:
            with self.subTest(sheet=sheet.title):
                self.assertIn("Dữ liệu giả định. Phiếu rà soát, chưa phê duyệt.", sheet["B5"].value)
                self.assertEqual(str(sheet.page_setup.paperSize), sheet.PAPERSIZE_A4)
                self.assertEqual(sheet.page_setup.orientation, "landscape")
                self.assertEqual((sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight), (1, 1))
                self.assertEqual(sheet.print_title_rows, "$1:$8")
                self.assertIsNotNone(sheet.sheet_view.pane)
                self.assertIn(sheet.sheet_view.pane.activePane, [sel.pane for sel in sheet.sheet_view.selection])
                corner = absolute_coordinate(sheet.cell(sheet.max_row, sheet.max_column).coordinate)
                self.assertTrue(sheet.print_area.endswith(f"$A$1:{corner}"))
                if sheet.title != "Tổng hợp":
                    self.assertEqual(sheet.freeze_panes, "D9")
                    self.assertTrue(sheet.auto_filter.ref.endswith(corner.replace("$", "")))
        for source in (BytesIO(self.raw), _DIR / "review.xlsx"):
            with ZipFile(source) as archive:
                for part in archive.namelist():
                    lowered = part.lower()
                    self.assertTrue(all(x not in lowered for x in ("externallink", "vbaproject")))
                    if part.startswith("xl/worksheets/") and part.endswith(".xml"):
                        self.assertNotRegex(archive.read(part), rb"<f(?:>|\s)")
