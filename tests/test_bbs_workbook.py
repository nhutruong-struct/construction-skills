"""Round-trip a fictional BBS review entirely in memory."""
from copy import deepcopy
from decimal import localcontext
from importlib.util import find_spec
from io import BytesIO
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from examples.lots.bbs_workbook import build


def sample():
    main = dict(level="T1", host_mark="D1", grade="CB400", diameter_mm="16", shape="S")
    tie = dict(level="T1", host_mark="D1", grade="CB240", diameter_mm="8", shape="R")
    return dict(
        status="review_required", write_allowed=False, document="DEMO-BBS",
        revision="B02", baseline_revision="B01",
        rows=[
            dict(**main, mark="A", element_id="9223372036854775807", host_id="20", role="main",
                 quantity=2, unit_mm="3000.25", bends=0, hooks=0, profile="L 3000.25",
                 length_mm="6000.5", mass_kg="9.471", cut_mm=3001),
            dict(**main, mark="B", element_id="11", host_id="20", role="main", quantity=1,
                 unit_mm="2000", bends=0, hooks=0, profile="L 2000", length_mm="2000",
                 mass_kg="3.157", cut_mm=2000),
            dict(**tie, mark="C", element_id="12", host_id="20", role="stirrup", quantity=2,
                 unit_mm="1250.1", bends=4, hooks=2, profile="L220 A+90R25 L320",
                 length_mm="2500.2", mass_kg="0.987", cut_mm=1251)],
        groups=[dict(**tie, pieces=2, length_mm="2500.2", mass_kg="0.987"),
                dict(**main, pieces=3, length_mm="8000.5", mass_kg="12.628")],
        pieces=5, total_length_mm="10500.7", total_mass_kg="13.615",
        changes=[
            dict(mark="D", change="removed", delta_pieces=-1, delta_mm="-2000", delta_kg="-3.157"),
            dict(mark="A", change="added", delta_pieces=2, delta_mm="6000.5", delta_kg="9.471"),
            dict(mark="B", change="changed", delta_pieces=0, delta_mm="-100.5", delta_kg="-0.158"),
            dict(mark="C", change="unchanged", delta_pieces=0, delta_mm="0", delta_kg="0")],
        stock_mm=9000, kerf_mm=3, stock_count=2, loss_mm=15, offcut_mm=7481, optimal=True,
        patterns=[
            dict(grade="CB400", diameter_mm="16", marks=["A", "B", "A"], cuts_mm=[3001, 2000, 3001],
                 loss_mm=9, offcut_mm=989),
            dict(grade="CB240", diameter_mm="8", marks=["C", "C"], cuts_mm=[1251, 1251],
                 loss_mm=6, offcut_mm=6492)],
        laps=[dict(a="A", b="B", overlap_mm="305.2", max_center_distance_mm="25.5",
                   measured_center_distance_mm="20.000123")])


def reopen(data):
    from openpyxl import load_workbook

    return load_workbook(BytesIO(build(data)), data_only=False)


def values(sheet, row):
    return [cell.value for cell in sheet[row][1:]]


@unittest.skipUnless(find_spec("openpyxl"), "Requires the Excel extra")
class BbsWorkbook(unittest.TestCase):
    def setUp(self):
        self.data = sample()

    def test_stable_bytes_no_temp_files_or_input_changes(self):
        with patch("openpyxl.worksheet._writer.create_temporary_file", side_effect=AssertionError):
            raw = build(self.data)
        self.assertIsInstance(raw, bytes)
        self.assertEqual(self.data, sample())
        self.assertEqual(raw, build(sample()))
        with ZipFile(BytesIO(raw)) as archive:
            self.assertEqual(archive.namelist(), sorted(archive.namelist()))
            self.assertEqual({x.date_time for x in archive.infolist()}, {(1980, 1, 1, 0, 0, 0)})

    def test_printable_draft_with_sources_and_mass_basis(self):
        book = reopen(self.data)
        self.assertEqual(book.sheetnames, ["Tổng hợp", "BBS", "Theo nhóm", "Thay đổi",
                                          "Nối chồng", "Phương án cắt"])
        for sheet in book:
            self.assertEqual(sheet.freeze_panes, "C9")
            self.assertEqual(sheet.page_setup.fitToWidth, 1)
            self.assertFalse(sheet.sheet_view.showGridLines)
            self.assertTrue(sheet.auto_filter.ref.startswith("B8:"))
            for term in ("DEMO-BBS", "B02", "B01", "Chờ rà soát", "Không dùng để gia công"):
                self.assertIn(term, sheet["B5"].value)
        for term in ("7850 kg/m³", "từng Mark", "0,001 kg", "tối ưu"):
            self.assertIn(term, book.active["B6"].value)
        self.assertEqual([c.value for c in book.active["C"][8:]],
                         [13.615, 10500.7, 5, 3, 1, 2, 9000, 18000, 10504, 3, 15, 7481])

    def test_ids_profiles_sets_and_independently_ordered_groups(self):
        book = reopen(self.data)
        sheet = book["BBS"]
        self.assertEqual(values(sheet, 9), ["A", "D1", "T1", "Thép chính", "CB400", 16, "S",
                                            "L 3000.25", 0, 0, 2, 3000.25, 6000.5, 9.471,
                                            3001, "9223372036854775807", "20"])
        self.assertEqual(values(sheet, 11)[7:11], ["L220 A+90R25 L320", 4, 2, 2])
        self.assertIn("bán kính tim (mm)", sheet["B6"].value)
        self.assertEqual(sheet["O11"].number_format, "#,##0.000")
        self.assertEqual(sheet.auto_filter.ref, "B8:R11")
        self.assertEqual(values(sheet, 12)[10:14], [5, None, 10500.7, 13.615])
        groups = book["Theo nhóm"]
        self.assertEqual(values(groups, 10), ["T1", "D1", "CB400", 16, "S", 3, 8000.5, 12.628])
        self.assertEqual(values(groups, 11)[5:], [5, 10500.7, 13.615])
        self.assertEqual(groups.auto_filter.ref, "B8:I10")

    def test_changes_restore_baseline_and_keep_delta_signs(self):
        with localcontext() as ctx:
            ctx.prec = 2
            sheet = reopen(self.data)["Thay đổi"]
        self.assertEqual(values(sheet, 9), ["D", "Đã bỏ", 1, 0, -1, 2000, 0, -2000, 3.157, 0, -3.157])
        self.assertEqual(values(sheet, 10), ["A", "Thêm mới", 0, 2, 2, 0, 6000.5, 6000.5, 0, 9.471, 9.471])
        self.assertEqual(values(sheet, 11), ["B", "Thay đổi", 1, 1, 0, 2100.5, 2000, -100.5, 3.315, 3.157, -0.158])
        self.assertEqual(values(sheet, 12)[1:5], ["Không đổi", 2, 2, 0])
        self.assertIn("[Red]", sheet["L9"].number_format)

    def test_lap_is_included_and_cuts_match_by_index_including_final_kerf(self):
        book = reopen(self.data)
        self.assertEqual(values(book["Nối chồng"], 9), ["A", "D1", "B", "D1", 305.2, 25.5, 20.000123])
        self.assertIn("Không cộng lại", book["Nối chồng"]["B6"].value)
        cuts = book["Phương án cắt"]
        self.assertEqual(values(cuts, 10), [1, "CB400", 16, 2, "B", 2000, 3, None, None])
        self.assertEqual(values(cuts, 11), [1, "CB400", 16, 3, "A", 3001, 3, 9, 989])
        self.assertEqual(values(cuts, 13), [2, "CB240", 8, 2, "C", 1251, 3, 6, 6492])
        self.assertEqual(values(cuts, 14)[5:], [10504, None, 15, 7481])
        self.assertEqual(cuts.auto_filter.ref, "B8:J13")

    def test_large_limit_preserves_digits_beside_measured_distance(self):
        cap = "9999999999999999999999999"
        self.data["laps"][0].update(max_center_distance_mm=cap, measured_center_distance_mm="1000000")
        sheet = reopen(self.data)["Nối chồng"]
        self.assertEqual((sheet["G9"].value, sheet["H9"].value), (cap, 1_000_000))

    def test_estimate_no_laps_and_no_baseline(self):
        self.data.update(baseline_revision=None, changes=[], laps=[], optimal=False)
        book = reopen(self.data)
        for name in ("Tổng hợp", "Phương án cắt"):
            self.assertIn("ước lượng", book[name]["B6"].value)
        for name in ("Thay đổi", "Nối chồng"):
            self.assertEqual(book[name].max_row, 8)
            self.assertIsNone(book[name].auto_filter.ref)
            self.assertIn("Chưa có bản đối chiếu", book[name]["B5"].value)

    def test_zero_kerf_and_zero_offcut_are_distinct_from_empty_cells(self):
        self.data.update(stock_mm=8002, kerf_mm=0, loss_mm=0, offcut_mm=5500)
        self.data["patterns"][0].update(loss_mm=0, offcut_mm=0)
        self.data["patterns"][1].update(loss_mm=0, offcut_mm=5500)
        sheet = reopen(self.data)["Phương án cắt"]
        self.assertEqual(values(sheet, 10)[-3:], [0, None, None])
        self.assertEqual(values(sheet, 11)[-3:], [0, 0, 0])
        self.assertEqual(values(sheet, 14)[-2:], [0, 5500])

    def test_formula_like_marks_profiles_and_error_codes_stay_text(self):
        text = '=HYPERLINK("https://example.invalid","click")'
        self.data["rows"][0].update(mark=text, profile="=1+2")
        self.data["rows"][1].update(profile="#REF!")
        self.data["changes"][1]["mark"] = self.data["laps"][0]["a"] = text
        self.data["patterns"][0]["marks"] = [text, "B", text]
        book = reopen(self.data)
        for name, cell in (("BBS", "B9"), ("Thay đổi", "B10"), ("Nối chồng", "B9"),
                           ("Phương án cắt", "F9")):
            self.assertEqual(book[name][cell].value, text)
        self.assertEqual(book["BBS"]["I9"].value, "=1+2")
        self.assertEqual(book["BBS"]["I10"].value, "#REF!")
        self.assertFalse(any(c.data_type in {"f", "e"} or c.hyperlink for s in book for row in s for c in row))

    def test_reject_writable_approved_and_wrong_totals(self):
        for key, value in (("approved", True), ("status", "approved"), ("write_allowed", True),
                           ("total_mass_kg", "13.616"), ("total_length_mm", "10501"), ("pieces", 3),
                           ("stock_count", 1), ("loss_mm", 14), ("offcut_mm", 7480),
                           ("baseline_revision", None), ("optimal", "false")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                build({**self.data, key: value})

    def test_reject_invalid_marks_quantities_and_laps(self):
        for table, key, value in (("rows", "mark", "B"), ("rows", "element_id", "11"),
                                  ("rows", "unit_mm", "3000"), ("rows", "cut_mm", 3000),
                                  ("groups", "pieces", 1), ("groups", "mass_kg", "0.986"),
                                  ("groups", "level", "T2"), ("changes", "mark", "A"),
                                  ("changes", "delta_mm", "1"), ("laps", "a", "B"),
                                  ("laps", "a", "missing"), ("laps", "overlap_mm", "0"),
                                  ("laps", "max_center_distance_mm", "15"),
                                  ("laps", "measured_center_distance_mm", "26")):
            data = deepcopy(self.data)
            data[table][0][key] = value
            with self.subTest(table=table, key=key, value=value), self.assertRaises(ValueError):
                build(data)
        self.data["changes"].pop()
        with self.assertRaisesRegex(ValueError, "BBS_MISSING_CHANGE"):
            build(self.data)

    def test_reject_crossed_cuts_missing_marks_grade_or_stock_imbalance(self):
        for key, value in (("marks", ["A", "B"]), ("marks", ["A", "X", "A"]),
                           ("grade", "CB240"), ("diameter_mm", "8"), ("cuts_mm", [3001, 3001, 2000]),
                           ("loss_mm", 6), ("offcut_mm", 990)):
            data = deepcopy(self.data)
            data["patterns"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                build(data)
