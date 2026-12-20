"""Saved-clash MCP contract, tested on synthetic read_report pages only."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator

from servers import clash_bcf_review, navis_check_tool, verify_navis
from tests.test_verify_navis import REPORT, _example, _pages


class SavedClashTool(unittest.TestCase):
    def setUp(self):
        self.spec = navis_check_tool.spec()
        self.validate = Draft202012Validator(self.spec["inputSchema"])
        self.args = _example()
        self.args["report"] = dict(REPORT)
        self.args["pages"] = _pages(self.args.pop("rows"))
        self.args["labels"] = [dict(tag, result_id=key) for key, tag in self.args["labels"].items()]

    def test_schema_and_review(self):
        self.assertEqual(self.spec["name"], "navis_check_saved_clashes")
        self.assertEqual(self.spec["outputSchema"], clash_bcf_review.spec()["outputSchema"])
        for name in ("inputSchema", "outputSchema"):
            Draft202012Validator.check_schema(self.spec[name])
        self.validate.validate(self.args)
        before = deepcopy(self.args)
        output = navis_check_tool.run(self.args)
        self.assertEqual(self.args, before)
        Draft202012Validator(self.spec["outputSchema"]).validate(output)
        self.assertEqual(output, verify_navis.run(_example())["output"])
        self.assertFalse(output["scope_complete"])
        self.assertEqual(output["summary"]["close_candidate"], 0)
        self.assertEqual(len(output["draft_topics"]), 2)

    def test_counted_pages_reject_cursor_reuse_and_hidden_characters(self):
        parts = [part for page in self.args["pages"] for part in page["rows"]]
        pages = [dict(rows=parts[i:i+2], truncated=False, report_count=len(parts), stored_count=len(parts),
                      next_cursor=str(i) if i+2 < len(parts) else None) for i in range(0, len(parts), 2)]
        self.args["pages"] = pages
        self.validate.validate(self.args)
        self.assertEqual(len(navis_check_tool.run(self.args)["draft_topics"]), 2)
        for invalid in (pages[0]["next_cursor"], "hidden\n", " padded"):
            pages[1]["next_cursor"] = invalid
            with self.assertRaisesRegex(ValueError, "INVALID_PAGE_ORDER"):
                navis_check_tool.run(self.args)

    def test_simulated_report_accepts_uppercase_label(self):
        path = Path(__file__).resolve().parents[1] / "examples/field/navis-simulated.json"
        args = json.loads(path.read_bytes())
        expected = navis_check_tool.run(args)
        label = args["labels"][0]
        original = label["result_id"]
        label["result_id"] = original.upper()
        self.assertNotEqual(label["result_id"], original)
        self.validate.validate(args)
        before = deepcopy(args)
        output = navis_check_tool.run(args)
        self.assertEqual(args, before)
        self.assertEqual(output, expected)
        self.assertIn(original, output["draft_topics"][0]["result_ids"])
        self.assertEqual(output["summary"]["close_candidate"], 0)

    def test_missing_label_with_matching_count(self):
        self.args["labels"][0]["result_id"] = self.args["test_id"].upper()
        with self.assertRaisesRegex(ValueError, "INVALID_LABEL_MAP"):
            navis_check_tool.run(self.args)

    def test_no_duplicate_labels(self):
        label = self.args["labels"][0]
        for key in (label["result_id"], label["result_id"].upper()):
            duplicate = dict(label, result_id=key, storey="T03")
            with self.assertRaisesRegex(ValueError, "DUPLICATE_RESULT_LABEL"):
                navis_check_tool.run(dict(self.args, labels=[*self.args["labels"], duplicate]))

    def test_missing_page_or_wrong_count(self):
        with self.assertRaisesRegex(ValueError, "MISSING_PAGE"):
            navis_check_tool.run(dict(self.args, pages=self.args["pages"][:1]))
        with self.assertRaisesRegex(ValueError, "RESULT_COUNT_MISMATCH"):
            navis_check_tool.run(dict(self.args, report=dict(REPORT, count=3)))

    def test_reject_unverified_or_oversized_inputs(self):
        for change in (dict(execute=True), dict(distance_unit="auto"), dict(sign_convention=""),
                       dict(scope_complete=True), dict(report=dict(REPORT, count=101)),
                       dict(labels=[self.args["labels"][0]] * 101),
                       dict(labels=[dict(self.args["labels"][0], extra=1)]),
                       dict(previous_issues=[dict(self.args["previous_issues"][0], a="0" * 22)])):
            self.assertFalse(self.validate.is_valid(dict(self.args, **change)))
        self.args["pages"][0]["rows"][0]["detail"] = "x" * 481
        self.assertFalse(self.validate.is_valid(self.args))
