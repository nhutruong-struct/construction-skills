"""MCP projection of a four-line readback. The caller establishes the document pin."""
from math import isfinite

from jsonschema import Draft202012Validator

from servers.onboarding_schema import obj, pick, string, tool
from servers.verify_cad import review


def spec():
    coord = {"type": "number", "minimum": -1e12, "maximum": 1e12}
    size = {"type": "number", "exclusiveMinimum": 0, "maximum": 2e12}
    point = obj(x=coord, y=coord, z=coord)
    handle = {"type": "string", "pattern": "^[0-9A-Fa-f]{1,16}$", "maxLength": 16}
    rows = {"type": "array", "minItems": 4, "maxItems": 4}
    fields = dict(handle=handle, type=pick("Line", "LINE"), layer=string(512),
                  start=point, end=point, length=size)
    color = {"type": "integer", "minimum": 0, "maximum": 256}
    raw = obj(**fields, color_index=color, extents=obj(min=point, max=point))
    line = {"anyOf": [raw, obj(**fields)]}
    return tool("cad_check_rectangle",
                "Kiểm tra bốn đoạn LINE tạo thành đường bao chữ nhật, các cạnh song song với trục X hoặc Y trên mặt phẳng Z=0. "
                "Use after confirming a pinned millimetre DWG, model space and four complete "
                "dwg_query_entities geometry rows. Supply color_index and extents together "
                "or omit both for compact rows. Compare against independent spans in mm. "
                "No active drawing access, no editing.",
                obj(source=string(), revision=string(), insunits=pick("Millimeters"),
                    space=pick("model"), layer=string(512), width_mm=size, height_mm=size,
                    entities=dict(rows, items=line)),
                obj(source=string(), revision=string(), status=pick("review_required"),
                    write_allowed={"const": False, "type": "boolean"}, layer=string(512),
                    handles=dict(rows, items=handle), line_count={"type": "integer", "const": 4},
                    corner_count={"type": "integer", "const": 4}, closed={"type": "boolean", "const": True},
                    units=pick("mm"), width_mm=size, height_mm=size,
                    perimeter_mm={"type": "number"}, area_mm2={"type": "number"}, tolerance_mm=size))


def run(args):
    if not isinstance(args, dict) or args.get("insunits") != "Millimeters" or args.get("space") != "model":
        raise ValueError("EXPECTED_MODEL_MM")
    # Direct Python callers bypass the Hub's schema and JSON encoding checks.
    if not Draft202012Validator(spec()["inputSchema"]).is_valid(args):
        raise ValueError("INVALID_CAD_SNAPSHOT")
    for line in args["entities"]:
        for point in line.get("extents", {}).values():
            if not all(map(isfinite, point.values())):
                raise ValueError("BAD_MM")
    outcome = review(args["entities"], args["layer"], args["width_mm"], args["height_mm"])
    return dict(source=args["source"], revision=args["revision"], **outcome)
