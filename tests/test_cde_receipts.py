"""Offline checks of receipt matching against independently read document and topic rows."""
from copy import deepcopy
import unittest

from servers.cde_receipts import reconcile


GUID = "1c485d8f-2c91-4bf9-a441-de5f2dbfc3d7"
OTHER = "9dd246de-3677-428a-a427-2432c263dcef"
STATES = {"share": "Shared", "publish": "Published", "archive": "Archived", "sync_bcf": "Shared"}


def _case(action="share"):
    bcf = action == "sync_bcf"
    common = dict(operation_id="op1", principal_id="reviewer", container_id="C1", action=action,
                  revision="A", base_etag="v1", topic_guid=GUID if bcf else None,
                  payload_sha256=("b" if bcf else "a") * 64)
    intent = dict(common, endpoint_id="demo", project_id="P1", document_sha256="a" * 64,
                  target_suitability="S1", attempt="none")
    pin = dict(endpoint_id="demo", project_id="P1", environment="sandbox", principal_id="reviewer",
               snapshot_id="s1", observed_at="2026-12-15T02:00:00Z", permissions=["read"])
    container = dict(container_id="C1", filename="model.ifc", revision="A", state=STATES[action],
                     suitability="S1", etag="v1" if bcf else "v2", sha256="a" * 64, permissions=["read"])
    topic = dict(topic_guid=GUID, topic_id="T1", container_id="C1", revision="A", etag="t1",
                 payload_sha256="b" * 64)
    receipt = dict(common, receipt_id="R1", recorded_at="2026-12-15T01:00:00Z",
                   result_etag="t1" if bcf else "v2")
    return (dict(pin=pin, containers=[dict(container, container_id="C2"), container],
                 topics=[topic] if bcf else [], receipts=[receipt]), intent)


class ReconcileTests(unittest.TestCase):
    def check_status(self, decoded, intent, expected):
        before = deepcopy((decoded, intent))
        result = reconcile(decoded, intent)
        self.assertEqual(before, (decoded, intent))
        self.assertEqual(set(result), {"status", "receipt_id", "matched_key", "issues"})
        self.assertEqual(result["status"], expected, result)
        proven = expected in ("recorded", "duplicate")
        self.assertEqual(result["receipt_id"], "R1" if proven else None)
        self.assertEqual(result["matched_key"], "op1" if proven else None)
        self.assertEqual(bool(result["issues"]), expected in ("conflict", "uncertain"))
        for issue in result["issues"]:
            self.assertEqual(set(issue), {"code", "subject", "message"})
            self.assertTrue(all(isinstance(v, str) and v.strip() for v in issue.values()))

    def test_matching_receipt_and_changed_operation_key(self):
        for action in STATES:
            for attempt in ("none", "unknown"):
                with self.subTest(action=action, attempt=attempt):
                    decoded, intent = _case(action)
                    intent["attempt"] = attempt
                    self.check_status(decoded, intent, "recorded")
                    self.check_status(decoded, dict(intent, operation_id="OP1"), "duplicate")

    def test_no_receipt_and_no_result(self):
        for action, initial in zip(STATES, ("WIP", "Shared", "Published", "Shared")):
            with self.subTest(action=action):
                decoded, intent = _case(action)
                decoded.update(receipts=[], topics=[])
                decoded["containers"][1].update(state=initial, etag="v1")
                self.check_status(decoded, intent, "clear")
                self.check_status(decoded, dict(intent, attempt="unknown"), "uncertain")

    def test_result_alone_never_proves_a_request(self):
        for action in STATES:
            with self.subTest(action=action):
                decoded, intent = _case(action)
                decoded["receipts"].clear()
                self.check_status(decoded, intent, "uncertain")
                self.check_status(decoded, dict(intent, attempt="unknown"), "uncertain")

    def test_same_key_requires_exact_request(self):
        for field, value in dict(principal_id="Reviewer", container_id="C2", revision="a",
                                 base_etag="V1", topic_guid=OTHER, payload_sha256="c" * 64).items():
            with self.subTest(field=field):
                decoded, intent = _case("sync_bcf")
                decoded["receipts"][0][field] = value
                self.check_status(decoded, intent, "conflict")
        decoded, intent = _case()
        decoded["receipts"][0]["action"] = "archive"
        self.check_status(decoded, intent, "conflict")

    def test_state_result_requires_new_etag_and_exact_readback(self):
        for action in ("share", "publish", "archive"):
            for field, value in dict(state="WIP", etag="V2", sha256="b" * 64, revision="B",
                                     suitability="S2").items():
                with self.subTest(action=action, field=field):
                    decoded, intent = _case(action)
                    decoded["containers"][1][field] = value
                    self.check_status(decoded, intent, "conflict")
                    self.check_status(decoded, dict(intent, operation_id="op2"), "conflict")
            decoded, intent = _case(action)
            decoded["containers"][1]["etag"] = decoded["receipts"][0]["result_etag"] = "v1"
            self.check_status(decoded, intent, "conflict")

    def test_bcf_topic_is_a_different_resource_from_document(self):
        decoded, intent = _case("sync_bcf")
        decoded["containers"][1]["state"] = "Published"
        decoded["topics"][0]["etag"] = decoded["receipts"][0]["result_etag"] = "v1"
        self.check_status(decoded, intent, "recorded")
        decoded["topics"].clear()
        self.check_status(decoded, intent, "conflict")

    def test_bcf_must_keep_document_version_and_suitability(self):
        for field, value in dict(state="Archived", etag="v2", sha256="b" * 64, revision="B",
                                 suitability="S2").items():
            with self.subTest(field=field):
                decoded, intent = _case("sync_bcf")
                decoded["containers"][1][field] = value
                self.check_status(decoded, intent, "conflict")

    def test_bcf_readback_must_match_every_topic_field_in_intent_and_receipt(self):
        for field, value in dict(topic_guid=OTHER, container_id="C2", revision="B",
                                 payload_sha256="a" * 64, etag="t2").items():
            with self.subTest(field=field):
                decoded, intent = _case("sync_bcf")
                decoded["topics"][0][field] = value
                self.check_status(decoded, intent, "conflict")
                if field in ("container_id", "revision", "payload_sha256"):
                    decoded["receipts"].clear()
                    self.check_status(decoded, intent, "conflict")

    def test_multiple_receipts_never_pick_first_or_latest(self):
        for change in (dict(result_etag="v3"), dict(operation_id="op2"), dict(principal_id="other"),
                       dict(container_id="C2"), dict(operation_id="op2", action="publish"),
                       dict(operation_id="op2", base_etag="v0")):
            with self.subTest(change=change):
                decoded, intent = _case()
                rows = decoded["receipts"]
                rows.append(dict(rows[0], receipt_id="R2", recorded_at="2026-12-15T01:10:00Z", **change))
                self.check_status(decoded, intent, "conflict")
                rows.reverse()
                self.check_status(decoded, intent, "conflict")

    def test_duplicate_under_reused_key(self):
        decoded, intent = _case("sync_bcf")
        rows = decoded["receipts"]
        rows.append(dict(rows[0], receipt_id="R2", topic_guid=OTHER))
        self.check_status(decoded, dict(intent, operation_id="op2"), "conflict")

    def test_previous_transition_can_supply_current_base(self):
        decoded, intent = _case("publish")
        rows = decoded["receipts"]
        rows.insert(0, dict(rows[0], operation_id="op0", receipt_id="R0", action="share",
                            base_etag="v0", result_etag="v1"))
        self.check_status(decoded, intent, "recorded")
        rows.pop()
        decoded["containers"][1].update(state="Shared", etag="v1")
        self.check_status(decoded, intent, "clear")

    def test_unrelated_history_and_other_topics_are_ignored(self):
        decoded, intent = _case("sync_bcf")
        rows = decoded["receipts"]
        rows.insert(0, dict(rows[0], receipt_id="R2", operation_id="op2", topic_guid=OTHER))
        decoded["topics"].insert(0, dict(decoded["topics"][0], topic_id="T2", topic_guid=OTHER))
        self.check_status(decoded, intent, "recorded")
        decoded, intent = _case()
        rows = decoded["receipts"]
        rows.insert(0, dict(rows[0], operation_id="op2", receipt_id="R2", revision="old", base_etag="v0"))
        self.check_status(decoded, intent, "recorded")
