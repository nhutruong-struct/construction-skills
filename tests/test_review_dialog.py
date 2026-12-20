"""Synthetic review decisions only. Never opens a GUI or contacts an Autodesk process."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from servers import local, plans, review_dialog
from servers.storage import Project


class DialogReview(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(prefix=".test-")
        self.addCleanup(directory.cleanup)
        self.ctx = Project(directory.name, mode="plan_and_approve")
        self.show = self.enterContext(patch.object(review_dialog, "_show", return_value=False))
        self.input_tty = self.enterContext(patch("sys.stdin"))
        self.output_tty = self.enterContext(patch("sys.stdout"))
        self.input_tty.isatty.return_value = self.output_tty.isatty.return_value = True
        self.plan = self.create_plan(1)
        self.key = self.plan["plan_id"]

    def create_plan(self, n):
        proposal = self.ctx.propose("dxf", b"synthetic")
        report = self.ctx.report([dict(subject="drawing", rule="TEST", outcome="info",
                                       detail=f"Layer {i}") for i in range(n)])
        plans.bind_review(self.ctx, "cad_propose_layers", proposal, report)
        return plans.plan_actions(self.ctx, "drawing", "absent", [proposal])

    def assert_pending(self):
        with self.ctx.db() as con:
            row = con.execute("SELECT approver,receipt FROM plans WHERE id=?", (self.key,)).fetchone()
            self.assertEqual(tuple(row), (None, None))

    def test_cli_dialog_approves_exact_reviewed_plan_without_executing(self):
        args = ["servers.local", "--root", str(self.ctx.root), "--mode", self.ctx.mode,
                "approve", self.key, "--dialog"]
        self.show.return_value = True
        with patch("sys.argv", args), patch("builtins.input") as read, \
                patch.object(plans, "approve", wraps=plans.approve) as approve:
            local.main()
            read.assert_not_called()
            key, inspected = self.show.call_args.args
            title, body = review_dialog._review_text(key, inspected)
            self.assertIn("Tạo bản sao", title)
            for field in [self.key, self.plan["plan_hash"], "Layer 0", "cad_propose_layers"]:
                self.assertIn(field, body)
            self.assertEqual(approve.call_count, 1)
            self.assertEqual(approve.call_args.args[1:], (self.key, self.plan["plan_hash"]))
        with self.ctx.db() as con:
            row = con.execute("SELECT approver,receipt FROM plans WHERE id=?", (self.key,)).fetchone()
            self.assertTrue(row["approver"])
            self.assertIsNone(row["receipt"])
            self.assertEqual(con.execute("SELECT count(*) FROM assets").fetchone()[0], 0)

    def test_refusal_close_and_non_boolean_do_not_approve(self):
        for decision in (False, None, "yes", 1):
            self.show.return_value = decision
            with self.assertRaisesRegex(ValueError, "OPERATOR_DECLINED"):
                review_dialog.approve_one(self.ctx, self.key)
            self.assert_pending()

    def test_tty_and_complete_review_are_required_before_showing(self):
        self.input_tty.isatty.return_value = False
        with self.assertRaisesRegex(ValueError, "INTERACTIVE_REVIEW_REQUIRED"):
            review_dialog.approve_one(self.ctx, self.key)
        self.input_tty.isatty.return_value = True
        with self.assertRaisesRegex(ValueError, "REVIEW_TRUNCATED"):
            review_dialog.approve_one(self.ctx, self.create_plan(21)["plan_id"])
        self.show.assert_not_called()
        self.assert_pending()

    def test_expired_before_and_during_review(self):
        deadline = plans.inspect_plan(self.ctx, self.key)["scope"]["expires"]
        with patch("servers.review_dialog.time.time", return_value=deadline):
            with self.assertRaisesRegex(ValueError, "PLAN_EXPIRED"):
                review_dialog.approve_one(self.ctx, self.key)
        self.show.assert_not_called()
        self.show.return_value = True
        with patch("servers.review_dialog.time.time", side_effect=[deadline-1, deadline]):
            with self.assertRaisesRegex(ValueError, "PLAN_EXPIRED"):
                review_dialog.approve_one(self.ctx, self.key)
        self.show.assert_called_once()
        self.assert_pending()

    def test_tamper_after_display_is_rejected_under_lock(self):
        def changed(_, info):
            with self.ctx.db() as con:
                con.execute("UPDATE evidence SET row_json='{}' WHERE report=?",
                            (info["scope"]["review"]["report_id"],))
            return True

        self.show.side_effect = changed
        with self.assertRaisesRegex(ValueError, "REVIEW_CHANGED_REPLAN"):
            review_dialog.approve_one(self.ctx, self.key)
        self.assert_pending()

    def test_native_details_include_pid_and_arguments(self):
        native = dict(host="revit", action="wall", args={"x1_mm": 0, "x2_mm": 3000})
        scope = dict(native=native, source=None, target="revit_12345_test", project="fixture",
                     action="native", review={"tool": "native_propose"})
        fixture = dict(scope=scope, preview=[{"detail": "A\u202eB"}], plan_hash="a"*64)
        title, body = review_dialog._review_text("plan_sample", fixture)
        self.assertIn("PID 12345", title)
        self.assertIn('"x2_mm": 3000', body)
        self.assertIn(r"A\u202eB", body)


if __name__ == "__main__":
    unittest.main()
