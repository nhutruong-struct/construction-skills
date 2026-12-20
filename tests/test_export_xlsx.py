"""Round-trip the public, synthetic workbook downloads without an office installation."""
from importlib.util import find_spec
from io import BytesIO
import json
from pathlib import Path
import unittest
from zipfile import ZipFile

from examples.trades.export_xlsx import build


SKILLS = Path(__file__).resolve().parents[1] / "skills"
REVIT, QS, QA, PLAN = "revit-model-package", "qs-wall-boq", "qa-inspection-dossier", "planning-lookahead"


def case(name):
    return json.loads((SKILLS / name / "examples/case.json").read_text(encoding="utf-8"))


def reopen(sample):
    from openpyxl import load_workbook

    return load_workbook(BytesIO(build(sample)), data_only=False)


@unittest.skipUnless(find_spec("openpyxl"), "Install the Phase 1 extra for XLSX tests")
class TradeWorkbooks(unittest.TestCase):
    def test_reproducible_filterable_drafts_without_external_links_or_formulas(self):
        for name in (REVIT, QS, QA, PLAN):
            with self.subTest(name=name):
                sample = case(name)
                blob = build(sample)
                self.assertEqual(blob, build(case(name)))
                with ZipFile(BytesIO(blob)) as archive:
                    for path in archive.namelist():
                        if path.endswith(".rels"):
                            self.assertNotIn(b'TargetMode="External"', archive.read(path))
                for sheet in reopen(sample):
                    self.assertIn("bản nháp mẫu", sheet["B2"].value)
                    self.assertIn(sample["output"]["source"], sheet["B5"].value)
                    self.assertIn(sample["output"]["revision"], sheet["B5"].value)
                    self.assertTrue(sheet["B6"].value)
                    self.assertEqual(sheet.freeze_panes, "A9")
                    self.assertEqual(sheet.auto_filter.ref, "B8:" + sheet.cell(
                        sheet.max_row, sheet.max_column).coordinate)
                    self.assertGreater(sheet.max_row, 8)
                    for row in sheet:
                        self.assertFalse(any(c.data_type in {"e", "f"} for c in row))

    def test_revit_parameters_sheets_and_stop(self):
        sample = case(REVIT)
        book = reopen(sample)
        data = sample["output"]
        self.assertIn("Tạm dừng", book.active["B6"].value)
        self.assertEqual(book["Điểm dừng"]["D9"].value, data["stops"][0]["detail"])
        self.assertEqual(book["Tham số"]["G9"].value, data["changes"][0]["parameters"][0]["after"])
        self.assertEqual(book["Bố trí tờ"]["H9"].value, data["sheets"][0]["proposed"][0]["x_mm"])
        self.assertEqual(book.active["H9"].value, data["changes"][0]["before"]["point_mm"]["x"])

    def test_boq_quantities_and_missing_assignment(self):
        sample = case(QS)
        book = reopen(sample)
        for i, row in enumerate(sample["output"]["totals"], 9):
            self.assertEqual(book.active[f"C{i}"].value, {"m2": "m²", "m3": "m³"}[row["unit"]])
            self.assertEqual(book.active[f"D{i}"].value, float(row["current"]))
            self.assertEqual(book.active[f"F{i}"].value, float(row["delta"]))
        missing = [r[0] for r in book["Chi tiết tường"].iter_rows(min_row=9, min_col=2, values_only=True)
                   if r[7] == "Chưa gán"]
        self.assertEqual(missing, sample["output"]["unmapped"])

    def test_no_baseline_is_not_zero_and_long_decimal_stays_exact(self):
        sample = case(QS)
        data = sample["output"]
        data["previous_boq"] = None
        for row in data["totals"]:
            row.update(status="no_baseline", previous=None, delta=None)
        long_value = "123456789012.123456789"
        data["totals"][0]["current"] = long_value
        sheet = reopen(sample).active
        self.assertEqual(sheet["D9"].value, long_value)
        self.assertIsNone(sheet["E9"].value)
        self.assertIsNone(sheet["F9"].value)

    def test_quality_separates_observations_and_pending_actions(self):
        sample = case(QA)
        data = sample["output"]
        book = reopen(sample)
        self.assertEqual(book.active["G9"].value, data["draft"]["checks"][0]["result"]["value"])
        self.assertEqual(book.active["H9"].value, data["draft"]["checks"][0]["result"]["unit"])
        findings = list(book["Việc cần xử lý"].iter_rows(min_row=9, min_col=2, values_only=True))
        self.assertEqual(findings, [(r["subject"], r["owner"], r["code"], r["action"])
                                    for r in data["findings"]])

    def test_schedule_dates_float_and_actions(self):
        sample = case(PLAN)
        book = reopen(sample)
        for i, row in enumerate(sample["output"]["activities"], 9):
            self.assertEqual(book.active[f"C{i}"].value, row["wbs_id"])
            self.assertEqual(book.active[f"I{i}"].value.date().isoformat(), row["forecast_finish"])
            self.assertEqual(book.active[f"K{i}"].value, row["float_days"])
        self.assertEqual(book["Kế hoạch ngắn hạn"]["E9"].value,
                         sample["output"]["lookahead"][0]["recommendation"])

    def test_untrusted_text_is_data(self):
        sample = case(QA)
        text = '=HYPERLINK("https://example.invalid", "test")'
        sample["output"]["findings"][0].update(subject="#REF!", action=text)
        sheet = reopen(sample)["Việc cần xử lý"]
        for address, expected in (("B9", "#REF!"), ("E9", text)):
            self.assertEqual(sheet[address].data_type, "s")
            self.assertEqual(sheet[address].value, expected)
            self.assertIsNone(sheet[address].hyperlink)
