"""Reconcile proposed cuts against a BBS and an unchanged inventory snapshot."""
from collections import Counter
from decimal import Decimal
from math import ceil
import re

from servers.storage import check


_CODE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*")
_MM = re.compile(r"(?:0|[1-9][0-9]*)(?:\.[0-9]{0,5}[1-9])?")
_LOT = {"lot_id", "grade", "diameter_mm", "length_mm", "quantity", "status"}
_PATTERN = {"grade", "diameter_mm", "origin", "lot_id", "length_mm",
            "marks", "cuts_mm", "loss_mm", "offcut_mm"}


def _integer(value, low, high):
    return type(value) is int and low <= value <= high


def _code(value):
    return isinstance(value, str) and len(value) <= 48 and _CODE.fullmatch(value)


def _positive(value):
    return (isinstance(value, str) and len(value) <= 25 and value != "0"
            and _MM.fullmatch(value))


def _material(item):
    grade, diameter = item.get("grade"), item.get("diameter_mm")
    check(_code(grade), "BBS_STOCK_GRADE")
    check(_positive(diameter) and Decimal(diameter) <= 1000, "BBS_STOCK_DIAMETER")
    return grade, diameter


def _demand(rows):
    check(isinstance(rows, list) and 1 <= len(rows) <= 64, "BBS_STOCK_ROWS")
    required, seen = {}, set()
    pieces = cut_mm = 0
    for row in rows:
        check(isinstance(row, dict), "BBS_STOCK_ROW")
        mark, quantity, cut = row.get("mark"), row.get("quantity"), row.get("cut_mm")
        check(_code(mark), "BBS_STOCK_MARK")
        check(mark.lower() not in seen, "BBS_STOCK_DUPLICATE_MARK")
        seen.add(mark.lower())
        check(_integer(quantity, 1, 256 - pieces), "BBS_STOCK_QUANTITY")
        check(_integer(cut, 1, 100000), "BBS_STOCK_CUT")
        if "unit_mm" in row:
            unit = row["unit_mm"]
            check(_positive(unit) and ceil(Decimal(unit)) == cut, "BBS_STOCK_UNIT_CUT")
        required[mark] = (_material(row), cut, quantity)
        pieces += quantity
        cut_mm += quantity * cut
    return required, pieces, cut_mm


def _index(inventory):
    check(isinstance(inventory, list) and len(inventory) <= 64, "BBS_STOCK_INVENTORY")
    lots, seen = {}, set()
    count = 0
    for lot in inventory:
        check(isinstance(lot, dict) and lot.keys() == _LOT, "BBS_STOCK_LOT")
        key = lot["lot_id"]
        check(_code(key), "BBS_STOCK_LOT_ID")
        check(key.lower() not in seen, "BBS_STOCK_DUPLICATE_LOT")
        seen.add(key.lower())
        _material(lot)
        check(_integer(lot["length_mm"], 1, 100000), "BBS_STOCK_LOT_LENGTH")
        check(_integer(lot["quantity"], 1, 256 - count), "BBS_STOCK_LOT_QUANTITY")
        check(lot["status"] in ("available", "reserved", "blocked"), "BBS_STOCK_LOT_STATUS")
        count += lot["quantity"]
        lots[key] = lot
    return lots


def verify(rows, inventory, stock_mm, kerf_mm, patterns):
    """Check each physical source. No separation cut at an exact end."""
    check(_integer(stock_mm, 1, 100000), "BBS_STOCK_LENGTH")
    check(_integer(kerf_mm, 0, 1000) and kerf_mm < stock_mm, "BBS_STOCK_KERF")
    required, pieces, cut_mm = _demand(rows)
    lots = _index(inventory)
    check(isinstance(patterns, list) and 1 <= len(patterns) <= pieces, "BBS_STOCK_PATTERNS")
    used, made = Counter(), Counter()
    new_count = offcut_mm = exact_ends = 0
    for bar in patterns:
        check(isinstance(bar, dict) and bar.keys() == _PATTERN, "BBS_STOCK_PATTERN")
        material = _material(bar)
        key, length = bar["lot_id"], bar["length_mm"]
        check(_integer(length, 1, 100000), "BBS_STOCK_BAR_LENGTH")
        if bar["origin"] == "new":
            check(key == "" and length == stock_mm, "BBS_STOCK_NEW_BAR")
            new_count += 1
        else:
            check(bar["origin"] == "inventory", "BBS_STOCK_ORIGIN")
            check(_code(key) and key in lots, "BBS_STOCK_UNKNOWN_LOT")
            lot = lots[key]
            check(lot["status"] == "available", "BBS_STOCK_UNAVAILABLE")
            check(length == lot["length_mm"] and material == (lot["grade"], lot["diameter_mm"]),
                  "BBS_STOCK_LOT_MISMATCH")
            used[key] += 1
            check(used[key] <= lot["quantity"], "BBS_STOCK_OVERDRAW")

        marks, cuts = bar["marks"], bar["cuts_mm"]
        check(isinstance(marks, list) and isinstance(cuts, list)
              and 1 <= len(marks) == len(cuts) <= pieces, "BBS_STOCK_PAIRS")
        for mark, cut in zip(marks, cuts, strict=True):
            check(_code(mark) and mark in required, "BBS_STOCK_UNKNOWN_MARK")
            size, expected, quantity = required[mark]
            check(size == material, "BBS_STOCK_MARK_MATERIAL")
            check(_integer(cut, 1, 100000) and cut == expected, "BBS_STOCK_MARK_CUT")
            made[mark] += 1
            check(made[mark] <= quantity, "BBS_STOCK_EXTRA_PIECE")
        loss, remainder = bar["loss_mm"], bar["offcut_mm"]
        exact = length - sum(cuts) == (len(cuts) - 1) * kerf_mm
        exact_ends += int(exact)
        check(_integer(loss, 0, length) and loss == (len(cuts) - int(exact)) * kerf_mm,
              "BBS_STOCK_LOSS")
        check(_integer(remainder, 0, length) and length == sum(cuts) + loss + remainder,
              "BBS_STOCK_BAR_BALANCE")
        offcut_mm += remainder

    check(made.total() == pieces, "BBS_STOCK_MISSING_PIECE")
    # Compute inputs from the inventory ledger and demand from the original BBS.
    input_mm = new_count * stock_mm + sum(lots[key]["length_mm"] * n for key, n in used.items())
    loss_mm = (pieces - exact_ends) * kerf_mm
    check(input_mm == cut_mm + loss_mm + offcut_mm, "BBS_STOCK_TOTAL_BALANCE")
    ledger = [dict(lot, used=used[key], remaining=lot["quantity"] - used[key])
              for key, lot in lots.items()]
    return dict(inventory_count=used.total(), new_count=new_count, pieces=pieces,
                input_mm=input_mm, cut_mm=cut_mm, loss_mm=loss_mm, offcut_mm=offcut_mm, lots=ledger)
