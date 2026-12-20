"""Summarize observed bar sets and compare two schedules by Mark."""
from collections import defaultdict
from decimal import Context, Decimal, ROUND_CEILING, ROUND_HALF_UP, localcontext
import re

from servers.storage import check


_PI = Decimal("3.1415926535897932384626433832795028841971693993751")
_DENSITY_KG_M3 = 7850  # Illustrative nominal density.
_GROUP = ("level", "host_mark", "grade", "diameter_mm", "shape")
_DETAILS = {*_GROUP, "role", "quantity", "unit_mm", "bends", "hooks", "profile"}
_LINE = _DETAILS | {"mark", "element_id", "host_id"}
_ROW = _LINE | {"length_mm", "mass_kg", "cut_mm"}


def _dimension(value):
    check(isinstance(value, str) and len(value) <= 64 and value != "0"
          and re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?", value),
          "BBS_INVALID_DIMENSION")
    return Decimal(value)


def _text(value):
    return format(value.normalize(), "f") if value else "0"


def _measure(line):
    diameter = _dimension(line["diameter_mm"])
    unit = _dimension(line["unit_mm"])
    # The recorded centre line already includes bends, hooks and any overlap.
    length = unit * line["quantity"]
    kg = _PI * diameter * diameter * length * _DENSITY_KG_M3 / 4_000_000_000
    return dict(length_mm=_text(length), mass_kg=_text(kg.quantize(Decimal("0.001"))),
                cut_mm=int(unit.to_integral_value(rounding=ROUND_CEILING)))


def _index(lines, *, baseline):
    check(isinstance(lines, list) and len(lines) <= 64 and (baseline or lines), "BBS_INVALID_COUNT")
    expected = _ROW if baseline else _LINE
    by_mark, hosts = {}, {}
    marks, elements = set(), set()
    pieces = 0
    for line in lines:
        check(isinstance(line, dict) and line.keys() == expected, "BBS_INVALID_ROW")
        for field in ("mark", "host_mark", "level", "grade", "shape", "profile"):
            value = line[field]
            check(isinstance(value, str) and value and value.isprintable() and value == value.strip()
                  and (field == "profile" or value.isascii()), "BBS_INVALID_TEXT")
        check(line["role"] in ("main", "stirrup", "distribution"), "BBS_INVALID_ROLE")
        for field in ("quantity", "bends", "hooks"):
            check(type(line[field]) is int and line[field] >= 0, "BBS_INVALID_COUNT")
        pieces += line["quantity"]
        check(line["quantity"] > 0 and pieces <= 256, "BBS_INVALID_QUANTITY")

        mark, element, host = line["mark"], line["element_id"], line["host_id"]
        check(mark.lower() not in marks, "BBS_DUPLICATE_MARK")
        marks.add(mark.lower())
        for key in (element, host):
            check(isinstance(key, str) and re.fullmatch(r"[1-9][0-9]{0,18}", key)
                  and int(key) < 2**63, "BBS_INVALID_ID")
        check(element not in elements, "BBS_DUPLICATE_ID")
        elements.add(element)
        identity = line["host_mark"], line["level"]
        check(hosts.setdefault(host, identity) == identity, "BBS_HOST_MISMATCH")

        computed = _measure(line)
        if baseline:
            check(type(line["cut_mm"]) is int and all(line[k] == v for k, v in computed.items()),
                  "BBS_BASELINE_MISMATCH")
        by_mark[mark] = dict(line, **computed)
    check(elements.isdisjoint(hosts), "BBS_DUPLICATE_ID")
    return by_mark


def _totals(rows):
    return dict(pieces=sum(row["quantity"] for row in rows),
                length_mm=_text(sum(Decimal(row["length_mm"]) for row in rows)),
                mass_kg=_text(sum(Decimal(row["mass_kg"]) for row in rows)))


def _groups(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[tuple(row[key] for key in _GROUP)].append(row)
    return [dict(zip(_GROUP, key), **_totals(grouped[key])) for key in sorted(grouped)]


def _changes(current, previous):
    if not previous:
        return []
    marks = current.keys() | previous.keys()
    check(len({m.lower() for m in marks}) == len(marks), "BBS_AMBIGUOUS_MARK")
    changes = []
    zero = dict(quantity=0, length_mm="0", mass_kg="0")
    for mark in sorted(marks):
        now, old = current.get(mark, zero), previous.get(mark, zero)
        if mark not in previous:
            change = "added"
        elif mark not in current:
            change = "removed"
        else:
            change = "changed" if any(now[k] != old[k] for k in _DETAILS) else "unchanged"
        changes.append(dict(mark=mark, change=change, delta_pieces=now["quantity"] - old["quantity"],
                            delta_mm=_text(Decimal(now["length_mm"]) - Decimal(old["length_mm"])),
                            delta_kg=_text(Decimal(now["mass_kg"]) - Decimal(old["mass_kg"]))))
    return changes


def review(lines, baseline):
    """Keep source order. Recompute both revisions and round kg once per Mark."""
    # Allow three 64-digit dimensions and all factors before rounding, independent of the caller.
    with localcontext(Context(prec=260, rounding=ROUND_HALF_UP)):
        current = _index(lines, baseline=False)
        previous = _index(baseline, baseline=True)
        rows = list(current.values())
        totals = _totals(rows)
        return dict(rows=rows, groups=_groups(rows), pieces=totals["pieces"],
                    total_length_mm=totals["length_mm"], total_mass_kg=totals["mass_kg"],
                    changes=_changes(current, previous))
