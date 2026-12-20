"""Independently check the eight published source discrepancies via a real stdio client."""
from contextlib import ExitStack
import csv
from io import StringIO
import json
from tempfile import TemporaryDirectory
import unittest

from examples.workbench import evidence, trial
from servers import catalog, reviews
from servers.storage import Project
from tests import test_hub


class EvidenceIntegration(unittest.TestCase):
    def test_all_eight_through_public_mcp(self):
        page = (catalog.ROOT / "index.html").read_text("utf8")
        published = json.loads(page.split('id="catalog">', 1)[1].split("</script>", 1)[0])["evidenceCases"]
        self.assertEqual([i["code"] for i in published], [f"E{i:02d}" for i in range(1, 9)])
        self.assertEqual(published, evidence.public_cases())
        with TemporaryDirectory() as root, ExitStack() as stack:
            ctx = Project(root, "discrepancies")
            client = test_hub.HubStdio()
            client.schemas = {}
            stack.callback(client.doCleanups)
            client.start(root=root, project="discrepancies")
            for item in published:
                with self.subTest(code=item["code"]):
                    p = item["packet"]
                    trial.import_packet(ctx, p)
                    response = client.request("tools/call", dict(name=p["tool"], arguments=p["args"]))
                    self.assertFalse(response.get("isError"), response["content"][0]["text"][:200])
                    receipt = response["structuredContent"]
                    result = ctx.json(receipt["result_id"])
                    self.assertEqual(result, item["result"])
                    for key, value in reviews.public_result(result).items():
                        self.assertEqual(value, receipt[key])
                    rows = list(csv.DictReader(StringIO(ctx.read(receipt["csv_id"]).decode("utf-8-sig"))))
                    self.assertEqual([r["outcome"] for r in rows], [r["outcome"] for r in result["rows"]])
                    self.assertEqual(len(rows), len(ctx.rows(receipt["report_id"])))

    def test_independent_results_survive(self):
        records = {i["code"]: i["result"] for i in evidence.public_cases()}
        for code, pair in (("E01", (32, 132)), ("E02", (18, 118)), ("E03", (7, 8))):
            conflicts = records[code]["data"]["source_checks"]["conflicts"]
            self.assertIn(pair, [(d["issued"], d["working"]) for c in conflicts for d in c["differences"]])
        self.assertEqual(records["E03"]["rows"][0]["issued_difference"], -1)
        self.assertIn("BB-11", [r.get("record_id") for r in records["E04"]["rows"]])
        self.assertEqual(records["E06"]["summary"]["ready"], 1)
        self.assertEqual(records["E07"]["summary"]["approved"], 1000)
        self.assertEqual(records["E08"]["summary"]["on_time_pct"], 81.82)
