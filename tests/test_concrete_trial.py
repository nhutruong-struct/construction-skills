"""Offline acceptance for two recorded states and the compiled read-only contract."""
from base64 import b64decode
from copy import deepcopy
from importlib.util import find_spec
from io import BytesIO
from types import SimpleNamespace
import unittest

from examples.lots.concrete_trial import public_concrete
from servers.catalog import load, ROOT
from servers.revit_concrete_review import NAME
from servers.runtime import run


class ConcreteTrial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proof = public_concrete()
        cls.a, cls.b = (cls.proof["revisions"][rev]["case"] for rev in ("A", "B"))

    def setUp(self):
        self.args = deepcopy(self.b["input"])

    def reject(self, code):
        with self.assertRaisesRegex(ValueError, code):
            run(SimpleNamespace(mode="read_only"), NAME, self.args)

    def test_published_skill_and_tool(self):
        self.assertEqual(load(ROOT / "skills/concrete-review/examples/case.json"), self.b)
        self.assertFalse(self.b["output"]["write_allowed"])
        self.assertEqual(self.b["output"]["status"], "review_required")

    def test_measured_totals_and_single_mark_change(self):
        a, b = self.a["output"], self.b["output"]
        self.assertEqual((a["concrete_m3"], a["formwork_m2"], a["total_vnd"]), ("7.218", "41.13", 21109500))
        self.assertEqual((b["concrete_m3"], b["formwork_m2"], b["total_vnd"]), ("7.938", "44.97", 23149500))
        self.assertEqual([r for r in b["changes"] if r["change"] != "unchanged"],
                         [dict(mark="S01", change="changed", delta_m3="0.72", delta_m2="3.84")])
        self.assertEqual({(i["wbs"], i["delay_days"]) for i in b["items"] if i["delay_days"]}, {("01.01", 2)})

    def test_only_charge_applicable_contact_faces(self):
        result = self.b["output"]
        self.assertEqual(len(result["contacts"]), 7)
        self.assertEqual({r["mark"]: r["contact_m2"] for r in result["rows"]},
                         dict(C01="0.18", C02="0.18", M01="0", M02="0", D01="0", S01="1.71"))

    def test_single_bars_are_unpriced(self):
        result = self.b["output"]
        self.assertEqual((result["total_length_mm"], result["total_mass_kg"]), ("11200", "17.456"))
        self.assertEqual({b["mark"] for b in result["bars"]}, {"C01"})
        self.args["bars"] = []
        empty = run(SimpleNamespace(mode="read_only"), NAME, self.args)
        self.assertEqual(empty["total_vnd"], result["total_vnd"])
        self.assertEqual((empty["steel_in_price"], empty["bars"]), ("excluded", []))

    def test_composite_material_not_accepted(self):
        for key in ("solid_m3", "volume_m3", "concrete_m3"):
            with self.subTest(key=key):
                self.args = deepcopy(self.b["input"])
                self.args["members"][-1][key] = "4.319"
                self.reject("MATERIAL_MISMATCH")

    def test_reject_repeated_face(self):
        faces = self.args["members"][0]["faces"]
        faces[0] = faces[1]
        self.reject("INCOMPLETE_CONCRETE_SHELL")

    def test_id_collision_with_bar_or_level(self):
        for k in ("type_id", "level"):
            self.args = deepcopy(self.b["input"])
            self.args["members"][-1][k] = self.args["bars"][0]["element_id"]
            self.reject("SOURCE_ID_COLLISION")

    def test_reject_swapped_category_and_inconsistent_type(self):
        self.args["members"][0]["kind"] = "beam"
        self.reject("CATEGORY_MISMATCH")
        self.args = deepcopy(self.b["input"])
        self.args["members"][0]["type_id"] = self.args["members"][1]["type_id"]
        self.reject("CATEGORY_MISMATCH")

    def test_reject_ambiguous_baseline(self):
        for rev in (None, "B"):
            self.args["baseline_revision"] = rev
            self.reject("BASELINE_REVISION")
        self.args["baseline_revision"], self.args["baseline"] = "A", []
        self.reject("BASELINE_REVISION")

    def test_reject_invalid_codes_and_unbounded_previous_rows(self):
        for key, value in (("boq", "BT.01\n"), ("wbs", "A "), ("boq", "=1+2")):
            self.args = deepcopy(self.b["input"])
            self.args["plan"][0][key] = value
            self.reject("INVALID_INPUT")
        self.args = deepcopy(self.b["input"])
        self.args["baseline"] *= 11
        self.reject("INVALID_INPUT")

    def test_check_revit_counts(self):
        receipt = self.proof["evidence"]
        self.assertEqual(receipt["check"]["returned"], 0)
        self.assertTrue(receipt["trial"]["rolledBack"])
        self.assertEqual(receipt["check"]["template_activity"], ["Create Storage"])
        self.assertEqual(receipt["check"]["outcome"], "committed")

    @unittest.skipUnless(find_spec("openpyxl"), "Optional spreadsheet reader")
    def test_downloaded_workbook(self):
        from openpyxl import load_workbook
        report = load_workbook(BytesIO(b64decode(self.proof["revisions"]["B"]["data"])))
        self.assertEqual(len(report.sheetnames), 7)
        self.assertEqual(report["Theo tầng"]["H11"].value, 23149500)
        self.assertEqual(report["Cốt thép"]["I13"].value, 17.456)
        self.assertIn("So với bản A", report["Thay đổi"]["B5"].value)
        self.assertFalse(any(c.data_type == "f" for sheet in report for row in sheet for c in row))
