"""Plan whole BBS cuts against finite lots and unlimited new lengths, in mm."""
from collections import defaultdict
from decimal import Decimal
from math import gcd
import re

from servers import bbs_cut
from servers.storage import check


_MAX_STEPS = 100_000  # Candidate slots across all groups, independent of wall time.
_FIELDS = {"lot_id", "grade", "diameter_mm", "length_mm", "quantity", "status"}


def _diameter(value):
    check(bbs_cut._positive_mm(value) and len(value.partition(".")[2]) <= 6
          and Decimal(value) <= 1000, "BBS_INVALID_DIAMETER")


def _inventory(inventory):
    check(isinstance(inventory, list) and len(inventory) <= 64, "BBS_INVALID_INVENTORY")
    groups = defaultdict(list)
    seen = set()
    count = 0
    for row in inventory:
        check(isinstance(row, dict) and row.keys() == _FIELDS, "BBS_INVALID_LOT")
        for field in ("lot_id", "grade"):
            value = row[field]
            check(isinstance(value, str) and len(value) <= 48 and re.fullmatch(bbs_cut._CODE, value),
                  f"BBS_INVALID_{field.upper()}")
        lot = row["lot_id"]
        check(lot.lower() not in seen, "BBS_DUPLICATE_LOT")
        seen.add(lot.lower())
        _diameter(row["diameter_mm"])
        quantity, length = row["quantity"], row["length_mm"]
        check(type(quantity) is int and 0 < quantity <= 256 - count, "BBS_INVALID_LOT_QUANTITY")
        check(type(length) is int and 0 < length <= 100000, "BBS_INVALID_LOT_LENGTH")
        check(row["status"] in ("available", "reserved", "blocked"), "BBS_INVALID_LOT_STATUS")
        count += quantity
        if row["status"] == "available":
            groups[row["grade"], row["diameter_mm"]].extend([(length, lot)] * quantity)
    return groups


def _greedy(items, sources, order, kerf_mm):
    """Try open bars before drawing more material. Each new piece fits a new bar."""
    free = [length + kerf_mm for length, _ in sources]
    opened, path = [], []
    for size, _ in items:
        j = next((k for k in opened if bbs_cut._fits(free[k], size, kerf_mm)), None)
        if j is None:
            j = next(k for k in order if bbs_cut._fits(free[k], size, kerf_mm))
            opened.append(j)
        free[j] -= size
        path.append(j)
    return (sum(not sources[j][1] for j in opened), sum(sources[j][0] for j in opened)), path


def _pack(items, lots, stock_mm, steps, baseline_steps, kerf_mm):
    # Replay the original all-new comparison in exactly the same group order,
    # even if a prior group consumed the entire inventory search budget.
    bins, proven = bbs_cut._pack(items, stock_mm, baseline_steps, kerf_mm)
    baseline = [(stock_mm, "", batch) for batch in bins]
    smallest = items[-1][0]
    available = sorted((length, lot) for length, lot in lots if length + kerf_mm >= smallest)
    if not available:
        return baseline, proven

    sources = available + [(stock_mm, "")] * len(items)
    order = list(range(len(sources)))
    longest = sorted(order, key=lambda j: (not sources[j][1], -sources[j][0]))
    best, assignment = min(_greedy(items, sources, order, kerf_mm), _greedy(items, sources, longest, kerf_mm))
    baseline_score = len(bins), len(bins) * stock_mm
    if baseline_score < best:
        best, assignment = baseline_score, None
    demand = sum(size for size, _ in items)
    lengths = [length for length, _ in available]
    unit = gcd(*lengths)
    # An exact end can save a kerf only if the effective piece sizes divide
    # that capacity in their common unit. Bounds never charge virtual mm.
    step = gcd(*(size for size, _ in items))
    capacities = [length + kerf_mm if (length + kerf_mm) % step == 0 else length for length in lengths]
    bonus = sum(capacities) - sum(lengths)
    new_capacity = stock_mm + kerf_mm if (stock_mm + kerf_mm) % step == 0 else stock_mm
    # Each prefix consists of pieces at least as long as its last member.
    lower = max(0, (demand - sum(capacities) + new_capacity - 1) // new_capacity)
    for i, (size, _) in enumerate(items, 1):
        missing = i - sum(length // size for length in capacities)
        capacity = new_capacity // size
        lower = max(lower, (missing + capacity - 1) // capacity)

    free = [length + kerf_mm for length, _ in sources]
    path = []

    def visit(i, new, drawn, waste):
        nonlocal best, assignment
        # At the minimum possible new count, the rest must come from whole lots.
        # Gaps shorter than the smallest piece can never be used again.
        count = max(new, lower)
        need = demand + waste - count * new_capacity - bonus
        bound = count * stock_mm + max(drawn, ((need + unit - 1) // unit) * unit)
        if (count, bound) >= best:
            return True
        if i == len(items):
            best, assignment = (new, drawn + new * stock_mm), path.copy()
            return True

        size = items[i][0]
        tried = set()
        for j, (length, lot) in enumerate(sources):
            if next(steps, None) is None:
                return False
            space = free[j]
            if not bbs_cut._fits(space, size, kerf_mm):
                continue
            opening = space == length + kerf_mm
            # Paid slots of equal free length are interchangeable. Unused slots
            # must also agree on their cost, including whether they are new.
            cost = (opening and not lot, length if opening and lot else 0)
            if (space, cost) in tried:
                continue
            tried.add((space, cost))
            free[j] -= size
            path.append(j)
            # Count only physical unused mm here. The virtual kerf may have
            # already been excluded from the capacity bound above.
            waste_here = max(0, free[j] - kerf_mm) if free[j] < smallest else 0
            complete = visit(i + 1, new + cost[0], drawn + cost[1], waste + waste_here)
            path.pop()
            free[j] += size
            if not complete:
                return False
            if opening and not lot:  # All following new bars are unopened.
                break
        return True

    proven = visit(0, 0, 0, 0)
    if assignment is None:
        return baseline, proven
    batches = defaultdict(list)
    for j, item in zip(assignment, items, strict=True):
        batches[j].append(item)
    return [(*sources[j], batch) for j, batch in batches.items()], proven


def plan(rows, inventory, stock_mm, kerf_mm):
    """Minimize (new bars, total input mm). A budget stop retains a complete plan."""
    check(type(stock_mm) is int and 0 < stock_mm <= 100000, "BBS_INVALID_STOCK_MM")
    check(type(kerf_mm) is int and 0 <= kerf_mm <= 1000 and kerf_mm < stock_mm, "BBS_INVALID_KERF_MM")
    groups = bbs_cut._groups(rows, stock_mm, kerf_mm)
    check(groups, "BBS_INVALID_CUT_ROWS")
    for row in rows:
        if "unit_mm" in row:
            check(len(row["unit_mm"].partition(".")[2]) <= 6, "BBS_INVALID_UNIT_MM")
    lots = _inventory(inventory)
    steps = iter(range(_MAX_STEPS))
    baseline_steps = iter(range(bbs_cut._MAX_STEPS))
    patterns = []
    optimal = True
    for grade, diameter in sorted(groups, key=lambda key: (key[0], Decimal(key[1]))):
        _diameter(diameter)
        batches, proven = _pack(groups[grade, diameter], lots[grade, diameter], stock_mm,
                                steps, baseline_steps, kerf_mm)
        optimal = optimal and proven
        for length, lot, batch in batches:
            cuts = [size - kerf_mm for size, _ in batch]
            loss = bbs_cut._loss(cuts, length, kerf_mm)
            offcut = length - sum(cuts) - loss
            check(cuts and offcut >= 0, "BBS_INVALID_PATTERN")
            patterns.append(dict(grade=grade, diameter_mm=diameter, origin="inventory" if lot else "new",
                                 lot_id=lot, length_mm=length, marks=[mark for _, mark in batch],
                                 cuts_mm=cuts, loss_mm=loss, offcut_mm=offcut))
    return dict(patterns=patterns, optimal=optimal)
