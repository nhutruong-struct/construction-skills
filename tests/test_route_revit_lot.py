"""Route wall lots with a synthetic catalog, without invoking any worker or bridge."""
from types import SimpleNamespace
import unittest

from servers import work_router
from servers.catalog import Schema


QS = "vn-quantity-surveyor"
WORKER = "revit_wall_lot_review"
NATIVE = ["native_status", "revit_read", "read_report"]
OTHER = [*NATIVE, "wall_lot_review", "revit_check_wall", "revit_review_parameters", "qs_wall_boq",
         "onboarding_step", "qa_inspection_dossier", "planning_lookahead"]
HUB = [WORKER, *OTHER]
PIN = ["revit_list_available_targets", "revit_switch_target", "revit_health",
       "revit_get_current_target", "revit_get_document_state"]
WALL = ["revit_get_element_details", "revit_get_type_parameters"]
PARAMS = "revit_get_element_parameters"
PEERS = [*PIN, *WALL, PARAMS, "revit_get_selected_elements", "revit_create_line_based_element"]
EXTRACT = "Đối chiếu lô tường 4D/5D từ bản trích Revit"
OPEN = "Đối chiếu lô tường 4D/5D trên Revit đang mở"


class RevitLotRoute(unittest.TestCase):
    def test_wall_construction_wording(self):
        out = self.route("Đối chiếu công tác xây tường 4D/5D từ bản trích Revit")
        self.assertEqual(out["tools"], [WORKER])
        self.assertEqual(out["client_tools"], [])

    def route(self, statement, *, role=QS, tools=HUB, peers=PEERS, mode="read_only"):
        spec, = work_router.specs(mode)
        args = dict(statement=statement, role_id=role, client_tools=list(peers))
        Schema(spec["inputSchema"]).validate(args)
        out = work_router.run(SimpleNamespace(mode=mode), spec["name"], args, dict.fromkeys(tools))
        Schema(spec["outputSchema"]).validate(out)
        self.assertLessEqual(set(out["tools"]), set(tools))
        self.assertLessEqual(set(out["client_tools"]), set(peers))
        return out

    def assert_inputs(self, out):
        for term in ("diện tích", "thể tích", "gốc", "độc lập", "không có lỗ", "WBS", "BOQ", "QA",
                     "đơn giá", "lần sửa", "ngày chốt", "Không tự suy"):
            self.assertIn(term, out["next_step"])

    def test_qs_extract_is_hub_only(self):
        out = self.route("Tôi là QS, đối chiếu lô tường 4D/5D từ bản trích Revit", role="")
        self.assertEqual((out["role_id"], out["status"], out["intent"]), (QS, "ready", WORKER))
        self.assertEqual((out["provider"], out["tools"], out["client_tools"]), ("Hub", [WORKER], []))
        self.assertIn("wall-lot-review", out["skills"])
        self.assert_inputs(out)

    def test_lot_takes_precedence_over_individual_reviews(self):
        for statement in ("Doi chieu lo tuong WBS/BOQ tu ban trich RVT",
                          "Đối chiếu bản xuất Revit lô tường liên ngành theo diện tích và thể tích",
                          "Kiểm lô tường Revit đã trích, tiến độ, dự báo, BOQ, hồ sơ nghiệm thu ITP"):
            with self.subTest(statement=statement):
                out = self.route(statement)
                self.assertEqual((out["tools"], out["client_tools"]), ([WORKER], []))

    def test_missing_worker_never_substitutes_another_review(self):
        out = self.route(EXTRACT, tools=OTHER, peers=[*PEERS, WORKER])
        self.assertEqual((out["status"], out["intent"]), ("unavailable", WORKER))
        self.assertEqual((out["tools"], out["client_tools"]), ([], []))

    def test_no_confirmed_extract_requests_only_missing_evidence(self):
        for source in ("", "ngoại tuyến", "đã có đủ 4 nguồn", "chưa có bản trích",
                       "từ bản trích thiếu thể tích", "chưa có dữ liệu", "bản trích không có Area",
                       "bản trích chưa xác nhận không có lỗ mở", "bản trích chưa có hồ sơ QA"):
            with self.subTest(source=source):
                out = self.route("Đối chiếu lô tường 4D/5D Revit " + source)
                self.assertEqual((out["status"], out["tools"], out["client_tools"]), ("needs_input", [], []))
                self.assertEqual(out["question"].count("?"), 1)
                self.assert_inputs(out)

    def test_openings_are_out_of_scope_and_negation_preserves_solid_walls(self):
        for statement in (EXTRACT, OPEN):
            out = self.route(statement + ", có lỗ mở")
            self.assertEqual((out["status"], out["tools"], out["client_tools"]), ("needs_input", [], []))
            self.assert_inputs(out)
            self.assertEqual(self.route(statement + ", đã xác nhận không có lỗ mở")["tools"], [WORKER])

    def test_no_handover_cannot_trigger_live_reads(self):
        out = self.route(OPEN + ", chưa được bàn giao")
        self.assertEqual((out["tools"], out["client_tools"]), ([], []))
        self.assert_inputs(out)

    def test_live_uses_pin_then_only_the_wall_and_parameter_readers(self):
        for prefix in ("", "mcp__RevitBridge__"):
            with self.subTest(prefix=prefix):
                peers = [prefix + t for t in reversed(PEERS)]
                out = self.route(OPEN, peers=peers)
                self.assertEqual((out["status"], out["provider"]), ("ready", "RevitBridge"))
                self.assertEqual(out["client_tools"], [prefix + t for t in [*PIN, *WALL, PARAMS]])
                self.assertEqual(out["tools"], [WORKER])
                self.assertEqual(out["skills"][-2:], ["live-revit", "wall-lot-review"])
                self.assertIn("PID", out["next_step"])
                self.assert_inputs(out)

    def test_pinned_read_only_catalog_and_optional_parameters(self):
        pinned = [PIN[0], PIN[3], PIN[4]]
        out = self.route(OPEN, peers=[*pinned, *WALL, "mcp__Other__" + PARAMS])
        self.assertEqual((out["provider"], out["client_tools"]), ("RevitBridge", pinned + WALL))
        self.assertIn("ghim", out["next_step"])
        self.assert_inputs(out)

    def test_live_with_multiple_trade_cues_stays_on_the_lot(self):
        out = self.route("Rà lô tường trên Revit đang mở, tiến độ, dự báo, BOQ và hồ sơ nghiệm thu ITP")
        self.assertEqual((out["client_tools"], out["tools"]), ([*PIN, *WALL, PARAMS], [WORKER]))

    def test_incomplete_pin_never_switches_to_native(self):
        for missing in (PIN[0], PIN[3], PIN[4]):
            with self.subTest(missing=missing):
                out = self.route(OPEN, peers=[t for t in PEERS if t != missing])
                self.assertEqual((out["status"], out["provider"]), ("unavailable", "RevitBridge"))
                self.assertEqual((out["tools"], out["client_tools"]), ([], []))

    def test_live_without_lot_worker_keeps_only_direct_reads(self):
        out = self.route(OPEN, tools=OTHER)
        self.assertEqual((out["provider"], out["tools"]), ("RevitBridge", []))
        self.assertEqual(out["client_tools"], [*PIN, *WALL, PARAMS])
        self.assert_inputs(out)

    def test_hub_worker_is_not_a_bridge_or_a_source(self):
        out = self.route(OPEN, peers=[WORKER], tools=[WORKER])
        self.assertEqual((out["status"], out["provider"]), ("unavailable", ""))
        self.assertEqual((out["tools"], out["client_tools"]), ([], []))
        native = self.route(OPEN, peers=HUB)
        self.assertEqual((native["provider"], native["client_tools"]), ("Hub", []))
        self.assertEqual(native["tools"], [*NATIVE, WORKER])
        self.assert_inputs(native)

    def test_conflicting_or_wrong_sources_stop_before_reading(self):
        for statement in (EXTRACT + " hoặc Revit đang mở", EXTRACT + " và CAD", OPEN + " ngoại tuyến",
                          OPEN + ", nhầm nguồn", EXTRACT + ", sai lần sửa", EXTRACT + " dạng IFC"):
            with self.subTest(statement=statement):
                out = self.route(statement)
                self.assertEqual((out["status"], out["provider"]), ("clarify", ""))
                self.assertEqual((out["tools"], out["client_tools"]), ([], []))

    def test_permission_and_uncertain_result_block_both_sources(self):
        for statement in (EXTRACT, OPEN):
            for reason in ("thiếu quyền", "bị từ chối", "kết quả chưa rõ"):
                with self.subTest(statement=statement, reason=reason):
                    out = self.route(statement + ", " + reason)
                    self.assertEqual((out["status"], out["intent"]), ("unavailable", "blocked"))
                    self.assertEqual((out["tools"], out["client_tools"]), ([], []))

    def test_mock_mode_only_proposes_practice(self):
        for statement in (EXTRACT, OPEN):
            out = self.route(statement, mode="mock_mode")
            self.assertEqual((out["intent"], out["tools"], out["client_tools"]),
                             ("practice", ["onboarding_step"], []))

    def test_existing_lot_and_individual_wall_routes(self):
        for statement, tools in (
                ("Đối chiếu lô tường 4D/5D từ bản trích", ["wall_lot_review"]),
                ("Kiểm tra tham số tường từ bản trích Revit", ["revit_review_parameters", "read_report"]),
                ("Kiểm tra thể tích tường từ bản trích Revit", ["revit_check_wall"]),
                ("Bóc khối lượng tường từ bản trích", ["qs_wall_boq"])):
            with self.subTest(statement=statement):
                out = self.route(statement)
                self.assertEqual((out["tools"], out["client_tools"]), (tools, []))
        measures = self.route("Đo diện tích tường Revit đang mở")
        self.assertEqual((measures["tools"], measures["client_tools"]), (["revit_check_wall"], PIN + WALL))
        params = self.route("Kiểm tra tham số tường Revit đang mở")
        self.assertEqual(params["client_tools"], [*PIN, "revit_get_selected_elements", PARAMS])
