"""End-to-end safeguards for the public 0.6.1 replay kit."""
import json
from types import SimpleNamespace
import unittest

from examples.field.regressions import fixture, report
from servers import runtime


class PatchChecks(unittest.TestCase):
    ctx = SimpleNamespace(mode="read_only")

    def test_report_is_repeatable_and_safe_to_publish(self):
        checks = json.loads(json.dumps(report(), allow_nan=False))
        self.assertEqual(checks, report())
        self.assertEqual(set(checks), {"wall", "raw", "boundary", "guid", "route"})
        for key, case in checks.items():
            with self.subTest(key=key):
                self.assertTrue(case["passed"])
                self.assertNotIn("error", case)
                self.assertNotIn("Users\\", json.dumps(case))
                self.assertNotIn("/home/", json.dumps(case))
        wall = checks["wall"]["output"]
        self.assertIn("details.boundingBox.max.x.excludes_end", wall["issues"])
        self.assertFalse(wall["gross_m3"] or wall["gross_m2"] or wall["write_allowed"])
        self.assertEqual(checks["boundary"]["output"]["perimeter_mm"], 15601)

    def test_full_lines_and_compact_lines_agree_for_both_years(self):
        for year in ("2024", "2025"):
            with self.subTest(year=year):
                name = "cad-" + year
                original, compact = fixture(name + "-raw"), fixture(name)
                for full, short in zip(original["entities"], compact["entities"], strict=True):
                    self.assertEqual(set(full) - set(short), {"color_index", "extents"})
                    self.assertEqual({k: full[k] for k in short}, short)
                run = runtime.run
                result = run(self.ctx, "cad_check_rectangle", original)
                self.assertEqual(result, run(self.ctx, "cad_check_rectangle", compact))
                self.assertFalse(result["write_allowed"])
                original["entities"][0]["extents"]["execute"] = True
                with self.assertRaises(ValueError):
                    run(self.ctx, "cad_check_rectangle", original)

    def test_case_does_not_change_the_clash_proposals(self):
        original = runtime.run(self.ctx, "navis_check_saved_clashes", fixture("navis-simulated"))
        altered = report()["guid"]["output"]
        for field in ("summary", "draft_topics", "groups"):
            self.assertEqual(altered[field], original[field])

    def test_route_respects_live_and_snapshot_in_one_context(self):
        readers = ["dwg_list_available_targets", "dwg_get_current_target",
                   "dwg_get_drawing_info", "dwg_query_entities"]
        options = dict(role_id="vn-bim-modeler", client_tools=readers + [
            "dwg_create_line", "revit_get_element_details", "revit_get_element_parameters"])
        live = runtime.run(self.ctx, "work_route", dict(
            options, statement="Kiểm tra hình chữ nhật CAD đang mở"))
        self.assertEqual((live["provider"], live["client_tools"]), ("AutoCADBridge", readers))
        self.assertEqual(live["tools"], ["cad_check_rectangle"])
        saved = runtime.run(self.ctx, "work_route", dict(
            options, statement="Kiểm tra tham số tường từ bản trích Revit"))
        self.assertEqual((saved["provider"], saved["client_tools"]), ("Hub", []))
        self.assertEqual(saved["tools"], ["revit_review_parameters", "read_report"])
