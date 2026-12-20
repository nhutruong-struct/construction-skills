"""Draft a small, read-only Revit work package from one supplied snapshot."""
from collections import Counter, defaultdict
from copy import deepcopy
from fractions import Fraction
import re


def _array(item, limit):
    return {"type": "array", "items": item, "minItems": 0, "maxItems": limit}


def _number(low, high, kind="number"):
    return {"type": kind, "minimum": low, "maximum": high}


def _nullable(item):
    return {"anyOf": [item, {"type": "null"}]}


def spec():
    from servers.onboarding_schema import obj, pick, string, tool

    token = r"[a-zA-Z0-9][a-zA-Z0-9_-]*(?:\.[a-zA-Z0-9_-]+)*"
    code = dict(string(64), pattern=f"^{token}$")
    empty_code = dict(code, minLength=0, pattern=f"^(?:{token})?$")
    label = dict(string(96), pattern=r"^(?!.*\.\.)[\wÀ-ỹ][\wÀ-ỹ .,+()°%×-]*$")
    value = dict(string(120), minLength=0, pattern=r"^(?!.*\.\.)[\wÀ-ỹ .,+()°%×-]*$")
    flag = {"type": "boolean"}
    binding = pick("Instance", "Type")
    scope = obj(element_ids=_array(code, 8), sheet_ids=_array(code, 6),
                view_ids=_array(code, 36), complete=flag)

    xyz = _number(-10_000_000, 10_000_000)
    location = dict(type_id=code, level_id=empty_code, host_id=empty_code,
                    point_mm=obj(x=xyz, y=xyz, z=xyz))
    definition = obj(key=label, binding=binding, value=value, writable=flag, required=flag)
    family_type = obj(id=code, family=label, name=label, host_kind=empty_code,
                      instance_count=_number(-1, 10_000_000, "integer"),
                      parameters=_array(definition, 12))
    element = obj(id=code, **location, parameters=_array(obj(key=label, value=value, writable=flag), 12))
    target = dict(id=code, action=pick("create", "update"), family=label, type_name=label)
    want = dict(key=label, binding=binding)
    request = obj(**target, **location, parameters=_array(obj(**want, value=value), 12))
    model = obj(levels=_array(code, 32), hosts=_array(obj(id=code, kind=code, level_id=code), 32),
                types=_array(family_type, 16), elements=_array(element, 24), requests=_array(request, 8))

    xy, size = _number(-10_000, 10_000), _number(0.01, 10_000)
    center = dict(x_mm=xy, y_mm=xy)
    box = dict(**center, width_mm=size, height_mm=size)
    scale = _number(1, 100_000, "integer")
    view = obj(id=code, name=label, kind=pick("single", "legend", "unavailable"),
               scale=scale, width_mm=size, height_mm=size, placed_on=_array(code, 128))
    sheet = dict(id=code, action=pick("create", "existing"), number=code, title=label,
                 frame=obj(**box), existing=_array(obj(view_id=code, **box), 24))
    point = dict(view_id=code, **center)
    layout = obj(sheet_index=_array(obj(id=code, number=code), 256), views=_array(view, 36),
                 requests=_array(obj(**sheet, proposed=_array(obj(**point), 6)), 6))
    inputs = obj(source=code, revision=code, scope=scope, model=model, layout=layout)

    delta = obj(**want, target_id=code, before=_nullable(value), after=value)
    change = obj(**target, before=_nullable(obj(**location)), after=obj(**location),
                 parameters=_array(delta, 12))
    viewport = obj(**point, name=_nullable(label), scale=_nullable(scale),
                   width_mm=_nullable(size), height_mm=_nullable(size))
    table = obj(**sheet, proposed=_array(viewport, 6), expected_viewports=_number(0, 30, "integer"))
    outputs = obj(source=code, revision=code, scope=scope, status=pick("draft", "hold"),
                  write_allowed={"type": "boolean", "const": False},
                  changes=_array(change, 8), sheets=_array(table, 6),
                  stops=_array(obj(target=code, code=string(40), detail=string(320)), 256),
                  post_checks=_array(string(260), 6))
    return tool("revit_model_package",
                "Lập đề xuất tạo mới hoặc cập nhật cấu kiện thuộc Family đặt theo điểm, đồng thời bố trí khung nhìn (view) trên tờ bản vẽ (sheet) từ một "
                "bản trích RevitBridge. Tối đa 8 phần tử và 6 tờ, tọa độ mm. Trả trước/sau, "
                "điểm dừng và cách kiểm lại. Chỉ đọc dữ liệu đã cấp, không ghi hoặc phê duyệt.",
                inputs, outputs)


def _validate(value, schema):
    """Check the closed input subset even for callers outside the Hub."""
    kind = schema["type"]
    if kind == "object":
        fields = schema["properties"]
        if type(value) is not dict or value.keys() != fields.keys():
            raise ValueError("INVALID_FIELDS")
        for key, child in fields.items():
            _validate(value[key], child)
    elif kind == "array":
        if type(value) is not list or len(value) > schema["maxItems"]:
            raise ValueError("INVALID_LIST")
        for item in value:
            _validate(item, schema["items"])
    elif kind == "string":
        if type(value) is not str:
            raise ValueError("INVALID_TEXT")
        if "enum" in schema:
            if value not in schema["enum"]:
                raise ValueError("INVALID_OPTION")
        elif (not schema["minLength"] <= len(value) <= schema["maxLength"]
              or not value.isprintable() or not re.fullmatch(schema["pattern"], value)
              or (schema["minLength"] and value != value.strip())):
            raise ValueError("INVALID_TEXT")
    elif kind == "boolean":
        if type(value) is not bool:
            raise ValueError("INVALID_FLAG")
    elif (type(value) not in (int, float) or not schema["minimum"] <= value <= schema["maximum"]
          or (kind == "integer" and int(value) != value)):
        raise ValueError("INVALID_NUMBER")


def _index(rows):
    indexed = {row["id"]: row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError("DUPLICATE_ID")
    return indexed


def _scope(expected, requested, kind, stop):
    if len(set(expected)) != len(expected):
        raise ValueError("DUPLICATE_SCOPE")
    for key in expected:
        if key not in requested:
            stop(key, "MISSING_REQUEST", f"Thiếu đề xuất cho {kind} trong phạm vi.")
    for key in requested:
        if key not in expected:
            stop(key, "OUT_OF_SCOPE", f"Đề xuất ngoài danh sách {kind} được giao.")


def _location(row):
    return {k: row[k] for k in ("type_id", "level_id", "host_id", "point_mm")}


def _check_temporary_ids(model, layout, stop):
    # A temporary ID must also be unambiguous outside its own table.
    reserved = set(model["levels"])
    for table in (model["types"], model["hosts"], layout["views"]):
        reserved.update(row["id"] for row in table)
    for sheet in layout["requests"]:
        reserved.update(p["view_id"] for p in sheet["existing"] + sheet["proposed"])
    sheet_ids = {s["id"] for s in layout["sheet_index"] + layout["requests"]}
    sheet_ids.update(sid for view in layout["views"] for sid in view["placed_on"])
    element_ids = {e["id"] for e in model["elements"] + model["requests"]}
    conflicts = set()
    for rows, other in ((model["requests"], sheet_ids), (layout["requests"], element_ids)):
        for row in rows:
            target = row["id"]
            if row["action"] == "create" and (target in reserved or target in other):
                conflicts.add(target)
    for target in sorted(conflicts):
        stop(target, "ID_COLLISION", "Mã tạm trùng ID của đối tượng khác trong gói. Chọn mã tạm duy nhất.")


def _check_positions(elements, requests, stop):
    # Compare the final points, excluding vacated locations and each update's own old point.
    def key(row):
        point = row["point_mm"]
        return row["type_id"], row["level_id"], row["host_id"], point["x"], point["y"], point["z"]

    occupied = {key(row): eid for eid, row in elements.items() if eid not in requests}
    for row in sorted(requests.values(), key=lambda r: r["action"] == "create"):
        target = row["id"]
        other = occupied.setdefault(key(row), target)
        if other != target:
            stop(target, "DUPLICATE_POSITION",
                 f"Trùng điểm đặt XYZ với {other} cùng Type, tầng và phần tử chủ. Kiểm tra nguy cơ dựng chồng.")


def _parameters(request, family_type, current, additions, stop):
    target = request["id"]
    definitions = defaultdict(list)
    for p in (family_type or {}).get("parameters", []):
        definitions[p["key"], p["binding"]].append(p)
    existing = defaultdict(list)
    for p in (current or {}).get("parameters", []):
        existing[p["key"]].append(p)

    deltas, sent = [], set()
    for item in request["parameters"]:
        key, binding, value = item["key"], item["binding"], item["value"]
        pair = key, binding
        if pair in sent:
            raise ValueError("DUPLICATE_PARAMETER_REQUEST")
        sent.add(pair)
        instance = binding == "Instance"
        owner = target if instance else request["type_id"]
        before = None
        if not value.strip():
            stop(target, "BLANK_VALUE", f"Thiếu giá trị mới của {binding} {key}.")
        matches = definitions.get(pair, [])
        if not matches:
            if any(name == key for name, _ in definitions):
                stop(target, "WRONG_BINDING", f"{key} không thuộc cấp {binding}.")
            else:
                stop(target, "PARAMETER_MISSING", f"Chưa tìm thấy định nghĩa {binding} {key}.")
        elif len(matches) > 1:
            stop(target, "AMBIGUOUS_PARAMETER", f"Trùng định nghĩa {binding} {key}. Cần đối chiếu ID hoặc GUID.")
        else:
            definition = matches[0]
            writable = definition["writable"]
            if not instance:
                before = definition["value"]
                count = family_type["instance_count"]
                if value != before:
                    if count < 0:
                        stop(target, "TYPE_USAGE_UNKNOWN", f"Chưa biết số phần tử dùng Type {owner} khi đổi {key}.")
                    elif count + additions > 1:
                        stop(target, "SHARED_TYPE", f"Đổi {key} của Type {owner} ảnh hưởng {count} phần tử "
                             f"hiện có và {additions} phần tử dự kiến thêm. Rà phạm vi hoặc đề xuất tách Type.")
            elif request["action"] == "update":
                values = existing[key]
                if len(values) != 1:
                    stop(target, "INSTANCE_UNCLEAR", f"Cần đúng một giá trị Instance {key} trong bản trích.")
                else:
                    before = values[0]["value"]
                    writable = writable and values[0]["writable"]
            if before != value and not writable:
                stop(target, "READ_ONLY", f"Tham số {binding} {key} chỉ đọc.")
        deltas.append(dict(key=key, binding=binding, target_id=owner, before=before, after=value))

    for (key, binding), matches in definitions.items():
        if (key, binding) in sent or not any(p["required"] for p in matches):
            continue
        values = existing[key] if binding == "Instance" and request["action"] == "update" else matches
        if len(matches) != 1 or len(values) != 1 or not values[0]["value"].strip():
            stop(target, "REQUIRED_VALUE", f"Cần xác minh hoặc bổ sung {binding} {key} bắt buộc.")
    return deltas


def _model(model, scope, stop):
    types, hosts = _index(model["types"]), _index(model["hosts"])
    elements, requests = _index(model["elements"]), _index(model["requests"])
    _scope(scope["element_ids"], requests, "phần tử", stop)
    _check_positions(elements, requests, stop)
    additions = Counter(r["type_id"] for r in requests.values() if r["action"] == "create")
    counts = Counter(e["type_id"] for e in elements.values())
    changes, type_values = [], {}
    for target, request in requests.items():
        current = elements.get(target)
        if request["action"] == "create" and current:
            stop(target, "ELEMENT_EXISTS", "Mã dự kiến tạo đã có trong bản trích.")
        if request["action"] == "update" and not current:
            stop(target, "ELEMENT_MISSING", "Thiếu phần tử cần cập nhật.")
        if current and current["level_id"] not in model["levels"]:
            stop(target, "SOURCE_LEVEL", "Chưa xác minh được tầng hiện tại của phần tử.")
        type_id, level, host = request["type_id"], request["level_id"], request["host_id"]
        if host == target or (current and current["host_id"] == target):
            stop(target, "SELF_HOST", "Phần tử không thể tự làm phần tử chủ. Kiểm lại ID host.")
        family_type = types.get(type_id)
        if not family_type:
            if not any(t["family"] == request["family"] for t in types.values()):
                stop(target, "FAMILY_MISSING", "Chưa thấy Family trong danh mục Type đã đọc.")
            stop(target, "TYPE_MISSING", f"Chưa thấy Type {type_id} trong danh mục.")
        else:
            if family_type["family"] != request["family"]:
                stop(target, "FAMILY_MISMATCH", f"Type {type_id} thuộc Family {family_type['family']}.")
            if family_type["name"] != request["type_name"]:
                stop(target, "TYPE_MISMATCH", f"Tên Type đã đọc là {family_type['name']}.")
            if 0 <= family_type["instance_count"] < counts[type_id]:
                stop(target, "TYPE_COUNT", "Số phần tử dùng Type nhỏ hơn số đã đọc.")
            expected = family_type["host_kind"]
            if expected and not host:
                stop(target, "HOST_REQUIRED", f"Family cần phần tử chủ thuộc nhóm {expected}.")
            elif host and (host not in hosts or hosts[host]["kind"] != expected):
                stop(target, "HOST_MISMATCH", "Thiếu phần tử chủ hoặc sai nhóm host của Family.")
            elif host and hosts[host]["level_id"] != level:
                stop(target, "HOST_LEVEL", "Tầng của phần tử chủ khác tầng đề xuất.")
        if level not in model["levels"]:
            stop(target, "LEVEL_MISSING", "Chưa xác minh được tầng đề xuất.")
        if current and (current["type_id"] != type_id or current["host_id"] != host):
            stop(target, "TYPE_OR_HOST_CHANGE", "Đổi Type hoặc phần tử chủ cần kiểm riêng cách gán lại tham số.")
        parameters = _parameters(request, family_type, current, additions[type_id], stop)
        for delta in parameters:
            if delta["binding"] == "Type":
                pair = type_id, delta["key"]
                if type_values.setdefault(pair, delta["after"]) != delta["after"]:
                    stop(target, "TYPE_CONFLICT", f"Có nhiều giá trị đề xuất cho {delta['key']} của Type {type_id}.")
        changes.append(dict(id=target, action=request["action"], family=request["family"],
                            type_name=request["type_name"], before=_location(current) if current else None,
                            after=_location(request), parameters=parameters))
    return changes


def _bounds(box):
    # Compare decimal millimetres exactly, including odd widths and edge contact.
    x, y, w, h = (Fraction(str(box[k])) for k in ("x_mm", "y_mm", "width_mm", "height_mm"))
    return x - w / 2, y - h / 2, x + w / 2, y + h / 2


def _check_boxes(sheet, proposed, stop):
    left, bottom, right, top = _bounds(sheet["frame"])
    occupied = []
    for row in [*sheet["existing"], *proposed]:
        if row["width_mm"] is None:
            continue
        vid = row["view_id"]
        x0, y0, x1, y1 = _bounds(row)
        if x0 < left or x1 > right or y0 < bottom or y1 > top:
            stop(sheet["id"], "OUTSIDE_FRAME", f"Khung view {vid} vượt vùng đặt cho phép.")
        for other, (a, b, c, d) in occupied:
            if x0 < c and x1 > a and y0 < d and y1 > b:
                stop(sheet["id"], "OVERLAP", f"Khung view {vid} chồng lên view {other}.")
        occupied.append((vid, (x0, y0, x1, y1)))


def _layout(layout, scope, stop):
    index, views = _index(layout["sheet_index"]), _index(layout["views"])
    requests = _index(layout["requests"])
    _scope(scope["sheet_ids"], requests, "tờ", stop)
    proposed = dict.fromkeys(p["view_id"] for s in requests.values() for p in s["proposed"])
    _scope(scope["view_ids"], proposed, "view", stop)
    numbers, used = defaultdict(set), defaultdict(set)
    for sheet in [*index.values(), *requests.values()]:
        numbers[sheet["number"].casefold()].add(sheet["id"])
    for sid, sheet in requests.items():
        for viewport in sheet["existing"]:
            vid = viewport["view_id"]
            if sid in used[vid]:
                stop(sid, "VIEW_REUSED", f"Trùng view {vid} trên cùng tờ hiện hữu.")
            used[vid].add(sid)
    for vid, view in views.items():
        for sid in view["placed_on"]:
            if sid in requests and sid not in used[vid]:
                stop(sid, "MISSING_VIEWPORT", f"Thiếu khung hiện có của view {vid}.")
            used[vid].add(sid)

    sheets = []
    for sid, sheet in requests.items():
        number = sheet["number"]
        if len(numbers[number.casefold()]) > 1:
            stop(sid, "DUPLICATE_SHEET", f"Số tờ {number} bị trùng. Đối chiếu danh mục tờ.")
        if sheet["action"] == "create":
            if sid in index or sheet["existing"]:
                stop(sid, "SHEET_EXISTS", "Tờ dự kiến tạo đã có mã hoặc viewport hiện hữu.")
        elif sid not in index or index[sid]["number"] != number:
            stop(sid, "SHEET_MISMATCH", "Mã và số tờ hiện hữu chưa khớp danh mục.")
        if not sheet["proposed"]:
            stop(sid, "NO_PLACEMENT", "Tờ chưa có đề xuất đặt view.")
        rows = []
        for point in sheet["proposed"]:
            vid = point["view_id"]
            view = views.get(vid)
            row = {**point, **{k: view[k] if view else None for k in ("name", "scale", "width_mm", "height_mm")}}
            rows.append(row)
            if not view:
                stop(sid, "VIEW_MISSING", f"Thiếu view {vid}, chưa kiểm được khung.")
                continue
            if view["kind"] == "unavailable":
                stop(sid, "VIEW_UNAVAILABLE", f"View {vid} chưa đủ điều kiện đặt lên tờ.")
            if sid in used[vid] or (used[vid] and view["kind"] != "legend"):
                other_sheet = sid if sid in used[vid] else min(used[vid])
                stop(sid, "VIEW_REUSED", f"View {vid} đã có hoặc được đề xuất trên tờ {other_sheet}.")
            used[vid].add(sid)
        _check_boxes(sheet, rows, stop)
        sheets.append({**sheet, "proposed": rows, "expected_viewports": len(sheet["existing"]) + len(rows)})
    return sheets


def run(args):
    """Return proposals, never executable operations or authority to change a model."""
    _validate(args, spec()["inputSchema"])
    scope = args["scope"]
    if not args["model"]["requests"] and not args["layout"]["requests"]:
        raise ValueError("EMPTY_PACKAGE")
    stops = []

    def stop(target, code, detail):
        if len(stops) >= 256:
            raise ValueError("SPLIT_PACKAGE")
        stops.append(dict(target=target, code=code, detail=detail))

    if not scope["complete"]:
        stop(args["source"], "INCOMPLETE_SNAPSHOT", "Bản trích chưa đủ phạm vi. Bổ sung trước khi trình kiểm.")
    _check_temporary_ids(args["model"], args["layout"], stop)
    changes = _model(args["model"], scope, stop)
    sheets = _layout(args["layout"], scope, stop)
    checks = ["Đối chiếu mã tài liệu, lần sửa mới và biên nhận. Nếu kết quả chưa rõ, dừng và không lặp lệnh."]
    if changes:
        created = sum(c["action"] == "create" for c in changes)
        checks.extend([
            f"Nếu thực hiện đủ lô, số phần tử tăng {created}. Ghép mã tạm với ID mới. "
            "So Family, Type, tầng, host và điểm XYZ (mm) với từng dòng đề xuất.",
            "Đọc lại từng giá trị ở đúng ID Instance hoặc Type. Kiểm cả phần tử ngoài lô dùng chung Type.",
        ])
    if sheets:
        checks.append("Đối chiếu số tờ, khung tên, số viewport, ID view, tỷ lệ, tâm và kích thước trên giấy. "
                      "Rà nhãn, lề và chồng lấn.")
    return deepcopy(dict(source=args["source"], revision=args["revision"], scope=scope,
                         status="hold" if stops else "draft", write_allowed=False, changes=changes, sheets=sheets,
                         stops=stops, post_checks=checks))
