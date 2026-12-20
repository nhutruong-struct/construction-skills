"""Queue, capability and operator-review boundaries in an isolated local project."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from importlib.util import find_spec
import unittest

from servers import jobs, plans, runtime
from servers.catalog import ROOT
from servers.hub import Hub, MAX_FRAME, TASKS, _dispatch_stream, _frames, metadata
from servers.storage import Project, encode


class Controls(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(prefix=".test-")
        self.addCleanup(directory.cleanup)
        self.ctx = Project(directory.name, mode="plan_and_approve")

    def test_dispatch_cancels_queued_work_and_keeps_inflight_receipt(self):
        started, release = Event(), Event()
        calls = []

        class Blocking:
            def handle(self, request):
                calls.append(request["id"])
                started.set()
                release.wait(5)
                return {"id": request["id"], "result": "receipt"}

        def frames():
            yield {"id": 1}
            self.assertTrue(started.wait(3))
            yield {"id": 1}
            yield {"id": 2}
            for key in (1, 2):
                yield {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": key}}
            release.set()

        output = BytesIO()
        _dispatch_stream(Blocking(), frames(), output)
        duplicate, receipt = map(json.loads, output.getvalue().splitlines())
        self.assertEqual(duplicate["error"]["code"], -32600)
        self.assertEqual(receipt, {"id": 1, "result": "receipt"})
        self.assertEqual(calls, [1])
        raw = BytesIO(b"x" * (MAX_FRAME + 1) + b'\n{"id":2}\n')
        self.assertEqual(list(_frames(raw)), [None, {"id": 2}])

    @unittest.skipUnless(find_spec("ifcopenshell"), "Requires ifcopenshell")
    def test_heavy_tools_need_tasks_or_explicit_submission(self):
        hub = Hub(self.ctx)
        self.ctx.put("ifc", (ROOT / "examples/openbim/walls.ifc").read_bytes(), "walls")
        args = {"model_id": "walls"}
        request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                   "params": {"name": "ifc_index", "arguments": args, "_meta": metadata()}}
        error = hub.handle(request)["error"]
        self.assertEqual(error["code"], -32021)
        self.assertIn(TASKS, error["data"]["requiredCapabilities"]["extensions"])
        request["params"]["name"] = "submit_ifc_index"
        key = hub.handle(request)["result"]["structuredContent"]["job_id"]
        self.assertEqual(jobs.get(self.ctx, key)["status"], "queued")
        self.assertEqual(runtime.run(self.ctx, "ifc_index", args)["schema"], "IFC4")

    @unittest.skipUnless(find_spec("ifcopenshell"), "Requires ifcopenshell")
    def test_job_quota_and_stale_leases_by_mode(self):
        read = Project(self.ctx.root, mode="read_only")
        queue = [jobs.submit(self.ctx, "ifc_index", {"model_id": "demo"}) for _ in range(16)]
        with self.assertRaisesRegex(ValueError, "QUEUE_FULL"):
            jobs.submit(self.ctx, "ifc_index", {"model_id": "demo"})
        with self.ctx.db() as con:
            con.execute("UPDATE jobs SET status='running', updated=0, attempts=2 WHERE id=?", (queue[0],))
        job = jobs.submit(read, "ifc_index", {"model_id": "demo"})
        self.assertEqual(jobs._claim(read)[0], job)
        self.assertEqual(jobs.get(self.ctx, queue[0])["status"], "running")
        with self.assertRaises(ValueError):
            jobs.cancel(self.ctx, job)

    @unittest.skipUnless(find_spec("ezdxf"), "Requires ezdxf")
    def test_review_binds_tool_and_report_to_the_plan(self):
        fixtures = ROOT / "examples/dxf"
        self.ctx.put("dxf", (fixtures / "plan.dxf").read_bytes(), "plan")
        self.ctx.put("json", (fixtures / "layers.json").read_bytes(), "layers")
        result = runtime.run(self.ctx, "cad_propose_layers", {
            "drawing_id": "plan", "layer_table_id": "layers", "revision": self.ctx.revision("plan")})
        plan = plans.plan_actions(self.ctx, "output", "absent", [result["proposal_id"]])
        info = plans.inspect_plan(self.ctx, plan["plan_id"])
        binding = info["scope"]["review"]
        self.assertEqual(binding["tool"], "cad_propose_layers")
        self.assertEqual(binding["report_id"], result["report_id"])
        self.assertEqual(info["preview"], self.ctx.rows(result["report_id"]))
        self.assertEqual(binding["sha256"], sha256(encode(info["preview"])).hexdigest())
        self.assertFalse(info["preview_truncated"])
        self.assertEqual(plan["plan_hash"], sha256(encode(info["scope"])).hexdigest())
        with self.ctx.db() as con:
            con.execute("UPDATE evidence SET row_json='{}' WHERE report=?", (result["report_id"],))
        with self.assertRaisesRegex(ValueError, "REVIEW_CHANGED"):
            plans.approve(self.ctx, plan["plan_id"], plan["plan_hash"])

    def test_direct_proposal_retains_approval_and_idempotency(self):
        proposal = self.ctx.propose("dxf", b"synthetic")
        plan = plans.plan_actions(self.ctx, "new", "absent", [proposal])
        info = plans.inspect_plan(self.ctx, plan["plan_id"])
        self.assertEqual(info["scope"]["review"]["tool"], "direct")
        self.assertNotIn("synthetic", json.dumps(info))
        args = self.ctx, plan["plan_id"], plan["plan_hash"]
        with self.assertRaisesRegex(ValueError, "HUMAN_APPROVAL_REQUIRED"):
            plans.execute_plan(*args, "once")
        plans.approve(*args)
        receipt = plans.execute_plan(*args, "once")
        self.assertEqual(plans.execute_plan(*args, "once"), receipt)
        self.assertEqual(self.ctx.read("new"), b"synthetic")


if __name__ == "__main__":
    unittest.main()
