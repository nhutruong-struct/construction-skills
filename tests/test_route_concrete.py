"""Check routing only, with synthetic catalogs and no worker or bridge calls."""
from types import SimpleNamespace
import unittest

from servers import work_router
from servers.catalog import Schema


QS = "vn-quantity-surveyor"
REVIEW = "revit_concrete_review"
NATIVE = ["native_status", "revit_read", "read_report"]
OTHER = [*NATIVE, "onboarding_step", "project_resume", "revit_wall_lot_review", "revit_opening_lot_review",
         "revit_check_wall", "qs_wall_boq", "revit_review_parameters", "qto_extract", "qto_map_boq",
         "planning_lookahead", "cost_estimate", "ifc_index"]
HUB = [REVIEW, *OTHER]
PIN = ["revit_list_available_targets", "revit_switch_target", "revit_health",
       "revit_get_current_target", "revit_get_document_state"]
READ = ["revit_get_element_details", "revit_get_type_parameters", "revit_get_element_parameters"]
PEERS = [*PIN, *READ, "revit_send_code_to_revit", "revit_create_line_based_element", "revit_get_selected_elements"]
EXTRACT = "Bóc bê tông cốt thép móng, cột, dầm, sàn từ bản trích Revit"
LIVE = "Kiểm khối lượng BTCT và ván khuôn 4D/5D trên Revit đang mở"


class ConcreteRoute(unittest.TestCase):
    def route(self, text, *, role=QS, tools=HUB, peers=PEERS, mode="read_only"):
        spec, = work_router.specs(mode)
        args = dict(statement=text, role_id=role, client_tools=list(peers))
        Schema(spec["inputSchema"]).validate(args)
        out = work_router.run(SimpleNamespace(mode=mode), "work_route", args, dict.fromkeys(tools))
        Schema(spec["outputSchema"]).validate(out)
        self.assertLessEqual(set(out["tools"]), set(tools))
        self.assertLessEqual(set(out["client_tools"]), set(peers))
        return out

    def assert_stopped(self, out, status="needs_input"):
        self.assertEqual((out["status"], out["tools"], out["client_tools"]), (status, [], []))
        if status != "unavailable":
            self.assertEqual(out["question"].count("?"), 1)

    def assert_inputs(self, out):
        for term in ("lần sửa", "khối hộp chữ nhật", "ID", "Mark", "tầng", "tọa độ", "mm", "Volume",
                     "bê tông", "tiếp xúc", "ván khuôn", "WBS", "BOQ", "đơn giá", "ngày chốt"):
            self.assertIn(term, out["next_step"])
        self.assertNotIn("wall-lot-review", out["skills"])

    def test_extract_uses_only_hub_even_when_bridge_present(self):
        out = self.route("Tôi là QS, " + EXTRACT, role="")
        self.assertEqual((out["role_id"], out["status"], out["intent"]), (QS, "ready", REVIEW))
        self.assertEqual((out["provider"], out["tools"], out["client_tools"]), ("Hub", [REVIEW], []))
        self.assert_inputs(out)

    def test_material_and_formwork_phrasings_without_schedule(self):
        for text in ("Bóc BTCT từ trích xuất Revit", "Tính ván khuôn cột từ bảng trích xuất Revit",
                     "Đo bóc cốp pha dầm sàn từ bản xuất Revit", "Boc be tong mong tu ban trich RVT",
                     "Ván khuôn móng cột dầm sàn từ trích xuất Revit", "BTCT từ bản trích Revit",
                     "Kiểm diện tích coppha sàn từ dữ liệu trích xuất Revit",
                     "Kiểm thể tích bê tông cốt thép Revit đã trích"):
            with self.subTest(text=text):
                out = self.route(text, role="vn-bim-modeler", tools=[REVIEW])
                self.assertEqual(out["role_id"], "vn-bim-modeler")
                self.assertEqual((out["tools"], out["client_tools"]), ([REVIEW], []))

    def test_integrated_review_precedes_schedule_price_and_quantity_routes(self):
        for suffix in ("4D/5D", "WBS/BOQ và đơn giá", "tiến độ, dự báo, ngày chốt và tổng tiền"):
            with self.subTest(suffix=suffix):
                out = self.route("Đối chiếu lô BTCT từ bản trích Revit, " + suffix)
                self.assertEqual((out["tools"], out["client_tools"]), ([REVIEW], []))

    def test_live_target_then_readers_only(self):
        for prefix in ("", "mcp__RevitBridge__"):
            with self.subTest(prefix=prefix):
                out = self.route(LIVE, peers=[prefix + t for t in reversed(PEERS)])
                self.assertEqual((out["status"], out["provider"], out["tools"]), ("ready", "RevitBridge", [REVIEW]))
                self.assertEqual(out["client_tools"], [prefix + t for t in PIN + READ])
                self.assertIn("live-revit", out["skills"])
                for term in ("PID", "ghim", REVIEW + " sau khi đủ bản trích"):
                    self.assertIn(term, out["next_step"])
                self.assert_inputs(out)

    def test_pinned_client_without_switch_or_health(self):
        peers = [PIN[0], PIN[3], PIN[4], READ[0], READ[2]]
        out = self.route("Bóc cốp pha dầm trên RVT đang mở", peers=peers)
        self.assertEqual((out["provider"], out["client_tools"], out["tools"]), ("RevitBridge", peers, [REVIEW]))

    def test_partial_bridge_never_switches_to_hub(self):
        for missing in (PIN[0], PIN[3], PIN[4]):
            with self.subTest(missing=missing):
                out = self.route(LIVE, peers=[t for t in PEERS if t != missing])
                self.assertEqual(out["provider"], "RevitBridge")
                self.assert_stopped(out, "unavailable")

    def test_hub_names_do_not_identify_a_bridge(self):
        self.assert_stopped(self.route(LIVE, peers=[REVIEW], tools=[REVIEW]), "unavailable")
        out = self.route(LIVE, peers=HUB)
        self.assertEqual((out["provider"], out["client_tools"], out["tools"]), ("Hub", [], [*NATIVE, REVIEW]))

    def test_missing_worker_blocks_even_live_readers(self):
        for text in (EXTRACT, LIVE):
            out = self.route(text, tools=OTHER, peers=[*PEERS, REVIEW])
            self.assert_stopped(out)
            self.assertEqual(out["intent"], REVIEW)
            self.assertIn("Chưa bật", out["reason"])

    def test_no_confirmed_source_never_opens_revit(self):
        for suffix in ("", " ngoại tuyến", " chưa có bản trích", " chưa được bàn giao", " chưa có hồ sơ"):
            with self.subTest(suffix=suffix):
                out = self.route("Bóc khối lượng BTCT Revit" + suffix)
                self.assert_stopped(out)
                self.assert_inputs(out)

    def test_incomplete_inputs_block_both_routes(self):
        for text in (EXTRACT, LIVE):
            for detail in ("chưa có dữ liệu", "chưa được bàn giao", "chưa có bản trích", "thiếu ID", "thiếu Mark",
                           "không có tọa độ", "không có Volume", "chưa có kế hoạch", "thiếu WBS", "không có BOQ",
                           "thiếu đơn giá", "không có ngày hoàn thành", "không có bảng giá"):
                with self.subTest(text=text, detail=detail):
                    self.assert_stopped(self.route(text + ", " + detail))

    def test_optional_baseline_and_no_openings_are_not_missing_evidence(self):
        for detail in ("chưa có bản chốt trước", "không có baseline", "sàn không có lỗ mở"):
            with self.subTest(detail=detail):
                self.assertEqual(self.route(EXTRACT + ", " + detail)["tools"], [REVIEW])

    def test_unsupported_geometry_is_not_a_checked_box(self):
        for detail in ("sàn nhiều lớp", "không có type_id", "không có sáu vòng biên mặt", "cột tròn", "dầm cong", "sàn có lỗ mở", "chỉ có hộp bao", "không phải khối hộp chữ nhật"):
            with self.subTest(detail=detail):
                self.assert_stopped(self.route(EXTRACT + ", " + detail))

    def test_explicit_partial_and_measured_steel_scope(self):
        for detail in ("không tính tiền thép", "chưa có dữ liệu thép", "và thống kê 4 thanh thép đã đo"):
            with self.subTest(detail=detail):
                out = self.route(EXTRACT + ", " + detail)
                self.assertEqual(out["tools"], [REVIEW])
                self.assertIn("concrete-review", out["skills"])
        self.assert_stopped(self.route(EXTRACT + ", chưa có dữ liệu thép, thiếu WBS"))
        self.assert_stopped(self.route("Bóc bê tông dầm Revit, chưa có bản trích thép"))
        self.assertEqual(self.route(LIVE + ", chưa có bản trích thép")["provider"], "RevitBridge")
        self.assertEqual(self.route("Bóc bê tông, cốp pha từ trích xuất Revit, chỉ thống kê thanh thép "
                                    "thẳng đã đo, không mở mô hình")["provider"], "Hub")

    def test_steel_creation_and_parameter_tasks_are_separate(self):
        for text in ("Bóc riêng cốt thép móng từ bản trích Revit", "Bóc khối lượng thép dầm BTCT Revit đã trích",
                     "Thống kê cốt thép cột bê tông cốt thép 4D/5D từ bản trích Revit",
                     "Tạo cột BTCT trên Revit đang mở", "Dựng mô hình dầm sàn BTCT 4D/5D trên Revit đang mở",
                     "Tạo 2 cấu kiện BTCT để bóc khối lượng trên Revit đang mở"):
            with self.subTest(text=text):
                out = self.route(text)
                self.assertNotIn(REVIEW, out["tools"])
                self.assertNotEqual(out["intent"], REVIEW)
        params = self.route("Kiểm tra tham số dầm BTCT từ bản trích Revit")
        self.assertEqual(params["tools"], ["revit_review_parameters", "read_report"])

    def test_wall_and_ifc_sources_preserve_their_workers(self):
        for text, worker in (("Kiểm thể tích tường BTCT từ bản trích Revit", "revit_check_wall"),
                             ("Kiểm lô tường BTCT 4D/5D từ bản trích Revit", "revit_wall_lot_review"),
                             ("Kiểm lô tường BTCT có cửa từ bản trích Revit", "revit_opening_lot_review"),
                             ("Bóc BTCT từ mô hình IFC xuất từ Revit", "ifc_index"),
                             ("Bóc BTCT từ IFC xuất từ Revit", "ifc_index"),
                             ("Bóc bê tông dầm sàn từ IFC", "ifc_index")):
            with self.subTest(text=text):
                out = self.route(text)
                self.assertIn(worker, out["tools"])
                self.assertNotIn(REVIEW, out["tools"])
                self.assertFalse(out["client_tools"])

    def test_conflicts_and_blocked_rights_stop_before_reading(self):
        for text in (EXTRACT + " hoặc Revit đang mở", LIVE + " và CAD", EXTRACT + ", sai lần sửa",
                     LIVE + ", nhầm tài liệu"):
            self.assert_stopped(self.route(text), "clarify")
        for text in (EXTRACT, LIVE):
            for reason in ("thiếu quyền", "bị từ chối", "kết quả chưa rõ"):
                self.assert_stopped(self.route(text + ", " + reason), "unavailable")

    def test_practice_and_resume_still_take_precedence(self):
        for text in (EXTRACT, LIVE):
            mock = self.route(text, mode="mock_mode")
            self.assertEqual((mock["intent"], mock["tools"], mock["client_tools"]),
                             ("practice", ["onboarding_step"], []))
            resume = self.route("Tiếp tục " + text)
            self.assertEqual((resume["tools"], resume["client_tools"]), (["project_resume"], []))
