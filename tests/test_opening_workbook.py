"""Round-trip the opening report in memory with fictional cuts and BOQ deductions."""
from copy import deepcopy
from importlib.util import find_spec
from io import BytesIO
import unittest
from zipfile import ZipFile

from examples.lots import workbook
from examples.lots.opening_workbook import build
from examples.lots.revit_trial import trial_case


def sample():
    result = trial_case()["output"]
    solid, host = result["revit"]["checked_ids"]
    door = "9223372036854775807"
    result["source"] = "DEMO-OPENINGS"
    result["inserts"] = [
        dict(host_id=host, insert_id=door, kind="door", width_mm=900, height_mm=2100,
             x_mm=200, y_mm=0),
        dict(host_id=host, insert_id="7001", kind="opening", width_mm=400, height_mm=300,
             x_mm=1800, y_mm=1250)]
    # Only the door is deducted. Reverse the wall order relative to checked_ids.
    result["reconciliation"] = [
        dict(wall_id=host, gross_m2="13.44", gross_m3="2.688", openings_m2="2.01",
             deducted_m2="1.89", physical_m2="11.43", physical_m3="2.286", boq_m2="11.55",
             boq_m3="2.31", difference_m2="0.12", difference_m3="0.024", deducted_ids=[door]),
        dict(wall_id=solid, gross_m2="15.6", gross_m3="2.1606", openings_m2="0",
             deducted_m2="0", physical_m2="15.6", physical_m3="2.1606", boq_m2="15.6",
             boq_m3="2.1606", difference_m2="0", difference_m3="0", deducted_ids=[])]
    result["revit"]["measurements"][1].update(area_m2="11.43", volume_m3="2.286", opening_count=2)
    result["quantities"][1].update(net_m2="11.55", net_m3="2.31")
    result["cost"]["lines"][1].update(quantity="2.31", amount_vnd="3465000")
    result["cost"].update(subtotal_vnd="7365000", total_vnd="7365000")
    return result


def reopen(raw):
    from openpyxl import load_workbook

    return load_workbook(BytesIO(raw), data_only=False)


@unittest.skipUnless(find_spec("openpyxl"), "Requires the Excel extra")
class OpeningWorkbook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = sample()

    def setUp(self):
        self.data = deepcopy(self.fixture)

    def test_reproducible_bytes_and_unchanged_input(self):
        raw = build(self.data)
        self.assertEqual(self.data, self.fixture)
        self.assertEqual(raw, build(self.fixture))
        with ZipFile(BytesIO(raw)) as archive:
            self.assertEqual(archive.namelist(), sorted(archive.namelist()))
            self.assertEqual({member.date_time for member in archive.infolist()}, {(1980, 1, 1, 0, 0, 0)})
            self.assertEqual(archive.read("docProps/core.xml").count(b"2000-01-01T00:00:00"), 2)

    def test_four_original_tables_and_two_filterable_drafts(self):
        base = reopen(workbook.build(self.data))
        book = reopen(build(self.data))
        self.assertEqual(book.sheetnames, base.sheetnames + ["Cửa và lỗ mở", "Đối soát khối lượng"])
        for old in base:
            self.assertEqual(list(book[old.title].values)[7:], list(old.values)[7:])
        self.assertNotIn("tường đặc", book["Đọc từ Revit"]["B2"].value)
        for sheet in book:
            self.assertIn("bản nháp mẫu", sheet["B2"].value)
            self.assertEqual(sheet["B5"].value, base.active["B5"].value)
            self.assertIn("Không dùng để nghiệm thu hoặc thanh toán", sheet["B6"].value)
            self.assertEqual(sheet.auto_filter.ref, "B8:" + sheet.cell(
                sheet.max_row, sheet.max_column).coordinate)
        self.assertEqual(book["Cửa và lỗ mở"].freeze_panes, "A9")
        self.assertEqual(book["Đối soát khối lượng"].freeze_panes, "C9")

    def test_id_dimensions_position_and_deduction_survive_reordering(self):
        self.data["inserts"].reverse()
        sheet = reopen(build(self.data))["Cửa và lỗ mở"]
        self.assertEqual([cell.value for cell in sheet[9][1:]],
                         ["301590", "7001", "Lỗ mở", 400, 300, 1800, 1250, "Không"])
        self.assertEqual([cell.value for cell in sheet[10][1:]],
                         ["301590", "9223372036854775807", "Cửa", 900, 2100, 200, 0, "Có"])
        self.assertTrue(all("(mm)" in sheet[col + "8"].value for col in "EFGH"))
        self.assertTrue(all(sheet[col + "10"].data_type == "s" for col in "BC"))

    def test_physical_and_boq_area_volume_and_differences(self):
        book = reopen(build(self.data))
        sheet = book["Đối soát khối lượng"]
        self.assertEqual([cell.value for cell in sheet[8][6:12]],
                         ["Vật lý (m²)", "Vật lý (m³)", "BOQ (m²)", "BOQ (m³)",
                          "Chênh lệch (m²)", "Chênh lệch (m³)"])
        self.assertEqual([cell.value for cell in sheet[9][1:]],
                         ["301589", 15.6, 2.1606, 0, 0, 15.6, 2.1606, 15.6, 2.1606, 0, 0, None])
        self.assertEqual([cell.value for cell in sheet[10][1:]],
                         ["301590", 13.44, 2.688, 2.01, 1.89, 11.43, 2.286, 11.55, 2.31,
                          0.12, 0.024, "9223372036854775807"])
        for old, new in (("C", "G"), ("D", "H")):
            self.assertEqual(book["Đọc từ Revit"][old + "10"].value, sheet[new + "10"].value)
        self.assertEqual(book.active["L10"].value, sheet["J10"].value)

    def test_keep_fine_and_overprecision_quantities(self):
        value = "123456.123456789012"
        self.data["reconciliation"][0].update(gross_m3=value, difference_m3="0.000000000001")
        sheet = reopen(build(self.data))["Đối soát khối lượng"]
        self.assertEqual(sheet["D10"].value, value)
        self.assertEqual(sheet["L10"].value, 1e-12)
        self.assertEqual(sheet["L10"].number_format, "#,##0.00##########")

    def test_formula_and_error_like_text_remain_literal_on_all_sheets(self):
        value = '=HYPERLINK("https://example.invalid","click")'
        self.data["inserts"][0]["insert_id"] = value
        self.data["inserts"][1]["insert_id"] = "#REF!"
        self.data["reconciliation"][0]["deducted_ids"] = [value]
        self.data["revit"]["bindings"][0]["boq_code"] = value
        raw = build(self.data)
        book = reopen(raw)
        for cell in (book["Đọc từ Revit"]["G9"], book["Cửa và lỗ mở"]["C9"],
                     book["Đối soát khối lượng"]["M10"]):
            self.assertEqual(cell.value, value)
            self.assertIsNone(cell.hyperlink)
        self.assertEqual(book["Cửa và lỗ mở"]["C10"].value, "#REF!")
        self.assertFalse(any(c.data_type in {"f", "e"} for sheet in book for row in sheet for c in row))
        with ZipFile(BytesIO(raw)) as archive:
            for path in archive.namelist():
                if path.endswith(".rels"):
                    self.assertNotIn(b'TargetMode="External"', archive.read(path))

    def test_unknown_and_duplicate_wall_or_insert_references_fail(self):
        for key, index, changes, error in [
            ("reconciliation", 0, dict(wall_id="99"), "LOT_RECONCILIATION_IDS"),
            ("reconciliation", 0, dict(wall_id="301589"), "DUPLICATE_WALL"),
            ("reconciliation", 1, dict(deducted_ids=["7001"]), "LOT_DEDUCTED_IDS"),
            ("reconciliation", 0, dict(deducted_ids=["7001", "7001"]), "LOT_DEDUCTED_IDS"),
            ("inserts", 1, dict(host_id="99"), "LOT_INSERT_IDS"),
            ("inserts", 0, dict(insert_id="7001"), "LOT_INSERT_IDS"),
        ]:
            with self.subTest(changes=changes):
                data = deepcopy(self.data)
                data[key][index].update(changes)
                with self.assertRaisesRegex(ValueError, error):
                    build(data)

    def test_base_draft_checks_are_retained(self):
        for flag in ("approved", "write_allowed"):
            with self.assertRaisesRegex(ValueError, "EXPECTED_DRAFT_LOT"):
                build({**self.data, flag: True})
