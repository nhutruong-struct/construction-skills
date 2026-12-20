"""Verify the real plan/receipt path with a synthetic Autodesk transport only."""
import json
import time
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from servers import native_pipe, native_schema, plans, runtime
from servers.storage import Project


HOSTS = {"revit": 100, "autocad": 200, "navisworks": 300}
PINS = [f"{host}:{pid}" for host, pid in HOSTS.items()]
SESSION = "a" * 32
REVISION = "b" * 64
NEW_REVISION = "c" * 64
PERMIT = "d" * 32
GUID = "11111111-2222-3333-4444-555555555555"
WALL = dict(level_id=100, type_id=105, x1_mm=0, y1_mm=0, x2_mm=4000, y2_mm=0, height_mm=3000)
CHANGES = {
    "revit": dict(action="wall", **WALL),
    "autocad": dict(action="layer", name="A-WALL", color=3),
    "navisworks": dict(action="rerun", test_id=GUID),
}


class Native(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory(prefix=".test-")
        self.addCleanup(root.cleanup)
        self.ctx = Project(root.name, mode="plan_and_approve", native=PINS)
        channel = patch("servers.native_pipe.exchange", side_effect=self.peer)
        self.exchange = channel.start()
        self.addCleanup(channel.stop)
        self.reply = {}
        self.sent = []

    def peer(self, host, pid, req):
        self.assertEqual((pid, req["host"], req["version"]), (HOSTS[host], host, 1 if req["stage"] == "status" else 2))
        self.assertRegex(req["id"], "^[0-9a-f]{32}$")
        stage = req["stage"]
        self.assertIn(stage, {"status", "query", "preview", "execute", "receipt"})
        self.assertEqual(req["session"], "" if stage == "status" else SESSION)
        self.assertEqual(req["revision"], "" if stage == "status" else REVISION)
        self.assertEqual(req["permit"], PERMIT if stage == "execute" else "")
        if stage == "execute":
            self.sent.append(req)
        if stage == "receipt":
            self.assertEqual(req["id"], self.sent[-1]["id"])
            self.assertEqual(req["args"], {})
            self.assertEqual(req["action"], self.sent[-1]["action"])
        return {**dict(id=req["id"], host=host, pid=pid, ok=True, session=SESSION, protocol_version=2,
                       revision=NEW_REVISION if stage in {"execute", "receipt"} else REVISION,
                       permit=PERMIT if stage == "preview" else "",
                       preview_expires=int(time.time()) + 600 if stage == "preview" else 0,
                       rows=[] if stage == "status" else [{"id": 17, "action": req["action"]}]),
                **self.reply}

    def pin(self, host="revit"):
        result = runtime.run(self.ctx, "native_status", {"host": host})
        self.assertEqual(result["pid"], HOSTS[host])
        self.assertEqual(result["protocol_version"], 2)
        self.assertEqual(result["document_id"], f"{host}_{HOSTS[host]}_{SESSION}")
        return dict(document_id=result["document_id"], revision=result["revision"])

    def test_page_markers_are_not_items(self):
        for name, host, query, rows in [
            ("navis_read", "navisworks", {"action": "models"}, [{"model_id": GUID, "truncated": False}]),
            ("navis_read", "navisworks", {"action": "results", "test_id": GUID, "limit": 1},
             [{"test_id": GUID, "returned": 1, "truncated": True}, {"status": "New", "truncated": True}]),
            ("cad_read", "autocad", {"action": "layers", "limit": 5},
             [{"count": 1, "scope": "layers", "truncated": False}, {"name": "0"}]),
            ("revit_read", "revit", {"action": "selection"}, [{"id": 123}, {"returned": 1, "truncated": True}])
        ]:
            with self.subTest(name=name):
                pin = self.pin(host)
                self.reply = {"rows": rows}
                report = runtime.run(self.ctx, name, dict(**pin, query=query))
                self.assertEqual(report["count"], 1)
                self.assertEqual(len(self.ctx.rows(report["report_id"])), len(rows))
                self.reply = {}

    def test_assignment_adds_only_connected_live_skills(self):
        args = {"statement": "Tôi là BIM Coordinator"}
        card = runtime.run(self.ctx, "onboarding_start", args)
        for skill in ("live-revit", "live-autocad", "live-navisworks"):
            self.assertIn(skill, card["skills"])
        self.assertIn("native_status", card["tools"])
        self.assertFalse(self.exchange.called)
        other = Project(self.ctx.root, native=["revit:100"])
        card = runtime.run(other, "onboarding_start", args)
        self.assertEqual([s for s in card["skills"] if s.startswith("live-")], ["live-revit"])
        self.assertNotIn("cad_read", card["tools"])

    def propose(self, host="revit"):
        pin = self.pin(host)
        result = runtime.run(self.ctx, "native_propose", dict(**pin, change=CHANGES[host]))
        return dict(target_id=pin["document_id"], revision=pin["revision"],
                    proposal_ids=[result["proposal_id"]])

    def plan(self, args, key="once"):
        result = runtime.run(self.ctx, "plan_actions", args)
        self.assertFalse(result["reversible"])
        return dict(plan_id=result["plan_id"], plan_hash=result["plan_hash"], idempotency_key=key)

    def approve(self, args):
        plans.approve(self.ctx, args["plan_id"], args["plan_hash"])

    def test_capability_boundaries(self):
        with self.assertRaisesRegex(ValueError, "MOCK_CANNOT_BIND_HOST"):
            Project(self.ctx.root, mode="mock_mode", native=PINS)
        mock = Project(self.ctx.root, mode="mock_mode")
        unbound = Project(self.ctx.root, mode="plan_and_approve")
        read = Project(self.ctx.root, mode="read_only", native=["autocad:200"])
        for ctx in [mock, unbound]:
            self.assertTrue(native_schema.NAMES.isdisjoint(runtime.enabled(ctx)))
            with self.assertRaisesRegex(ValueError, "TOOL_NOT_ENABLED"):
                runtime.run(ctx, "native_status", {"host": "revit"})
        self.assertEqual(native_schema.NAMES.intersection(runtime.enabled(read)),
                         {"native_status", "cad_read", "native_receipt"})
        for operation in ["native_propose", "revit_read", "execute_plan", "plan_actions"]:
            with self.assertRaisesRegex(ValueError, "TOOL_NOT_ENABLED"):
                runtime.run(read, operation, {})
        with self.assertRaisesRegex(ValueError, "INVALID_INPUT"):
            runtime.run(read, "native_status", {"host": "revit"})
        self.exchange.assert_not_called()
        for spec in [["revit:123", "revit:124"], ["autocad:0"], ["revit"], ["revit:12;cmd"],
                     ["navis:300"], ["revit:4294967296"]]:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                native_pipe.parse_targets(spec)

    def test_old_or_unknown_addin_stops_at_status(self):
        for protocol, error in [(None, "ADDIN_OUTDATED"), (1, "ADDIN_OUTDATED"), (3, "UNSUPPORTED_PROTOCOL"),
                                (True, "UNSUPPORTED_PROTOCOL"), (2.0, "UNSUPPORTED_PROTOCOL")]:
            self.reply = dict(protocol_version=protocol)
            with self.assertRaisesRegex(ValueError, error):
                self.pin()
        self.assertFalse(self.sent)

    def test_reconnected_host_must_echo_the_rejected_session(self):
        for i, echo in enumerate((SESSION, None, "f" * 32)):
            self.reply = {}
            command = self.plan(self.propose(), f"reconnect{i}")
            self.approve(command)
            self.reply = dict(ok=False, session="e"*32, requested_session=echo,
                              error="SESSION_CHANGED", not_executed=True)
            result = runtime.run(self.ctx, "execute_plan", command)
            self.assertEqual(result["state"], "not_executed" if echo == SESSION else "reconciliation_required")

    def test_cached_pin_checks_legacy_addin_before_query_or_preview(self):
        pin = dict(document_id=f"autocad_{HOSTS['autocad']}_{SESSION}", revision=REVISION)
        self.reply = dict(protocol_version=None)
        for name, args in (("cad_read", dict(query={"action": "drawing"})),
                           ("native_propose", dict(change=CHANGES["autocad"]))):
            self.exchange.reset_mock()
            with self.assertRaisesRegex(ValueError, "ADDIN_OUTDATED"):
                runtime.run(self.ctx, name, dict(**pin, **args))
            self.exchange.assert_called_once()
            self.assertEqual(self.exchange.call_args.args[2]["stage"], "status")

    def test_cached_pin_must_match_the_fresh_status_before_preview(self):
        pin = dict(document_id=f"autocad_{HOSTS['autocad']}_{SESSION}", revision=REVISION)
        for response, reason in [(dict(session="0"*32), "SESSION_CHANGED"),
                                 (dict(revision=NEW_REVISION), "STALE_DOCUMENT")]:
            self.reply = response
            self.exchange.reset_mock()
            with self.assertRaisesRegex(ValueError, reason):
                runtime.run(self.ctx, "native_propose", dict(**pin, change=CHANGES["autocad"]))
            self.exchange.assert_called_once()
            self.assertEqual(self.exchange.call_args.args[2]["stage"], "status")
        self.assertFalse(self.sent)

    def test_read_and_reports(self):
        read = Project(self.ctx.root, native=PINS)
        for host, name, query in [
            ("revit", "revit_read", dict(action="category", category="OST_Walls", limit=20)),
            ("autocad", "cad_read", dict(action="entities", layer="A-WALL", limit=40)),
            ("navisworks", "navis_read", dict(action="results", test_id=GUID, limit=199)),
        ]:
            with self.subTest(host=host):
                result = runtime.run(read, name, dict(**self.pin(host), query=query))
                self.assertEqual(result["count"], 1)
                page = runtime.run(read, "read_report", dict(report_id=result["report_id"], limit=20, cursor=None))
                self.assertEqual(json.loads(page["rows"][0]["detail"]), {"id": 17, "action": query["action"]})
                req = self.exchange.call_args.args[2]
                self.assertEqual(req["stage"], "query")
                self.assertEqual(req["args"], {k: v for k, v in query.items() if k != "action"})
        self.assertFalse(self.sent)

    def test_reject_wrong_target_and_untyped_commands(self):
        pin = self.pin()
        self.exchange.reset_mock()
        for query in [dict(action="view", script="bad"), dict(action="selection", pid=999),
                      dict(action="category", category="OST_Walls", limit=200)]:
            with self.subTest(query=query), self.assertRaisesRegex(ValueError, "INVALID_INPUT"):
                runtime.run(self.ctx, "revit_read", dict(**pin, query=query))
        for change in [dict(action="export", view_id=20, format="pdf", path="other"),
                       dict(action="command", script="bad"), dict(action="parameter", element_id=7,
                       guid=GUID, value="new\nline"), CHANGES["autocad"]]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                runtime.run(self.ctx, "native_propose", dict(**pin, change=change))
        with self.assertRaisesRegex(ValueError, "WRONG_TARGET"):
            runtime.run(self.ctx, "cad_read", dict(**pin, query=dict(action="drawing")))
        self.exchange.assert_not_called()

    def test_stale_or_invalid_replies_fail_closed(self):
        pin = self.pin()
        for reply, code in [
            (dict(id="different"), "NO_MATCHING_REPLY"), (dict(pid=777), "INVALID_HOST_IDENTITY"),
            (dict(session="0" * 32), "SESSION_CHANGED"), (dict(revision=NEW_REVISION), "STALE_DOCUMENT"),
            (dict(ok=False, error="STALE_DOCUMENT"), "STALE_DOCUMENT"),
            (dict(ok=False, error="something private"), "HOST_REFUSED"),
            (dict(permit=""), "MISSING_PREVIEW"), (dict(rows=[]), "EMPTY_PREVIEW"),
            (dict(preview_expires=0), "PREVIEW_EXPIRED"), (dict(preview_expires=True), "PREVIEW_EXPIRED"),
            (dict(preview_expires=int(time.time())+900), "PREVIEW_EXPIRED"),
            (dict(rows=[{}] * 201), "INVALID_RESULT"),
        ]:
            self.reply = reply
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, code):
                runtime.run(self.ctx, "native_propose", dict(**pin, change=CHANGES["revit"]))
        with self.ctx.db() as con:
            self.assertEqual(con.execute("SELECT count(*) FROM proposals").fetchone()[0], 0)
        self.assertFalse(self.sent)

    def test_plan_review_execute_once_across_hosts(self):
        for host in HOSTS:
            with self.subTest(host=host):
                args = self.propose(host)
                with self.assertRaisesRegex(ValueError, "WRONG_NATIVE_TARGET"):
                    runtime.run(self.ctx, "plan_actions", dict(args, revision=NEW_REVISION))
                command = self.plan(args, host)
                info = plans.inspect_plan(self.ctx, command["plan_id"])
                self.assertNotIn(PERMIT, json.dumps(info))
                self.assertEqual(info["scope"]["native"]["action"], CHANGES[host]["action"])
                self.assertEqual(info["scope"]["native"]["document_id"], args["target_id"])
                with self.assertRaisesRegex(ValueError, "HUMAN_APPROVAL_REQUIRED"):
                    runtime.run(self.ctx, "execute_plan", command)
                self.approve(command)
                self.sent.clear()
                result = runtime.run(self.ctx, "execute_plan", command)
                self.assertEqual((result["state"], result["revision"]), ("committed", NEW_REVISION))
                self.assertEqual(runtime.run(self.ctx, "execute_plan", command), result)
                self.assertEqual(len(self.sent), 1)
                self.assertEqual(self.sent[0]["args"], info["scope"]["native"]["args"])
                self.assertNotIn(PERMIT, json.dumps(self.ctx.get("receipt", result["receipt_id"])))
                with self.assertRaises(ValueError):
                    runtime.run(self.ctx, "prepare_revert", dict(receipt_id=result["receipt_id"],
                                                               current_revision=NEW_REVISION))

    def test_uncertain_write_records_durable_receipt_and_cannot_be_replayed(self):
        args = self.propose()
        cmd, duplicate = self.plan(args), self.plan(args, "other")
        self.approve(cmd)
        self.approve(duplicate)
        self.exchange.side_effect = ValueError("HOST_TIMEOUT")
        self.exchange.reset_mock()
        result = runtime.run(self.ctx, "execute_plan", cmd)
        self.assertEqual(result["state"], "reconciliation_required")
        self.assertIsNone(result["revision"])
        self.assertIn("HOST_TIMEOUT", self.ctx.rows(result["report_id"])[0]["detail"])
        reopened = Project(self.ctx.root, mode="plan_and_approve", native=PINS)
        self.assertEqual(runtime.run(reopened, "execute_plan", cmd), result)
        with self.assertRaisesRegex(ValueError, "ALREADY_EXECUTED"):
            runtime.run(reopened, "execute_plan", dict(cmd, idempotency_key="another"))
        with self.assertRaisesRegex(ValueError, "PROPOSAL_ALREADY_DISPATCHED"):
            runtime.run(reopened, "execute_plan", duplicate)
        self.exchange.assert_called_once()

    def test_only_confirmed_pre_execution_refusals_are_definite(self):
        for code in ["STALE_DOCUMENT", "OPERATOR_DECLINED", "PREVIEW_EXPIRED", "HOST_BUSY", "REQUEST_EXPIRED",
                     "NO_ACTIVE_DOCUMENT", "DOCUMENT_SWITCHED", "DRAWING_NOT_ACTIVE", "AUTOCAD_BUSY",
                     "REVIT_BUSY", "DOCUMENT_BUSY", "RECONNECT_DOCUMENT"]:
            self.reply = {}
            command = self.plan(self.propose(), code)
            self.approve(command)
            self.reply = dict(ok=False, error=code, not_executed=True)
            result = runtime.run(self.ctx, "execute_plan", command)
            self.assertEqual(result["state"], "not_executed")
            self.assertIsNone(result["revision"])
            self.assertIn(code, self.ctx.rows(result["report_id"])[0]["detail"])
            self.exchange.reset_mock()
            self.assertEqual(runtime.run(self.ctx, "execute_plan", command), result)
            self.assertEqual(runtime.run(self.ctx, "native_receipt", {"receipt_id": result["receipt_id"]}),
                             dict(result, reason=None))
            self.exchange.assert_not_called()

    def test_missing_receipt_guides_manual_reconciliation_without_replay(self):
        command = self.plan(self.propose())
        self.approve(command)

        def lost_reply(host, pid, request):
            self.peer(host, pid, request)
            raise ValueError("SHORT_READ")

        self.exchange.side_effect = lost_reply
        result = runtime.run(self.ctx, "execute_plan", command)
        self.exchange.side_effect = self.peer
        self.reply = dict(ok=False, error="RECEIPT_NOT_FOUND", not_executed=False)
        lookup = runtime.run(self.ctx, "native_receipt", dict(receipt_id=result["receipt_id"]))
        self.assertEqual(lookup, dict(result, reason="RECEIPT_NOT_FOUND"))
        self.assertEqual(lookup["state"], "reconciliation_required")
        detail = self.ctx.rows(lookup["report_id"])[0]["detail"]
        for instruction in ("native_receipt", "đối chiếu", "Không gửi lại", "Chỉ xem trước và duyệt đề xuất mới",
                            "sau khi người vận hành xác nhận", "chưa tạo thay đổi"):
            self.assertIn(instruction, detail)
        self.assertEqual(runtime.run(self.ctx, "execute_plan", command), result)
        self.assertEqual(len(self.sent), 1)

    def test_untrusted_or_post_execution_refusal_is_uncertain(self):
        for i, response in enumerate([
            dict(error="STALE_DOCUMENT", not_executed=False),
            dict(error="DOCUMENT_SWITCHED", not_executed=False),
            dict(error="OPERATOR_DECLINED"),
            dict(error="HOST_BUSY", not_executed=True, session="0"*32),
            dict(error="HOST_TIMEOUT", not_executed=True),
            dict(error="PREVIEW_EXPIRED", not_executed=True, pid=999),
            dict(error="HOST_BUSY", not_executed=True, id="0"*32),
        ]):
            self.reply = {}
            command = self.plan(self.propose(), f"uncertain{i}")
            self.approve(command)
            self.reply = dict(ok=False, **response)
            result = runtime.run(self.ctx, "execute_plan", command)
            self.assertEqual(result["state"], "reconciliation_required")

    def test_unopened_pipe_is_not_sent(self):
        command = self.plan(self.propose())
        self.approve(command)
        self.exchange.side_effect = native_pipe.NotSent("HOST_BUSY")
        result = runtime.run(self.ctx, "execute_plan", command)
        self.assertEqual(result["state"], "not_executed")
        self.assertFalse(self.sent)

    def test_preview_deadline_caps_plan_and_operator_confirmation(self):
        start = int(time.time())
        with patch("time.time", return_value=start):
            proposal = self.propose()
            expired = self.propose()
        with patch("time.time", return_value=start + 590):
            command = self.plan(proposal)
            self.assertEqual(plans.inspect_plan(self.ctx, command["plan_id"])["scope"]["expires"], start + 600)
            self.approve(command)
            runtime.run(self.ctx, "execute_plan", command)
            self.assertEqual(self.sent[-1]["expires"], start + 600)
        with patch("time.time", return_value=start + 600):
            with self.assertRaisesRegex(ValueError, "PREVIEW_EXPIRED"):
                self.plan(expired)

    def test_query_receipt_recovers_commit_after_interrupted_write_without_replay(self):
        command = self.plan(self.propose())
        self.approve(command)

        def interrupt(host, pid, req):
            self.peer(host, pid, req)
            raise KeyboardInterrupt()

        self.exchange.side_effect = interrupt
        with self.assertRaises(KeyboardInterrupt):
            runtime.run(self.ctx, "execute_plan", command)
        pending = runtime.run(self.ctx, "execute_plan", command)
        args = dict(receipt_id=pending["receipt_id"])
        other = Project(self.ctx.root, native=["revit:101"])
        with self.assertRaisesRegex(ValueError, "HOST_NOT_PINNED"):
            runtime.run(other, "native_receipt", args)
        read = Project(self.ctx.root, native=PINS)
        for reason in ("HOST_BUSY", "HOST_UNAVAILABLE"):
            self.exchange.side_effect = native_pipe.NotSent(reason)
            self.assertEqual(runtime.run(read, "native_receipt", args), dict(pending, reason=reason))
        self.exchange.side_effect = self.peer
        for response, reason in [(dict(ok=False, error="RECEIPT_NOT_FOUND"), "RECEIPT_NOT_FOUND"),
                                 (dict(session="0"*32), "SESSION_CHANGED"),
                                 (dict(ok=False, error="RECEIPT_PENDING"), "RECEIPT_PENDING"),
                                 (dict(ok=False, error="SESSION_CHANGED", session="0"*32,
                                       requested_session=SESSION, not_executed=True), "SESSION_CHANGED"),
                                 (dict(rows=[]), "MISSING_NATIVE_RECEIPT"), (dict(id="0"*32), "NO_MATCHING_REPLY"),
                                 (dict(ok=False, error="PRIVATE_FAILURE"), "LOOKUP_FAILED")]:
            self.reply = response
            self.assertEqual(runtime.run(read, "native_receipt", args), dict(pending, reason=reason))
        self.reply = {}
        recovered = runtime.run(read, "native_receipt", args)
        self.assertEqual((recovered["state"], recovered["revision"]), ("committed", NEW_REVISION))
        self.assertEqual(recovered["receipt_id"], pending["receipt_id"])
        self.assertEqual(json.loads(read.rows(recovered["report_id"])[0]["detail"])["id"], 17)
        self.assertEqual(len(self.sent), 1)
        self.exchange.reset_mock()
        self.assertEqual(runtime.run(read, "native_receipt", args), recovered)
        self.assertEqual(dict(runtime.run(self.ctx, "execute_plan", command), reason=None), recovered)
        self.exchange.assert_not_called()

    def test_concurrent_receipt_lookup_observes_committed_state(self):
        command = self.plan(self.propose())
        self.approve(command)

        def timeout_after_dispatch(host, pid, req):
            self.peer(host, pid, req)
            raise ValueError("HOST_TIMEOUT")

        self.exchange.side_effect = timeout_after_dispatch
        pending = runtime.run(self.ctx, "execute_plan", command)
        args = {"receipt_id": pending["receipt_id"]}
        other = Project(self.ctx.root, native=PINS)

        def concurrent_lookup(host, pid, req):
            self.exchange.side_effect = self.peer
            result = runtime.run(other, "native_receipt", args)
            self.assertEqual(result["state"], "committed")
            raise ValueError("RECEIPT_PENDING")

        self.exchange.side_effect = concurrent_lookup
        result = runtime.run(self.ctx, "native_receipt", args)
        self.assertEqual(result["state"], "committed")
        self.assertEqual(result, runtime.run(other, "native_receipt", args))

    def test_rebinding_and_interruption_after_reservation(self):
        args = self.plan(self.propose())
        self.approve(args)
        self.exchange.reset_mock()
        other = Project(self.ctx.root, mode="plan_and_approve", native=["revit:101"])
        with self.assertRaisesRegex(ValueError, "HOST_NOT_PINNED"):
            runtime.run(other, "execute_plan", args)
        self.exchange.assert_not_called()
        # Simulate loss of the process between writing the intent and receiving a reply.
        self.exchange.side_effect = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            runtime.run(self.ctx, "execute_plan", args)
        reopened = Project(self.ctx.root, mode="plan_and_approve", native=PINS)
        result = runtime.run(reopened, "execute_plan", args)
        self.assertEqual(result["state"], "reconciliation_required")
        self.assertEqual(reopened.rows(result["report_id"])[0]["rule"], "NATIVE_PENDING")
        self.assertIn("Chỉ xem trước và duyệt đề xuất mới", reopened.rows(result["report_id"])[0]["detail"])
        self.exchange.assert_called_once()

    def test_aliases_resolve_registered_assets(self):
        pin = self.pin()
        def asset(obj):
            return self.ctx.put("json", obj)
        view = asset(dict(view_id=123))
        result = runtime.run(self.ctx, "revit_query", dict(**pin, filter_id=asset({"action": "selection"})))
        self.assertEqual(self.ctx.get("snapshot", result["snapshot_id"])["action"], "selection")
        for alias, action, fields in [
            ("revit_propose_elements", "wall", dict(batch_id=asset(WALL))),
            ("revit_propose_parameters", "parameter", dict(family_map_id=asset(dict(element_id=17)),
                bindings_id=asset(dict(guid=GUID, value="Khu A")))),
            ("revit_propose_export", "export", dict(views_id=view, profile_id=asset(dict(profile="default")),
                                                      format="pdf")),
            ("docs_propose_sheets", "sheet", dict(views_id=view, tag_rules_id=asset(dict(tags=[])),
                sheet_template_id=asset(dict(number="A1", title="Tầng 1", titleblock_id=5, x_mm=50, y_mm=80)))),
        ]:
            with self.subTest(alias=alias):
                result = runtime.run(self.ctx, alias, dict(**pin, **fields))
                self.assertIn("proposal_id", result)
                self.assertEqual(self.exchange.call_args.args[2]["action"], action)
        runtime.run(self.ctx, "navis_propose_test", dict(**self.pin("navisworks"), test_id=GUID))
        self.assertEqual(self.exchange.call_args.args[2]["action"], "rerun")
        with self.assertRaisesRegex(ValueError, "UNSUPPORTED_EXPORT_PROFILE"):
            runtime.run(self.ctx, "revit_propose_export",
                        dict(**pin, views_id=view, profile_id=asset(dict(profile="outside")), format="pdf"))
        self.assertFalse(self.sent)
