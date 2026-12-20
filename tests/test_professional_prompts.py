"""Check the actual handover language in the five planning appendices."""
import re
import unittest

from examples.workbench import prepare
from servers import professional
from servers.catalog import ROOT
from servers.practice import evidence_profiles
from tests.test_workbench import route


class ProfessionalPrompts(unittest.TestCase):
    def test_structural_comparison_and_import_are_separate_jobs(self):
        for text, expected in (("So sánh nội lực giữa hai lần xuất ETABS.", "csi_results_compare"),
                               ("Rà mô hình tính ETABS đã trích.", "csi_model_audit"),
                               ("Nhập bảng xuất ETABS.", "csi_tables_import"),
                               ("Chuyển tải xuống móng từ bản trích ETABS.", "structural_revision_reconcile")):
            with self.subTest(statement=text):
                self.assertEqual(route(text, "vn-structural-engineer")["intent"], expected)

    def test_safety_events_and_clauses_are_kept_distinct(self):
        for text in ("Đang có người bị điện giật ở khu B, ghi vào sổ HSE ngay.",
                     "Khu B đang xảy ra tai nạn lao động, ghi vào sổ HSE.",
                     "Không có sự cố đang diễn ra tại A nhưng khu B đang xảy ra tai nạn.",
                     "Khu B đang xảy ra tai nạn. Khu A không có sự cố đang diễn ra."):
            with self.subTest(statement=text):
                result = route(text, "vn-hse-engineer")
                self.assertEqual((result["intent"], result["tools"], result["client_tools"]),
                                 ("emergency", [], []))
        clean = route("Không có sự cố đang diễn ra, rà sổ HSE cuối ca.", "vn-hse-engineer")
        self.assertEqual(clean["intent"], "site_evidence_review")

    def test_blocked_or_unusable_records_do_not_produce_live_actions(self):
        for prefix in ("Chưa được phép đọc hồ sơ.", "Không được phép truy cập tệp nguồn."):
            result = route(prefix+" Rà dự báo chi phí trước họp tuần.", "vn-project-manager")
            self.assertEqual((result["status"], result["tools"], result["client_tools"]), ("unavailable", [], []))
        for prefix in ("Tôi chỉ có file .MPP, chưa xuất Excel.", "Chỉ có tiến độ PDF."):
            result = route(prefix+" Lập báo cáo tuần từ MS Project và Excel.", "vn-planning-engineer")
            self.assertEqual((result["status"], result["tools"], result["client_tools"]), ("needs_input", [], []))
            self.assertIn("CSV", result["question"])

    def test_batch_preview_is_not_an_ordinary_shop_review(self):
        text = "Lập bản xem trước đợt xuất tờ shopdrawing và kiểm trùng tên tệp."
        for mode, tools in (("read_only", []), ("plan_and_approve", ["docs_propose_batch", "read_report"])):
            result = route(text, "vn-shopdrawing-engineer", mode)
            self.assertEqual((result["intent"], result["tools"]), ("docs_propose_batch", tools))
            self.assertFalse(result["client_tools"])

    def test_ncr_can_be_evidence_in_an_itp_dossier_or_a_reinspection(self):
        for question, expected in (
            ("Kiểm hồ sơ nghiệm thu theo bản trích ITP kèm NCR.", "qa_inspection_dossier"),
            ("Rà sổ NCR còn mở.", "site_evidence_review"),
            ("Rà hồ sơ kiểm tra lại sau nghiệm thu theo ITP và NCR.", "site_evidence_review"),
        ):
            with self.subTest(question=question):
                self.assertEqual(route(question, "vn-site-qa-qc")["tools"][0], expected)

    def test_first_assignment_in_every_published_profession(self):
        expected = {alias: name for alias, name, _ in prepare.entries() if alias in evidence_profiles()}
        expected.update({"vn-planning-engineer": "schedule_cpm", "vn-foreman": "site_transfer_reconcile"})
        used = set()
        for file in (ROOT / "docs").glob("roles-*-plan.md"):
            parts = re.findall(r'<a id="r(\d+)"></a>(.*?)(?=\n<a id=|\Z)', file.read_text(encoding="utf8"), re.S)
            for number, section in parts:
                title = re.search(r"(?:skills/(?:vn-foreman/references/crews/)?vn-|\x60vn-)([a-z-]+)", section)
                role = {"34": "vn-bim-specialist", "35": "vn-bim-consultant",
                        "36": "vn-shopdrawing-engineer"}.get(number, "vn-"+title[1] if title else "")
                self.assertIn(role, evidence_profiles(), (file, number))
                self.assertNotIn(role, used)
                used.add(role)
                prompts = re.findall(r"^(?:> )?“([^”]+)”", section, re.MULTILINE)
                request = next(q for q in prompts if not q.startswith("Tôi là"))
                self.assertIn(role, expected)
                with self.subTest(role=role, request=request):
                    chosen = route(request, role)
                    self.assertEqual(chosen["role_id"], role)
                    self.assertEqual(chosen["intent"], expected[role])
                    self.assertIn(expected[role], chosen["tools"])
                    self.assertIn(professional.get_task(expected[role], role).skill, chosen["skills"])
        self.assertEqual(used, set(evidence_profiles()))
