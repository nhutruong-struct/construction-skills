"""Role-package regressions and replay of the repository's real IFC/IDS fixture."""

from copy import deepcopy
from hashlib import sha256
from importlib.util import find_spec
import json
from pathlib import Path
import unittest

from examples.workbench.packages import WALLS, _source, cases
from servers import openbim, package_review, reviews
from servers.catalog import Schema
from servers.storage import encode, valid_id


RULES, TRACE, SHOP = "bim_rule_pack_review", "bim_requirements_trace", "shopdrawing_package_review"


class MemoryProject:
    """Use the project's bytes and report semantics without a filesystem database."""

    mode = "read_only"

    def __init__(self, assets):
        self.assets = {key: ("json", encode(value)) for key, value in assets.items()}
        self.reports = {}

    def read(self, key):
        if key not in self.assets:
            raise ValueError("ASSET_NOT_FOUND")
        return self.assets[key][1]

    def json(self, key):
        return json.loads(self.read(key))

    def inspect(self, key):
        digest = sha256(self.read(key)).hexdigest()
        return dict(revision=digest, sha256=digest, kind=self.assets[key][0])

    def rows(self, key):
        if key not in self.reports:
            raise ValueError("REPORT_NOT_FOUND")
        return deepcopy(self.reports[key])

    def report(self, rows):
        key = f"rep_{len(self.reports) + 1}"
        self.reports[key] = list(rows)
        return key


class PackageReviews(unittest.TestCase):
    def setUp(self):
        self.work = cases()

    def review(self, name, ctx=None):
        case = self.work[name]
        ctx = ctx or MemoryProject(case["assets"])
        before = deepcopy((ctx.assets, ctx.reports))
        out = package_review.review(name, case["args"], ctx)
        self.assertEqual((ctx.assets, ctx.reports), before)
        self.assertEqual(json.loads(encode(out)), out)
        for row in out["rows"]:
            valid_id(row["rule"])
            self.assertIn(row["outcome"], {"pass", "fail", "unknown", "warning", "info"})
            self.assertTrue(0 < len(row["subject"]) <= 512 and 0 < len(row["detail"]) <= 512)
        return out

    def test_examples_match_independently_counted_expected_values(self):
        self.assertEqual(set(self.work), set(package_review.contracts()))
        for name, example in self.work.items():
            with self.subTest(name=name):
                _, _, schema = package_review.contracts()[name]
                Schema.check_schema(schema)
                self.assertEqual(set(schema["required"]), set(schema["properties"]))
                self.assertIs(schema["additionalProperties"], False)
                summary = self.review(name)["summary"]
                self.assertEqual({key: summary[key] for key in example["expect"]}, example["expect"])

    def test_keys_reject_paths_and_unknown_arguments(self):
        case = self.work[RULES]
        with self.assertRaisesRegex(ValueError, "rules_id"):
            package_review.review(RULES, dict(case["args"], rules_id="../unsafe.json"), None)
        with self.assertRaisesRegex(ValueError, "additionalProperties"):
            package_review.review(RULES, dict(case["args"], import_path="demo.json"), None)

    @unittest.skipUnless(find_spec("ifcopenshell") and find_spec("ifctester"), "optional IFC/IDS libraries")
    def test_real_ids_failure_rows_and_ifc_property_observations(self):
        from ifcopenshell.util.element import get_pset

        case = self.work[RULES]
        directory = Path(__file__).resolve().parents[1] / "examples" / "openbim"
        raw = (directory / "walls.ifc").read_bytes()
        ids = (directory / "walls.ids").read_bytes()
        ctx = MemoryProject(case["assets"])
        ctx.assets.update(walls=("ifc", raw), w01=("ids", ids))
        result = openbim.run("ifc_validate_ids", dict(model_id="walls", ids_id="w01"), ctx)
        self.assertEqual((result["checked"], result["failed"], result["skipped"]), (12, 2, 0))
        by_guid = {entry["subject"]: entry for entry in ctx.rows(result["report_id"])}
        walls = {item.GlobalId: item for item in openbim._model(raw).by_type("IfcWall")}
        self.assertEqual(set(walls), set(WALLS))
        run = case["assets"]["demo-wall-qa-m02"]
        for observation in run["checks"]:
            guid = observation["object_id"]
            real_value = get_pset(walls[guid], "Pset_WallCommon", "FireRating")
            observation["value"] = real_value
            observation["state"] = "missing" if real_value is None else "observed"
            observation["source"] = dict(asset_id="walls", revision="M02", locator=guid, digest=sha256(raw).hexdigest())
            if guid in by_guid:
                observation["report"] = dict(report_id=result["report_id"], rule="W01", subject=guid)
        ctx.assets["demo-wall-qa-m02"] = ("json", encode(run))
        review = self.review(RULES, ctx)
        failures = [item for item in review["rows"] if item["outcome"] == "fail"]
        self.assertEqual({item["subject"] for item in failures}, set(by_guid))
        self.assertEqual([item["actual"] for item in failures], [None, ""])
        self.assertEqual(review["summary"]["checked"], 12)

    def test_rule_wrong_library_or_schema_does_not_fall_back_to_pass(self):
        case = self.work[RULES]
        for field, bad in (("schema", "IFC2X3"), ("library_version", "L01"), ("model_revision", "M01")):
            with self.subTest(field=field):
                run = case["assets"]["demo-wall-qa-m02"]
                old, run[field] = run[field], bad
                summary = self.review(RULES)["summary"]
                self.assertEqual((summary["checked"], summary["unknown"], summary["invalid_current_runs"]), (0, 12, 1))
                run[field] = old

    def test_duplicate_ifc_ids_and_duplicate_check_deny_credit(self):
        assets = self.work[RULES]["assets"]
        scope = assets["demo-wall-scope"]
        scope["objects"].append(deepcopy(scope["objects"][0]))
        run = assets["demo-wall-qa-m02"]
        run["checks"].append(deepcopy(run["checks"][1]))
        result = self.review(RULES)
        self.assertEqual(result["summary"]["identity_issues"], 1)
        self.assertEqual(result["summary"]["unknown"], 2)
        outcomes = {(r["subject"], r["rule"]): r["outcome"] for r in result["rows"]}
        self.assertEqual((outcomes[(WALLS[0], "W01")], outcomes[(WALLS[1], "W01")]), ("unknown", "unknown"))

    def test_missing_coverage_and_incomplete_scope_do_not_imply_resolved(self):
        assets = self.work[RULES]["assets"]
        assets["demo-wall-scope"]["complete"] = False
        assets["demo-wall-qa-m02"]["checks"].pop(9)
        result = self.review(RULES)["summary"]
        self.assertFalse(result["scope_complete"])
        self.assertEqual((result["resolved_failures"], result["unknown"], result["left_scope_checks"]), (0, 1, 0))

    def test_exception_must_have_matching_rule_version_and_unexpired_source(self):
        assets = self.work[RULES]["assets"]
        rules = assets["demo-wall-rules"]
        rules["exceptions"].append(dict(rule_id="W01", rule_version="1", object_id=WALLS[10],
                                        reason="Phạm vi ngoại lệ thí điểm", owner="BIM Manager", expires="2026-07-24",
                                        source=rules["rules"][0]["source"]))
        accepted = self.review(RULES)
        self.assertEqual((accepted["summary"]["excepted"], accepted["summary"]["failed"]), (1, 1))
        rules["exceptions"][0]["expires"] = "2026-07-23"
        expired = self.review(RULES)
        self.assertEqual((expired["summary"]["excepted"], expired["summary"]["failed"]), (0, 2))
        self.assertIn("RULE_EXCEPTION_INVALID", {r["rule"] for r in expired["rows"]})

    def test_conflicting_rules_and_revit_guid_are_explicit(self):
        assets = self.work[RULES]["assets"]
        rules = assets["demo-wall-rules"]["rules"]
        rules.append(dict(rules[0], id="W02", test="forbidden"))
        self.assertEqual(self.review(RULES)["summary"]["invalid_rules"], 2)
        rules.pop()
        scope = assets["demo-wall-scope"]
        scope["schema"], scope["changed_families"] = "REVIT", ["Basic Wall"]
        for element in scope["objects"][:3]:
            element["family"] = "Basic Wall"
        rules[0]["guid"] = "12345678-1111-2222-3333-123456789abc"
        for key in ("demo-wall-qa-m01", "demo-wall-qa-m02"):
            assets[key]["schema"] = "REVIT"
        checks = assets["demo-wall-qa-m02"]["checks"]
        checks[1]["metadata"]["guid"] = "12345678-9999-2222-3333-123456789abc"
        result = self.review(RULES)
        self.assertEqual(result["data"]["library_object_ids"], sorted(WALLS[:3]))
        outcomes = {r["subject"]: r["outcome"] for r in result["rows"] if r["rule"] == "W01"}
        self.assertEqual((outcomes[WALLS[0]], outcomes[WALLS[1]]), ("unknown", "fail"))

    def test_requirement_source_must_exist_at_the_declared_digest(self):
        case = self.work[TRACE]
        case["assets"]["demo-eir-delivery-r02"]["sample"] = "Tệp thay đổi sau khi lập liên kết"
        summary = self.review(TRACE)["summary"]
        self.assertEqual((summary["supported"], summary["insufficient"], summary["pending"]), (0, 5, 8))

    def test_requirement_needs_a_distinct_locator_for_reused_source(self):
        assets = self.work[TRACE]["assets"]
        links = assets["demo-eir-evidence"]["links"]
        links[1]["source"]["locator"] = links[0]["source"]["locator"]
        self.assertEqual(self.review(TRACE)["summary"]["supported"], 3)

    def _refresh_confirmations(self, key):
        assets = self.work[TRACE]["assets"]
        links = assets["demo-eir-evidence"]["links"]
        for link in links:
            source = link["source"]
            if source["asset_id"] == key:
                link["source"] = _source(assets, key, source["revision"], source["locator"])

    def test_requirement_source_must_confirm_scope_milestone_revision_and_requirement(self):
        key = "demo-eir-delivery-r02"
        for field, foreign, expected_supported in (("scope", "PILOT-C", 0), ("milestone", "M1", 0),
                                                    ("revision", "R04", 0), ("requirement_id", "EIR-06", 4)):
            with self.subTest(field=field):
                self.work = cases()
                source = self.work[TRACE]["assets"][key]
                item = source["records"][0] if field == "requirement_id" else source
                item[field] = foreign
                self._refresh_confirmations(key)
                result = self.review(TRACE)
                self.assertEqual(result["summary"]["supported"], expected_supported)
                self.assertEqual(result["rows"][0]["evidence"][0]["state"], "unbound_source")

    def test_requirement_raw_report_alone_cannot_turn_missing_item_into_pass(self):
        assets = self.work[TRACE]["assets"]
        key = "unrelated-meeting"
        assets[key] = {"revision": "R02", "sample": "Biên bản ở khối A"}
        links = assets["demo-eir-evidence"]["links"]
        links.append(dict(links[0], id="EVD-06", requirement_id="EIR-06",
                          source=_source(assets, key, "R02", "Dòng 1"),
                          report=dict(report_id="rep_1", subject="fm", rule="HANDOVER")))
        ctx = MemoryProject(assets)
        ctx.report([dict(subject="fm", rule="HANDOVER", outcome="pass", detail="Kiểm khác khu và mốc.")])
        result = self.review(TRACE, ctx)
        self.assertEqual((result["summary"]["supported"], result["summary"]["insufficient"]), (5, 1))
        self.assertEqual(result["rows"][5]["evidence"][0]["state"], "unbound_source")

    def test_requirement_with_report_cannot_ignore_contradictory_result(self):
        assets = self.work[TRACE]["assets"]
        links = assets["demo-eir-evidence"]["links"]
        pointer = dict(report_id="rep_1", subject="fm", rule="HANDOVER")
        links[0]["report"] = pointer
        key = "demo-eir-delivery-r02"
        assets[key]["records"][0]["report"] = pointer
        self._refresh_confirmations(key)
        ctx = MemoryProject(assets)
        ctx.report([dict(subject="fm", rule="HANDOVER", outcome="fail", detail="Một trường bắt buộc thiếu.")])
        result = self.review(TRACE, ctx)
        self.assertEqual((result["summary"]["supported"], result["summary"]["conflicting"]), (4, 1))

    def test_requirement_trace_tracks_bound_source_attachment_and_report(self):
        case = self.work[TRACE]
        assets = case["assets"]
        assets["raw-delivery"] = {"sample": "Biên bản giao nộp có các dòng gốc"}
        pointer = dict(report_id="rep_1", subject="fm", rule="HANDOVER")
        assets["demo-eir-evidence"]["links"][0]["report"] = pointer
        key = "demo-eir-delivery-r02"
        assets[key]["records"][0].update(basis=_source(assets, "raw-delivery", "R02", "Mục FM"), report=pointer)
        self._refresh_confirmations(key)
        ctx = MemoryProject(assets)
        ctx.report([dict(subject="fm", rule="HANDOVER", outcome="pass", detail="Đã kiểm dòng FM.")])
        result = reviews.evaluate(ctx, TRACE, case["args"])
        self.assertEqual(result["summary"]["supported"], 5)
        sources = {item["id"]: item for item in result["trace"]["sources"]}
        self.assertEqual(sources["raw-delivery"]["sha256"], sha256(ctx.read("raw-delivery")).hexdigest())
        self.assertEqual(sources["rep_1"]["kind"], "report")
        self.assertTrue({key, "demo-eir-basis"} <= sources.keys())
        del ctx.assets["raw-delivery"]
        self.assertEqual(self.review(TRACE, ctx)["rows"][0]["evidence"][0]["state"], "unverified_basis")

    def test_requirement_no_criterion_is_a_named_item_to_clarify(self):
        case = self.work[TRACE]
        case["assets"]["demo-eir"]["requirements"][0]["criterion"] = None
        result = self.review(TRACE)
        self.assertEqual(result["summary"]["invalid_requirements"], 1)
        self.assertEqual(result["data"]["decision_items"][0]["requirement_id"], "EIR-01")

    def test_shop_segments_disagree_even_when_the_total_matches(self):
        result = self.review(SHOP)
        segments = [r for r in result["rows"] if r["rule"] == "SHOP_SEGMENT"]
        self.assertEqual([(r["delta"], r["outcome"]) for r in segments], [(2, "fail"), (-2, "fail")])
        total = next(r for r in result["rows"] if r["rule"] == "SHOP_CHAIN_TOTAL")
        self.assertEqual((total["actual"], total["expected"], total["unit"], total["outcome"]), (3000, 3000, "mm", "pass"))
        self.assertEqual({r["sheet_id"]: r["state"] for r in result["data"]["sheets"]},
                         {"S-05": "hold", "S-06": "ready_for_review"})
        self.assertFalse(result["data"]["issued"])

    def test_shop_decimal_meter_input_uses_inclusive_tolerance(self):
        assets = self.work[SHOP]["assets"]
        chain = assets["demo-shop-checks"]["dimensions"][0]
        chain.update(unit="m", tolerance=0.001, total_tolerance=0.001,
                     segments=[dict(id="X1", expected=1.2, actual=1.201), dict(id="X2", expected=1.8, actual=1.799)])
        self.assertEqual(self.review(SHOP)["summary"]["passed_segments"], 2)

    def test_shop_null_segment_is_never_counted_as_zero(self):
        chain = self.work[SHOP]["assets"]["demo-shop-checks"]["dimensions"][0]
        chain["segments"][1]["actual"] = None
        result = self.review(SHOP)
        self.assertEqual((result["summary"]["unknown_segments"], result["summary"]["unknown_totals"]), (1, 1))
        self.assertIsNone(next(row for row in result["rows"] if row["rule"] == "SHOP_CHAIN_TOTAL")["actual"])

    def test_stale_design_keeps_only_referencing_sheet_on_hold(self):
        assets = self.work[SHOP]["assets"]
        assets["demo-shop-register-r03"]["sheets"][1]["references"][0]["revision"] = "D02"
        out = self.review(SHOP)
        self.assertEqual(out["summary"]["ready_for_review"], 0)
        self.assertTrue(any(r["rule"] == "SHOP_REFERENCE" and r["subject"] == "S-06" and r["outcome"] == "fail"
                            for r in out["rows"]))

    def test_rfi_reply_keeps_sheet_on_hold_until_current_revision_is_checked(self):
        assets = self.work[SHOP]["assets"]
        rfi = assets["demo-shop-rfi"]["issues"][0]
        for segment in assets["demo-shop-checks"]["dimensions"][0]["segments"]:
            segment["actual"] = segment["expected"]
        rfi["status"] = "answered"
        self.assertEqual(self.review(SHOP)["summary"]["held_sheets"], 1)
        rfi["status"] = "resolved"
        rfi["resolution"] = dict(source=rfi["references"][0], checked_by="Chủ trì MEP", retest=None,
                                 covered_sheets=[dict(sheet="S-05", revision="R02")])
        self.assertEqual(self.review(SHOP)["summary"]["held_sheets"], 1)
        rfi["resolution"]["covered_sheets"][0]["revision"] = "R03"
        self.assertEqual(self.review(SHOP)["summary"]["ready_for_review"], 2)

    def test_shop_reports_duplicate_sheet_and_missing_cross_reference(self):
        assets = self.work[SHOP]["assets"]
        assets["demo-shop-register-r03"]["sheets"][1]["number"] = "s-05"
        assets["demo-shop-details"]["details"][0]["required_sheets"][0]["revision"] = "R02"
        rules = {r["rule"] for r in self.review(SHOP)["rows"] if r["outcome"] in {"unknown", "fail"}}
        self.assertTrue({"SHOP_SHEET_DUPLICATE", "SHOP_CROSS_REFERENCE"} <= rules)

    def test_shop_required_sheet_holds_only_its_dependents_until_rechecked(self):
        case = self.work[SHOP]
        assets = case["assets"]
        case["args"]["previous_register_id"] = None
        register = assets["demo-shop-register-r03"]["sheets"]
        s05, s06 = register
        details = assets["demo-shop-details"]["details"]
        details[0]["required_sheets"] = []
        for target_id in ("S-07", "S-08"):
            key = f"sheet-{target_id}"
            assets[key] = {"sample": target_id}
            register.append(dict(deepcopy(s06), id=target_id, number=target_id,
                                 source=_source(assets, key, "R01", target_id)))
        s07 = register[2]
        for sheet, target in ((s06, s05), (s07, s06)):
            detail_id = f"CT-{sheet['id']}"
            sheet["detail_ids"] = [detail_id]
            details.append(dict(id=detail_id, sheet=sheet["id"], sheet_revision=sheet["revision"],
                                object_id="M-105", source=sheet["source"], state="pass",
                                required_sheets=[dict(id=target["id"], revision=target["revision"])]))
        register.reverse()
        out = self.review(SHOP)
        self.assertEqual(out["summary"]["held_sheets"], 3)
        statuses = {r["subject"]: r["state"] for r in out["rows"] if r["rule"] == "SHOP_SHEET_STATUS"}
        self.assertEqual(statuses, {"S-05": "hold", "S-06": "hold", "S-07": "hold", "S-08": "ready_for_review"})
        cross_refs = [r for r in out["rows"] if r["rule"] == "SHOP_CROSS_REFERENCE"]
        self.assertEqual([(r["subject"], r["target_sheet"], r["outcome"]) for r in cross_refs],
                         [("S-07", "S-06", "unknown"), ("S-06", "S-05", "unknown")])
        for segment in assets["demo-shop-checks"]["dimensions"][0]["segments"]:
            segment["actual"] = segment["expected"]
        rfi = assets["demo-shop-rfi"]["issues"][0]
        rfi.update(status="resolved", resolution=dict(source=rfi["references"][0], checked_by="Chủ trì MEP", retest=None,
                                                     covered_sheets=[dict(sheet="S-05", revision="R03")]))
        self.assertEqual(self.review(SHOP)["summary"]["ready_for_review"], 4)

    def test_shop_trace_includes_draft_sheets_design_and_open_rfi_evidence(self):
        case = self.work[SHOP]
        ctx = MemoryProject(case["assets"])
        result = reviews.evaluate(ctx, SHOP, case["args"])
        sources = {item["id"]: item["sha256"] for item in result["trace"]["sources"]}
        self.assertTrue(result["data"]["rfis"][0]["references_verified"])
        for key in ("demo-shop-s05-r03", "demo-shop-s06-r01", "demo-shop-design", "demo-shop-structure"):
            self.assertEqual(sources[key], sha256(ctx.read(key)).hexdigest())


if __name__ == "__main__":
    unittest.main()
