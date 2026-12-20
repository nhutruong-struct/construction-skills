"""The input sentences belong to the plans, never the routing implementation."""
import re
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from examples.workbench.proof import specifications
from servers import coach, practice, runtime, work_router
from servers.catalog import ROOT
from servers.routing import normalize
from tests.test_workbench import route
from tests.test_work_router import REVIT


def assignments():
    specs = specifications()
    rows = []
    for path in (ROOT / "docs").glob("roles-*-plan.md"):
        for num, part in re.findall(r'<a id="audit-(\d+)"></a>(.*?)(?=<a id=|\Z)',
                                    path.read_text(encoding="utf-8"), re.S):
            role = re.findall(r'\[\x60(vn-[a-z-]+)\x60\]', part)[0]
            texts, = re.findall(r'<!-- ROUTE-TRIAL -->(.*?)<!-- /ROUTE-TRIAL -->', part, re.S)
            old, new = re.findall(r'“([^”]+)”', texts)
            rows.append((int(num), role, specs[role]["tool"], specs[role]["ask"], old, new))
    return sorted(rows)


class RoleAssignments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = assignments()

    def test_original_and_alternate_wording(self):
        self.assertEqual([r[0] for r in self.cases], list(range(1, 37)))
        self.assertEqual({r[1] for r in self.cases}, practice.evidence_profiles())
        for number, role, tool, original, alternate, _ in self.cases:
            for text in (original, alternate):
                with self.subTest(role=number, text=text):
                    got = route(text, role)
                    self.assertEqual((got["status"], got["role_id"], got["intent"], got["tools"][:1]),
                                     ("ready", role, tool, [tool]))
                    self.assertEqual(got["client_tools"], [])

    def test_proposed_work_is_gated_per_role(self):
        limits = {22: ("survey_point_compare", "sổ đợt đo"),
                  31: ("cde_check_delivery", "năm nguồn"),
                  33: ("fm_workorder_review", "quá hạn kỳ trước")}
        for number, role, _, _, _, text in self.cases:
            with self.subTest(role=number):
                got = route(text, role)
                self.assertEqual((got["role_id"], got["client_tools"]), (role, []))
                entry = practice.directory().get(role)
                if entry:
                    self.assertEqual((got["intent"], got["tools"][:1]), (entry.tool, [entry.tool]))
                    self.assertIn(entry.skill, got["skills"])
                    self.assertIn("source_id", got["next_step"])
                    self.assertIn(entry.profile, got["next_step"])
                elif number in limits:
                    tool, scope = limits[number]
                    self.assertEqual((got["status"], got["intent"], got["tools"][:1]),
                                     ("ready", tool, [tool]))
                    self.assertIn(scope, got["next_step"])
                else:
                    self.assertEqual((got["intent"], got["status"], got["tools"]),
                                     ("unsupported_assignment", "unavailable", []))

    def test_known_role_and_worker_are_both_required(self):
        role = "vn-planning-engineer"
        entry = SimpleNamespace(tool="period_demo", skill="demo-reconcile", profile="R18",
                                first="Rà bảng chuyển mã.", title="Đối chiếu hai kỳ")
        statement = "UID đổi giữa hai kỳ. Đối chiếu mã công việc 0007."
        args = dict(statement=statement, role_id=role, client_tools=REVIT)
        ctx = SimpleNamespace(mode="read_only")
        with patch("servers.practice.directory", return_value={role: entry}):
            for available in ({"read_report"}, {"read_report", entry.tool}):
                got = work_router.run(ctx, "work_route", args, available)
                card = coach.step(role, "draft", available)
                if entry.tool in available:
                    self.assertEqual(got["tools"], [entry.tool, "read_report"])
                    self.assertIn(entry.tool, card["tools"])
                    for hint in (card["guide"], got["next_step"]):
                        self.assertIn("source_id", hint)
                        self.assertIn(entry.profile, hint)
                else:
                    self.assertEqual((got["status"], got["tools"]), ("unavailable", []))
                    self.assertNotIn(entry.tool, str(got))
                    self.assertNotIn(entry.tool, str(card))
                self.assertFalse(got["client_tools"])
            self.assertEqual(route(self.cases[19][-1], "vn-project-manager")["tools"], [])
            self.assertNotIn(entry.tool, coach.step(role, "practice", {entry.tool})["tools"])

    def test_missing_sources_and_denied_rights_do_not_trigger_host_access(self):
        for number, role, _, original, alternate, new in self.cases:
            for text in (original, alternate, new):
                for prefix, status in (("Thiếu nguồn.", "needs_input"),
                                       ("Chưa xác nhận quyền đọc.", "unavailable"),
                                       ("Chưa chọn phiên đích.", "needs_input")):
                    with self.subTest(role=number, request=text, guard=prefix):
                        got = runtime.run(SimpleNamespace(mode="read_only"), "work_route", dict(
                            statement=f"{prefix} {text} Revit đang mở.", role_id=role, client_tools=REVIT))
                        self.assertEqual((got["status"], got["tools"], got["client_tools"]), (status, [], []))
                        if status == "needs_input":
                            self.assertEqual(got["question"].count("?"), 1)
                            self.assertIn("PID" if "đích" in prefix else "lần sửa", got["question"])
        self.assertIn("TaskUID", route("Thiếu bảng chuyển mã. " + self.cases[17][-1],
                                        "vn-planning-engineer")["question"])

    def test_exclusions_are_not_commands_or_missing_evidence(self):
        for text in ("Đừng kiểm phiếu bảo trì tháng này, tính tỷ lệ cho tôi.",
                     "Không chạy fm_workorder_review.", "Không cần rà phiếu bảo trì WO-20.",
                     "Không được phép kiểm phiếu bảo trì.", "Chưa được cấp quyền chạy fm_workorder_review."):
            got = route(text, "vn-facility-manager")
            self.assertIn(got["status"], ("clarify", "unavailable"))
            self.assertFalse(got["tools"])
            self.assertFalse(got["client_tools"])
        text = "Đừng rà mô hình tính ETABS, chỉ so nội lực hai lần xuất ETABS."
        self.assertEqual(route(text, "vn-structural-engineer")["intent"], "csi_results_compare")
        self.assertEqual(route("Rà sổ NCR còn mở, có phiếu không đúng lô.",
                               "vn-site-qa-qc")["intent"], "site_evidence_review")

    def test_role_conflict_never_selects_a_cached_job(self):
        for text in ("Tôi là QS kiêm QA/QC, rà sản lượng thanh toán.",
                     "Tôi không còn là QS, rà sản lượng thanh toán.", "fm_workorder_review"):
            result = route(text, "vn-quantity-surveyor")
            self.assertEqual((result["status"], result["tools"], result["client_tools"]), ("clarify", [], []))
            self.assertEqual(result["question"].count("?"), 1)

    def test_alternative_codes_and_word_order(self):
        for role, tool, text in (
            ("vn-site-engineer", "site_output_reconcile",
             "Biên bản chỉ 17, khu D đã thi công 22 m² theo kế hoạch 32 m²."),
            ("vn-construction-surveyor", "survey_point_compare",
             "Sai số từng trục tính bằng mm tại điểm thực đo G153?"),
            ("vn-planning-engineer", "progress_quantity_track",
             "Nghiệm thu và sản lượng so với dự kiến từng mũi tháng này?"),
        ):
            self.assertEqual(route(normalize(text), role)["intent"], tool)
