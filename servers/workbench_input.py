"""Preview one local table or an explicit manifest and prepare a new workbench packet.

No dispatch, project store, worksheet calculations, remote lookups or inferred units.
"""
import argparse
import csv
from datetime import date, datetime, time
from decimal import Decimal, localcontext
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
import unicodedata
from zipfile import ZipFile

from servers import assignment_tables, reviews, table_numbers, tables
from servers.catalog import Schema, unique_pairs
from servers.storage import MAX_FILE, check, encode, valid_id


MAX_MAP = 128 * 1024
MAX_ROWS = 3000
MAX_ERRORS = 20
NUMERIC = ("integer", "decimal", "number")
TYPES = (*NUMERIC, "text", "date", "boolean", "unit")
_NONFINITE = object()
_NOT_PLAIN = object()
NUMBER_HINTS = {
    "INTEGER_SEPARATOR_NOT_ALLOWED": "Nhập số nguyên, bỏ dấu tách hàng nghìn và phần thập phân.",
    "AMBIGUOUS_DECIMAL_SEPARATOR": "Xác nhận dấu thập phân và khai number_format hoặc nhập số không mơ hồ.",
    "INVALID_NUMBER_GROUPING": "Kiểm dấu thập phân và từng nhóm ba chữ số theo number_format.",
    "UNDECLARED_NUMBER_GROUPING": "Xác minh dấu ngăn nghìn. Khai number_format hoặc nhập số liền chữ số.",
    "INVALID_NUMBER": "Nhập số hữu hạn.",
    "EXPECTED_PLAIN_DECIMAL": "Nhập số thập phân thông thường, không dùng số mũ.",
    "FRACTIONAL_INTEGER": "Giá trị có phần lẻ. Kiểm lại cột số nguyên và đơn vị, không tự làm tròn.",
}
PASTE_TABLES = {"qs_period_review": {"records"}, "site_advance_review": {"vouchers"},
                "procurement_delivery_review": {"stock", "deliveries", "quotes"},
                "contract_period_review": {"events", "adjustments", "receipts"}}
_OTHER_QUANTITIES = {
    "site_shift_review": {"logs": {"reported", "accepted"}},
    "permit_dossier_review": {k: {"value"} for k in ("application", "indicator_table", "drawing")},
    "rfi_revision_review": {"issues": {"baseline", "value"}},
    "fm_workorder_review": {"orders": {"due_hours"}, "evidence": {"done_hours"}, "readings": {"hours"}},
}
_PROGRESS_AMOUNTS = {"boq_links_id": {"Approved"}, "plan_by_day_id": {"Planned"},
                     "daily_id": {"Gross", "Rework"}, "accepted_id": {"Accepted"}}
CONVERSIONS = {
    "mm_to_m": ("mm", "m", "0.001"),
    "cm_to_m": ("cm", "m", "0.01"),
    "cm2_to_m2": ("cm²", "m²", "0.0001"),
    "mm2_to_m2": ("mm²", "m²", "0.000001"),
    "kg_to_t": ("kg", "t", "0.001"),
    "t_to_kg": ("t", "kg", "1000"),
}


def _local(path):
    path = Path(path)
    check(not str(path).startswith(("//", "\\\\")) and ":" not in str(path)[len(path.drive):],
          "LOCAL_PATH_REQUIRED")
    check(not any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)), "LINK_NOT_ALLOWED")
    return path


def _read(path, limit):
    check(path.is_file(), "LOCAL_FILE_REQUIRED")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    check(0 < len(data) <= limit, "EMPTY_OR_OVERSIZED_INPUT")
    return data


def _reject(_):
    raise ValueError("INVALID_NUMBER")


def _json(data, *, source=False):
    def exact(token):
        # Keep the token invalid until a source row and column can be reported.
        return Decimal(token) if re.fullmatch(r"-?[0-9]{1,18}\.[0-9]{1,12}", token) else _NOT_PLAIN

    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_pairs,
                      parse_constant=(lambda _: _NONFINITE) if source else _reject,
                      parse_float=exact if source else float)


def _label(value):
    return (type(value) is str and 0 < len(value) <= 180 and value == value.strip()
            and value.isprintable() and not value.startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")))


def _headers(names):
    check(0 < len(names) <= tables.MAX_COLS and all(_label(k) for k in names), "INVALID_COLUMN_NAMES")
    check(len({unicodedata.normalize("NFC", k).casefold() for k in names}) == len(names), "DUPLICATE_COLUMN")


def _day(value):
    if isinstance(value, datetime):
        check(value.time() == time() and value.tzinfo is None, "DATE_CONTAINS_TIME")
        value = value.date()
    if isinstance(value, date):
        return value.isoformat()
    check(type(value) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value), "EXPECTED_ISO_DATE")
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise ValueError("INVALID_DATE") from exc


def _mapping(config, source):
    keys = {"profile", "tool", "asset", "path", "project", "as_of", "source", "columns", "units"}
    check(isinstance(config, dict) and keys <= config.keys() <= keys | {"number_format"}
          and config["profile"] == "workbench-input-v1",
          "INVALID_COLUMN_MAP")
    table_numbers.number_format(config)
    info = config["source"]
    required = {"name", "revision", "sheet", "authorized"}
    check(isinstance(info, dict) and required <= info.keys() <= required | {"sha256"}
          and info["authorized"] is True and _label(info["name"]) and info["name"] == source.name
          and _label(info["revision"]), "SOURCE_NOT_AUTHORIZED")
    if "sha256" in info:
        check(type(info["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", info["sha256"]), "BAD_SOURCE_DIGEST")
    suffix = source.suffix.lower()
    check(suffix in (".csv", ".xlsx", ".json"), "UNSUPPORTED_SOURCE_FORMAT")
    check(_label(info["sheet"]) if suffix == ".xlsx" else info["sheet"] is None, "INVALID_SHEET_SELECTION")
    valid_id(config["tool"])
    valid_id(config["asset"])
    check(_label(config["project"]), "INVALID_PROJECT")
    _day(config["as_of"])
    path = config["path"]
    check(isinstance(path, list) and 1 <= len(path) <= 12 and all(_label(k) or
          (type(k) is int and 0 <= k < MAX_ROWS) for k in path), "INVALID_ARRAY_PATH")
    columns = config["columns"]
    check(isinstance(columns, list) and 0 < len(columns) <= tables.MAX_COLS, "INVALID_COLUMN_MAP")
    for col in columns:
        check(isinstance(col, dict) and set(col) in ({"source", "target", "type"},
              {"source", "target", "type", "nullable"}) and col["type"] in TYPES
              and type(col.get("nullable", False)) is bool, "INVALID_COLUMN_TYPE")
    _headers([c["source"] for c in columns])
    _headers([c["target"] for c in columns])
    return _units(config)


def _shared_quantity_unit(config):
    """All amounts measured by the same Unit field must use its one source conversion."""
    if config["tool"] not in ("progress_quantity_track", "project_controls_reconcile_periods"):
        return
    columns = {c["target"]: c for c in config["columns"]}
    fields = set().union(*_PROGRESS_AMOUNTS.values())
    if config["tool"] == "project_controls_reconcile_periods":
        fields.update(("planned", "actual", "accepted", "rework"))
    amounts = fields.intersection(columns)
    if not amounts:
        return
    label = columns.get("Unit", {})
    check(label.get("type") == "unit", "EXPECTED_UNIT_COLUMN")
    unit_fields = {field for u in config["units"] if u["column"] == label["source"] for field in u["fields"]}
    check(unit_fields == amounts, "INCONSISTENT_QUANTITY_UNIT")


def _units(config):
    columns = config["columns"]
    numbers = {c["target"] for c in columns if c["type"] in NUMERIC}
    labels = {c["source"] for c in columns if c["type"] == "unit"}
    units = config["units"]
    check(isinstance(units, list) and len(units) <= tables.MAX_COLS, "INVALID_UNITS")
    factors, expected = {}, {}
    money = {c["target"] for c in columns if c["target"].casefold().endswith("_vnd")}
    currency = next((c["source"] for c in columns if c["target"] == "currency"), None)
    integers = {c["target"] for c in columns if c["type"] == "integer"}
    check(money <= integers, "EXPECTED_INTEGER_VND")
    for unit in units:
        check(isinstance(unit, dict) and set(unit) == {"column", "from", "to", "rule", "fields"}
              and all(_label(unit[k]) for k in ("from", "to", "rule")), "INVALID_UNIT_RULE")
        key, origin, target = unit["column"], unit["from"], unit["to"]
        fields = unit["fields"]
        check(isinstance(fields, list) and fields, "EMPTY_UNIT_FIELDS")
        check(all(_label(field) and field in numbers for field in fields), "BAD_NUMERIC_UNIT")
        if money.intersection(fields) or "VND" in (origin, target):
            check(unit["rule"] == "identity" and origin == target == "VND"
                  and (not money.intersection(fields) or set(fields) <= money and key in (None, currency)),
                  "EXPECTED_VND_IDENTITY")
            check(set(fields) <= integers, "EXPECTED_INTEGER_VND")
        if config["tool"] == "procurement_delivery_review" and config["path"] == ["quotes"]:
            check(unit["rule"] == "identity", "QUOTED_UNIT_MUST_MATCH_PRICE_BASIS")
        check(key is None or (_label(key) and key in labels and key not in expected), "INVALID_UNIT_COLUMN")
        if key is not None:
            expected[key] = (origin, target)
        if unit["rule"] == "identity":
            check(origin == target, "UNIT_CONVERSION_REQUIRED")
            factor = Decimal(1)
        else:
            rule = CONVERSIONS.get(unit["rule"])
            check(rule and rule[:2] == (origin, target), "UNSUPPORTED_UNIT_CONVERSION")
            factor = Decimal(rule[2])
        for field in fields:
            check(field not in factors, "BAD_NUMERIC_UNIT")
            factors[field] = factor
    check(factors.keys() == numbers and expected.keys() == labels, "MISSING_UNIT_RULE")
    _shared_quantity_unit(config)
    return factors, expected


def _table_units(config, header):
    """Enforce the same numeric and unit bindings for CLI, manifests and pasted tables."""
    tool, path = config["tool"], config["path"]
    key = path[-1]
    columns = {col["target"]: col for col in config["columns"]}
    numbers = {name for name, col in columns.items() if col["type"] in NUMERIC}
    check("quantity" not in columns or "quantity" in numbers, "EXPECTED_TABLE_QUANTITIES_AND_AMOUNTS")
    if len(path) == 1:
        extra = _OTHER_QUANTITIES.get(tool, {}).get(key, set()) & columns.keys()
        check(extra <= numbers, "EXPECTED_TABLE_QUANTITIES_AND_AMOUNTS")
        check(all(columns[k]["type"] in {"decimal", "integer"} for k in extra), "EXPECTED_EXACT_QUANTITY")
    if not (len(path) == 1 and key in PASTE_TABLES.get(tool, ())
            or tool == "contract_period_review" and path == ["qs", "records"]):
        return
    quantities = {"records": {"quantity"}, "stock": {"quantity", "held", "reserved", "available"},
                  "deliveries": {"quantity", "received"}, "quotes": {"pack"}}.get(key, set())
    money = {"quotes": {"unit_price_vnd", "freight_vnd"}, "records": set(),
             "deliveries": set(), "stock": set()}.get(key, {"amount_vnd"})
    check(numbers == quantities | money, "EXPECTED_TABLE_QUANTITIES_AND_AMOUNTS")
    check(all(columns[k]["type"] in {"decimal", "integer"} for k in quantities), "EXPECTED_EXACT_QUANTITY")
    if quantities:
        check(columns.get("unit", {}).get("type") == "unit", "EXPECTED_QUANTITY_UNIT")
    for rule in config["units"]:
        fields = set(rule["fields"])
        if not fields & money:
            check(fields == quantities and rule["to"] == header.get("unit")
                  and rule["column"] == columns["unit"]["source"], "EXPECTED_QUANTITY_UNIT")


def _destination(packet, config):
    check(isinstance(packet, dict) and set(packet) == {"tool", "args", "assets"}
          and packet["tool"] == config["tool"] and isinstance(packet["args"], dict)
          and isinstance(packet["assets"], dict) and len(packet["assets"]) <= 512, "INVALID_PACKET")
    tool = reviews.directory().get(config["tool"])
    bound = assignment_tables.destination(packet, config)
    check(bound or (tool and Schema(tool[1]["inputSchema"]).is_valid(packet["args"])), "UNKNOWN_REVIEW_OR_BAD_ARGS")
    for name in packet["assets"]:
        valid_id(name)
    asset = packet["assets"].get(config["asset"])
    check(isinstance(asset, dict) and (bound or config["asset"] in packet["args"].values()), "MISSING_OR_UNBOUND_ASSET")
    scope = asset.get("scope") if isinstance(asset.get("scope"), dict) else asset
    for key in ("project", "as_of"):
        if key in scope:
            actual = scope[key]
            if key == "as_of" and isinstance(actual, str):
                actual = actual.split("T", 1)[0]
            check(actual == config[key], "PACKET_SCOPE_MISMATCH")
    current = asset
    for key in config["path"]:
        check((isinstance(current, dict) and type(key) is str and key in current)
              or (isinstance(current, list) and type(key) is int and key < len(current)), "ARRAY_PATH_NOT_FOUND")
        parent, current = current, current[key]
    check(isinstance(current, list) and all(isinstance(row, dict) for row in current), "EXPECTED_OBJECT_ARRAY")
    targets = {c["target"] for c in config["columns"]}
    check(not current or targets == {k for row in current for k in row}, "TARGET_COLUMN_MISMATCH")
    _table_units(config, parent)
    if config["tool"] == "progress_quantity_track":
        # An empty template has no existing row whose keys can establish the required amounts.
        for argument, amounts in _PROGRESS_AMOUNTS.items():
            if packet["args"][argument] == config["asset"]:
                check(amounts <= targets, "MISSING_QUANTITY_COLUMN")
    return current


def _xlsx(data, sheet):
    # Shared preflight rejects formulas (including cached ones), links, hidden cells and macros.
    try:
        rows = tables._xlsx(data)
        first = next(rows, None)
        try:
            from defusedxml.ElementTree import fromstring
            with ZipFile(BytesIO(data)) as archive:
                workbook = fromstring(archive.read("xl/workbook.xml"), forbid_dtd=True)
            titles = [node.get("name") for node in workbook.iter() if node.tag.endswith("}sheet")]
            check(titles == [sheet], "WORKSHEET_MISMATCH")
            yield first
            yield from rows
        finally:
            rows.close()
    except ImportError as exc:
        raise ValueError("XLSX_READER_UNAVAILABLE") from exc
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("INVALID_XLSX") from exc


def _records(data, suffix, sheet):
    if suffix == ".json":
        rows = _json(data, source=True)
        if isinstance(rows, dict):
            rows = [rows]
        check(isinstance(rows, list) and 0 < len(rows) <= MAX_ROWS, "EXPECTED_JSON_ROWS")
        for i, row in enumerate(rows, 1):
            check(isinstance(row, dict), "EXPECTED_JSON_OBJECT")
            _headers(list(row))
            yield i, row
        return
    rows = (_xlsx(data, sheet) if suffix == ".xlsx" else
            csv.reader(StringIO(data.decode("utf-8-sig"), newline=""), strict=True))
    try:
        titles = next(rows, None)
        check(titles, "MISSING_HEADER_ROW")
        if suffix == ".csv" and len(titles) == 1 and any(c in titles[0] for c in (";", "\t")):
            raise ValueError("CSV_USE_COMMA_DELIMITER")
        _headers(titles)
        for i, values in enumerate(rows, 2):
            check(i <= MAX_ROWS + 1, "TOO_MANY_ROWS")
            if suffix == ".xlsx" and len(values) < len(titles):
                values.extend([None] * (len(titles) - len(values)))
            check(len(values) == len(titles), f"BAD_COLUMN_COUNT_AT_ROW_{i}")
            yield i, dict(zip(titles, values))
    finally:
        if suffix == ".xlsx":
            rows.close()


def _numeric(value, kind, factor, spec=None):
    check(type(value) in (int, Decimal, str, float), "EXPECTED_NUMERIC_CELL")
    if (type(value) is str and spec is None and kind != "integer"
            and re.fullmatch(r"-?[1-9][0-9]{0,2}(?:\.[0-9]{3}){2,}", value)):
        raise ValueError("UNDECLARED_NUMBER_GROUPING")
    source = table_numbers.parse(value, r"-?(?:0|[1-9][0-9]{0,17})(?:\.[0-9]{1,12})?",
                                 spec=spec, integer=kind == "integer")
    check(type(value) not in (int, float) or abs(value) < 10**15, "USE_TEXT_FOR_LONG_NUMBERS")
    with localcontext() as context:
        context.prec = 48
        number = source * factor
        check(abs(number) < 10**18, "NUMBER_OUTSIDE_RANGE")
        if kind == "decimal":
            return format(number.normalize(), "f")
        if number == int(number):
            return int(number)
        check(kind != "integer", "FRACTIONAL_INTEGER")
        result = float(number)
        check(Decimal(str(result)) == number, "USE_DECIMAL_TEXT")
        return result


def _cell(value, col, factors, units, spec=None):
    kind = col["type"]
    check(value is not _NONFINITE, "INVALID_NUMBER")
    check(value is not _NOT_PLAIN, "EXPECTED_PLAIN_DECIMAL")
    if value is None or value == "":
        check(col.get("nullable") and kind != "unit", "REQUIRED_CELL")
        return None
    if kind == "unit":
        original, converted = units[col["source"]]
        check(value == original, "SOURCE_UNIT_MISMATCH")
        return converted
    if kind == "text":
        check(type(value) is str and 0 < len(value) <= 512 and value == value.strip() and value.isprintable(),
              "EXPECTED_TEXT_CELL")
        check(not value.startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")), "FORMULA_LIKE_CELL")
        return value
    if kind == "date":
        return _day(value)
    if kind == "boolean":
        check(type(value) is bool or value in ("true", "false"), "EXPECTED_BOOLEAN")
        return value is True or value == "true"
    return _numeric(value, kind, factors[col["target"]], spec)


def _original(value):
    if isinstance(value, (date, time)):
        return value.isoformat()
    return str(value) if isinstance(value, Decimal) else value


def _convert(raw, source, config, preview, factors, units):
    columns = config["columns"]
    names = {c["source"] for c in columns}
    output, evidence = [], []
    for index, row in _records(raw, source.suffix.lower(), config["source"]["sheet"]):
        preview["rows"] += 1
        if names != row.keys():
            raise ValueError(f"COLUMN_MISMATCH_AT_ROW_{index}")
        converted, errors = {}, []
        for col in columns:
            key = col["source"]
            try:
                converted[col["target"]] = _cell(row[key], col, factors, units, config.get("number_format"))
            except ValueError as exc:
                issue = dict(row=index, column=key, target=col["target"], error=str(exc))
                if str(exc) in NUMBER_HINTS:
                    issue["hint"] = NUMBER_HINTS[str(exc)]
                errors.append(issue)
        if errors:
            preview["invalid_rows"] += 1
            preview["errors"].extend(errors[:MAX_ERRORS - len(preview["errors"])])
            continue
        entry = dict(source_row=index, target_index=len(output), values={k: _original(v) for k, v in row.items()})
        if not output:
            preview["first"] = dict(source_row=index, original=entry["values"], mapped=converted)
            preview["source_columns"] = list(row)
        evidence.append(entry)
        output.append(converted)
    check(preview["rows"], "MISSING_INPUT_ROWS")
    return output, evidence


def _normalized_format(packet, table):
    """The packet reader must not apply the source or template locale a second time."""
    if table["path"] != ["rows"]:
        return
    asset = packet["assets"][table["asset"]]
    if "scope" not in asset or not ("table" in asset or "revision" in asset):
        return
    decimals = [c["target"] for c in table["columns"] if c["type"] == "decimal"]
    # A normalized row uses a dot even when the source declared a grouping dot.
    # Avoid introducing metadata in existing packets that have no ambiguous text.
    if "number_format" in asset or any(
            re.fullmatch(r"-?[0-9]+\.[0-9]{3}", row[k] or "") for row in asset["rows"] for k in decimals):
        asset["number_format"] = dict(decimal=".", thousands=None)


def _write_pair(path, packet, evidence):
    path = _local(path)
    check(path.suffix.lower() == ".json" and path.parent.is_dir(), "OUTPUT_REQUIRES_NEW_JSON_IN_EXISTING_DIRECTORY")
    sidecar = _local(path.with_name(path.name + ".sources.json"))
    check(not path.exists() and not sidecar.exists(), "OUTPUT_ALREADY_EXISTS")
    created = []
    try:
        for dest, raw in ((sidecar, evidence), (path, packet)):
            with dest.open("xb") as stream:
                created.append((dest, dest.stat()))
                stream.write(raw)
    except OSError:
        # Only remove files opened exclusively by this call, never pre-existing inputs.
        for dest, original in created:
            if dest.exists() and not dest.is_symlink() and dest.stat().st_ino == original.st_ino:
                dest.unlink()
        raise
    return dict(packet=path.name, evidence=sidecar.name)


def run(packet, mapping=None, source=None, output=None, *, manifest=None):
    """Return a bounded preview. Only publish the pair if every row passed all checks."""
    preview = dict(valid=False, rows=0, invalid_rows=0, first=None, errors=[], written=None)
    if manifest is not None:
        if mapping is not None or source is not None:
            preview["errors"].append(dict(error="AMBIGUOUS_INPUT_MODE"))
            return preview
        from servers.workbench_manifest import run as import_manifest
        return import_manifest(packet, manifest, output)
    if mapping is None or source is None:
        preview["errors"].append(dict(error="EXPECTED_MAP_AND_SOURCE"))
        return preview
    try:
        mapping, packet = _local(mapping), _local(packet)
        check(mapping.suffix.lower() == packet.suffix.lower() == ".json", "EXPECTED_JSON_CONFIGURATION")
        map_raw = _read(mapping, MAX_MAP)
        config = _json(map_raw)
        source = Path(source)
        factors, units = _mapping(config, source)
        source = _local(source)
        template = _read(packet, MAX_FILE)
        document = _json(template)
        target = _destination(document, config)
        preview.update({k: config[k] for k in ("tool", "asset", "path", "project", "as_of", "columns", "units")})
        if "number_format" in config:
            preview["number_format"] = config["number_format"]
        preview["replaced_rows"] = len(target)
        raw = _read(source, tables.MAX_BYTES)
        info = config["source"]
        digest = sha256(raw).hexdigest()
        check(info.get("sha256", digest) == digest, "SOURCE_CHANGED")
        preview["source"] = dict(info, sha256=digest)
        mapped, rows = _convert(raw, source, config, preview, factors, units)
        if preview["errors"]:
            return preview
        header = assignment_tables.manifest(document)
        target[:] = mapped
        _normalized_format(document, config)
        assignment_tables.seal(document, header, [config], info["revision"])
        packet_bytes = encode(document)
        check(len(packet_bytes) <= MAX_FILE, "PACKET_TOO_LARGE")
        proof = dict(profile="workbench-evidence-v1", config=config, source_sha256=digest,
                     map_sha256=sha256(map_raw).hexdigest(), template_sha256=sha256(template).hexdigest(),
                     packet_sha256=sha256(packet_bytes).hexdigest(), rounding="none",
                     source_columns=preview["source_columns"], rows=rows)
        proof_bytes = encode(proof)
        check(len(proof_bytes) <= MAX_FILE, "EVIDENCE_TOO_LARGE")
        if output is not None:
            preview["written"] = _write_pair(output, packet_bytes, proof_bytes)
        preview["valid"] = True
    except (ValueError, OSError, TypeError, csv.Error, RecursionError, ArithmeticError, KeyError, AttributeError) as exc:
        if len(preview["errors"]) < MAX_ERRORS:
            preview["errors"].append(dict(error=str(exc)[:256]))
    return preview


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet", required=True, type=Path, help="Original packet.json")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--map", type=Path, dest="mapping", help="Explicit JSON column map for one table")
    mode.add_argument("--manifest", type=Path, help="Versioned, local set of authorized source tables")
    parser.add_argument("--source", type=Path, help="Authorized local CSV, XLSX or JSON file for --map")
    parser.add_argument("--output", type=Path, help="New packet filename. Omit for preview only.")
    args = parser.parse_args(argv)
    if (args.mapping is None) != (args.source is None):
        parser.error("--source must be provided with --map only")
    result = run(**vars(args))
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
    return 0 if result["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
