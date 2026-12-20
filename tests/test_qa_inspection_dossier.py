"""Synthetic one-lot checks. No Hub, live applications or project data."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from servers.version import VERSION

import yaml
from jsonschema import Draft202012Validator as Schema

from servers.qa_inspection_dossier import run, spec


EXAMPLE = Path(__file__).resolve().parents[1] / "skills/qa-inspection-dossier/examples/case.json"


class InspectionDossier(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        cls.inputs = Schema(spec()["inputSchema"])
        cls.outputs = Schema(spec()["outputSchema"])

    def setUp(self):
        self.data = deepcopy(self.case["input"])
        self.data["attachments"].append(dict(id="XN-04", revision="B", scope="T4-T01"))
        self.data["holds"][0].update(status="released", evidence="XN-04")
        self.data["ncrs"][0].update(status="closed", evidence="XN-04")

    def review(self, data, *codes):
        self.inputs.validate(data)
        result = run(data)
        self.outputs.validate(result)
        self.assertCountEqual([row["code"] for row in result["findings"]], codes)
        self.assertEqual(result["status"], "needs_action" if codes else "ready_for_review")
        return result["draft"]

    def test_example_replays_without_mutation(self):
        self.assertEqual(set(self.case), {"tool", "input", "output"})
        self.assertEqual(self.case["tool"], "qa_inspection_dossier")
        self.assertEqual(self.case["tool"], spec()["name"])
        data = deepcopy(self.case["input"])
        draft = self.review(data, "missing_attachment", "ncr_pending", "hold_pending")
        self.assertEqual(run(data), self.case["output"])
        self.assertEqual([row["status"] for row in draft["checks"]], ["consistent", "pending"])
        self.assertEqual([(f["subject"], f["owner"]) for f in self.case["output"]["findings"]],
                         [("XN-04", "QA-QC"), ("NCR-08", "DOI-01"), ("M2", "QA-QC")])
        draft["checks"][0]["rule"]["owner"] = "OTHER"
        self.assertEqual(data, self.case["input"])

    def test_bounded_closed_schemas(self):
        def check(node):
            if isinstance(node, list):
                for child in node:
                    check(child)
            if not isinstance(node, dict):
                return
            self.assertNotIn("$ref", node)
            if node.get("type") == "object":
                self.assertIs(node["additionalProperties"], False)
                self.assertCountEqual(node["required"], node["properties"])
            if node.get("type") == "array":
                self.assertLessEqual(node["minItems"], node["maxItems"])
            if node.get("type") == "string" and "enum" not in node:
                self.assertIn("maxLength", node)
            if node.get("type") == "number":
                self.assertLess(node["minimum"], node["maximum"])
            for child in node.values():
                check(child)

        for schema in (self.inputs.schema, self.outputs.schema):
            Schema.check_schema(schema)
            check(schema)
        self.assertTrue({"source", "revision"} <= set(self.inputs.schema["required"]))
        self.assertFalse(self.outputs.is_valid(dict(self.case["output"], status="approved")))

    def test_skill_and_prompt_match_the_tool(self):
        folder = EXAMPLE.parents[1]
        manifest = json.loads((folder / "skill.json").read_text(encoding="utf-8"))
        schema = folder.parents[1] / "schemas/skill.schema.json"
        Schema(json.loads(schema.read_text(encoding="utf-8"))).validate(manifest)
        header = yaml.safe_load((folder / "SKILL.md").read_text(encoding="utf-8").split("---")[1])
        self.assertEqual(header["metadata"]["version"], VERSION)
        self.assertEqual(header["name"], folder.name)
        self.assertEqual(header["metadata"]["domain"], "docs")
        self.assertEqual(manifest["domain"], "docs")
        self.assertEqual(manifest["tools"], [spec()["name"]])
        self.assertEqual(manifest["effect"], "read")
        self.assertEqual(manifest["prompt"]["name"], folder.name)
        self.assertEqual(manifest["prompt"]["arguments"], ["scope"])
        self.assertIn("{scope}", manifest["prompt"]["message"])

    def test_ready_is_only_for_human_review(self):
        draft = self.review(self.data)
        self.assertTrue(draft["title"].startswith("Dự thảo"))
        self.assertIn("người kiểm", draft["condition"])
        self.assertEqual(draft["reviewer"], self.data["reviewer"])
        self.assertEqual([r["status"] for r in draft["checks"]], ["consistent"] * 2)

    def test_empty_extract_is_not_readiness(self):
        data = dict(self.data, request=None, required_documents=[], attachments=[], checklist=[],
                    results=[], ncr_reviewed=False, ncrs=[], holds=[])
        draft = self.review(data, "missing_request", "missing_document_list",
                            "missing_checklist", "ncr_not_reviewed")
        self.assertIsNone(draft["request"])
        self.assertFalse(draft["checks"])
        self.review(dict(self.data, results=[]), "missing_result", "missing_result")

    def test_wrong_request_and_stale_evidence(self):
        self.data["request"].update(scope="L02", source="ITP-02", revision="R01")
        self.data["attachments"][1].update(scope="L02", revision="A")
        draft = self.review(self.data, "wrong_scope", "wrong_source", "wrong_revision",
                            "attachment_scope", "attachment_revision", "hold_evidence", "ncr_evidence")
        self.assertEqual(draft["request"]["revision"], "R01")
        self.assertEqual(draft["checks"][1]["status"], "pending")

    def test_itp_in_register_and_attachments_must_match_project_revision(self):
        source = self.data["source"]
        register = dict(id=source, revision="R01")
        attached = dict(register, scope=self.data["scope"])
        self.data["required_documents"].append(register)
        self.data["attachments"].append(attached)
        self.data["results"][0]["value"] = 999
        for expected, received, reason in (("R01", "R01", "itp_revision"),
                                           ("R01", "R02", "itp_revision"),
                                           ("R02", "R01", "attachment_revision")):
            with self.subTest(expected=expected, received=received):
                register["revision"], attached["revision"] = expected, received
                draft = self.review(self.data, reason)
                self.assertTrue(all(row["status"] == "pending" for row in draft["checks"]))
        attached["revision"] = self.data["revision"]
        self.review(self.data, "outside_limits")
        self.data["results"][0]["value"] = 2.5
        self.review(self.data)

    def test_missing_or_unlisted_attachments(self):
        self.data["attachments"][0]["id"] = "EXTRA"
        draft = self.review(self.data, "missing_attachment", "unlisted_attachment")
        self.assertTrue(all(row["status"] == "pending" for row in draft["checks"]))
        self.data["required_documents"].pop(0)
        self.review(self.data, "unlisted_attachment", "unlisted_document", "unlisted_document")

    def test_do_not_classify_measurements_from_another_lot_or_revision(self):
        for table, field, reason in [
            ("request", "scope", "wrong_scope"), ("request", "revision", "wrong_revision"),
            ("attachments", "scope", "attachment_scope"),
            ("attachments", "revision", "attachment_revision"),
        ]:
            with self.subTest(table=table, field=field):
                data = deepcopy(self.data)
                row = data["request"] if table == "request" else data["attachments"][0]
                row[field] = "OTHER"
                data["results"][0]["value"] = 999
                draft = self.review(data, reason)
                self.assertEqual(draft["checks"][0]["status"], "pending")
                self.assertEqual(draft["checks"][0]["result"]["value"], 999)

    def test_inclusive_project_bounds_and_single_sided_limits(self):
        for low, high, value, outside in [
            (-2.5, 2.5, -2.5, False), (0, 0, 0, False), (None, 0, -1, False),
            (0, None, 0.1, False), (None, 0, 0.01, True), (0, None, -0.01, True),
            (-1_000_000_000, 1_000_000_000, 1_000_000_000, False),
        ]:
            with self.subTest(low=low, high=high, value=value):
                self.data["checklist"][0].update(minimum=low, maximum=high)
                self.data["results"][0]["value"] = value
                self.review(self.data, *(["outside_limits"] if outside else []))

    def test_blank_and_conflicting_criteria(self):
        for updates, code in [
            (dict(criterion=""), "missing_criterion"), (dict(criterion="  "), "missing_criterion"),
            (dict(unit=""), "missing_limits"), (dict(minimum=None, maximum=None), "missing_limits"),
            (dict(minimum=8, maximum=3), "conflicting_limits"),
            (dict(kind="visual"), "conflicting_criterion"),
        ]:
            with self.subTest(updates=updates):
                data = deepcopy(self.data)
                data["checklist"][0].update(updates)
                draft = self.review(data, code)
                self.assertEqual(draft["checks"][0]["status"], "pending")

    def test_no_inferred_measurements_or_conversions(self):
        for index, updates, code in [
            (0, dict(unit="cm", value=100), "unit_mismatch"),
            (0, dict(unit="MM"), "unit_mismatch"),
            (0, dict(value=None), "missing_value"),
            (0, dict(observation="conforms"), "conflicting_result"),
            (0, dict(document="XN-04"), "wrong_document"),
            (1, dict(value=0), "conflicting_result"),
            (1, dict(observation="deviation"), "visual_deviation"),
            (1, dict(observation="pending"), "pending_result"),
        ]:
            with self.subTest(index=index, updates=updates):
                data = deepcopy(self.data)
                data["results"][index].update(updates)
                self.review(data, code)

    def test_hold_and_ncr_need_independent_evidence_and_review(self):
        self.review(dict(self.data, holds=[]), "hold_pending")
        self.review(dict(self.data, ncr_reviewed=False, ncrs=[]), "ncr_not_reviewed")
        self.review(dict(self.data, ncrs=[]))
        self.data["holds"][0]["evidence"] = ""
        self.data["ncrs"][0].update(scope="T4-T02", evidence="UNKNOWN")
        self.review(self.data, "hold_evidence", "ncr_scope", "ncr_evidence")
        self.data["ncrs"][0].update(status="open", scope="T4-T01", evidence="XN-04")
        self.review(self.data, "hold_evidence", "ncr_pending")

    def test_duplicate_or_conflicting_rows_have_no_winner(self):
        for table, changes, code in [
            ("checklist", dict(unit="m"), "duplicate_item"),
            ("results", dict(value=56), "duplicate_result"),
            ("attachments", dict(revision="X"), "duplicate_attachment"),
            ("required_documents", dict(revision="X"), "duplicate_requirement"),
            ("ncrs", dict(status="open"), "duplicate_ncr"),
            ("holds", dict(status="pending"), "duplicate_hold"),
        ]:
            with self.subTest(table=table):
                data = deepcopy(self.data)
                data[table].append(dict(data[table][0], **changes))
                for _ in range(2):
                    draft = self.review(data, code)
                    if table == "results":
                        self.assertIsNone(draft["checks"][0]["result"])
                    data[table].reverse()

    def test_unmatched_records_stay_visible(self):
        self.data["results"].append(dict(self.data["results"][0], item="M4"))
        self.data["holds"].append(dict(item="M1", status="pending", evidence=""))
        self.review(self.data, "unlisted_result", "unexpected_hold")

    def test_direct_calls_reject_invalid_shapes_codes_and_batches(self):
        invalid = [None, [], {}, dict(self.data, approved=True),
                   dict(self.data, checklist=self.data["checklist"] * 7),
                   dict(self.data, request=dict(self.data["request"], command="run")),
                   dict(self.data, ncr_reviewed=1), dict(self.data, holds={}),
                   dict(self.data, ncrs=[dict(self.data["ncrs"][0], status="accepted")])]
        for value in ("", " ", "../ITP", "C:\\temp", "A\nB", "A" * 49, "https://example", "=1+1"):
            invalid.append(dict(self.data, source=value))
            invalid.append(dict(self.data, revision=value))
        for data in invalid:
            with self.subTest(data_type=type(data)):
                self.assertFalse(self.inputs.is_valid(data))
                with self.assertRaisesRegex(ValueError, "^INVALID_QA_[A-Z]+$"):
                    run(data)

    def test_numbers_must_be_finite_json_numbers_within_bounds(self):
        for value in (True, "2.5", -1_000_000_001, 1e10, float("nan"), float("inf"), -float("inf")):
            for table, key in (("checklist", "minimum"), ("checklist", "maximum"), ("results", "value")):
                with self.subTest(table=table, value=value):
                    data = deepcopy(self.data)
                    data[table][0][key] = value
                    with self.assertRaisesRegex(ValueError, "^INVALID_QA_NUMBER$"):
                        run(data)
