"""Audit UTF-8 text DXF and stage layer-only edits without opening CAD."""
import io


TOOLS = {"cad_audit", "cad_propose_layers"}


def _drawing(data):
    import ezdxf

    if len(data) > 32 * 1024 * 1024:
        raise ValueError("Expected text DXF up to 32 MiB")
    if b"\0" in data:
        raise ValueError("DXF_ENCODING_UTF8_REQUIRED · Lưu lại tệp DXF dạng văn bản UTF-8.")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("DXF_ENCODING_UTF8_REQUIRED · Lưu lại tệp DXF dạng văn bản UTF-8.") from exc
    if not text.rstrip().endswith("EOF"):
        raise ValueError("Incomplete text DXF")
    try:
        doc = ezdxf.read(io.StringIO(text, newline=None))
    except Exception as exc:
        raise ValueError("Malformed DXF") from exc
    if doc.dxfversion < "AC1021":
        raise ValueError("Save as DXF R2007 or newer")
    return doc


def _serialize(doc):
    stream = io.StringIO()
    doc.write(stream)
    data = stream.getvalue().encode("utf-8")
    _drawing(data)
    return data


def _rule(row, doc):
    from ezdxf.lldxf.validator import is_valid_layer_name

    allowed = {"name", "color", "linetype"}
    if not isinstance(row, dict) or not set(row) <= allowed:
        raise ValueError("Use only name, color and linetype for each layer")
    name = row.get("name")
    if (not isinstance(name, str) or not name.strip() or name != name.strip()
            or len(name) > 255 or not name.isprintable() or "|" in name or not is_valid_layer_name(name)):
        raise ValueError("Invalid or externally referenced layer name")
    color = row.get("color", 7)
    if type(color) is not int or not 1 <= color <= 255:
        raise ValueError("Invalid ACI layer color")
    line = row.get("linetype", "Continuous")
    if not isinstance(line, str) or line not in doc.linetypes or line.upper() in {"BYLAYER", "BYBLOCK"}:
        raise ValueError("Layer linetype must exist in this drawing")
    return name


def _row(subject, rule, detail, outcome="fail"):
    return {"subject": subject[:512], "rule": rule, "detail": detail[:512], "outcome": outcome}


def _audit(doc, table):
    rows = []
    for field, objects in (("blocks", doc.blocks), ("layouts", doc.layouts),
                           ("dimension_styles", doc.dimstyles)):
        for name in table.get(field, []):
            if name not in objects:
                rows.append(_row(name, field, f"Missing required {field} entry"))
    patterns = {v.casefold() for v in table.get("hatch_patterns", [])}
    for layout in doc.layouts:
        for item in layout:
            kind = item.dxftype()
            subject = f"{layout.name}/{kind}/{item.dxf.handle}"
            if kind == "HATCH" and patterns and item.dxf.pattern_name.casefold() not in patterns:
                rows.append(_row(subject, "hatch_patterns", f"Unexpected hatch {item.dxf.pattern_name}"))
            if kind == "DIMENSION" and item.dxf.dimstyle not in doc.dimstyles:
                rows.append(_row(subject, "dimension_styles", "Dimension style not found"))
            if kind == "INSERT" and item.dxf.name not in doc.blocks:
                rows.append(_row(subject, "blocks", "Block definition not found"))
            if kind in {"ACAD_PROXY_ENTITY", "OLE2FRAME", "PDFUNDERLAY", "IMAGE", "DGNUNDERLAY"}:
                rows.append(_row(subject, "external", "External or opaque content not evaluated", "unknown"))
    return rows


def run(name, args, ctx):
    if name not in TOOLS:
        raise ValueError("Unsupported DXF operation")
    editing = name == "cad_propose_layers"
    table_key = "layer_table_id" if editing else "standard_id"
    fields = ["drawing_id", table_key] + (["revision"] if editing else [])
    for key in fields:
        if not isinstance(args, dict) or key not in args:
            raise ValueError(f"DXF_FIELD_MISSING · Bổ sung trường {key}.")
    source = args["drawing_id"]
    if editing and args["revision"] != ctx.revision(source):
        raise ValueError("Drawing revision changed")
    doc = _drawing(ctx.read(source))
    table = ctx.json(args[table_key])
    extras = {"blocks", "layouts", "dimension_styles", "hatch_patterns"}
    allowed = {"layers"} if editing else {"layers"} | extras
    if not isinstance(table, dict) or not table or set(table) - allowed:
        raise ValueError("Unsupported DXF standard")
    for key in extras & set(table):
        if not isinstance(table[key], list) or not all(isinstance(s, str) and s.strip() for s in table[key]):
            raise ValueError("Expected a list of DXF names")
    layers = table.get("layers", [])
    if not isinstance(layers, list) or len(layers) > 500 or (editing and not layers):
        raise ValueError("Expected up to 500 layer rules")
    rows, seen = [], set()
    for i, spec in enumerate(layers, 1):
        if isinstance(spec, dict) and "name" not in spec:
            raise ValueError(f"DXF_LAYER_FIELD_MISSING · Bổ sung trường name ở lớp thứ {i}.")
        layer_name = _rule(spec, doc)
        if layer_name.casefold() in seen:
            raise ValueError("Duplicate layer definition")
        seen.add(layer_name.casefold())
        if layer_name not in doc.layers:
            if editing:
                doc.layers.add(layer_name, color=spec.get("color", 7),
                               linetype=spec.get("linetype", "Continuous"))
            rows.append(_row(layer_name, "layer_missing", f"Create layer {spec}", "info" if editing else "fail"))
            continue
        layer = doc.layers.get(layer_name)
        changes = []
        if "color" in spec and layer.color != spec["color"]:
            changes.append(f"ACI {layer.color} → {spec['color']}")
        if "linetype" in spec and layer.dxf.linetype.casefold() != spec["linetype"].casefold():
            changes.append(f"Linetype {layer.dxf.linetype} → {spec['linetype']}")
        if not changes:
            continue
        locked = layer.is_locked() or layer.dxf.flags & 16
        if editing:
            if locked or layer_name.casefold() in ("0", "defpoints") or layer.dxf.hasattr("true_color"):
                raise ValueError("Protected, locked or true-color layer. No proposal created.")
            if "color" in spec:
                layer.color = spec["color"]
            if "linetype" in spec:
                layer.dxf.linetype = spec["linetype"]
        rows.append(_row(layer_name, "layer_locked" if locked else "layer_properties",
                         ", ".join(changes), "info" if editing else "fail"))
    if editing:
        if not rows:
            raise ValueError("No DXF layer changes required")
        return {"proposal_id": ctx.propose("dxf", _serialize(doc), source_id=source),
                "affected": len(rows), "report_id": ctx.report(rows)}
    rows.extend(_audit(doc, table))
    return {"deviations": sum(r["outcome"] == "fail" for r in rows),
            "unsupported": sum(r["outcome"] == "unknown" for r in rows), "report_id": ctx.report(rows)}
