"""Offline comparison of stock counts for an already measured bar schedule."""
from collections import defaultdict
from decimal import Decimal
from math import ceil
import re

from servers.storage import check


_CODE = r"[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*"
_MM = r"(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?"
_MAX_STEPS = 100_000  # Candidate slots examined across all exact searches in one review.


def _positive_mm(value):
    return (isinstance(value, str) and len(value) <= 64 and value != "0"
            and re.fullmatch(_MM, value))


def _groups(rows, stock_mm, kerf_mm):
    check(isinstance(rows, list) and len(rows) <= 64, "BBS_INVALID_CUT_ROWS")
    groups = defaultdict(list)
    seen = set()
    pieces = 0
    for row in rows:
        check(isinstance(row, dict), "BBS_INVALID_CUT_ROW")
        for field in ("mark", "grade"):
            code = row.get(field)
            check(isinstance(code, str) and len(code) <= 48 and re.fullmatch(_CODE, code),
                  f"BBS_INVALID_{field.upper()}")
        mark = row["mark"]
        check(mark.lower() not in seen, "BBS_DUPLICATE_MARK")
        seen.add(mark.lower())
        diameter = row.get("diameter_mm")
        check(_positive_mm(diameter), "BBS_INVALID_DIAMETER")
        count, cut = row.get("quantity"), row.get("cut_mm")
        check(type(count) is int and 0 < count <= 256 - pieces, "BBS_INVALID_QUANTITY")
        check(type(cut) is int and cut > 0, "BBS_INVALID_CUT_MM")
        check(cut == stock_mm or cut + kerf_mm <= stock_mm, "BBS_CUT_TOO_LONG")
        if "unit_mm" in row:
            unit = row["unit_mm"]
            check(_positive_mm(unit) and ceil(Decimal(unit)) == cut, "BBS_CUT_LENGTH_MISMATCH")
        pieces += count
        groups[row["grade"], diameter].extend([(cut + kerf_mm, mark)] * count)
    return groups


def _fits(space, size, kerf_mm):
    # Each piece includes one kerf. Each source has one extra virtual kerf.
    # Either the last piece reaches the end exactly, or its cut must fit in full.
    return space == size or space >= size + kerf_mm


def _loss(cuts, length, kerf_mm):
    cuts_before_last = len(cuts) - 1
    exact = sum(cuts) + cuts_before_last * kerf_mm == length
    return (cuts_before_last if exact else len(cuts)) * kerf_mm


def _fit(items, capacity, count, steps, kerf_mm):
    """Try a fixed count. False proves infeasibility, None means budget exhausted."""
    free = [capacity] * count
    bins = [[] for _ in free]
    smallest = items[-1][0]

    def place(i, spare):
        if i == len(items):
            return True
        size, _ = items[i]
        tried = set()
        for j, space in enumerate(free):
            if next(steps, None) is None:
                return None
            # Only remaining space matters within one grade and diameter.
            if not _fits(space, size, kerf_mm) or space in tried:
                continue
            tried.add(space)
            # A gap shorter than every remaining piece consumes spare space permanently.
            gap = space - size
            wasted = gap if gap < smallest else 0
            if wasted > spare:
                continue
            free[j] = gap
            bins[j].append(items[i])
            result = place(i + 1, spare - wasted)
            if result is not False:
                return result
            bins[j].pop()
            free[j] += size
        return False

    result = place(0, count * capacity - sum(size for size, _ in items))
    return bins if result else result


def _pack(items, stock_mm, steps, kerf_mm):
    """First fit decreasing, then test smaller counts from a proven lower bound."""
    items.sort(key=lambda item: (-item[0], item[1]))
    free, bins = [], []
    total = sum(size for size, _ in items)
    capacity = stock_mm + kerf_mm
    lower = (total + capacity - 1) // capacity
    for i, item in enumerate(items, 1):
        size, _ = item
        # Every item in this prefix is at least this long.
        per_stock = capacity // size
        lower = max(lower, (i + per_stock - 1) // per_stock)
        for j, space in enumerate(free):
            if _fits(space, size, kerf_mm):
                free[j] -= size
                bins[j].append(item)
                break
        else:
            free.append(capacity - size)
            bins.append([item])

    for count in range(lower, len(bins)):
        result = _fit(items, capacity, count, steps, kerf_mm)
        if result is None:
            return bins, False
        if result:
            return result, True
    return bins, True


def review(rows, stock_mm, kerf_mm):
    """Compare whole pieces. A last piece ending at the stock end needs no cut."""
    check(type(stock_mm) is int and stock_mm > 0, "BBS_INVALID_STOCK_MM")
    check(type(kerf_mm) is int and 0 <= kerf_mm < stock_mm, "BBS_INVALID_KERF_MM")
    groups = _groups(rows, stock_mm, kerf_mm)
    steps = iter(range(_MAX_STEPS))
    patterns = []
    optimal = True
    for grade, diameter in sorted(groups, key=lambda key: (key[0], Decimal(key[1]))):
        bins, proven = _pack(groups[grade, diameter], stock_mm, steps, kerf_mm)
        optimal = optimal and proven
        for batch in bins:
            cuts = [size - kerf_mm for size, _ in batch]
            loss = _loss(cuts, stock_mm, kerf_mm)
            offcut = stock_mm - sum(cuts) - loss
            check(batch and offcut >= 0, "BBS_INVALID_PATTERN")
            patterns.append(dict(grade=grade, diameter_mm=diameter, marks=[mark for _, mark in batch],
                                 cuts_mm=cuts, loss_mm=loss, offcut_mm=offcut))
    return dict(stock_mm=stock_mm, kerf_mm=kerf_mm, patterns=patterns, stock_count=len(patterns),
                offcut_mm=sum(p["offcut_mm"] for p in patterns),
                loss_mm=sum(p["loss_mm"] for p in patterns), optimal=optimal)
