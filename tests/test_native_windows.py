"""Windows integration: real Hub stdio to the shared C# bridge on a test-only process.

First run python native/Smoke/check.py to build both in-memory fixtures.
These tests never select an installed Autodesk application or invoke execute.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from queue import Queue
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time
import unittest

from servers.native_pipe import targets


ROOT = Path(__file__).resolve().parents[1]
SMOKE = ROOT / "native/Smoke/bin/Release"
META = {
    "io.modelcontextprotocol/protocolVersion": "2026-07-28",
    "io.modelcontextprotocol/clientCapabilities": {},
    "io.modelcontextprotocol/clientInfo": {"name": "pipe-integration", "version": "0.4.0"},
}


@contextmanager
def process(args, stdout=None):
    app = subprocess.Popen(args, cwd=ROOT, stdin=subprocess.PIPE, stdout=stdout)
    try:
        yield app
    finally:
        app.stdin.close()
        try:
            app.wait(timeout=10)
        except subprocess.TimeoutExpired:
            app.kill()
            app.wait()
            raise
        finally:
            if app.stdout is not None:
                app.stdout.close()
        if app.returncode:
            raise subprocess.CalledProcessError(app.returncode, args)


@unittest.skipUnless(os.name == "nt", "Requires Windows named pipes")
class WindowsNativeHub(unittest.TestCase):
    def test_net48_stdio(self):
        self.exercise("net48")

    def test_net8_stdio(self):
        self.exercise("net8.0-windows")

    def exercise(self, runtime):
        fixture = SMOKE / runtime / "Smoke.exe"
        if not fixture.is_file():
            self.skipTest("Build the test fixture via python native/Smoke/check.py")
        with process([str(fixture)]) as app, TemporaryDirectory(prefix=".test-") as db:
            pin = f"autocad:{app.pid}"
            deadline = time.monotonic() + 10
            while pin not in targets():
                self.assertIsNone(app.poll(), "Test fixture exited during startup")
                self.assertLess(time.monotonic(), deadline, "Test pipe unavailable")
                time.sleep(.05)
            for mode in ("read_only", "plan_and_approve"):
                command = [sys.executable, "-B", "-m", "servers.hub", "--native", pin, "--mode", mode,
                           "--project", "smoke", "--root", db]
                with process(command, stdout=subprocess.PIPE) as hub:
                    self.check_hub(hub, app.pid, mode)

    def check_hub(self, hub, pid, mode):
        replies = Queue()
        seq = 0

        def reader():
            for line in hub.stdout:
                replies.put(line)
            replies.put(None)

        Thread(target=reader, daemon=True).start()

        def request(method, **params):
            nonlocal seq
            seq += 1
            frame = dict(jsonrpc="2.0", id=seq, method=method, params=dict(_meta=META, **params))
            hub.stdin.write(json.dumps(frame, ensure_ascii=False).encode("utf-8") + b"\n")
            hub.stdin.flush()
            line = replies.get(timeout=35)
            self.assertIsNotNone(line, "Hub disconnected")
            reply = json.loads(line)
            self.assertEqual(reply["id"], seq)
            self.assertNotIn("error", reply)
            if method == "tools/call":
                self.assertNotIn("permit", line.decode("utf-8"))
            return reply["result"]

        def call(name, **args):
            response = request("tools/call", name=name, arguments=args)
            self.assertFalse(response["isError"], response)
            return response["structuredContent"]

        def report(item):
            rows = call("read_report", report_id=item["report_id"], cursor=None, limit=20)
            self.assertIsNone(rows["next_cursor"])
            return [json.loads(row["detail"]) for row in rows["rows"]]

        names = set()
        params = {}
        for _ in range(20):
            page = request("tools/list", **params)
            names.update(t["name"] for t in page["tools"])
            if not page.get("nextCursor"):
                break
            params = {"cursor": page["nextCursor"]}
        self.assertTrue({"cad_read", "native_status", "native_receipt"} <= names)
        self.assertFalse({"revit_read", "navis_read"} & names)
        self.assertEqual("native_propose" in names, mode == "plan_and_approve")
        status = call("native_status", host="autocad")
        self.assertEqual(status["pid"], pid)
        self.assertEqual(status["protocol_version"], 2)
        self.assertRegex(status["document_id"], rf"^autocad_{pid}_[0-9a-f]{{32}}$")
        pin = {k: status[k] for k in ("document_id", "revision")}
        drawing = call("cad_read", **pin, query={"action": "drawing"})
        self.assertEqual(drawing["count"], 1)
        self.assertEqual(report(drawing), [{"name": "Bản vẽ thử.dwg", "units": "Millimeters"}])
        stale = request("tools/call", name="cad_read",
                        arguments={**pin, "revision": "0" * 64, "query": {"action": "drawing"}})
        self.assertTrue(stale["isError"])
        self.assertEqual(stale["content"][0]["text"], "STALE_DOCUMENT")
        if mode == "plan_and_approve":
            line = dict(action="line", layer="Tầng 1", x1=1.5, y1=-1, x2=4, y2=0)
            preview = call("native_propose", **pin, change=line)
            scope, evidence = report(preview)
            self.assertEqual(scope["document_id"], pin["document_id"])
            self.assertEqual(scope["revision"], pin["revision"])
            self.assertEqual(evidence, {"layer": "Tầng 1", "dx": 2.5, "dy": 1})
            plan = call("plan_actions", target_id=pin["document_id"], revision=pin["revision"],
                        proposal_ids=[preview["proposal_id"]])
            self.assertRegex(plan["plan_hash"], "^[a-f0-9]{64}$")
            self.assertFalse(plan["reversible"])
