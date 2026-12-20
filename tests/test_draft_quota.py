"""Draft quota management belongs to the human operating the local project store."""
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from servers import runtime
from servers.storage import Project


class DraftQuota(unittest.TestCase):
    def setUp(self):
        self.root = self.enterContext(TemporaryDirectory())
        self.ctx = Project(self.root)

    def admin(self, *args):
        proc = subprocess.run([sys.executable, "-B", "-m", "servers.local", "--root", self.root,
                               "--project", "demo", *args], capture_output=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def test_release_only_selected_receipt_at_limit(self):
        keys = [self.ctx.put_pasted(f"{i:064x}", {"row": i}) for i in range(256)]
        other = Project(self.root, mode="plan_and_approve")
        with self.assertRaisesRegex(ValueError, "PASTED_DRAFT_LIMIT"):
            other.put_pasted("f" * 64, {})
        drafts = self.admin("list-drafts")
        self.assertEqual([d["source_id"] for d in drafts], keys)
        digest = self.ctx.revision(keys[1])
        with self.assertRaisesRegex(ValueError, "DRAFT_HASH_MISMATCH"):
            other.release_pasted(keys[1], drafts[2]["sha256"])
        self.assertEqual(len(other.pasted_drafts()), 256)
        self.assertEqual(self.admin("release-draft", keys[1], "--sha256", digest),
                         dict(source_id=keys[1], sha256=digest, released=True))
        with self.assertRaisesRegex(ValueError, "ACTIVE_PASTED_DRAFT_NOT_FOUND"):
            self.ctx.release_pasted(keys[1], digest)
        self.assertEqual(len(other.pasted_drafts()), 255)
        self.assertEqual(self.ctx.json(keys[1]), {"row": 1})
        self.assertEqual(other.put_pasted(f"{1:064x}", {"row": 1}), keys[1])
        self.assertEqual(other.put_pasted("f" * 64, {}), "paste_" + "f" * 64)
        with self.assertRaisesRegex(ValueError, "PASTED_DRAFT_LIMIT"):
            other.put_pasted("e" * 64, {})
        self.assertEqual(len(other.pasted_drafts()), 256)

    def test_project_and_mock_boundary_no_client_operation(self):
        source = self.ctx.put_pasted("d" * 64, {})
        with self.assertRaisesRegex(ValueError, "RESERVED_PASTED_DRAFT_ID"):
            self.ctx.put("json", {}, "paste_" + "a" * 64)
        regular = self.ctx.put("json", {}, "paste_invoice")
        digest = self.ctx.revision(source)
        with self.assertRaisesRegex(ValueError, "ACTIVE_PASTED_DRAFT_NOT_FOUND"):
            self.ctx.release_pasted(regular, digest)
        with self.assertRaisesRegex(ValueError, "ACTIVE_PASTED_DRAFT_NOT_FOUND"):
            Project(self.root, project="another").release_pasted(source, digest)
        with self.assertRaisesRegex(ValueError, "DRAFT_ADMIN_DENIED"):
            Project(self.root, mode="mock_mode").release_pasted(source, digest)
        self.assertEqual(len(self.ctx.pasted_drafts()), 1)
        for mode in ("read_only", "plan_and_approve", "mock_mode"):
            self.assertFalse({"list_drafts", "release_draft", "release_pasted"} & runtime.registry(mode).keys())
