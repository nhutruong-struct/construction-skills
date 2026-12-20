"""Routing suggests capabilities without calling external tools or exposing shift notes."""
import json
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from servers import bim_modeler, coach, project_memory, work_router
from servers.catalog import Schema
from servers.start import roles, SKILLS
from servers.storage import Project


QS = "vn-quantity-surveyor"
BIM = "vn-bim-modeler"
BASE = {"onboarding_step", "bim_modeler_step", "project_resume"}
DWG = ["dwg_list_available_targets", "dwg_get_current_target", "dwg_get_drawing_info"]
REVIT = ["mcp__RevitBridge__revit_" + name for name in
         ("list_available_targets", "switch_target", "health", "get_current_target", "get_document_state")]
PARAMETERS = ["revit_review_parameters", "read_report"]
PARAMETER_READERS = ["mcp__RevitBridge__revit_get_selected_elements", "mcp__RevitBridge__revit_get_element_parameters"]
WALL_READERS = ["revit_get_element_details", "revit_get_type_parameters"]


class WorkRouter(unittest.TestCase):
    def route(self, statement, *, role="", tools=(), peers=(), ctx=None):
        ctx = ctx or SimpleNamespace(mode="read_only")
        available = dict.fromkeys(BASE | set(tools))
        spec, = work_router.specs(ctx.mode)
        args = dict(role_id=role, statement=statement, client_tools=list(peers))
        Schema(spec["inputSchema"]).validate(args)
        out = work_router.run(ctx, spec["name"], args, available)
        Schema(spec["outputSchema"]).validate(out)
        self.assertLessEqual(set(out["tools"]), set(available))
        self.assertLessEqual(set(out["client_tools"]), set(peers))
        for skill in out["skills"]:
            self.assertTrue((SKILLS / skill / "SKILL.md").is_file(), skill)
        return out

    def test_plain_title_asks_for_handover_without_opening_apps(self):
        for role in roles():
            with self.subTest(role=role):
                out = self.route("Tôi là " + coach.profile(role)["title"], peers=DWG)
                self.assertEqual((role, "handover", []), (out["role_id"], out["intent"], out["client_tools"]))
                self.assertIn("bim_modeler_step" if role == BIM else "onboarding_step", out["tools"])

    def test_ambiguity_and_invalid_role(self):
        for message in ("Em làm BIM", "Tôi là QS kiêm QA/QC", "Chưa rõ việc"):
            out = self.route(message)
            self.assertEqual(out["status"], "clarify")
            self.assertEqual(out["question"].count("?"), 1)
            self.assertFalse(out["tools"])
        with self.assertRaisesRegex(ValueError, "UNKNOWN_ROLE"):
            self.route("Tôi là QS", role="../secret")
        with self.assertRaisesRegex(ValueError, "EMPTY_STATEMENT"):
            self.route("    ")

    def test_current_introduction_replaces_old_role_but_task_does_not(self):
        cases = [
            ("Kiểm tra hồ sơ nghiệm thu từ CSV", "records", ["records_check"]),
            ("Tính đường găng từ P6 đã xuất Excel", "schedule", ["schedule_import", "schedule_cpm"]),
            ("Bóc khối lượng từ Excel", "quantity", ["qto_extract", "qto_map_boq"]),
            ("Kiểm tra IDS cho IFC đã xuất từ Revit", "ids", ["ifc_validate_ids"]),
            ("Rà soát layer trong bản xuất AutoCAD DXF", "dxf", ["cad_audit"]),
            ("Kiểm tra tham số Revit đã trích", "revit", ["revit_review_parameters"]),
        ]
        for role in roles():
            previous = BIM if role == QS else QS
            intro = "Tôi là " + coach.profile(role)["title"] + ". "
            for task, intent, workers in cases:
                with self.subTest(role=role, task=task):
                    out = self.route(intro + task, role=previous, peers=REVIT + DWG, tools=workers)
                    self.assertEqual((out["role_id"], out["intent"]), (role, intent))
                    self.assertEqual((out["provider"], out["tools"], out["client_tools"]), ("Hub", workers, []))
        task = self.route("Bóc khối lượng từ Excel", role=BIM, tools=["qto_extract", "qto_map_boq"])
        self.assertEqual(task["role_id"], BIM)
        self.assertEqual(self.route("PM yêu cầu tôi bóc khối lượng từ Excel", role=QS)["role_id"], QS)
        schedule = self.route("Lập tiến độ từ Excel", role=QS, tools=["schedule_import", "schedule_cpm"])
        self.assertEqual((schedule["role_id"], schedule["intent"]), (QS, "schedule"))
        for text in ("Tôi là QS kiêm QA/QC", "Tôi là BIM", "Tôi không còn là QS",
                     "Tôi không còn là QS, kiểm tra hồ sơ nghiệm thu CSV"):
            out = self.route(text, role=QS)
            self.assertEqual((out["status"], out["role_id"], out["tools"]), ("clarify", "", []))

    def test_modeler_entry_and_missing_rights(self):
        out = self.route("Tôi là BIM Modeler mới nhận việc", role=QS, peers=REVIT)
        self.assertEqual((out["role_id"], out["tools"]), (BIM, ["bim_modeler_step"]))
        step = bim_modeler.run(SimpleNamespace(mode="read_only"), out["tools"][0],
                               dict(step="handover", evidence=[], client_tools=REVIT), {})
        self.assertEqual((step["route"], step["status"], step["tools"]), ("RevitBridge", "blocked", REVIT))
        hub = ["native_status", "revit_read", "read_report"]
        blocked = self.route("Tôi bị từ chối quyền trên Revit đang mở", role=BIM, peers=REVIT, tools=hub)
        self.assertEqual((blocked["status"], blocked["tools"], blocked["client_tools"]), ("unavailable", [], []))
        partial = self.route("Kiểm tra Revit đang mở", role=BIM, tools=hub, peers=["revit_create_line_based_element"])
        self.assertEqual((partial["status"], partial["tools"]), ("unavailable", []))
        hub_only = self.route("Kiểm tra Revit đang mở", role=BIM, tools=hub, peers=hub)
        self.assertEqual(hub_only["tools"], hub)
        archived = self.route("Kiểm layer AutoCAD trên bản trích", role=BIM, peers=DWG, tools=hub)
        self.assertEqual((archived["status"], archived["client_tools"]), ("unavailable", []))

    def test_resume_uses_only_one_recorded_role_in_this_project(self):
        with TemporaryDirectory() as data:
            a = Project(data, project="a", mode="plan_and_approve")
            reader = Project(data, project="a")
            b = Project(data, project="b")
            prompt = "Tiếp tục công việc hôm qua"
            self.assertEqual(self.route(prompt, ctx=reader)["status"], "clarify")
            def remember(role):
                project_memory.run(a, "project_checkpoint", dict(
                    role_id=role, expected_version=0, idempotency_key=role, completed=[],
                    pending=[], decisions=[], sources=[], next_action="private note"))
            remember(QS)
            out = self.route(prompt, ctx=reader)
            self.assertEqual((out["role_id"], out["tools"]), (QS, ["project_resume"]))
            self.assertNotIn("private note", json.dumps(out))
            self.assertEqual(self.route(prompt, ctx=b)["status"], "clarify")
            self.assertEqual(self.route("Tôi không còn là QS, làm tiếp hôm qua", ctx=reader)["status"], "clarify")
            remember(BIM)
            self.assertEqual(self.route(prompt, ctx=reader)["status"], "clarify")
            self.assertEqual(self.route(prompt, ctx=reader, role=BIM)["role_id"], BIM)
            self.assertEqual(self.route("Tôi là QS, làm tiếp hôm qua", ctx=reader)["role_id"], QS)

    def test_named_clients_win_and_partial_discovery_never_switches(self):
        pinned = ["native_status", "cad_read", "read_report", "cad_review_layers"]
        task = "Rà soát layer DWG đang mở"
        out = self.route(task, role=QS, tools=pinned, peers=[*DWG, "dwg_list_layers",
                                                          "dwg_send_code", "dwg_create_line"])
        self.assertEqual(out["provider"], "AutoCADBridge")
        self.assertEqual(out["tools"], ["cad_review_layers", "read_report"])
        self.assertEqual(out["client_tools"], [*DWG, "dwg_list_layers"])
        out = self.route(task, role=QS, tools=pinned, peers=DWG[:1])
        self.assertEqual((out["provider"], out["status"], out["tools"]), ("AutoCADBridge", "unavailable", []))
        self.assertEqual(self.route(task, role=QS, tools=pinned)["tools"], pinned)
        bad = ["mcp__Impostor__" + t for t in DWG]
        self.assertEqual(self.route(task, role=QS, peers=bad)["status"], "unavailable")
        out = self.route("BIM Modeler kiểm tra tham số Revit đang mở", peers=REVIT,
                         tools=["revit_review_parameters", "native_status", "revit_read"])
        self.assertEqual((out["provider"], out["client_tools"]), ("RevitBridge", REVIT))
        self.assertEqual(out["tools"], ["revit_review_parameters"])
        self.assertIn("quy tắc", out["next_step"])
        self.assertEqual(self.route("So sánh DWG với Revit", role=BIM, peers=REVIT)["status"], "clarify")

    def test_extract_does_not_open_the_model(self):
        out = self.route("Kiểm tra bảng tham số Revit đã trích", role=BIM, peers=REVIT,
                         tools=["revit_review_parameters"])
        self.assertEqual((out["provider"], out["client_tools"]), ("Hub", []))
        self.assertEqual(out["tools"], ["revit_review_parameters"])

    def test_wall_parameter_extract_never_falls_back_to_geometry(self):
        for task in ("Kiểm tra tham số tường từ bản trích Revit",
                     "Kiem tra tham so tuong tu ban trich RVT",
                     "Check wall parameters from a Revit snapshot",
                     "Check extracted Revit wall parameters",
                     "Verify a wall parameter from a Revit extract"):
            with self.subTest(task=task):
                peers = REVIT + PARAMETER_READERS + WALL_READERS
                out = self.route(task, role=BIM, tools=[*PARAMETERS, "revit_check_wall"], peers=peers)
                self.assertEqual((out["status"], out["intent"], out["provider"]), ("ready", "revit", "Hub"))
                self.assertEqual((out["tools"], out["client_tools"]), (PARAMETERS, []))
                missing = self.route(task, role=BIM, tools=["read_report", "revit_check_wall"], peers=peers)
                self.assertEqual((missing["status"], missing["tools"], missing["client_tools"]),
                                 ("unavailable", [], []))
        offline = self.route("Kiểm tra tham số tường Revit ngoại tuyến", role=BIM, peers=REVIT, tools=PARAMETERS)
        self.assertEqual((offline["status"], offline["tools"], offline["client_tools"]), ("needs_input", [], []))
        self.assertTrue(offline["question"])

    def test_live_wall_parameters_keep_pin_and_use_only_parameter_readers(self):
        task = "Kiểm tra tham số tường Revit đang mở"
        pinned = [t for t in REVIT if not t.endswith("switch_target")]
        peers = pinned + WALL_READERS + PARAMETER_READERS + ["revit_create_line_based_element"]
        other = ["native_status", "revit_read", "revit_check_wall"]
        for enabled in (PARAMETERS, PARAMETERS[:1], []):
            with self.subTest(enabled=enabled):
                out = self.route(task, role=BIM, tools=other + enabled, peers=peers)
                self.assertEqual((out["status"], out["provider"]), ("ready", "RevitBridge"))
                self.assertEqual(out["client_tools"], pinned + PARAMETER_READERS)
                self.assertEqual(out["tools"], enabled)
                self.assertIn("PID", out["next_step"])
                self.assertIn("ghim", out["next_step"])
        partial = self.route(task, role=BIM, tools=other + PARAMETERS, peers=PARAMETER_READERS)
        self.assertEqual((partial["provider"], partial["status"]), ("RevitBridge", "unavailable"))
        self.assertEqual((partial["tools"], partial["client_tools"]), ([], []))

    def test_wall_measurements_use_geometry_even_when_parameter_review_is_enabled(self):
        tools = [*PARAMETERS, "revit_check_wall"]
        for task in ("Đối chiếu tường Revit từ bản trích", "Đo kích thước tường từ bản trích Revit",
                     "Do do day tuong tu ban trich Revit", "Tính thể tích tường từ bản trích Revit",
                     "Đo kích thước từ tham số tường Revit đã trích",
                     "Check Revit wall thickness from a snapshot"):
            with self.subTest(task=task):
                out = self.route(task, role=BIM, tools=tools, peers=REVIT)
                self.assertEqual((out["provider"], out["tools"], out["client_tools"]),
                                 ("Hub", ["revit_check_wall"], []))
        missing = self.route("Đo độ dày tường Revit đã trích", role=BIM, tools=PARAMETERS, peers=REVIT)
        self.assertEqual((missing["status"], missing["tools"], missing["client_tools"]), ("unavailable", [], []))
        for enabled in (["revit_check_wall"], []):
            with self.subTest(enabled=enabled):
                out = self.route("Đo thể tích tường Revit đang mở", role=BIM, tools=PARAMETERS + enabled,
                                 peers=REVIT + PARAMETER_READERS + WALL_READERS)
                self.assertEqual((out["provider"], out["tools"]), ("RevitBridge", enabled))
                self.assertEqual(out["client_tools"], REVIT + WALL_READERS)

    def test_cad_rectangle_alias_respects_the_source_and_catalog(self):
        tools = ["native_status", "cad_read", "cad_check_rectangle"]
        readers = DWG + ["dwg_query_entities"]
        peers = readers + REVIT + ["dwg_list_layers", "dwg_create_line"]
        for task in ("Kiểm tra hình chữ nhật CAD đang mở", "Kiem tra khung chu nhat CAD dang mo",
                     "Check a rectangle in the open CAD drawing"):
            with self.subTest(task=task):
                out = self.route(task, role=BIM, tools=tools, peers=peers)
                self.assertEqual((out["status"], out["provider"]), ("ready", "AutoCADBridge"))
                self.assertEqual((out["client_tools"], out["tools"]), (readers, ["cad_check_rectangle"]))
        task = "Kiểm tra hình chữ nhật CAD đang mở"
        named = ["mcp__AutoCADBridge__" + t for t in readers]
        direct = self.route(task, role=BIM, tools=tools[:-1], peers=named)
        self.assertEqual((direct["provider"], direct["client_tools"], direct["tools"]), ("AutoCADBridge", named, []))
        partial = self.route(task, role=BIM, tools=tools, peers=named[1:])
        self.assertEqual((partial["provider"], partial["status"]), ("AutoCADBridge", "unavailable"))
        self.assertEqual((partial["client_tools"], partial["tools"]), ([], []))
        task = "Kiểm tra hình chữ nhật từ bản trích CAD"
        out = self.route(task, role=BIM, tools=tools, peers=peers)
        self.assertEqual((out["provider"], out["tools"], out["client_tools"]), ("Hub", ["cad_check_rectangle"], []))
        missing = self.route(task, role=BIM, tools=tools[:-1], peers=peers)
        self.assertEqual((missing["status"], missing["tools"], missing["client_tools"]), ("unavailable", [], []))

    def test_specific_checks_cannot_bypass_source_mode_or_permission_guards(self):
        peers = REVIT + PARAMETER_READERS + DWG + ["dwg_query_entities"]
        tools = [*PARAMETERS, "cad_check_rectangle", "revit_check_wall", "native_status", "cad_read", "revit_read"]
        for task in ("Kiểm tra hình chữ nhật CAD và Revit đang mở",
                     "Kiểm tra tham số tường từ bản trích Revit hoặc Revit đang mở",
                     "Kiểm tra tham số tường từ bản trích Revit và CAD"):
            out = self.route(task, role=BIM, tools=tools, peers=peers)
            self.assertEqual((out["status"], out["provider"], out["tools"], out["client_tools"]),
                             ("clarify", "", [], []))
        for task in ("Kiểm tra tham số tường Revit đang mở", "Kiểm tra hình chữ nhật CAD đang mở"):
            mock = self.route(task, role=BIM, tools=tools, peers=peers, ctx=SimpleNamespace(mode="mock_mode"))
            self.assertEqual((mock["intent"], mock["tools"], mock["client_tools"]),
                             ("practice", ["onboarding_step"], []))
            for reason in ("thiếu quyền", "bi tu choi", "không được cấp quyền", "kết quả chưa rõ", "access denied"):
                with self.subTest(task=task, reason=reason):
                    out = self.route(task + ", " + reason, role=BIM, tools=tools, peers=peers)
                    self.assertEqual((out["intent"], out["status"], out["provider"]), ("blocked", "unavailable", ""))
                    self.assertEqual((out["tools"], out["client_tools"]), ([], []))

    def test_practice_and_mock_do_not_propose_real_sources(self):
        for task, ctx in [("QS chưa có hồ sơ, bóc khối lượng DWG", None),
                          ("QS kiểm tra DWG đang mở", SimpleNamespace(mode="mock_mode"))]:
            out = self.route(task, tools=["native_status", "cad_read"], peers=DWG, ctx=ctx)
            self.assertEqual(out["intent"], "practice")
            self.assertFalse(out["client_tools"])
            self.assertEqual(out["tools"], ["onboarding_step"])

    def test_tasks_require_supported_sources_and_enabled_workers(self):
        tools = ["qto_extract", "qto_map_boq"]
        out = self.route("Tôi là QS. Hôm nay tôi cần bóc khối lượng tường xây.", tools=tools)
        self.assertEqual(out["status"], "needs_input")
        self.assertTrue(out["question"])
        cases = [
            ("QS bóc khối lượng từ Excel", tools),
            ("BIM Coordinator kiểm tra IDS cho IFC", ["ifc_validate_ids"]),
            ("BIM Coordinator kiểm va chạm IFC", ["bim_detect_clashes", "bim_group_clashes"]),
            ("QA/QC kiểm tra sổ nghiệm thu CSV", ["records_check"]),
            ("Planning engineer phân tích đường găng từ XLSX", ["schedule_import", "schedule_cpm"]),
        ]
        for task, workers in cases:
            with self.subTest(task=task):
                self.assertEqual(self.route(task, tools=workers)["tools"], workers)
                self.assertEqual(self.route(task, tools=workers[:-1])["status"], "unavailable")
