"""Route Revit opening lots against synthetic catalogs without invoking a worker."""
from types import SimpleNamespace
import unittest

from servers import work_router
from servers.catalog import Schema


QS = "vn-quantity-surveyor"
OPENINGS = "revit_opening_lot_review"
SOLID = "revit_wall_lot_review"
NATIVE = ["native_status", "revit_read", "read_report"]
LEGACY = [SOLID, "wall_lot_review", "revit_check_wall", "revit_review_parameters", "qs_wall_boq",
          "qa_inspection_dossier", "planning_lookahead", "onboarding_step", *NATIVE]
HUB = [OPENINGS, *LEGACY]
PIN = ["revit_list_available_targets", "revit_switch_target", "revit_health",
       "revit_get_current_target", "revit_get_document_state"]
READ = ["revit_get_element_details", "revit_get_type_parameters", "revit_get_element_parameters"]
PEERS = [*PIN, *READ, "revit_get_selected_elements", "revit_send_code_to_revit", "revit_create_line_based_element"]
EXTRACT = "Đối chiếu lô tường có cửa và lỗ mở 4D/5D từ bản trích Revit"
LIVE = "Đối chiếu lô tường có cửa 4D/5D trên Revit đang mở"


class OpeningLotRoute(unittest.TestCase):
    def test_wall_construction_wording(self):
        out = self.route("Đối chiếu công tác xây tường có cửa và lỗ mở 4D/5D từ bản trích Revit")
        self.assertEqual(out["tools"], [OPENINGS])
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

    def assert_evidence(self, out):
        self.assertIn("wall-lot-review", out["skills"])
        for term in ("lần sửa", "insert", "host", "kích thước", "tọa độ", "ô cắt thật", "mm", "chữ nhật",
                     "Không dùng kích thước cánh cửa danh nghĩa", "Area", "Volume", "quy tắc trừ lỗ",
                     "WBS", "BOQ", "ngày chốt"):
            self.assertIn(term, out["next_step"])

    def assert_stopped(self, out, status="needs_input"):
        self.assertEqual((out["status"], out["tools"], out["client_tools"]), (status, [], []))
        if status == "needs_input":
            self.assertEqual(out["question"].count("?"), 1)

    def test_qs_extract_uses_only_opening_review(self):
        out = self.route("Tôi là QS, " + EXTRACT.lower(), role="")
        self.assertEqual((out["role_id"], out["status"], out["intent"]), (QS, "ready", OPENINGS))
        self.assertEqual((out["provider"], out["tools"], out["client_tools"]), ("Hub", [OPENINGS], []))
        self.assert_evidence(out)

    def test_door_or_rectangle_with_other_lot_cues(self):
        for statement in ("Doi chieu lo tuong co cua di WBS/BOQ tu ban trich RVT",
                          "Đối chiếu lô tường có cửa đi từ bản trích Revit",
                          "Kiểm lô tường có lỗ mở chữ nhật từ bản trích Revit",
                          "Kiểm lô tường có lỗ mở chữ nhật 4D và 5D từ bản xuất Revit",
                          "Kiểm lô tường 4D/5D từ bản trích Revit, có lỗ mở",
                          "Đối chiếu lô tường Revit đã trích, cửa đi/lỗ mở chữ nhật, tiến độ, BOQ và ITP"):
            with self.subTest(statement=statement):
                out = self.route(statement, tools=[OPENINGS])
                self.assertEqual((out["tools"], out["client_tools"]), ([OPENINGS], []))

    def test_live_is_pinned_before_reading_only_the_assigned_elements(self):
        for prefix in ("", "mcp__RevitBridge__"):
            with self.subTest(prefix=prefix):
                peers = [prefix + t for t in reversed(PEERS)]
                out = self.route(LIVE, peers=peers)
                self.assertEqual((out["status"], out["provider"], out["tools"]), ("ready", "RevitBridge", [OPENINGS]))
                self.assertEqual(out["client_tools"], [prefix + t for t in [*PIN, *READ]])
                self.assertEqual(out["skills"][-2:], ["live-revit", "wall-lot-review"])
                self.assertIn("PID", out["next_step"])
                self.assertIn("ghim", out["next_step"])
                self.assertIn(OPENINGS + " sau khi đủ bản trích", out["next_step"])
                self.assert_evidence(out)

    def test_incomplete_pin_stops_at_the_bridge(self):
        for missing in (PIN[0], PIN[3], PIN[4]):
            with self.subTest(missing=missing):
                out = self.route(LIVE, peers=[t for t in PEERS if t != missing])
                self.assertEqual(out["provider"], "RevitBridge")
                self.assert_stopped(out, "unavailable")

    def test_hub_review_name_never_counts_as_a_bridge(self):
        self.assert_stopped(self.route(LIVE, tools=[OPENINGS], peers=[OPENINGS]), "unavailable")
        out = self.route(LIVE, peers=HUB)
        self.assertEqual((out["provider"], out["client_tools"], out["tools"]), ("Hub", [], [*NATIVE, OPENINGS]))

    def test_missing_worker_never_downgrades_or_starts_reading(self):
        for statement in (EXTRACT, LIVE, EXTRACT.replace("có cửa và lỗ mở", "cửa đi/lỗ mở chữ nhật")):
            with self.subTest(statement=statement):
                out = self.route(statement, tools=LEGACY, peers=[*PEERS, OPENINGS])
                self.assert_stopped(out)
                self.assertIn("Chưa bật", out["reason"])

    def test_missing_extract_or_handover(self):
        for suffix in ("", " ngoại tuyến", " chưa có bản trích", " chưa được bàn giao"):
            with self.subTest(suffix=suffix):
                out = self.route("Đối chiếu lô tường có cửa 4D/5D Revit" + suffix)
                self.assert_stopped(out)
                self.assert_evidence(out)

    def test_missing_cut_measurements_or_codes_prevent_both_routes(self):
        for statement in (EXTRACT, LIVE):
            for detail in ("thiếu dữ liệu", "chưa được bàn giao", "không có tọa độ", "không có kích thước ô cắt",
                           "thiếu ID insert", "không có host", "chưa có Area", "không có Volume",
                           "không có quy tắc trừ lỗ", "thiếu WBS", "không có BOQ"):
                with self.subTest(statement=statement, detail=detail):
                    self.assert_stopped(self.route(statement + ", " + detail))

    def test_nominal_leaf_sizes_are_insufficient(self):
        for detail in ("chỉ có kích thước cánh cửa danh nghĩa", "chỉ có kích thước cửa danh nghĩa"):
            with self.subTest(detail=detail):
                out = self.route(EXTRACT + ", " + detail)
                self.assert_stopped(out)
                self.assert_evidence(out)

    def test_unsupported_geometry_stops_before_reading(self):
        for statement in (EXTRACT, LIVE):
            for shape in ("tường cong", "lỗ bất quy tắc", "lỗ mở bất quy tắc", "lỗ mở không phải chữ nhật",
                          "lỗ mở hình tròn"):
                with self.subTest(statement=statement, shape=shape):
                    self.assert_stopped(self.route(statement + ", " + shape))

    def test_solid_walls_and_negated_lists_keep_the_solid_review(self):
        for description in ("đặc", "không có lỗ mở", "không có cửa", "đặc không có cửa đi và lỗ mở",
                            "đặc, 0 lỗ mở", "đặc, số lỗ mở bằng 0",
                            "không có lỗ mở hoặc cửa đi", "không có cửa đi/lỗ mở chữ nhật"):
            for source in ("từ bản trích Revit", "trên Revit đang mở"):
                with self.subTest(description=description, source=source):
                    out = self.route(f"Đối chiếu lô tường {description} 4D/5D {source}")
                    self.assertEqual(out["tools"], [SOLID])

    def test_a_negation_does_not_hide_other_openings(self):
        out = self.route("Đối chiếu lô tường không có cửa đi nhưng có lỗ mở chữ nhật 4D/5D từ bản trích Revit")
        self.assertEqual(out["tools"], [OPENINGS])

    def test_other_scopes_remain_separate(self):
        for statement, worker in (("Đối chiếu lô tường có cửa 4D/5D từ bản trích", "wall_lot_review"),
                                  ("Bóc khối lượng tường có cửa từ bản trích", "qs_wall_boq"),
                                  ("Kiểm tra tham số tường có cửa từ bản trích Revit", "revit_review_parameters")):
            with self.subTest(statement=statement):
                out = self.route(statement)
                self.assertIn(worker, out["tools"])
                self.assertNotIn(OPENINGS, out["tools"])

    def test_source_rights_and_mock_guards_run_first(self):
        for statement in (EXTRACT + " hoặc Revit đang mở", LIVE + " và CAD", EXTRACT + ", sai lần sửa"):
            self.assert_stopped(self.route(statement), "clarify")
        for statement in (EXTRACT, LIVE):
            for reason in ("thiếu quyền", "bị từ chối", "kết quả chưa rõ"):
                self.assert_stopped(self.route(statement + ", " + reason), "unavailable")
            out = self.route(statement, mode="mock_mode")
            self.assertEqual((out["intent"], out["tools"], out["client_tools"]), ("practice", ["onboarding_step"], []))
