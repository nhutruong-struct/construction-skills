"""Acceptance across the public role list and the retained R01–R36 evidence profiles."""
import ast
from pathlib import Path
import re
import unittest

from examples.acceptance.coverage import coverage, publish
from examples.workbench import trial
from servers import coach, professional, route_rules, work_router
from servers.routing import match
from servers.start import roles
from tests.test_workbench import route


class RoundTwo(unittest.TestCase):
    def test_roster_and_workbook_have_separate_coverage(self):
        stats = coverage()
        publish(stats, False)
        self.assertEqual([stats[k] for k in ("roles", "crews", "profiles", "samples", "cases", "checks")],
                         [38, 11, 36, 44, 76, 114])
        self.assertEqual(set(roles()), set(trial.role_cases()) - route_rules.LEGACY)

    def test_each_new_profession_routes_and_replays_the_cli_sample(self):
        for key, row in route_rules.RULES["positions"].items():
            with self.subTest(key=key):
                self.assertEqual(match(row["positive"])["role_id"], key)
                other = match(row["negative"])["role_id"]
                self.assertIn(other, roles())
                self.assertNotEqual(other, key)
                name = row["tool"]
                self.assertEqual(route(row["positive"], "")["role_id"], key)
                chosen = route(professional.get_task(name, key).ask, key)
                self.assertEqual((chosen["intent"], chosen["tools"][0]), (name, name))
                sample = trial.role_cases()[key]
                actual, _, _ = trial.run_packet(trial.packet(name, sample))
                self.assertEqual(actual, trial.sample(name, sample))

    def test_foreman_routes_to_one_annex_without_publishing_a_worker_role(self):
        for key, crew in route_rules.CREWS.items():
            for title in crew["titles"]:
                with self.subTest(title=title):
                    statement = "Tôi là " + title
                    card = coach.start(statement)
                    self.assertEqual((card["role_id"], card["resource"]), ("vn-foreman", route_rules.appendix(key)))
                    self.assertIn("Đội trưởng nhập thay", card["message"])
                    result = route(statement, "")
                    self.assertEqual(result["role_id"], "vn-foreman")
                    self.assertIn(card["resource"], result["next_step"])
                    self.assertNotIn(key, result["skills"])
        self.assertEqual(match("Tôi phụ trách thầu phụ nhỏ")["role_id"], "vn-foreman")
        self.assertNotIn("crew", match("thợ hàn và thợ sắt", with_crew=True))
        self.assertNotIn("crew", match("Tôi không phải thợ sắt", with_crew=True))

    def test_router_has_no_embedded_term_lists(self):
        tree = ast.parse(Path(work_router.__file__).read_bytes())
        skip = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Subscript):
                skip.add(node.slice)  # keys, not utterances
            if isinstance(node, (ast.Module, ast.FunctionDef)) and ast.get_docstring(node):
                skip.add(node.body[0].value)
            if isinstance(node, ast.FunctionDef) and node.name == "specs":
                skip.update(ast.walk(node))
        # Identifiers, result types and permission/negation grammar only.
        allowed = set("""
            Hub _get_current_target _health _list_available_targets _switch_target autocad
            bar_detail bar_token bbs_stock_review bim_handover bim_link_4d5d bim_modeler_step blocked
            cde_reconcile_delivery clarify concrete-review crew emergency handover ids ifc-ids-check
            live- mcp__ mock_mode native_status navis_reconcile_saved navisworks needs_input
            onboarding_step practice project-controls project_resume project_schedule_import rc_material
            rc_token read_report ready rebar-bbs resume revit revit_bbs_review revit_check_wall
            revit_concrete_review revit_get_element_parameters revit_opening_lot_review revit_review_parameters
            revit_wall_lot_review scope shopdrawing-package-review source target unavailable unknown
            unsupported_assignment vn-bim-modeler vn-first-assignment vn-foreman vn-handover-audit
            vn-role-start vn-shift-review vn-shopdrawing-engineer wall-lot-review wall_lot_review work_route
        """.split())
        allowed.update({r"\b", r"[.,\n!?;]", r"\b(?:khong (?:co )?|0 )", r"(?: (?:va |hay |hoac )?",
                        r")?\b", "khong co "})
        for node in ast.walk(tree):
            if node in skip or not isinstance(node, ast.Constant) or not isinstance(node.value, str):
                continue
            term = node.value
            if term.isascii() and re.search("[a-z]", term):
                self.assertIn(term, allowed, f"work_router.py:{node.lineno}")

    def test_png_and_embedded_page_budgets(self):
        root = Path(__file__).resolve().parents[1]
        for image in ("cad-illustration.png", "construction-hero-v2.png"):
            data = (root / "templates" / image).read_bytes()
            self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertLessEqual(len(data), 400000)
        self.assertLess((root / "index.html").stat().st_size, 19000000)
