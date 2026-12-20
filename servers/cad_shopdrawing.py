"""Plan a sheet of dimensioned 2D details from a bounded extract, without CAD or I/O."""
from collections import defaultdict
from itertools import combinations
from math import hypot
import re


_DETAILS = 6
_LINES = 12
_PARTS = 2 * _LINES - 1
_LIMIT = 10_000_000
_CODE = r"^[A-Za-z0-9][A-Za-z0-9_-]*$"
_AXIS_ISSUES = ("PART_DEVIATION", "TOTAL_DEVIATION", "SUM_DEVIATION", "CLOSURE", "TEXT_CONFLICT")
_ISSUES = ("FEATURE_CONFLICT", "FEATURE_OUTSIDE", "OUT_OF_FRAME",
           *(f"{axis}_{issue}" for axis in "XY" for issue in _AXIS_ISSUES))


def spec():
    from servers.onboarding_schema import obj, pick, string, tool

    def number(low, high):
        return {"type": "number", "minimum": low, "maximum": high}

    def array(item, low, high):
        return {"type": "array", "items": item, "minItems": low, "maxItems": high}

    def code(size):
        return {**string(size), "pattern": _CODE}

    ref = dict(source=code(64), revision=code(64), units=pick("mm"),
               tolerance_mm=number(0, 10),
               paper=obj(width_mm=number(50, 2000), height_mm=number(50, 2000),
                         margin_mm=number(0, 100),
                         scale={"type": "integer", "minimum": 1, "maximum": 500}))
    coord = number(-_LIMIT, _LIMIT)
    model = obj(x=coord, y=coord)
    line = dict(id=code(24), kind=pick("outline", "feature"))
    span = number(0.001, 2 * _LIMIT)
    reference = obj(parts_mm=array(span, 1, _PARTS), total_mm=span)
    detail = obj(code=code(16), lines=array(obj(**line, start=model, end=model), 3, _LINES),
                 x=reference, y=reference)

    # Even an overflowing trial placement has finite coordinates.
    paper_coord = number(0, _DETAILS * (2 * _LIMIT + 2000))
    point = obj(x=paper_coord, y=paper_coord)
    drawn = obj(**line, start=point, end=point, length_mm=number(0.001, 3 * _LIMIT))
    delta = number(-2 * _LIMIT, 2 * _LIMIT)
    dim = obj(p1=point, p2=point, base=point, measured_mm=span, reference_mm=span, delta_mm=delta)
    limit = _PARTS * 2 * _LIMIT
    chain = obj(axis=pick("X", "Y"), parts=array(dim, 1, _PARTS), overall=dim,
                sum_mm=span, reference_sum_mm=number(0.001, limit),
                sum_delta_mm=number(-limit, limit), closure_mm=number(-limit, limit))
    plan = obj(code=code(16), model_origin=model, paper_origin=point, title_at=point,
               bounds=obj(min=point, max=point), lines=array(drawn, 3, _LINES),
               area_mm2=number(0, (2 * _LIMIT) ** 2), perimeter_mm=number(0, _LINES * 3 * _LIMIT),
               chains=array(chain, 2, 2), issues=array(pick(*_ISSUES), 0, len(_ISSUES)))
    return tool(
        "cad_shopdrawing",
        "Lập bản vẽ triển khai thi công nháp (shop drawing) từ 1–6 chi tiết mặt bằng mm (tối đa 3 số lẻ). Mỗi chi tiết có "
        "một vòng LINE outline kín và các LINE feature bên trong. Cấp parts_mm theo các mốc "
        "đầu mút tăng dần trên X/Y và total_mm độc lập. scale là mẫu số tỷ lệ. "
        "Trả hình, mã và kích thước trên giấy, kiểm sai lệch và khung. Chỉ đọc, dừng để soát.",
        obj(**ref, details=array(detail, 1, _DETAILS)),
        obj(**ref, details=array(plan, 1, _DETAILS), status=pick("hold", "review_required"),
            write_allowed={"type": "boolean", "const": False}))


def _fields(value, *keys):
    if not isinstance(value, dict) or value.keys() != set(keys):
        raise ValueError("BAD_FIELDS")


def _array(value, low, high):
    if not isinstance(value, list) or not low <= len(value) <= high:
        raise ValueError("BAD_COUNT")
    return value


def _code(value, size):
    if not isinstance(value, str) or len(value) > size or not re.fullmatch(_CODE, value):
        raise ValueError("BAD_CODE")
    return value


def _ticks(value, low, high):
    # Work in integer micrometres. Never snap gaps shut or round a deviation into tolerance.
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError("BAD_MM")
    result = round(value * 1000)
    if result / 1000 != value:
        raise ValueError("BAD_PRECISION")
    return result


def _vertex(value):
    _fields(value, "x", "y")
    return tuple(_ticks(value[key], -_LIMIT, _LIMIT) for key in ("x", "y"))


def _cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on(a, b, p):
    return (_cross(a, b, p) == 0
            and min(a[0], b[0]) <= p[0] <= max(a[0], b[0])
            and min(a[1], b[1]) <= p[1] <= max(a[1], b[1]))


def _conflict(a, b, c, d):
    """Proper crossing, overlap or unsplit junction. Shared endpoints are fine."""
    return ((_cross(a, b, c) * _cross(a, b, d) < 0 and _cross(c, d, a) * _cross(c, d, b) < 0)
            or any(p not in (a, b) and _on(a, b, p) for p in (c, d))
            or any(p not in (c, d) and _on(c, d, p) for p in (a, b)))


def _inside(p, edges):
    inside = False
    for a, b in edges:
        if _on(a, b, p):
            return True
        if ((a[1] > p[1]) != (b[1] > p[1])
                and (_cross(a, b, p) > 0) == (b[1] > a[1])):
            inside = not inside
    return inside


def _outline(edges):
    """Walk a single simple ring, allowing unordered and reversed source LINEs."""
    adjacent = defaultdict(list)
    for a, b in edges:
        adjacent[a].append(b)
        adjacent[b].append(a)
    if len(edges) < 3 or any(len(neighbors) != 2 for neighbors in adjacent.values()):
        raise ValueError("OPEN_OR_BRANCHED")
    if any(_conflict(a, b, c, d) for (a, b), (c, d) in combinations(edges, 2)):
        raise ValueError("OUTLINE_INTERSECTION")

    start = min(adjacent)
    previous, current = start, min(adjacent[start])
    twice_area = 0
    for i in range(len(edges)):
        twice_area += _cross((0, 0), previous, current)
        if current == start:
            if i + 1 != len(edges):
                raise ValueError("MULTIPLE_OUTLINES")
            break
        first, second = adjacent[current]
        previous, current = current, second if previous == first else first
    if not twice_area:
        raise ValueError("ZERO_AREA")
    return abs(twice_area) / 2_000_000


def _geometry(rows, issues):
    lines, ids, edges = [], set(), set()
    outline, features = [], []
    for row in _array(rows, 3, _LINES):
        _fields(row, "id", "kind", "start", "end")
        key = _code(row["id"], 24).lower()
        if key in ids or row["kind"] not in ("outline", "feature"):
            raise ValueError("BAD_LINE")
        ids.add(key)
        a, b = _vertex(row["start"]), _vertex(row["end"])
        if a == b or (a, b) in edges or (b, a) in edges:
            raise ValueError("ZERO_OR_DUPLICATE_LINE")
        edges.add((a, b))
        (outline if row["kind"] == "outline" else features).append((a, b))
        lines.append((row["id"], row["kind"], a, b, hypot(b[0] - a[0], b[1] - a[1]) / 1000))

    area = _outline(outline)
    # Double both sides of a midpoint test to keep sub-micrometre offsets exact.
    doubled = [((2 * a[0], 2 * a[1]), (2 * b[0], 2 * b[1])) for a, b in outline]
    for i, (a, b) in enumerate(features):
        # A feature may end anywhere on the perimeter. A crossing or shared run is a conflict.
        for c, d in outline:
            if (_on(c, d, a) and _cross(c, d, b)) or (_on(c, d, b) and _cross(c, d, a)):
                continue
            if _conflict(a, b, c, d):
                issues.add("FEATURE_CONFLICT")
        if any(_conflict(a, b, c, d) for c, d in features[:i]):
            issues.add("FEATURE_CONFLICT")
        twice_mid = (a[0] + b[0], a[1] + b[1])
        if not (_inside(a, outline) and _inside(b, outline) and _inside(twice_mid, doubled)):
            issues.add("FEATURE_OUTSIDE")
    return lines, area


def _point(x, y, factor=1000):
    return {"x": round(x / factor, 6), "y": round(y / factor, 6)}


def _chain(axis, vertices, reference, project, factor, tolerance, issues):
    """Dimension the nearest witness at each projected station, outside the outline."""
    _fields(reference, "parts_mm", "total_mm")
    parts = [_ticks(v, 0.001, 2 * _LIMIT)
             for v in _array(reference["parts_mm"], 1, _PARTS)]
    total = _ticks(reference["total_mm"], 0.001, 2 * _LIMIT)
    normal = 1 - axis
    ordered = sorted(vertices, key=lambda p: (p[axis], -p[normal]))
    stations = list({p[axis]: p for p in ordered}.values())
    name = "XY"[axis]
    if len(parts) != len(stations) - 1:
        raise ValueError(f"{name}_STATION_COUNT")
    baseline = min(p[normal] for p in vertices)

    def check(delta, rule):
        if abs(delta) > tolerance:
            issues.add(f"{name}_{rule}")

    def dimension(a, b, expected, overall=False):
        distance = b[axis] - a[axis]
        delta = distance - expected
        check(delta, "TOTAL_DEVIATION" if overall else "PART_DEVIATION")
        # Allow 2.5 mm per character and 2 mm at each end for arrowheads.
        text = f"{distance / 1000:.3f}".rstrip("0").rstrip(".")
        if distance < (2.5 * len(text) + 4) * factor:
            issues.add(f"{name}_TEXT_CONFLICT")
        base = list(a)
        base[normal] = baseline - (16 if overall and len(parts) > 1 else 8) * factor
        return dict(p1=project(a), p2=project(b), base=project(base), measured_mm=distance / 1000,
                    reference_mm=expected / 1000, delta_mm=delta / 1000)

    spans = [b[axis] - a[axis] for a, b in zip(stations, stations[1:])]
    measured, design = sum(spans), sum(parts)
    check(measured - design, "SUM_DEVIATION")
    check(design - total, "CLOSURE")
    return dict(axis=name,
                parts=[dimension(a, b, v) for a, b, v in zip(stations, stations[1:], parts)],
                overall=dimension(stations[0], stations[-1], total, True),
                sum_mm=measured / 1000, reference_sum_mm=design / 1000,
                sum_delta_mm=(measured - design) / 1000, closure_mm=(design - total) / 1000)


def run(args):
    _fields(args, "source", "revision", "units", "tolerance_mm", "paper", "details")
    source, revision = _code(args["source"], 64), _code(args["revision"], 64)
    if args["units"] != "mm":
        raise ValueError("BAD_UNITS")
    tolerance = _ticks(args["tolerance_mm"], 0, 10)
    paper = args["paper"]
    _fields(paper, "width_mm", "height_mm", "margin_mm", "scale")
    scale = paper["scale"]
    if type(scale) is not int or not 1 <= scale <= 500:
        raise ValueError("BAD_SCALE")
    factor = scale * 1000
    width = _ticks(paper["width_mm"], 50, 2000) * scale
    height = _ticks(paper["height_mm"], 50, 2000) * scale
    margin = _ticks(paper["margin_mm"], 0, 100) * scale
    if min(width, height) <= 2 * margin:
        raise ValueError("BAD_MARGIN")

    # Pack left to right, then upwards. Keep trial coordinates even for a failed fit.
    plans, codes = [], set()
    left = bottom = row_top = margin
    for detail in _array(args["details"], 1, _DETAILS):
        _fields(detail, "code", "lines", "x", "y")
        code = _code(detail["code"], 16)
        if code.lower() in codes:
            raise ValueError("DUPLICATE_CODE")
        codes.add(code.lower())
        issues = set()
        lines, area = _geometry(detail["lines"], issues)
        vertices = {p for _, _, a, b, _ in lines for p in (a, b)}
        xs, ys = zip(*vertices)
        xmin, ymin = min(xs), min(ys)
        dx, dy = max(xs) - xmin, max(ys) - ymin
        # Reserve two dimension bands, 4 mm edge clearance and a centered title above.
        content = max(dx, 3 * len(code) * factor)
        w, h = content + 24 * factor, dy + 30 * factor
        if left > margin and left + w > width - margin:
            left, bottom = margin, row_top + 5 * factor
        right, top = left + w, bottom + h
        if right > width - margin or top > height - margin:
            issues.add("OUT_OF_FRAME")
        ox = left + 20 * factor + (content - dx) / 2
        oy = bottom + 20 * factor

        def project(p):
            return _point(ox + p[0] - xmin, oy + p[1] - ymin, factor)

        drawn = [dict(id=key, kind=kind, start=project(a), end=project(b), length_mm=round(length, 6))
                 for key, kind, a, b, length in lines]
        chains = [_chain(i, vertices, detail[key], project, factor, tolerance, issues)
                  for i, key in enumerate("xy")]
        plans.append(dict(code=code, model_origin=_point(xmin, ymin), paper_origin=_point(ox, oy, factor),
                          title_at=_point(ox + dx / 2, oy + dy + 6 * factor, factor),
                          bounds={"min": _point(left, bottom, factor), "max": _point(right, top, factor)},
                          lines=drawn, area_mm2=area,
                          perimeter_mm=round(sum(line[4] for line in lines if line[1] == "outline"), 6),
                          chains=chains, issues=sorted(issues)))
        left, row_top = right + 5 * factor, max(row_top, top)

    return dict(source=source, revision=revision, units="mm", tolerance_mm=tolerance / 1000,
                paper=paper.copy(), details=plans, write_allowed=False,
                status="hold" if any(plan["issues"] for plan in plans) else "review_required")
