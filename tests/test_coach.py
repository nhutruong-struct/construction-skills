"""Verify the conversation cards through the same contracts exposed by the MCP hub."""
import json
from types import SimpleNamespace
from importlib.util import find_spec
import unittest

from servers import coach, runtime
from servers.catalog import ROOT
from servers.ledger import headers
from servers.start import SKILLS, body

ROLES = json.loads((ROOT / "schemas/roles.json").read_bytes())["roles"]
STEPS = ("handover", "audit", "practice", "feedback", "draft", "verify", "handoff", "readiness")
READ = SimpleNamespace(mode="read_only")


class CoachCards(unittest.TestCase):
    def test_every_title_and_all_eight_steps(self):
        self.assertGreaterEqual(len(ROLES), 33)
        self.assertEqual(tuple(coach.FLOW), STEPS)
        enabled = runtime.registry(READ.mode)
        for role in ROLES:
            title = body(SKILLS / role).strip().splitlines()[0].removeprefix("# ")
            with self.subTest(role=role, step="start"):
                first = runtime.run(READ, "onboarding_start", {"statement": title})
                self.assertEqual((first["role_id"], first["step"]), (role, "handover"))
                self.assertEqual(first["role"], title)
                self.assertTrue(first["product"])
            for step in STEPS:
                with self.subTest(role=role, step=step):
                    card = runtime.run(READ, "onboarding_step", {"role_id": role, "step": step})
                    self.assertEqual((card["role_id"], card["status"], card["step"]), (role, "matched", step))
                    self.assertEqual(card["product"], first["product"])
                    self.assertTrue(card["message"].strip())
                    self.assertTrue(card["guide"].strip())
                    self.assertTrue(card["question"].strip().endswith("?"))
                    self.assertIn(role, card["skills"])
                    self.assertIn(coach.FLOW[step], card["skills"])
                    self.assertEqual(card["resource"], f"skill://{coach.FLOW[step]}/SKILL.md")
                    self.assertEqual(len(card["skills"]), len(set(card["skills"])))
                    self.assertTrue(all((SKILLS / name / "SKILL.md").is_file() for name in card["skills"]))
                    self.assertLessEqual(set(card["tools"]), enabled.keys())

    def test_desktop_guides_prefer_existing_mcp_without_advertising_peer_tools(self):
        card = coach.start("Tôi là BIM Modeler", runtime.registry("read_only"))
        self.assertTrue({"live-revit", "live-autocad"} <= set(card["skills"]))
        for server in ("RevitBridge", "AutoCADBridge"):
            self.assertIn(server, card["guide"])
        self.assertIn("không nhập mã", card["guide"])
        self.assertFalse({"native_status", "revit_read", "cad_read",
                          "revit_list_available_targets", "dwg_list_available_targets"} & set(card["tools"]))
        field = coach.step("vn-site-engineer", "draft")
        self.assertIn("AutoCADBridge", field["guide"])
        self.assertNotIn("RevitBridge", field["guide"])
        for card in [coach.step("vn-bim-modeler", "practice"),
                     coach.step("vn-bim-modeler", "feedback"),
                     coach.start("BIM Modeler", runtime.registry("mock_mode"))]:
            self.assertFalse(any(skill.startswith("live-") for skill in card["skills"]))
            self.assertNotIn("RevitBridge", card["guide"])

    def test_exercise_answer_and_real_draft_do_not_mix(self):
        for role in ROLES:
            with self.subTest(role=role):
                section = body(SKILLS / role).split("## Ca kiểm thử giả định", 1)[1].strip()
                question, answer = section.removeprefix("> ").split("\n\n", 1)
                practice = coach.present(coach.step(role, "practice"))
                feedback = coach.present(coach.step(role, "feedback"))
                draft = coach.present(coach.step(role, "draft"))
                self.assertIn(question, practice)
                self.assertNotIn(answer, practice)
                self.assertIn(answer, feedback)
                self.assertNotIn(question, draft)
                self.assertNotIn(answer, draft)
                self.assertIn("BẢN NHÁP", draft)
                self.assertIn(" · ".join(headers(role)), draft)
                self.assertNotIn(answer, coach.present(coach.start(role)))

    def test_roles_discover_only_relevant_enabled_tools(self):
        cases = [
            ("Em làm BIM và kiểm tra va chạm", "vn-bim-coordinator", "bim_detect_clashes"),
            ("Tôi là BIM manager", "vn-bim-manager", "ifc_validate_ids"),
            ("Tôi vừa nhận việc QS", "vn-quantity-surveyor", "qto_map_boq"),
            ("Em là đội trưởng thợ nề", "vn-foreman", "records_check"),
            ("Em là kỹ sư an toàn lao động", "vn-hse-engineer", "records_check"),
        ]
        for introduction, role, tool in cases:
            with self.subTest(role=role):
                enabled = {tool, "execute_plan", "not_installed"}
                card = coach.start(introduction, enabled)
                self.assertEqual(card["role_id"], role)
                self.assertIn(role, card["skills"])
                self.assertEqual(card["tools"], [tool])
                self.assertEqual(coach.start(introduction)["tools"], [])
                if role == "vn-bim-manager":
                    self.assertIn("ifc-ids-check", card["skills"])
                elif not role.startswith("vn-bim-"):
                    self.assertNotIn("ifc-ids-check", card["skills"])
        role = "vn-bim-coordinator"
        self.assertEqual(coach.step(role, "draft", {"ifc_validate_ids"})["tools"], ["ifc_validate_ids"])
        self.assertEqual(coach.step(role, "draft", set())["tools"], [])
        self.assertNotIn("bcf_propose_topics", coach.step(role, "draft", runtime.registry("read_only"))["tools"])
        writable = coach.step(role, "draft", runtime.registry("plan_and_approve"))["tools"]
        self.assertEqual("bcf_propose_topics" in writable, find_spec("ifcopenshell") is not None)
        simulated = runtime.run(SimpleNamespace(mode="mock_mode"), "onboarding_start", {"statement": "QS"})
        self.assertFalse({"qto_map_boq", "cost_estimate", "execute_plan"} & set(simulated["tools"]))

    def test_hse_and_handoff_scope(self):
        for role in ("vn-hse-engineer", "vn-foreman", "vn-welder", "vn-equipment-operator",
                     "vn-site-manager", "vn-facility-manager"):
            for step in ("handover", "draft"):
                with self.subTest(role=role, step=step):
                    self.assertIn("khẩn cấp", coach.step(role, step)["message"])
        verification = coach.step("vn-hse-engineer", "verify")
        self.assertIn("khẩn cấp", verification["message"])
        self.assertIn("Không tự đánh giá", verification["message"])
        draft = coach.step("vn-equipment-operator", "draft")
        self.assertIn("không tự ký", draft["guide"].lower())
        self.assertIn("không tự gửi", coach.step("vn-foreman", "handoff")["guide"].lower())
        self.assertIn("người kèm", coach.step("vn-foreman", "readiness")["message"].lower())

    def test_previous_role_and_referenced_colleagues(self):
        self.assertEqual(coach.start("Em từng là QS, giờ làm kỹ sư hiện trường")["role_id"],
                         "vn-site-engineer")
        self.assertIsNone(coach.start("Tôi cần hỏi PM")["role_id"])
        self.assertEqual(coach.start("Em phụ trách an toàn")["role_id"], "vn-hse-engineer")

    def test_clarify_without_assuming_a_role_or_access(self):
        for statement, candidates in [
            ("BIM", ["vn-bim-manager", "vn-bim-coordinator", "vn-bim-modeler", "vn-bim-specialist", "vn-bim-consultant"]),
            ("Trắc đạc", ["vn-survey-engineer", "vn-construction-surveyor"]),
            ("Tôi làm QS kiêm QA/QC", ["vn-quantity-surveyor", "vn-site-qa-qc"]),
            ("Chưa được phân công", []),
        ]:
            with self.subTest(statement=statement):
                card = runtime.run(READ, "onboarding_start", {"statement": statement})
                self.assertEqual(card["status"], "ambiguous" if candidates else "unknown")
                self.assertCountEqual(card["candidates"], candidates)
                self.assertIsNone(card["role_id"])
                self.assertEqual(card["step"], "clarify")
                self.assertEqual(card["skills"], ["vn-role-start"])
                self.assertEqual(card["tools"], [])
                self.assertEqual(card["question"].count("?"), 1)
        with self.assertRaises(ValueError):
            coach.step("vn-role-start", "practice")
        with self.assertRaises(ValueError):
            coach.step("vn-foreman", "approve")


if __name__ == "__main__":
    unittest.main()
