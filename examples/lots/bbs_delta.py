"""Compare two offline revit_bbs_review drafts by grade and diameter."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from math import ceil
import re

from servers.storage import check


def _code(value):
    return (isinstance(value, str) and bool(value) and value.isascii()
            and value.isprintable() and value == value.strip())


def _amount(value):
    check(isinstance(value, str) and len(value) <= 128
          and re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?", value), "BBS_DELTA_DECIMAL")
    return Decimal(value)


def _integer(value):
    check(type(value) is int and value >= 0, "BBS_DELTA_INTEGER")
    return value


def _text(value):
    return format(value.normalize(), "f") if value else "0"


@dataclass
class _Totals:
    pieces: int = 0
    mm: Decimal = Decimal(0)
    kg: Decimal = Decimal(0)
    stock: int = 0
    offcut: int = 0
    loss: int = 0

    def delta(self, old):
        return dict(delta_pieces=self.pieces - old.pieces, delta_mm=_text(self.mm - old.mm),
                    delta_kg=_text(self.kg - old.kg), delta_stock=self.stock - old.stock,
                    delta_offcut_mm=self.offcut - old.offcut, delta_loss_mm=self.loss - old.loss)


def _group(row):
    return row["level"], row["host_mark"], row["grade"], row["diameter_mm"], row["shape"]


def _snapshot(result):
    check(_code(result["document"]) and _code(result["revision"])
          and (result["baseline_revision"] is None or _code(result["baseline_revision"])),
          "BBS_DELTA_SOURCE")
    check(result["status"] == "review_required" and result["write_allowed"] is False,
          "BBS_DELTA_EXPECTED_DRAFT")
    stock, kerf = _integer(result["stock_mm"]), _integer(result["kerf_mm"])
    check(stock > kerf, "BBS_DELTA_STOCK_INPUT")
    by_size, groups = defaultdict(_Totals), defaultdict(_Totals)
    total = _Totals()
    remaining = Counter()
    marks = set()
    for row in result["rows"]:
        size = row["grade"], row["diameter_mm"]
        mark = row["mark"]
        check(_code(mark) and mark.lower() not in marks and _code(size[0]) and _amount(size[1]) > 0,
              "BBS_DELTA_ROW")
        marks.add(mark.lower())
        qty, cut = _integer(row["quantity"]), _integer(row["cut_mm"])
        unit, length, kg = map(_amount, (row["unit_mm"], row["length_mm"], row["mass_kg"]))
        check(qty > 0 and unit > 0 and unit * qty == length and ceil(unit) == cut,
              "BBS_DELTA_LENGTH")
        remaining[size, mark, cut] = qty
        # Length already includes overlaps. Use the mass rounded once per Mark.
        for bucket in (groups[_group(row)], by_size[size], total):
            bucket.pieces += qty
            bucket.mm += length
            bucket.kg += kg

    for group in result["groups"]:
        expected = _Totals(_integer(group["pieces"]), _amount(group["length_mm"]),
                           _amount(group["mass_kg"]))
        check(groups.pop(_group(group), None) == expected, "BBS_DELTA_GROUP")
    check(not groups, "BBS_DELTA_MISSING_GROUP")

    for pattern in result["patterns"]:
        size = pattern["grade"], pattern["diameter_mm"]
        cuts = pattern["cuts_mm"]
        offcut, loss = _integer(pattern["offcut_mm"]), _integer(pattern["loss_mm"])
        total_cut = sum(map(_integer, cuts))
        exact = total_cut + (len(cuts) - 1) * kerf == stock
        check(cuts and loss == kerf * (len(cuts) - int(exact)) and total_cut + offcut + loss == stock,
              "BBS_DELTA_STOCK_BALANCE")
        for mark, cut in zip(pattern["marks"], cuts, strict=True):
            key = size, mark, cut
            check(remaining[key] > 0, "BBS_DELTA_PATTERN")
            remaining[key] -= 1
        for bucket in (by_size[size], total):
            bucket.stock += 1
            bucket.offcut += offcut
            bucket.loss += loss
    check(not remaining.total(), "BBS_DELTA_MISSING_PIECES")
    check(total == _Totals(_integer(result["pieces"]), _amount(result["total_length_mm"]),
                           _amount(result["total_mass_kg"]), _integer(result["stock_count"]),
                           _integer(result["offcut_mm"]), _integer(result["loss_mm"])),
          "BBS_DELTA_TOTAL")
    return total, by_size


def compare(previous, current):
    """Return signed current-minus-previous totals, including lost and newly observed sizes."""
    try:
        check(previous["document"] == current["document"], "BBS_DELTA_DOCUMENT")
        check(current["baseline_revision"] == previous["revision"] != current["revision"],
              "BBS_DELTA_REVISION")
        check(previous["stock_mm"] == current["stock_mm"] and previous["kerf_mm"] == current["kerf_mm"],
              "BBS_DELTA_STOCK_INPUT")
        with localcontext(Context(prec=260)):
            old, before = _snapshot(previous)
            new, after = _snapshot(current)
            sizes = sorted(before.keys() | after.keys(), key=lambda key: (key[0], Decimal(key[1])))
            rows = [dict(grade=g, diameter_mm=d, **after[g, d].delta(before[g, d])) for g, d in sizes]
            return dict(**new.delta(old), by_size=rows)
    except (KeyError, TypeError) as exc:
        raise ValueError("BBS_DELTA_INVALID_RESULT") from exc
