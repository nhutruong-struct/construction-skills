"""Read-only MCP contract for a single RevitBridge wall snapshot."""
from jsonschema import Draft202012Validator

from servers.onboarding_schema import obj, pick, string, tool
from servers.verify_revit import review


def spec():
    def nullable(schema):
        return {"anyOf": [schema, {"type": "null"}]}

    code = dict(string(128), pattern=r"^[\w.() -]+$")
    identifier = dict(type="integer", minimum=1, maximum=2**63 - 1)
    coordinate = dict(type="number", minimum=-1e9, maximum=1e9)
    point = obj(x=coordinate, y=coordinate, z=coordinate)
    distance = dict(type="number", minimum=0.001, maximum=1e9)
    expected = obj(element_id=identifier, level_id=identifier, type_id=identifier,
                   length_mm=distance, height_mm=distance, thickness_mm=nullable(distance))
    details = obj(elementId=identifier, category=string(64), typeId=identifier, levelId=identifier,
                  location=obj(type=pick("curve"), unit=pick("mm"), start=point, end=point,
                               length=distance),
                  boundingBox=obj(unit=pick("mm"), min=point, max=point))
    width = obj(typeId=identifier, canonicalUnit=pick("mm"), canonicalValue=distance)
    inputs = obj(source=code, revision=code, expected=expected,
                 details=details, thickness=nullable(width))
    # This tool supplies one gross wall only. The QS operator must verify openings
    # and assign any BOQ code separately before using it for net quantities.
    row = obj(wall_id=dict(string(19), pattern="^[1-9][0-9]*$"),
              length_mm=dict(type="integer", minimum=1, maximum=1_000_000),
              height_mm=dict(type="integer", minimum=1, maximum=100_000),
              thickness_mm=dict(type="number", minimum=0.001, maximum=5000),
              count=dict(type="integer", const=1), boq={"type": "null"},
              openings=dict(type="array", maxItems=0, items={"type": "null"}))
    quantity = nullable(dict(string(96), pattern=r"^[0-9]+(?:\.[0-9]+)?$"))
    outputs = obj(source=code, revision=code, element_id=identifier,
                  wall_ok={"type": "boolean"}, qs_ready={"type": "boolean"},
                  gross_m2=quantity, gross_m3=quantity,
                  issues=dict(type="array", items=string(128), maxItems=16),
                  qs_wall=nullable(row), write_allowed=dict(type="boolean", const=False))
    return tool("revit_check_wall",
                "Đối chiếu ID, tầng, loại tường (Type) và số đo của một tường Revit thẳng, đứng, "
                "có mặt đứng hình chữ nhật. Trích một dòng revit_get_element_details, lấy Width theo Type từ "
                "revit_get_type_parameters bằng canonicalValue mm hoặc để thickness=null khi thiếu. "
                "Dùng expected.thickness_mm=null nếu chưa giao bề dày. Chỉ dùng qs_wall khi qs_ready. "
                "Khối lượng thô chưa trừ lỗ mở, chưa gán BOQ. Không đọc trực tiếp hay sửa Revit.",
                inputs, outputs)


def run(args):
    if not Draft202012Validator(spec()["inputSchema"]).is_valid(args):
        raise ValueError("INVALID_WALL_SNAPSHOT")
    for value in (args["source"], args["revision"]):
        if not value.isprintable() or value.strip() != value or ".." in value or value == ".":
            raise ValueError("EXPECTED_DOCUMENT_CODE_OR_REVISION")
    details = args["details"]
    expected = dict(args["expected"])
    if expected["thickness_mm"] is None:
        del expected["thickness_mm"]
    result = review(expected, details=details, thickness=args["thickness"])
    fields = ("wall_ok", "qs_ready", "gross_m2", "gross_m3", "issues", "qs_wall", "write_allowed")
    return dict(source=args["source"], revision=args["revision"], element_id=details["elementId"],
                **{key: result[key] for key in fields})
