"""Black-box MCP tests. The client uses only JSON lines over the child process's stdio."""
from hashlib import sha256
import json
from pathlib import Path
from queue import Empty, Queue
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time
import unittest
from importlib.util import find_spec

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]
VERSION = "2026-07-28"
NS = "io.modelcontextprotocol/"
TASKS, SKILLS = NS + "tasks", NS + "skills"
INFO = {"name": "test-python-stdio", "version": "0.1.0"}
IDS = {"model_id": "walls", "ids_id": "w01"}
MESSAGES = {
    "server/discover": ("core", "Discover"),
    "tools/list": ("core", "ListTools"),
    "tools/call": ("core", "CallTool"),
    "prompts/get": ("core", "GetPrompt"),
    "prompts/list": ("core", "ListPrompts"),
    "skills/list": ("skills", "ListSkills"),
    "skills/get": ("skills", "GetSkill"),
    "resources/read": ("core", "ReadResource"),
    "tasks/get": ("tasks", "GetTask"),
}


class HubStdio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Protocol validation is offline and uses only digest-verified upstream copies.
        cls.schemas = {}
        lock = json.loads((ROOT / "schemas/protocol.lock.json").read_bytes())
        for key, entry in lock.items():
            path = ROOT / ".venv" / f"mcp-{key}.json"
            if path.is_file():
                raw = path.read_bytes()
                if sha256(raw).hexdigest() != entry["sha256"]:
                    raise AssertionError(f"Unexpected schema digest for {key}")
                cls.schemas[key] = json.loads(raw)

    def schema(self, section, typename, item):
        if section in self.schemas:
            schema = {**self.schemas[section], "$ref": "#/$defs/" + typename}
            Draft202012Validator(schema).validate(item)

    def start(self, *, legacy=False, files=False, root=None, mode="read_only", project="clienttest"):
        if root is None:
            directory = TemporaryDirectory(prefix=".test-")
            self.addCleanup(directory.cleanup)
            root = directory.name
        self.legacy, self.sequence = legacy, 0
        options = ["--root", root, "--project", project, "--mode", mode]
        if files:
            for key, filename in (("walls", "walls.ifc"), ("w01", "walls.ids")):
                subprocess.run([sys.executable, "-m", "servers.local", *options, "add", key,
                                "examples/openbim/" + filename], cwd=ROOT, check=True,
                               stdout=subprocess.DEVNULL, timeout=30)
        args = [sys.executable, "-m", "servers.hub", *options]
        if legacy:
            args.append("--legacy")
        self.proc = subprocess.Popen(args, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     encoding="utf-8", errors="strict", bufsize=1)
        self.lines = Queue()

        def read_stdout():
            try:
                for line in self.proc.stdout:
                    self.lines.put(line)
            finally:
                self.lines.put(None)

        self.reader = Thread(target=read_stdout, daemon=True)
        self.reader.start()
        self.addCleanup(self.stop, self.proc, self.reader)

    def stop(self, proc, reader):
        if proc.stdout.closed:
            return
        try:
            proc.stdin.close()
            self.assertEqual(proc.wait(timeout=10), 0)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            reader.join(timeout=3)
            proc.stdout.close()

    def send(self, message):
        self.proc.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()

    def request(self, method, params=None, *, extensions=(), version=VERSION, error=None):
        self.sequence += 1
        params = dict(params or {})
        if not self.legacy and version:
            params["_meta"] = {
                NS + "protocolVersion": version,
                NS + "clientInfo": INFO,
                NS + "clientCapabilities": {"extensions": {k: {} for k in extensions}},
            }
        message = {"jsonrpc": "2.0", "id": self.sequence, "method": method, "params": params}
        if not self.legacy and version and method in MESSAGES:
            section, typename = MESSAGES[method]
            self.schema(section, typename + "Request", message)
        self.send(message)
        try:
            line = self.lines.get(timeout=20)
        except Empty:
            self.fail("Timeout waiting for " + method)
        self.assertIsNotNone(line, "Hub closed stdout before responding to " + method)
        reply = json.loads(line)
        self.assertEqual((reply["jsonrpc"], reply["id"]), ("2.0", self.sequence))
        if error is not None:
            self.assertEqual(reply.get("error", {}).get("code"), error, reply)
            self.assertNotIn("result", reply)
            if not self.legacy:
                specific = {-32021: "MissingRequiredClientCapabilityError",
                            -32022: "UnsupportedProtocolVersionError"}
                self.schema("core", specific.get(error, "JSONRPCErrorResponse"), reply)
            return reply["error"]
        self.assertNotIn("error", reply)
        result = reply["result"]
        if self.legacy:
            self.assertNotIn("resultType", result)
        else:
            self.schema("core", "JSONRPCResultResponse", reply)
            self.assertTrue(result["_meta"][NS + "serverInfo"]["name"])
            if result["resultType"] == "task":
                self.assertEqual(method, "tools/call")
                self.schema("tasks", "CreateTaskResult", result)
            else:
                self.assertEqual(result["resultType"], "complete")
                section, typename = MESSAGES[method]
                self.schema(section, typename + "Result", result)
        return result

    def call(self, name, **args):
        result = self.request("tools/call", {"name": name, "arguments": args})
        self.assertFalse(result.get("isError"), result)
        return result["structuredContent"]

    def test_paste_twenty_qs_records_over_stdio(self):
        import csv
        from io import StringIO
        from examples.workbench.commercial import _qs
        header = _qs()
        row = header["records"][0]
        header["records"] = []
        records = [dict(row, quantity="0.8", ref=f"BB-{i:02}") for i in range(20)]
        kinds = {"date": "date", "quantity": "decimal", "accepted": "boolean", "unit": "unit"}
        args = dict(tool="qs_period_review", source_name="BB.json", project=header["project"],
                    revision="R02", as_of="2026-07-24", authorized=True, table="records",
                    template_json=json.dumps(header), data=json.dumps(records),
                    columns=[dict(source=k, target=k, type=kinds.get(k, "text"), nullable=False) for k in row],
                    units=[{"column": "unit", "fields": ["quantity"], "from": "m3", "to": "m3", "rule": "identity"}])
        self.start()
        receipt = self.call("review_table_import", **args)
        self.assertEqual(receipt["rows"], 20)
        self.assertEqual(self.call("review_table_import", **args), receipt)
        result = self.call("qs_period_review", source_id=receipt["source_id"])
        metrics = {item["key"]: item["value"] for item in result["metrics"]}
        self.assertEqual((metrics["records"], metrics["accepted"]), (20, 16))
        self.assertEqual(receipt["sha256"], self.call("inspect_asset", asset_id=receipt["source_id"])["sha256"])
        buffer = StringIO(newline="")
        writer = csv.writer(buffer)
        columns = [dict(c, source="Khối lượng") if c["target"] == "quantity" else c for c in args["columns"]]
        writer.writerow(c["source"] for c in columns)
        for record in records:
            writer.writerow("true" if record[k] is True else record[k] for k in row)
        csv_args = dict(args, columns=columns, source_name="BB.csv", data=buffer.getvalue())
        csv_receipt = self.call("review_table_import", **csv_args)
        self.assertEqual(csv_receipt["sha256"], receipt["sha256"])
        self.assertNotEqual(csv_receipt["source_id"], receipt["source_id"])
        self.assertNotEqual(csv_receipt["source_sha256"], receipt["source_sha256"])
        for change, code in [
            (dict(authorized=False), "INVALID_INPUT"),
            (dict(data="a" * (128 * 1024)), "SPLIT_TABLE_128_KIB"),
            (dict(data=json.dumps([dict(row, project="other")])), "ROW_PROJECT_MISMATCH"),
            (dict(source_name="../private.csv"), "NAME_ONLY_NO_PATH"),
            (dict(data=json.dumps(records * 6)), "SPLIT_TABLE_100_ROWS"),
            (dict(data=json.dumps([dict(row, unit="m2")])), "SOURCE_UNIT_MISMATCH"),
            (dict(data=json.dumps([dict(row, ref="=A1")])), "FORMULA_LIKE_CELL"),
            (dict(data=json.dumps([dict(row, quantity="1.500")])), "AMBIGUOUS_DECIMAL_SEPARATOR"),
            (dict(template_json=json.dumps(dict(header, description="\ud800"))), "INVALID_UNICODE"),
            (dict(project="other"), "EXPECTED_MATCHING_COMMERCIAL_HEADER"),
            (dict(units=[]), "MISSING_UNIT_RULE"),
        ]:
            with self.subTest(code=code):
                reply = self.request("tools/call", {"name": "review_table_import", "arguments": args | change})
                self.assertTrue(reply["isError"])
                self.assertIn(code, reply["content"][0]["text"])

    def listing(self, field, key, extensions=()):
        items, params = {}, {}
        for _ in range(100):
            page = self.request(field + "/list", params, extensions=extensions)
            for entry in page[field]:
                self.assertNotIn(entry[key], items)
                items[entry[key]] = entry
            if not page.get("nextCursor"):
                return items
            params = {"cursor": page["nextCursor"]}
        self.fail(f"Non-terminating {field} cursor")

    def check_ids(self, result):
        self.assertEqual((result["checked"], result["failed"], result["skipped"], result["verdict"]),
                         (12, 2, 0, "fail"))
        page = self.call("read_report", report_id=result["report_id"], cursor=None, limit=20)
        expected = json.loads((ROOT / "examples/ids-page.json").read_bytes())["output"]
        self.assertCountEqual(page["rows"], expected["rows"])
        self.assertIsNone(page["next_cursor"])

    def test_handover_over_stdio(self):
        from examples.handover.trial import PROJECT, cases
        from servers.storage import Project
        root = self.enterContext(TemporaryDirectory())
        store = Project(root, project=PROJECT)
        self.start(root=root, project=PROJECT)
        self.assertIn("bim_handover", self.listing("tools", "name"))
        for key, case in cases().items():
            inputs = {k + "_id": store.put("json", data) for k, data in case["input"].items()}
            for profile, expected in case["output"].items():
                with self.subTest(key=key, profile=profile):
                    response = self.call("bim_handover", profile=profile, **inputs)
                    self.assertEqual(response["invalid"], expected["invalid"])
                    if expected["complete"]:
                        self.assertEqual(store.json(response["package_id"]), expected["package"])
                    else:
                        self.assertIsNone(response["package_id"])
                    page = self.call("read_report", report_id=response["report_id"], cursor=None, limit=2)
                    self.assertEqual(page["rows"][0]["outcome"], "pass" if expected["complete"] else "fail")
                    self.assertTrue(page["next_cursor"])
                    self.assertEqual(len(store.rows(response["report_id"])),
                                     3 + expected["invalid"] + len(expected["warnings"]))

    def test_cde_over_stdio(self):
        from examples.cde.trial import PROJECT, public_cde, sources
        from servers.cde_review import FILES, NAME
        from servers.storage import Project
        folder = self.enterContext(TemporaryDirectory())
        store = Project(folder, project=PROJECT)
        self.start(root=folder, project=PROJECT)
        names = self.listing("tools", "name")
        self.assertIn(NAME, names)
        self.assertNotIn("cde_propose_sync", names)
        for key, case in public_cde()["cases"].items():
            files = sources(case["input"])
            args = {k + "_id": store.put(*files[k]) if k in files else None for k in FILES}
            with self.subTest(key=key):
                response = self.call(NAME, **args)
                self.assertEqual(store.json(response["review_id"]), case["output"])
                self.assertEqual(response["issues"], len(case["output"]["issues"]))
                self.assertFalse(response["sent"] or response["write_allowed"])
                page = self.call("read_report", report_id=response["report_id"], cursor=None, limit=1)
                self.assertEqual(page["rows"][0]["rule"], "CDE_REVIEW")
                self.assertTrue(page["next_cursor"])
                self.assertNotIn("proposal_id", response)

    def test_acceptance_roles_over_stdio(self):
        from examples.acceptance.roles import public_roles
        from servers.storage import Project
        root = self.enterContext(TemporaryDirectory())
        store = Project(root, project="clienttest")
        self.start(root=root)
        for role, case in public_roles().items():
            self.assertEqual(self.call("onboarding_start", statement=case["statement"])["role_id"], role)
            for key in ("pass", "hold"):
                with self.subTest(role=role, key=key):
                    sample = case[key]
                    doc_id = store.put("csv", sample["csv"].encode("utf-8"))
                    response = self.call("records_check", role_id=role, ledger_id=doc_id, as_of="2026-05-07")
                    report = response.pop("report_id")
                    self.assertEqual(response, {k: v for k, v in sample["summary"].items() if k != "report_id"})
                    page = self.call("read_report", report_id=report, cursor=None, limit=100)
                    self.assertEqual([json.loads(r["detail"]) for r in page["rows"]], sample["issues"])

    def test_link_4d5d_over_stdio(self):
        from examples.link.trial import cases
        from servers.storage import Project
        folder = self.enterContext(TemporaryDirectory())
        store = Project(folder, project="clienttest")
        trials = cases()
        inputs = {key: {name + "_id": store.put("json", data)
                        for name, data in trial["input"].items()} for key, trial in trials.items()}
        self.start(root=folder)
        self.assertIn("bim_link_4d5d", self.listing("tools", "name"))
        for key, trial in trials.items():
            response = self.call("bim_link_4d5d", **inputs[key])
            self.assertEqual(store.json(response["links_id"]), trial["output"])
            page = self.call("read_report", report_id=response["report_id"], cursor=None, limit=1)
            self.assertEqual(page["rows"][0]["outcome"], "pass" if key == "base" else "fail")
            self.assertEqual(response["complete"], key == "base")
            self.assertEqual(response["delta_vnd"], trial["output"]["delta_vnd"])

    def test_navis_reconcile_over_stdio(self):
        from examples.field.navis_trial import public_navis
        self.start()
        for case in public_navis()["cases"].values():
            self.assertEqual(self.call(case["tool"], **case["input"]), case["output"])
        case["input"]["capture"]["results"]["pages"].pop()
        bad = self.request("tools/call", {"name": case["tool"], "arguments": case["input"]})
        self.assertTrue(bad["isError"])
        self.assertNotIn("draft_topics", str(bad))

    def test_bbs_stock_over_stdio(self):
        from examples.lots.bbs_stock import cases
        self.start()
        for case in cases()["B"].values():
            self.assertEqual(self.call(case["tool"], **case["input"]), case["output"])
        case["input"]["inventory"][0]["quantity"] = -1
        bad = self.request("tools/call", {"name": case["tool"], "arguments": case["input"]})
        self.assertTrue(bad["isError"])
        self.assertNotIn("total_vnd", str(bad))

    def test_bbs_over_stdio(self):
        from examples.lots.bbs_trial import cases
        self.start()
        for case in cases().values():
            self.assertEqual(self.call(case["tool"], **case["input"]), case["output"])
        case["input"]["laps"][0]["overlap_mm"] = "400"
        bad = self.request("tools/call", {"name": case["tool"], "arguments": case["input"]})
        self.assertTrue(bad["isError"])
        self.assertIn("BBS_LAP_LENGTH_MISMATCH", str(bad))
        self.assertNotIn("total_mass_kg", str(bad))

    def test_concrete_over_stdio(self):
        from examples.lots.concrete_trial import cases
        self.start()
        for case in cases().values():
            self.assertEqual(self.call(case["tool"], **case["input"]), case["output"])
        case["input"]["members"][-1]["concrete_m3"] = "4"
        bad = self.request("tools/call", {"name": case["tool"], "arguments": case["input"]})
        self.assertTrue(bad["isError"])
        self.assertIn("CONCRETE_MATERIAL_MISMATCH", str(bad))
        self.assertNotIn("total_vnd", str(bad))

    def test_opening_lot_over_stdio(self):
        from examples.lots.opening_trial import MODES, trial_case
        self.start()
        for key in MODES:
            with self.subTest(rule=key):
                case = trial_case(key)
                self.assertEqual(self.call(case["tool"], **case["input"]), case["output"])
        case["input"]["inserts"][0]["x_mm"] += 1
        bad = self.request("tools/call", {"name": case["tool"], "arguments": case["input"]})
        self.assertTrue(bad["isError"])
        self.assertIn("LOT_INSERT_X_MM_MISMATCH", str(bad))
        self.assertNotIn("total_vnd", str(bad))

    def test_revit_lot_over_stdio(self):
        from examples.lots.revit_trial import trial_case
        case = trial_case()
        self.start()
        self.assertEqual(self.call(case["tool"], **case["input"]), case["output"])
        case["input"]["measurements"][0]["volume_m3"] = "2.16"
        bad = self.request("tools/call", {"name": case["tool"], "arguments": case["input"]})
        self.assertTrue(bad["isError"])
        self.assertIn("LOT_VOLUME_MISMATCH", str(bad))
        self.assertNotIn("7932000", str(bad))

    def test_wall_lot_examples_over_stdio(self):
        from examples.lots.generate import SCENARIOS, case_for
        self.start()
        for key in SCENARIOS:
            with self.subTest(key=key):
                case = case_for(key)
                self.assertEqual(self.call(case["tool"], **case["input"]), case["output"])

    def test_patch_regressions_over_stdio(self):
        from examples.field.regressions import cases, accepted
        self.start()
        for key, tool, args in cases():
            with self.subTest(key=key):
                result = self.call(tool, **args)
                self.assertTrue(accepted(key, result), result)

    def test_field_snapshot_tools_over_stdio(self):
        from examples.field.replay import replay
        self.start()
        listed = self.listing("tools", "name")
        for key, case in replay().items():
            with self.subTest(case=key):
                self.assertIn(case["tool"], listed)
                self.assertEqual(self.call(case["tool"], **case["input"]), case["output"])

    def test_six_trade_packages_over_stdio(self):
        from examples.trades.generate import case_for
        from servers.trades import TRADES
        from servers.coach import profile
        self.start()
        available = self.listing("tools", "name")
        prompts = self.listing("prompts", "name")
        for t in TRADES:
            with self.subTest(trade=t.code):
                case = case_for(t)
                self.assertIn(t.name, available)
                self.assertIn(t.slug, prompts)
                request = self.request("prompts/get", {"name": t.slug, "arguments": {"scope": "DEMO-01"}})
                self.assertIn("DEMO-01", request["messages"][0]["content"]["text"])
                statement = "Tôi là " + profile(t.roles[0])["title"]
                card = self.call("onboarding_start", statement=statement)
                self.assertIn(t.slug, card["skills"])
                route = self.call("work_route", statement=t.ask, role_id=card["role_id"], client_tools=[])
                self.assertEqual(route["tools"], [t.name])
                self.assertEqual(self.call(t.name, **case["input"]), case["output"])
                rejected = self.request("tools/call", {"name": t.name,
                                                       "arguments": {**case["input"], "commit": True}})
                self.assertTrue(rejected["isError"])
                self.assertIn("additionalProperties", rejected["content"][0]["text"])

    def test_discovery_skill_prompt_and_errors(self):
        self.start()
        result = self.request("server/discover", extensions=(SKILLS, TASKS))
        self.assertIn(VERSION, result["supportedVersions"])
        self.assertTrue({SKILLS, TASKS} <= result["capabilities"]["extensions"].keys())
        # Request metadata is mandatory even after successful discovery.
        self.request("tools/list", version=None, error=-32602)
        old = self.request("server/discover", version="2025-11-25", error=-32022)
        self.assertIn(VERSION, old["data"]["supported"])
        self.request("tasks/get", {"taskId": "unavailable"}, error=-32021)
        self.request("tools/call", {"name": "execute_plan", "arguments": {}}, error=-32602)
        self.request("resources/read", {"uri": "aec://projects/other/assets/demo"}, error=-32002)
        self.request("skills/list", {"cursor": "wrong"}, extensions=(SKILLS,), error=-32602)
        skills = self.listing("skills", "uri", (SKILLS,))
        uri = "skill://ifc-ids-check/SKILL.md"
        self.assertEqual(self.request("skills/get", {"uri": uri}, extensions=(SKILLS,))["skill"],
                         skills[uri])
        content, = self.request("resources/read", {"uri": uri})["contents"]
        record = next(r for r in skills[uri]["resources"] if r["uri"] == uri)
        self.assertEqual("sha256:" + sha256(content["text"].encode()).hexdigest(), record["digest"])
        prompt = self.request("prompts/get", {"name": "nhan-viec", "arguments": {"statement": "Tôi là QS"}})
        self.assertIn("vn-quantity-surveyor", prompt["messages"][0]["content"]["text"])

    def test_bim_modeler_handover_across_stdio_sessions(self):
        root = TemporaryDirectory(prefix=".test-")
        self.addCleanup(root.cleanup)
        self.start(root=root.name, mode="plan_and_approve")
        tools = self.listing("tools", "name")
        self.assertTrue({"work_route", "bim_modeler_step", "project_resume", "project_checkpoint",
                         "cad_review_layers", "revit_review_parameters"} <= tools.keys())
        role = "vn-bim-modeler"
        route = self.call("work_route", statement="Tôi là BIM Modeler mới nhận việc.",
                          role_id="", client_tools=[])
        self.assertEqual(route["role_id"], role)
        self.assertIn("bim_modeler_step", route["tools"])
        card = self.call("bim_modeler_step", step="handover", evidence=[], client_tools=[])
        self.assertEqual(card["status"], "blocked")
        self.assertEqual(set(card["missing"]), {"ticket", "source"})
        card = self.call("bim_modeler_step", step="handover", evidence=["ticket", "source"], client_tools=[])
        self.assertEqual(card["next_step"], "preflight")
        self.assertFalse(self.call("project_resume", role_id=role)["found"])
        note = dict(role_id=role, expected_version=0, idempotency_key="A17-01",
                    completed=["Soát phiếu A17"], pending=["Chờ cấp bản làm việc"], decisions=[],
                    sources=[{"source": "A-101", "revision": "R03"}], next_action="Kiểm tra BEP.")
        self.assertEqual(self.call("project_checkpoint", **note)["version"], 1)
        self.assertTrue(self.call("project_checkpoint", **note)["replayed"])
        # Stop the first Hub before creating a second process with the same project root.
        self.stop(self.proc, self.reader)
        self.start(root=root.name)
        self.assertNotIn("project_checkpoint", self.listing("tools", "name"))
        route = self.call("work_route", statement="Tiếp tục công việc hôm qua", role_id="", client_tools=[])
        self.assertEqual(route["role_id"], role)
        self.assertEqual(route["tools"], ["project_resume"])
        result = self.call("project_resume", role_id=role)
        self.assertEqual(result["latest"]["next_action"], note["next_action"])
        self.assertEqual(result["source_checks"][0]["status"], "external")
        prompt = self.request("prompts/get", {"name": "tiep-tuc", "arguments": {"statement": "BIM Modeler"}})
        self.assertIn(role, prompt["messages"][0]["content"]["text"])
        self.assertNotIn("Soát phiếu A17", prompt["messages"][0]["content"]["text"])

    @unittest.skipUnless(find_spec("ifcopenshell") and find_spec("ifctester"), "IDS worker not installed")
    def test_ids_through_tasks(self):
        self.start(files=True)
        task = self.request("tools/call", {"name": "ifc_validate_ids", "arguments": IDS},
                            extensions=(TASKS,))
        self.assertEqual(task["resultType"], "task")
        self.assertEqual(task["status"], "working")
        params = {"taskId": task["taskId"]}
        self.request("tasks/get", params, error=-32021)
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            delay = task.get("pollIntervalMs", 1000)
            self.assertTrue(0 < delay <= 5000)
            time.sleep(delay / 1000)
            task = self.request("tasks/get", params, extensions=(TASKS,))
            self.assertEqual(task["taskId"], params["taskId"])
            if task["status"] == "completed":
                break
            self.assertEqual(task["status"], "working")
        else:
            self.fail("Timed out waiting for IDS task")
        tool = task["result"]
        self.schema("core", "CallToolResult", tool)
        self.assertFalse(tool.get("isError"), tool)
        self.assertEqual(json.loads(tool["content"][0]["text"]), tool["structuredContent"])
        self.check_ids(tool["structuredContent"])

    @unittest.skipUnless(find_spec("ifcopenshell") and find_spec("ifctester"), "IDS worker not installed")
    def test_ids_without_tasks(self):
        self.start(files=True)
        listing = self.listing("tools", "name")
        expected = {"submit_ifc_validate_ids", "job_status", "result_ifc_validate_ids"}
        self.assertTrue(expected <= listing.keys())
        missing = self.request("tools/call", {"name": "ifc_validate_ids", "arguments": IDS},
                               error=-32021)
        self.assertIn(TASKS, missing["data"]["requiredCapabilities"]["extensions"])
        job = self.call("submit_ifc_validate_ids", **IDS)
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            state = self.call("job_status", job_id=job["job_id"])
            if state["state"] == "done":
                break
            self.assertIn(state["state"], ("queued", "running"))
            time.sleep(.25)
        else:
            self.fail("Timed out waiting for compatibility job")
        final = self.call("result_ifc_validate_ids", result_id=state["result_id"])
        Draft202012Validator(listing["result_ifc_validate_ids"]["outputSchema"]).validate(final)
        self.assertEqual(final["report_id"], state["report_id"])
        page = self.call("read_report", report_id=state["report_id"], cursor=None, limit=1)
        for field in ("truncated", "report_count", "stored_count"):
            self.assertEqual(page[field], state[field])
        self.assertFalse(page["truncated"])
        self.assertEqual(page["stored_count"], 2)
        self.check_ids(final)

    def test_isolated_legacy_onboarding(self):
        self.start(legacy=True)
        self.request("tools/list", error=-32600)
        init = self.request("initialize", {"protocolVersion": "2025-11-25",
                                           "capabilities": {}, "clientInfo": INFO})
        self.assertEqual(init["protocolVersion"], "2025-11-25")
        self.assertNotIn("extensions", init["capabilities"])
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.request("skills/list", error=-32601)
        names = self.listing("tools", "name").keys()
        self.assertTrue({"onboarding_start", "onboarding_step"} <= names)
        card = self.call("onboarding_start", statement="Tôi là QS")
        self.assertEqual((card["role_id"], card["step"]), ("vn-quantity-surveyor", "handover"))
        self.assertEqual(self.call("onboarding_step", role_id=card["role_id"], step="audit")["step"],
                         "audit")


if __name__ == "__main__":
    unittest.main()
