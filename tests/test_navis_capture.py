"""Synthetic Navisworks callback and offline replay. No host or transport."""
from copy import deepcopy
import json
import unittest
from unittest.mock import Mock
from uuid import UUID

from servers.native import _evidence
from servers.navis_capture import collect, decode


PIN = dict(host="navisworks", pid=1234, document_id="navisworks_1234_" + "a" * 32, revision="b" * 64)
TEST, MODEL, SOURCE, A, B = [str(UUID(int=i)) for i in range(10, 15)]
LAST = "2026-01-02T10:20:30.1234567+07:00"
KEYS = dict(models="rep_" + "a" * 24, tests="rep_" + "b" * 24, results="rep_" + "c" * 24)


def fixture(count=4):
    model = dict(model_id=MODEL, source_id=SOURCE, name="Mẫu", units="Meters", total=1, truncated=False)
    test = dict(test_id=TEST, name="A", type="Hard", status="Complete", last_run=LAST,
                document_units="Millimeters", top_level_items=int(bool(count)), tolerance_raw=0.05,
                origin="saved", truncated=False)
    other = dict(test, test_id=A, status="New", last_run="", top_level_items=0, total=2)
    statuses = ("New", "Approved", "Resolved", "Active", "Reviewed")
    hits = [dict(result_id=str(UUID(int=26+i)), name="Mẫu", status=statuses[i % 5], test_status="Complete",
                 item_a=A, item_b=B, distance_raw=-0.012, document_units="Millimeters",
                 origin="saved", truncated=False) for i in range(count)]
    return dict(models=[model], tests=[other, dict(test, total=2)],
                results=[dict(test, returned=count, test_id=TEST.upper()), *hits])


class Capture(unittest.TestCase):
    def setUp(self):
        self.data = fixture()
        self.calls = []
        self.responses = {}
        self.final_pin = PIN

    def hub(self, name, args):
        self.calls.append((name, args))
        if name == "native_status":
            self.assertEqual(args, dict(host="navisworks"))
            return dict(PIN if len(self.calls) == 1 else self.final_pin, protocol_version=2)
        if name == "navis_read":
            action = args["query"]["action"]
            query = dict(action=action)
            if action == "results":
                query.update(test_id=TEST, limit=199)
            self.assertEqual(args, dict(document_id=PIN["document_id"], revision=PIN["revision"], query=query))
            rows = self.data[action]
            parts = list(_evidence("navisworks", action, rows))
            if action == "results" and len(parts) > 1:
                # Force a split within a JSON object.
                parts[1]["detail"] = parts[1]["detail"][:-1].ljust(480)
                parts.insert(2, dict(parts[1], detail="}"))
            self.responses = {KEYS[action]: parts}
            return dict(report_id=KEYS[action], count=len(rows) - int(action == "results"))
        self.assertEqual(name, "read_report")
        self.assertEqual(set(args), {"report_id", "cursor", "limit"})
        key = args["report_id"]
        self.assertIn(key, self.responses)
        parts = self.responses[key]
        start = 0 if args["cursor"] is None else int(args["cursor"])
        stop = start + args["limit"]
        return dict(rows=parts[start:stop], next_cursor=str(stop) if stop < len(parts) else None)

    def test_roundtrip_and_read_only_sequence(self):
        capture = collect(self.hub, PIN, TEST, LAST, page_size=2)
        self.assertEqual([name for name, args in self.calls],
                         ["native_status", "navis_read", "read_report", "navis_read", "read_report",
                          "navis_read", "read_report", "read_report", "read_report", "native_status"])
        self.assertEqual([args["cursor"] for name, args in self.calls if name == "read_report"],
                         [None, None, None, "2", "4"])
        self.assertEqual(set(capture), {"pin", *KEYS})
        self.assertEqual(capture["pin"], PIN)
        self.assertEqual(decode(json.loads(json.dumps(capture)), TEST.upper(), LAST), self.data)

    def test_counts_and_all_saved_statuses(self):
        for count in (0, 1, 100, 101, 199):
            with self.subTest(count=count):
                self.data = fixture(count)
                capture = collect(self.hub, PIN, TEST, LAST)
                self.assertEqual(capture["results"]["report"]["count"], count)
                self.assertEqual(decode(capture, TEST, LAST), self.data)

    def test_status_handshake_preserves_offline_pin_and_rejects_old_hub(self):
        status = dict(PIN, protocol_version=2)
        capture = collect(self.hub, status, TEST, LAST)
        self.assertEqual(capture["pin"], PIN)
        self.assertEqual(status["protocol_version"], 2)
        for version in (None, 1, 3):
            callback = Mock(return_value=PIN if version is None else dict(PIN, protocol_version=version))
            with self.assertRaisesRegex(ValueError, "UNSUPPORTED_PROTOCOL" if version == 3 else "ADDIN_OUTDATED"):
                collect(callback, status, TEST, LAST)
            callback.assert_called_once_with("native_status", dict(host="navisworks"))

    def test_invalid_inputs_never_call(self):
        call = Mock()
        for changes in (dict(host="revit"), dict(pid=True), dict(pid=1235), dict(document_id="bad"),
                        dict(revision="abc"), dict(extra=1)):
            with self.assertRaises(ValueError):
                collect(call, dict(PIN, **changes), TEST, LAST)
        for size in (0, 101, True, 1.5):
            with self.assertRaises(ValueError):
                collect(call, PIN, TEST, LAST, page_size=size)
        for test, last in (("bad", LAST), (TEST, ""), (TEST, LAST[:13]), (str(UUID(int=0)), LAST)):
            with self.assertRaises(ValueError):
                collect(call, PIN, test, last)
        call.assert_not_called()

    def test_pin_changed_before_or_after(self):
        for changed in (dict(PIN, revision="0"*64), dict(PIN, document_id="navisworks_1234_"+"f"*32)):
            with self.assertRaisesRegex(ValueError, "NAVIS_PIN_CHANGED"):
                collect(self.hub, changed, TEST, LAST)
            self.assertEqual(len(self.calls), 1)
            self.calls.clear()
            self.final_pin = changed
            with self.assertRaisesRegex(ValueError, "NAVIS_PIN_CHANGED"):
                collect(self.hub, PIN, TEST, LAST)
            self.assertEqual(self.calls[-1][0], "native_status")
            self.calls.clear()

    def test_no_results_read_on_wrong_test_or_last_run(self):
        for test, last in ((B, LAST), (TEST, LAST.replace("67+", "68+"))):
            with self.assertRaisesRegex(ValueError, "WRONG_SAVED_TEST"):
                collect(self.hub, PIN, test, last)
            self.assertNotIn(KEYS["results"], self.responses)

    def test_repeated_cursor_aborts_without_retry(self):
        def stuck(name, args):
            page = self.hub(name, args)
            if name == "read_report" and args["report_id"] == KEYS["results"]:
                page["next_cursor"] = "1"
            return page

        with self.assertRaisesRegex(ValueError, "INVALID_CURSOR"):
            collect(stuck, PIN, TEST, LAST, page_size=1)
        self.assertEqual(self.calls[-1][1]["cursor"], "1")

    def test_transport_error_stops_immediately(self):
        def timeout(name, args):
            page = self.hub(name, args)
            if name == "read_report":
                raise TimeoutError()
            return page

        with self.assertRaises(TimeoutError):
            collect(timeout, PIN, TEST, LAST)
        self.assertEqual([name for name, args in self.calls], ["native_status", "navis_read", "read_report"])

    def test_snapshot_does_not_alias_input_or_callback(self):
        original = PIN.copy()
        capture = collect(self.hub, original, TEST, LAST)
        original.clear()
        self.responses[KEYS["results"]][0].clear()
        self.assertEqual(decode(capture, TEST, LAST), self.data)

    def test_inventory_and_summary_validation(self):
        for key, i, change in (
            ("models", 0, dict(total=True)), ("models", 0, dict(source_id="")),
            ("tests", 0, dict(total=1)), ("tests", 0, dict(test_id=TEST.upper())),
            ("tests", 1, dict(origin="preview")), ("tests", 0, dict(truncated=True)),
            ("results", 0, dict(returned=3)), ("results", 0, dict(top_level_items=True)),
            ("results", 1, dict(origin="rerun")), ("results", 1, dict(test_status="Old")),
            ("results", 2, dict(result_id=str(UUID(int=26)).upper())),
            ("results", 1, dict(item_a="")), ("results", 1, dict(distance_raw=False)),
            ("results", 1, dict(status="Unknown")), ("results", 1, dict(document_units="Meters")),
            ("results", 2, dict(truncated=True)),
        ):
            with self.subTest(key=key, change=change), self.assertRaises(ValueError):
                self.data = fixture()
                self.data[key][i].update(change)
                collect(self.hub, PIN, TEST, LAST)

    def test_each_summary_field_is_bound(self):
        for field, value in dict(test_id=A, name="B", status="Old", type="Clearance",
                                 tolerance_raw=1, document_units="Meters", top_level_items=2,
                                 last_run=LAST.replace("67+", "68+"), truncated=True, origin="rerun").items():
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.data = fixture()
                self.data["results"][0][field] = value
                collect(self.hub, PIN, TEST, LAST)

    def test_replay_rechecks_envelopes_fragments_and_cursors(self):
        capture = collect(self.hub, PIN, TEST, LAST, page_size=1)
        for target, changes in (
            ("report", dict(count=200)), ("report", dict(count=4.0)), ("report", dict(report_id="bad")),
            ("report", dict(report_id=KEYS["models"])), ("page", dict(next_cursor=None)),
            ("page", dict(next_cursor="2")), ("page", dict(next_cursor="")), ("page", dict(rows=[])),
            ("row", dict(outcome="pass")), ("row", dict(rule="models")), ("row", dict(detail="x"*481)),
            ("row", dict(detail='{"a":1,"a":2}')), ("row", dict(subject="navisworks-2")),
        ):
            modified = deepcopy(capture)
            bundle = modified["results"]
            page = bundle["pages"][0]
            dict(report=bundle["report"], page=page, row=page["rows"][0])[target].update(changes)
            with self.subTest(target=target, changes=changes), self.assertRaises(ValueError):
                decode(modified, TEST, LAST)
        for index in (0, 1, 2, -1):
            modified = deepcopy(capture)
            modified["results"]["pages"].pop(index)
            with self.assertRaises(ValueError):
                decode(modified, TEST, LAST)


if __name__ == "__main__":
    unittest.main()
