"""Check one revision of explicit measurement → activity → BOQ allocations."""
from collections import Counter, defaultdict
from decimal import Context, Decimal, localcontext
import re

from servers.planning_lookahead import _batch, _code, _fields
from servers.table_numbers import guard_quantity_text


_QUANTITY = re.compile(r"[0-9]{1,12}(?:\.[0-9]{1,6})?")
_WEIGHT = re.compile(r"[01](?:\.[0-9]{1,6})?")
_UNITS = ("m", "m2", "m3", "kg", "t", "ea")


def _measurements(rows):
    measured, bases = {}, Counter()
    for index, row in enumerate(_batch(rows, 256, 1), 1):
        _fields(row, "measure_id element_id basis rule quantity unit")
        key = _code(row["measure_id"])
        if key in measured:
            raise ValueError("DUPLICATE_MEASURE")
        bases[_code(row["element_id"]), _code(row["basis"])] += 1
        _code(row["rule"])
        if row["unit"] not in _UNITS:
            raise ValueError("BAD_UNIT")
        value = row["quantity"]
        guard_quantity_text(value, f"measurements, dòng {index}, cột quantity")
        if not isinstance(value, str) or not _QUANTITY.fullmatch(value) or Decimal(value) <= 0:
            raise ValueError("BAD_QUANTITY")
        measured[key] = row
    return measured, bases


def _groups(rows):
    groups = defaultdict(list)
    for row in _batch(rows, 1024):
        _fields(row, "measure_id activity_id wbs_id item_code weight")
        for field in ("measure_id", "activity_id", "wbs_id", "item_code"):
            _code(row[field])
        groups[row["measure_id"]].append(row)
    return groups


def _references(link, measure, tasks, units, blocked):
    activity, wbs, item = link["activity_id"], link["wbs_id"], link["item_code"]
    if activity not in tasks:
        yield "UNKNOWN_ACTIVITY", f"Không có công việc {activity} trong kế hoạch."
    else:
        if wbs != tasks[activity]:
            yield "WBS_MISMATCH", (f"Liên kết ghi WBS {wbs} nhưng công việc {activity} "
                                   f"thuộc WBS {tasks[activity]}.")
        if activity in blocked:
            yield "BLOCKED_ACTIVITY", f"Công việc {activity} có WBS {tasks[activity]} chưa hợp lệ."
    if item not in units:
        yield "UNKNOWN_ITEM", f"Không có mã {item} trong bảng khối lượng BOQ."
    elif measure and units[item] != measure["unit"]:
        yield "UNIT_MISMATCH", (f"Mã BOQ {item} dùng đơn vị {units[item]}, "
                                f"phép đo dùng {measure['unit']}.")


def _text(number):
    return format(number.normalize(), "f")


def _split(measure, links):
    """Build provisional lines until both the split and every reference have passed."""
    candidates, conflicts, seen = [], set(), set()
    total = Decimal(0)
    quantity = Decimal(measure["quantity"]) if measure else None
    for link in links:
        pair = link["activity_id"], link["item_code"]
        target = f"công việc {pair[0]} và mã BOQ {pair[1]}"
        if pair in seen:
            conflicts.add(("DUPLICATE_ALLOCATION", f"Trùng liên kết tới {target}."))
        seen.add(pair)
        value = link["weight"]
        weight = Decimal(value) if isinstance(value, str) and _WEIGHT.fullmatch(value) else None
        if weight is None or not 0 < weight <= 1:
            conflicts.add(("INVALID_WEIGHT", f"Trọng số cho {target} phải là chuỗi số "
                           "lớn hơn 0, tối đa 1 và tối đa 6 chữ số thập phân."))
            total = None  # A partial sum cannot diagnose under-allocation.
            continue
        if total is not None:
            total += weight
        if quantity is not None:
            share = quantity * weight
            if measure["unit"] == "ea" and share != share.to_integral_value():
                conflicts.add(("FRACTIONAL_EA", f"Phân bổ cho {target} ra {_text(share)} ea. "
                               "Số lượng phải nguyên."))
            candidates.append({**measure, **link, "weight": _text(weight), "quantity": _text(share)})
    if links and total is not None and total != 1:
        conflicts.add(("WEIGHT_SUM", f"Tổng trọng số là {_text(total)}, phải bằng đúng 1."))
    return candidates, conflicts


def evaluate(measurements, allocations, activities, items, blocked_activities):
    """Return complete groups only. Unmatched references take priority over ambiguity."""
    measured, bases = _measurements(measurements)
    groups = _groups(allocations)
    tasks = {row["activity_id"]: row["wbs_id"] for row in activities}
    units = {row["item_code"]: row["unit"] for row in items}
    blocked = set(blocked_activities)
    lines, issues, unmatched, ambiguous = [], [], [], []
    # At most 12 integer and 12 fractional places in each exact product.
    with localcontext(Context(prec=28)):
        for key in sorted(measured.keys() | groups.keys()):
            measure, links = measured.get(key), groups.get(key, [])
            candidates, conflicts = _split(measure, links)
            missing = set()
            for link in links:
                missing.update(_references(link, measure, tasks, units, blocked))
            if not measure:
                missing.add(("UNKNOWN_MEASURE", f"Liên kết tham chiếu phép đo {key} không tồn tại."))
            else:
                element, basis = measure["element_id"], measure["basis"]
                if bases[element, basis] > 1:
                    conflicts.add(("DUPLICATE_BASIS", f"Cấu kiện {element} được đo nhiều lần "
                                   f"trên cùng cơ sở {basis}."))
                if not links:
                    missing.add(("MISSING_ALLOCATION", f"Phép đo {key} chưa có liên kết phân bổ."))

            if missing:
                unmatched.append(key)
            elif conflicts:
                ambiguous.append(key)
            else:
                lines.extend(sorted(candidates, key=lambda row: (row["activity_id"], row["item_code"])))
            issues.extend(dict(code=code, subject=key, message=msg)
                          for code, msg in sorted(missing | conflicts))
    return dict(lines=lines, issues=issues, unmatched=unmatched, ambiguous=ambiguous)
