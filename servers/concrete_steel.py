"""Theoretical weight of individual straight bars in validated concrete boxes.

Only axis-parallel centre lines with flat ends are supported. This checks box
containment and collinear duplicates, not cover, detailing or general clashes.
No allowance for hooks, waste, laps or unseen bars is inferred.
"""
from collections import defaultdict
from decimal import Context, Decimal, ROUND_HALF_UP, localcontext
import re

from servers.storage import check


_FIELDS = {"element_id", "host_id", "diameter_mm", "length_mm", "start_mm", "end_mm"}
_PI = Decimal("3.1415926535897932384626433832795028841971693993751")
_DENSITY_KG_M3 = 7850  # Illustrative nominal density.
_TOLERANCE_MM = Decimal("0.001")


def _positive(value):
    check(isinstance(value, str) and len(value) <= 25 and value != "0"
          and re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?", value),
          "CONCRETE_INVALID_BAR_DIMENSION")
    return Decimal(value)


def _segment(bar, host, diameter, length, spans):
    start, end = bar["start_mm"], bar["end_mm"]
    for point in (start, end):
        check(isinstance(point, list) and len(point) == 3 and all(type(v) is int for v in point),
              "CONCRETE_INVALID_BAR_POINT")
    axes = [i for i in range(3) if start[i] != end[i]]
    check(len(axes) == 1, "CONCRETE_INVALID_BAR_AXIS")
    axis = axes[0]
    lo, hi = sorted((start[axis], end[axis]))
    check(abs(length - (hi - lo)) <= _TOLERANCE_MM, "CONCRETE_BAR_LENGTH_MISMATCH")
    for i, (low, high) in enumerate(zip(host["min_mm"], host["max_mm"])):
        if i == axis:
            inside = low <= lo and hi <= high
        else:
            inside = 2 * min(start[i] - low, high - start[i]) >= diameter
        check(inside, "CONCRETE_BAR_OUTSIDE_HOST")
    line = axis, tuple(start[i] for i in range(3) if i != axis)
    check(all(hi <= a or b <= lo for a, b in spans[line]), "CONCRETE_BAR_OVERLAP")
    spans[line].append((lo, hi))


def _text(value):
    return format(value.normalize(), "f")


def review(members, bars):
    """Check bars against members already checked by concrete_geometry.review.

    Use recorded length after reconciliation, and sum the individually rounded kg.
    A zero total for an empty input covers only the submitted bars.
    """
    check(isinstance(bars, list) and len(bars) <= 256, "CONCRETE_INVALID_BARS")
    hosts = {member["element_id"]: member for member in members}
    used = set(hosts)
    spans = defaultdict(list)
    rows = []
    total_length = total_mass = Decimal(0)
    # Isolate arithmetic from caller precision and rounding, including long inputs.
    with localcontext(Context(prec=132, rounding=ROUND_HALF_UP)):
        for bar in bars:
            check(isinstance(bar, dict) and bar.keys() == _FIELDS, "CONCRETE_INVALID_BAR")
            for key in (bar["element_id"], bar["host_id"]):
                check(isinstance(key, str) and re.fullmatch(r"[1-9][0-9]{0,18}", key)
                      and int(key) < 2**63, "CONCRETE_INVALID_BAR_ID")
            check(bar["element_id"] not in used, "CONCRETE_DUPLICATE_BAR_ID")
            used.add(bar["element_id"])
            host = hosts.get(bar["host_id"])
            check(host is not None, "CONCRETE_UNKNOWN_BAR_HOST")
            diameter, length = _positive(bar["diameter_mm"]), _positive(bar["length_mm"])
            _segment(bar, host, diameter, length, spans)
            kg = _PI * diameter * diameter * length * _DENSITY_KG_M3 / 4_000_000_000
            mass = kg.quantize(Decimal("0.001"))
            rows.append(dict(bar, mark=host["mark"], mass_kg=_text(mass)))
            total_length += length
            total_mass += mass
        return dict(bars=rows, total_length_mm=_text(total_length), total_mass_kg=_text(total_mass))
