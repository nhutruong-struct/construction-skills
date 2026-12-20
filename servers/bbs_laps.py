"""Reconcile declared laps on individual straight bars in a shared mm frame."""
from fractions import Fraction
from math import isqrt
import re

from servers import bbs_geometry
from servers.storage import check


_TOLERANCE_MM = Fraction(1, 1000)
_GRID_ERROR_MM = Fraction(2, bbs_geometry._NM)  # two rounded points, <sqrt(3) nm
_MAX_SINE = Fraction(str(bbs_geometry._MAX_TANGENT_TOL))
_COMMON = ("host_id", "host_mark", "level", "grade", "diameter_mm")


def _dimension(value, limit):
    check(isinstance(value, str) and len(value) <= limit and value != "0"
          and re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?", value),
          "BBS_LAP_INVALID_DIMENSION")
    return Fraction(value)


def _line(bar):
    for field in ("element_id", "host_id"):
        key = bar.get(field)
        check(isinstance(key, str) and re.fullmatch(r"[1-9][0-9]{0,18}", key)
              and int(key) < 2**63, "BBS_LAP_INVALID_ID")
    check(bar["element_id"] != bar["host_id"], "BBS_LAP_INVALID_ID")
    for field in ("host_mark", "level", "grade"):
        value = bar.get(field)
        check(isinstance(value, str) and value and value.isprintable() and value == value.strip(),
              "BBS_LAP_INVALID_BAR")
    diameter = _dimension(bar.get("diameter_mm"), 64)
    segments = bar.get("segments")
    check(type(bar.get("quantity")) is int and bar["quantity"] == 1
          and type(bar.get("hooks")) is int and bar["hooks"] == 0
          and isinstance(segments, list) and len(segments) == 1
          and isinstance(segments[0], dict) and segments[0].get("kind") == "line",
          "BBS_LAP_REQUIRES_SINGLE_STRAIGHT_BAR")
    bbs_geometry.review(segments)
    # Preserve the exported decimal coordinates exactly, including at tangency.
    start, end = (tuple(Fraction(str(v)) for v in segments[0][key]) for key in ("a", "b"))
    return start, end, diameter


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _distance_text(squared_mm):
    # Compare the exact square with the half-nm boundary. Only the displayed
    # distance is rounded, never the geometry used for the acceptance test.
    squared_nm = squared_mm * bbs_geometry._NM**2
    num, den = squared_nm.as_integer_ratio()
    nm = isqrt(num // den)
    if 4 * num >= (2 * nm + 1)**2 * den:
        nm += 1
    mm, remainder = divmod(nm, bbs_geometry._NM)
    return f"{mm}.{remainder:06d}".rstrip("0").rstrip(".")


def _verify(first, second, declared, max_center_distance):
    p, q, diameter = first
    r, s, _ = second
    axis, other = _sub(q, p), _sub(s, r)
    squared = _dot(axis, axis)
    other_sq = _dot(other, other)
    # An endpoint pair can perturb each chord by up to 2 nm. Bound the
    # squared sine for both directions without taking a floating-point root.
    cross_sq = squared * other_sq - _dot(axis, other)**2
    check(cross_sq <= min(_MAX_SINE**2 * squared * other_sq,
                          2 * _GRID_ERROR_MM**2 * (squared + other_sq)), "BBS_LAP_NOT_PARALLEL")

    # Project onto the first axis, leaving all axial distances scaled by |axis|.
    offset = _sub(r, p)
    start = _dot(offset, axis)
    finish = _dot(_sub(s, p), axis)
    lo, hi = sorted((start, finish))
    check(lo < 0 < hi < squared or 0 < lo < squared < hi, "BBS_LAP_NOT_PARTIAL")
    # Compare within the shared interval only. Extrapolation to a distant
    # endpoint of the longer bar amplifies the angular error of a short bar.
    def normal(t):
        return tuple(x + y * (t - start) / (finish - start) - z * t / squared
                     for x, y, z in zip(offset, other, axis))

    a, b = normal(max(0, lo)), normal(min(squared, hi))
    drift = _sub(b, a)
    drift_sq = _dot(drift, drift)
    fraction = min(1, max(0, -_dot(a, drift) / drift_sq)) if drift_sq else 0
    nearest = tuple(x + fraction * y for x, y in zip(a, drift))
    distance_sq = _dot(nearest, nearest)
    check(distance_sq > 0 and distance_sq >= max(0, diameter - _GRID_ERROR_MM)**2,
          "BBS_LAP_BAR_INTERSECTION")
    # Squared transverse distance is convex over the lap. Its maximum is
    # attained at one of the two ends, even with slightly rounded directions.
    farthest_sq = max(_dot(a, a), _dot(b, b))
    check(max_center_distance >= diameter and farthest_sq <= (max_center_distance + _GRID_ERROR_MM)**2,
          "BBS_LAP_CENTER_DISTANCE_EXCEEDED")
    overlap = min(squared, hi) - max(0, lo)
    # Squared bounds include both exact tolerance limits without rounding a root.
    lower, upper = max(0, declared - _TOLERANCE_MM), declared + _TOLERANCE_MM
    check(lower**2 * squared <= overlap**2 <= upper**2 * squared, "BBS_LAP_LENGTH_MISMATCH")
    return _distance_text(farthest_sq)


def review(bars, pairs):
    """Keep verified declarations in order. Never infer pairs or add to bar lengths."""
    check(isinstance(bars, list) and isinstance(pairs, list), "BBS_LAP_INVALID_INPUT")
    index, marks = {}, set()
    for bar in bars:
        check(isinstance(bar, dict), "BBS_LAP_INVALID_BAR")
        mark = bar.get("mark")
        check(isinstance(mark, str) and mark and mark.isprintable() and mark == mark.strip(),
              "BBS_LAP_INVALID_MARK")
        check(mark.casefold() not in marks, "BBS_LAP_DUPLICATE_MARK")
        marks.add(mark.casefold())
        index[mark] = bar

    seen, elements, lines, rows = set(), set(), {}, []
    for pair in pairs:
        check(isinstance(pair, dict) and pair.keys() == {"a", "b", "overlap_mm", "max_center_distance_mm"},
              "BBS_LAP_INVALID_PAIR")
        a, b = pair["a"], pair["b"]
        check(all(isinstance(mark, str) and mark in index for mark in (a, b)),
              "BBS_LAP_UNKNOWN_MARK")
        key = frozenset((a, b))
        check(a != b and key not in seen, "BBS_LAP_DUPLICATE_PAIR")
        seen.add(key)
        declared = _dimension(pair["overlap_mm"], 25)
        max_center_distance = _dimension(pair["max_center_distance_mm"], 25)
        for mark in (a, b):
            if mark not in lines:
                lines[mark] = _line(index[mark])
                element = index[mark]["element_id"]
                check(element not in elements, "BBS_LAP_DUPLICATE_ID")
                elements.add(element)
        check(all(index[a][field] == index[b][field] for field in _COMMON), "BBS_LAP_BAR_MISMATCH")
        measured = _verify(lines[a], lines[b], declared, max_center_distance)
        rows.append(dict(pair, measured_center_distance_mm=measured))
    return rows
