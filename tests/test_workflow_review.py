"""Review synthetic snapshots via runtime.run and read the resulting report pages."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from servers import runtime
from servers.storage import Project


CAD = "cad_review_layers"
RVT = "revit_review_parameters"


def layer(name, color=3):
    return dict(name=name, color_index=color, is_locked=False, is_frozen=False, is_off=False)


def element(key, *values, category="Walls"):
    return dict(element_id=key, category=category,
                parameters=[dict(name="Mark", value=value) for value in values])


def request(name, records):
    if name == CAD:
        return dict(source="A-101", revision="P03", layers=records, rules=[layer("A-WALL")])
    return dict(source="ARC-M01", revision="R07", elements=records,
                rules=[dict(category="Walls", name="Mark", allowed_values=["W1"])])


class WorkflowReview(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory(prefix=".test-")
        self.addCleanup(work.cleanup)
        self.ctx = Project(work.name, mode="read_only")

    def check_review(self, name, args, counts):
        result = runtime.run(self.ctx, name, args)
        self.assertEqual((result["source"], result["revision"]), (args["source"], args["revision"]))
        self.assertTrue(result["scope"].strip())
        self.assertEqual((result["received"], result["reviewed"], result["skipped"]), counts)
        self.assertEqual(result["received"], result["reviewed"] + result["skipped"])
        # A single row per page exercises both the cursor and empty-report behavior.
        rows, cursor = [], None
        for _ in range(result["findings"] + 1):
            page = runtime.run(self.ctx, "read_report",
                               dict(report_id=result["report_id"], cursor=cursor, limit=1))
            rows.extend(page["rows"])
            cursor = page["next_cursor"]
            if cursor is None:
                break
        self.assertIsNone(cursor)
        self.assertEqual(result["findings"], len(rows))
        self.assertEqual(result["warnings"], sum(r["outcome"] == "warning" for r in rows))
        return [r["rule"] for r in rows]

    def test_layer_matches_ignore_case_without_double_counting_duplicates(self):
        args = request(CAD, [layer("a-wall", 1), layer("A-GRID"), layer("a-grid"),
                             layer("0"), layer("A-DIM")])
        args["rules"].extend([layer("A-GRID"), layer("A-DIM", 1), layer("a-dim", 2)])
        rules = self.check_review(CAD, args, (5, 1, 4))
        self.assertCountEqual(rules, ["LAYER_ACI", "LAYER_DUPLICATE", "LAYER_DUPLICATE_RULE",
                                      "LAYER_UNLISTED"])

    def test_parameter_duplicates_and_nonmatching_categories(self):
        args = request(RVT, [element("1", "W1"), element("2"), element("2", "W1"),
                             element("3", "W1", "W1"), element("4", category="Doors"),
                             element("5", "W2")])
        rules = self.check_review(RVT, args, (6, 3, 3))
        self.assertCountEqual(rules, ["duplicate_element", "parameter_ambiguous", "parameter_not_allowed"])
        only_doors = request(RVT, [element("7", "D1", category="Doors")])
        self.assertIn("category_not_seen", self.check_review(RVT, only_doors, (1, 0, 1)))

    def test_empty_snapshots_still_surface_unchecked_rules(self):
        for name, missing in [(CAD, "LAYER_MISSING"), (RVT, "category_not_seen")]:
            with self.subTest(name=name):
                self.assertIn(missing, self.check_review(name, request(name, []), (0, 0, 0)))

    def test_clean_snapshots_have_readable_empty_reports(self):
        for name, record in [(CAD, layer("a-wall")), (RVT, element("10", "W1"))]:
            with self.subTest(name=name):
                self.assertEqual(self.check_review(name, request(name, [record]), (1, 1, 0)), [])

    def test_mock_disables_reviews_and_paths_are_not_document_ids(self):
        mock = Project(self.ctx.root, mode="mock_mode")
        for name, record in [(CAD, layer("A-WALL")), (RVT, element("9", "W1"))]:
            args = request(name, [record])
            self.assertNotIn(name, runtime.enabled(mock))
            with self.assertRaisesRegex(ValueError, "TOOL_NOT_ENABLED"):
                runtime.run(mock, name, args)
            for key in ("source", "revision"):
                for path in (r"C:\demo\A.dwg", "C:/demo/A.rvt", "/tmp/a", "../a", "https://cde.invalid/a"):
                    with self.subTest(name=name, field=key, path=path), self.assertRaises(ValueError):
                        runtime.run(self.ctx, name, {**args, key: path})
            with self.assertRaises(ValueError):
                runtime.run(self.ctx, name, {**args, "rules": []})
