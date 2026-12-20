"""Price open concrete work and compare net quantities by member mark."""
from datetime import date
from decimal import Context, Decimal, ROUND_HALF_UP, localcontext
import re

from servers.storage import check


_QUANTITY = re.compile(r"(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?")


def _day(value):
    try:
        day = date.fromisoformat(value)
    except (TypeError, ValueError):
        day = None
    check(day is not None and day.isoformat() == value, "CONCRETE_INVALID_DATE")
    return day


def _index(rows):
    check(isinstance(rows, list), "CONCRETE_INVALID_LIST")
    by_mark, seen = {}, set()
    for row in rows:
        mark = row.get("mark") if isinstance(row, dict) else None
        check(isinstance(mark, str) and mark and mark.isprintable() and mark == mark.strip(),
              "CONCRETE_INVALID_MARK")
        # Geometry also rejects marks differing only in case.
        check(mark.lower() not in seen, "CONCRETE_DUPLICATE_MARK")
        seen.add(mark.lower())
        by_mark[mark] = row
    return by_mark


def _quantities(rows):
    quantities = {}
    for mark, row in _index(rows).items():
        pair = row.get("concrete_m3"), row.get("formwork_m2")
        check(all(isinstance(q, str) and _QUANTITY.fullmatch(q) for q in pair),
              "CONCRETE_INVALID_QUANTITY")
        quantities[mark] = pair
    return quantities


def _amount(quantity, rate):
    check(type(rate) is int and rate > 0, "CONCRETE_INVALID_RATE")
    # Keep every product digit until rounding this component to whole đồng.
    with localcontext(Context(prec=len(quantity) + len(str(rate)), rounding=ROUND_HALF_UP)):
        return int((Decimal(quantity) * rate).to_integral_value())


def _delta(now, before):
    with localcontext(Context(prec=len(now) + len(before))):
        return format((Decimal(now) - Decimal(before)).normalize(), "f")


def _changes(current, previous):
    if not previous:
        return []
    marks = current.keys() | previous.keys()
    check(len({mark.lower() for mark in marks}) == len(marks), "CONCRETE_AMBIGUOUS_MARK")
    changes = []
    for mark in sorted(marks):
        now = current.get(mark, ("0", "0"))
        before = previous.get(mark, ("0", "0"))
        if mark not in previous:
            change = "added"
        elif mark not in current:
            change = "removed"
        else:
            change = "unchanged" if now == before else "changed"
        changes.append(dict(mark=mark, change=change, delta_m3=_delta(now[0], before[0]),
                            delta_m2=_delta(now[1], before[1])))
    return changes


def review(rows, plan, baseline, as_of):
    """Keep geometry order for prices. Both snapshots must use the same net formwork rule."""
    cutoff = _day(as_of)
    current, planned, previous = _quantities(rows), _index(plan), _quantities(baseline)
    check(1 <= len(current) <= 64, "CONCRETE_INVALID_COUNT")
    check(current.keys() == planned.keys(), "CONCRETE_PLAN_MARK_MISMATCH")
    items = []
    for mark, (volume, area) in current.items():
        line = planned[mark]
        finish = _day(line.get("finish"))
        concrete = _amount(volume, line.get("concrete_rate"))
        formwork = _amount(area, line.get("formwork_rate"))
        check(all(isinstance(line.get(k), str) and line[k].strip() for k in ("wbs", "boq")),
              "CONCRETE_INVALID_PLAN_CODE")
        items.append(dict(mark=mark, wbs=line["wbs"], boq=line["boq"], finish=line["finish"],
                          delay_days=max(0, (cutoff - finish).days),
                          concrete_rate=line["concrete_rate"], formwork_rate=line["formwork_rate"],
                          concrete_vnd=concrete, formwork_vnd=formwork, total_vnd=concrete + formwork))
    return dict(items=items, changes=_changes(current, previous),
                total_vnd=sum(item["total_vnd"] for item in items))
