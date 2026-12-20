import csv
from datetime import date
from hashlib import sha256
import io
import json
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

from examples.acceptance import roles as trials
from servers import coach, ledger, start


class RoleAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.roles = trials.public_roles()

    def test_catalog_and_card_order(self):
        self.assertEqual(list(self.roles), start.roles())
        self.assertEqual(len(self.roles), 38)
        expected_steps = ["handover", "audit", "practice", "feedback", "draft", "verify", "handoff", "readiness"]
        for key, item in self.roles.items():
            with self.subTest(role=key):
                self.assertEqual(set(item), {"title", "statement", "product", "reviewer", "steps", "pass", "hold"})
                self.assertEqual(item["steps"], expected_steps)
                card = coach.start(item["statement"])
                self.assertEqual(card["status"], "matched")
                self.assertEqual((card["role_id"], card["role"], card["product"]),
                                 (key, item["title"], item["product"]))

    def test_exercise_only_before_feedback(self):
        for key, item in self.roles.items():
            with self.subTest(role=key):
                profile = coach.profile(key)
                pre_feedback = [coach.start(item["statement"]),
                                coach.step(key, "audit"), coach.step(key, "practice")]
                for card in pre_feedback:
                    self.assertNotIn(profile["answer"], json.dumps(card, ensure_ascii=False))
                self.assertEqual(pre_feedback[-1]["message"], "BÀI TẬP GIẢ ĐỊNH\n" + profile["exercise"])
                self.assertIn(profile["answer"], coach.step(key, "feedback")["message"])
                self.assertNotIn(profile["answer"], json.dumps(item, ensure_ascii=False))

    def test_csv_counts_flags_deadlines_and_report_ids(self):
        row_ids = set()
        evidence = set()
        report_ids = set()
        notes = set()
        cutoff = date(2026, 5, 7)
        for key, item in self.roles.items():
            for case in ("pass", "hold"):
                with self.subTest(role=key, case=case):
                    blocked = case == "hold"
                    sample = item[case]
                    self.assertEqual(set(sample), {"csv", "summary", "issues", "note"})
                    data = sample["csv"].encode("utf-8")
                    self.assertFalse(data.startswith(b"\xef\xbb\xbf"))
                    self.assertNotIn(b"\r", data)
                    self.assertEqual(data.count(b"\n"), 2)
                    reader = csv.DictReader(io.StringIO(sample["csv"], newline=""), strict=True)
                    self.assertEqual(reader.fieldnames, ledger.headers(key))
                    row, = reader
                    self.assertEqual(row["phu_trach"], item["reviewer"])
                    self.assertEqual(row["trang_thai"], "CHO" if blocked else "DA_DOI_CHIEU")
                    self.assertEqual(date.fromisoformat(row["han_xu_ly"]) < cutoff, blocked)
                    for field in ledger.CONTROL:
                        self.assertTrue(row[field].strip())
                    missing = [field for field, value in row.items() if value == ""]
                    self.assertEqual(len(missing), int(blocked))
                    self.assertTrue(set(missing).isdisjoint(ledger.CONTROL))
                    flags = [{"line": 2, "flags": ["blocked", "overdue", "incomplete"],
                              "check_fields": missing}] if blocked else []
                    self.assertEqual(sample["issues"], flags)
                    digest = sha256(f"ledger-v1/{key}/{cutoff}/".encode() + data).hexdigest()
                    summary = dict(report_id="local_" + digest, records=1, incomplete=int(blocked),
                                   duplicate_ids=0, overdue=int(blocked), blocked=int(blocked))
                    self.assertEqual(sample["summary"], summary)
                    self.assertEqual(ledger.audit(data, key, cutoff), (summary, flags))
                    self.assertTrue(row["minh_chung"].startswith("DEMO-"))
                    self.assertTrue(sample["note"].strip())
                    row_ids.add(row["ma_dong"])
                    evidence.add(row["minh_chung"])
                    report_ids.add(summary["report_id"])
                    notes.add(sample["note"])
        self.assertEqual([len(group) for group in (row_ids, evidence, report_ids, notes)], [76] * 4)

    def test_fixture_mismatch_is_reported(self):
        fixtures = json.loads(trials.DATA.read_text(encoding="utf-8"))
        role = "vn-architect"
        with patch.object(trials, "DATA") as alternate:
            fixtures[role]["hold"]["values"][0] = ""
            alternate.read_text.return_value = json.dumps(fixtures)
            with self.assertRaisesRegex(ValueError, f"{role}: Ca hold có cột thiếu sai dự kiến"):
                trials.public_roles()
            del fixtures[role]
            alternate.read_text.return_value = json.dumps(fixtures)
            with self.assertRaisesRegex(ValueError, "Mẫu và danh mục nghề lệch nhau"):
                trials.public_roles()

    def test_cli_summary_and_full(self):
        command = [sys.executable, "-B", "-m", "examples.acceptance.roles"]
        env = {**os.environ, "PYTHONUTF8": "1"}
        summary = json.loads(subprocess.check_output(command, env=env))
        self.assertEqual(summary, {
            "as_of": "2026-05-07", "simulated": True, "roles": 38, "cases": 76,
            "pass": 38, "hold": 38, "steps_checked": 304, "records": 76,
            "incomplete": 38, "duplicate_ids": 0, "overdue": 38, "blocked": 38,
        })
        raw = subprocess.check_output([*command, "--full"], env=env)
        self.assertIn("Kiến trúc sư".encode(), raw)
        self.assertEqual(json.loads(raw), self.roles)
