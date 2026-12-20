"""Bounded local intake for single-source reviews. No filesystem or network access."""
import csv
from hashlib import sha256
import json
from pathlib import PurePosixPath

from servers import workbench_input as inp
from servers.onboarding_schema import obj, pick, string
from servers.storage import check, encode

NAME = "review_table_import"
LIMIT = 128 * 1024
MAX_ROWS = 100
TABLES = inp.PASTE_TABLES


def definition():
    def group(item):
        return dict(type="array", items=item, minItems=1, maxItems=64)

    column = obj(source=string(180), target=string(180), type=pick(*inp.TYPES),
                 nullable=dict(type="boolean"))
    unit = obj(column={"anyOf": [string(180), dict(type="null")]}, fields=group(string(180)),
               rule=pick("identity", *inp.CONVERSIONS), **{"from": string(180), "to": string(180)})
    inputs = obj(tool=pick(*TABLES), project=string(180), as_of=string(10),
                 source_name=string(180), revision=string(180), authorized={"type": "boolean", "const": True},
                 template_json=string(LIMIT), table=string(180), data=string(LIMIT),
                 columns=group(column), units=dict(group(unit), minItems=0))
    separators = obj(decimal=pick(".", ","), thousands={"anyOf": [pick(".", ","), dict(type="null")]})
    inputs = dict(type="object", unevaluatedProperties=False,
                  oneOf=[inputs, obj(**inputs["properties"], number_format=separators)])
    return dict(domain="shared", phase=1, effect="read", strict=True, name=NAME,
                description="Import up to 100 CSV or JSON rows pasted into chat into one "
                "empty commercial-v1 table. Supply the JSON header with an empty array, a .csv or "
                ".json label, explicit column and unit mappings. Default to ungrouped integers for VND. "
                "For localized text declare number_format with decimal and thousands (null if unused). "
                "authorized is the caller's declaration and does not verify access. Even in read_only, "
                "stores a local draft and returns source_id. Exact repeats reuse that draft. "
                "No paths, overwrite or approval.",
                inputSchema=inputs, outputSchema=obj(source_id=string(), tool=string(),
                    revision=string(180), rows=dict(type="integer", minimum=1, maximum=MAX_ROWS),
                    sha256=string(64), source_sha256=string(64), mapping_sha256=string(64)))


def _header_keys(value):
    if isinstance(value, dict):
        for key, entry in value.items():
            check(inp._label(key), "INVALID_COLUMN_NAMES")
            _header_keys(entry)
    elif isinstance(value, list):
        for entry in value:
            _header_keys(entry)
    elif isinstance(value, str):
        check(not value.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")),
              "FORMULA_LIKE_CELL")


def run(ctx, args):
    label = args["source_name"]
    check(not any(c in label for c in "/\\:") and label not in (".", ".."), "NAME_ONLY_NO_PATH")
    source = PurePosixPath(label)
    check(source.suffix.lower() in {".csv", ".json"}, "PASTE_CSV_OR_JSON")
    request = encode(args)
    check(len(request) <= LIMIT, "SPLIT_TABLE_128_KIB")
    raw = args["data"].encode("utf-8")
    key, tool = args["table"], args["tool"]
    config = dict(profile="workbench-input-v1", asset="pasted", path=[key], tool=tool,
                  project=args["project"], as_of=args["as_of"], units=args["units"], columns=args["columns"],
                  source=dict(name=label, revision=args["revision"], sheet=None, authorized=args["authorized"]))
    if "number_format" in args:
        config["number_format"] = args["number_format"]
    factors, units = inp._mapping(config, source)
    try:
        header = inp._json(args["template_json"].encode("utf-8"))
        _header_keys(header)
        check(isinstance(header, dict) and header.get("profile") == "commercial-v1"
              and header.get(key) == [] and header.get("project") == args["project"]
              and isinstance(header.get("as_of"), str) and header["as_of"].split("T")[0] == args["as_of"],
              "EXPECTED_MATCHING_COMMERCIAL_HEADER_WITH_EMPTY_TABLE")
        packet = dict(tool=tool, args={"source_id": "pasted"}, assets={"pasted": header})
        target = inp._destination(packet, config)
        check(key in TABLES.get(tool, ()), "UNSUPPORTED_REVIEW_TABLE")
        preview = dict(rows=0, invalid_rows=0, errors=[])
        mapped, _ = inp._convert(raw, source, config, preview, factors, units)
    except (json.JSONDecodeError, csv.Error, RecursionError) as exc:
        raise ValueError("INVALID_PASTED_JSON_OR_CSV") from exc
    except ValueError as exc:
        if str(exc) == "CSV_USE_COMMA_DELIMITER":
            raise ValueError("CSV_USE_COMMA_DELIMITER · Dùng dấu phẩy để tách cột thay cho tab hoặc dấu chấm phẩy.") from exc
        raise
    check(preview["rows"] <= MAX_ROWS, "SPLIT_TABLE_100_ROWS")
    if preview["errors"]:
        error = preview["errors"][0]
        hint = " · " + error["hint"] if "hint" in error else ""
        raise ValueError("{error} · dòng {row}, cột {column}".format(**error) + hint)
    check(all(r.get("project") == args["project"] for r in mapped), "ROW_PROJECT_MISMATCH")
    target.extend(mapped)
    payload = encode(header)
    check(len(payload) <= LIMIT, "SPLIT_TABLE_128_KIB")
    return dict(source_id=ctx.put_pasted(sha256(request).hexdigest(), payload),
                rows=len(mapped), tool=tool, revision=args["revision"],
                sha256=sha256(payload).hexdigest(), source_sha256=sha256(raw).hexdigest(),
                mapping_sha256=sha256(encode(config)).hexdigest())
