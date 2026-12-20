import csv
from datetime import date
from io import StringIO
import json
import re
import unittest

from servers.catalog import ROOT, load, read_tools, validate_case
from servers.ledger import audit, headers
from servers.guide import render
from servers.start import build, roles, STAGES, SKILLS


class Roles(unittest.TestCase):
    def test_html_embeds_matching_notes(self):
        text = render()
        data = json.loads(text.split('id="catalog">', 1)[1].split("</script>", 1)[0])
        self.assertCountEqual(data["roles"], roles())
        self.assertCountEqual(data["stages"], STAGES)
        for role, item in data["roles"].items():
            self.assertEqual(next(csv.reader(StringIO(item["csv"]))), headers(role))
            for stage, note in item["notes"].items():
                self.assertEqual(note, build(role, stage))
        sample = ROOT / "examples/qs-first-assignment.md"
        self.assertEqual(sample.read_text(encoding="utf-8-sig"), build("vn-quantity-surveyor", "practice"))

    def test_portable_onboarding(self):
        available = roles()
        self.assertGreaterEqual(len(available), 33)
        for role in available:
            for stage, module in STAGES.items():
                text = build(role, stage)
                self.assertIn(role, text)
                self.assertIn(module, text)
                self.assertEqual(text.count("```csv"), 2)
                self.assertNotIn("](templates/", text)
        with self.assertRaises(ValueError):
            build("../private", "start")

    def test_learner_notes_do_not_reveal_worked_answers(self):
        from servers.coach import profile
        for role in roles():
            with self.subTest(role=role):
                info = profile(role)
                for stage in STAGES:
                    note = build(role, stage)
                    self.assertNotIn("examples.workbench.proof", note)
                    self.assertNotIn("## Từ câu giao việc đến hồ sơ kiểm lại", note)
                    self.assertNotIn(info["answer"], note)
                    self.assertEqual(info["exercise"] in note, stage == "practice")

    def test_ledgers(self):
        tools = read_tools()
        for role in [*roles(), *STAGES.values()]:
            fields = headers(role)
            extra = ["demo"] * (len(fields) - 5)
            buf = StringIO()
            writer = csv.writer(buf)
            writer.writerow(fields)
            for row in [["A", "QC", "2026-12-10", "DA_DOI_CHIEU", "BB01"],
                        ["B", "QS", "2026-12-17", "CHO", ""],
                        ["C", "PM", "2026-12-18", "MO", "RF02"]]:
                writer.writerow([*row, *extra])
            summary, issues = audit(buf.getvalue().encode(), role, date(2026, 12, 18))
            self.assertEqual(len(issues), 1)
            self.assertEqual(issues[0]["line"], 3)
            case = load(SKILLS / role / "examples/case.json")
            if role in roles():
                self.assertEqual(case["input"]["role_id"], role)
                self.assertEqual({**summary, "report_id": "rep_demo"}, case["output"])
            validate_case({"tool": "records_check", "input": {"role_id": role,
                           "ledger_id": "demo", "as_of": "2026-12-18"}, "output": summary}, tools)
            writer.writerow(["b", "QS", "bad", "CLOSED", "X", *extra])
            summary, _ = audit(buf.getvalue().encode(), role, date(2026, 12, 18))
            self.assertEqual(summary["duplicate_ids"], 1)
            self.assertEqual(summary["incomplete"], 2)

    def test_shift(self):
        data = (ROOT / "examples/site-handover.csv").read_bytes()
        summary, issues = audit(data, "vn-site-qa-qc", date(2026, 12, 18))
        self.assertEqual((summary["records"], summary["incomplete"], summary["overdue"],
                          summary["blocked"]), (3, 1, 1, 2))
        self.assertEqual(issues[-1]["flags"], ["blocked"])
        with self.assertRaises(ValueError):
            audit(data, "vn-site-engineer", date(2026, 12, 18))

    def test_docs_links_and_json(self):
        paths = [*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.md"), *SKILLS.rglob("*.md"),
                 *(ROOT / "examples").rglob("*.md")]
        for path in paths:
            doc = path.read_text(encoding="utf-8")
            for ref in re.findall(r"\]\(([^)]+)\)", doc):
                if "://" not in ref:
                    self.assertTrue((path.parent / ref.split("#")[0]).exists(), f"{path}: {ref}")
            for raw in re.findall(r"```json\s+([\s\S]*?)```", doc):
                json.loads(raw)

    def test_documented_contracts(self):
        doc = (ROOT / "docs/MASTER-BLUEPRINT.md").read_text(encoding="utf-8")
        tools = read_tools()
        for name in tools:
            self.assertIn(f"| `{name}` |", doc)
        phases = re.findall(r"^\| \x60([a-z0-9_]+)\x60 \|[^\n]*\| ([0-9.]+) \|$", doc, re.M)
        self.assertTrue(phases)
        for name, phase in phases:
            if name in tools:
                self.assertEqual(phase, str(tools[name]["phase"]), name)
        example = json.loads(re.search(r"```json\s+([\s\S]*?)```", doc)[1])
        for key in example:
            self.assertEqual(example[key], tools[example["name"]][key])
