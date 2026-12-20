"""Measure rectangular walls from a supplied snapshot and compare BOQ quantities."""
from collections import defaultdict
from decimal import Context, Decimal, localcontext
import re

from servers.table_numbers import guard_quantity_text


_WALLS = 64
_OPENINGS = 32
_ITEMS = 64
_LENGTH = 1_000_000
_HEIGHT = 100_000
_THICKNESS = 5_000
_COUNT = 1_000
_CODE = r"[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*"
_QUANTITY = r"[0-9]{1,12}(?:\.[0-9]{1,12})?"
_THRESHOLD = r"[0-9]{1,6}(?:\.[0-9]{1,6})?"
_FIXED = ("all", "none")
_BY_AREA = ("above", "at_least")
_UNITS = ("m2", "m3")


def spec():
    from servers.onboarding_schema import obj, pick, string, tool

    def array(items, maximum, minimum=0):
        return dict(type="array", items=items, minItems=minimum, maxItems=maximum)

    def integer(maximum, minimum=1):
        return dict(type="integer", minimum=minimum, maximum=maximum)

    def nullable(schema):
        return {"anyOf": [schema, {"type": "null"}]}

    code = dict(string(48), pattern=f"^{_CODE}$")
    quantity = dict(string(25), pattern=f"^{_QUANTITY}$")
    delta = dict(string(26), pattern=f"^-?{_QUANTITY}$")
    threshold = dict(string(13), pattern=f"^{_THRESHOLD}$")
    rule = {"anyOf": [
        obj(mode=pick(*_FIXED), threshold_m2={"type": "null"}),
        obj(mode=pick(*_BY_AREA), threshold_m2=threshold),
    ]}
    position = obj(x_mm=integer(_LENGTH, 0), y_mm=integer(_HEIGHT, 0))
    opening = obj(opening_id=code, width_mm=integer(_LENGTH), height_mm=integer(_HEIGHT),
                  position=nullable(position))
    key = dict(item_code=code, unit=pick(*_UNITS))
    item = obj(**key, quantity=quantity)
    thickness = dict(type="number", minimum=1, maximum=_THICKNESS,
                     description="Chiều dày tường theo mm, tối đa 3 chữ số thập phân.")
    wall = obj(wall_id=code, length_mm=integer(_LENGTH), height_mm=integer(_HEIGHT),
               thickness_mm=thickness, count=integer(_COUNT),
               openings=array(opening, _OPENINGS), boq=nullable(obj(**key)))
    previous = obj(source=code, revision=code, items=array(item, _ITEMS))
    inputs = obj(source=code, revision=code, deduction=rule, walls=array(wall, _WALLS, 1),
                 previous_boq=nullable(previous))

    line = obj(source=code, revision=code, wall_id=code, count=integer(_COUNT),
               gross_m2=quantity, openings_m2=quantity, deducted_m2=quantity, net_m2=quantity,
               gross_m3=quantity, deducted_m3=quantity, net_m3=quantity,
               deducted_ids=array(code, _OPENINGS), unlocated_ids=array(code, _OPENINGS),
               boq=nullable(item))
    total = obj(**key, current=quantity, previous=nullable(quantity), delta=nullable(delta),
                status=pick("both", "current_only", "previous_only", "no_baseline"))
    outputs = obj(source=code, revision=code, deduction=rule,
                  previous_boq=nullable(obj(source=code, revision=code)),
                  lines=array(line, _WALLS, 1), totals=array(total, _WALLS + _ITEMS),
                  unmapped=array(code, _WALLS))
    return tool("qs_wall_boq",
                "Tính diện tích một mặt tường và thể tích tường. Chiều dày chính xác đến 0,001 mm, "
                "các kích thước khác dùng mm nguyên. Khai báo lỗ mở trên một tường, "
                "position là góc dưới trái hoặc null. Dùng ngưỡng m² từng lỗ dạng chuỗi "
                "cho above (>) hoặc at_least (>=), null cho all/none. Để boq=null khi "
                "chưa có mã, previous_boq=null khi thiếu kỳ trước. Đối soát theo mã và "
                "đơn vị, chênh lệch bằng kỳ này trừ kỳ trước. Chỉ lập bảng nháp.",
                inputs, outputs)


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _record(value, *fields):
    _require(isinstance(value, dict) and value.keys() == set(fields), "BAD_FIELDS")


def _rows(value, maximum, minimum=0):
    _require(isinstance(value, list) and minimum <= len(value) <= maximum, "BAD_BATCH")
    return value


def _code(value):
    _require(isinstance(value, str) and len(value) <= 48 and re.fullmatch(_CODE, value), "BAD_CODE")
    return value


def _unique(value, seen, reason):
    key = _code(value).lower()
    _require(key not in seen, reason)
    seen.add(key)


def _integer(value, maximum, minimum=1):
    _require(type(value) is int and minimum <= value <= maximum, "BAD_INTEGER")
    return value


def _thickness(value):
    _require(type(value) in (int, float) and 1 <= value <= _THICKNESS, "BAD_THICKNESS")
    # Enforce the decimal step here, avoiding floating-point multipleOf checks.
    thickness = Decimal(str(value))
    _require(thickness.as_tuple().exponent >= -3, "BAD_THICKNESS")
    return thickness


def _number(value, pattern):
    _require(isinstance(value, str) and len(value) <= 25 and re.fullmatch(pattern, value), "BAD_DECIMAL")
    return Decimal(value)


def _text(number):
    text = format(number, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _key(row, spellings):
    code, unit = _code(row["item_code"]), row["unit"]
    _require(unit in _UNITS, "BAD_UNIT")
    # Do not silently merge or split differently cased spellings of a BOQ code.
    _require(spellings.setdefault(code.lower(), code) == code, "AMBIGUOUS_CODE")
    return code, unit


def _rule(rule):
    _record(rule, "mode", "threshold_m2")
    mode, threshold = rule["mode"], rule["threshold_m2"]
    if mode in _FIXED:
        _require(threshold is None, "UNUSED_THRESHOLD")
        return mode, None
    _require(mode in _BY_AREA, "BAD_MODE")
    guard_quantity_text(threshold, "deduction.threshold_m2")
    return mode, _number(threshold, _THRESHOLD)


def _place(position, width, height, wall, rectangles):
    _record(position, "x_mm", "y_mm")
    x = _integer(position["x_mm"], _LENGTH, 0)
    y = _integer(position["y_mm"], _HEIGHT, 0)
    right, top = x + width, y + height
    _require(right <= wall["length_mm"] and top <= wall["height_mm"], "OUTSIDE_WALL")
    for left, bottom, x2, y2 in rectangles:
        _require(right <= left or top <= bottom or x >= x2 or y >= y2, "OPENING_OVERLAP")
    rectangles.append((x, y, right, top))


def _check_unlocated(length, height, rectangles, sizes):
    """Reject provably overlapping pairs without inventing any coordinates."""
    for i, (width, high) in enumerate(sizes):
        # Axis-aligned openings must be separable horizontally or vertically.
        for other_width, other_height in sizes[:i]:
            _require(width + other_width <= length or high + other_height <= height,
                     "OPENING_OVERLAP")
        for left, bottom, right, top in rectangles:
            _require(width <= max(left, length - right) or high <= max(bottom, height - top),
                     "OPENING_OVERLAP")


def _measure(wall, rule, current, spellings):
    mode, threshold = rule
    length = _integer(wall["length_mm"], _LENGTH)
    height = _integer(wall["height_mm"], _HEIGHT)
    thickness = _thickness(wall["thickness_mm"])
    count = _integer(wall["count"], _COUNT)
    _require(thickness <= min(length, height), "BAD_THICKNESS")
    depth = thickness / 1000
    gross = Decimal(length * height) / 1_000_000
    holes = deducted = Decimal(0)
    seen, rectangles, deducted_ids, unlocated = set(), [], [], {}
    for opening in _rows(wall["openings"], _OPENINGS):
        _record(opening, "opening_id", "width_mm", "height_mm", "position")
        name = opening["opening_id"]
        _unique(name, seen, "DUPLICATE_OPENING")
        w = _integer(opening["width_mm"], _LENGTH)
        h = _integer(opening["height_mm"], _HEIGHT)
        _require(w <= length and h <= height, "OUTSIDE_WALL")
        if opening["position"] is None:
            unlocated[name] = (w, h)
        else:
            _place(opening["position"], w, h, wall, rectangles)
        area = Decimal(w * h) / 1_000_000
        holes += area
        if (mode == "all" or (mode == "above" and area > threshold)
                or (mode == "at_least" and area >= threshold)):
            deducted += area
            deducted_ids.append(name)

    # Physical checks include even the openings the project does not deduct.
    _require(holes < gross, "OPENINGS_FILL_WALL")
    _check_unlocated(length, height, rectangles, list(unlocated.values()))
    gross *= count
    deducted *= count
    net = gross - deducted
    mapping = wall["boq"]
    item = None
    if mapping is not None:
        _record(mapping, "item_code", "unit")
        key = _key(mapping, spellings)
        quantity = net if key[1] == "m2" else net * depth
        current[key] += quantity
        item = dict(**mapping, quantity=_text(quantity))
    return dict(wall_id=wall["wall_id"], count=count,
                gross_m2=_text(gross), openings_m2=_text(holes * count),
                deducted_m2=_text(deducted), net_m2=_text(net),
                gross_m3=_text(gross * depth), deducted_m3=_text(deducted * depth),
                net_m3=_text(net * depth), deducted_ids=deducted_ids,
                unlocated_ids=list(unlocated), boq=item)


def _totals(current, previous, has_baseline):
    totals = []
    for key in sorted(current.keys() | previous.keys()):
        now, before = current.get(key, Decimal(0)), previous.get(key, Decimal(0))
        if not has_baseline:
            status = "no_baseline"
        elif key not in current:
            status = "previous_only"
        elif key not in previous:
            status = "current_only"
        else:
            status = "both"
        totals.append(dict(item_code=key[0], unit=key[1], current=_text(now),
                           previous=_text(before) if has_baseline else None,
                           delta=_text(now - before) if has_baseline else None, status=status))
    return totals


def run(args):
    """Return exact decimal strings, independent of the caller's decimal precision."""
    _record(args, "source", "revision", "deduction", "walls", "previous_boq")
    source, revision = _code(args["source"]), _code(args["revision"])
    rule = _rule(args["deduction"])
    previous, spellings = {}, {}
    baseline = args["previous_boq"]
    reference = None
    if baseline is not None:
        _record(baseline, "source", "revision", "items")
        reference = dict(source=_code(baseline["source"]), revision=_code(baseline["revision"]))
        for index, row in enumerate(_rows(baseline["items"], _ITEMS), 1):
            _record(row, "item_code", "unit", "quantity")
            key = _key(row, spellings)
            _require(key not in previous, "DUPLICATE_PREVIOUS_ITEM")
            guard_quantity_text(row["quantity"], f"previous_boq.items, dòng {index}, cột quantity")
            previous[key] = _number(row["quantity"], _QUANTITY)

    current = defaultdict(Decimal)
    lines, unmapped, seen = [], [], set()
    # m² has up to 6 fractional digits, depth in m has 6 more. Allow 12 integer digits.
    with localcontext(Context(prec=32)):
        for wall in _rows(args["walls"], _WALLS, 1):
            _record(wall, "wall_id", "length_mm", "height_mm", "thickness_mm", "count",
                    "openings", "boq")
            _unique(wall["wall_id"], seen, "DUPLICATE_WALL")
            line = _measure(wall, rule, current, spellings)
            lines.append(dict(source=source, revision=revision, **line))
            if line["boq"] is None:
                unmapped.append(line["wall_id"])
        totals = _totals(current, previous, baseline is not None)
    return dict(source=source, revision=revision, deduction=dict(args["deduction"]),
                previous_boq=reference, lines=lines, totals=totals, unmapped=unmapped)
