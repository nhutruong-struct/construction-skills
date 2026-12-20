"""Synthetic, in-memory CDE pages only."""
from copy import deepcopy
import json
import unittest
from unittest.mock import Mock
from uuid import UUID

from servers.cde_capture import collect, decode, validate_intent


PIN = dict(environment="sandbox", endpoint_id="DEMO", project_id="P", principal_id="Reader",
           snapshot_id="s1", observed_at="2024-02-29T12:00:00Z", permissions=["read", "share"])
GUID = str(UUID(int=15))
INTENT = dict(endpoint_id="DEMO", project_id="P", principal_id="Reader", operation_id="O",
              container_id="C0", revision="B", base_etag="v2", document_sha256="a" * 64,
              payload_sha256="a" * 64, topic_guid=None, target_suitability="S1", attempt="none",
              action="share")


def fixture(count=2):
    containers = [dict(container_id=f"C{i}", filename=f"Plan.{i}.ifc", revision="B", etag="v2",
                       state=("WIP", "Shared", "Published", "Archived")[i % 4], suitability="S1",
                       sha256="a" * 64, permissions=["read", "publish"]) for i in range(count)]
    topics = [dict(topic_guid=str(UUID(int=i + 15)), topic_id=f"T{i}", container_id=f"C{i}",
                   revision="A", etag="v1", payload_sha256="b" * 64) for i in range(count)]
    receipts = [dict(receipt_id=f"R{i}", operation_id="O", principal_id="Other", action="sync_bcf",
                     container_id=f"C{i}", revision="A", base_etag="v0", result_etag="v1",
                     topic_guid=t["topic_guid"], payload_sha256=t["payload_sha256"],
                     recorded_at="2024-02-29T11:59:59Z") for i, t in enumerate(topics)]
    return dict(containers=containers, topics=topics, receipts=receipts)


class Intent(unittest.TestCase):
    def test_supported_actions_and_attempts(self):
        for attempt in ("none", "unknown"):
            for action in ("share", "publish", "archive", "sync_bcf"):
                intent = dict(INTENT, attempt=attempt, action=action, container_id="c" * 64)
                if action == "sync_bcf":
                    intent.update(topic_guid=GUID, payload_sha256="b" * 64)
                self.assertIsNone(validate_intent(intent))

    def test_exact_fields_and_codes(self):
        for key in INTENT:
            missing = INTENT.copy()
            del missing[key]
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "CDE_INVALID_FIELDS"):
                validate_intent(missing)
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_intent(dict(INTENT, **{key: []}))
        for invalid in ("", "a" * 65, "-a", "Đ1", "a..b", "a/b", "a\\b", "https://demo", "a\n", True):
            with self.subTest(code=invalid), self.assertRaisesRegex(ValueError, "CDE_INVALID_CODE"):
                validate_intent(dict(INTENT, endpoint_id=invalid))

    def test_action_payload_and_topic_binding(self):
        for changes in (dict(action="read"), dict(attempt="retry"), dict(token="x"), dict(topic_guid=GUID),
                        dict(payload_sha256="b" * 64), dict(document_sha256="A" * 64), dict(action="sync_bcf")):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_intent(dict(INTENT, **changes))
        for guid in (str(UUID(int=0)), GUID.upper(), GUID.replace("-", ""), "{" + GUID + "}", None, 1):
            with self.subTest(guid=guid), self.assertRaisesRegex(ValueError, "CDE_INVALID_GUID"):
                validate_intent(dict(INTENT, action="sync_bcf", topic_guid=guid))


class Capture(unittest.TestCase):
    def setUp(self):
        self.data = fixture()
        self.calls = []
        self.status = deepcopy(PIN)

    def get(self, resource, params):
        self.calls.append((resource, params))
        if resource == "status":
            return self.status
        start = int(params["cursor"] or 0)
        end = start + params["limit"]
        rows = self.data[resource]
        return dict(resource=resource, snapshot_id=PIN["snapshot_id"], total=len(rows),
                    rows=rows[start:end], next_cursor=str(end) if end < len(rows) else None)

    def test_only_reads_and_roundtrip(self):
        capture = collect(self.get, PIN, page_size=1)
        reads = [(resource, dict(snapshot_id="s1", cursor=cursor, limit=1))
                 for resource in ("containers", "topics", "receipts") for cursor in (None, "1")]
        self.assertEqual(self.calls, [("status", {}), *reads, ("status", {})])
        self.assertEqual(decode(json.loads(json.dumps(capture))), dict(self.data, pin=PIN))
        # Both historical receipts for operation O must reach reconciliation.
        self.assertEqual([r["operation_id"] for r in decode(capture)["receipts"]], ["O", "O"])

    def test_limits_and_empty_collections(self):
        for count in (0, 1, 100, 101, 500):
            self.data = fixture(count)
            capture = collect(self.get, PIN)
            for resource in self.data:
                self.assertEqual(len(capture[resource]), max(1, (count + 99) // 100))
            self.assertEqual(decode(capture), dict(self.data, pin=PIN))
        self.data = fixture(501)
        self.calls.clear()
        with self.assertRaisesRegex(ValueError, "CDE_INVALID_TOTAL"):
            collect(self.get, PIN)
        self.assertEqual(len(self.calls), 2)

    def test_input_and_output_are_independent(self):
        pin = deepcopy(PIN)
        capture = collect(self.get, pin)
        pin["permissions"].clear()
        self.status.clear()
        self.data["containers"][0]["permissions"].clear()
        decoded = decode(capture)
        decoded["pin"]["permissions"].clear()
        decoded["containers"][0]["permissions"].clear()
        self.assertEqual(decode(capture), dict(fixture(), pin=PIN))

    def test_no_get_on_invalid_arguments(self):
        get = Mock()
        for limit in (False, True, 0, 101, 1.5, None):
            with self.assertRaisesRegex(ValueError, "CDE_INVALID_LIMIT"):
                collect(get, PIN, page_size=limit)
        with self.assertRaisesRegex(ValueError, "CDE_INVALID_CALLBACK"):
            collect(None, PIN)
        for change in (dict(environment="production"), dict(project_id=""), dict(snapshot_id=[]),
                       dict(endpoint_id="a..b"), dict(principal_id=None), dict(url="x")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                collect(get, dict(PIN, **change))
        get.assert_not_called()

    def test_read_required_at_both_levels(self):
        for permissions in ([], ["publish"], ["read", "read"], ["read", "admin"], ["read", []], "read"):
            self.calls.clear()
            with self.subTest(permissions=permissions), self.assertRaises(ValueError):
                collect(self.get, dict(PIN, permissions=permissions))
            self.assertFalse(self.calls)
            self.data["containers"][0]["permissions"] = permissions
            with self.assertRaises(ValueError):
                collect(self.get, PIN, page_size=1)
            self.assertEqual([r for r, _ in self.calls], ["status", "containers"])

    def test_status_binds_all_fields_at_both_ends(self):
        def changed_at_end(resource, params):
            result = self.get(resource, params)
            return PIN if len(self.calls) == 1 else result

        for field, other in dict(environment="production", endpoint_id="demo", principal_id="Other",
                                 project_id="Q", snapshot_id="s2", permissions=["read"],
                                 observed_at="2024-02-29T12:00:01Z").items():
            self.status = dict(PIN, **{field: other})
            for callback, count in ((self.get, 1), (changed_at_end, 5)):
                self.calls.clear()
                with self.subTest(field=field, count=count), self.assertRaises(ValueError):
                    collect(callback, PIN)
                self.assertEqual(len(self.calls), count)
                self.assertEqual(self.calls[-1], ("status", {}))

    def test_callback_failure_is_redacted_and_not_retried(self):
        def failed(resource, params):
            result = self.get(resource, params)
            if len(self.calls) == stop:
                raise TimeoutError("sensitive details")
            return result

        for stop in range(1, 6):
            self.calls.clear()
            with self.assertRaisesRegex(ValueError, "^CDE_GET_FAILED$"):
                collect(failed, PIN)
            self.assertEqual(len(self.calls), stop)

    def test_cursor_loop_and_limit_stop_before_next_read(self):
        def stuck(resource, params):
            result = self.get(resource, params)
            if resource == "containers" and params["cursor"] == "2":
                result["next_cursor"] = "1"
            return result

        self.data = fixture(4)
        with self.assertRaisesRegex(ValueError, "CDE_CURSOR_LOOP"):
            collect(stuck, PIN, page_size=1)
        self.assertEqual(len(self.calls), 4)
        self.assertEqual(self.calls[-1][1]["cursor"], "2")
        self.calls.clear()
        with self.assertRaisesRegex(ValueError, "CDE_INVALID_PAGE"):
            collect(lambda r, p: self.get(r, dict(p, limit=2)), PIN, page_size=1)
        self.assertEqual(len(self.calls), 2)

    def test_replay_checks_each_page(self):
        original = collect(self.get, PIN, page_size=1)
        for index, change in ((0, dict(resource="topics")), (1, dict(snapshot_id="s2")),
                              (0, dict(rows=[])), (0, dict(rows={})), (0, dict(next_cursor=None)),
                              (0, dict(next_cursor="a..b")), (1, dict(next_cursor="3")),
                              (1, dict(total=3)), (0, dict(total=True)), (0, dict(total=2.0)),
                              (0, dict(extra="x")), (0, dict(rows=fixture(101)["containers"], total=101))):
            capture = deepcopy(original)
            capture["containers"][index].update(change)
            with self.subTest(index=index, changed=list(change)), self.assertRaises(ValueError):
                decode(capture)
        for pages in (None, (), [], original["topics"][:1], original["topics"][1:], original["topics"] * 2):
            with self.assertRaises(ValueError):
                decode(dict(original, topics=pages))
        with self.assertRaises(ValueError):
            decode(dict(original, extra=[]))

    def test_replay_rejects_duplicate_keys_across_pages(self):
        original = collect(self.get, PIN, page_size=1)
        for resource, key in (("containers", "container_id"), ("topics", "topic_id"),
                              ("topics", "topic_guid"), ("receipts", "receipt_id")):
            capture = deepcopy(original)
            first, second = capture[resource]
            second["rows"][0][key] = first["rows"][0][key]
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "CDE_DUPLICATE_KEY"):
                decode(capture)

    def test_invalid_rows_abort_immediately(self):
        for resource, changes in (
            ("containers", dict(filename="file")), ("containers", dict(filename="file.")),
            ("containers", dict(filename="../file.ifc")), ("containers", dict(state="shared")),
            ("containers", dict(sha256="F" * 64)), ("containers", dict(permissions=[])),
            ("topics", dict(container_id="c0")), ("topics", dict(topic_guid=GUID.upper())),
            ("topics", dict(topic_id=True)), ("topics", dict(payload_sha256="a" * 63)),
            ("receipts", dict(container_id="Z")), ("receipts", dict(action="share")),
            ("receipts", dict(action="write")), ("receipts", dict(topic_guid=None)),
            ("receipts", dict(recorded_at="2024-02-29T12:00:01Z")),
        ):
            self.calls.clear()
            self.data = fixture()
            self.data[resource][0].update(changes)
            with self.subTest(resource=resource, changes=changes), self.assertRaises(ValueError):
                collect(self.get, PIN, page_size=1)
            self.assertEqual(self.calls[-1][0], resource)
            self.assertIsNone(self.calls[-1][1]["cursor"])

    def test_receipt_at_observation_and_utc_syntax(self):
        self.data["receipts"][0].update(action="archive", topic_guid=None, recorded_at=PIN["observed_at"])
        capture = collect(self.get, PIN)
        self.assertEqual(decode(capture)["receipts"], self.data["receipts"])
        for value in ("2023-02-29T00:00:00Z", "2024-01-01 00:00:00Z", "2024-02-29T12:00:00+00:00",
                      "2024-01-01T00:00:00.000Z", "2024-01-01T00:00:60Z", 1, None):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "CDE_INVALID_UTC"):
                decode(dict(capture, pin=dict(PIN, observed_at=value)))
            capture["receipts"][0]["rows"][0]["recorded_at"] = value
            with self.assertRaisesRegex(ValueError, "CDE_INVALID_UTC"):
                decode(capture)

    def test_fields_are_mandatory_and_closed(self):
        capture = collect(self.get, PIN)
        for resource in self.data:
            row = capture[resource][0]["rows"][0]
            for field in list(row):
                value = row.pop(field)
                with self.subTest(resource=resource, missing=field), self.assertRaises(ValueError):
                    decode(capture)
                row[field] = value
            row["url"] = "x"
            with self.assertRaisesRegex(ValueError, "CDE_INVALID_FIELDS"):
                decode(capture)
            del row["url"]


if __name__ == "__main__":
    unittest.main()
