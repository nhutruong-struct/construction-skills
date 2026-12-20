"""Compile portable role guidance and verify its connections to the live contracts."""
import json
from pathlib import Path
import re
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import urlsplit

from servers import catalog, coach, runtime
from servers.ledger import headers
from servers.route_rules import CREWS, LEGACY
from servers.start import SKILLS, body, roles
from servers.storage import Project


class RoleContent(unittest.TestCase):
    def test_start_table_covers_the_role_catalog_and_links_every_crew(self):
        intro = body(SKILLS / "vn-role-start")
        section = intro.split("## Chọn vai trò theo việc phải giao", 1)[1].split("\n## ", 1)[0]
        table = section.split("| Cách gọi tại dự án", 1)[1].split("\n\n", 1)[0]
        listed = re.findall(r"\| `(vn-[a-z0-9-]+)` \|$", table, re.M)
        self.assertCountEqual(listed, roles())
        declared = json.loads((catalog.ROOT / "schemas/roles.json").read_text("utf8"))["roles"]
        self.assertCountEqual(listed, declared)
        self.assertRegex(table, r"(?m)^\| [^|]*TVGS[^|]*\|[^|]*\| `vn-supervision-consultant` \|$")
        for crew in CREWS:
            self.assertIn(f"../vn-foreman/references/crews/{crew}.md", section)
        docs = (catalog.ROOT / "docs/trade-shift-inputs.md").read_text("utf8")
        for crew in LEGACY:
            self.assertIn(f"mã tổ `{crew}`", docs)

    def test_all_vn_references_resolve_to_a_skill_or_crew_appendix(self):
        skills = {p.parent.name for p in SKILLS.glob("*/SKILL.md")}
        for path in SKILLS.glob("*/SKILL.md"):
            for key in set(re.findall(r"\bvn-[a-z0-9-]+", path.read_text("utf8"))):
                with self.subTest(path=path, key=key):
                    if key not in skills:
                        self.assertIn(key, CREWS)
                        self.assertTrue((SKILLS / f"vn-foreman/references/crews/{key}.md").is_file())

    def test_document_roles_link_to_legal_sources_in_their_basis(self):
        heading = "Gói quy định và nguồn cần đối chiếu"
        index = catalog.ROOT / "docs/vi-roles.md"
        self.assertIn("### " + heading, index.read_text("utf8"))
        anchor = heading.lower().replace(" ", "-")
        for key in ("vn-supervision-consultant", "vn-owner-pmu", "vn-closeout-engineer"):
            with self.subTest(role=key):
                self.assertIn(f"](../../docs/vi-roles.md#{anchor})", coach.profile(key)["basis"])

    def test_foreman_owns_the_eleven_crew_guides_and_ledgers(self):
        root = SKILLS / "vn-foreman"
        self.assertEqual(len(CREWS), 11)
        self.assertEqual(set(CREWS), {p.stem for p in (root / "references/crews").glob("*.md")})
        self.assertEqual(set(CREWS), {p.stem for p in (root / "templates").glob("vn-*.csv")})
        self.assertFalse(set(CREWS).intersection(roles()))
        manifest = json.loads((root / "skill.json").read_text("utf-8"))
        for crew in CREWS:
            with self.subTest(crew=crew):
                self.assertIn(f"references/crews/{crew}.md", body(root))
                self.assertIn(f"templates/{crew}.csv", body(root))
                self.assertIn("aec://projects/{project}/crew-" + crew[3:] + "/{revision}", manifest["resources"])
                self.assertGreater(len(headers(crew)), 5)

    def test_scaffolding_and_signalling_allow_only_records_and_stop_conditions(self):
        root = SKILLS / "vn-foreman/references/crews"
        for crew in ("vn-scaffolding-crew", "vn-crane-signaller"):
            with self.subTest(crew=crew):
                text = (root / (crew + ".md")).read_text("utf-8")
                headings = re.findall(r"^ *#{1,6} .+$", text, re.M)
                self.assertEqual(headings, ["## Hồ sơ phải có", "## Điều kiện dừng việc"])
                self.assertTrue(text.startswith(headings[0]))
                self.assertNotRegex(text, r"(?m)^ *\d+[.)] ")
                for section in text.split("## ")[1:]:
                    self.assertTrue(section.partition("\n")[2].strip())

    def test_new_roles_reference_catalogued_standards_or_explain_the_gap(self):
        entries = json.loads((catalog.ROOT / "docs/standards-starter.json").read_text("utf-8"))
        register = {entry["code"]: entry for entry in entries}
        amendment = register["QCVN 06:2022/BXD"]["amendment"]
        self.assertIn("Sửa đổi 1:2023", amendment)
        self.assertIn("09/2023/TT-BXD", amendment)
        for role in ("vn-supervision-consultant", "vn-owner-pmu", "vn-closeout-engineer",
                     "vn-mep-site-engineer", "vn-fire-protection-engineer",
                     "vn-materials-technician", "vn-commissioning-engineer"):
            with self.subTest(role=role):
                basis = coach.profile(role)["basis"]
                codes = re.findall(r"(?:TCVN|QCVN) \d+:\d{4}(?:/BXD)?", basis)
                self.assertTrue(codes)
                for code in codes:
                    self.assertIn(code, register)
                    self.assertTrue(register[code]["checked_on"])
        self.assertIn("địa bàn và kỳ lập", coach.profile("vn-estimator")["basis"])

    def test_roles_keep_sources_and_move_repo_commands_to_developer_notes(self):
        notes = (catalog.ROOT / "docs/role-trials.md").read_text("utf-8")
        for command in ("trial", "proof"):
            self.assertIn("examples.workbench." + command + " --role $role", notes)
        for role in roles():
            with self.subTest(role=role):
                text = body(SKILLS / role)
                self.assertIn("## Căn cứ thường phải có", text)
                self.assertIn("../vn-role-start/SKILL.md", text)
                self.assertNotRegex(text, r"\.venv|examples\.workbench|\x60\x60\x60powershell")

    def test_mappings_follow_actual_ledger_columns(self):
        for role in ("vn-quantity-surveyor", "vn-site-qa-qc", "vn-site-engineer",
                     "vn-contract-claims", "vn-site-accountant", "vn-permit-specialist"):
            with self.subTest(role=role):
                table = coach.profile(role)["mapping"]
                self.assertIn("Ví dụ giả định", table)
                columns = re.findall(r"^\| `([^`]+)` \| [^|]+ \| +\|$", table, re.M)
                self.assertEqual(columns, headers(role))

    def test_compilation_reports_missing_role_content_even_after_caching(self):
        role = "vn-quantity-surveyor"
        coach.profile(role)
        tools = catalog.read_tools()
        with TemporaryDirectory() as root:
            folder = copytree(SKILLS / role, Path(root) / role)
            for filename, marker in (("SKILL.md", "## Thực hiện"),
                                     ("SKILL.md", "**Sản phẩm bàn giao**"),
                                     ("references/first-week.md", "**Hỏi người kèm**")):
                with self.subTest(marker=marker):
                    file = folder / filename
                    text = file.read_text("utf-8")
                    file.write_text(text.replace(marker, "missing"), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, role + "/.*" + re.escape(marker)):
                        catalog.package(folder, tools)
                    file.write_text(text, encoding="utf-8")
            (folder / "references/first-week.md").unlink()
            with self.assertRaisesRegex(ValueError, role + "/references/first-week.md"):
                catalog.package(folder, tools)

    def test_review_limits_follow_schema(self):
        tools = runtime.registry("read_only")
        checks = [
            ("rebar-bbs", "revit_bbs_review", "bars baseline bars.segments laps"),
            ("concrete-review", "revit_concrete_review", "members plan baseline bars"),
            ("wall-lot-review", "wall_lot_review", "qs.walls qs.walls.openings"),
            ("wall-lot-review", "revit_wall_lot_review", "snapshots"),
            ("wall-lot-review", "revit_opening_lot_review", "snapshots inserts"),
            ("live-revit", "revit_review_parameters", "elements rules elements.parameters rules.allowed_values"),
        ]
        for slug, tool, paths in checks:
            limits = body(SKILLS / slug).split("## Giới hạn", 1)[1].split("\n## ", 1)[0]
            for path in paths.split():
                with self.subTest(tool=tool, field=path):
                    schema = tools[tool]["inputSchema"]
                    for field in path.split("."):
                        schema = schema.get("items", schema)["properties"][field]
                    label = path if path == "qs.walls" else field
                    self.assertRegex(limits, rf"\b{schema['maxItems']} [^()\d]*\(`{re.escape(label)}`\)")

    def test_starter_register_is_metadata_only_for_every_lookup(self):
        docs = catalog.ROOT / "docs"
        notes = (docs / "standards-starter.md").read_text("utf-8")
        sample = json.loads(notes.split("```json", 1)[1].split("```", 1)[0])
        raw = (docs / "standards-starter.json").read_bytes()
        entries = json.loads(raw)
        self.assertTrue(entries)
        with TemporaryDirectory() as root:
            project = Project(root)
            project.put("json", raw, sample["catalog_id"])
            result = runtime.run(project, "standard_lookup", sample)
            self.assertEqual(result["candidate_ids"], ["tcvn-2737-2023"])
            for row in entries:
                with self.subTest(code=row["code"]):
                    self.assertIn(urlsplit(row["source"]).hostname, {"vanban.chinhphu.vn", "tieuchuan.vsqi.gov.vn"})
                    self.assertIn(row["source"], notes)
                    self.assertEqual((row["transition"], row["access"]), ("review", "metadata"))
                    args = dict(sample, query=row["code"], discipline=row["discipline"], as_of=row["checked_on"])
                    result = runtime.run(project, "standard_lookup", args)
                    self.assertEqual(result["candidate_ids"], [row["id"]])
                    self.assertEqual(result["status"], "hold")
                    self.assertEqual(result["preview"][0]["outcome"], "unknown")
