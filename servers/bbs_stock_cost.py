"""Price new stock and charge per cut piece in an existing BBS cutting plan."""
from collections import defaultdict
from decimal import Decimal
import re

from servers.bbs_cut import _CODE, _positive_mm
from servers.storage import check


_RATE_FIELDS = {"grade", "diameter_mm", "stock_mm", "bar_vnd"}


def _rate_index(rates, stock_mm):
    check(isinstance(rates, list) and len(rates) <= 64, "BBS_INVALID_STOCK_RATES")
    by_size = {}
    for row in rates:
        check(isinstance(row, dict) and row.keys() == _RATE_FIELDS, "BBS_INVALID_STOCK_RATE")
        grade, diameter = row["grade"], row["diameter_mm"]
        check(isinstance(grade, str) and len(grade) <= 48 and re.fullmatch(_CODE, grade),
              "BBS_INVALID_GRADE")
        check(_positive_mm(diameter) and len(diameter.partition(".")[2]) <= 6
              and Decimal(diameter) <= 1000, "BBS_INVALID_DIAMETER")
        length = row["stock_mm"]
        check(type(length) is int and length > 0, "BBS_INVALID_STOCK_MM")
        check(length == stock_mm, "BBS_STOCK_RATE_LENGTH_MISMATCH")
        bar_vnd = row["bar_vnd"]
        check(type(bar_vnd) is int and 1 <= bar_vnd <= 10**9, "BBS_INVALID_BAR_VND")
        key = grade, diameter
        check(key not in by_size, "BBS_DUPLICATE_STOCK_RATE")
        by_size[key] = bar_vnd
    return by_size


def price(patterns, rates, stock_mm, cut_vnd):
    """Price validated patterns in whole VND, with no purchase charge for inventory."""
    check(type(stock_mm) is int and stock_mm > 0, "BBS_INVALID_STOCK_MM")
    check(type(cut_vnd) is int and 0 <= cut_vnd <= 10**7, "BBS_INVALID_CUT_VND")
    rate_by_size = _rate_index(rates, stock_mm)
    groups = defaultdict(list)
    for pattern in patterns:
        if pattern["origin"] == "new":
            check(pattern["length_mm"] == stock_mm, "BBS_STOCK_PATTERN_LENGTH_MISMATCH")
        groups[pattern["grade"], pattern["diameter_mm"]].append(pattern)

    by_size = []
    complete = True
    purchase = cutting = 0
    for grade, diameter in sorted(groups, key=lambda key: (key[0], Decimal(key[1]))):
        group = groups[grade, diameter]
        new_count = sum(p["origin"] == "new" for p in group)
        pieces = sum(len(p["cuts_mm"]) for p in group)
        bar_vnd = rate_by_size.get((grade, diameter))
        cutting_vnd = pieces * cut_vnd
        if new_count and bar_vnd is None:
            purchase_vnd = total_vnd = None
            complete = False
        else:
            purchase_vnd = new_count * bar_vnd if new_count else 0
            total_vnd = purchase_vnd + cutting_vnd
            purchase += purchase_vnd
        cutting += cutting_vnd
        by_size.append(dict(grade=grade, diameter_mm=diameter, new_count=new_count,
                            inventory_count=len(group) - new_count, pieces=pieces, bar_vnd=bar_vnd,
                            purchase_vnd=purchase_vnd, cutting_vnd=cutting_vnd, total_vnd=total_vnd))
    return dict(complete=complete, purchase_vnd=purchase if complete else None, cutting_vnd=cutting,
                total_vnd=purchase + cutting if complete else None, by_size=by_size)
