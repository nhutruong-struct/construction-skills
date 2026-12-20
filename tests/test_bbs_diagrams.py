"""Check BBS diagrams and their native scatter-chart workbook XML."""
from importlib.util import find_spec
from io import BytesIO
import math
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from examples.lots.bbs_diagrams import _paths, append_diagrams
from examples.lots.bbs_profile import project
from examples.lots.bbs_workbook import _bytes


_NS = {
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "xdr": "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing",
}


class DiagramGeometry(unittest.TestCase):
    def test_sweeps_sample_the_correct_side_of_the_chord(self):
        for sweep, expected_y in ((0, 170), (1, 70)):
            with self.subTest(sweep=sweep):
                points, = _paths(f"M 140 120 A 50 50 0 0 {sweep} 240 120")
                self.assertEqual(points[0], (140, 120))
                self.assertEqual(points[-1], (240, 120))
                self.assertAlmostEqual(points[len(points) // 2][0], 190)
                self.assertAlmostEqual(points[len(points) // 2][1], expected_y)
                for x, y in points:
                    self.assertAlmostEqual(math.hypot(x - 190, y - 120), 50)

    def test_svg_radius_correction_and_shallow_arc(self):
        semicircle, shallow = _paths(
            "M 140 120 A 49.999999 49.999999 0 0 1 240 120 "
            "M 140 120 A 1000000000000 1000000000000 0 0 0 240 120"
        )
        self.assertAlmostEqual(semicircle[len(semicircle) // 2][1], 70)
        self.assertAlmostEqual(shallow[1][1] - 120, 1.25e-9, delta=1e-13)

    def test_large_arc_and_disconnected_strokes(self):
        first, second = _paths("M 140 190 A 80 80 0 1 1 240 190 M 250 140 L 320 140")
        center_y = 190 - math.sqrt(80**2 - 50**2)
        self.assertAlmostEqual(first[len(first) // 2][1], center_y - 80)
        self.assertEqual(second, [(250, 140), (320, 140)])


@unittest.skipUnless(find_spec("openpyxl"), "Requires the Excel extra")
class DiagramWorkbook(unittest.TestCase):
    def setUp(self):
        from openpyxl import Workbook

        self.book = Workbook()
        self.row = dict(mark="TH-01", shape="U", diameter_mm="16", profile="L100 A+90R25 L120",
                        unit_mm="259.27", cut_mm=260, quantity=3)
        self.result = dict(document="Mẫu dầm", revision="B01", rows=[self.row])
        self.diagram = project([dict(kind="line", a=[0, 0, 0], b=[100, 0, 0],
                                     mid=[50, 0, 0], length_mm="100")])

    def test_round_trip_retains_mark_profile_and_print_settings(self):
        from openpyxl import load_workbook

        append_diagrams(self.book, self.result, {"TH-01": self.diagram})
        book = load_workbook(BytesIO(_bytes(self.book)))
        self.assertEqual(book.sheetnames, ["Sheet", "Sơ đồ thanh"])
        sheet = book["Sơ đồ thanh"]
        self.assertIn("Mẫu dầm · Lần sửa B01", sheet["B2"].value)
        self.assertIn("TH-01", sheet["B5"].value)
        self.assertIn("259.27 mm", sheet["D6"].value)
        self.assertEqual(sheet["D8"].value, self.row["profile"])
        self.assertEqual(sheet["D8"].font.name, "Arial")
        self.assertFalse(sheet.sheet_view.showGridLines)
        self.assertEqual(sheet.print_title_rows, "$1:$4")
        self.assertIn("$A$1:$E$9", sheet.print_area)
        self.assertEqual(sheet.page_setup.orientation, "landscape")
        self.assertEqual(len(sheet._charts), 1)

    def test_literal_chart_series_preserve_aspect_labels_and_up_direction(self):
        diagram = dict(path="M 140 120 A 50 50 0 0 1 240 120 M 250 140 L 320 140",
                       labels=[dict(x=275, y=115, text="100")])
        append_diagrams(self.book, self.result, {"TH-01": diagram})
        with ZipFile(BytesIO(_bytes(self.book))) as archive:
            self.assertFalse(any(path.startswith("xl/media/") for path in archive.namelist()))
            chart = ET.fromstring(archive.read("xl/charts/chart1.xml"))
            drawing = ET.fromstring(archive.read("xl/drawings/drawing1.xml"))
        extent = drawing.find(".//xdr:ext", _NS)
        self.assertEqual(int(extent.get("cx")), 2 * int(extent.get("cy")))
        axes = chart.findall(".//c:valAx", _NS)
        self.assertEqual([axis.find("c:delete", _NS).get("val") for axis in axes], ["1", "1"])
        self.assertEqual([axis.find("c:scaling/c:max", _NS).get("val") for axis in axes], ["480", "240"])
        self.assertIsNone(chart.find(".//c:majorGridlines", _NS))
        self.assertIsNone(chart.find(".//c:f", _NS))
        series = chart.findall(".//c:scatterChart/c:ser", _NS)
        self.assertEqual(len(series), 3)
        ys = [float(node.text) for node in series[0].findall("c:yVal/c:numLit/c:pt/c:v", _NS)]
        self.assertEqual((ys[0], max(ys), ys[-1]), (120, 170, 120))
        self.assertEqual(series[2].findtext("c:tx/c:v", namespaces=_NS), "100")
        self.assertEqual(series[2].find("c:dLbls/c:showSerName", _NS).get("val"), "1")

    def test_text_cannot_become_excel_formulas(self):
        self.row.update(mark="=7788", profile="=1+2")
        append_diagrams(self.book, self.result, {"=7788": self.diagram})
        sheet = self.book["Sơ đồ thanh"]
        self.assertEqual(sheet["D8"].value, "=1+2")
        self.assertTrue(all(cell.data_type != "f" for row in sheet.iter_rows() for cell in row))

    def test_multiple_pages_keep_cards_together_in_bbs_order(self):
        rows = [dict(self.row, mark=mark) for mark in ("C", "A", "B")]
        self.result["rows"] = rows
        append_diagrams(self.book, self.result, {mark: self.diagram for mark in "ABC"})
        sheet = self.book["Sơ đồ thanh"]
        self.assertEqual([sheet[f"B{row}"].value.split()[1] for row in (5, 10, 15)], ["C", "A", "B"])
        self.assertEqual([page.id for page in sheet.row_breaks.brk], [14])

    def test_reject_missing_or_unrelated_mark_and_invalid_path_before_creating_sheet(self):
        for diagrams in ({}, {"OTHER": self.diagram}, {"TH-01": {"path": "L 0 1", "labels": []}}):
            with self.assertRaises(ValueError):
                append_diagrams(self.book, self.result, diagrams)
            self.assertEqual(self.book.sheetnames, ["Sheet"])
