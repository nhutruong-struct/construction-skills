"""Reconcile a planar Revit centre line from ordered start, mid and end samples.

The path may cross itself at hooks. No detailing or allowance is inferred.
Coordinates and lengths are supplied in mm and kept on an integer nm grid.
"""
from decimal import Decimal
import math
import re

from servers.storage import check


_FIELDS = {"kind", "a", "mid", "b", "length_mm"}
_NM = 1_000_000
_LENGTH_TOL_NM = 1_000  # 0.001 mm per segment
_MAX_TANGENT_TOL = 1e-4  # distance between directed unit vectors


def _nm(value):
    numerator, denominator = Decimal(str(value)).as_integer_ratio()
    check(_NM % denominator == 0, "BBS_COORDINATE_PRECISION")
    return numerator * (_NM // denominator)


def _point(point):
    # Keep the six-place input grid resolvable even for translated models.
    check(isinstance(point, list) and len(point) == 3
          and all(type(x) in (int, float) and abs(x) <= 2**32 for x in point),
          "BBS_INVALID_POINT")
    return tuple(_nm(x) for x in point)


def _length(value):
    check(isinstance(value, str) and len(value) <= 25 and value != "0"
          and re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]{0,5}[1-9])?", value),
          "BBS_INVALID_LENGTH")
    return _nm(value)


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _cross(a, b):
    x, y, z = a
    u, v, w = b
    return y*w - z*v, z*u - x*w, x*v - y*u


def _dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def _norm(v):
    return math.hypot(*v)


def _unit(v):
    length = _norm(v)
    return tuple(x / length for x in v)


def _planarity(points):
    # Use a long baseline and the point furthest from it to avoid amplifying
    # rounding errors in a short leading bend. Collinear paths fit any plane.
    offsets = [_sub(p, points[0]) for p in points]
    axis = max(offsets, key=_norm)
    normal = max((_cross(axis, v) for v in offsets), key=_norm)
    limit = 10 * _norm(normal)  # 10 nm for a plane fitted to rounded samples
    check(all(abs(_dot(normal, v)) <= limit for v in offsets), "BBS_NONPLANAR")


def _arc(u, v, chord):
    # The turn from the first half-chord to the second is half the swept angle.
    # Allow endpoint and midpoint rounding of 0.5 nm per coordinate.
    left, right = _norm(u), _norm(v)
    check(abs(left - right) <= 4, "BBS_INVALID_ARC_MIDPOINT")
    normal = _cross(u, v)
    area, dot = _norm(normal), _dot(u, v)
    check(area > 2 * _norm(chord), "BBS_DEGENERATE_ARC")
    check(dot >= -2 * (left + right), "BBS_ARC_OVER_180")
    half = math.atan2(area, max(0, dot))
    sine, cosine = math.sin(half), math.cos(half)
    radius = _norm(chord) / (2 * sine)
    axis = _unit(chord)
    side = _cross(_unit(normal), axis)
    start = tuple(cosine*x - sine*y for x, y in zip(axis, side))
    end = tuple(cosine*x + sine*y for x, y in zip(axis, side))
    return 2 * half, radius, normal, start, end


def _label(value):
    return f"{value:.3f}".rstrip("0").rstrip(".") if value >= 0.001 else f"{value:.3g}"


def review(segments):
    """Report the exact sum of checked lengths and a compact profile in path order.

    L denotes straight length in mm, A the signed sweep in degrees relative to
    the first bend and R the centre-line radius in mm. Display rounding does
    not enter the sum.
    """
    check(isinstance(segments, list) and 1 <= len(segments) <= 32, "BBS_INVALID_SEGMENTS")
    total = bends = 0
    points, profile = [], []
    reference = previous = None
    previous_error = 0
    for row in segments:
        check(isinstance(row, dict) and row.keys() == _FIELDS
              and row["kind"] in ("line", "arc"), "BBS_INVALID_SEGMENT")
        a, mid, b = (_point(row[key]) for key in ("a", "mid", "b"))
        check(len({a, mid, b}) == 3, "BBS_DEGENERATE_SEGMENT")
        check(not points or math.dist(a, points[-1]) <= 2, "BBS_DISCONTINUOUS")
        points.extend((a, mid, b))
        length = _length(row["length_mm"])
        u, v, chord = _sub(mid, a), _sub(b, mid), _sub(b, a)
        if row["kind"] == "line":
            check(all(abs(x - y) <= 2 for x, y in zip(u, v)), "BBS_INVALID_LINE_MIDPOINT")
            measured = _norm(chord)
            start = end = _unit(chord)
            direction_error = 2 / measured
            profile.append(f"L{_label(length / _NM)}")
        else:
            angle, radius, normal, start, end = _arc(u, v, chord)
            measured = angle * radius
            # The tangent depends on the full chord and both half-chords.
            # A 2 nm chord error matters more on a short, shallow bend.
            direction_error = 2 / _norm(chord) + 2 / _norm(u) + 2 / _norm(v)
            if reference is None:
                reference = normal
            sign = "+" if _dot(reference, normal) > 0 else "-"
            profile.append(f"A{sign}{_label(math.degrees(angle))}R{_label(radius / _NM)}")
            bends += 1
        check(abs(measured - length) <= _LENGTH_TOL_NM, "BBS_LENGTH_MISMATCH")
        tolerance = min(_MAX_TANGENT_TOL, previous_error + direction_error + 1e-12)
        check(previous is None or math.dist(previous, start) <= tolerance, "BBS_NOT_TANGENT")
        previous, previous_error = end, direction_error
        total += length
    _planarity(points)
    mm, fraction = divmod(total, _NM)
    unit = f"{mm}.{fraction:06d}".rstrip("0").rstrip(".")
    return dict(unit_mm=unit, bends=bends, profile=" ".join(profile))
