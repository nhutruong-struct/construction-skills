"""Capture three saved Navisworks reports through an injected, read-only Hub callback.

Replay validates the evidence structure. Only the collecting Hub can authenticate
its cursors and bind the responses to a session. Pages have no report ID of their own.
"""
from copy import deepcopy
from datetime import datetime
import json
from math import isfinite
import re

from servers.native_pipe import verify_protocol
from servers.storage import check
from servers.verify_navis import _CHUNK, _HEADER, _LEAF, _complete_pages, _guid, _record, _saved, _unique_fields


_ACTIONS = ("models", "tests", "results")
_TEST = _HEADER.replace("returned", "total")
RESULT_STATUSES = ("New", "Active", "Reviewed", "Approved", "Resolved")


def _pin(pin):
    _record(pin, "host pid document_id revision")
    pid = pin["pid"]
    check(pin["host"] == "navisworks" and type(pid) is int and 1 <= pid <= 2147483647
          and isinstance(pin["document_id"], str)
          and re.fullmatch(f"navisworks_{pid}_[0-9a-f]{{32}}", pin["document_id"])
          and isinstance(pin["revision"], str) and re.fullmatch("[0-9a-f]{64}", pin["revision"]),
          "INVALID_NAVIS_PIN")
    return pin.copy()


def _live_pin(status):
    # Recorded captures keep their four identity fields. Only a live Hub adds the wire version.
    check(isinstance(status, dict), "INVALID_NAVIS_PIN")
    status = status.copy()
    verify_protocol(status.pop("protocol_version", None))
    return _pin(status)


def validate_last_run(value):
    check(isinstance(value, str) and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
        r"(?:\.[0-9]{1,7})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])?", value),
        "INVALID_LAST_RUN")
    try:
        datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("INVALID_LAST_RUN") from None


def _rows(action, report, pages, report_ids, page_size):
    _record(report, "report_id count")
    key, count = report["report_id"], report["count"]
    check(isinstance(key, str) and re.fullmatch("rep_[0-9a-f]{24}", key)
          and key not in report_ids, "INVALID_REPORT_ID")
    report_ids.add(key)
    check(type(count) is int and 0 <= count <= 200, "INVALID_REPORT_COUNT")
    expected = count + int(action == "results")
    check(1 <= expected <= 200, "INVALID_REPORT_COUNT")

    # A native row takes at most two fragments. Validate while paging so a
    # malformed response or cursor cycle cannot trigger unbounded requests.
    records, cursors = [], set()
    finished = False
    for page in _complete_pages(pages):
        check(not finished, "INVALID_PAGE_ORDER")
        parts, cursor = page["rows"], page["next_cursor"]
        check(isinstance(parts, list) and 1 <= len(parts) <= page_size, "INVALID_PAGE")
        finished = cursor is None
        if not finished:
            check(isinstance(cursor, str) and 1 <= len(cursor) <= 1024 and cursor.isprintable()
                  and cursor.strip() == cursor and cursor not in cursors, "INVALID_CURSOR")
            cursors.add(cursor)
        for part in parts:
            _record(part, "subject rule outcome detail")
            detail = part["detail"]
            check(part["rule"] == action and part["outcome"] == "info"
                  and isinstance(detail, str) and 1 <= len(detail) <= _CHUNK, "INVALID_EVIDENCE")
            if part["subject"] == f"navisworks-{len(records) + 1}":
                check(len(records) < expected, "REPORT_COUNT_MISMATCH")
                records.append(detail)
            elif records and part["subject"] == f"navisworks-{len(records)}" and len(records[-1]) == _CHUNK:
                records[-1] += detail
            else:
                raise ValueError("INVALID_SUBJECT_ORDER")
    check(finished, "MISSING_PAGE")
    check(len(records) == expected, "REPORT_COUNT_MISMATCH")
    try:
        return [json.loads(raw, object_pairs_hook=_unique_fields) for raw in records]
    except (ValueError, RecursionError):
        raise ValueError("INVALID_EVIDENCE_JSON") from None


def _number(value):
    check(type(value) is int or (type(value) is float and isfinite(value)), "INVALID_RAW_NUMBER")


def _test(row):
    _saved(row)
    _number(row["tolerance_raw"])
    check(type(row["top_level_items"]) is int and row["top_level_items"] >= 0, "INVALID_TOP_LEVEL_ITEMS")
    check(all(isinstance(row[k], str) and row[k].isalpha() for k in ("type", "status")), "INVALID_TEST")
    if row["last_run"] != "":
        validate_last_run(row["last_run"])


def _inventory(action, rows, target, last_run):
    models = action == "models"
    seen = set()
    selected = None
    for row in rows:
        _record(row, "model_id source_id name units total truncated" if models else _TEST)
        check(type(row["total"]) is int and row["total"] == len(rows)
              and row["truncated"] is False, "INCOMPLETE_INVENTORY")
        guid = _guid(row["model_id" if models else "test_id"])
        check(guid not in seen, "DUPLICATE_INVENTORY_ID")
        seen.add(guid)
        if models:
            _guid(row["source_id"])
            check(isinstance(row["units"], str) and row["units"].isalpha()
                  and isinstance(row["name"], str) and len(row["name"]) <= 48
                  and "/" not in row["name"] and "\\" not in row["name"], "INVALID_MODEL")
        else:
            _test(row)
            check(row["document_units"] == rows[0]["document_units"], "MIXED_DOCUMENT_UNITS")
            if guid == target:
                selected = row
    if not models:
        check(selected is not None and selected["last_run"] == last_run, "WRONG_SAVED_TEST")
    return selected


def _results(rows, selected):
    header = rows[0]
    _record(header, _HEADER)
    _test(header)
    check(_guid(header["test_id"]) == _guid(selected["test_id"])
          and all(header[k] == selected[k] for k in selected if k not in ("test_id", "total")),
          "SAVED_TEST_CHANGED")
    check(type(header["returned"]) is int and header["returned"] == len(rows) - 1
          and (header["top_level_items"] or not header["returned"]), "RESULT_COUNT_MISMATCH")
    seen = set()
    for row in rows[1:]:
        _record(row, _LEAF)
        _saved(row)
        check(row["test_status"] == header["status"] and row["document_units"] == header["document_units"],
              "MIXED_RESULTS")
        check(row["status"] in RESULT_STATUSES, "VERIFY_RESULT_STATUS")
        key = _guid(row["result_id"])
        check(key not in seen, "DUPLICATE_RESULT")
        seen.add(key)
        _guid(row["item_a"])
        _guid(row["item_b"])
        _number(row["distance_raw"])


def _fetch(call, bundle, page_size):
    cursor = None
    while True:
        args = dict(report_id=bundle["report"]["report_id"], cursor=cursor, limit=page_size)
        page = deepcopy(call("read_report", args))
        bundle["pages"].append(page)
        yield page  # _rows checks the page and cursor before the next call
        cursor = page["next_cursor"]
        if cursor is None:
            return


def _process(capture, test_id, last_run, call=None, page_size=100):
    target = _guid(test_id)
    validate_last_run(last_run)
    pin = _pin(capture["pin"])
    if call is not None:
        capture["pin"] = pin
        check(_live_pin(call("native_status", dict(host="navisworks"))) == pin, "NAVIS_PIN_CHANGED")
    decoded, report_ids, selected = {}, set(), None
    for action in _ACTIONS:
        if call is not None:
            query = dict(action=action)
            if action == "results":
                query.update(test_id=test_id, limit=199)
            args = dict(document_id=pin["document_id"], revision=pin["revision"], query=query)
            report = deepcopy(call("navis_read", args))
            capture[action] = dict(report=report, pages=[])
            pages = _fetch(call, capture[action], page_size)
        else:
            bundle = capture[action]
            _record(bundle, "report pages")
            report, pages = bundle["report"], bundle["pages"]
            check(isinstance(pages, list), "INVALID_PAGES")
        rows = _rows(action, report, pages, report_ids, page_size)
        if action == "results":
            _results(rows, selected)
        else:
            selected = _inventory(action, rows, target, last_run)
        decoded[action] = rows
    if call is not None:
        check(_live_pin(call("native_status", dict(host="navisworks"))) == pin, "NAVIS_PIN_CHANGED")
    return decoded


def collect(call, pin, test_id, last_run, *, page_size=100) -> dict:
    """Read one previously identified saved test. Never retry or request a rerun."""
    check(callable(call), "INVALID_CALLBACK")
    check(type(page_size) is int and 1 <= page_size <= 100, "BAD_LIMIT")
    if isinstance(pin, dict) and "protocol_version" in pin:
        pin = _live_pin(pin)
    capture = dict(pin=pin)
    _process(capture, test_id, last_run, call, page_size)
    return capture


def decode(capture, test_id, last_run) -> dict:
    """Recheck saved pages offline. Preserve the raw summary and every leaf."""
    _record(capture, "pin models tests results")
    return _process(capture, test_id, last_run)
