"""Black-box and independent checks of the revision packets offered on the website."""
from base64 import b64decode
from contextlib import ExitStack
from copy import deepcopy
import csv
from hashlib import sha256
from importlib.util import find_spec
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from examples.workbench import assignments, practice, proof, trial
from servers import catalog, coach, reviews, runtime
from servers.storage import Project, encode
from servers.route_rules import owner
from tests import test_hub


class AssignmentAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        html = (catalog.ROOT / "index.html").read_text("utf8")
        cls.web = json.loads(html.split('id="catalog">', 1)[1].split("</script>", 1)[0])["assignments"]
        cls.cases = practice.exercises()
        cls.jobs = practice.jobs()

    def test_practice_and_feedback_keep_project_commands_out(self):
        available = runtime.registry("read_only")
        for job in self.jobs.values():
            with self.subTest(role=job.role_id):
                for stage in ("practice", "feedback"):
                    self.assertNotIn(job.tool, coach.step(job.role_id, stage, available)["tools"])
                self.assertIn(job.tool, coach.step(job.role_id, "draft", available)["tools"])

    def test_coverage_and_reopened_projects(self):
        self.assertEqual(set(self.cases), set(self.jobs))
        self.assertEqual(self.web, assignments.public())
        self.assertEqual(len({job.role_id for job in self.jobs.values()}), len(self.jobs))
        with TemporaryDirectory() as temp:
            out = Path(temp) / "out"
            summary = assignments.run(output=out)
            self.assertEqual(assignments.PUBLIC.read_bytes(), (out / "summary.json").read_bytes())
            self.assertEqual(summary["cases"], 4 * len(self.jobs))
            for code, result in summary["assignments"].items():
                self.assertEqual([r["id"] for r in result["checks"]], ["base","invalid","revised","returned"])
                hand = result["checks"][-1]
                self.assertEqual(hand, json.loads((out / code / "return.json").read_bytes()))
                self.assertEqual(hand["outcome"]["versions"], 2)
                self.assertEqual(hand["outcome"]["row"], self.cases[code]["key"])
                self.assertNotEqual(hand["outcome"]["recipient"], result["role"])
                self.assertFalse(hand["outcome"]["approved"])
                self.assertTrue(hand["outcome"]["isolated"])
                for stage in practice.STATES:
                    file = out / code / stage / "packet.json"
                    self.assertEqual(json.loads(file.read_bytes()), trial.packet(result["tool"], practice.case(code, stage)))
            with self.assertRaises(FileExistsError):
                assignments.run(output=out)

    def test_registered_and_documented(self):
        registered = catalog.read_tools()
        guide = (catalog.ROOT / "docs/assignments.md").read_text("utf8")
        for job in self.jobs.values():
            with self.subTest(role=job.role_id):
                self.assertEqual(registered[job.tool]["effect"], "read")
                self.assertNotIn(job.tool, runtime.registry("mock_mode"))
                for folder in (job.skill, owner(job.role_id)):
                    path = catalog.ROOT / "skills" / folder / "skill.json"
                    self.assertIn(job.tool, json.loads(path.read_bytes())["tools"])
                current = coach.step(job.role_id, "draft", runtime.registry("read_only"))
                self.assertIn(job.skill, current["skills"])
                self.assertIn(job.tool, current["tools"])
                self.assertIn(job.profile, guide)
                self.assertIn(job.profile, current["guide"])

    def test_all_three_revisions_through_stdio(self):
        with TemporaryDirectory() as root, ExitStack() as stack:
            ctx = Project(root, "revisions")
            client = test_hub.HubStdio()
            client.schemas = {}
            stack.callback(client.doCleanups)
            client.start(root=root, project="revisions")
            registered = {}
            for exercise in self.web:
                for stage in exercise["stages"]:
                    with self.subTest(code=exercise["code"], stage=stage["id"]):
                        source = stage["packet"]
                        # The same immutable table can be named on two different revisions.
                        for key, data in source["assets"].items():
                            if key in registered:
                                self.assertEqual(registered[key], data)
                            else:
                                ctx.put("json", data, key)
                                registered[key] = data
                        response = client.request("tools/call", dict(name=source["tool"], arguments=source["args"]))
                        self.assertFalse(response.get("isError"), response["content"][0]["text"][:180])
                        out = response["structuredContent"]
                        doc = ctx.json(out["result_id"])
                        self.assertEqual(doc, stage["result"])
                        proof.verify(doc, stage["expected"], exercise["code"])
                        self.assertEqual(len(ctx.rows(out["report_id"])), out["total"])
                        raw = ctx.read(out["csv_id"])
                        self.assertEqual(raw, b64decode(stage["csv"]))
                        table = list(csv.DictReader(StringIO(raw.decode("utf-8-sig"))))
                        self.assertEqual(len(table), len(doc["rows"]))
                        for entry, row in zip(table, doc["rows"], strict=True):
                            self.assertEqual(json.loads(entry["evidence_rows"]), row["evidence_rows"])
                            for link in row["evidence_rows"]:
                                ref = source["assets"][link["asset_id"]]
                                self.assertEqual(ref["rows"][link["position"] - 1]["id"], link["row_id"])
                                self.assertEqual((ref["table"], ref["revision"]), (link["table"], link["revision"]))
                        if find_spec("openpyxl"):
                            from openpyxl import load_workbook
                            for bookdata in (ctx.read(out["workbook_id"]), b64decode(stage["workbook"])):
                                book = load_workbook(BytesIO(bookdata), read_only=True)
                                try:
                                    sheet = book["Đối chiếu"]
                                    self.assertEqual(sheet.max_row, 4 + len(table))
                                    self.assertEqual(book["Nguồn"].max_row, 4 + len(source["assets"]))
                                    self.assertEqual([r[0] for r in sheet.iter_rows(min_row=5,values_only=True)],
                                                     [r["subject"] for r in doc["rows"]])
                                finally:
                                    book.close()
                        else:
                            self.assertIsNone(out["workbook_id"])

    def test_corrupt_package_rejected_before_computation(self):
        for item in self.web:
            for problem in ("permission", "source", "revision", "scope", "project", "role", "row", "profile"):
                with self.subTest(code=item["code"], problem=problem):
                    p = deepcopy(item["stages"][0]["packet"])
                    header = p["assets"][p["args"]["source_id"]]
                    ref = next(r for r in header["sources"].values() if p["assets"][r["asset_id"]]["rows"])
                    src = p["assets"][ref["asset_id"]]
                    if problem == "permission":
                        ref["authorized"] = False
                    elif problem == "source":
                        src["rows"][0]["id"] = "another"
                    elif problem == "role":
                        header["role_id"] = "vn-imposter"
                    elif problem == "profile":
                        header["profile"] = "review-r99-v1"
                    else:
                        if problem == "row":
                            src["rows"].append(deepcopy(src["rows"][0]))
                        else:
                            src[problem] = "another"
                        ref["sha256"] = sha256(encode(src)).hexdigest()
                    with self.assertRaises(ValueError):
                        trial.sample(p["tool"], dict(p, expect={}))
