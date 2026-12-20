"""Independent, in-memory reconciliation of a revit_bbs_review result."""
from collections import Counter
from fractions import Fraction
from math import ceil, floor
import re


_PI = Fraction("3.1415926535897932384626433832795028841971693993751")
_DECIMAL = re.compile(r"(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?")


def _check(ok, field):
    if not ok:
        raise ValueError(f"BBS audit failed for {field}")


def _number(value, *, signed=False):
    _check(isinstance(value, str), "decimal string")
    digits = value.removeprefix("-") if signed else value
    _check(value != "-0" and _DECIMAL.fullmatch(digits), "decimal format")
    return Fraction(value)


def _int(value, minimum=0):
    _check(type(value) is int and value >= minimum, "integer")
    return value


def _code(value):
    _check(isinstance(value, str) and value.strip() and value.isascii() and value.isprintable(), "code")
    return value


def _array(value):
    _check(isinstance(value, list), "array")
    return value


def _group_key(row):
    return tuple(_code(row[k]) for k in ("level", "host_mark", "grade", "diameter_mm", "shape"))


def _totals(item, prefix=""):
    return (_int(item["pieces"]), _number(item[prefix + "length_mm"]), _number(item[prefix + "mass_kg"]))


def _schedule(result):
    rows, groups, elements, hosts = {}, {}, set(), {}
    pieces = length = mass = 0
    for row in _array(result["rows"]):
        mark = _code(row["mark"])
        element, host = row["element_id"], row["host_id"]
        for identifier in (element, host):
            _check(re.fullmatch(r"[1-9][0-9]*", identifier), "ID")
        _check(mark not in rows and element not in elements, "duplicate Mark or element")
        elements.add(element)
        key = _group_key(row)
        _check(hosts.setdefault(host, row["host_mark"]) == row["host_mark"], "host Mark")
        _check(row["role"] in ("main", "stirrup", "distribution"), "role")
        _check(isinstance(row["profile"], str), "profile")
        _int(row["bends"])
        _int(row["hooks"])

        diameter, unit = _number(row["diameter_mm"]), _number(row["unit_mm"])
        _check(diameter > 0 and unit > 0, "bar dimensions")
        qty = _int(row["quantity"], 1)
        mm = unit * qty
        # Cylinder volume in mm³, converted to grams. Round only the entire Mark.
        grams = _PI * diameter**2 * mm * 7850 / 4_000_000
        kg = Fraction(floor(grams + Fraction(1, 2)), 1000)
        _check((_number(row["length_mm"]), _number(row["mass_kg"])) == (mm, kg), mark)
        _check(_int(row["cut_mm"]) == ceil(unit), f"{mark} cut_mm")
        rows[mark] = row
        n, length_mm, mass_kg = groups.get(key, (0, 0, 0))
        groups[key] = n + qty, length_mm + mm, mass_kg + kg
        pieces += qty
        length += mm
        mass += kg

    _check(elements.isdisjoint(hosts), "host ID")
    _check(_totals(result, "total_") == (pieces, length, mass), "schedule totals")
    for group in _array(result["groups"]):
        _check(groups.pop(_group_key(group), None) == _totals(group), "group")
    _check(not groups, "missing group")
    return rows


def _stock(result, rows):
    stock, kerf = _int(result["stock_mm"], 1), _int(result["kerf_mm"])
    patterns = _array(result["patterns"])
    count = _int(result["stock_count"])
    _check(len(patterns) == count, "stock_count")
    remaining = Counter({mark: row["quantity"] for mark, row in rows.items()})
    loss = offcut = 0
    for pattern in patterns:
        marks, cuts = _array(pattern["marks"]), _array(pattern["cuts_mm"])
        _check(marks and len(marks) == len(cuts), "paired cuts")
        for mark, cut in zip(marks, cuts):
            row = rows.get(_code(mark))
            _check(row and remaining[mark] > 0, "unexpected cut")
            _check(all(pattern[k] == row[k] for k in ("grade", "diameter_mm")), "stock material")
            _check(_int(cut, 1) == row["cut_mm"], f"{mark} cut")
            remaining[mark] -= 1
        waste = _int(pattern["loss_mm"])
        rest = _int(pattern["offcut_mm"])
        exact = sum(cuts) + (len(cuts) - 1) * kerf == stock
        _check(waste == kerf * (len(cuts) - int(exact)), "kerf per cut")
        _check(sum(cuts) + waste + rest == stock, "stock balance")
        loss += waste
        offcut += rest

    _check(not any(remaining.values()), "missing cuts")
    _check((_int(result["loss_mm"]), _int(result["offcut_mm"])) == (loss, offcut), "stock totals")
    required = sum(r["quantity"] * r["cut_mm"] for r in rows.values())
    _check(count * stock == required + loss + offcut, "material balance")


def _changes(result, rows):
    baseline = result["baseline_revision"]
    _check(baseline is None or isinstance(baseline, str), "baseline_revision")
    changes = _array(result["changes"])
    seen = set()
    for item in changes:
        mark, kind = _code(item["mark"]), item["change"]
        _check(mark not in seen, "duplicate change")
        seen.add(mark)
        n = item["delta_pieces"]
        _check(type(n) is int, "delta_pieces")
        mm, kg = (_number(item[k], signed=True) for k in ("delta_mm", "delta_kg"))
        if kind == "removed":
            _check(baseline is not None and mark not in rows and n < 0 and mm < 0 and kg <= 0, "removed")
            continue
        _check(mark in rows, "change Mark")
        row = rows[mark]
        qty, length, mass = row["quantity"], _number(row["length_mm"]), _number(row["mass_kg"])
        if kind == "added":
            _check((n, mm, kg) == (qty, length, mass), "added")
        elif kind == "unchanged":
            _check((n, mm, kg) == (0, 0, 0), "unchanged")
        else:
            # Old rows are absent. Check only what can be inferred about their totals.
            _check(kind == "changed" and baseline is not None
                   and n < qty and mm < length and kg <= mass, "changed")
    if baseline is not None or changes:
        _check(rows.keys() <= seen, "missing changes")


def _laps(result, rows):
    seen = set()
    for lap in _array(result["laps"]):
        pair = frozenset((_code(lap["a"]), _code(lap["b"])))
        _check(len(pair) == 2 and pair <= rows.keys() and pair not in seen, "lap pair")
        seen.add(pair)
        overlap = _number(lap["overlap_mm"])
        cap = _number(lap["max_center_distance_mm"])
        measured = _number(lap["measured_center_distance_mm"])
        rounding = Fraction(2, 1_000_000)
        for mark in pair:
            row = rows[mark]
            diameter = _number(row["diameter_mm"])
            _check(cap >= diameter and diameter - rounding <= measured <= cap + rounding,
                   "lap center distance limit")
            _check(not row["bends"] and not row["hooks"] and 0 < overlap <= _number(row["unit_mm"]),
                   "lap length or shape")


def verify(result):
    """Return True or raise ValueError. Source geometry and optimality need separate evidence."""
    try:
        _check(result["status"] == "review_required" and result["write_allowed"] is False, "review status")
        _check(isinstance(result["optimal"], bool), "optimal")
        _check(all(isinstance(result[k], str) and result[k].strip() for k in ("document", "revision")),
               "source")
        rows = _schedule(result)
        _stock(result, rows)
        _changes(result, rows)
        _laps(result, rows)
    except (KeyError, TypeError) as exc:
        raise ValueError("Malformed BBS result") from exc
    return True
