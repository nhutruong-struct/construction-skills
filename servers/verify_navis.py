"""Adapt a saved Navisworks results extract to a clash_bcf_review case in memory."""
from datetime import datetime
from fractions import Fraction
import json
from math import isfinite
import re

from servers import clash_bcf_review


_GUID = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")
_MM = {"mm": 1, "cm": 10, "m": 1000, "in": Fraction(254, 10), "ft": Fraction(3048, 10)}
_SIGN = {"negative_penetration": 1, "positive_penetration": -1}
_MAX_ROWS = 101  # one test summary and up to 100 clash_bcf_review observations
_CHUNK = 480
_HEADER = ("test_id name type status last_run top_level_items tolerance_raw "
           "document_units origin returned truncated")
_LEAF = "result_id name status test_status item_a item_b distance_raw document_units origin truncated"


def _record(row, fields):
    if not isinstance(row, dict) or row.keys() != set(fields.split()):
        raise ValueError("INVALID_FIELDS")


def _unique_fields(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("DUPLICATE_FIELD")
    return row


def _complete_pages(pages):
    """Accept legacy captures or a complete, consistent set of Hub 0.36 pages."""
    seen = 0
    for i, page in enumerate(pages):
        counted = isinstance(page, dict) and "truncated" in page
        fields = "rows next_cursor" + (" truncated report_count stored_count" if counted else "")
        _record(page, fields)
        if not i:
            expected = page.get("report_count")
            has_counts = counted
        if counted != has_counts:
            raise ValueError("MIXED_REPORT_PAGES")
        if counted and (page["truncated"] is not False
                        or type(page["report_count"]) is not int or type(page["stored_count"]) is not int
                        or page["stored_count"] != page["report_count"] or page["report_count"] != expected):
            raise ValueError("INCOMPLETE_REPORT")
        yield page  # Caller validates the list, fragments and cursor before the next fetch.
        seen += len(page["rows"])
        if counted and (seen > expected or (page["next_cursor"] is None) != (seen == expected)):
            raise ValueError("REPORT_COUNT_MISMATCH")


def _report_rows(pages: list[dict]) -> list[dict]:
    """Reassemble ordered read_report pages of one navis_read(action=results) report."""
    if not isinstance(pages, list) or not 1 <= len(pages) <= 2 * _MAX_ROWS:
        raise ValueError("INVALID_PAGES")
    # The bounded Plugin.cs rows fit in two servers.native._evidence fragments.
    # A page boundary may fall inside one subject.
    records, cursors = [], set()
    for i, page in enumerate(_complete_pages(pages)):
        cursor = page["next_cursor"]
        if i == len(pages) - 1:
            if cursor is not None:
                raise ValueError("MISSING_PAGE")
        elif (not isinstance(cursor, str) or not 1 <= len(cursor) <= 1024 or not cursor.isprintable()
              or cursor.strip() != cursor or cursor in cursors):
            raise ValueError("INVALID_PAGE_ORDER")
        else:
            cursors.add(cursor)
        parts = page["rows"]
        if not isinstance(parts, list) or not 1 <= len(parts) <= 100:
            raise ValueError("INVALID_PAGE")
        for part in parts:
            _record(part, "subject rule outcome detail")
            chunk = part["detail"]
            if (part["rule"] != "results" or part["outcome"] != "info"
                    or not isinstance(chunk, str) or not 1 <= len(chunk) <= _CHUNK):
                raise ValueError("INVALID_EVIDENCE")
            if part["subject"] == f"navisworks-{len(records) + 1}":
                if len(records) == _MAX_ROWS:
                    raise ValueError("INVALID_BATCH")
                records.append(chunk)
            elif (records and part["subject"] == f"navisworks-{len(records)}"
                  and len(records[-1]) == _CHUNK):
                records[-1] += chunk
            else:
                raise ValueError("INVALID_SUBJECT_ORDER")
    try:
        return [json.loads(raw, object_pairs_hook=_unique_fields) for raw in records]
    except (ValueError, RecursionError):
        raise ValueError("INVALID_EVIDENCE_JSON") from None


def _guid(value):
    if not isinstance(value, str) or not _GUID.fullmatch(value) or not value.strip("0-"):
        raise ValueError("INVALID_GUID")
    return value.lower()


def _label_map(labels, expected):
    if not isinstance(labels, dict) or len(labels) >= _MAX_ROWS:
        raise ValueError("INVALID_LABEL_MAP")
    by_guid = {}
    for key, tag in labels.items():
        guid = _guid(key)
        if guid in by_guid:
            raise ValueError("DUPLICATE_RESULT_LABEL")
        by_guid[guid] = tag
    if len(by_guid) != expected:
        raise ValueError("INVALID_LABEL_MAP")
    return by_guid


def _saved(row):
    if row["origin"] != "saved" or row["truncated"] is not False:
        raise ValueError("INCOMPLETE_SAVED_RESULTS")
    name = row["name"]
    if not isinstance(name, str) or len(name) > 48 or "/" in name or "\\" in name:
        raise ValueError("INVALID_SAVED_NAME")
    if not isinstance(row["document_units"], str) or not row["document_units"].isalpha():
        raise ValueError("INVALID_DOCUMENT_UNITS")


def _header(rows, test_id, last_run):
    if not isinstance(rows, list) or not 1 <= len(rows) <= _MAX_ROWS:
        raise ValueError("INVALID_BATCH")
    header = rows[0]
    _record(header, _HEADER)
    _saved(header)
    if _guid(header["test_id"]) != _guid(test_id) or header["last_run"] != last_run:
        raise ValueError("WRONG_SAVED_TEST")
    if not isinstance(last_run, str) or "T" not in last_run or len(last_run) > 40:
        raise ValueError("INVALID_LAST_RUN")
    try:
        datetime.fromisoformat(last_run)
    except ValueError:
        raise ValueError("INVALID_LAST_RUN") from None
    if header["status"] != "Complete" or header["type"] not in ("Hard", "HardConservative", "Clearance"):
        raise ValueError("UNSUPPORTED_SAVED_TEST")
    tolerance = header["tolerance_raw"]
    if type(tolerance) is not int and (type(tolerance) is not float or not isfinite(tolerance)):
        raise ValueError("INVALID_RAW_TOLERANCE")
    # top_level_items includes groups. Only returned counts the individual results.
    top = header["top_level_items"]
    if (type(header["returned"]) is not int or header["returned"] != len(rows) - 1
            or type(top) is not int or top < 0 or (not top and header["returned"])):
        raise ValueError("RESULT_COUNT_MISMATCH")
    return header


def _distance(raw, factor):
    if type(raw) not in (int, float) or not -1_000_000 <= raw <= 1_000_000:
        raise ValueError("INVALID_DISTANCE")
    # Scale the reported decimal once, avoiding binary rounding across a threshold.
    mm = Fraction(str(raw)) * factor
    if abs(mm) > 1_000_000:
        raise ValueError("INVALID_DISTANCE")
    return int(mm) if mm.denominator == 1 else float(mm)


def run(args: dict) -> dict:
    """Return {tool, input, output} for the existing review and the demo BCF exporter."""
    _record(args, "rows test_id last_run source revision scope distance_unit sign_convention "
                  "labels hard_tolerance_mm clearance_mm previous_issues")
    rows = args["rows"]
    header = _header(rows, args["test_id"], args["last_run"])
    unit, sign = args["distance_unit"], args["sign_convention"]
    # Document display units and tolerance_raw do not establish the API distance scale.
    if not isinstance(unit, str) or unit not in _MM or not isinstance(sign, str) or sign not in _SIGN:
        raise ValueError("UNVERIFIED_DISTANCE_CONVENTION")
    factor = _MM[unit] * _SIGN[sign]
    labels = _label_map(args["labels"], header["returned"])

    clashes, seen, pairs = [], set(), {}
    for row in rows[1:]:
        _record(row, _LEAF)
        _saved(row)
        if row["test_status"] != header["status"] or row["document_units"] != header["document_units"]:
            raise ValueError("MIXED_RESULTS")
        if row["status"] not in ("New", "Active", "Reviewed"):
            raise ValueError("VERIFY_RESULT_STATUS")
        # Match by GUID, but retain the saved spelling for BCF evidence.
        result_id = row["result_id"]
        guid = _guid(result_id)
        if guid in seen:
            raise ValueError("DUPLICATE_RESULT")
        seen.add(guid)
        if guid not in labels:
            raise ValueError("INVALID_LABEL_MAP")
        tag = labels[guid]
        _record(tag, "storey system")
        a, b = row["item_a"], row["item_b"]
        pair = tuple(sorted((_guid(a), _guid(b))))
        if pairs.setdefault(pair, tag) != tag:
            raise ValueError("CONFLICTING_PAIR_LABELS")
        clashes.append(dict(result_id=result_id, a=a, b=b, **tag,
                            signed_distance_mm=_distance(row["distance_raw"], factor)))

    # A stored hit list cannot prove current model coverage, even if it fits one page.
    data = dict(source=args["source"], revision=args["revision"], scope=args["scope"],
                origin="navisworks", scope_complete=False, hard_tolerance_mm=args["hard_tolerance_mm"],
                clearance_mm=args["clearance_mm"], clashes=clashes, previous_issues=args["previous_issues"])
    output = clash_bcf_review.run(data)
    data["previous_issues"] = [dict(issue) for issue in data["previous_issues"]]
    return dict(tool="clash_bcf_review", input=data, output=output)


def review(report: dict, pages: list[dict], context: dict) -> dict:
    """Check a navis_read response against its read_report pages, then adapt the rows."""
    _record(report, "report_id count")
    key = report["report_id"]
    if not isinstance(key, str) or not re.fullmatch(r"rep_[0-9a-f]{24}", key):
        raise ValueError("INVALID_REPORT_ID")
    if not isinstance(context, dict) or "rows" in context:
        raise ValueError("INVALID_FIELDS")
    rows = _report_rows(pages)
    if type(report["count"]) is not int or report["count"] != len(rows) - 1:
        raise ValueError("RESULT_COUNT_MISMATCH")
    return run(dict(context, rows=rows))
