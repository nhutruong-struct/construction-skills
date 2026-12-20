"""Check four AutoCADBridge LINEs in an already confirmed millimetre drawing."""
import re
from decimal import Context, Decimal, localcontext
from math import dist, isclose


_TOLERANCE_MM = Decimal("0.5")


def _mm(value):
    # At 2**52 a DWG double has a spacing of 1 mm, coarser than the tolerance.
    if type(value) not in (int, float) or not -2**52 < value < 2**52:
        raise ValueError("BAD_MM")
    return value


def _point(point):
    if not isinstance(point, dict) or not {"x", "y", "z"} <= point.keys():
        raise ValueError("BAD_POINT")
    if _mm(point["z"]) != 0:
        raise ValueError("WRONG_PLANE")
    return _mm(point["x"]), _mm(point["y"])


def _handle(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-fA-F]{1,16}", value):
        raise ValueError("BAD_HANDLE")
    number = int(value, 16)
    if not number:
        raise ValueError("BAD_HANDLE")
    return number


def _checked_span(coords, design, error):
    # Below 2**52, a span needs at most 16 integer digits. The smallest
    # binary64 input (5e-324) can contribute another 324 fractional places.
    with localcontext(Context(prec=16 + 324)):
        span = Decimal(str(max(coords))) - Decimal(str(min(coords)))
        if abs(span - Decimal(str(design))) > _TOLERANCE_MM:
            raise ValueError(error)
        return int(span) if span == span.to_integral_value() else float(span)


def review(entities: list[dict], layer: str, width_mm: float, height_mm: float) -> dict:
    """Verify an unordered XY rectangle from dwg_query_entities(include_geometry=true).

    The caller checks drawing identity, units and completeness before passing entities.
    The 0.5 mm tolerance applies to design spans only. Never snap endpoints together.
    """
    if not isinstance(entities, list) or len(entities) != 4:
        raise ValueError("EXPECTED_FOUR_LINES")
    if (not isinstance(layer, str) or not layer or layer != layer.strip()
            or not layer.isprintable() or len(layer) > 512):
        raise ValueError("BAD_LAYER")
    if _mm(width_mm) <= 0 or _mm(height_mm) <= 0:
        raise ValueError("BAD_DIMENSION")

    handles, edges, corners = set(), set(), set()
    for row in entities:
        if not isinstance(row, dict) or row.get("type") not in ("Line", "LINE"):
            raise ValueError("EXPECTED_LINE")
        name = row.get("layer")
        if not isinstance(name, str) or name.casefold() != layer.casefold():
            raise ValueError("WRONG_LAYER")
        handle = _handle(row.get("handle"))
        if handle in handles:
            raise ValueError("DUPLICATE_HANDLE")
        handles.add(handle)

        a, b = _point(row.get("start")), _point(row.get("end"))
        if a == b or (a[0] != b[0] and a[1] != b[1]):
            raise ValueError("INVALID_SIDE")
        edge = frozenset((a, b))
        if edge in edges:
            raise ValueError("DUPLICATE_SIDE")
        edges.add(edge)
        corners.update(edge)
        # The bridge computes length from these same endpoints, independently of design.
        length = _mm(row.get("length"))
        if length <= 0 or not isclose(length, dist(a, b), rel_tol=0, abs_tol=1e-9):
            raise ValueError("INCONSISTENT_LENGTH")

    # A 2 x 2 grid has exactly four possible nonzero axis-aligned, undirected edges.
    # Having all four proves a single closed perimeter even for reversed/shuffled LINEs.
    xs = {x for x, _ in corners}
    ys = {y for _, y in corners}
    if len(corners) != 4 or len(xs) != 2 or len(ys) != 2:
        raise ValueError("NOT_CLOSED_RECTANGLE")
    width = _checked_span(xs, width_mm, "WIDTH_DEVIATION")
    height = _checked_span(ys, height_mm, "HEIGHT_DEVIATION")

    return dict(status="review_required", write_allowed=False, layer=layer,
                handles=[f"{h:X}" for h in sorted(handles)], line_count=len(edges),
                corner_count=len(corners), closed=True, units="mm", width_mm=width,
                height_mm=height, perimeter_mm=2 * (width + height), area_mm2=width * height,
                tolerance_mm=float(_TOLERANCE_MM))
