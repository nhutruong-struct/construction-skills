"""Offline checks using only the synthetic Family and sheet example."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from servers.version import VERSION

from jsonschema import Draft202012Validator as Schema

from servers.revit_model_package import run, spec


class RevitModelPackage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = Path(__file__).resolve().parents[1] / "skills/revit-model-package"
        cls.case = json.loads((cls.folder / "examples/case.json").read_bytes())
        cls.inputs = Schema(spec()["inputSchema"])
        cls.outputs = Schema(spec()["outputSchema"])

    def setUp(self):
        self.data = deepcopy(self.case["input"])
        self.model = self.data["model"]
        self.layout = self.data["layout"]
        self.scope = self.data["scope"]
        self.family = self.model["types"][0]
        self.update, self.create = self.model["requests"]
        self.finish = self.update["parameters"].pop()
        self.sheet = self.layout["requests"][0]

    def review(self, *codes):
        self.inputs.validate(self.data)
        result = run(self.data)
        self.outputs.validate(result)
        self.assertEqual(result["status"], "hold" if codes else "draft")
        self.assertEqual({s["code"] for s in result["stops"]}, set(codes))
        self.assertFalse(result["write_allowed"])
        return result

    def test_example_exact_replay_and_no_mutation(self):
        case = self.case
        self.assertEqual(set(case), {"tool", "input", "output"})
        self.assertEqual(case["tool"], spec()["name"])
        self.assertEqual(case["tool"], "revit_model_package")
        args = deepcopy(case["input"])
        self.inputs.validate(args)
        result = run(args)
        self.outputs.validate(result)
        self.assertEqual(result, case["output"])
        self.assertEqual(result, run(args))
        self.assertEqual(result["stops"][0]["code"], "SHARED_TYPE")
        self.assertEqual(result["changes"][0]["parameters"][1]["target_id"], "301")
        result["changes"][0]["after"]["point_mm"]["x"] = -1
        result["sheets"][0]["existing"].clear()
        self.assertEqual(args, case["input"])

    def test_skill_package_uses_only_read_worker(self):
        from servers.catalog import package

        worker = dict(spec(), effect="read")
        entry, prompt = package(self.folder, {worker["name"]: worker})
        self.assertEqual(prompt, self.folder.name)
        self.assertEqual(entry["frontmatter"]["metadata"]["version"], VERSION)
        manifest = json.loads((self.folder / "skill.json").read_bytes())
        self.assertEqual(manifest["domain"], "revit")
        self.assertEqual(manifest["tools"], ["revit_model_package"])
        self.assertEqual(manifest["prompt"]["arguments"], ["scope"])

    def test_closed_bounded_schemas(self):
        def check(node):
            if isinstance(node, list):
                for child in node:
                    check(child)
            if not isinstance(node, dict):
                return
            self.assertNotIn("$ref", node)
            kind = node.get("type")
            if kind == "object":
                self.assertIs(node["additionalProperties"], False)
                self.assertCountEqual(node["required"], node["properties"])
            if kind == "array":
                self.assertGreater(node["maxItems"], 0)
            if kind == "string" and "enum" not in node:
                self.assertGreater(node["maxLength"], 0)
            if kind in ("number", "integer"):
                self.assertLess(node["minimum"], node["maximum"])
            for child in node.values():
                check(child)
        for validator in (self.inputs, self.outputs):
            Schema.check_schema(validator.schema)
            check(validator.schema)

    def test_combined_draft_with_instance_delta_and_legend(self):
        result = self.review()
        update, create = result["changes"]
        self.assertEqual(update["parameters"], [
            dict(key="Mark", binding="Instance", target_id="5101", before="D-01", after="D-501")])
        self.assertIsNone(create["before"])
        self.assertIsNone(create["parameters"][0]["before"])
        self.assertEqual(create["after"]["point_mm"]["x"], 5200)
        sheet, = result["sheets"]
        self.assertEqual(sheet["expected_viewports"], 3)
        self.assertEqual(sheet["proposed"][1]["name"], "Chú giải cửa")
        self.assertEqual(sheet["proposed"][0]["scale"], 100)
        self.assertGreaterEqual(len(result["post_checks"]), 3)

    def test_independent_scopes_and_empty_package(self):
        self.layout["requests"] = []
        self.scope.update(sheet_ids=[], view_ids=[])
        self.assertEqual(self.review()["sheets"], [])
        self.model["requests"] = []
        self.scope["element_ids"] = []
        with self.assertRaisesRegex(ValueError, "^EMPTY_PACKAGE$"):
            run(self.data)
        self.layout["requests"] = [self.sheet]
        self.scope.update(sheet_ids=["6101"], view_ids=["7201", "7202"])
        self.assertEqual(self.review()["changes"], [])

    def test_missing_and_extra_targets_and_partial_snapshot(self):
        self.scope.update(complete=False, element_ids=["5101", "M1"], sheet_ids=["S1"], view_ids=["7201"])
        result = self.review("INCOMPLETE_SNAPSHOT", "MISSING_REQUEST", "OUT_OF_SCOPE")
        self.assertEqual([s["target"] for s in result["stops"] if s["code"] == "OUT_OF_SCOPE"],
                         ["NEW-02", "6101", "7202"])

    def test_missing_type_family_and_unknown_level(self):
        self.model["types"] = []
        self.create["level_id"] = ""
        self.review("TYPE_MISSING", "FAMILY_MISSING", "LEVEL_MISSING", "PARAMETER_MISSING")

    def test_check_names_and_host_kind_and_level(self):
        self.create.update(family="Cửa khác", type_name="D02", host_id="")
        self.model["hosts"][0]["level_id"] = "106"
        self.review("FAMILY_MISMATCH", "TYPE_MISMATCH", "HOST_REQUIRED", "HOST_LEVEL")
        self.create.update(family=self.family["family"], type_name=self.family["name"], host_id="201")
        self.model["hosts"][0]["kind"] = "Floors"
        self.review("HOST_MISMATCH")
        self.family["host_kind"] = ""
        self.update["host_id"] = self.create["host_id"] = ""
        self.review("TYPE_OR_HOST_CHANGE")
        self.model["elements"][0]["host_id"] = ""
        self.review()

    def test_new_id_collision_and_missing_update(self):
        self.model["elements"][0]["id"] = "NEW-02"
        self.review("ELEMENT_EXISTS", "ELEMENT_MISSING", "INSTANCE_UNCLEAR")

    def test_duplicate_position_in_final_layout(self):
        self.create["point_mm"] = deepcopy(self.update["point_mm"])
        for _ in range(2):
            issue, = self.review("DUPLICATE_POSITION")["stops"]
            self.assertEqual(issue["target"], "NEW-02")
            self.assertIn("5101", issue["detail"])
            self.model["requests"].reverse()
        # The old location is available when the existing element moves.
        self.update["point_mm"]["x"] += 100
        self.review()
        self.model["requests"].remove(self.update)
        self.scope["element_ids"].remove("5101")
        self.review("DUPLICATE_POSITION")
        self.create["point_mm"]["z"] += 1
        self.review()

    def test_self_host_is_invalid_even_when_host_kind_matches(self):
        self.model["hosts"][0]["id"] = "5101"
        for row in [*self.model["elements"], *self.model["requests"]]:
            row["host_id"] = "5101"
        issue, = self.review("SELF_HOST")["stops"]
        self.assertEqual(issue["target"], "5101")

    def test_temporary_id_must_be_unique_across_document(self):
        for used in ("6101", "6102", "7201", "7301", "301", "105"):
            self.create["id"] = self.scope["element_ids"][1] = used
            with self.subTest(used=used):
                issue, = self.review("ID_COLLISION")["stops"]
                self.assertEqual(issue["target"], used)
        self.create["id"] = self.scope["element_ids"][1] = "201"
        self.review("ID_COLLISION", "SELF_HOST")
        self.create["id"] = self.scope["element_ids"][1] = "NEW-02"
        self.sheet.update(id="NEW-02", action="create", existing=[], number="A-503")
        self.scope["sheet_ids"] = ["NEW-02"]
        self.review("ID_COLLISION")

    def test_incomplete_existing_level_and_unknown_host(self):
        self.model["elements"][0]["level_id"] = ""
        self.create["host_id"] = "UNKNOWN"
        self.review("SOURCE_LEVEL", "HOST_MISMATCH")

    def test_inconsistent_type_values_in_same_batch(self):
        self.update["parameters"].append(self.finish)
        self.create["parameters"].append(dict(self.finish, value="Gỗ"))
        self.review("SHARED_TYPE", "TYPE_CONFLICT")
        self.model["requests"].reverse()
        self.review("SHARED_TYPE", "TYPE_CONFLICT")

    def test_single_type_usage_includes_new_instances(self):
        self.family["instance_count"] = 1
        self.update["parameters"].append(self.finish)
        self.review("SHARED_TYPE")
        self.model["requests"].pop()
        self.scope["element_ids"].pop()
        change = self.review()["changes"][0]["parameters"][1]
        self.assertEqual((change["target_id"], change["before"], change["after"]), ("301", "Gỗ", "Sơn trắng"))
        self.family["instance_count"] = -1
        self.review("TYPE_USAGE_UNKNOWN")
        self.family["instance_count"] = 0
        self.review("TYPE_COUNT")

    def test_same_key_on_two_bindings_and_unchanged_type(self):
        self.family["parameters"][1]["key"] = "Mark"
        self.update["parameters"].append(dict(key="Mark", binding="Type", value="Gỗ"))
        values = self.review()["changes"][0]["parameters"]
        self.assertEqual([p["target_id"] for p in values], ["5101", "301"])
        self.assertEqual([p["before"] for p in values], ["D-01", "Gỗ"])

    def test_wrong_binding_unknown_key_and_read_only(self):
        self.model["elements"][0]["parameters"][0]["writable"] = False
        self.update["parameters"].extend([dict(self.finish, binding="Instance"), dict(self.finish, key="Other")])
        self.review("READ_ONLY", "WRONG_BINDING", "PARAMETER_MISSING")

    def test_ambiguous_instance_and_definition_no_arbitrary_value(self):
        values = self.model["elements"][0]["parameters"]
        values.append(dict(values[0], value="D-02"))
        result = self.review("INSTANCE_UNCLEAR")
        self.assertIsNone(result["changes"][0]["parameters"][0]["before"])
        self.family["parameters"].append(deepcopy(self.family["parameters"][0]))
        self.review("AMBIGUOUS_PARAMETER")

    def test_missing_and_blank_values(self):
        self.create["parameters"].clear()
        self.update["parameters"][0]["value"] = "   "
        self.review("REQUIRED_VALUE", "BLANK_VALUE")
        self.family["parameters"][0]["value"] = "Mặc định"
        self.update["parameters"][0]["value"] = "0"
        self.review()
        self.model["elements"][0]["parameters"].clear()
        self.review("INSTANCE_UNCLEAR")
        self.update["parameters"].clear()
        self.review("REQUIRED_VALUE")

    def test_duplicate_number_existing_and_new_sheets(self):
        self.sheet["number"] = "a-502"
        self.review("DUPLICATE_SHEET", "SHEET_MISMATCH")
        self.sheet.update(action="create", number="A-503")
        self.review("SHEET_EXISTS")
        self.sheet.update(id="NEW-S1", existing=[])
        self.scope["sheet_ids"] = ["NEW-S1"]
        self.review()
        self.scope["sheet_ids"].append("NEW-S2")
        self.layout["requests"].append(dict(self.sheet, id="NEW-S2", number="a-503"))
        result = self.review("DUPLICATE_SHEET", "VIEW_REUSED")
        self.assertEqual([s["target"] for s in result["stops"] if s["code"] == "DUPLICATE_SHEET"],
                         ["NEW-S1", "NEW-S2"])

    def test_existing_placement_missing_geometry_and_blocked_view(self):
        self.layout["views"][0]["placed_on"] = ["6101"]
        self.layout["views"][1].update(kind="unavailable", placed_on=[])
        self.review("VIEW_REUSED", "MISSING_VIEWPORT", "VIEW_UNAVAILABLE")
        self.layout["views"].clear()
        result = self.review("VIEW_MISSING")
        self.assertIsNone(result["sheets"][0]["proposed"][0]["width_mm"])
        self.sheet["proposed"].clear()
        self.scope["view_ids"] = []
        self.review("NO_PLACEMENT")

    def test_legend_may_not_repeat_on_same_sheet(self):
        self.sheet["proposed"].append(dict(view_id="7202", x_mm=590, y_mm=150))
        self.review("VIEW_REUSED")
        self.sheet["proposed"].pop()
        self.sheet["existing"][0]["view_id"] = "7201"
        self.review("VIEW_REUSED")

    def test_overlap_with_existing_and_proposed_and_off_frame(self):
        first, second = self.sheet["proposed"]
        first.update(x_mm=199, y_mm=170)
        second.update(x_mm=290, y_mm=170)
        stops = self.review("OVERLAP", "OUTSIDE_FRAME")["stops"]
        self.assertTrue(any("7201" in s["detail"] and "7301" in s["detail"] for s in stops))
        self.assertTrue(any("7201" in s["detail"] and "7202" in s["detail"] for s in stops))

    def test_exact_decimal_edge_and_nonzero_frame_origin(self):
        self.sheet["frame"].update(x_mm=0.3, y_mm=-1, width_mm=0.4, height_mm=1)
        self.sheet["existing"] = []
        for view, point, x in zip(self.layout["views"], self.sheet["proposed"], (0.2, 0.4)):
            view.update(width_mm=0.2, height_mm=1)
            point.update(x_mm=x, y_mm=-1)
        self.review()
        self.sheet["proposed"][1]["x_mm"] = 0.3999
        self.review("OVERLAP")
        self.sheet["proposed"][1]["x_mm"] = 0.4001
        self.review("OUTSIDE_FRAME")

    def test_bad_input_raises_short_codes(self):
        for field, value in [
            ("source", "A..B"), ("source", "demo.rvt/extra"), ("revision", "X" * 65),
            ("revision", "R\n"), ("scope", None), ("execute", True),
        ]:
            with self.subTest(field=field, value=value), self.assertRaisesRegex(ValueError, "^[A-Z_]+$"):
                run({**self.data, field: value})
        for v in (None, True, "80", 0, -1, 10001, float("inf"), float("nan")):
            self.sheet["frame"]["width_mm"] = v
            with self.subTest(value=v), self.assertRaisesRegex(ValueError, "^INVALID_NUMBER$"):
                run(self.data)

    def test_strict_nested_fields_and_safe_size(self):
        for key, value in [("id", "abc\\def"), ("action", "delete"), ("command", "run"),
                           ("title", "<code>"), ("proposed", self.sheet["proposed"] * 4)]:
            bad = deepcopy(self.data)
            bad["layout"]["requests"][0][key] = value
            self.assertFalse(self.inputs.is_valid(bad))
            with self.assertRaisesRegex(ValueError, "^INVALID_"):
                run(bad)
        del self.update["point_mm"]["x"]
        with self.assertRaisesRegex(ValueError, "^INVALID_FIELDS$"):
            run(self.data)

    def test_duplicate_keys_and_empty_batch_rejected(self):
        for items, expected in [(self.scope["element_ids"], "DUPLICATE_SCOPE"),
                                (self.model["requests"], "DUPLICATE_ID"),
                                (self.layout["views"], "DUPLICATE_ID"),
                                (self.update["parameters"], "DUPLICATE_PARAMETER_REQUEST")]:
            items.append(deepcopy(items[0]))
            with self.assertRaisesRegex(ValueError, f"^{expected}$"):
                run(self.data)
            items.pop()
        with self.assertRaisesRegex(ValueError, "^INVALID_FIELDS$"):
            run({})

    def test_maximum_code_length_and_issue_limit(self):
        self.family.update(id="T" * 64, instance_count=10_000_000)
        for row in (self.create, self.update, self.model["elements"][0]):
            row["type_id"] = self.family["id"]
        self.finish["key"] = self.family["parameters"][1]["key"] = "A" * 96
        self.update["parameters"].append(self.finish)
        self.review("SHARED_TYPE")
        self.sheet["existing"] = [dict(self.sheet["existing"][0], view_id=str(i)) for i in range(24)]
        with self.assertRaisesRegex(ValueError, "^SPLIT_PACKAGE$"):
            run(self.data)
