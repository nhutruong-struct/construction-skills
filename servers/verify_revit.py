"""Check one supplied RevitBridge wall readback and prepare a gross QS row."""
from decimal import Context, Decimal, localcontext
from math import hypot


_IDS = ("element_id", "level_id", "type_id")
_NAMES = ("level_name", "type_name")
_QS_LIMITS = {"length_mm": 1_000_000, "height_mm": 100_000, "thickness_mm": 5_000}
_XY_TOLERANCE_MM = Decimal("0.001")


def _require(condition, issue):
    if not condition:
        raise ValueError(issue)


def _id(value):
    return type(value) is int and 0 < value < 2**63


def _number(value):
    # Reject booleans, strings, NaN, infinities and unbounded integers.
    return type(value) in (int, float) and -1e9 <= value <= 1e9


def _label(value):
    return (isinstance(value, str) and 0 < len(value) <= 512
            and value == value.strip() and value.isprintable())


def _check_expected(expected):
    fields = {*_IDS, *_NAMES, *_QS_LIMITS, "unit"}
    _require(isinstance(expected, dict) and expected.keys() <= fields, "fields")
    _require(expected.get("unit", "mm") == "mm", "unit")
    for key in _IDS:
        _require(_id(expected.get(key)), key)
    for key in _NAMES:
        if key in expected:
            _require(_label(expected[key]), key)
    for key in _QS_LIMITS:
        if key != "thickness_mm" or key in expected:
            _require(_number(expected.get(key)) and expected[key] > 0, key)


def _complete(data):
    _require(isinstance(data, dict) and data.get("success", True) is True
             and data.get("ok", True) is True and not data.get("truncated")
             and not data.get("error") and not data.get("errors"), "incomplete")
    operation = data.get("_operation", {})
    pending = ("waiting_for_user", "timed_out_running", "running", "queued", "interrupted_unknown")
    _require(isinstance(operation, dict) and operation.get("complete", True) is True
             and operation.get("execution") not in pending, "incomplete")


def _one(data, key, counters):
    """Accept a single result, its one-row array or the selected row."""
    if isinstance(data, dict) and key in data:
        _complete(data)
        for name, count in counters.items():
            if name in data:
                _require(type(data[name]) is int and data[name] == count, "count")
        data = data[key]
        _require(isinstance(data, list), "rows")
    if isinstance(data, list):
        _require(len(data) == 1, "count")
        data = data[0]
    _complete(data)
    return data


def _wall(row):
    _require(row.get("category") in ("Walls", "Wall", "OST_Walls")
             and row.get("categoryId", -2000011) == -2000011, "category")
    _require(_id(row.get("typeId")), "type_id")


def _identity(row, level_id, level_name, type_name):
    _wall(row)
    _require(_id(row.get("elementId")), "element_id")
    _require(_id(level_id), "level_id")
    measured = dict(element_id=row["elementId"], type_id=row["typeId"], level_id=level_id)
    for key, value in zip(_NAMES, (level_name, type_name)):
        if value is not None:
            _require(_label(value), key)
            measured[key] = value
    return measured


def _checked_box_height(box, start, end):
    _require(isinstance(box, dict) and box.get("unit") == "mm", "boundingBox.unit")
    bottom, top = box.get("min"), box.get("max")
    for point in (bottom, top):
        _require(isinstance(point, dict) and _number(point.get("z")), "boundingBox.z")
    _require(top["z"] > bottom["z"], "height_mm")
    # Compare and subtract the reported decimals, including at the tolerance limit.
    with localcontext(Context(prec=40)):
        for key in "xy":
            _require(_number(bottom.get(key)), f"boundingBox.min.{key}")
            _require(_number(top.get(key)), f"boundingBox.max.{key}")
            _require(bottom[key] < top[key], f"boundingBox.{key}.invalid_range")
            lower = Decimal(str(bottom[key])) - _XY_TOLERANCE_MM
            upper = Decimal(str(top[key])) + _XY_TOLERANCE_MM
            for name, point in (("start", start), ("end", end)):
                value = Decimal(str(point[key]))
                _require(lower <= value, f"boundingBox.min.{key}.excludes_{name}")
                _require(value <= upper, f"boundingBox.max.{key}.excludes_{name}")
        return float(Decimal(str(top["z"])) - Decimal(str(bottom["z"])))


def _details(data):
    row = _one(data, "elements", {"requested": 1, "returned": 1})
    result = _identity(row, row.get("levelId"), row.get("levelName"), row.get("typeName"))
    axis = row.get("location")
    _require(isinstance(axis, dict) and axis.get("type") == "curve", "location")
    _require(axis.get("unit") == "mm", "location.unit")
    length = axis.get("length")
    _require(_number(length) and length > 0, "length_mm")
    start, end = axis.get("start"), axis.get("end")
    for point in (start, end):
        _require(isinstance(point, dict) and all(_number(point.get(k)) for k in "xyz"),
                 "endpoints")
    # The bridge reports both endpoints and the curve length to 0.001 mm.
    chord = hypot(end["x"] - start["x"], end["y"] - start["y"])
    _require(start["z"] == end["z"] and chord > 0 and abs(chord - length) <= 0.002,
             "axis_not_straight_or_horizontal")
    height = _checked_box_height(row.get("boundingBox"), start, end)
    return dict(result, length_mm=length, height_mm=height)


def _values(row):
    values = row.get("parameters")
    _require(isinstance(values, list) and all(isinstance(p, dict) for p in values), "parameters")
    count = row.get("parameterCount", len(values))
    _require(type(count) is int and count == len(values) and not row.get("parameterErrors"), "incomplete")
    return values


def _parameter(values, key, name):
    hits = [p for p in values if p.get(key) == name]
    _require(len(hits) == 1, name + (".duplicate" if hits else ".missing"))
    _require(hits[0].get("hasValue", True) is True, name + ".empty")
    return hits[0]


def _mm(parameter, field):
    _require(parameter.get("canonicalUnit") == "mm", field + ".unit")
    _require(parameter.get("storageType", "Double") == "Double"
             and parameter.get("storage", "Double") == "Double", field + ".storage")
    value = parameter.get("canonicalValue")
    _require(_number(value) and value > 0, field)
    return value


def _parameters(data):
    if isinstance(data, dict):
        _require(data.get("includeReadOnly", True) is True, "incomplete")
    row = _one(data, "elements", {"requested": 1, "found": 1, "missing": 0})
    _require(row.get("found") is True, "not_found")
    values = _values(row)
    base = _parameter(values, "builtInParameter", "WALL_BASE_CONSTRAINT")
    level_id = base.get("rawValue")
    reference = base.get("referencedElement", {})
    _require(base.get("storageType", "ElementId") == "ElementId" and isinstance(reference, dict)
             and _id(reference.get("elementId", level_id))
             and reference.get("elementId", level_id) == level_id, "level_reference")
    result = _identity(row, level_id, reference.get("name"), row.get("name"))
    length = _parameter(values, "builtInParameter", "CURVE_ELEM_LENGTH")
    height = _parameter(values, "builtInParameter", "WALL_USER_HEIGHT_PARAM")
    for p in values:
        if p.get("builtInParameter") == "WALL_HEIGHT_TYPE":
            _require(p.get("rawValue") == -1, "constrained_top")
        if p.get("builtInParameter") in ("WALL_TOP_IS_ATTACHED", "WALL_BOTTOM_IS_ATTACHED"):
            _require(p.get("rawValue") == 0, "attached")
    return dict(result, length_mm=_mm(length, "length_mm"), height_mm=_mm(height, "height_mm"))


def _thickness(data, wall):
    _require(data is not None, "missing")
    if isinstance(data, dict):
        for key in ("missingElementIds", "elementsWithoutType", "missingTypeIds"):
            _require(not data.get(key), "incomplete")
    row = _one(data, "types", {"count": 1})
    _require(_id(row.get("typeId")) and row["typeId"] == wall.get("type_id"), "type_id")
    if "parameters" in row:
        _wall(row)
        if "type_name" in wall:
            _require(row.get("typeName") == wall["type_name"], "type_name")
        ids = row.get("sourceElementIds", [])
        _require(isinstance(ids, list) and (not ids or (_id(ids[0]) and ids == [wall["element_id"]])),
                 "element_id")
        width = _parameter(_values(row), "name", "Width")
    else:
        _require(row.keys() == {"typeId", "canonicalValue", "canonicalUnit"}, "fields")
        width = row
    return _mm(width, "value")


def _gross(actual, width_ok):
    # Keep the canonical type width, even when the Revit display rounds it.
    with localcontext(Context(prec=64)):
        area = Decimal(str(actual["length_mm"])) * Decimal(str(actual["height_mm"])) / 1_000_000
        volume = area * Decimal(str(actual["thickness_mm"])) / 1000 if width_ok else None
        return format(area.normalize(), "f"), format(volume.normalize(), "f") if width_ok else None


def _qs_wall(actual):
    sizes = {}
    for key, limit in _QS_LIMITS.items():
        value = actual[key]
        _require(1 <= value <= limit, key)
        if key == "thickness_mm":
            _require(Decimal(str(value)).as_tuple().exponent >= -3, key)
            sizes[key] = value
        else:
            _require(value == int(value), key)
            sizes[key] = int(value)
    _require(sizes["thickness_mm"] <= min(sizes["length_mm"], sizes["height_mm"]), "thickness_mm")
    return dict(wall_id=str(actual["element_id"]), **sizes, count=1, openings=[], boq=None)


def review(expected: dict, details=None, parameters=None, thickness=None) -> dict:
    """Check supplied readbacks only. A QS row requires a separate type width in mm."""
    issues, readings, actual = [], {}, {}
    qs_wall = gross_m2 = gross_m3 = None
    try:
        _check_expected(expected)
    except ValueError as error:
        issues.append(f"expected.{error}")
    if details is None and parameters is None:
        issues.append("wall.missing")
    for source, data, read in (("details", details, _details), ("parameters", parameters, _parameters)):
        if data is None:
            continue
        try:
            measured = read(data)
        except ValueError as error:
            issues.append(f"{source}.{error}")
            continue
        readings[source] = measured
        if isinstance(expected, dict):
            for key in (*_IDS, *_NAMES, "length_mm", "height_mm"):
                if key in expected and measured.get(key) != expected[key]:
                    issues.append(f"{source}.{key}.mismatch")
        for key, value in measured.items():
            if actual.setdefault(key, value) != value:
                issues.append(f"conflict.{key}")
    wall_ok = not issues
    if actual:
        try:
            actual["thickness_mm"] = _thickness(thickness, actual)
            if isinstance(expected, dict) and "thickness_mm" in expected:
                if actual["thickness_mm"] != expected["thickness_mm"]:
                    issues.append("thickness.mismatch")
        except ValueError as error:
            issues.append(f"thickness.{error}")
    if wall_ok:
        gross_m2, gross_m3 = _gross(actual, not issues)
    if not issues:
        try:
            qs_wall = _qs_wall(actual)
        except ValueError as error:
            issues.append(f"qs.{error}")
    return dict(ok=not issues, wall_ok=wall_ok, issues=issues, actual=actual, readings=readings,
                gross_m2=gross_m2, gross_m3=gross_m3, qs_ready=qs_wall is not None,
                qs_wall=qs_wall, write_allowed=False)
