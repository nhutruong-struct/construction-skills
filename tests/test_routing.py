"""Routing regression tests. Optional Node check exercises the exact offline JS."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import patch

from servers import coach
from servers.routing import lexicon, match, normalize
from servers.start import SKILLS, body, roles

ROOT = Path(__file__).resolve().parents[1]
TITLES = {role: body(SKILLS / role).strip().splitlines()[0][2:] for role in roles()}
EXAMPLES = {
    "Em vừa làm QS thầu phụ MEP, gửi hồ sơ cho PM": "vn-quantity-surveyor",
    "toi vua nhan viec ky su hien truong": "vn-site-engineer",
    "Em là kỹ sư QA/QC của tổng thầu": "vn-site-qa-qc",
    "Tôi không phải là QS, tôi là kỹ sư đấu thầu": "vn-tender-engineer",
    "I am a site engineer reporting to a project manager": "vn-site-engineer",
    "KTS cảnh quan": "vn-landscape-architect",
    "New landscape architect": "vn-landscape-architect",
    "Tôi làm kế toán công trình, phối hợp với thủ kho": "vn-site-accountant",
    "kỹ sư M&E": "vn-mep-engineer",
    "thợ điện nước": "vn-foreman",
    "thợ hàn và thợ sắt": "vn-foreman",
    "em phụ trách BIM và kiểm tra va chạm": "vn-bim-coordinator",
    "Trắc đạc - đo hoàn công": "vn-construction-surveyor",
    "kỹ sư trắc địa đo hiện trạng": "vn-survey-engineer",
    "Làm BIM, dựng mô hình cửa": "vn-bim-modeler",
    "I am BIM Manager for a MEP contractor": "vn-bim-manager",
    "Tôi phụ trách bóc tách khối lượng": "vn-quantity-surveyor",
    "tổ trưởng tổ thợ": "vn-foreman",
    "tôi là kỹ sư QA/QC của tư vấn giám sát": "vn-supervision-consultant",
    "tôi giám sát thi công M&E cho nhà thầu": "vn-mep-site-engineer",
    "tôi là kỹ sư M&E hiện trường": "vn-mep-site-engineer",
    "tôi là kỹ sư MEP công trường": "vn-mep-site-engineer",
    "tôi là kỹ sư thi công M&E": "vn-mep-site-engineer",
    "tôi làm phòng LAS": "vn-materials-technician",
    "tôi là nhân viên phòng thí nghiệm": "vn-materials-technician",
    "tôi lấy mẫu bê tông": "vn-materials-technician",
    "tôi làm testing and commissioning": "vn-commissioning-engineer",
    "tôi làm chạy thử nghiệm thu hệ thống": "vn-commissioning-engineer",
    "tôi là kỹ sư phòng cháy": "vn-fire-protection-engineer",
    "tôi làm thẩm duyệt PCCC": "vn-fire-protection-engineer",
    "tôi là kỹ sư định giá": "vn-estimator",
    "tôi là kỹ sư QA/QC nhà thầu gửi cho tư vấn giám sát": "vn-site-qa-qc",
    "tôi là QS báo cáo cho kỹ sư QA/QC của tư vấn giám sát": "vn-quantity-surveyor",
    "tôi là kỹ sư giám sát thi công của chủ đầu tư, tôi ghi nhật ký giám sát": "vn-supervision-consultant",
    "tôi là kỹ sư giám sát thi công của chủ đầu tư, tôi thuộc ban QLDA": "vn-owner-pmu",
    "tôi làm hồ sơ thanh toán, rà giá trị theo hợp đồng": "vn-contract-claims",
    "tôi là document controller, theo dõi phát hành và thu hồi bản vẽ": "vn-closeout-engineer",
    "tôi kiểm soát tài liệu dự án, điều phối công văn": "vn-project-coordinator",
    "Tôi là chủ đầu tư": "vn-owner-pmu",
    "tôi làm việc cho chủ đầu tư": "vn-owner-pmu",
    "tôi là kỹ sư của ban quản lý dự án": "vn-owner-pmu",
    "tôi làm việc cho chủ đầu tư, phụ trách QS": "vn-quantity-surveyor",
    "tôi là kỹ sư MEP nhà thầu, phối hợp bản vẽ cơ điện": "vn-mep-engineer",
    "tôi là kỹ sư MEP của nhà thầu, theo dõi lắp đặt cơ điện": "vn-mep-site-engineer",
    "tôi là QA/QC nhà thầu, kiểm hồ sơ đổ bê tông": "vn-site-qa-qc",
}
CREW_EXAMPLES = {
    "tôi đổ bê tông": "vn-concrete-crew",
    "tôi làm giàn giáo": "vn-scaffolding-crew",
    "tôi lắp dựng giàn giáo": "vn-scaffolding-crew",
    "tôi làm chống thấm": "vn-waterproofing-crew",
    "tôi là thợ lát gạch": "vn-finishing-crew",
    "tôi móc cáp cẩu": "vn-crane-signaller",
    "tôi là thợ ống nước": "vn-mep-installer",
}
AMBIGUOUS = {
    "BIM": {"vn-bim-modeler", "vn-bim-coordinator", "vn-bim-manager", "vn-bim-specialist", "vn-bim-consultant"},
    "Em làm trắc đạc": {"vn-survey-engineer", "vn-construction-surveyor"},
    "tôi làm QS kiêm QA/QC": {"vn-quantity-surveyor", "vn-site-qa-qc"},
    "tôi là kỹ sư giám sát thi công của chủ đầu tư": {"vn-supervision-consultant", "vn-owner-pmu"},
    "tôi làm thanh quyết toán": {"vn-contract-claims", "vn-closeout-engineer"},
    "tôi làm hồ sơ thanh toán": {"vn-contract-claims", "vn-closeout-engineer"},
    "tôi là document controller": {"vn-project-coordinator", "vn-closeout-engineer"},
    "tôi làm quyết toán công trình": {"vn-contract-claims", "vn-closeout-engineer"},
    "tôi kiểm soát tài liệu dự án": {"vn-project-coordinator", "vn-closeout-engineer"},
    "tôi làm kỹ thuật cơ điện": {"vn-mep-engineer", "vn-mep-site-engineer"},
    "tôi giám sát thi công cho nhà thầu": {"vn-site-qa-qc", "vn-site-engineer"},
    "Tôi là kỹ sư MEP của nhà thầu": {"vn-mep-engineer", "vn-mep-site-engineer"},
    "tôi là kỹ sư MEP nhà thầu": {"vn-mep-engineer", "vn-mep-site-engineer"},
}
UNKNOWN = ["", "chưa rõ việc", "Em không làm QS", "hẹn 3 PM", "fooQS", "constructor", "gửi cho PM",
           "tôi từng là chủ đầu tư", "tôi không làm việc cho chủ đầu tư", "tôi gửi hồ sơ cho chủ đầu tư",
           "tôi không đổ bê tông"]


class Routing(unittest.TestCase):
    def test_new_folder_title(self):
        # Simulate a community role without a central lexicon entry.
        lexicon.cache_clear()
        try:
            with patch("servers.routing.roles", return_value=["vn-new-role"]), \
                    patch("servers.routing.body", return_value="# Giám sát lắp kính"):
                for text in ("vn-new-role", "Em làm giám sát lắp kính"):
                    self.assertEqual(match(text)["role_id"], "vn-new-role")
        finally:
            lexicon.cache_clear()

    def test_titles(self):
        # Curated roles also support shorthand and task cues.
        declared = json.loads((ROOT / "schemas/roles.json").read_text(encoding="utf-8"))["roles"]
        self.assertGreaterEqual(len(declared), 33)
        for role in declared:
            title = TITLES[role]
            for text in (role, title, normalize(title), *declared[role]["titles"]):
                with self.subTest(text=text):
                    self.assertEqual(match(text)["role_id"], role)

    def test_statements(self):
        for text, role in EXAMPLES.items():
            with self.subTest(text=text):
                self.assertEqual(match(text), {"status": "matched", "role_id": role,
                                               "candidates": [role], "question": ""})
                self.assertEqual(coach.start(text)["role_id"], role)

    def test_foreman_opens_the_specific_crew_ledger(self):
        for text, crew in CREW_EXAMPLES.items():
            with self.subTest(text=text):
                result = coach.start(text)
                self.assertEqual(result["role_id"], "vn-foreman")
                self.assertEqual(result["resource"], f"skill://vn-foreman/references/crews/{crew}.md")
                self.assertIn(f"templates/{crew}.csv", result["message"])
                self.assertIn("Đội trưởng nhập thay", result["message"])

    def test_clarify(self):
        for text, ids in AMBIGUOUS.items():
            with self.subTest(text=text):
                result = match(text)
                self.assertEqual(result["status"], "ambiguous")
                self.assertIsNone(result["role_id"])
                self.assertCountEqual(result["candidates"], ids)
                self.assertTrue(result["question"].endswith("?"))
                self.assertEqual(coach.start(text)["question"], result["question"])
        for text in UNKNOWN:
            with self.subTest(text=text):
                result = match(text)
                self.assertEqual(result["status"], "unknown")
                self.assertIsNone(result["role_id"])
                self.assertEqual(result["candidates"], [])
                self.assertTrue(result["question"])

    def test_english_questions_cover_every_group_and_affiliation(self):
        # These prompts appear before a role card is selected.
        translations = {}
        for path in (ROOT / "templates").glob("en-*.json"):
            if path.name != "en-library.json":
                translations.update(json.loads(path.read_text("utf8")))
        rules = lexicon()
        questions = {rules["choose"], rules["unknown"]}
        for choices in rules["index"].values():
            questions.update(ask for _, _, _, ask in choices if ask)
        for question in sorted(questions):
            with self.subTest(question=question):
                self.assertIn(question, translations)
                self.assertNotEqual(translations[question], question)
                self.assertTrue(translations[question].endswith("?"))

    @unittest.skipUnless(shutil.which("node"), "Node is optional for JS parity tests")
    def test_html_parity(self):
        page = (ROOT / "templates/guide.html.in").read_text(encoding="utf-8")
        code = page.split('<script id="routing">', 1)[1].split('</script>', 1)[0]
        texts = [*TITLES.values(), *EXAMPLES, *AMBIGUOUS, *CREW_EXAMPLES, *UNKNOWN]
        texts.extend([normalize(text) for text in texts])
        script = code + """
const data = JSON.parse(require('fs').readFileSync(0,'utf8'));
console.log(JSON.stringify([false,true].map(crew=>data.texts.map(s=>matchRole(s,data.rules,crew)))));
"""
        result = subprocess.run([shutil.which("node"), "-e", script], check=True,
                                input=json.dumps({"rules": lexicon(), "texts": texts}),
                                encoding="utf-8", capture_output=True, timeout=10)
        expected = [[match(text, with_crew=crew) for text in texts] for crew in (False, True)]
        self.assertEqual(json.loads(result.stdout), expected)
