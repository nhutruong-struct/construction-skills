"""Check the declared evidence for one lot before joining quantities, QA, time and cost."""
from datetime import date
import re

from servers.onboarding_schema import obj, pick, string
from servers.storage import check


_DISCIPLINES = ("qs", "qa", "planning", "prices")
_FIELDS = {"discipline", "source", "revision", "scope", "data_date"}
_QA_CODE = r"[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*"


def records_schema():
    """The discipline is the join key. Each document keeps its own revision."""
    document = dict(string(), pattern=r"^[^/\\:\r\n]+$")
    scope = dict(string(48), pattern=f"^{_QA_CODE}$")
    day = dict(string(10), minLength=10, format="date", pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
    record = obj(discipline=pick(*_DISCIPLINES), source=document, revision=document,
                 scope=scope, data_date=day)
    return dict(type="array", items=record, minItems=len(_DISCIPLINES),
                maxItems=len(_DISCIPLINES), uniqueItems=True)


def _document(data):
    # As in workflow.dispatch, these are document identifiers, never file paths.
    for key in ("source", "revision"):
        value = data.get(key)
        check(isinstance(value, str) and 1 <= len(value) <= 128
              and value.isprintable() and value == value.strip()
              and re.fullmatch(r"[\w.() -]+", value) and ".." not in value and value != ".",
              "EXPECTED_DOCUMENT_CODE_OR_REVISION")


def _match_document(record, data):
    check(isinstance(data, dict), "LOT_MISSING_INPUT")
    check(record["source"] == data.get("source"), "LOT_SOURCE_MISMATCH")
    check(record["revision"] == data.get("revision"), "LOT_REVISION_MISMATCH")


def _qa_code(value):
    return isinstance(value, str) and len(value) <= 48 and re.fullmatch(_QA_CODE, value)


def verify(args):
    """Reject missing or conflicting declarations without changing the submitted extracts.

    The QS and price tables carry no native scope or cut-off. Their records attest
    these fields. Only QA has a separate lot request and Planning its own cut-off.
    """
    check(isinstance(args, dict), "LOT_INVALID_INPUT")
    _document(args)
    scope, day = args.get("scope"), args.get("data_date")
    check(_qa_code(scope), "LOT_INVALID_SCOPE")
    check(isinstance(day, str) and len(day) == 10, "LOT_INVALID_DATA_DATE")
    try:
        canonical = date.fromisoformat(day).isoformat()
    except ValueError:
        raise ValueError("LOT_INVALID_DATA_DATE") from None
    check(canonical == day, "LOT_INVALID_DATA_DATE")

    rows = args.get("records")
    check(isinstance(rows, list) and len(rows) == len(_DISCIPLINES), "LOT_EXPECTED_FOUR_RECORDS")
    seen = set()
    for row in rows:
        check(isinstance(row, dict) and row.keys() == _FIELDS, "LOT_INVALID_RECORD")
        discipline = row["discipline"]
        check(discipline in _DISCIPLINES, "LOT_UNKNOWN_DISCIPLINE")
        check(discipline not in seen, "LOT_DUPLICATE_DISCIPLINE")
        seen.add(discipline)
        _document(row)
        check(row["scope"] == scope, "LOT_SCOPE_MISMATCH")
        check(row["data_date"] == day, "LOT_DATA_DATE_MISMATCH")
        _match_document(row, args.get(discipline))

    qa = args["qa"]
    check(qa.get("scope") == scope, "LOT_SCOPE_MISMATCH")
    request = qa.get("request")
    check(isinstance(request, dict) and _qa_code(request.get("id")), "LOT_QA_REQUEST_REQUIRED")
    _match_document(qa, request)
    check(request.get("scope") == scope, "LOT_SCOPE_MISMATCH")
    check(args["planning"].get("data_date") == day, "LOT_DATA_DATE_MISMATCH")
