"""Check the shipped DXF example without opening CAD or writing any files."""
from copy import deepcopy
from importlib.util import find_spec
from io import StringIO
import json
from pathlib import Path
import unittest

from examples.trades.export_dxf import build
from servers.cad_shopdrawing import run


CASE = Path(__file__).resolve().parents[1] / "skills/cad-shopdrawing/examples/case.json"


@unittest.skipUnless(find_spec("ezdxf"), "requires ezdxf from requirements-phase1.txt")
class ExportDXF(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import ezdxf

        cls.case = json.loads(CASE.read_text(encoding="utf-8"))
        cls.data = build(deepcopy(cls.case))
        cls.doc = ezdxf.read(StringIO(cls.data.decode("utf-8")))

    def test_reproducible_metric_drawing(self):
        import ezdxf

        original = deepcopy(self.case)
        setting = ezdxf.options.write_fixed_meta_data_for_testing
        self.assertEqual(build(self.case), self.data)
        shipped = CASE.parents[3] / "examples/trades/samples/A-cad-shopdrawing.dxf"
        self.assertEqual(self.data, shipped.read_bytes())
        self.assertEqual(self.case, original)
        self.assertEqual(ezdxf.options.write_fixed_meta_data_for_testing, setting)
        self.assertEqual(self.doc.units, ezdxf.units.MM)
        audit = self.doc.audit()
        self.assertFalse(audit.errors)
        self.assertFalse(audit.fixes)

    def test_sheet_and_viewport_reproduce_paper_coordinates(self):
        sheet = self.doc.paperspace("DEMO")
        plan = self.case["output"]
        page = sheet.dxf_layout.dxf
        self.assertEqual((page.paper_width, page.paper_height), (420, 297))
        labels = " ".join(text.dxf.text for text in sheet.query("TEXT"))
        for value in ("DEMO", "KHÔNG DÙNG THI CÔNG", plan["source"], plan["revision"],
                      "1:20", "12.24 m²", "15.6 m"):
            self.assertIn(value, labels)
        self.assertTrue(sheet.query("LWPOLYLINE").first.closed)
        viewport, = (v for v in sheet.viewports() if v.dxf.id != 1)
        self.assertAlmostEqual(viewport.get_scale(), 1 / plan["paper"]["scale"])
        matrix = viewport.get_transformation_matrix()
        model = self.doc.modelspace()
        lines = list(model.query("LINE"))
        expected = {(d["code"], row["id"]): row for d in plan["details"] for row in d["lines"]}
        for line in lines:
            key = tuple(tag.value for tag in line.get_xdata("CS_DEMO"))
            row = expected.pop(key)
            self.assertEqual(line.dxf.layer, "CS-" + row["kind"].upper())
            self.assertAlmostEqual(line.dxf.start.distance(line.dxf.end), row["length_mm"], places=5)
            for end in ("start", "end"):
                projected = matrix.transform(line.dxf.get(end))
                self.assertAlmostEqual(projected.x, row[end]["x"], places=5)
                self.assertAlmostEqual(projected.y, row[end]["y"], places=5)
        self.assertFalse(expected)
        text, = model.query("TEXT")
        detail, = plan["details"]
        self.assertEqual(text.dxf.text, detail["code"])
        title = matrix.transform(text.dxf.align_point)
        self.assertAlmostEqual(title.x, detail["title_at"]["x"])
        self.assertAlmostEqual(title.y, detail["title_at"]["y"])

    def test_dimensions_measure_and_render_real_mm(self):
        dims = list(self.doc.modelspace().query("DIMENSION"))
        self.assertEqual(len(dims), 7)
        scale = self.case["output"]["paper"]["scale"]
        for chain in self.case["output"]["details"][0]["chains"]:
            for item in chain["parts"] + [chain["overall"]]:
                dim = dims.pop(0)
                self.assertEqual(dim.dxf.angle, 90 if chain["axis"] == "Y" else 0)
                self.assertAlmostEqual(dim.get_measurement(), item["measured_mm"])
                for attr, key in (("defpoint", "base"), ("defpoint2", "p1"), ("defpoint3", "p2")):
                    point = dim.dxf.get(attr)
                    self.assertAlmostEqual(point.x / scale, item[key]["x"])
                    self.assertAlmostEqual(point.y / scale, item[key]["y"])
                labels = dim.get_geometry_block().query("MTEXT")
                self.assertEqual([text.plain_text() for text in labels], [f"{item['measured_mm']:g}"])

    def test_rejects_stale_or_flagged_results(self):
        changed = deepcopy(self.case)
        changed["input"]["details"][0]["x"]["total_mm"] += 100
        with self.assertRaisesRegex(ValueError, "does not match"):
            build(changed)
        changed["output"] = run(changed["input"])
        with self.assertRaisesRegex(ValueError, "on hold"):
            build(changed)
