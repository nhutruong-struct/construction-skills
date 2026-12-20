"""Input and provenance conventions shared by field-shift reviews."""

from datetime import datetime
from decimal import Decimal
from hashlib import sha256
import json

from servers.catalog import unique_pairs
from servers.onboarding_schema import obj, pick
from servers.package_common import DAY, DIGEST, KEY, TEXT, array, group, nullable, validate
from servers.storage import encode


STAMP = {"type": "string", "format": "date-time"}
QTY = {"type": "number", "minimum": 0, "maximum": 1_000_000_000}
UNIT = pick("m", "m2", "m3", "ea", "kg", "t", "L", "set", "bar", "point")
LINE = dict(row_id=KEY, source=KEY, revision=KEY)
SOURCE = obj(source=KEY, revision=KEY, asset_id=nullable(KEY), digest=nullable(DIGEST))
SOURCE["properties"]["require_rows"] = {"type": "boolean"}
_PRIOR = obj(asset_id=KEY, revision=KEY, digest=DIGEST, reason=TEXT)
_LIMITS = {"file": "Đã kiểm SHA-256 của tệp, chưa đối chiếu từng dòng.",
           "metadata": "Đã kiểm SHA-256, số hiệu và lần sửa. Chưa có bảng dòng để đối chiếu.",
           "embedded": "Chỉ có bản trích trong gói, chưa có tệp đối chứng độc lập."}
# These tables group by a document line or physical object independently of the import ID.
_REIMPORTS = {"inspections", "evidence", "output", "transfers", "movements", "openings"}
BASE = dict(scope=KEY, areas=array(KEY, 128, 1, distinct=True), as_of=DAY, work_day=DAY, shift=KEY,
            sources=array(SOURCE, 256))


def stamp(value):
    return datetime.fromisoformat(value.upper().replace("Z", "+00:00"))


def number(value):
    return Decimal(str(value)) if value is not None else None


def json_number(value):
    if value is None:
        return None
    return int(value) if value == int(value) else float(value)


def identity(row):
    return {key: row[key] for key in LINE}


def same(rows):
    """Treat exact repetitions with different import row IDs as one observation."""
    if not rows:
        return None
    first = rows[0]
    fields = first.keys() - {"row_id"}
    return first if all(row.keys() == first.keys() and all(row[k] == first[k] for k in fields)
                        for row in rows[1:]) else None


def unique_rows(rows):
    """Return one group for every row ID, including duplicates for later reconciliation."""
    return group(rows, lambda item: item["row_id"])


def scoped(doc, item):
    return item["area"] in doc["areas"]


def check_date(doc):
    if doc["as_of"] < doc["work_day"]:
        raise ValueError("SHIFT_AS_OF_PRECEDES_WORK")


def _equal(a, b, key=None):
    # IDs remain text. Accept only lossless unit spellings, never convert magnitudes.
    if type(a) in (int, float) and type(b) in (int, float):
        return number(a) == number(b)
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_equal(a[k], b[k], k) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_equal(x, y) for x, y in zip(a, b))
    if key == "unit" and isinstance(a, str):
        aliases = {"m²": "m2", "m³": "m3"}
        return aliases.get(a, a) == aliases.get(b, b)
    return a == b


def _issued_rows(rows):
    if not isinstance(rows, list) or len(rows) > 20000:
        raise ValueError("invalid_rows")
    indexed = {}
    for line in rows:
        record = line.get("record") if isinstance(line, dict) else None
        if (not isinstance(record, dict) or not isinstance(line.get("table"), str)
                or not isinstance(record.get("row_id"), str)):
            raise ValueError("invalid_rows")
        key = line["table"], record["row_id"]
        if key in indexed and not _equal(indexed[key], record):
            indexed[key] = None  # Conflicts are local to this row, never last-write-wins.
        else:
            indexed[key] = record
    return indexed


def _content(item):
    return encode({k: v for k, v in item.items() if k != "row_id"})


class Sources:
    """Compare used rows with immutable, versioned extracts in the current project."""

    def __init__(self, doc, ctx):
        self.doc = doc
        self.index = group(doc["sources"], lambda item: item["source"])
        self.ctx = ctx
        self.verified = {}
        self.tables = {}
        self.copies = {}
        for table, records in doc.items():
            for item in records if isinstance(records, list) else [records]:
                if isinstance(item, dict) and "row_id" in item:
                    self.tables[id(item)] = table
        self.receipts = {}
        self.conflicts = {}
        self.history = []
        self.checked = set()

    def _read(self, ref, source):
        key, digest = ref["asset_id"], ref["digest"]
        if key is None or digest is None:
            if key is None and digest is None:
                return "embedded", None, None
            raise ValueError("incomplete_reference")
        try:
            raw = self.ctx.read(key)
        except ValueError as error:
            if str(error) not in {"ASSET_NOT_FOUND", "SAMPLE_ASSET_NOT_FOUND"}:
                raise
            raise ValueError("missing_asset") from error
        if sha256(raw).hexdigest() != digest:
            raise ValueError("digest_mismatch")
        if self.ctx.kind(key) != "json":
            return "file", None, None
        try:
            packet = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_pairs)
            encode(packet)
        except (UnicodeError, ValueError, RecursionError) as error:
            raise ValueError("invalid_json") from error
        if not isinstance(packet, dict):
            return "file", None, None
        labels = [packet[k] for k in ("document", "ref", "source") if k in packet]
        if any(label != source for label in labels):
            raise ValueError("document_mismatch")
        if "revision" in packet and packet["revision"] != ref["revision"]:
            raise ValueError("revision_mismatch")
        for field in ("scope", "work_day", "shift", "project"):
            if field in packet and (packet[field] != self.doc.get(field) or not packet[field]):
                raise ValueError(field + "_mismatch")
        if "rows" not in packet:
            if "supersedes" in packet:
                raise ValueError("missing_rows")
            return ("metadata" if labels and "revision" in packet else "file"), None, packet
        if not labels or not all(k in packet for k in ("revision", "scope", "work_day", "shift")):
            raise ValueError("missing_header")
        return "row", _issued_rows(packet["rows"]), packet

    def _prior(self, ref, packet):
        history = []
        current = ref
        seen = {current["asset_id"]}
        revisions = {current["revision"]}
        while packet is not None and "supersedes" in packet:
            prior = packet["supersedes"]
            validate(prior, _PRIOR, "supersedes")
            if len(seen) >= 32 or prior["asset_id"] in seen or prior["revision"] in revisions:
                raise ValueError("invalid_history")
            level, rows, old = self._read(prior, ref["source"])
            if level != "row" or old.get("project") != packet.get("project") or not rows or None in rows.values():
                raise ValueError("invalid_history")
            if any(row.get("source") != ref["source"] or row.get("revision") != prior["revision"] for row in rows.values()):
                raise ValueError("invalid_history")
            history.append(dict(source=ref["source"], current_id=current["asset_id"],
                                current_revision=current["revision"], **prior))
            seen.add(prior["asset_id"])
            revisions.add(prior["revision"])
            current, packet = prior, old
        self.history.extend(history)

    def _resolve(self, code):
        versions = self.index.get(code, [])
        ref = versions[0] if versions else {}
        receipt = dict(source=code, revision=ref.get("revision"), asset_id=ref.get("asset_id"),
                       level="unverified", project_checked=False)
        self.receipts[code] = receipt
        try:
            if not versions or any(value != ref for value in versions[1:]):
                raise ValueError("ambiguous_source" if versions else "undeclared_source")
            level, rows, packet = self._read(ref, code)
            if ref.get("require_rows") and level != "row":
                raise ValueError("missing_rows")
            self._prior(ref, packet)
            receipt.update(level=level, project_checked=packet is not None and "project" in packet)
            if level in _LIMITS:
                receipt["limit"] = _LIMITS[level]
            return rows
        except ValueError as error:
            if str(error) in {"SPLIT_REVIEW_SOURCES", "CORRUPT_ASSET", "REVIEW_SOURCE_CHANGED"}:
                raise
            receipt["error"] = str(error)
            return None

    def link(self, item):
        code = item["source"]
        if code not in self.verified:
            self.verified[code] = self._resolve(code)
        receipt = self.receipts[code]
        table = self.tables.get(id(item))
        rows = self.verified[code]
        key = table, item["row_id"]
        problem = receipt.get("error")
        differences = []
        if not problem and item["revision"] != receipt["revision"]:
            problem = "revision_mismatch"
        if not problem and rows is not None:
            # Only a duplicate alongside its unchanged, matching original may have a new
            # import ID. A renamed row on its own never establishes provenance.
            if table in _REIMPORTS:
                if table not in self.copies:
                    self.copies[table] = group(self.doc[table], _content)
                for other in self.copies[table][_content(item)]:
                    other_key = table, other["row_id"]
                    if other_key in rows:
                        key = other_key
                        if not _equal(rows[key], other):
                            break
            if key not in rows:
                problem = "missing_row"
            elif rows[key] is None:
                problem = "ambiguous_row"
            else:
                record = rows[key]
                working = item if key[1] == item["row_id"] else dict(item, row_id=key[1])
                for field in sorted(working.keys() | record.keys()):
                    if field not in working or field not in record or not _equal(working[field], record[field], field):
                        differences.append(dict(field=field, issued=record.get(field), working=working.get(field)))
                if differences:
                    problem = "row_mismatch"
                else:
                    self.checked.add((code, *key))
        if problem:
            self.conflicts[id(item)] = dict(**identity(item), table=table, asset_id=receipt["asset_id"],
                                            issued_revision=receipt["revision"], error=problem, differences=differences)
        return not problem

    def conflict(self, item):
        return self.conflicts.get(id(item))

    def changed_only(self, item, field):
        conflict = self.conflict(item)
        return bool(conflict and conflict["error"] == "row_mismatch"
                    and [diff["field"] for diff in conflict["differences"]] == [field])

    def explanation(self, item):
        issue = self.conflict(item)
        if not issue:
            return ""
        line = f'{issue["source"]} {issue["revision"]} · {issue["table"]}/{issue["row_id"]}'
        if issue["differences"]:
            changes = ", ".join(f'{diff["field"]} trên phiếu {str(diff["issued"])[:50]}, '
                                f'bảng nhập {str(diff["working"])[:50]}' for diff in issue["differences"][:3])
            return f"{line} · {changes}."
        return f'{line} · Chưa đối chiếu được dòng nguồn ({issue["error"]}).'

    def report(self):
        return dict(sources=list(self.receipts.values()), matched_rows=len(self.checked),
                    conflicts=list(self.conflicts.values()), history=self.history)


def ready(doc, schema, source_id, ctx):
    if "project" not in schema["properties"]:
        schema = dict(schema, properties=dict(schema["properties"], project=KEY))
    validate(doc, schema, source_id)
    check_date(doc)
    return Sources(doc, ctx)
