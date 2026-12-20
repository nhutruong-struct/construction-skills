"""Check all six BIM handoffs on synthetic, read-only sources."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from examples.workbench import links_bim
from examples.workbench.trial import Samples
from servers import delivery_readiness, design_coordination, operations_review, package_review, reviews


WORKERS = {tool: module for module in (delivery_readiness, design_coordination, operations_review, package_review)
           for tool in module.contracts()}


def _review(name, case):
    ctx = reviews.Sources(Samples(case["assets"]))
    result = WORKERS[name].review(name, case["args"], ctx)
    return dict(result, trace=ctx.trace(name, case["args"]))


def _fixture_edit(tool, asset, edit):
    """Set up a different source before dispatch, keeping the trace check active."""
    original = links_bim._call

    def call(review, name, case):
        if name == tool:
            case = deepcopy(case)
            edit(case["assets"][asset])
        return original(review, name, case)

    return patch.object(links_bim, "_call", call)


def _wrong_fan(case):
    for side in ("before_id", "after_id"):
        case["assets"][case["args"][side]]["rows"][0].update(family="Pump", level="L8")


class BimHandoffs(unittest.TestCase):
    def test_one_requirement_change_with_unaffected_control(self):
        calls = []

        def review(name, case):
            self.assertEqual(case["expect"], {})
            doc = _review(name, deepcopy(case))
            self.assertTrue(doc["trace"]["sources"])
            calls.append((name, deepcopy(case["assets"]), doc))
            return doc

        route, = links_bim.run(review)
        self.assertEqual(route["id"], 5)
        self.assertEqual(route, json.loads(json.dumps(route, allow_nan=False)))
        self.assertEqual([name for name, _, _ in calls], [step["tool"] for step in route["steps"]] * 2)
        self.assertEqual([r["role"] for r in route["steps"]], [
            "vn-bim-consultant", "vn-bim-manager", "vn-bim-specialist", "vn-bim-modeler",
            "vn-bim-coordinator", "vn-facility-manager"])
        self.assertEqual(route["before"], dict(supported=2, packages_ready=3, missing_fields=0, verified_models=1,
                                               pairs_ready=1, issues_on_hold=0, affected_assets=0, held_orders=0,
                                               shift_handover=2))
        self.assertEqual(route["after"], dict(supported=1, packages_ready=2, missing_fields=1, verified_models=0,
                                              pairs_ready=0, issues_on_hold=8, affected_assets=1, held_orders=1,
                                              shift_handover=1))
        initial, modified = calls[0][1], calls[6][1]
        self.assertEqual({k for k in initial if initial[k] != modified[k]}, {"demo-eir"})
        old, new = initial["demo-eir"]["requirements"], modified["demo-eir"]["requirements"]
        self.assertEqual([a["id"] for a, b in zip(old, new) if a != b], ["EIR-04"])
        self.assertEqual(calls[7][2]["data"]["pending_packages"], ["P03"])
        self.assertEqual(calls[2][1]["fan-extract"], calls[8][1]["fan-extract"])
        result, = calls[8][2]["rows"]
        self.assertEqual((result["subject"], result["property"], result["actual"], result["expected"]),
                         ("AS-001", "asset_tag", None, ["TAG-001"]))
        self.assertEqual(result["model_revision"], "R02")
        self.assertEqual(result["rule_version"], "R03")
        self.assertFalse(calls[9][2]["summary"]["verified"])
        self.assertEqual(calls[10][2]["summary"]["models_ready"], 2)
        data = calls[11][2]["data"]
        affected, = data["affected_assets"]
        self.assertEqual((affected["asset_id"], affected["current_requirement"], affected["work_ids"]),
                         ("AS-001", "R03", ["WO-01"]))
        self.assertEqual([w["work_id"] for w in data["shift_handover"]], ["WO-02"])
        self.assertFalse(data["closed_by_tool"])

    def test_corrupt_delivery_unit_or_missing_asset_binding(self):
        with _fixture_edit("cde_check_delivery", "dl-evidence", lambda d: d["received"][2].update(unit="m")):
            with self.assertRaisesRegex(ValueError, "LINK_BIM_DELIVERY"):
                links_bim._route(_review, "R02")
        with _fixture_edit("cde_check_delivery", "dl-expected", lambda d: d["packages"][2].update(asset_id="AS-002")):
            with self.assertRaisesRegex(ValueError, "LINK_BIM_EXPECTED_ONE"):
                links_bim._route(_review, "R02")

    def test_unverified_observation_does_not_become_a_missing_property(self):
        for mutate in (lambda d: d.update(model_revision="R01"),
                       lambda d: d["checks"][0].update(state="unread"),
                       lambda d: d["checks"].append(deepcopy(d["checks"][0]))):
            with self.subTest(mutate=mutate), self.assertRaisesRegex(ValueError, "LINK_BIM_(OBSERVATION|TRACE)"):
                with _fixture_edit("bim_rule_pack_review", "fan-run", mutate):
                    links_bim._route(_review, "R03")

    def test_model_movement_or_mismatched_binding_blocks_order_without_eir_change(self):
        for edit in (dict(x=121001), dict(binding="type"), dict(complete=False)):
            with self.subTest(edit=edit):
                with _fixture_edit("revit_change_reconcile", "dc-fan-after", lambda d: d["rows"][0].update(edit)):
                    counts = links_bim._route(_review, "R02")
                self.assertEqual(counts["verified_models"], 0)
                self.assertEqual(counts["missing_fields"], 0)
                self.assertEqual((counts["pairs_ready"], counts["held_orders"]), (0, 1))

    def test_coordinate_error_holds_only_the_affected_order(self):
        def shift(doc):
            point = next(p for p in doc["rows"] if p["model_id"] == "MEP" and p["point_id"] == "M03")
            point["x"] += 30

        with _fixture_edit("bim_federation_preflight", "dc-offset-control", shift):
            counts = links_bim._route(_review, "R02")
        self.assertEqual((counts["verified_models"], counts["pairs_ready"], counts["issues_on_hold"]), (1, 0, 8))
        self.assertEqual((counts["held_orders"], counts["shift_handover"]), (1, 1))

    def test_register_needs_independent_evidence_even_with_valid_model(self):
        original = links_bim.operations.fm_case
        for edit in (dict(manual=None), dict(verified=False), dict(revision="R01")):
            def fm_case(*args, **kwargs):
                job = original(*args, **kwargs)
                job["assets"]["demo-workorders"]["assets"][0].update(edit)
                return job

            with self.subTest(edit=edit):
                with patch.object(links_bim.operations, "fm_case", fm_case):
                    counts = links_bim._route(_review, "R02")
                self.assertEqual((counts["verified_models"], counts["pairs_ready"]), (1, 1))
                self.assertEqual((counts["affected_assets"], counts["held_orders"]), (1, 1))

    def test_replaced_model_sources_are_stopped_before_federation(self):
        for external_copy in (True, False):
            received = []

            def review(name, case):
                received.append(name)
                if name == "revit_change_reconcile":
                    case = deepcopy(case) if external_copy else case
                    _wrong_fan(case)
                    doc = _review(name, case)
                    change, = doc["rows"]
                    self.assertEqual((change["outcome"], change["after_family"], change["after_level"]),
                                     ("pass", "Pump", "L8"))
                    return doc
                return _review(name, case)

            with self.subTest(external_copy=external_copy):
                with self.assertRaisesRegex(ValueError, "LINK_BIM_TRACE revit_change_reconcile"):
                    links_bim._route(review, "R02")
                self.assertEqual(received[-1], "revit_change_reconcile")

    def test_model_readback_must_identify_fan_level_type_and_exact_row(self):
        for edit in (dict(family="Pump", after_family="Pump"), dict(level="L8", after_level="L8"),
                     dict(type_id="P01", after_type="P01"),
                     dict(evidence="dc-fan-before@R01#2 | other-fan-after@R02#20 | dc-fan-ticket@R02#2")):
            def review(name, case):
                result = _review(name, case)
                if name == "revit_change_reconcile":
                    result["rows"][0].update(edit)
                return result

            with self.subTest(edit=edit), self.assertRaisesRegex(ValueError, "LINK_BIM_MODEL"):
                links_bim._route(review, "R02")

    def test_omitted_trace_sources_are_rejected_in_other_handoffs(self):
        for tool, asset in (("bim_requirements_trace", "demo-eir-basis"), ("cde_check_delivery", "dl-evidence"),
                            ("bim_rule_pack_review", "fan-scope"), ("bim_federation_preflight", "dc-offset-control"),
                            ("fm_workorder_review", "demo-workorders")):
            def review(name, case):
                if name == tool:
                    return_doc = _review(name, deepcopy(case))
                    return_doc["trace"]["sources"] = [source for source in return_doc["trace"]["sources"]
                                                      if source["id"] != asset]
                    return return_doc
                return _review(name, case)

            with self.subTest(tool=tool), self.assertRaisesRegex(ValueError, "LINK_BIM_TRACE " + tool):
                links_bim._route(review, "R02")


if __name__ == "__main__":
    unittest.main()
