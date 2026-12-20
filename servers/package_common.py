"""Shared validation and provenance for read-only role packages."""

from collections import defaultdict
from datetime import date
from functools import lru_cache
from hashlib import sha256

from servers.catalog import FORMATS, Schema
from servers.onboarding_schema import obj, pick, string
from servers.storage import encode


KEY = dict(string(), pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}(?![\s\S])")
TEXT = dict(string(240), pattern=r"\S")
DAY = {"type": "string", "format": "date"}
DIGEST = {"type": "string", "pattern": r"^[a-f0-9]{64}(?![\s\S])"}
FLAG = {"type": "boolean"}
NUMBER = {"type": "number", "minimum": -1_000_000_000, "maximum": 1_000_000_000}
OUTCOME = pick("pass", "fail", "unknown", "warning", "info")
SOURCE = obj(asset_id=KEY, revision=TEXT, locator=TEXT, digest=DIGEST)
REPORT_ROW = obj(report_id=KEY, subject=TEXT, rule=KEY)


def array(item, maximum=512, minimum=0, *, distinct=False):
    return {"type": "array", "items": item, "maxItems": maximum,
            "minItems": minimum, "uniqueItems": distinct}


def nullable(item):
    return {"anyOf": [item, {"type": "null"}]}


def document(profile, **fields):
    return obj(profile=pick(profile), **fields)


def validate(value, schema, label):
    try:
        encode(value)  # Also rejects NaN, infinities and invalid Unicode in registered JSON.
    except (TypeError, ValueError, UnicodeError, RecursionError) as error:
        raise ValueError(f"INVALID_PACKAGE_DATA: {label}") from error
    error = next(Schema(schema, format_checker=FORMATS).iter_errors(value), None)
    if error is not None:
        path = ".".join(map(str, error.absolute_path)) or "object"
        raise ValueError(f"INVALID_PACKAGE_DATA: {label}/{path} ({error.validator})")
    return value


def asset(ctx, key, schema):
    try:
        value = ctx.json(key)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise ValueError(f"PACKAGE_ASSET_UNREADABLE: {key}") from error
    return validate(value, schema, key)


def group(rows, key):
    result = defaultdict(list)
    for row in rows:
        result[key(row)].append(row)
    return result


def row(subject, rule, outcome, detail, **columns):
    return dict(subject=subject, rule=rule, outcome=outcome, detail=detail[:512], **columns)


class Evidence:
    """Resolve only registered assets and exact, unambiguous rows in local reports."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.sources = lru_cache(maxsize=4096)(self._source)
        self.reports = lru_cache(maxsize=12)(self._report)

    def _source(self, asset_id):
        try:
            return sha256(self.ctx.read(asset_id)).hexdigest()
        except ValueError as error:
            if str(error) not in {"ASSET_NOT_FOUND", "SAMPLE_ASSET_NOT_FOUND"}:
                raise
            return None

    def source(self, citation):
        return self.sources(citation["asset_id"]) == citation["digest"]

    def _report(self, key):
        try:
            return group(self.ctx.rows(key), lambda item: (item["subject"], item["rule"]))
        except ValueError as error:
            if str(error) != "REPORT_NOT_FOUND":
                raise
            return {}

    def report(self, reference):
        entries = self.reports(reference["report_id"]).get((reference["subject"], reference["rule"]), [])
        return entries[0] if len(entries) == 1 else None


def overdue(deadline, as_of):
    return deadline is not None and date.fromisoformat(deadline) < date.fromisoformat(as_of)
