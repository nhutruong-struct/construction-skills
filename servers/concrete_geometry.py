"""Review axis-aligned rectangular concrete members in one shared millimetre frame."""
from collections import Counter
from decimal import Decimal
from itertools import combinations
from math import prod
import re

from servers.storage import check


_FIELDS = {"element_id", "mark", "kind", "level", "min_mm", "max_mm", "volume_m3"}
_CODE = r"[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*"
_QUANTITY = r"(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?"
_TOLERANCE_MM3 = 1_000  # 0.000001 m³


def _metric(units, places):
    # Shift the decimal point of integer mm²/mm³ without rounding in the caller's context.
    sign, digits, _ = Decimal(units).as_tuple()
    return Decimal((sign, digits, -places))


def _quantity(units, places):
    return format(_metric(units, places), "f").rstrip("0").rstrip(".")


def _volume(measured, mm3):
    check(isinstance(measured, str) and re.fullmatch(_QUANTITY, measured) and measured != "0",
          "CONCRETE_INVALID_VOLUME_M3")
    low = _metric(mm3 - _TOLERANCE_MM3, 9)
    high = _metric(mm3 + _TOLERANCE_MM3, 9)
    check(low <= Decimal(measured) <= high, "CONCRETE_VOLUME_MISMATCH")
    return _quantity(mm3, 9)


def _faces(kind, dx, dy, dz):
    """Gross mm² indexed by the face normal's axis and its min/max plane."""
    sides = {0: dy * dz, 1: dx * dz}
    if kind == "beam":
        check(dx != dy, "CONCRETE_AMBIGUOUS_BEAM_AXIS")
        del sides[0 if dx > dy else 1]  # End faces are normal to the long axis.
    faces = {(axis, plane): area for axis, area in sides.items() for plane in ("min", "max")}
    if kind in ("beam", "slab"):
        faces[2, "min"] = dx * dy
    return faces


def _validate(member, ids, marks):
    check(isinstance(member, dict) and member.keys() == _FIELDS, "CONCRETE_INVALID_MEMBER")
    key = member["element_id"]
    check(isinstance(key, str) and re.fullmatch(r"[1-9][0-9]{0,18}", key) and int(key) < 2**63,
          "CONCRETE_INVALID_ELEMENT_ID")
    check(key not in ids, "CONCRETE_DUPLICATE_ELEMENT_ID")
    ids.add(key)
    for field in ("mark", "level"):
        code = member[field]
        check(isinstance(code, str) and len(code) <= 48 and re.fullmatch(_CODE, code),
              f"CONCRETE_INVALID_{field.upper()}")
    mark = member["mark"].lower()
    check(mark not in marks, "CONCRETE_DUPLICATE_MARK")
    marks.add(mark)
    check(member["kind"] in ("footing", "column", "beam", "slab"), "CONCRETE_INVALID_KIND")
    for field in ("min_mm", "max_mm"):
        point = member[field]
        check(isinstance(point, list) and len(point) == 3 and all(type(x) is int for x in point),
              f"CONCRETE_INVALID_{field.upper()}")
    size = [hi - lo for lo, hi in zip(member["min_mm"], member["max_mm"])]
    check(min(size) > 0, "CONCRETE_INVALID_BOX")
    return size


def _contact(a, b):
    spans = [min(hi_a, hi_b) - max(lo_a, lo_b) for lo_a, hi_a, lo_b, hi_b in
             zip(a["min_mm"], a["max_mm"], b["min_mm"], b["max_mm"])]
    shortest = min(spans)
    check(shortest <= 0, "CONCRETE_VOLUME_OVERLAP")
    if shortest < 0 or spans.count(0) != 1:
        return None  # Separated, edge or point.
    axis = spans.index(0)
    area = prod(span for span in spans if span)
    planes = ("max", "min") if a["max_mm"][axis] == b["min_mm"][axis] else ("min", "max")
    return area, (axis, planes[0]), (axis, planes[1])


def review(members):
    """Return rows in input order and each positive face contact once, including exempt faces."""
    check(isinstance(members, list) and 1 <= len(members) <= 64, "CONCRETE_INVALID_MEMBERS")
    ids, marks = set(), set()
    rows, faces = [], {}
    for member in members:
        size = _validate(member, ids, marks)
        faces[member["mark"]] = _faces(member["kind"], *size)
        row = {key: member[key] for key in ("element_id", "mark", "kind", "level")}
        row["concrete_m3"] = _volume(member["volume_m3"], prod(size))
        rows.append(row)

    contacts, deducted = [], Counter()
    for left, right in combinations(members, 2):
        contact = _contact(left, right)
        if contact is None:
            continue
        area, face_a, face_b = contact
        a, b = left["mark"], right["mark"]
        contacts.append(dict(a=a, b=b, area_m2=_quantity(area, 6)))
        # Positive-volume overlaps are rejected, so patches on one face are disjoint.
        for mark, face in ((a, face_a), (b, face_b)):
            if face in faces[mark]:
                deducted[mark] += area

    for row in rows:
        mark = row["mark"]
        gross = sum(faces[mark].values())
        row.update(gross_formwork_m2=_quantity(gross, 6), contact_m2=_quantity(deducted[mark], 6),
                   formwork_m2=_quantity(gross - deducted[mark], 6))
    return dict(rows=rows, contacts=contacts)
