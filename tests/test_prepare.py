"""Use the generated @request files and immutable local data, without a CAD session."""
from hashlib import sha256
from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.workbench import extended, prepare, trial
from servers import runtime
from servers.storage import Project


class Prepare(unittest.TestCase):
    def test_all_requests_and_cli(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "demo"
            info = prepare.prepare(folder)
            self.assertEqual(info, json.loads((folder/"manifest.json").read_bytes()))
            self.assertTrue(info["synthetic"])
            with self.assertRaises(FileExistsError):
                prepare.prepare(folder)
            ctx = Project(folder, prepare.PROJECT, mode="plan_and_approve")
            for key, digest in info["assets"].items():
                self.assertEqual(digest, sha256(ctx.read(key)).hexdigest())
                self.assertEqual(ctx.read(key), (folder/"assets"/f"{key}.{ctx.kind(key)}").read_bytes())
            for alias, name, case in prepare.entries():
                with self.subTest(alias=alias, name=name):
                    file = folder / "requests" / f"{alias}.json"
                    args = json.loads(file.read_bytes())
                    self.assertEqual(name, info["commands"][alias]["tool"])
                    self.assertEqual(args, case["args"])
                    if alias == "vn-site-engineer":
                        out = subprocess.run([sys.executable, "-B", "-m", "servers.local",
                                              "--root", str(folder), "--project", prepare.PROJECT,
                                              "--mode", "read_only", "call", name, "@"+str(file)],
                                             check=True, capture_output=True, timeout=40)
                        result = json.loads(out.stdout)
                    else:
                        result = runtime.run(ctx, name, args)
                    if name in extended.REQUESTS:
                        doc = extended.read(ctx, name, args, case["assets"], result)
                        self.assertEqual(doc, extended.sample(name, case))
                        continue
                    doc = ctx.json(result["result_id"])
                    self.assertEqual(doc, trial.sample(name, case))
                    self.assertEqual(len(doc["rows"]), result["total"])
            req = folder / "requests"
            index = json.loads((req/"vn-bim-coordinator-index.json").read_bytes())
            self.assertEqual(ctx.kind(index["model_id"]), "ifc")
            if find_spec("ifcopenshell"):
                item = runtime.run(ctx, "ifc_index", index)
                elements = ctx.json(item["index_id"])["elements"]
                self.assertGreater(len(elements), 0)
                self.assertEqual(item["elements"], len(elements))
            imported = runtime.run(ctx, "schedule_import", json.loads(
                (req/"vn-planning-engineer-import.json").read_bytes()))
            self.assertEqual(imported["activities"], 4)
            args = json.loads((req/"vn-planning-engineer-cpm.json").read_bytes())
            self.assertEqual(ctx.json(imported["schedule_id"]), ctx.json(args["schedule_id"]))
            args["schedule_id"] = imported["schedule_id"]
            self.assertEqual(runtime.run(ctx, "schedule_cpm", args)["critical_count"], 3)
            record = json.loads((req/"vn-planning-engineer.json").read_bytes())
            self.assertTrue(runtime.run(ctx, "planning_lookahead", record)["activities"])

    def test_edited_input_is_separate(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"foreman"
            subprocess.run([sys.executable, "-B", "-m", "examples.workbench.trial",
                            "--role", "vn-foreman", "--output", str(out)],
                           capture_output=True, check=True, timeout=45)
            self.assertEqual(json.loads((out/"result.json").read_bytes())["summary"]["new_quantity_total"], 28)
            self.assertEqual(json.loads((out/"packet.json").read_bytes())["tool"], "site_output_reconcile")
