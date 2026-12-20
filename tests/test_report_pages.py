"""Round-trip evidence metadata through immutable reports and the polling API."""
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from servers import jobs, openbim, runtime, storage
from servers.hub import Hub


def evidence(count):
    for i in range(count):
        yield dict(subject=str(i), rule="example", outcome="info", detail="example")


class ReportPages(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.ctx = storage.Project(root)

    def test_final_page_after_restart_has_full_count_with_only_report_id(self):
        key, _ = self.ctx.model_report(evidence(500_025))
        reopened = storage.Project(self.ctx.root)
        cursor = None
        for i in range(250):
            page = runtime.run(reopened, "read_report", dict(report_id=key, cursor=cursor, limit=100))
            self.assertEqual((page["truncated"], page["report_count"], page["stored_count"]),
                             (True, 500_025, 25_000))
            self.assertEqual(len(page["rows"]), 100)
            self.assertEqual(page["rows"][0]["subject"], str(i * 100))
            cursor = page["next_cursor"]
            self.assertEqual(cursor is None, i == 249)
        with self.assertRaisesRegex(ValueError, "INCOMPLETE_REPORT"):
            reopened.rows(key)

    def _legacy(self, count=100):
        key = self.ctx.report(evidence(count))
        with self.ctx.db() as con:
            con.execute("DELETE FROM private WHERE id=?", (key,))
        return key

    def _job(self, key, *, mode=None, age=0, state="done", **metadata):
        job = storage.token("job")
        now = time.time() - age
        with self.ctx.db() as con:
            con.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (job, "ifc_index", b"{}", mode or self.ctx.mode, state, now, now, 1,
                         None, storage.encode({"data": dict(report_id=key, **metadata)})))
        return job

    def _check_readers(self, key, job, expected):
        reopened = storage.Project(self.ctx.root)
        hub = Hub(reopened)
        calls = [("job_status", dict(job_id=job)), ("read_report", dict(report_id=key, cursor=None, limit=100))]
        if expected["stored_count"] > 100:
            cursor = reopened.cursor("report:" + key, expected["stored_count"] - 100)
            calls.append(("read_report", dict(report_id=key, cursor=cursor, limit=100)))
        for name, args in calls:
            with self.subTest(name=name, args=args):
                msg = hub.call(dict(name=name, arguments=args))
                self.assertFalse(msg["isError"], msg)
                result = msg["structuredContent"]
                self.assertEqual({k: result[k] for k in expected}, expected)
                if name == "read_report":
                    self.assertEqual(len(result["rows"]), 100)
                    self.assertEqual(result["next_cursor"] is None,
                                     expected["stored_count"] == 100 or args["cursor"] is not None)

    def test_unmarked_legacy_limit_is_unknown_without_job_counts_and_blocks_bcf(self):
        key, _ = self.ctx.model_report(evidence(25_001))
        with self.ctx.db() as con:
            con.execute("DELETE FROM private WHERE id=?", (key,))
        self._check_readers(key, self._job(key), dict(truncated=None, report_count=None, stored_count=25_000))
        ctx = storage.Project(self.ctx.root, mode="plan_and_approve")
        for source in (key, ctx.put("json", {"report_id": key})):
            with self.assertRaisesRegex(ValueError, "INCOMPLETE_REPORT.*bản sao IFC"):
                openbim.run("bcf_propose_topics", dict(findings_id=source, action="create", bcf_id=None), ctx)
        with ctx.db() as con:
            self.assertEqual(con.execute("SELECT count(*) FROM proposals").fetchone()[0], 0)

    def test_unmarked_legacy_job_recovers_omitted_file_and_truncated_evidence(self):
        for stored, total in ((100, 100), (25_000, 30_000)):
            with self.subTest(stored=stored):
                key, _ = self.ctx.model_report(evidence(total), lambda: None)
                with self.ctx.db() as con:
                    con.execute("DELETE FROM private WHERE id=?", (key,))
                info = dict(truncated=True, report_count=total, stored_count=stored)
                self._check_readers(key, self._job(key, **info), info)
                # A job can report an omission but cannot certify the rows for export.
                with self.assertRaisesRegex(ValueError, "INCOMPLETE_REPORT"):
                    self.ctx.rows(key)

    def test_legacy_flag_alone_does_not_invent_a_total(self):
        key = self._legacy()
        self._check_readers(key, self._job(key, truncated=True),
                            dict(truncated=True, report_count=None, stored_count=100))
        with self.assertRaisesRegex(ValueError, "INCOMPLETE_REPORT"):
            self.ctx.rows(key)

    def test_legacy_results_respect_scope_and_ignore_unrelated_references(self):
        key = self._legacy()
        info = dict(truncated=True, report_count=110, stored_count=100)
        self._job(key, mode="plan_and_approve", **info)
        self._job(key, state="error", **info)
        self._job(key, age=jobs.TTL + 1, **info)
        self._job(key + "other", **info)
        self._job("other", note=key, **info)
        self._check_readers(key, self._job(key), dict(truncated=None, report_count=None, stored_count=100))
        with self.assertRaisesRegex(ValueError, "INCOMPLETE_REPORT"):
            self.ctx.rows(key)
        self.assertEqual(storage.Project(self.ctx.root, mode="plan_and_approve").report_info(key), info)

    def test_legacy_job_expiry_never_reopens_rows_or_bcf(self):
        key = self._legacy()
        job = self._job(key, truncated=True)
        self._check_readers(key, job, dict(truncated=True, report_count=None, stored_count=100))
        with self.ctx.db() as con:
            con.execute("UPDATE jobs SET created=created-? WHERE id=?", (jobs.TTL + 1, job))
        with self.assertRaisesRegex(ValueError, "JOB_NOT_FOUND_OR_EXPIRED"):
            jobs.get(self.ctx, job)
        self._check_readers(key, self._job(key), dict(truncated=None, report_count=None, stored_count=100))
        with self.assertRaisesRegex(ValueError, "INCOMPLETE_REPORT"):
            self.ctx.rows(key)
        ctx = storage.Project(self.ctx.root, mode="plan_and_approve")
        with self.assertRaisesRegex(ValueError, "INCOMPLETE_REPORT"):
            openbim.run("bcf_propose_topics", dict(findings_id=key, action="create", bcf_id=None), ctx)

    def test_job_cannot_certify_unmarked_evidence_even_with_matching_counts(self):
        for flag in ({}, {"truncated": False}):
            key = self._legacy()
            job = self._job(key, report_count=100, stored_count=100, **flag)
            self._check_readers(key, job, dict(truncated=None, report_count=None, stored_count=100))
            with self.assertRaisesRegex(ValueError, "INCOMPLETE_REPORT"):
                self.ctx.rows(key)
        key, _ = self.ctx.model_report(evidence(30_000))
        with self.ctx.db() as con:
            con.execute("DELETE FROM private WHERE id=?", (key,))
        job = self._job(key, report_count=25_000, stored_count=25_000)
        self._check_readers(key, job, dict(truncated=None, report_count=None, stored_count=25_000))
        with self.assertRaisesRegex(ValueError, "INCOMPLETE_REPORT"):
            self.ctx.rows(key)

    def test_new_short_reports_retain_confirmation_across_modes_and_job_expiry(self):
        for key in (self.ctx.report(evidence(100)), self.ctx.model_report(evidence(100))[0]):
            self._job(key, age=jobs.TTL + 1, truncated=True)
            for mode in ("read_only", "plan_and_approve"):
                reopened = storage.Project(self.ctx.root, mode=mode)
                self.assertEqual(reopened.report_info(key), dict(truncated=False, report_count=100, stored_count=100))
                self.assertEqual(len(reopened.rows(key)), 100)

    def test_contradictory_job_counts_do_not_override_a_marker_or_enable_export(self):
        key, _ = self.ctx.model_report(evidence(100), lambda: None)
        other = self._job(key, truncated=True, report_count=110, stored_count=99)
        self._check_readers(key, other, dict(truncated=True, report_count=100, stored_count=100))
        with self.ctx.db() as con:
            con.execute("DELETE FROM private WHERE id=?", (key,))
        self._check_readers(key, other, dict(truncated=None, report_count=None, stored_count=100))
        key = self._legacy()
        self._job(key, truncated=True, report_count=100, stored_count=100)
        conflict = self._job(key, truncated=True, report_count=110, stored_count=100)
        self._check_readers(key, conflict, dict(truncated=None, report_count=None, stored_count=100))

    def test_unmarked_legacy_byte_limit_and_smaller_reports_both_require_confirmation(self):
        row = dict(subject="ố" * 512, rule="scan", outcome="warning", detail="à" * 512)
        count = storage.MAX_MODEL_EVIDENCE // len(storage.encode(row))
        self.assertLess(count, storage.MAX_MODEL_ROWS)
        full, _ = self.ctx.model_report([row] * count)
        self.assertFalse(self.ctx.report_info(full)["truncated"])
        key, _ = self.ctx.model_report([row] * (count + 1))
        self.assertTrue(self.ctx.report_info(key)["truncated"])
        small, _ = self.ctx.model_report([row] * (count - 10))
        with self.ctx.db() as con:
            con.execute("DELETE FROM private WHERE id IN (?,?)", (key, small))
        reopened = storage.Project(self.ctx.root)
        expected = dict(truncated=None, report_count=None, stored_count=count)
        self.assertIsNone(reopened.report_info(small)["truncated"])
        page = reopened.page(key, None, 1)
        job = jobs.status(reopened, dict(status="done", id="old",
                          result=storage.encode({"data": {"report_id": key, "truncated": True}})))
        for result in (page, job):
            self.assertEqual({k: result[k] for k in expected}, expected)
        with self.assertRaisesRegex(ValueError, "INCOMPLETE_REPORT"):
            reopened.rows(key)

    def test_new_report_ending_exactly_at_limit_is_known_complete(self):
        key, _ = self.ctx.model_report(evidence(25_000))
        reopened = storage.Project(self.ctx.root)
        self.assertEqual(reopened.report_info(key),
                         dict(truncated=False, report_count=25_000, stored_count=25_000))
        self.assertEqual(len(reopened.rows(key)), 25_000)

    def test_empty_and_complete_and_missing_artifact(self):
        for n in (0, 1, 3):
            key = self.ctx.report(evidence(n))
            page = self.ctx.page(key, None, 1)
            self.assertEqual((page["truncated"], page["report_count"], page["stored_count"]),
                             (False, n, n))
        key, _ = self.ctx.model_report(evidence(2), lambda: None)
        self.assertEqual(self.ctx.report_info(key), dict(truncated=True, report_count=2, stored_count=2))
        self.assertEqual(len(self.ctx.rows(key)), 2)

    def test_polling_before_and_after_queued_results(self):
        # Simulate worker output but exercise the persistent queue and Hub schemas.
        hub = Hub(self.ctx)
        for cap, n, failed in ((2, 5, False), (2, 1, False), (2, 0, True)):
            job = storage.token("job")
            now = time.time()
            with self.ctx.db() as con:
                con.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?)",
                            (job, "ifc_index", b"{}", self.ctx.mode, "queued", now, now, 0, None, None))

            def poll():
                msg = hub.call(dict(name="job_status", arguments=dict(job_id=job)))
                self.assertFalse(msg["isError"], msg)
                data = msg["structuredContent"]
                return tuple(data[k] for k in ("state", "report_id", "truncated", "report_count", "stored_count"))

            self.assertEqual(poll(), ("queued", None, None, None, None))
            key, lease = jobs._claim(self.ctx)
            self.assertEqual(job, key)
            self.assertEqual(poll(), ("running", None, None, None, None))
            if failed:
                jobs._finish(self.ctx, job, lease, {"error": "WORKER_FAILED"})
                self.assertEqual(poll(), ("error", None, None, None, None))
            else:
                with patch.object(storage, "MAX_MODEL_ROWS", cap):
                    report, _ = self.ctx.model_report(evidence(n))
                jobs._finish(self.ctx, job, lease, {"data": {"report_id": report}})
                self.assertEqual(poll(), ("done", report, n > cap, n, min(n, cap)))
