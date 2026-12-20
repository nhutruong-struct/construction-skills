"""The public page must stand alone without reading a project or a server."""
from base64 import b64decode
from io import BytesIO
import json
from pathlib import Path
import re
import unittest
from zipfile import ZipFile

from servers import guide
from servers.bundle import build_bundle, chat_note
from servers.ledger import headers
from servers.native_schema import NAMES, QUERIES, specs
from servers.start import roles


class PublicPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = guide.OUT.read_text(encoding="utf-8")
        cls.db = json.loads(cls.html.split('id="catalog">', 1)[1].split("</script>", 1)[0])

    def test_offline_language_data(self):
        pack = json.loads(self.html.split('id="english">', 1)[1].split("</script>", 1)[0])
        strings = pack["strings"]
        for source, target in strings.items():
            self.assertIsInstance(target, str)
            self.assertTrue(target.strip(), source)
            self.assertEqual(sorted(re.findall(r"\{\d+\}", source)),
                             sorted(re.findall(r"\{\d+\}", target)), source)
        articles = set(self.db["docs"]) - {"LICENSE"}
        articles.update(f"skills/{key}/SKILL.md" for key in self.db["skills"] if key not in self.db["roles"])
        self.assertEqual(set(pack["library"]), articles)
        for key, role in self.db["roles"].items():
            labels = [role[name] for name in ("name", "group", "product", "task")]
            labels.extend(role["fields"])
            for card in role["cards"].values():
                labels.extend(card[name] for name in ("message", "question", "guide"))
            for label in labels:
                self.assertIn(" ".join(label.split()), strings, key)
        # Accessibility text for the illustrations and the technical diagrams
        # accompanies the bilingual labels drawn inside the SVG views.
        for label in re.findall(r'<(?:svg|img)\b[^>]*? (?:aria-label|alt)="([^"]+)"', self.html):
            if not label.isascii():
                self.assertIn(" ".join(label.split()), strings)

    def test_embedded_downloads(self):
        with ZipFile(BytesIO(b64decode(self.db["zip"], validate=True))) as got, \
                ZipFile(BytesIO(build_bundle())) as expected:
            self.assertEqual(got.namelist(), expected.namelist())
            for name in got.namelist():
                self.assertEqual(got.read(name), expected.read(name))
        self.assertEqual(self.db["note"], chat_note())

    def test_local_only(self):
        self.assertIn("default-src 'none'", self.html)
        # The artwork is embedded separately from the unmodified CAD captures.
        cover, = re.findall(r'url\("data:image/png;base64,([A-Za-z0-9+/=]+)"\)', self.html)
        self.assertEqual(b64decode(cover, validate=True),
                         (guide.ROOT / "templates/construction-hero-v2.png").read_bytes())
        without_preview = self.html.replace(cover, "", 1)
        art, = re.findall(r'<img src="data:image/png;base64,([A-Za-z0-9+/=]+)" id="fieldArt"', self.html)
        self.assertEqual(b64decode(art, validate=True),
                         (guide.ROOT / "templates/cad-illustration.png").read_bytes())
        without_preview = without_preview.replace('src="data:image/png;base64,' + art + '"', '', 1)
        for year in (2024, 2025):
            figure = self.html.split(f'<figure id="preview{year}"', 1)[1].split("</figure>", 1)[0]
            self.assertIn(f"AutoCAD {year} · dwg-mcp 2.6.0", figure)
            self.assertIn(f"CS_TEST_{year}", figure)
            preview, = re.findall(r'<img src="data:image/png;base64,([A-Za-z0-9+/=]+)"', figure)
            self.assertEqual(b64decode(preview, validate=True),
                             (guide.ROOT / f"templates/autocad-{year}.png").read_bytes())
            without_preview = without_preview.replace('src="data:image/png;base64,' + preview + '"', '', 1)
        self.assertNotRegex(without_preview, r"(?i)<(?:script|img|link|iframe)\s[^>]*\bsrc\s*=")
        self.assertNotIn("<!--CATALOG-->", self.html)
        docs = self.db["docs"]
        for key in re.findall('data-doc="([^"]+)"', self.html):
            self.assertIn(key, docs)
        for key, text in docs.items():
            self.assertEqual(text, (guide.ROOT / key).read_text(encoding="utf-8-sig"))
        self.assertEqual({p.parent.name for p in guide.SKILLS.glob("*/SKILL.md")}, set(self.db["skills"]))
        for role in roles():
            self.assertEqual(self.db["roles"][role]["fields"], headers(role))
        targets = [s["name"] for s in self.db["tools"]]
        self.assertEqual(len(targets), len(set(targets)))
        self.assertTrue({"onboarding_start", "onboarding_step", "ifc_validate_ids"} <= set(targets))
        paths = re.findall(r'"@(examples/[\w./-]+\.json)"', self.html)
        self.assertIn("examples/openbim/validate-walls.json", paths)
        for path in paths:
            self.assertTrue((guide.ROOT / Path(path)).is_file())

    def test_bridge_links_and_read_only_samples(self):
        section = self.html.split('id="desktop">', 1)[1].split('id="hubOption"', 1)[0]
        for skill, provider in (("live-revit", "RevitBridge"), ("live-autocad", "AutoCADBridge")):
            self.assertIn(f'data-skill="{skill}"', section)
            self.assertIn(provider, self.db["skills"][skill]["manifest"]["prompt"]["message"])
            self.assertIn(provider, self.db["docs"]["docs/phase2.md"])
            self.assertIn("Dùng " + provider + " ở chế độ chỉ đọc", section)
        self.assertNotIn("plan_hash", section)
        self.assertIn("approve PLAN_ID --dialog", self.html)

    def test_cad_trials_are_separate_from_read_only_and_hub(self):
        direct, hub = self.html.split('id="desktop">', 1)[1].split('id="hubOption"', 1)
        self.assertIn("CSBRIDGE", hub.split('id="configurator"', 1)[0])
        self.assertNotIn("CSBRIDGE", direct)
        read, trial = direct.split('id="cad2025"', 1)
        self.assertIn("dwg-mcp", read)
        self.assertIn('id="askCad">Dùng AutoCADBridge ở chế độ chỉ đọc', read)
        self.assertNotIn("CS_TEST_2025", read)
        self.assertIn('data-sample="askCad2025"', trial)
        for marker in ('id="trialYear"', "AutoCAD 2024", "Acad24.dll", "R24.3",
                       "AutoCAD 2025", "Acad25.dll", "R25.0", "0 đối tượng",
                       "CS_TEST_2025", "Không lưu", "dwg_list_available_targets", "dwg_health", "2.6.0"):
            self.assertIn(marker, trial)
        for year in (2024, 2025):
            self.assertIn(f'<option value="{year}"', trial)
            self.assertIn(f'CS_TEST_{year}', self.db["docs"]["docs/phase2.md"])
        self.assertIn("DwgMcp.Setup-v2.6.0-win-x64.zip", self.db["docs"]["docs/phase2.md"])

    def test_native_library_matches_runtime(self):
        self.assertIn('id="desktop"', self.html)
        self.assertIn('id="configurator"', self.html)
        self.assertEqual(set(self.db["live"]), NAMES)
        definitions = {entry["name"]: entry for entry in self.db["tools"]}
        for name, actual in specs(tuple(QUERIES), True, definitions).items():
            self.assertEqual(definitions[name]["phase"], 2)
            for field in ["inputSchema", "outputSchema", "description"]:
                self.assertEqual(actual[field], definitions[name][field])
        for product in ("Revit", "AutoCAD", "Navisworks"):
            self.assertIn("native/" + product + "/README.md", self.db["docs"])
            self.assertIn("live-" + product.lower(), self.db["skills"])

    def test_workflow_contracts_match_the_offline_coach(self):
        from servers import bim_modeler, workflow
        from servers.runtime import registry
        self.assertEqual(self.db["modeler"], bim_modeler.workflow())
        self.assertEqual(len(self.db["modeler"]), 6)
        entries = {tool["name"]: tool for tool in self.db["tools"] if tool["phase"] == 2.5}
        self.assertEqual(set(entries), workflow.NAMES)
        for mode in ("read_only", "plan_and_approve", "mock_mode"):
            enabled = registry(mode)
            for name in entries.keys() & enabled.keys():
                for key in ("inputSchema", "outputSchema"):
                    self.assertEqual(entries[name][key], enabled[name][key])
        self.assertNotIn("project_checkpoint", registry("read_only"))
        # Compression may differ by OS. Compare uncompressed files in test_embedded_downloads.
        page = guide.render()
        expected = json.loads(page.split('id="catalog">', 1)[1].split("</script>", 1)[0])
        self.assertEqual(self.html.replace(self.db["zip"], "", 1), page.replace(expected["zip"], "", 1))
