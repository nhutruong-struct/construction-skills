"""Read bounded, flat extracts. Product profiles describe pilot data, not native files."""
from collections import Counter
import csv
from datetime import datetime
from decimal import Decimal
from io import StringIO

from servers import table_numbers, tables
from servers.storage import check


# Group names and geometry keys needed in addition to stable member and element IDs.
PROFILES = {
    "ETABS": ({"reaction", "force", "displacement", "width", "warning"}, ("level", "grid")),
    "SAFE": ({"reaction", "displacement", "thickness", "warning"}, ("level", "grid", "point")),
    "SAP2000": ({"reaction", "force", "displacement", "width", "warning"}, ("node_i", "node_j")),
    "CSiBridge": ({"reaction", "force", "displacement", "width", "warning"},
                  ("alignment", "span", "stage")),
}
RESULTS = {"reaction", "force", "displacement"}
SCALES = {
    "kN": {"N": Decimal("0.001"), "kN": Decimal(1)},
    "kN·m": {"N·mm": Decimal("0.000001"), "N·m": Decimal("0.001"),
             "kN·mm": Decimal("0.001"), "kN·m": Decimal(1)},
    "mm": {"m": Decimal(1000), "mm": Decimal(1)},
}
BASE = {"table", "scope_id", "revision", "member_id", "element_id", "value", "unit"}
POSITION = ("level", "grid", "point", "node_i", "node_j", "alignment", "span", "stage")
FIELDS = BASE | set(POSITION) | {"axis", "station", "combination", "step", "component", "mode",
                                 "section", "material", "connection"}
LIMIT = 2500


def label(value):
    return (isinstance(value, str) and 0 < len(value) <= 128 and value == value.strip()
            and value.isprintable() and not value.startswith(("=", "+", "-", "@")))


def number(value, *, canonical=False):
    """Bound precision and range before arithmetic. Booleans and nonfinite values never qualify."""
    try:
        return table_numbers.parse(value, r"[+-]?[0-9]{1,15}(?:\.[0-9]{1,9})?", canonical=canonical)
    except ValueError:
        return None


def dimension(kind, component):
    if kind in ("width", "thickness") and component == kind:
        return "mm"
    if kind == "displacement" and component in ("Ux", "Uy", "Uz"):
        return "mm"
    if kind in ("reaction", "force"):
        if component in ("Fx", "Fy", "Fz", "P", "V2", "V3"):
            return "kN"
        if component in ("Mx", "My", "Mz", "T", "M2", "M3"):
            return "kN·m"
    return None


def scaled(value, unit, target, *, canonical=False):
    n = number(value, canonical=canonical)
    factor = SCALES.get(target, {}).get(unit) if isinstance(unit, str) else None
    return None if n is None or factor is None else n * factor


def _read(ctx, key):
    fmt = ctx.kind(key)
    check(fmt in {"json", "csv", "xlsx"}, "CSI_EXPECTED_TABLE")
    raw = ctx.read(key)
    check(0 < len(raw) <= tables.MAX_BYTES, "CSI_TABLE_SIZE")
    if fmt == "json":
        rows = ctx.json(key)
        check(isinstance(rows, list) and 0 < len(rows) <= LIMIT and isinstance(rows[0], dict),
              "CSI_EXPECTED_JSON_ROWS")
        headers = sorted(rows[0])
        check(all(isinstance(row, dict) and row.keys() == rows[0].keys() for row in rows),
              "CSI_INCONSISTENT_HEADERS")
        return headers, rows
    try:
        stream = (tables._xlsx(raw) if fmt == "xlsx" else
                  csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True))
        headers = next(stream, [])
        check(0 < len(headers) <= tables.MAX_COLS and len(set(headers)) == len(headers),
              "CSI_INVALID_HEADERS")
        rows = []
        for cells in stream:
            if fmt == "xlsx" and len(cells) < len(headers):
                cells += [None] * (len(headers) - len(cells))
            check(len(rows) < LIMIT and len(cells) == len(headers), "CSI_TABLE_SHAPE")
            rows.append(dict(zip(headers, cells)))
        check(rows, "CSI_EMPTY_TABLE")
        return headers, rows
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("CSI_UNREADABLE_TABLE") from exc


def _issue(row, profile, units):
    kind = row["kind"]
    if kind not in PROFILES[profile][0]:
        return "Bảng ngoài phạm vi cấu hình " + profile
    if kind == "warning":
        return "Cảnh báo phân tích cần kỹ sư rà soát"
    if not all(row.get(k) for k in ("member_id", "element_id", *PROFILES[profile][1])):
        return "Thiếu mã hoặc vị trí cấu kiện theo cấu hình " + profile
    if kind in RESULTS:
        if row.get("mode") != "single":
            return "Kết quả bao hoặc thiếu xác nhận kết quả đồng thời"
        if not all(row.get(k) for k in ("combination", "step", "axis", "station")):
            return "Thiếu tổ hợp, bước, trục hoặc vị trí lấy kết quả"
    component = row.get("component")
    target = dimension(kind, component)
    if not target:
        return "Thiếu hoặc sai thành phần kết quả"
    if units is not None and units.get(component) != row["unit"]:
        return "Đơn vị khác hoặc thiếu trong khai báo nguồn"
    n = scaled(row["value"], row["unit"], target, canonical=True)
    if n is None:
        return "Giá trị hoặc đơn vị không hợp lệ"
    if kind not in RESULTS and n <= 0:
        return "Kích thước phải dương"
    return ""


def read_rows(ctx, key, profile, scope, revision, *, config=None, units=None):
    headers, raw = _read(ctx, key)
    check(0 < len(headers) <= tables.MAX_COLS and all(label(h) for h in headers), "CSI_INVALID_HEADERS")
    columns = config.get("columns") if config is not None else {h: h for h in headers}
    kinds = config.get("tables") if config is not None else {"reaction": "reaction"}
    check(isinstance(columns, dict) and BASE <= columns.keys() <= FIELDS
          and all(label(v) for v in columns.values()) and set(columns.values()) == set(headers)
          and len(columns) == len(headers), "CSI_COLUMN_MAP")
    check(isinstance(kinds, dict) and all(label(k) and label(v) for k, v in kinds.items()),
          "CSI_TABLE_MAP")
    spec = table_numbers.number_format(config or {})
    rows = []
    # Published # references include a header row. JSON diagnostics index the array from one.
    json_rows = ctx.kind(key) == "json"
    for index, record in enumerate(raw, 2):
        row = {}
        problem = ""
        source = record[columns["table"]]
        numeric = label(source) and kinds.get(source) in RESULTS | {"width", "thickness"}
        for field, header in columns.items():
            value = record[header]
            if field == "value" and numeric:
                value = table_numbers.localize(value, spec, index - 1 if json_rows else index, header)
            if field == "value" and number(value, canonical=True) is not None:
                value = str(value)
            elif value is None or value == "":
                value = ""
            elif not label(value):
                problem = "Ô không hợp lệ hoặc mã không ở dạng văn bản"
                value = ""
            row[field] = value
        row["kind"] = kinds.get(row["table"], "unsupported")
        row["ref"] = f"{key}#{index}"
        if row["scope_id"] != scope or row["revision"] != revision:
            problem = "Sai phạm vi hoặc lần sửa"
        row["issue"] = problem or _issue(row, profile, units)
        rows.append(row)
    return headers, rows


def import_data(args, ctx):
    config = ctx.json(args["mapping_id"])
    units = ctx.json(args["units_id"])
    check(isinstance(config, dict) and all(label(args[k]) and config.get(k) == args[k]
          for k in ("product", "version", "scope_id", "analysis_revision"))
          and args["product"] in PROFILES, "CSI_PROFILE_MISMATCH")
    check(isinstance(units, dict) and all(label(k) and label(v) for k, v in units.items()), "CSI_UNIT_MAP")
    check(all(label(config.get(k)) for k in ("model_id", "run_id", "exported_at", "filter")),
          "CSI_MISSING_PROVENANCE")
    check(datetime.fromisoformat(config["exported_at"]).tzinfo is not None, "CSI_EXPORT_TIME")
    source_hash = ctx.inspect(args["source_id"])["sha256"]
    strict = "load_evidence" in config or "requires_load_check" in config or "receiving_from" in config
    if strict:
        from servers.equipment_loads import validate_export
        validate_export(config, source_hash)
    headers, rows = read_rows(ctx, args["source_id"], args["product"], args["scope_id"],
                              args["analysis_revision"], config=config, units=units)
    if strict:
        model = config["load_evidence"]["model"][0]
        for row in rows:
            if row["kind"] in RESULTS and not row["issue"] and any(
                    row.get(k) != model[k] for k in ("axis", "component", "combination", "step")):
                row["issue"] = "Trục, thành phần, tổ hợp hoặc bước khác biên nhận lần tính"
    return dict(format="csi-extract-1", inputs=dict(args), mapping=config, units=units,
                source_sha256=source_hash, headers=headers,
                counts=dict(Counter(r["table"] for r in rows)), records=rows)
