"""End-to-end checks for the portable skill export and the single chat note."""
import csv
from codecs import BOM_UTF8
from io import BytesIO, StringIO
from pathlib import PurePosixPath
import re
import unittest
from zipfile import ZipFile

from servers.bundle import build_bundle, chat_note
from servers.coach import profile
from servers.ledger import headers
from servers.start import roles, SKILLS, STAGES, portable


class BundleTests(unittest.TestCase):
    def test_all_specialist_skills_and_roles_are_referenced(self):
        # Only the five onboarding skills share the ZIP's entry point and
        # have a stage ledger instead of a standalone reference.
        expected = {p.parent.name for p in SKILLS.glob("*/SKILL.md")} - set(STAGES.values())
        with ZipFile(BytesIO(build_bundle())) as archive:
            names = {PurePosixPath(name).stem for name in archive.namelist() if "/references/" in name
                     and "/crews/" not in name}
            from servers.route_rules import CREWS
            self.assertEqual({PurePosixPath(n).stem for n in archive.namelist() if "/references/crews/" in n}, set(CREWS))
            for key in CREWS:
                raw = archive.read(f"vn-nhan-viec/assets/crews/{key}.csv").decode("utf-8-sig")
                self.assertEqual(next(csv.reader(StringIO(raw))), headers(key))
            self.assertEqual(names, expected | {"legal-sources"})

    def test_reproducible_single_skill(self):
        data = build_bundle()
        self.assertEqual(build_bundle(), data)
        with ZipFile(BytesIO(data)) as archive:
            self.assertIsNone(archive.testzip())
            files = archive.namelist()
            self.assertEqual(len(set(files)), len(files))
            self.assertEqual([f for f in files if f.endswith("SKILL.md")],
                             ["vn-nhan-viec/SKILL.md"])
            for f in files:
                path = PurePosixPath(f)
                self.assertEqual(path.parts[0], "vn-nhan-viec")
                self.assertNotIn("..", path.parts)
                self.assertNotIn("\\", f)
                self.assertTrue(f.endswith((".md", ".csv", "/LICENSE")))
            entry = archive.read("vn-nhan-viec/SKILL.md").decode("utf-8")
            linked = {"vn-nhan-viec/" + p for p in re.findall(r"\]\(([^)]+)\)", entry)}
            self.assertEqual(set(files) - {"vn-nhan-viec/SKILL.md", "vn-nhan-viec/LICENSE"}, linked)

    def test_portable_skill_includes_both_direct_bridges(self):
        with ZipFile(BytesIO(build_bundle())) as archive:
            route = archive.read("vn-nhan-viec/SKILL.md").decode()
            for skill, provider, prefix in (("live-revit", "RevitBridge", "revit"),
                                            ("live-autocad", "AutoCADBridge", "dwg")):
                guide = archive.read(f"vn-nhan-viec/references/{skill}.md").decode()
                self.assertIn(provider, route)
                self.assertIn(provider, guide)
                self.assertIn(prefix + "_list_available_targets", guide)
                self.assertIn(prefix + "_switch_target", guide)
                self.assertNotIn("examples/case.json", guide)
                self.assertNotIn("servers.local", guide)
                if skill == "live-autocad":
                    for token in ("AutoCAD 2024", "R24.3", "CS_TEST_2024", "setup_gateway",
                                  "setup_plugin", "2.6.0", "AutoCAD 2025", "R25.0", "dwg_get_drawing_info",
                                  "dwg_count_entities", "dwg_create_circle", "CS_TEST_2025"):
                        self.assertIn(token, guide)
                    self.assertNotIn("native_propose", guide)
                    self.assertNotIn("chạy `CSBRIDGE`", guide)

    def test_every_guide_has_correct_work_and_sheet(self):
        with ZipFile(BytesIO(build_bundle())) as archive:
            self.assertGreaterEqual(len(roles()), 33)
            for role in roles():
                with self.subTest(role=role):
                    guide = archive.read(f"vn-nhan-viec/references/{role}.md").decode()
                    links = re.findall(r"\]\(([^)]+)\)", guide)
                    needs_sources = role in {"vn-supervision-consultant", "vn-owner-pmu", "vn-closeout-engineer"}
                    self.assertEqual(links, ["legal-sources.md"] if needs_sources else [])
                    p = profile(role)
                    for key in ("title", "product", "steps", "exercise", "answer", "safeguards", "basis", "mapping"):
                        self.assertIn(portable(p[key]), portable(guide))
                    self.assertIn(portable(p["worked"]), guide)
                    self.assertLess(guide.index(p["exercise"]), guide.index(p["answer"]))
            for skill in [*roles(), *STAGES.values()]:
                raw = archive.read(f"vn-nhan-viec/assets/{skill}.csv")
                self.assertTrue(raw.startswith(BOM_UTF8), skill)
                sheet = raw.decode("utf-8-sig")
                self.assertEqual(list(csv.reader(StringIO(sheet))), [headers(skill)])

    def test_legal_source_links_resolve_to_the_complete_handbook_section(self):
        handbook = (SKILLS.parent / "docs/vi-roles.md").read_text("utf8")
        heading = "### Gói quy định và nguồn cần đối chiếu"
        with ZipFile(BytesIO(build_bundle())) as archive:
            target = "vn-nhan-viec/references/legal-sources.md"
            text = archive.read(target).decode("utf8")
            self.assertEqual(text.strip(), heading + handbook.split(heading, 1)[1].split("\n### ", 1)[0].rstrip())
            self.assertIn("| Phạm vi | Nguồn chính thức cần đối chiếu |", text)
            self.assertIn("Kiểm tra hiệu lực", text)
            self.assertIn("Nếu chưa xác minh", text)
            for slug in ("SKILL", "references/vn-owner-pmu", "references/vn-supervision-consultant",
                         "references/vn-closeout-engineer"):
                source = PurePosixPath(f"vn-nhan-viec/{slug}.md")
                guide = archive.read(str(source)).decode("utf8")
                link, = re.findall(r"\[bảng nguồn pháp lý\]\(([^)]+)\)", guide)
                self.assertEqual(str(source.parent / link), target)

    def test_specialist_workflows_are_bundled(self):
        from servers.bim_modeler import workflow
        with ZipFile(BytesIO(build_bundle())) as archive:
            guide = archive.read("vn-nhan-viec/references/vn-bim-modeler.md").decode()
            for item in workflow():
                self.assertIn(item["title"], guide)
                self.assertIn(item["deliverable"], guide)
            for skill, ref in (("live-autocad", "layer-review"), ("live-revit", "parameter-review")):
                source = (SKILLS / skill / "references" / (ref + ".md")).read_text(encoding="utf-8")
                self.assertIn(source, archive.read(f"vn-nhan-viec/references/{skill}.md").decode())

    def test_chat_note_is_portable(self):
        note = chat_note()
        self.assertEqual(note, chat_note())
        self.assertNotIn("](", note)
        self.assertNotIn("skill://", note)
        self.assertNotIn("SKILL.md", note)
        exercises, _, solutions = note.partition("## Đáp án đối chiếu")
        for role in roles():
            p = profile(role)
            with self.subTest(role=role):
                for k in ("title", "assignment", "product", "exercise", "challenge"):
                    self.assertIn(p[k], exercises)
                self.assertNotIn(p["answer"], exercises)
                self.assertIn(p["answer"], solutions)
