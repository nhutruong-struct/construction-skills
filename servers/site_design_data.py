"""Small, scoped registers for the survey and design reviews."""
from collections import defaultdict
import csv
from io import StringIO
import re

from servers import table_numbers, tables
from servers.storage import check


def text(value):
    return (isinstance(value, str) and 0 < len(value) <= 96 and value == value.strip()
            and value.isprintable() and not value.startswith(("=", "+", "-", "@")))


def number(value, *, canonical=False):
    try:
        return table_numbers.parse(value, r"[+-]?[0-9]{1,12}(?:\.[0-9]{1,6})?", canonical=canonical)
    except ValueError:
        return None


# Only apply separator rules to measured fields. Grid references, identifiers
# and parameter values declared as text can contain punctuation.
_NUMERIC = frozenset("""
    x y z x_m y_m dx_mm dy_mm dz_mm limit limit_mm tolerance quantity value thickness_mm
    area_m2 min_m2 target_m2 min_clear_m target_clear_m clear_m from_m to_m collar_m
    width_m height_m length expected_count clashes
""".split())


def yes(v):
    return v is True or v == "true"


def no(v):
    return v is False or v == "false"


def _flat(ctx, key):
    kind = ctx.kind(key)
    raw = ctx.read(key)
    check(kind in ("csv", "xlsx") and 0 < len(raw) <= tables.MAX_BYTES, "DESIGN_EXPECTED_TABLE")
    try:
        records = (tables._xlsx(raw) if kind == "xlsx" else
                   csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True))
        names = next(records, [])
        check(0 < len(names) <= tables.MAX_COLS and all(text(n) for n in names)
              and len(set(names)) == len(names), "DESIGN_BAD_HEADER")
        rows = []
        for cells in records:
            if kind == "xlsx":
                cells.extend([None] * (len(names) - len(cells)))
            check(len(rows) < 2000 and len(cells) == len(names), "DESIGN_BAD_TABLE")
            rows.append(dict(zip(names, cells)))
        return rows
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("DESIGN_UNREADABLE_TABLE") from exc


def registers(args, ctx, names, *, independent=(), headers=None):
    scope = None
    result = {}
    origins = set()
    for name in names:
        key = args[name + "_id"]
        packet = ctx.json(key)
        check(isinstance(packet, dict) and text(packet.get("scope")) and text(packet.get("revision")),
              "DESIGN_MISSING_PROVENANCE")
        scope = scope or packet["scope"]
        check(scope == packet["scope"], "DESIGN_DIFFERENT_SCOPE")
        check(("rows" in packet) != ("table_id" in packet), "DESIGN_TABLE_SOURCE")
        if headers is not None:
            headers[name] = {k: v for k, v in packet.items() if k not in ("rows", "table_id")}
        table_id = packet.get("table_id", key)
        # Two revision envelopes can still point to the same physical input table.
        # Equal measurements from separate sources are valid and must remain comparable.
        if name in independent:
            check(isinstance(table_id, str) and table_id not in origins, "DESIGN_DISTINCT_SOURCES")
            origins.add(table_id)
        rows = packet.get("rows") if "rows" in packet else _flat(ctx, table_id)
        check(isinstance(rows, list) and len(rows) <= 2000 and all(isinstance(r, dict) for r in rows),
              "DESIGN_EXPECTED_ROWS")
        rev = packet["revision"]
        spec = table_numbers.number_format(packet)
        result[name] = []
        for i, row in enumerate(rows, 2):
            check(row.get("scope", scope) == scope, "DESIGN_DIFFERENT_SCOPE")
            check(not any(k.startswith("_") for k in row), "DESIGN_PRIVATE_COLUMN")
            record = dict(row, _ref=f"{table_id}@{rev}#{i}", _rev=rev)
            for field in row:
                if field not in _NUMERIC:
                    continue
                if field == "value" and row.get("value_unit") == "text":
                    continue
                # Keep legacy # references stable. Report the actual JSON array position from one.
                value = table_numbers.localize(row[field], spec, i - 1 if "rows" in packet else i, field)
                if (field not in ("x", "y", "z") and type(value) is str
                        and re.fullmatch(r"[+-]?[0-9]+\.[0-9]{3}", value)):
                    value += "0"  # Preserve all digits on a subsequent text-only read.
                record[field] = value
            result[name].append(record)
    return result


def groups(rows, *fields):
    found = defaultdict(list)
    for row in rows:
        key = tuple(row.get(k) for k in fields)
        check(all(text(x) for x in key), "DESIGN_INVALID_KEY_" + "_".join(fields))
        found[key].append(row)
    return found


def single(group):
    return group[0] if len(group) == 1 else {}


def references(rows):
    return " | ".join(r["_ref"] for r in rows)


def finding(subject, rule, outcome, detail, recipient, **fields):
    return dict(subject=subject[:512], rule=rule, outcome=outcome, detail=detail[:512],
                recipient=recipient, **fields)


def pack(rows, **summary):
    if not rows:
        rows.append(finding("Nguồn", "design_empty", "unknown", "Thiếu dòng để đối chiếu",
                            "Người phụ trách hồ sơ"))
    counts = {status: sum(r["outcome"] == status for r in rows)
              for status in ("pass", "fail", "unknown", "warning")}
    return dict(rows=rows, summary=dict(summary, matched=counts["pass"], differences=counts["fail"],
                                        unresolved=counts["unknown"] + counts["warning"]))
