"""Normalize one closed rectangular Revit solid from ordered face vertices."""
from decimal import Decimal
import math
import re

from servers.storage import check


_FIELDS = {"element_id", "kind", "level", "mark", "volume_m3", "faces"}
_TOLERANCE_MM = Decimal("0.001")


def _mm(value):
    if type(value) is int:
        return value
    check(type(value) is float and math.isfinite(value), "INVALID_CONCRETE_COORDINATE")
    # Use the decimal spelling so e.g. 3000.001 is still on the allowed boundary.
    nearest = round(value)
    check(abs(Decimal(str(value)) - nearest) <= _TOLERANCE_MM, "FRACTIONAL_CONCRETE_MM")
    return nearest


def _face(loop):
    check(isinstance(loop, list) and len(loop) == 4, "EXPECTED_FOUR_CONCRETE_EDGES")
    points = []
    for point in loop:
        check(isinstance(point, list) and len(point) == 3, "EXPECTED_CONCRETE_XYZ")
        points.append(tuple(map(_mm, point)))
    # Unordered corners alone also describe a self-crossing bow tie.
    for start, end in zip(points, points[1:] + points[:1]):
        check(sum(a != b for a, b in zip(start, end)) == 1, "INVALID_CONCRETE_EDGE")
    check(len(set(points)) == 4, "DUPLICATE_CONCRETE_VERTEX")
    return frozenset(points)


def extract(record):
    """Read one solid. The capture must supply every planar face and linear edge.

    Each face has a single ordered loop, without repeating the starting point.
    Keep Revit's independent volume unchanged for downstream reconciliation.
    """
    check(isinstance(record, dict) and record.keys() == _FIELDS, "INVALID_CONCRETE_RECORD")
    key = record["element_id"]
    check(isinstance(key, str) and re.fullmatch(r"[1-9][0-9]{0,18}", key)
          and int(key) < 2**63, "INVALID_CONCRETE_ID")
    check(record["kind"] in ("footing", "column", "beam", "slab"), "INVALID_CONCRETE_KIND")
    for field in ("level", "mark"):
        code = record[field]
        check(isinstance(code, str) and code and code.isprintable() and code == code.strip(),
              "INVALID_CONCRETE_CODE")
    volume = record["volume_m3"]
    check(isinstance(volume, str) and volume != "0"
          and re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?", volume),
          "INVALID_CONCRETE_VOLUME")

    faces = record["faces"]
    check(isinstance(faces, list) and len(faces) == 6, "EXPECTED_SIX_CONCRETE_FACES")
    loops = [_face(face) for face in faces]
    vertices = set().union(*loops)
    axes = [sorted(set(values)) for values in zip(*vertices)]
    check(len(vertices) == 8 and all(len(axis) == 2 for axis in axes), "EXPECTED_CONCRETE_BOX")
    # Require each of the six planes exactly once, regardless of loop winding.
    expected = {frozenset(p for p in vertices if p[i] == value)
                for i, limits in enumerate(axes) for value in limits}
    check(set(loops) == expected, "INCOMPLETE_CONCRETE_SHELL")
    return dict(element_id=key, kind=record["kind"], level=record["level"], mark=record["mark"],
                min_mm=[axis[0] for axis in axes], max_mm=[axis[1] for axis in axes],
                volume_m3=volume)
