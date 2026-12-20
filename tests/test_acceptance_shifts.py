"""Prove that only the synthetic, repeatable review can reach the offline page."""
from copy import deepcopy
from hashlib import sha256
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from examples.acceptance import shifts


class ShiftChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.roles = shifts.public_roles()
        cls.receipt = shifts.public_shifts(cls.roles)

    def test_99_rehearsals_in_disposable_projects(self):
        with patch("socket.socket", side_effect=AssertionError("Unexpected network")):
            actual = shifts.exercise()
        self.assertEqual(actual, self.receipt)
        self.assertTrue(actual["simulated"])
        self.assertEqual(len(actual["roles"]), 38)
        for role, item in actual["roles"].items():
            with self.subTest(role=role):
                self.assertEqual(item["missing_evidence"]["check_fields"], ["minh_chung"])
                self.assertEqual(item["wrong_revision"], "rejected")
                saved = item["resumption"]
                self.assertEqual((saved["version"], saved["retry"], saved["isolated"]), (1, "replayed", True))
                self.assertIn(self.roles[role]["reviewer"], saved["next_action"])
                self.assertEqual([r["revision"] for r in saved["sources"]],
                                 [sha256(self.roles[role][key]["csv"].encode()).hexdigest() for key in ("pass", "hold")])

    def test_demo_project_and_mode_required_before_access(self):
        for mode, project in (("read_only", "shift-demo"), ("mock_mode", "other")):
            with self.assertRaisesRegex(ValueError, "MOCK_REQUIRED"):
                shifts._rehearse(SimpleNamespace(mode=mode, project=project), "", {})

    def test_source_change_requires_regenerating_the_receipt(self):
        roles = deepcopy(self.roles)
        roles[next(iter(roles))]["hold"]["csv"] += "\n"
        with self.assertRaisesRegex(ValueError, "STALE_ROLE_REHEARSAL"):
            shifts.public_shifts(roles)

    def test_reject_edited_receipt_and_unexpected_fields(self):
        key = next(iter(self.roles))
        edits = [([], "private", "extra"), (["roles", key], "extra", 2),
                 (["roles", key], "wrong_revision", "accepted"),
                 (["roles", key, "resumption"], "version", True),
                 (["roles", key, "resumption"], "isolated", False),
                 (["roles", key, "resumption", "sources", 1], "revision", "a" * 64)]
        for path, field, replacement in edits:
            data = deepcopy(self.receipt)
            target = data
            for part in path:
                target = target[part]
            target[field] = replacement
            with self.subTest(field=field), patch.object(shifts, "RESULT") as file:
                file.read_bytes.return_value = json.dumps(data).encode()
                with self.assertRaises(ValueError):
                    shifts.public_shifts(self.roles)
