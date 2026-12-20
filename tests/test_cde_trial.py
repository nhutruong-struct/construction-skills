"""Check the same read-only cases on the page, in the Hub and over loopback."""
from base64 import b64decode
from copy import deepcopy
from hashlib import sha256
import json
from types import SimpleNamespace
import unittest

from examples.cde import trial
from examples.workbench import extended
from servers import guide, review_assets, runtime
from servers.cde_review import FILES, NAME


class Trials(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demo = trial.public_cde()

    def test_static_export(self):
        html = guide.OUT.read_text(encoding="utf8")
        db = json.loads(html.split('id="catalog">', 1)[1].split("</script>", 1)[0])
        self.assertEqual(db["cde"], self.demo)
        create, = [row for row in db["navis"]["receipt"]["topics"] if row["action"] == "create"]
        for key, case in self.demo["cases"].items():
            packet, out = case["input"], case["output"]
            self.assertEqual(out, trial.evaluate(packet))
            self.assertEqual(out["status"], trial.EXPECTED[key])
            self.assertFalse(out["verified_remote"] or out["sent"] or out["write_allowed"])
            self.assertEqual(sha256(b64decode(packet["document"])).hexdigest(), out["fingerprints"]["document"])
            if packet["payload"]:
                self.assertEqual(packet["document"], db["navis"]["data"])
                self.assertEqual(packet["payload"]["topic_guid"], create["guid"])
                self.assertEqual(packet["payload"]["description"], create["description"])
                self.assertEqual(out["fingerprints"]["payload"], packet["intent"]["payload_sha256"])

    def test_http_matches_memory(self):
        self.assertEqual(sum(trial.loopback(case) for case in self.demo["cases"].values()), 48)
        self.assertEqual(self.demo, trial.public_cde())

    def test_scoped_approval_is_never_exposed(self):
        for mode in ("read_only", "plan_and_approve", "mock_mode"):
            available = runtime.registry(mode)
            self.assertEqual(NAME in available, mode != "mock_mode")
            preview = "cde_propose_sync"
            self.assertEqual(preview in available, mode == "plan_and_approve")
            if preview in available:
                self.assertIn(preview, runtime.ADVISORY)
                ctx = extended.Scratch(mode)
                self.addCleanup(ctx.connection.close)
                packet = extended.cases()[preview]
                for key, value in packet["assets"].items():
                    ctx.put("json", value, key)
                with self.assertRaisesRegex(ValueError, "INVALID_INPUT"):
                    runtime.run(ctx, preview, dict(packet["args"], endpoint="forbidden"))
                result = runtime.run(ctx, preview, packet["args"])
                receipt = ctx.get("advisory", result["proposal_id"])
                for flag in ("write_allowed", "sent", "executable"):
                    self.assertIs(receipt[flag], False)
                self.assertEqual(receipt["status"], "review_only")
                with self.assertRaisesRegex(ValueError, "PROPOSAL_NOT_FOUND"):
                    runtime.run(ctx, "plan_actions", dict(target_id="preview", revision="R02",
                                                           proposal_ids=[result["proposal_id"]]))
            if NAME in available:
                schema = available[NAME]["outputSchema"]["properties"]
                for flag in ("write_allowed", "sent"):
                    self.assertIs(schema[flag]["const"], False)
                args = {k + "_id": k for k in FILES}
                ctx = SimpleNamespace(mode=mode)
                runtime.validate(ctx, NAME, args)
                for invalid in (dict(args, endpoint="demo"), dict(args, document_id="../a.ifc"),
                                dict(args, retry=True), dict(args, intent_id="file:///x")):
                    with self.assertRaisesRegex(ValueError, "INVALID_INPUT"):
                        runtime.validate(ctx, NAME, invalid)

    def test_route_checks_source_before_tool(self):
        for statement, expected in (("Đối soát biên nhận CDE", "needs_input"),
                                    ("Đối soát biên nhận CDE khi chưa có bản trích", "needs_input"),
                                    ("Đối soát từ bản chụp CDE", "ready"),
                                    ("CDE bị từ chối quyền, đối soát bản trích", "unavailable")):
            out = runtime.run(SimpleNamespace(mode="read_only"), "work_route",
                              dict(statement=statement, role_id="vn-bim-manager", client_tools=[]))
            self.assertEqual(out["status"], expected)
            self.assertEqual(out["tools"], [NAME, "read_report"] if expected == "ready" else [])
            self.assertEqual(out["client_tools"], [])

    def test_replay_is_self_contained(self):
        packet = self.demo["cases"]["recorded"]["input"]
        for change in (dict(document="//invalid base64"), dict(document_kind="exe"),
                       dict(matrix={}), dict(capture=None), dict(url="file:///x"), dict(payload=[])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                trial.evaluate(dict(packet, **change))
        with self.assertRaisesRegex(ValueError, "CDE_SCOPE_MISMATCH"):
            trial.evaluate(packet, project="another")
        with self.assertRaisesRegex(ValueError, "DUPLICATE_JSON_FIELD"):
            review_assets.parse(b'{"intent":{},"intent":{}}')

    def test_matched_receipt_does_not_override_an_independent_hold(self):
        for expected in ("denied", "conflict", "hold"):
            packet = deepcopy(self.demo["cases"]["recorded"]["input"])
            if expected == "denied":
                packet["capture"]["pin"]["permissions"] = ["read"]
            if expected == "conflict":
                packet["document"] = "YWJj"
            if expected == "hold":
                packet["matrix"] = packet["matrix"].replace("TEAM2", "TEAM3")
            result = trial.evaluate(packet)
            self.assertEqual(result["status"], expected)
            self.assertEqual(result["history_status"], "recorded")
            self.assertIsNone(result["receipt_id"])
            self.assertIsNone(result["matched_key"])
