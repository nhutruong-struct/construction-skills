"""Offline cross-checks for previously specified Hub contracts, their native receipts and exports."""
from base64 import b64decode
from contextlib import ExitStack
from importlib.util import find_spec
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.workbench import extended
from servers import catalog, professional, runtime
from servers.review_export import draft_csv
from servers.storage import Project, encode
from tests import test_hub
from tests.test_workbench import route


class ExtendedWorkbench(unittest.TestCase):
    def test_request_response_and_review(self):
        db = json.loads((catalog.ROOT/"index.html").read_text("utf8").split('id="catalog">', 1)[1].split('</script>', 1)[0])
        cards = {t["name"]: t for t in db["extendedCases"]}
        self.assertEqual(cards.keys(), professional.SUPPLEMENTS.keys())
        self.assertEqual(cards.keys(), extended.REQUESTS.keys())
        with TemporaryDirectory() as root, ExitStack() as stack:
            clients = {}
            for name, case in extended.cases().items():
                with self.subTest(name=name):
                    mode = "plan_and_approve" if name in extended.PREVIEW else "read_only"
                    if mode not in clients:
                        c = test_hub.HubStdio()
                        stack.callback(c.doCleanups)
                        c.schemas = {}
                        c.start(root=root, project="demo-roles", mode=mode)
                        clients[mode] = c
                    ctx = Project(root, "demo-roles", mode=mode)
                    task = professional.SUPPLEMENTS[name]
                    for role in task.roles:
                        for statement in [task.ask, name]:
                            chosen = route(statement, role, mode)
                            self.assertIn(name, chosen["tools"], chosen)
                            self.assertIn(task.skill, chosen["skills"])
                        self.assertEqual(route("Không có quyền. "+task.ask, role, mode)["tools"], [])
                    self.assertNotIn(name, runtime.registry("mock_mode"))
                    if name in extended.PREVIEW:
                        self.assertNotIn(name, runtime.registry("read_only"))
                    card = cards[name]
                    packet = card["packet"]
                    for key, data in packet["assets"].items():
                        ctx.put("json", data, key)
                    result = clients[mode].call(name, **packet["args"])
                    if name in extended.PREVIEW:
                        self.assertTrue(result["proposal_id"].startswith("advisory_"))
                        with self.assertRaisesRegex(ValueError, "PROPOSAL_NOT_FOUND"):
                            runtime.run(ctx, "plan_actions", dict(target_id="preview", revision="R02",
                                        proposal_ids=[result["proposal_id"]]))
                        with ctx.db() as connection:
                            for table in ("plans", "proposals"):
                                self.assertEqual(connection.execute("SELECT COUNT(*) FROM "+table).fetchone()[0], 0)
                        viewed = subprocess.run([sys.executable, "-B", "-m", "servers.local", "--root", root,
                                                 "--project", "demo-roles", "--mode", mode,
                                                 "show-preview", result["proposal_id"]],
                                                capture_output=True, check=True, timeout=35)
                        preview = json.loads(viewed.stdout)
                        self.assertEqual(preview["report_id"], result["report_id"])
                        self.assertFalse(any(preview[k] for k in ("sent", "executable", "write_allowed")))
                    doc = extended.read(ctx, name, packet["args"], packet["assets"], result)
                    self.assertEqual(doc, card["result"])
                    self.assertEqual(b64decode(card["csv"]), draft_csv(doc["rows"]))
                    for k in card["highlights"]:
                        self.assertTrue(k in db["reviewLabels"] or name+"."+k in db["reviewLabels"], k)
                    if find_spec("openpyxl"):
                        from openpyxl import load_workbook
                        book = load_workbook(BytesIO(b64decode(card["workbook"])), read_only=True)
                        try:
                            self.assertEqual(book["Đối chiếu"].max_row - 4, len(doc["rows"]))
                        finally:
                            book.close()
                    request = Path(root)/(name+".json")
                    request.write_bytes(encode(packet))
                    target = Path(root)/name
                    out = subprocess.run([sys.executable, "-B", "-m", "examples.workbench.extended",
                                          "--packet", str(request), "--output", str(target)],
                                         capture_output=True, timeout=50)
                    self.assertEqual(out.returncode, 0, out.stderr[-620:])
                    self.assertEqual(json.loads((target/"result.json").read_bytes()), doc)
                    self.assertEqual((target/"review.csv").read_bytes(), b64decode(card["csv"]))

    def test_unrelated_command_rejected(self):
        for name in ("project_checkpoint", "execute_plan", "plan_actions", "revit_change_reconcile"):
            with self.assertRaisesRegex(ValueError, "UNKNOWN_SUPPLEMENT"):
                extended.execute(dict(tool=name, args={}, assets={}))

    def test_diamond_activities_not_double_counted(self):
        c = extended.cases()["schedule_cpm"]
        doc = extended.sample("schedule_cpm", c)
        self.assertEqual(doc["data"]["critical_activities"], ["A", "B", "D"])
        self.assertEqual(doc["summary"]["work_minutes"], 480 + 960 + 480)
        self.assertEqual(doc["data"]["float_minutes"]["C"], 960 - 480)
        self.assertEqual(len(doc["data"]["float_minutes"]), 4)
