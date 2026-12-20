"""Exercise the read-only Hub and SQLite report cursors with a synthetic pipe peer."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import UUID

from examples.field import navis_trial
from servers import navis_capture, runtime
from servers.storage import Project


class NavisIntegration(unittest.TestCase):
    def setUp(self):
        self.exchange = self.enterContext(patch("servers.native_pipe.exchange", side_effect=self.peer))
        root = self.enterContext(TemporaryDirectory(prefix=".test-"))
        self.ctx = Project(root, mode="read_only", native=["navisworks:1234"])
        self.args = navis_trial.simulated_input("match")
        demo = self.args.pop("capture")
        self.pin = dict(demo["pin"], protocol_version=2)
        self.rows = navis_capture.decode(demo, self.args["test_id"], self.args["last_run"])
        self.overrides = {}
        self.exchange.assert_not_called()

    def peer(self, host, pid, request):
        version = 1 if request["stage"] == "status" else 2
        self.assertEqual((host, pid, request["host"], request["version"]), ("navisworks", 1234, host, version))
        self.assertEqual(request["permit"], "")
        action = request["action"]
        if request["stage"] == "status":
            self.assertEqual((action, request["args"], request["session"], request["revision"]), ("", {}, "", ""))
        else:
            self.assertEqual(request["stage"], "query")
            self.assertIn(action, ("models", "tests", "results"))
            self.assertEqual((request["session"], request["revision"]), ("a" * 32, "b" * 64))
            expected = dict(test_id=self.args["test_id"], limit=199) if action == "results" else {}
            self.assertEqual(request["args"], expected)
        reply = dict(id=request["id"], host=host, pid=pid, session="a" * 32, revision="b" * 64,
                     ok=True, protocol_version=2, permit="", rows=self.rows[action] if action else [])
        reply.update(self.overrides.get(action, {}))
        return reply

    def tearDown(self):
        # Reports are local evidence. No plan, write intent, receipt or asset should be created.
        with self.ctx.db() as con:
            for table in ("proposals", "plans", "assets"):
                self.assertEqual(con.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)
            # Each successful read now records a completeness marker in the same transaction.
            reports = dict(con.execute("SELECT id, total FROM reports"))
            expected = {("cursor", "secret")} | {(key, "complete_report") for key in reports}
            self.assertEqual({tuple(row) for row in con.execute("SELECT id, category FROM private")}, expected)
            for key, total in reports.items():
                self.assertEqual(self.ctx.report_info(key),
                                 dict(truncated=False, report_count=total, stored_count=total))

    def actions(self):
        return [call.args[2]["action"] or "status" for call in self.exchange.call_args_list]

    def collect(self, page_size=1):
        def call(name, args):
            self.assertIn(name, ("native_status", "navis_read", "read_report"))
            return runtime.run(self.ctx, name, args)

        return navis_capture.collect(call, self.pin, self.args["test_id"], self.args["last_run"],
                                     page_size=page_size)

    def reconcile(self, capture):
        before = self.exchange.call_count
        output = runtime.run(self.ctx, "navis_reconcile_saved", dict(self.args, capture=capture))
        self.assertEqual(self.exchange.call_count, before)
        return output

    def test_signed_pages_and_drafts_match_demo(self):
        capture = self.collect()
        self.assertEqual(self.actions(), ["status", "models", "tests", "results", "status"])
        self.assertEqual(navis_capture.decode(capture, self.args["test_id"], self.args["last_run"]), self.rows)
        for action, count in (("models", 2), ("tests", 2), ("results", 4)):
            batch = capture[action]
            self.assertEqual(batch["report"]["count"], count)
            self.assertEqual(len(batch["pages"]), count + int(action == "results"))
            self.assertIsNone(batch["pages"][-1]["next_cursor"])
            for offset, page in enumerate(batch["pages"][:-1], 1):
                scope = "report:" + batch["report"]["report_id"]
                self.assertEqual(self.ctx.offset(scope, page["next_cursor"]), offset)
        result = self.reconcile(capture)
        expected = runtime.run(self.ctx, "navis_reconcile_saved", navis_trial.simulated_input("match"))
        self.assertEqual(result, expected)
        self.assertTrue(result["matched"] and result["reviewable"])
        self.assertEqual([r["signed_distance_mm"] for r in result["rows"]], [-8, -12, 25, 50])
        self.assertFalse(result["review"]["scope_complete"])
        self.assertEqual(len(result["review"]["draft_topics"]), 2)
        self.assertEqual(result["review"]["summary"]["close_candidate"], 0)

    def test_reject_changed_or_incomplete_counted_pages(self):
        capture = self.collect()
        pages = capture["results"]["pages"]
        last = pages[-1]
        for change in (dict(truncated=True), dict(stored_count=4), dict(report_count=4, stored_count=4)):
            pages[-1] = last | change
            with self.assertRaisesRegex(ValueError, "INCOMPLETE_REPORT"):
                navis_capture.decode(capture, self.args["test_id"], self.args["last_run"])
        pages[-1] = dict(rows=last["rows"], next_cursor=None)
        with self.assertRaisesRegex(ValueError, "MIXED_REPORT_PAGES"):
            self.reconcile(capture)

    def test_report_cursor_cannot_be_reused_on_another_report(self):
        capture = self.collect()
        cursor = capture["models"]["pages"][0]["next_cursor"]
        with self.assertRaisesRegex(ValueError, "INVALID_CURSOR"):
            runtime.run(self.ctx, "read_report", dict(report_id=capture["tests"]["report"]["report_id"],
                                                      limit=1, cursor=cursor))
        self.assertEqual(self.exchange.call_count, 5)

    def test_changed_revision_aborts_before_reading_results(self):
        self.overrides["tests"] = dict(revision="c" * 64)
        with self.assertRaisesRegex(ValueError, "STALE_DOCUMENT"):
            self.collect()
        self.assertEqual(self.actions(), ["status", "models", "tests"])

    def test_truncated_results_are_not_retried(self):
        for row in self.rows["results"]:
            row["truncated"] = True
        with self.assertRaisesRegex(ValueError, "INCOMPLETE_SAVED_RESULTS"):
            self.collect()
        self.assertEqual(self.actions(), ["status", "models", "tests", "results"])

    def test_different_reference_suppresses_drafts(self):
        capture = self.collect()
        self.args["reference"] = navis_trial.simulated_input("drift")["reference"]
        result = self.reconcile(capture)
        self.assertFalse(result["matched"])
        self.assertFalse(result["reviewable"])
        self.assertIsNone(result["review"])
        self.assertEqual({issue["code"] for issue in result["issues"]},
                         {"MISSING_RESULT", "EXTRA_RESULT", "STATUS_MISMATCH", "DISTANCE_MISMATCH"})

    def test_maximum_saved_batch_keeps_every_hit_and_blocks_review(self):
        header, hit, *_ = self.rows["results"]
        header["returned"] = 199
        ref = self.args["reference"]["results"][0]
        ids = [str(UUID(int=i)) for i in range(1000, 1199)]
        self.rows["results"] = [header] + [dict(hit, result_id=key) for key in ids]
        self.args["reference"]["results"] = [dict(ref, result_id=key) for key in ids]
        self.args["labels"] = []
        capture = self.collect(page_size=100)
        self.assertEqual(capture["results"]["report"]["count"], 199)
        self.assertGreater(len(capture["results"]["pages"]), 1)
        result = self.reconcile(capture)
        self.assertTrue(result["matched"])
        self.assertEqual([row["result_id"] for row in result["rows"]], ids)
        self.assertFalse(result["reviewable"])
        self.assertEqual([issue["code"] for issue in result["issues"]], ["REVIEW_LIMIT"])
        self.assertIsNone(result["review"])

    def test_review_boundary_preserves_every_row_and_never_closes(self):
        header, hit, *_ = self.rows["results"]
        ref = self.args["reference"]["results"][0]
        label = self.args["labels"][0]
        for size in (0, 100, 101):
            with self.subTest(size=size):
                header.update(returned=size, top_level_items=int(size > 0))
                self.rows["tests"][1]["top_level_items"] = header["top_level_items"]
                ids = [str(UUID(int=i+1000)) for i in range(size)]
                self.rows["results"] = [header] + [dict(hit, result_id=key) for key in ids]
                self.args["reference"]["results"] = [dict(ref, result_id=key) for key in ids]
                self.args["labels"] = [dict(label, result_id=key) for key in ids]
                result = self.reconcile(self.collect(page_size=25))
                self.assertTrue(result["matched"])
                self.assertEqual(len(result["rows"]), size)
                self.assertEqual(result["reviewable"], size <= 100)
                if size <= 100:
                    self.assertEqual(result["review"]["summary"]["close_candidate"], 0)
                    self.assertEqual(len(result["review"]["draft_topics"]), int(size > 0))
                else:
                    self.assertIsNone(result["review"])

    def test_bad_context_or_missing_label_cannot_fall_back_to_review(self):
        capture = self.collect()
        self.args["labels"].pop()
        with self.assertRaisesRegex(ValueError, "INVALID_LABEL_MAP"):
            self.reconcile(capture)
        self.args["source"] = "../private"
        with self.assertRaisesRegex(ValueError, "INVALID_INPUT: source"):
            self.reconcile(capture)

    def test_rerun_is_inaccessible_in_read_only(self):
        for name in ("native_propose", "navis_propose_test", "plan_actions", "execute_plan"):
            self.assertNotIn(name, runtime.enabled(self.ctx))
        with self.assertRaisesRegex(ValueError, "INVALID_INPUT"):
            runtime.run(self.ctx, "navis_read", dict(document_id=self.pin["document_id"],
                        revision=self.pin["revision"], query=dict(action="rerun", test_id=self.args["test_id"])))
        self.exchange.assert_not_called()
