"""Run the real Windows C# pipe and Python transport against an in-memory test host.

From the source root on Windows x64, with .NET SDK 8+, .NET 8 Desktop Runtime
and the 4.8 Developer Pack installed, run python native/Smoke/check.py.
Execute requests run only on the synthetic process started by this test.
"""
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from native import package
from servers.native_pipe import exchange, targets
from servers import plans, runtime
from servers.storage import Project


@unittest.skipUnless(os.name == "nt", "Requires Windows named pipes")
class NativePipe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = dict(os.environ, DOTNET_CLI_HOME=str(HERE / ".cli"), DOTNET_CLI_TELEMETRY_OPTOUT="1",
                       DOTNET_NOLOGO="1", DOTNET_ADD_GLOBAL_TOOLS_TO_PATH="0")
        subprocess.run(["dotnet", "build", "Smoke.csproj", "-c", "Release",
                        f"-p:Version={package.VERSION}",
                        "-p:UseSharedCompilation=false", "--warnaserror", "--nologo"],
                       cwd=HERE, env=cls.env, check=True, timeout=120)

    def test_real_smoke_dll_version_resource(self):
        dll = HERE / "bin" / "Release" / "net8.0-windows" / "Smoke.dll"
        self.assertEqual(package.file_version(dll), (*map(int, package.VERSION.split(".")), 0))

    def test_package_checks_built_dll_without_mocking_version(self):
        # Compile the same synthetic host as a library, in a disposable tree.
        # Use the real package reader, including its PE version and freshness checks.
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            project = root / "native/Smoke"
            project.mkdir(parents=True)
            for name in ("Smoke/Program.cs", "Revit/SheetPosition.cs", "Shared/Bridge.cs"):
                target = root / "native" / name
                target.parent.mkdir(exist_ok=True)
                shutil.copyfile(HERE.parent / name, target)
            csproj = project / "ConstructionSkills.Smoke.csproj"
            shutil.copyfile(HERE / "Smoke.csproj", csproj)
            dll = project / "bin/Release/net48/ConstructionSkills.Smoke.dll"
            with patch.object(package, "ROOT", root):
                for version in ("0.3.1", package.VERSION):
                    subprocess.run(["dotnet", "build", csproj.name, "-c", "Release", "-f", "net48",
                                    "-p:OutputType=Library", f"-p:Version={version}",
                                    "-p:UseSharedCompilation=false", "--warnaserror", "--nologo"],
                                   cwd=project, env=self.env, check=True, timeout=120)
                    if version != package.VERSION:
                        with self.assertRaisesRegex(ValueError, "Wrong DLL version"):
                            package.read(dll.relative_to(root))
                self.assertEqual(package.read(dll.relative_to(root)), dll.read_bytes())
                os.utime(dll, (1_600_000_000, 1_600_000_000))
                with self.assertRaisesRegex(ValueError, "Stale Release DLL"):
                    package.read(dll.relative_to(root))

    def test_net48(self):
        self.run_host("net48")

    def test_net8(self):
        self.run_host("net8.0-windows")

    def test_capacity_and_expiry(self):
        for target in ("net48", "net8.0-windows"):
            with self.subTest(target=target):
                self.run_host(target, "--capacity")

    def test_64_distinct_stale_permits(self):
        for target in ("net48", "net8.0-windows"):
            with self.subTest(target=target):
                self.run_host(target, "--stale")

    def test_old_status_rejected_on_both_runtimes(self):
        for target in ("net48", "net8.0-windows"):
            with self.subTest(target=target):
                self.run_host(target, "--legacy")

    def test_busy_queue_preserves_host_reason(self):
        self.run_host("net48", "--busy")
        self.run_host("net48", "--cad-busy")
        self.run_host("net8.0-windows", "--cad-busy")

    def run_host(self, target, mode=None):
        exe = HERE / "bin" / "Release" / target / "Smoke.exe"
        args = [str(exe), mode] if mode else [str(exe)]
        with subprocess.Popen(args, cwd=HERE, stdin=subprocess.PIPE) as app:
            host = "revit" if mode == "--busy" else "autocad"
            pin = f"{host}:{app.pid}"
            try:
                deadline = time.monotonic() + 10
                while pin not in targets():
                    self.assertIsNone(app.poll(), "Test server failed to start")
                    self.assertLess(time.monotonic(), deadline, "Named pipe not discoverable")
                    time.sleep(.05)
                if mode in ("--capacity", "--stale"):
                    self.capacity(app, pin, mode)
                elif mode:
                    with TemporaryDirectory() as folder:
                        ctx = Project(folder, native=[pin], mode="plan_and_approve")
                        if mode == "--legacy":
                            self.cached_legacy_pin(app, ctx)
                        error = {"--busy": "REVIT_BUSY", "--cad-busy": "AUTOCAD_BUSY",
                                 "--legacy": "ADDIN_OUTDATED"}[mode]
                        with self.assertRaisesRegex(ValueError, f"^{error}$"):
                            runtime.run(ctx, "native_status", {"host": host})
                else:
                    self.exercise(app.pid)
                    self.receipts(app, pin)
            finally:
                try:
                    app.communicate(timeout=5)
                except subprocess.TimeoutExpired:
                    app.kill()
                    app.wait()
                    self.fail("Test server did not stop after closing stdin")
            self.assertEqual(app.returncode, 0)
            self.assertNotIn(pin, targets())

    def capacity(self, app, pin, mode):
        identity = {"session": "", "revision": ""}

        def call(stage, preview=None, request_id=None, lifetime=18, revision=None):
            self.assertIsNone(app.poll())
            args = {}
            if stage in ("preview", "execute"):
                layer = preview if stage == "preview" else preview["rows"][0]["layer"]
                args = dict(layer=layer, x1=0, y1=0, x2=100, y2=0)
            req = dict(version=2, host="autocad", stage=stage, **identity, id=request_id or secrets.token_hex(16),
                       action="" if stage == "status" else "line", args=args, expires=int(time.time()) + lifetime,
                       permit=preview["permit"] if stage == "execute" else "")
            if revision is not None:
                req["revision"] = revision
            reply = exchange("autocad", app.pid, req)
            self.assertEqual(reply["id"], req["id"])
            return reply

        status = call("status")
        identity.update(session=status["session"], revision=status["revision"])
        if mode == "--stale":
            batch = [call("preview", "SMOKE_QUICK") for _ in range(64)]
            app.stdin.write(b"change\n")
            app.stdin.flush()
            deadline = time.monotonic() + 5
            while call("status")["revision"] == status["revision"]:
                self.assertLess(time.monotonic(), deadline)
        else:
            # Time out in the queue, at the two post-claim checks, or before dispatch.
            batch = [call("preview", "SMOKE_QUEUED") for _ in range(61)]
            batch.extend(call("preview", layer) for layer in ("SMOKE_CLAIM", "SMOKE_PERMIT"))
            short = call("preview", "SMOKE_SHORT")
            self.assertEqual(call("preview", "SMOKE_QUICK")["error"], "PREVIEW_LIMIT")
            time.sleep(max(0, short["preview_expires"] - time.time() + .05))
            batch.append(call("preview", "SMOKE_QUICK"))
            expired = call("execute", short)
            self.assertEqual(expired["error"], "PREVIEW_EXPIRED")
            self.assertIs(expired["not_executed"], True)
            missing = call("receipt", request_id=expired["id"])
            self.assertEqual(missing["error"], "RECEIPT_NOT_FOUND")
            self.assertIs(missing["not_executed"], False)

        self.assertEqual(len({item["permit"] for item in batch}), 64)
        refused = []
        for i, preview in enumerate(batch):
            code = "STALE_DOCUMENT" if mode == "--stale" else "REQUEST_EXPIRED"
            if preview["rows"][0]["layer"] == "SMOKE_PERMIT":
                code = "PREVIEW_EXPIRED"
            late = mode == "--capacity" and i == 63
            refusal = call("execute", preview, lifetime=-1 if late else 18)
            self.assertEqual(refusal["error"], code)
            self.assertIs(refusal["not_executed"], True)
            refused.append(refusal)
        self.assertEqual(call("execute", batch[-1])["error"], "PREVIEW_EXPIRED")
        identity["revision"] = call("status")["revision"]

        # With exactly 64 refusals, all 64 previews and execution slots remain
        # available. Start with an approved Hub plan on the current revision.
        with TemporaryDirectory() as folder:
            ctx = Project(folder, native=[pin], mode="plan_and_approve")
            current = runtime.run(ctx, "native_status", {"host": "autocad"})
            target = {k: current[k] for k in ("document_id", "revision")}
            change = dict(action="line", layer="SMOKE_QUICK", x1=0, y1=0, x2=100, y2=0)
            prop = runtime.run(ctx, "native_propose", dict(**target, change=change))
            plan = runtime.run(ctx, "plan_actions", dict(target_id=target["document_id"], revision=target["revision"],
                               proposal_ids=[prop["proposal_id"]]))
            command = {k: plan[k] for k in ("plan_id", "plan_hash")}
            plans.approve(ctx, command["plan_id"], command["plan_hash"])
            quick = [call("preview", "SMOKE_QUICK") for _ in range(62)]
            failure = call("preview", "SMOKE_FAILURE")
            self.assertEqual(call("preview", "SMOKE_QUICK")["error"], "PREVIEW_LIMIT")
            result = runtime.run(ctx, "execute_plan", dict(**command, idempotency_key="current"))
            self.assertEqual(result["state"], "committed")
            first_id = ctx.get("receipt", result["receipt_id"])["request_id"]
        committed = call("receipt", request_id=first_id)
        self.assertEqual(committed["rows"], [{"simulated": True, "call": 1}])
        declined = call("execute", call("preview", "SMOKE_DECLINE"))
        self.assertEqual(declined["error"], "OPERATOR_DECLINED")
        for index, preview in enumerate(quick, start=2):
            self.assertEqual(call("execute", preview)["rows"], [{"simulated": True, "call": index}])
        failed = call("execute", failure)
        self.assertEqual(failed["error"], "HOST_OPERATION_FAILED")
        self.assertIs(failed["not_executed"], False)

        # Keep every earlier outcome. Full history must refuse even a valid
        # request and retain proof of that refusal in its own bounded space.
        busy = call("execute", call("preview", "SMOKE_QUICK"))
        self.assertEqual(busy["error"], "HOST_BUSY")
        self.assertIs(busy["not_executed"], True)
        batch = [call("preview", "SMOKE_QUICK") for _ in range(62)]
        for preview in batch:
            last = call("execute", preview)
            self.assertEqual(last["error"], "HOST_BUSY")
        self.assertEqual(call("preview", "SMOKE_LATE")["error"], "PREVIEW_LIMIT")
        for original in (committed, declined, failed, busy, last):
            self.assertEqual(call("receipt", request_id=original["id"]), original)
        for original in (refused[0], *refused[-3:]):
            self.assertEqual(call("receipt", request_id=original["id"], revision=status["revision"]), original)

    def cached_legacy_pin(self, app, ctx):
        self.assertIsNone(app.poll())
        # Get the old document ID as a v1 client would, before starting
        # a new Hub that has not negotiated any session with this host.
        old = exchange("autocad", app.pid, dict(version=1, host="autocad", stage="status",
                       id=secrets.token_hex(16), session="", revision="", action="", args={},
                       permit="", expires=int(time.time()) + 18))
        self.assertNotIn("protocol_version", old)
        pin = dict(document_id=f"autocad_{app.pid}_{old['session']}", revision=old["revision"])
        with self.assertRaisesRegex(ValueError, "^ADDIN_OUTDATED$"):
            runtime.run(ctx, "cad_read", dict(**pin, query=dict(action="drawing")))
        with self.assertRaisesRegex(ValueError, "^ADDIN_OUTDATED$"):
            runtime.run(ctx, "native_propose", dict(**pin, change=dict(action="line", layer="SMOKE",
                                                                     x1=0, y1=0, x2=100, y2=0)))

    def exercise(self, pid):
        identity = {"session": "", "revision": ""}

        def call(stage, action, args, **overrides):
            self.assertIn(stage, ("status", "query", "preview"))
            req = dict(version=2, id=secrets.token_hex(16), host="autocad", stage=stage, action=action,
                       args=args, permit="", expires=int(time.time()) + 18, **identity)
            req.update(overrides)
            reply = exchange("autocad", pid, req)
            self.assertEqual(reply["id"], req["id"])
            self.assertEqual(reply["protocol_version"], 2)
            if reply["ok"]:
                self.assertEqual((reply["host"], reply["pid"]), ("autocad", pid))
                if identity["session"]:
                    self.assertEqual(identity["session"], reply["session"])
                    self.assertEqual(identity["revision"], reply["revision"])
            return reply

        status = call("status", "", {})
        self.assertTrue(status["ok"])
        self.assertRegex(status["session"], r"^[a-f0-9]{32}$")
        self.assertRegex(status["revision"], r"^[a-f0-9]{64}$")
        identity.update(session=status["session"], revision=status["revision"])
        # Simulate a request pinned before this process reconnected. Only a
        # rejected initial dispatch can attest non-execution in the new session.
        old_session = secrets.token_hex(16)
        for stage in ("execute", "receipt"):
            rejected = exchange("autocad", pid, dict(
                version=2, id=secrets.token_hex(16), host="autocad", stage=stage, action="line",
                session=old_session, revision=identity["revision"], args={}, permit="", expires=int(time.time()) + 18))
            self.assertEqual(rejected["error"], "SESSION_CHANGED")
            self.assertIs(rejected["not_executed"], stage == "execute")
            self.assertEqual(rejected["session"], identity["session"])
            if stage == "execute":
                self.assertEqual(rejected["requested_session"], old_session)
        self.assertEqual(call("query", "drawing", {}, version=1)["error"], "UNSUPPORTED_PROTOCOL")
        for field in identity:
            error = call("query", "drawing", {}, **{field: "out-of-date"})
            self.assertEqual(error["error"], "STALE_DOCUMENT")
        self.assertEqual(call("query", "drawing", {"extra": 0})["error"], "BAD_ARGUMENTS")
        self.assertEqual(call("query", "line", {})["error"], "BAD_ARGUMENTS")
        self.assertEqual(call("query", "drawing", {})["rows"][0]["name"], "Bản vẽ thử.dwg")
        args = dict(layer="Tầng 1", x1=1.5, y1=-1, x2=4, y2=0)
        for bad in (dict(layer="C\n1"), dict(x2="4"), dict(x1=True), dict(command="ignored")):
            self.assertEqual(call("preview", "line", {**args, **bad})["error"], "BAD_ARGUMENTS")
        preview = call("preview", "line", args)
        self.assertRegex(preview["permit"], r"^[a-f0-9]{32}$")
        self.assertEqual(preview["rows"], [{"layer": "Tầng 1", "dx": 2.5, "dy": 1}])
        with self.assertRaisesRegex(ValueError, "FRAME_LIMIT"):
            call("query", "drawing", {"extra": "x" * 16384})
        self.assertEqual(call("status", "", {})["rows"], [])

    def invalid_permits(self, app, identity):
        # Only target our own synthetic process. No approved change has been
        # dispatched yet. Invalid requests must not displace that change.
        for _ in range(64):
            self.assertIsNone(app.poll())
            req = dict(version=2, host="autocad", id=secrets.token_hex(16), stage="execute", action="line",
                       session=identity["document_id"].rsplit("_", 1)[1], revision=identity["revision"],
                       args=dict(layer="SMOKE_LATE", x1=0, y1=0, x2=100, y2=0),
                       permit=secrets.token_hex(16), expires=int(time.time()) + 18)
            refused = exchange("autocad", app.pid, req)
            self.assertEqual(refused["error"], "PREVIEW_EXPIRED")
            self.assertIs(refused["not_executed"], True)
        lookup = dict(req, stage="receipt", args={}, permit="")
        self.assertEqual(exchange("autocad", app.pid, lookup)["error"], "RECEIPT_NOT_FOUND")

    def receipts(self, app, pin):
        with TemporaryDirectory() as root:
            ctx = Project(root, mode="plan_and_approve", native=[pin])
            status = runtime.run(ctx, "native_status", {"host": "autocad"})
            identity = {k: status[k] for k in ("document_id", "revision")}

            def approved(layer, key=None):
                self.assertIsNone(app.poll())
                change = dict(action="line", layer=layer, x1=0, y1=0, x2=100, y2=0)
                prop = runtime.run(ctx, "native_propose", dict(**identity, change=change))
                plan = runtime.run(ctx, "plan_actions", dict(target_id=identity["document_id"],
                                   revision=identity["revision"], proposal_ids=[prop["proposal_id"]]))
                command = {k: plan[k] for k in ("plan_id", "plan_hash")}
                plans.approve(ctx, command["plan_id"], command["plan_hash"])
                return dict(**command, idempotency_key=key or layer)

            def simulate(layer):
                command = approved(layer)
                if layer == "SMOKE_LATE":
                    self.invalid_permits(app, identity)
                return runtime.run(ctx, "execute_plan", command)

            self.assertEqual(simulate("SMOKE_DECLINE")["state"], "not_executed")
            # Advance only the post-claim clock read. Removing that guard must execute
            # the synthetic handler and make this assertion fail.
            for layer, reason in (("SMOKE_CLAIM", "REQUEST_EXPIRED"), ("SMOKE_PERMIT", "PREVIEW_EXPIRED")):
                refused = simulate(layer)
                self.assertEqual(refused["state"], "not_executed")
                self.assertIn(reason, ctx.rows(refused["report_id"])[0]["detail"])
            # Shorten only the confirmation window for this synthetic request.
            # The real pipe, host clock, permit and receipt checks remain active.
            with patch("servers.native_pipe.CONFIRM_SECONDS", 3):
                expired = simulate("SMOKE_EXPIRED")
            self.assertEqual(expired["state"], "not_executed")
            self.assertIn("REQUEST_EXPIRED", ctx.rows(expired["report_id"])[0]["detail"])
            with self.assertRaisesRegex(ValueError, "HOST_BUSY"):
                runtime.run(ctx, "native_status", {"host": "autocad"})
            app.stdin.write(b"late-yes\n")
            app.stdin.flush()
            deadline = time.monotonic() + 5
            while True:
                try:
                    counters = runtime.run(ctx, "cad_read", dict(**identity, query={"action": "layers", "limit": 1}))
                    break
                except ValueError as error:
                    if str(error) != "HOST_BUSY" or time.monotonic() >= deadline:
                        raise
                    time.sleep(.05)
            self.assertEqual(json.loads(ctx.rows(counters["report_id"])[0]["detail"]),
                             {"late_yes": 1, "executions": 0})
            # A read from the host must retain the terminal refusal after the late Yes.
            record = ctx.get("receipt", expired["receipt_id"])
            def prior_refusal():
                return exchange("autocad", app.pid, dict(
                    version=2, id=record["request_id"], host="autocad", stage="receipt", action="line",
                    session=identity["document_id"].rsplit("_", 1)[1], revision=identity["revision"],
                    args={}, permit="", expires=int(time.time()) + 18))

            receipt = prior_refusal()
            self.assertEqual(receipt["id"], record["request_id"])
            self.assertEqual(receipt["error"], "REQUEST_EXPIRED")
            self.assertIs(receipt["not_executed"], True)
            first = simulate("SMOKE_LATE")
            self.assertEqual(first["state"], "committed")
            self.assertEqual(prior_refusal(), receipt)
            self.assertEqual(json.loads(ctx.rows(first["report_id"])[0]["detail"]), {"simulated": True, "call": 1})
            while_busy = approved("SMOKE_LATE", "busy")
            pending = simulate("SMOKE_WAIT")
            self.assertEqual(pending["state"], "reconciliation_required")
            self.assertIn("HOST_TIMEOUT", ctx.rows(pending["report_id"])[0]["detail"])
            # Send another request while the first UI callback is still active.
            with self.assertRaisesRegex(ValueError, "HOST_BUSY"):
                runtime.run(ctx, "native_status", {"host": "autocad"})
            read = Project(root, native=[pin])
            args = dict(receipt_id=pending["receipt_id"])
            self.assertEqual(runtime.run(read, "native_receipt", args), dict(pending, reason="RECEIPT_PENDING"))
            rejected = self.lost_busy_reply(app, ctx, read, while_busy)
            app.stdin.write(b"release\n")
            app.stdin.flush()
            deadline = time.monotonic() + 5
            while True:
                result = runtime.run(read, "native_receipt", args)
                if result["state"] == "committed":
                    break
                self.assertLess(time.monotonic(), deadline, result)
                time.sleep(.1)
            self.assertEqual(json.loads(ctx.rows(result["report_id"])[0]["detail"]), {"simulated": True, "call": 2})
            self.assertIsNone(result["reason"])
            self.assertEqual(runtime.run(ctx, "native_receipt", args), result)
            self.no_replay(app, rejected)
            self.stale_permit(app, ctx, identity, result)

    def lost_busy_reply(self, app, ctx, read, command):
        dispatched = []

        def lose_refusal(host, pid, request):
            self.assertIsNone(app.poll())
            self.assertEqual((host, pid, request["stage"]), ("autocad", app.pid, "execute"))
            dispatched.append(request)
            response = exchange(host, pid, request)
            self.assertEqual(response["error"], "HOST_BUSY")
            self.assertIs(response["not_executed"], True)
            raise ValueError("SHORT_READ")

        with patch("servers.native_pipe.exchange", side_effect=lose_refusal):
            pending = runtime.run(ctx, "execute_plan", command)
        self.assertEqual(pending["state"], "reconciliation_required")
        rejected = runtime.run(read, "native_receipt", dict(receipt_id=pending["receipt_id"]))
        self.assertEqual(rejected["state"], "not_executed")
        self.assertIn("HOST_BUSY", ctx.rows(rejected["report_id"])[0]["detail"])
        self.assertEqual(dict(runtime.run(ctx, "execute_plan", command), reason=None), rejected)
        request, = dispatched
        return request

    def no_replay(self, app, request):
        self.assertIsNone(app.poll())
        same = dict(request, expires=int(time.time()) + 18)
        duplicate = exchange("autocad", app.pid, same)
        self.assertEqual(duplicate["error"], "DUPLICATE_REQUEST")
        self.assertIs(duplicate["not_executed"], False)
        changed = dict(same, id=secrets.token_hex(16))
        self.assertEqual(exchange("autocad", app.pid, changed)["error"], "PREVIEW_EXPIRED")

    def stale_permit(self, app, ctx, identity, committed):
        self.assertIsNone(app.poll())
        pin = {"session": identity["document_id"].rsplit("_", 1)[1], "revision": identity["revision"]}
        args = dict(layer="SMOKE_LATE", x1=0, y1=0, x2=100, y2=0)
        request = dict(**pin, version=2, id=secrets.token_hex(16), host="autocad", stage="preview",
                       action="line", args=args, permit="", expires=int(time.time()) + 18)
        preview = exchange("autocad", app.pid, request)
        old = dict(request, stage="execute", permit=preview["permit"], id=secrets.token_hex(16))
        app.stdin.write(b"change\n")
        app.stdin.flush()
        deadline = time.monotonic() + 5
        while True:
            current = runtime.run(ctx, "native_status", {"host": "autocad"})
            if current["revision"] != pin["revision"]:
                break
            self.assertLess(time.monotonic(), deadline)
        self.assertEqual(current["document_id"], identity["document_id"])
        fresh = {key: current[key] for key in identity}
        prop = runtime.run(ctx, "native_propose", dict(**fresh, change=dict(action="line", **args)))
        plan = runtime.run(ctx, "plan_actions", dict(target_id=fresh["document_id"], revision=fresh["revision"],
                           proposal_ids=[prop["proposal_id"]]))
        command = {k: plan[k] for k in ("plan_id", "plan_hash")}
        plans.approve(ctx, command["plan_id"], command["plan_hash"])
        old["expires"] = int(time.time()) + 18
        stale = exchange("autocad", app.pid, old)
        self.assertEqual(stale["error"], "STALE_DOCUMENT")
        self.assertIs(stale["not_executed"], True)
        self.no_replay(app, old)
        for _ in range(64):
            self.assertIsNone(app.poll())
            retry = dict(old, id=secrets.token_hex(16), expires=int(time.time()) + 18)
            self.assertEqual(exchange("autocad", app.pid, retry)["error"], "PREVIEW_EXPIRED")
        lookup = dict(old, stage="receipt", permit="", args={}, expires=int(time.time()) + 18)
        self.assertEqual(exchange("autocad", app.pid, lookup), stale)
        self.assertEqual(exchange("autocad", app.pid, dict(lookup, action="layer"))["error"], "RECEIPT_NOT_FOUND")
        fired = runtime.run(ctx, "execute_plan", dict(**command, idempotency_key="fresh"))
        self.assertEqual(fired["state"], "committed")
        self.assertEqual(json.loads(ctx.rows(fired["report_id"])[0]["detail"])["call"], 3)
        # Even an earlier commit, made at the old revision, must remain retrievable.
        prior = ctx.get("receipt", committed["receipt_id"])
        retained = exchange("autocad", app.pid, dict(lookup, id=prior["request_id"], expires=int(time.time()) + 18))
        self.assertEqual(retained["rows"], [{"simulated": True, "call": 2}])


if __name__ == "__main__":
    unittest.main(verbosity=2)
