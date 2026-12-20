"""One evidence and export contract for the read-only professional reviews."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json

from servers.catalog import unique_pairs
from servers.onboarding_schema import obj, pick, string
from servers.review_export import COLUMNS, draft_csv, draft_workbook
from servers.storage import MAX_FILE, check, encode, valid_id

# Import only approved workers. Never discover executable code in a skill or a data file.
def workers():
    from servers import practice
    from servers import pc_review, csi_review, package_review, standards_review
    from servers import trade_shift_review
    from servers import commercial_review
    from servers import controls_management
    from servers import site_design
    from servers import design_coordination
    from servers import delivery_readiness
    from servers import operations_review
    return (practice, operations_review, delivery_readiness, design_coordination, site_design, controls_management, commercial_review, trade_shift_review, pc_review, csi_review, package_review, standards_review)


ALIASES = {"project_schedule_import": "schedule_id", "progress_quantity_track": "progress_id",
           "labor_capacity_review": "labor_id", "schedule_update_review": "forecast_id",
           "csi_tables_import": "analysis_export_id", "standard_lookup": "lookup_id"}
OUTCOMES = ("pass", "fail", "warning", "unknown", "info")
NUM = {"type": "integer", "minimum": 0, "maximum": 20000}
METRIC = obj(key=string(128), value={"type": ["string", "number", "boolean", "null"]})
FINDING = obj(subject=string(512), rule=string(), outcome=pick(*OUTCOMES), detail=string(512))


def output_schema(name):
    fields = dict(report_id=string(), result_id=string(), csv_id=string(),
                  workbook_id={"anyOf": [string(), {"type": "null"}]},
                  status=pick("hold", "review_required"), total=NUM, pending=NUM,
                  metrics={"type": "array", "items": METRIC, "maxItems": 100},
                  preview={"type": "array", "items": FINDING, "maxItems": 5})
    if name in ALIASES:
        fields[ALIASES[name]] = string()
    if name == "standard_lookup":
        fields["candidate_ids"] = {"type": "array", "maxItems": 100, "items": string()}
    if name == "cde_check_delivery":
        fields.update(violations=NUM, unassigned=NUM)
    return obj(**fields)


@lru_cache(maxsize=1)
def directory():
    result = {}
    for module in workers():
        for name, (domain, desc, schema) in module.contracts().items():
            check(name not in result, "DUPLICATE_REVIEW")
            result[name] = (module, dict(name=name, domain=domain, phase=1, effect="read",
                                         strict=True, description=desc, inputSchema=schema,
                                         outputSchema=output_schema(name)))
    return result


def definitions():
    return [spec for _, spec in directory().values() if spec["name"] != "cde_check_delivery"]


def with_delivery_review(original):
    """Keep the three-source contract. The extended fields must appear together."""
    extended = directory()["cde_check_delivery"][1]
    result = dict(original, description=original["description"] +
                  " Add expected_id and review_evidence_id together for planned vs actual packages, "
                  "with draft JSON, CSV and workbook receipts. No CDE connection.")
    for field in ("inputSchema", "outputSchema"):
        base, extra = original[field], extended[field]
        additions = {k: v for k, v in extra["properties"].items() if k not in base["properties"]}
        # Explicitly anchored property names keep the original required fields intact
        # and disallow partial extra groups on both requests and receipts.
        result[field] = dict(base, patternProperties={"^"+k+"$": v for k, v in additions.items()},
                             dependentRequired={k: [other for other in additions if other != k]
                                                for k in additions})
    return result



def _invalid_number(_):
    raise ValueError("NON_FINITE_REVIEW_NUMBER")


class _MissingSource(ValueError):
    """Preserve the store's sentinel for workers that can return a partial report."""

    def __init__(self, key):
        super().__init__("ASSET_NOT_FOUND")
        self.key = key


class Sources:
    """Read-only subset of Project. Keep an exact record of the sources actually read."""

    def __init__(self, store):
        self._store = store
        self._sources = {}
        self.unavailable = set()
        self._size = 0

    def _record(self, key, kind, digest, size):
        info = {"id": key, "kind": kind, "sha256": digest}
        if key in self._sources:
            check(info == self._sources[key], "REVIEW_SOURCE_CHANGED")
        else:
            self._size += size
            check(len(self._sources) < 512 and self._size <= MAX_FILE * 2, "SPLIT_REVIEW_SOURCES")
            self._sources[key] = info

    def inspect(self, key):
        try:
            return self._store.inspect(key)
        except ValueError as err:
            if str(err) != "ASSET_NOT_FOUND":
                raise
            valid_id(key)
            self.unavailable.add(key)
            check(len(self.unavailable) <= 512, "SPLIT_REVIEW_SOURCES")
            raise _MissingSource(key) from err

    def kind(self, key):
        return self.inspect(key)["kind"]

    def revision(self, key):
        return self.inspect(key)["sha256"]

    def read(self, key):
        info = self.inspect(key)
        raw = self._store.read(key)
        digest = sha256(raw).hexdigest()
        check(digest == info["sha256"], "CORRUPT_ASSET")
        self._record(key, info["kind"], digest, len(raw))
        return raw

    def json(self, key):
        check(self.kind(key) == "json", "EXPECTED_JSON")
        value = json.loads(self.read(key).decode("utf-8-sig"), object_pairs_hook=unique_pairs,
                           parse_constant=_invalid_number)
        # Also reject finite-looking JSON numbers that overflowed during decoding.
        encode(value)
        return value

    def rows(self, key):
        rows = self._store.rows(key)
        raw = encode(rows)
        self._record(key, "report", sha256(raw).hexdigest(), len(raw))
        return rows

    def trace(self, name, args):
        return {"tool": name, "inputs_sha256": sha256(encode(args)).hexdigest(),
                "sources": [self._sources[k] for k in sorted(self._sources)]}


def evaluate(ctx, name, args):
    from servers import practice
    worker = directory()[name][0] if name in directory() else practice
    sources = Sources(ctx)
    try:
        doc = practice.dispatch(sources, name, args) if worker is not practice else None
        if doc is None:
            doc = worker.review(name, args, sources)
        check(isinstance(doc, dict) and {"rows", "summary"} <= doc.keys()
              and not doc.keys() - {"rows", "summary", "data"}, "BAD_REVIEW_RESULT")
        rows = doc["rows"]
        if sources.unavailable and isinstance(rows, list):
            for key in sorted(sources.unavailable):
                rows.append(dict(subject=key, rule="unavailable_source", outcome="unknown",
                                 detail=f"Xin bổ sung tài liệu {key} đúng lần sửa trước khi kiểm lại các dòng liên quan."))
        check(isinstance(rows, list) and len(rows) <= 20000, "SPLIT_REVIEW_ROWS")
        check(isinstance(doc["summary"], dict) and len(doc["summary"]) <= 100, "BAD_REVIEW_SUMMARY")
        for row in rows:
            check(isinstance(row, dict) and all(type(k) is str and k for k in row)
                  and all(type(row.get(k)) is str and row[k].strip() for k in COLUMNS)
                  and row["outcome"] in OUTCOMES, "BAD_REVIEW_ROW")
            valid_id(row["rule"])
        result = {**doc, "trace": sources.trace(name, args)}
        check(len(encode(result)) <= MAX_FILE, "SPLIT_REVIEW_RESULT")
        return result
    except _MissingSource as err:
        # Downstream workers already handled any usable subset. The caller
        # still needs a concrete document ID to request a missing input.
        raise ValueError(f"ASSET_NOT_FOUND: {err.key}") from err
    except (KeyError, IndexError, TypeError, AttributeError, ArithmeticError, RecursionError,
            UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("INVALID_REVIEW_SOURCE") from exc


def _finding(row):
    return {k: row[k] if len(row[k]) <= 512 else row[k][:511] + "…" for k in COLUMNS}


def _metrics(doc):
    values = []
    for key, value in sorted(doc["summary"].items()):
        check(type(key) is str and 0 < len(key) <= 128, "INVALID_SUMMARY_KEY")
        if isinstance(value, (list, dict)):
            continue  # Detailed tables stay in the JSON result.
        if isinstance(value, str) and len(value) > 512:
            continue
        values.append(dict(key=key, value=value))
    context = doc.get("data", {}).get("assignment")
    if isinstance(context, dict) and context.get("mode") in ("sample", "project"):
        for field in ("mode", "project", "scope", "revision", "as_of"):
            values.append(dict(key="review_" + field, value=context[field]))
    check(len(encode(values)) < 20000, "SPLIT_REVIEW_METRICS")
    return values


def public_result(doc):
    notes = [_finding(row) for row in doc["rows"]]
    counts = Counter(n["outcome"] for n in notes)
    pending = sum(counts[k] for k in ("fail", "unknown", "warning"))
    preview = sorted(notes, key=lambda r: r["outcome"] in ("pass", "info"))[:5]
    return dict(status="hold" if pending or not notes else "review_required",
                total=len(notes), pending=pending, metrics=_metrics(doc), preview=preview)


def run(ctx, name, args):
    doc = evaluate(ctx, name, args)
    output = public_result(doc)
    csv = draft_csv(doc["rows"])
    xlsx = draft_workbook(doc)
    check(xlsx is None or len(xlsx) <= MAX_FILE, "SPLIT_REVIEW_WORKBOOK")
    output["result_id"] = ctx.put("json", doc)
    output["report_id"] = ctx.report(_finding(row) for row in doc["rows"])
    output["csv_id"] = ctx.put("csv", csv)
    output["workbook_id"] = ctx.put("xlsx", xlsx) if xlsx else None
    if name in ALIASES:
        output[ALIASES[name]] = output["result_id"]
    if name == "standard_lookup":
        output["candidate_ids"] = doc["data"]["candidate_ids"]
    if name == "cde_check_delivery":
        output.update({k: doc["summary"][k] for k in ("violations", "unassigned")})
    return output
