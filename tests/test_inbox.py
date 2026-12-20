"""Inspect the actual downloadable kits, then replay through local processes."""
from base64 import b64decode
from contextlib import ExitStack
from hashlib import sha256
from importlib.util import find_spec
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from examples.workbench import inbox, trial
from servers import catalog, runtime, workbench_manifest
from servers.storage import Project
from tests import test_hub


class Intake(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        html = (catalog.ROOT / "index.html").read_text("utf8")
        cls.web = json.loads(html.split('id="catalog">', 1)[1].split("</script>", 1)[0])["inbox"]

    def test_replay_downloads_without_overwriting(self):
        self.assertEqual(self.web, inbox.public())
        self.assertTrue(self.web["synthetic"])
        self.assertEqual(set(self.web["imports"]), {"csv", "json", "xlsx"})
        packets = set()
        for fmt, entry in self.web["imports"].items():
            with self.subTest(fmt=fmt), TemporaryDirectory() as directory:
                root = Path(directory)
                with ZipFile(BytesIO(b64decode(entry["zip"], validate=True))) as content:
                    self.assertIsNone(content.testzip())
                    self.assertTrue(all(name == Path(name).name and ":" not in name and "\\" not in name
                                        and not name.startswith(".") for name in content.namelist()))
                    content.extractall(root)
                if fmt == "xlsx" and find_spec("openpyxl") is None:
                    self.assertFalse(workbench_manifest.run(root/"packet.json", root/"manifest-B.json")["valid"])
                    continue
                command = [sys.executable, "-B", "-m", "servers.workbench_input", "--packet", str(root/"packet.json"),
                           "--manifest", str(root/"manifest-B.json"), "--output", str(root/"check.json")]
                result = subprocess.run(command, capture_output=True, cwd=catalog.ROOT, check=True, timeout=90)
                self.assertTrue(json.loads(result.stdout)["valid"])
                stored = (root / "check.json").read_bytes()
                packets.add(sha256(stored).hexdigest())
                self.assertEqual(stored, (root / "b.json").read_bytes())
                receipt = json.loads((root / "check.json.sources.json").read_bytes())
                self.assertEqual(receipt["changes"], entry["changes"])
                self.assertEqual(receipt["summary"], entry["summary"])
                self.assertEqual(receipt["summary"]["recheck"], 2)
                self.assertEqual(receipt["summary"]["unchanged"], 14)
                changed = next(r for r in receipt["changes"] if r["subject"] == "Progress / T24")
                # CSV text must survive untouched, even when the mapped value is a number.
                original = "145000000" if fmt == "csv" else 145000000
                self.assertEqual((changed["previous"]["Gross"], changed["original"]["Gross"],
                                  changed["mapped"]["Gross"]), (120, original, 145))
                self.assertEqual(changed["mapped"]["TaskUID"], "001")
                self.assertEqual(changed["mapped"]["Unit"], "m²")
                doc, _, files = trial.run_packet(json.loads(stored))
                self.assertIn("review.csv", files)
                self.assertEqual([doc["summary"][k] for k in ("actual", "accepted", "remaining")], [620, 540, 380])
                self.assertFalse(workbench_manifest.run(root/"packet.json", root/"manifest-B.json",
                                                        root/"check.json")["valid"])
                self.assertEqual((root / "check.json").read_bytes(), stored)
        self.assertEqual(len(packets), 1)

    def test_reopen_correct_revision_without_implicit_note(self):
        role = "vn-planning-engineer"
        with TemporaryDirectory() as root:
            reader = Project(root, "project-b")
            resume = lambda ctx: runtime.run(ctx, "project_resume", {"role_id": role})
            record = self.web["imports"]["csv"]
            with ZipFile(BytesIO(b64decode(record["zip"]))) as files:
                receipt = json.loads(files.read("b.json.sources.json"))
                asset = reader.put("json", receipt)
                self.assertFalse(resume(reader)["found"])
                self.assertNotIn("project_checkpoint", runtime.enabled(reader))
                # Exercise an explicit, authorised save in the synthetic workspace.
                author = Project(root, "project-b", "plan_and_approve")
                ref = dict(source="asset:" + asset, revision=reader.revision(asset))
                runtime.run(author, "project_checkpoint", dict(
                    role_id=role, expected_version=0, idempotency_key="revision-b",
                    completed=["T24"], next_action="Đối chiếu BB24 với QA/QC.",
                    pending=["BB24"], decisions=[], sources=[ref]))
                reopened = Project(root, "project-b")
                latest = resume(reopened)
                self.assertEqual(latest["latest"]["sources"], [ref])
                self.assertEqual(latest["source_checks"], [dict(ref, status="current")])
                self.assertEqual(reopened.json(asset)["changes"], record["changes"])
                self.assertFalse(resume(Project(root, "unrelated"))["found"])
                self.assertFalse(runtime.run(reopened, "project_resume", {"role_id": "vn-site-qa-qc"})["found"])

    def test_matrix_through_stdio_and_exports(self):
        self.assertEqual(len(self.web["matrix"]), 3)
        for i, item in enumerate(self.web["matrix"]):
            with self.subTest(stage=i), TemporaryDirectory() as root, ExitStack() as stack:
                data = Project(root, "matrix")
                client = test_hub.HubStdio()
                client.schemas = {}
                stack.callback(client.doCleanups)
                client.start(root=root, project="matrix")
                p = item["packet"]
                trial.import_packet(data, p)
                result = client.request("tools/call", {"name": p["tool"], "arguments": p["args"]})
                self.assertFalse(result.get("isError"))
                out = result["structuredContent"]
                doc = data.json(out["result_id"])
                self.assertEqual(doc, item["result"])
                self.assertEqual(doc["summary"]["traced"], [2, 2, 3][i])
                self.assertEqual(doc["summary"]["changed"], [0, 1, 1][i])
                self.assertEqual(data.read(out["csv_id"]), b64decode(item["csv"]))
                if find_spec("openpyxl"):
                    from openpyxl import load_workbook
                    for raw in (data.read(out["workbook_id"]), b64decode(item["workbook"])):
                        book = load_workbook(BytesIO(raw), read_only=True)
                        try:
                            self.assertEqual(book["Đối chiếu"].max_row, 7)
                            self.assertEqual(book["Nguồn"].max_row - 4, len(doc["trace"]["sources"]))
                        finally:
                            book.close()
                else:
                    self.assertIsNone(out["workbook_id"])
