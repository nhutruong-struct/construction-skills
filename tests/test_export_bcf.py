"""Check independent BCF 2.1 readback of the synthetic coordination example."""
from importlib.util import find_spec
from io import BytesIO
import json
from pathlib import Path
import unittest
from uuid import UUID
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from examples.trades.export_bcf import build, verify
from servers.clash_bcf_review import run

_CASE = Path(__file__).resolve().parents[1] / "skills/clash-bcf-review/examples/case.json"


class ExportBcfTests(unittest.TestCase):
    def setUp(self):
        self.case = json.loads(_CASE.read_text(encoding="utf-8"))
        self.drafts = self.case["output"]["draft_topics"]

    def test_reproducible_open_topics(self):
        payload = build(self.case)
        self.assertEqual(payload, build(self.case))
        drafts = {draft["title"]: draft for draft in self.drafts}
        self.assertEqual(len(drafts), 2)
        with ZipFile(BytesIO(payload)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(len(archive.namelist()), 1 + len(self.drafts))
            self.assertEqual(ET.fromstring(archive.read("bcf.version")).get("VersionId"), "2.1")
            for entry in archive.infolist():
                self.assertEqual(entry.date_time, (2026, 1, 1, 0, 0, 0))
                if entry.filename == "bcf.version":
                    continue
                markup = ET.fromstring(archive.read(entry))
                topic = markup.find("Topic")
                guid = UUID(topic.get("Guid"))
                self.assertEqual(entry.filename, f"{guid}/markup.bcf")
                self.assertEqual(topic.get("TopicStatus"), "Open")
                self.assertEqual(topic.findtext("CreationDate"), "2026-01-01T00:00:00Z")
                self.assertIn("DEMO", topic.findtext("CreationAuthor"))
                self.assertIsNone(markup.find("Viewpoints"))
                self.assertIsNone(markup.find("Header"))
                row = drafts.pop(topic.findtext("Title"))
                self.assertEqual(topic.findtext("Description"), row["description"])
                self.assertEqual(topic.findtext("Priority"), row["priority"])
                self.assertIn("IFC GlobalId " + " / ".join(row["ifc_guids"]), row["description"])
                labels = ["DEMO", f"action={row['action']}"]
                if row["issue_id"]:
                    labels.append(f"issue_id={row['issue_id']}")
                labels.extend(f"result_id={v}" for v in row["result_ids"])
                self.assertCountEqual([item.text for item in topic.findall("Labels")], labels)
            self.assertFalse(drafts)
            for follow_up in self.case["output"]["follow_up"]:
                self.assertNotIn(follow_up["issue_id"].encode(), payload)

    def test_navisworks_pair_stays_distinct_from_ifc(self):
        a, b = str(UUID(int=1)), str(UUID(int=2))
        args = self.case["input"]
        args.update(origin="navisworks", previous_issues=[],
                    clashes=[dict(args["clashes"][0], a=a, b=b)])
        self.case["output"] = run(args)
        payload = build(self.case)
        if find_spec("bcf"):
            self.assertEqual(verify(payload, self.case), 1)
        with ZipFile(BytesIO(payload)) as archive:
            self.assertEqual(len(archive.namelist()), 2)
            name = next(path for path in archive.namelist() if path.endswith("markup.bcf"))
            markup = ET.fromstring(archive.read(name))
            description = markup.findtext("Topic/Description")
            self.assertIn(f"Navisworks InstanceGuid {a} / {b}", description)
            self.assertNotIn("IFC GlobalId", description)
            self.assertIsNone(markup.find("Viewpoints"))

    def test_rejects_unverified_closure(self):
        self.drafts[0]["action"] = "close"
        with self.assertRaises(ValueError):
            build(self.case)

    @unittest.skipUnless(find_spec("bcf"), "bcf-client from requirements-phase1.txt is optional")
    def test_readback(self):
        payload = build(self.case)
        self.assertEqual(verify(payload, self.case), len(self.drafts))
        self.case["input"]["revision"] = "R04"
        self.case["output"] = run(self.case["input"])
        with self.assertRaisesRegex(ValueError, "topic mismatch"):
            verify(payload, self.case)
