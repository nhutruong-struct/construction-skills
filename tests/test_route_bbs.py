"""Exercise work_route with synthetic catalogs only. Do not open a model."""
from types import SimpleNamespace
import unittest

from servers import work_router
from servers.catalog import Schema


QS = "vn-quantity-surveyor"
BBS = "revit_bbs_review"
CONCRETE = "revit_concrete_review"
NATIVE = ["native_status", "revit_read", "read_report"]
OTHER = [*NATIVE, CONCRETE, "onboarding_step", "project_resume", "revit_review_parameters",
         "revit_check_wall", "qs_wall_boq", "qto_extract", "qto_map_boq", "cost_estimate", "ifc_index"]
HUB = [BBS, *OTHER]
PIN = ["revit_list_available_targets", "revit_switch_target", "revit_health",
       "revit_get_current_target", "revit_get_document_state"]
READ = ["revit_get_element_details", "revit_get_type_parameters", "revit_get_element_parameters"]
PEERS = [*PIN, *READ, "revit_send_code_to_revit", "revit_create_line_based_element", "revit_get_selected_elements"]
EXTRACT = "Lập BBS thép dầm từ bản trích Revit"
LIVE = "Kiểm thép đai và phương án cắt trên Revit đang mở"


class BbsRoute(unittest.TestCase):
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

    def assert_bbs(self, out):
        self.assertEqual((out["status"], out["tools"]), ("ready", [BBS]))
        self.assertIn("rebar-bbs", out["skills"])
        self.assertNotIn("concrete-review", out["skills"])
        for term in ("lần sửa", "ID", "Mark", "cấu kiện chủ", "tầng", "mác thép", "đường kính", "số lượng",
                     "đường tim", "mm", "uốn", "móc", "nối chồng", "khối lượng lý thuyết", "kg",
                     "hao cắt", "minh họa", "Không suy đoán cấu tạo", "gia công"):
            self.assertIn(term, out["next_step"])

    def test_no_live_access_when_explicitly_forbidden(self):
        for msg in ("Lập BBS, không được truy cập Revit đang mở",
                    "Lập BBS từ bản trích, đừng đọc Revit đang mở"):
            out = self.route(msg)
            self.assertEqual((out["status"], out["tools"], out["client_tools"]), ("unavailable", [], []))

    def test_existing_distribution_bar_takeoff(self):
        self.assert_bbs(self.route("Bóc thép cấu tạo từ bản trích Revit"))
        self.assertNotIn(BBS, self.route("Thiết kế thép cấu tạo trên Revit đang mở")["tools"])

    def test_qs_introduction_and_snapshot_stay_offline(self):
        out = self.route("Tôi là QS, " + EXTRACT, role="")
        self.assertEqual((out["role_id"], out["provider"], out["intent"], out["client_tools"]),
                         (QS, "Hub", BBS, []))
        self.assert_bbs(out)

    def test_bbs_phrasing_with_and_without_accents(self):
        for task in ("BBS từ bản xuất Revit", "Lap bang thong ke thep dai tu ban trich RVT",
                     "Thống kê thanh từ trích xuất Revit", "Kiem uon moc tu bang trich xuat Revit",
                     "Kiểm uốn và móc từ bản trích Revit", "Phuong an cat tu ban trich Revit",
                     "Bảng cắt uốn từ bản trích Revit", EXTRACT + ", không suy đoán cấu tạo",
                     "So sánh chiều dài khai triển thanh thép Revit đã trích",
                     "Kiểm nối chồng thanh thép từ dữ liệu trích xuất Revit",
                     "Review bar bending schedule from a Revit snapshot"):
            with self.subTest(task=task):
                out = self.route(task, role="vn-bim-modeler", tools=[BBS])
                self.assertEqual((out["role_id"], out["client_tools"]), ("vn-bim-modeler", []))
                self.assert_bbs(out)

    def test_independent_rebar_takeoff_including_reinforced_hosts(self):
        for task in ("Bóc riêng cốt thép móng", "Boc cot thep rieng", "Bóc khối lượng thép dầm BTCT",
                     "Bóc tách thép sàn theo BOQ", "Thống kê cốt thép cột bê tông cốt thép 4D/5D",
                     "Bóc thép dầm, thép sàn", "Bóc thép dầm, thép đai",
                     "Đo bóc cốt thép tường", "Lập BBS dầm BTCT", "Thống kê 4 thanh thép thẳng đã đo"):
            with self.subTest(task=task):
                self.assert_bbs(self.route(task + " từ bản trích Revit"))

    def test_concrete_material_and_accompanying_measured_bars_keep_original_route(self):
        for task in ("Bóc bê tông cốt thép móng, cột, dầm, sàn", "Boc BTCT va cop pha",
                     "Đo bê tông kèm thanh thẳng", "Đo bê tông kèm 4 thanh thép thẳng",
                     "Đo bê tông cốt thép kèm bốn thanh thép thẳng đã đo",
                     "Bóc BTCT và thống kê 4 thanh thép đã đo", "Bóc bê tông, chỉ thống kê thanh thép thẳng",
                     "Bóc bê tông, chưa có dữ liệu thép", "Bóc BTCT, không tính tiền thép"):
            with self.subTest(task=task):
                out = self.route(task + " từ bản trích Revit")
                self.assertEqual(out["tools"], [CONCRETE])
                self.assertNotIn("rebar-bbs", out["skills"])

    def test_design_modeling_and_other_materials_do_not_propose_bbs(self):
        for task in ("Thiết kế cốt thép dầm", "Tinh toan bo tri thep dai", "Dựng thép đai",
                     "Đặt các thanh thép có móc", "Tao bo thep dai", "Vẽ cốt thép uốn móc",
                     "Dựng mô hình cốt thép để bóc khối lượng", "Bóc khối lượng kết cấu thép",
                     "Thống kê thanh toán", "Lập thống kê thành tiền", "Kiểm va chạm cốt thép",
                     "Chọn đường kính thép đai", "Nên dùng thép đai cỡ nào", "Bóc khối lượng dầm thép"):
            with self.subTest(task=task):
                out = self.route(task + " trên Revit đang mở")
                self.assertNotEqual(out["intent"], BBS)
                self.assertNotIn(BBS, out["tools"])
                self.assertNotIn("rebar-bbs", out["skills"])

    def test_parameter_request_stays_a_parameter_review(self):
        out = self.route("Kiểm tra tham số thép đai từ bản trích Revit")
        self.assertEqual(out["tools"], ["revit_review_parameters", "read_report"])

    def test_live_revit_prefers_pin_and_read_only_calls_then_hub(self):
        for prefix in ("", "mcp__RevitBridge__"):
            with self.subTest(prefix=prefix):
                out = self.route(LIVE, peers=[prefix + t for t in reversed(PEERS)])
                self.assert_bbs(out)
                self.assertEqual((out["intent"], out["provider"]), ("revit", "RevitBridge"))
                self.assertEqual(out["client_tools"], [prefix + t for t in PIN + READ])
                self.assertIn("live-revit", out["skills"])
                for term in ("PID", "ghim", "mã tài liệu", BBS + " sau khi đủ bản trích"):
                    self.assertIn(term, out["next_step"])

    def test_pinned_reader_does_not_need_a_switch(self):
        peers = [PIN[0], PIN[3], PIN[4], READ[0]]
        out = self.route("Boc cot thep tren RVT dang mo", peers=peers)
        self.assert_bbs(out)
        self.assertEqual(out["client_tools"], peers)

    def test_partial_bridge_never_falls_back_to_native(self):
        for missing in (PIN[0], PIN[3], PIN[4]):
            with self.subTest(missing=missing):
                out = self.route(LIVE, peers=[t for t in PEERS if t != missing])
                self.assert_stopped(out, "unavailable")
                self.assertEqual(out["provider"], "RevitBridge")

    def test_hub_names_do_not_identify_a_peer(self):
        self.assert_stopped(self.route(LIVE, peers=[BBS], tools=[BBS]), "unavailable")
        out = self.route(LIVE, peers=HUB)
        self.assertEqual((out["provider"], out["client_tools"], out["tools"]), ("Hub", [], [*NATIVE, BBS]))
        self.assertIn("rebar-bbs", out["skills"])

    def test_missing_worker_blocks_both_sources(self):
        for text in (EXTRACT, LIVE):
            out = self.route(text, tools=OTHER, peers=[*PEERS, BBS])
            self.assert_stopped(out)
            self.assertEqual(out["intent"], BBS)
            self.assertIn("Chưa bật", out["reason"])

    def test_never_assume_a_source_or_open_a_model(self):
        for task in ("Lập BBS", "Bóc cốt thép", "Thống kê thép đai từ bản trích", "Bóc cốt thép Revit",
                     "Kiem BBS Revit ngoai tuyen", "BBS trên Revit chưa có bản trích", "BBS Revit chưa có hồ sơ"):
            with self.subTest(task=task):
                out = self.route(task)
                self.assert_stopped(out)
                self.assertEqual(out["intent"], BBS)

    def test_missing_bar_data_stops_before_any_read(self):
        for task in (EXTRACT, LIVE):
            for detail in ("chưa được bàn giao", "chưa có bản trích", "chưa có dữ liệu", "thiếu ID",
                           "trùng Mark", "không có host_id", "không có tầng", "chua co mac thep",
                           "không có đường kính", "thiếu số lượng", "không có mã hình", "không có chiều dài",
                           "thiếu đường tim", "thiếu chiều dài cây", "không có kerf_mm", "không có lần sửa",
                           "không có type_id", "không có tọa độ", "không có hook_ids", "không có hao đường cắt",
                           "không có document"):
                with self.subTest(task=task, detail=detail):
                    self.assert_stopped(self.route(task + ", " + detail))

    def test_unsupported_set_or_geometry_needs_measured_evidence(self):
        for detail in ("bộ thanh không đều", "đường tim không đồng phẳng", "chỉ có hộp bao"):
            with self.subTest(detail=detail):
                self.assert_stopped(self.route(EXTRACT + ", " + detail))

    def test_optional_history_and_absent_hooks_are_allowed(self):
        for detail in ("chưa có bản chốt trước", "không có baseline", "thanh thẳng không có móc",
                       "không có nối chồng"):
            with self.subTest(detail=detail):
                self.assert_bbs(self.route(EXTRACT + ", " + detail))

    def test_wrong_or_competing_sources_need_clarification(self):
        for task in (EXTRACT + " hoặc Revit đang mở", LIVE + " và CAD", EXTRACT + ", sai lần sửa",
                     LIVE + ", nhầm tài liệu", EXTRACT + " hoặc IFC", EXTRACT + ", sai revision"):
            with self.subTest(task=task):
                self.assert_stopped(self.route(task), "clarify")

    def test_denial_practice_and_resume_take_precedence(self):
        for task in (EXTRACT, LIVE):
            for detail in ("thiếu quyền", "bị từ chối", "kết quả chưa rõ"):
                self.assert_stopped(self.route(task + ", " + detail), "unavailable")
            mock = self.route(task, mode="mock_mode")
            self.assertEqual((mock["intent"], mock["tools"], mock["client_tools"]),
                             ("practice", ["onboarding_step"], []))
            resume = self.route("Tiếp tục " + task)
            self.assertEqual((resume["tools"], resume["client_tools"]), (["project_resume"], []))
