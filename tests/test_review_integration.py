"""Cross-cutting review regressions. No desktop host, project file or network."""
import ast
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import unittest

import yaml

from examples.workbench.commercial import cases
from servers import catalog, hub, operations, route_rules, runtime, table_intake, work_router
from servers.version import VERSION

ROOT = catalog.ROOT


class ReviewIntegration(unittest.TestCase):
    def test_all_catalog_names_have_a_handler_or_job_dispatch(self):
        self.assertFalse(set(catalog.read_tools()) - runtime.handlers().keys() - runtime.JOBS)
        with self.assertRaisesRegex(ValueError, "DUPLICATE_HANDLER"):
            operations.collect({"review": 1}, {"review": 2})
        self.assertNotIn("native_receipt", runtime.registry("read_only"))
        self.assertNotIn("review_table_import", runtime.registry("mock_mode"))

    def test_service_import_boundary(self):
        for path in (ROOT / "servers").rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_bytes())):
                if isinstance(node, ast.ImportFrom):
                    self.assertNotEqual((node.module or "").split(".")[0], "examples", path)
                if isinstance(node, ast.Import):
                    self.assertNotIn("examples", [alias.name.split(".")[0] for alias in node.names], path)

    def test_release_and_skill_metadata(self):
        self.assertEqual(hub.INFO["version"], VERSION)
        self.assertEqual((ROOT / "README.md").read_text("utf8").splitlines()[0],
                         "# Construction Skills · v" + VERSION)
        for item in catalog.build()["skills"]:
            self.assertEqual(item["frontmatter"]["metadata"]["version"], VERSION, item["uri"])
        html = (ROOT / "index.html").read_text("utf8")
        self.assertNotIn("{{RELEASE_VERSION}}", html)
        self.assertIn("Bản v" + VERSION, html)
        receipt = catalog.load(ROOT / "examples/workbench/assurance-results.json")
        self.assertEqual(receipt["version"], VERSION)

    def test_public_handoff_and_upgrade_notes(self):
        handoff = (ROOT / "HANDOFF.md").read_text("utf8")
        self.assertIn("**v" + VERSION, handoff)
        self.assertNotRegex(handoff, r"(?i)trên nhánh `[^`]+/|\b[A-Z]:[\\/]Users[\\/]")
        migration = (ROOT / "docs/release.md").read_text("utf8").split('id="migrate-036"')[1].split("\n## Đóng gói")[0]
        for term in ("0.35.0", "0.36.0", "max_center_distance_mm", "0.4.0", "giao thức 2",
                     "number_format", "38 vị trí", "11 tổ", "truncated", "release-draft"):
            self.assertIn(term, migration)

    def test_every_rule_matches_whole_phrases_only(self):
        for terms in route_rules.groups(route_rules.RULES):
            for term in terms:
                with self.subTest(term=term):
                    self.assertTrue(work_router._has(f" a {term} b ", term))
                    self.assertFalse(work_router._has(f" a x{term}y b ", term))
        for rule in route_rules.RULES["files"]:
            for term in rule["phrases"]:
                self.assertEqual(work_router._file_task(f" {term} ")[0], rule["intent"])
        broken = deepcopy(route_rules.RULES)
        broken["files"][0]["tools"] = ["fake_tool"]
        with self.assertRaisesRegex(ValueError, "UNKNOWN_FILE_TOOL"):
            route_rules.validated(broken)

    def test_no_quantity_conversion_on_money_or_quoted_unit(self):
        for name, table, expected in [
            ("contract_period_review", "receipts", "EXPECTED_VND_IDENTITY"),
            ("procurement_delivery_review", "quotes", "QUOTED_UNIT_MUST_MATCH_PRICE_BASIS"),
        ]:
            fixture = cases()[name]
            header = deepcopy(fixture["assets"][fixture["args"]["source_id"]])
            rows = header[table]
            header[table] = []
            kinds = {"amount_vnd": "integer", "unit_price_vnd": "integer", "freight_vnd": "integer",
                     "unit": "unit", "pack": "integer", "date": "date", "confirmed": "boolean",
                     "freight_included": "boolean"}
            rule = dict(column=None, fields=["amount_vnd"], rule="kg_to_t", **{"from": "kg", "to": "t"})
            units = [rule]
            if table == "quotes":
                for row in rows:
                    row.update(unit="mm", pack=row["pack"] * 1000, unit_price_vnd=row["unit_price_vnd"] // 1000)
                units = [dict(column="unit", fields=["pack"], rule="mm_to_m", **{"from": "mm", "to": "m"}),
                         dict(column=None, fields=["unit_price_vnd", "freight_vnd"], rule="identity",
                              **{"from": "VND", "to": "VND"})]
            args = dict(tool=name, source_name="cases.json", project=header["project"],
                        revision="R02", as_of="2026-07-24", authorized=True, table=table,
                        template_json=json.dumps(header), data=json.dumps(rows), units=units,
                        columns=[dict(source=k, target=k, type=kinds.get(k, "text"), nullable=False) for k in rows[0]])
            with self.assertRaisesRegex(ValueError, expected):
                table_intake.run(None, args)

    def test_documentation_and_history(self):
        readme = (ROOT / "README.md").read_text("utf-8")
        self.assertIn("civil buildings", readme)
        self.assertIn("reinforced concrete", readme)
        roles = (ROOT / "docs/vi-roles.md").read_text("utf-8")
        self.assertIn("công trình dân dụng", roles)
        self.assertIn("bê tông cốt thép", roles)
        for filename in ("ROADMAP.md", "COORDINATION.md"):
            self.assertLess((ROOT / filename).stat().st_size, 40000)
        for anchor in ("ui-pro", "check-35"):
            self.assertIn(f'id="{anchor}"', (ROOT / "COORDINATION.md").read_text("utf8"))

    def test_ci_pins_and_discovery(self):
        jobs = yaml.safe_load((ROOT / ".github/workflows/contracts.yml").read_text("utf-8"))["jobs"]
        def shell(name):
            return "\n".join(step.get("run", "") for step in jobs[name]["steps"])

        self.assertIn("unittest discover -s tests", shell("offline"))
        self.assertIn("ruff check", shell("offline"))
        self.assertNotIn("unittest tests.", shell("offline"))
        self.assertIn("npm run test:pages", shell("browser"))
        self.assertGreaterEqual(len(list((ROOT / "tests").glob("*.cjs"))), 11)
        self.assertIn("protocol.lock.json", shell("openbim"))
        for key, item in catalog.load(ROOT / "schemas/protocol.lock.json").items():
            self.assertRegex(item["url"], r"/[0-9a-f]{40}/schema/")
            file = ROOT / f".venv/mcp-{key}.json"
            if file.is_file():
                self.assertEqual(sha256(file.read_bytes()).hexdigest(), item["sha256"])
