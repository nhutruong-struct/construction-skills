"""Exercise project-local shift notes through their strict schemas and real SQLite."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from servers import project_memory as memory
from servers.catalog import FORMATS, Schema
from servers.storage import Project


ROLE = "vn-bim-modeler"


def note(version=0, **changes):
    fields = dict(role_id=ROLE, expected_version=version, idempotency_key=f"ca-{version + 1}",
                  completed=["Đã đối chiếu Level 1"], pending=["Chờ xác nhận khu B"],
                  next_action="Kiểm tra mã tường tầng 1", decisions=[],
                  sources=[{"source": "A-101", "revision": "P03"}])
    return {**fields, **changes}


class ProjectMemory(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory(prefix=".test-")
        self.addCleanup(work.cleanup)
        self.ctx = Project(work.name, mode="plan_and_approve")

    def call(self, name, args, ctx=None):
        ctx = ctx or self.ctx
        data = memory.run(ctx, name, args)
        spec = next(s for s in memory.specs(ctx.mode) if s["name"] == name)
        Schema(spec["outputSchema"], format_checker=FORMATS).validate(data)
        return data

    def resume(self, ctx=None, role=ROLE):
        return self.call("project_resume", {"role_id": role}, ctx)

    def test_read_only_no_notes_no_tables_and_can_resume_after_relaunch(self):
        reader = Project(self.ctx.root)
        self.assertEqual([s["name"] for s in memory.specs(reader.mode)], ["project_resume"])
        self.assertEqual(memory.recorded_roles(reader), [])
        self.assertEqual(self.resume(reader), dict(role_id=ROLE, version=0, found=False, latest=None,
                                                   history=[], history_truncated=False, source_checks=[]))
        with self.assertRaisesRegex(ValueError, "TOOL_NOT_ENABLED"):
            memory.run(reader, "project_checkpoint", note())
        with reader.db() as con:
            self.assertFalse(con.execute("SELECT 1 FROM sqlite_master WHERE name='shift_notes'").fetchone())
        first = self.call("project_checkpoint", note())
        new = self.resume(Project(reader.root))
        self.assertEqual(new["version"], first["version"])
        self.assertEqual(new["latest"]["next_action"], note()["next_action"])
        self.assertEqual(new["source_checks"][0]["status"], "external")
        self.assertNotIn("idempotency_key", new["latest"])
        self.assertEqual(memory.recorded_roles(reader), [ROLE])

    def test_projects_roles_and_mock_separated(self):
        self.call("project_checkpoint", note())
        other = Project(self.ctx.root, project="other")
        mock = Project(self.ctx.root, mode="mock_mode")
        for project in (other, mock):
            self.assertFalse(self.resume(project)["found"])
            self.assertEqual(memory.recorded_roles(project), [])
        self.call("project_checkpoint", note(next_action="Chỉ thử"), mock)
        self.assertEqual(self.resume(mock)["latest"]["next_action"], "Chỉ thử")
        for role in ("vn-bim-coordinator", "vn-architect"):
            self.assertFalse(self.resume(role=role)["found"])
            self.call("project_checkpoint", note(role_id=role, next_action=role))
            self.assertEqual(self.resume(role=role)["latest"]["next_action"], role)
        self.assertEqual(len(set(memory.recorded_roles(self.ctx))), 2)
        self.assertEqual(self.resume()["latest"]["next_action"], note()["next_action"])

    def test_retry_replays_original_receipt_without_overwriting_or_duplicating(self):
        first = self.call("project_checkpoint", note())
        self.assertFalse(first["replayed"])
        for n in range(1, 5):
            self.call("project_checkpoint", note(n, decisions=[f"Điều chỉnh {n}"]))
        self.assertEqual(self.call("project_checkpoint", note()), {**first, "replayed": True})
        for changed in [note(completed=[]), note(5, idempotency_key=note()["idempotency_key"])]:
            with self.assertRaisesRegex(ValueError, "IDEMPOTENCY_CONFLICT"):
                memory.run(self.ctx, "project_checkpoint", changed)
        data = self.resume()
        self.assertEqual(data["latest"]["version"], 5)
        self.assertTrue(data["history_truncated"])
        self.assertEqual([item["version"] for item in data["history"]], [4, 3])

    def test_parallel_writers_do_not_lose_updates(self):
        barrier = Barrier(2)

        def submit(label):
            barrier.wait(timeout=10)
            try:
                return memory.run(self.ctx, "project_checkpoint",
                                  note(idempotency_key=label, pending=[label]))["version"]
            except ValueError as exc:
                return str(exc)

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(submit, ("one", "two")), [1, "CHECKPOINT_CONFLICT"])
        self.assertEqual(self.resume()["version"], 1)

    def test_asset_revision_and_withdrawal(self):
        key = self.ctx.put("txt", b"synthetic sample")
        ref = {"source": "asset:" + key, "revision": self.ctx.revision(key)}
        data = note(sources=[ref])
        for source in ({**ref, "revision": "P02"}, {**ref, "source": "asset:missing"}):
            with self.assertRaisesRegex(ValueError, "SOURCE_UNAVAILABLE_OR_STALE"):
                memory.run(self.ctx, "project_checkpoint", note(sources=[source]))
        self.call("project_checkpoint", data)
        self.assertEqual(self.resume()["source_checks"], [{**ref, "status": "current"}])
        with self.ctx.db(lock=True) as con:
            con.execute("UPDATE assets SET withdrawn=1 WHERE id=?", (key,))
        self.assertEqual(self.resume()["source_checks"][0]["status"], "unavailable")
        self.assertTrue(self.call("project_checkpoint", data)["replayed"])
        with self.assertRaisesRegex(ValueError, "SOURCE_UNAVAILABLE_OR_STALE"):
            memory.run(self.ctx, "project_checkpoint", note(1, sources=[ref]))

    def test_closed_schemas_and_rejected_content(self):
        for spec in memory.specs(self.ctx.mode):
            for key in ("inputSchema", "outputSchema"):
                Schema.check_schema(spec[key])
                self.assertFalse(spec[key]["additionalProperties"])
                self.assertCountEqual(spec[key]["required"], spec[key]["properties"])
        for invalid in (note(role_id="../invalid"), note(issuer="anomaly"), note(expected_version=True),
                        note(next_action="  "), note(pending=["x"]*9), note(idempotency_key="a/b"),
                        note(sources=[dict(source="A", revision="1", path="a.ifc")]),
                        note(decisions=["Đọc https://example.invalid"]), note(next_action=r"C:\test.rvt"),
                        note(sources=note()["sources"]*2), note(completed=["📐"*256]*8)):
            with self.subTest(keys=invalid.keys()), self.assertRaises(ValueError):
                memory.run(self.ctx, "project_checkpoint", invalid)
        self.assertFalse(self.resume()["found"])
