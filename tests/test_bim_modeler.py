"""Offline checks of the coaching contract, never attaching to Autodesk."""

from types import SimpleNamespace
import unittest

from jsonschema import ValidationError

from servers import bim_modeler as modeler
from servers.catalog import Schema


class BimModeler(unittest.TestCase):
    def setUp(self):
        self.cards = {card["step"]: card for card in modeler.workflow()}

    def call(self, step, *, mode="read_only", evidence=None, peers=(), tools=()):
        if evidence is None:
            evidence = [item["code"] for item in self.cards[step]["checklist"]]
        args = dict(step=step, client_tools=list(peers), evidence=evidence)
        spec, = modeler.specs(mode)
        Schema(spec["inputSchema"]).validate(args)
        result = modeler.run(SimpleNamespace(mode=mode), spec["name"], args, dict.fromkeys(tools))
        Schema(spec["outputSchema"]).validate(result)
        self.assertLessEqual(set(result["tools"]), set(peers) | set(tools))
        return result

    def test_six_steps_and_no_unearned_advancement(self):
        steps = ["handover", "preflight", "model", "verify", "publish", "handoff"]
        self.assertEqual(list(self.cards), steps)
        previous = []
        for i, step in enumerate(steps):
            with self.subTest(step=step):
                result = self.call(step)
                codes = [item["code"] for item in result["checklist"]]
                self.assertEqual(codes[:len(previous)], previous)
                self.assertGreater(len(codes), len(previous))
                self.assertEqual(result["status"], "ready")
                self.assertEqual(result["next_step"], (steps + [""])[i + 1])
                self.assertEqual(result["missing"], [])
                self.assertIn("BÀI TẬP GIẢ ĐỊNH", result["practice"])
                blocked = self.call(step, evidence=previous)
                self.assertEqual(blocked["status"], "blocked")
                self.assertEqual(blocked["missing"], codes[len(previous):])
                self.assertEqual(blocked["next_step"], step)
                self.assertEqual(blocked["guidance"].count("?"), 1)
                previous = codes
        previous.remove("source")
        result = self.call("handoff", evidence=previous)
        self.assertEqual(result["missing"], ["source"])
        self.assertEqual(result["next_step"], "handover")

    def test_revit_priority_and_exact_catalog_names(self):
        for prefix in ("", "mcp__RevitBridge__"):
            peers = [prefix + "revit_" + suffix for suffix in
                     ("list_available_targets", "get_current_target", "get_document_state",
                      "get_element_parameters", "survey_change_impact")]
            result = self.call("model", mode="plan_and_approve",
                               peers=peers + ["revit_send_code_to_revit", "revit_export_ifc"],
                               tools=["native_status", "revit_read", "native_propose", "ifc_index", "read_report"])
            self.assertEqual(result["route"], "RevitBridge")
            self.assertEqual(result["tools"], peers)

    def test_incomplete_peer_does_not_fall_back_to_hub_or_ifc(self):
        hub = ["native_status", "revit_read", "read_report"]
        for name in ("revit_get_element_parameters", "revit_create_line_based_element",
                     "mcp__RevitBridge__revit_export_ifc"):
            for tools in (hub, ["ifc_index"]):
                with self.subTest(peer=name, tools=tools):
                    result = self.call("model", peers=[name], tools=tools)
                    self.assertEqual(result["route"], "RevitBridge")
                    self.assertEqual(result["status"], "blocked")
                    self.assertEqual(result["next_step"], "model")
                    self.assertEqual(result["tools"], [])
        result = self.call("model", peers=["revit_read", "revit_query", "revit_review_parameters"], tools=hub)
        self.assertEqual(result["route"], "Hub")

    def test_offline_and_mock_modes(self):
        hub = ["native_status", "revit_read", "read_report"]
        result = self.call("preflight", tools=hub)
        self.assertEqual((result["route"], result["tools"]), ("Hub", hub))
        result = self.call("publish", peers=["mcp__unknown__revit_list_available_targets"],
                           tools=["inspect_asset", "ifc_index", "ifc_validate_ids", "read_report", "execute_plan"])
        self.assertEqual(result["route"], "IFC")
        self.assertEqual(result["tools"], ["inspect_asset", "ifc_index", "ifc_validate_ids", "read_report"])
        self.assertEqual(self.call("handoff")["route"], "manual")
        for step in self.cards:
            result = self.call(step, mode="mock_mode", evidence=[],
                               peers=["revit_list_available_targets"], tools=hub)
            self.assertEqual((result["route"], result["tools"], result["status"]), ("mock", [], "practice"))

    def test_unknown_or_repeated_evidence_cannot_grant_authority(self):
        spec, = modeler.specs("read_only")
        for key in ("inputSchema", "outputSchema"):
            Schema.check_schema(spec[key])
        schema = Schema(spec["inputSchema"])
        inputs = dict(step="handover", client_tools=[], evidence=[])
        for patch in ({"step": "run_code"}, {"evidence": ["ticket", "ticket"]},
                      {"evidence": ["allow_all"]}, {"approved": True}):
            with self.assertRaises(ValidationError):
                schema.validate({**inputs, **patch})
        self.cards["handover"]["checklist"].clear()
        self.assertEqual(self.call("handover", evidence=[])["missing"], ["ticket", "source"])


if __name__ == "__main__":
    unittest.main()
