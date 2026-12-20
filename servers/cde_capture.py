"""Read one pinned sandbox snapshot through a callback, or replay its pages offline.

Inputs are parsed JSON values. The JSON reader must reject duplicate object
members before constructing dictionaries. Replay cannot authenticate a source.
"""
from copy import deepcopy
from datetime import datetime
import re

from servers.storage import check


_RESOURCES = ("containers", "topics", "receipts")
_KEYS = {"containers": ("container_id",), "topics": ("topic_guid", "topic_id"),
         "receipts": ("receipt_id",)}
_ACTIONS = ("share", "publish", "archive", "sync_bcf")
_STATES = ("WIP", "Shared", "Published", "Archived")


def _code(value):
    check(type(value) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value)
          and ".." not in value, "CDE_INVALID_CODE")


def _record(value, fields, codes=""):
    check(type(value) is dict and all(type(k) is str for k in value)
          and value.keys() == set(fields.split() + codes.split()), "CDE_INVALID_FIELDS")
    for field in codes.split():
        _code(value[field])


def _utc(value):
    check(type(value) is str and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value), "CDE_INVALID_UTC")
    try:
        datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("CDE_INVALID_UTC") from None


def _guid(value):
    check(type(value) is str and re.fullmatch(
        r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", value)
        and value != "00000000-0000-0000-0000-000000000000", "CDE_INVALID_GUID")


def _digest(value):
    check(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value), "CDE_INVALID_DIGEST")


def _permissions(values):
    check(type(values) is list and len(values) <= 1 + len(_ACTIONS)
          and all(type(v) is str and v in ("read", *_ACTIONS) for v in values)
          and len(values) == len(set(values)), "CDE_INVALID_PERMISSIONS")
    check("read" in values, "CDE_READ_DENIED")


def _pin(value):
    _record(value, "environment observed_at permissions", "endpoint_id project_id principal_id snapshot_id")
    check(type(value["environment"]) is str and value["environment"] == "sandbox", "CDE_INVALID_ENVIRONMENT")
    _utc(value["observed_at"])
    _permissions(value["permissions"])
    return deepcopy(value)


def _operation(value):
    action = value["action"]
    check(type(action) is str and action in _ACTIONS, "CDE_INVALID_ACTION")
    if action == "sync_bcf":
        _guid(value["topic_guid"])
    else:
        check(value["topic_guid"] is None, "CDE_UNEXPECTED_GUID")
    _digest(value["payload_sha256"])


def validate_intent(intent) -> None:
    """Check a review request without implying permission to perform it."""
    _record(intent, "action document_sha256 payload_sha256 topic_guid attempt",
            "endpoint_id project_id principal_id operation_id container_id revision base_etag target_suitability")
    _operation(intent)
    _digest(intent["document_sha256"])
    check(type(intent["attempt"]) is str and intent["attempt"] in ("none", "unknown"), "CDE_INVALID_ATTEMPT")
    if intent["action"] != "sync_bcf":
        check(intent["document_sha256"] == intent["payload_sha256"], "CDE_PAYLOAD_MISMATCH")


def _row(resource, row, container_ids, observed_at):
    if resource == "containers":
        _record(row, "state sha256 permissions", "container_id filename revision etag suitability")
        _permissions(row["permissions"])
        check("." in row["filename"] and not row["filename"].endswith("."), "CDE_INVALID_FILENAME")
        check(type(row["state"]) is str and row["state"] in _STATES, "CDE_INVALID_STATE")
        _digest(row["sha256"])
        return
    if resource == "topics":
        _record(row, "topic_guid payload_sha256", "topic_id container_id revision etag")
        _guid(row["topic_guid"])
        _digest(row["payload_sha256"])
    else:
        _record(row, "action topic_guid payload_sha256 recorded_at",
                "receipt_id operation_id principal_id container_id revision base_etag result_etag")
        _operation(row)
        _utc(row["recorded_at"])
        check(row["recorded_at"] <= observed_at, "CDE_FUTURE_RECEIPT")
    # Historical entries can have different revisions, ETags or principals.
    check(row["container_id"] in container_ids, "CDE_UNKNOWN_CONTAINER")


def _rows(resource, pages, pin, container_ids, limit):
    rows, cursors = [], set()
    seen = {key: set() for key in _KEYS[resource]}
    total = None
    finished = False
    for page in pages:
        check(not finished, "CDE_EXTRA_PAGE")
        _record(page, "total rows next_cursor", "resource snapshot_id")
        check(page["resource"] == resource, "CDE_WRONG_RESOURCE")
        check(page["snapshot_id"] == pin["snapshot_id"], "CDE_SNAPSHOT_CHANGED")
        count, batch, cursor = page["total"], page["rows"], page["next_cursor"]
        check(type(count) is int and 0 <= count <= 500 and total in (None, count), "CDE_INVALID_TOTAL")
        total = count
        check(type(batch) is list and len(batch) <= limit and (batch or not total), "CDE_INVALID_PAGE")
        finished = cursor is None
        if not finished:
            _code(cursor)
            check(cursor not in cursors, "CDE_CURSOR_LOOP")
            cursors.add(cursor)
        received = len(rows) + len(batch)
        check(received <= total and finished == (received == total), "CDE_COUNT_MISMATCH")
        for row in batch:
            _row(resource, row, container_ids, pin["observed_at"])
            for key, ids in seen.items():
                check(row[key] not in ids, "CDE_DUPLICATE_KEY")
                ids.add(row[key])
        rows.extend(deepcopy(batch))
    check(finished, "CDE_MISSING_PAGE")
    return rows


def _get(get, resource, params):
    try:
        return get(resource, params)
    except Exception:
        # Do not propagate transport details or retry an uncertain response.
        raise ValueError("CDE_GET_FAILED") from None


def _fetch(get, resource, snapshot_id, limit, saved):
    cursor = None
    while True:
        page = _get(get, resource, dict(snapshot_id=snapshot_id, cursor=cursor, limit=limit))
        yield page  # Confirm the entire page before saving or requesting more.
        saved.append(deepcopy(page))
        cursor = page["next_cursor"]
        if cursor is None:
            return


def _process(capture, get=None, limit=100):
    pin = _pin(capture["pin"])
    if get is not None:
        check(_pin(_get(get, "status", {})) == pin, "CDE_PIN_CHANGED")
    decoded = {"pin": pin}
    container_ids = set()
    for resource in _RESOURCES:
        if get is None:
            pages = capture[resource]
            check(type(pages) is list, "CDE_INVALID_PAGES")
        else:
            pages = _fetch(get, resource, pin["snapshot_id"], limit, capture[resource])
        decoded[resource] = _rows(resource, pages, pin, container_ids, limit)
        if resource == "containers":
            container_ids = {row["container_id"] for row in decoded[resource]}
    if get is not None:
        check(_pin(_get(get, "status", {})) == pin, "CDE_PIN_CHANGED")
    return decoded


def collect(get, pin, *, page_size=100) -> dict:
    """Read each authorized page once, checking status before and after."""
    check(callable(get), "CDE_INVALID_CALLBACK")
    check(type(page_size) is int and 1 <= page_size <= 100, "CDE_INVALID_LIMIT")
    capture = dict(pin=_pin(pin), containers=[], topics=[], receipts=[])
    _process(capture, get, page_size)
    return capture


def decode(capture) -> dict:
    """Validate the complete capture and return its pin and three flat lists."""
    _record(capture, "pin containers topics receipts")
    return _process(capture)
