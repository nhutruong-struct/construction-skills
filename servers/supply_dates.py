"""R11/R13 · Gate, warehouse and dated supply ledgers. No postings or purchase orders."""
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, ROUND_CEILING

from servers.storage import check, encode, valid_id

_SKU = ("po", "line", "item_code", "spec", "unit", "warehouse")
_BATCH = (*_SKU, "batch", "lot_id", "gate")
_TABLES = {"R11": {"orders", "deliveries", "receipts", "weighing", "returns"},
           "R13": {"demands", "stock", "deliveries", "priorities"}}
_CONTACT = {"R11": "Thủ kho, mua hàng và kế toán vật tư", "R13": "Thủ kho, kỹ sư kế hoạch và trưởng mua hàng"}
_ZERO = Decimal(0)


def _text(value):
    return type(value) is str and 0 < len(value) <= 128 and value.isprintable() and value.strip() == value


def _day(value):
    try:
        return _text(value) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _key(row, keys):
    return tuple(row.get(k) if _text(row.get(k)) else "" for k in keys)


def _pick(row, keys):
    return {k: row.get(k) for k in keys}


def _number(value):
    if type(value) in (int, float) and 0 <= value <= 10**12:
        result = Decimal(str(value))
        if result.as_tuple().exponent >= -9:
            return result
    return None


def _quantity(row, field="quantity"):
    q = _number(row.get(field))
    if q is not None and row.get("unit") in ("bao", "ea") and q != int(q):
        return None
    return q


def _n(value):
    if value is None:
        return None
    return int(value) if int(value) == value else float(value)


def _line(row):
    return _key(row, ("po", "line"))


def _index(rows, *fields):
    index = defaultdict(list)
    for r in rows:
        index[_key(r, fields)].append(r)
    return index


def _inputs(code, header, tables):
    check(code in _TABLES and set(tables) == _TABLES[code] and _day(header.get("as_of")), "SUPPLY_TABLES")
    repeated = 0
    records = {}
    for name, items in tables.items():
        check(isinstance(items, list), "SUPPLY_ROWS")
        ids, refs = set(), defaultdict(list)
        for row in items:
            check(isinstance(row, dict) and not any(k.startswith("_") for k in row), "SUPPLY_ROW")
            valid_id(row.get("id"))
            check(row["id"] not in ids, "SUPPLY_DUPLICATE_ID")
            ids.add(row["id"])
            refs[row["ref"] if _text(row.get("ref")) else row["id"]].append(row)
        records[name] = []
        for copies in refs.values():
            conflict = len({encode({k: v for k, v in r.items() if k != "id"}) for r in copies}) != 1
            if not conflict:
                repeated += len(copies) - 1
            for row in copies if conflict else copies[:1]:
                ok = (not conflict and _text(row.get("ref")) and all(_key(row, _SKU))
                      and all(row.get(k, header[k]) == header[k] for k in ("project", "scope")))
                links = [[name, r["id"]] for r in ([row] if conflict else copies)]
                records[name].append(dict(row, _valid=ok, _links=links))
    # A second export may assign another row locator to the very same GR line.
    # Merge only when every business field remains equal, retaining both locators.
    if code == "R11":
        distinct = []
        for copies in _index(records["receipts"], "receipt", "receipt_line").values():
            bodies = {encode({k: v for k, v in r.items() if k not in ("id", "ref", "_links")}) for r in copies}
            if len(bodies) == 1 and copies[0]["_valid"]:
                repeated += len(copies)-1
                distinct.append(dict(copies[0], _links=[pair for r in copies for pair in r["_links"]]))
            else:
                distinct.extend(copies)
        records["receipts"] = distinct
    return records, repeated


def _finding(code, key, rule, refs, problems, message, **fields):
    links = list(dict.fromkeys(tuple(pair) for row in refs for pair in row["_links"]))
    check(0 < len(links) <= 500, "SPLIT_SUPPLY_EVIDENCE")
    return dict(subject=key, rule=rule, outcome="unknown" if problems else "pass", recipient=_CONTACT[code],
                detail=" ".join(dict.fromkeys(problems)) if problems else message,
                links=[list(p) for p in links], **fields)


def _dated(row, start, end):
    return (row["_valid"] and row.get("confirmed") is True and _day(row.get("date"))
            and start <= row["date"] <= end)


def _balance(row):
    q, held, reserved = (_quantity(row, k) for k in ("quantity", "held", "reserved"))
    if None not in (q, held, reserved) and held + reserved <= q:
        return q - held - reserved
    return None


def _weighed(order, delivery, weights):
    if not weights:
        return order.get("require_weighing") is False
    if len(weights) != 1:
        return False
    r = weights[0]
    gross, tare, per_unit = map(_number, (r.get("gross_kg"), r.get("tare_kg"), order.get("kg_per_unit")))
    return (_dated(r, delivery["date"], delivery["date"]) and r.get("mass_unit") == "kg"
            and None not in (gross, tare, per_unit) and gross > tare and per_unit > 0
            and gross - tare == per_unit * _quantity(delivery))


def _warehouse_batch(gate, orders, receipts, scales, returns, duplicates, as_of):
    item = dict(_pick(gate, _BATCH), delivery_id=gate["id"], date=gate.get("date"), gate_qty=gate.get("quantity"),
                compensates=gate.get("compensates"), received=None, held=None, reserved=None, available=None,
                gate_returned=None, returned=None, net=None, unentered=None, compensated=0, missing=None)
    issues = []
    if (len(orders) != 1 or not _dated(orders[0], "0001-01-01", as_of) or not _quantity(orders[0])
            or type(orders[0].get("require_weighing")) is not bool):
        issues.append("Thiếu hoặc trùng đơn mua đã xác nhận đúng dòng hàng.")
    elif (not _dated(gate, orders[0]["date"], as_of) or not _quantity(gate)
          or not all(_key(gate, _BATCH)) or _key(gate, _SKU) != _key(orders[0], _SKU)
          or any(_key(r, _BATCH) != _key(gate, _BATCH) for r in receipts + scales + returns)):
        issues.append("Sai đơn, dòng, ngày, hàng, quy cách, đơn vị, kho, lô hoặc đợt.")
    elif duplicates:
        issues.append("Trùng mã đợt, phiếu cổng hoặc dòng phiếu nhập.")
    elif not _weighed(orders[0], gate, scales):
        issues.append("Cần phiếu cân đúng đợt, đúng đơn vị kg và hệ số khối lượng của đơn mua.")
    elif not receipts:
        issues.append("Chưa có phiếu nhập đối chiếu với cổng.")
    if issues:
        return item, issues, []

    by_receipt = {}
    for r in receipts:
        key = _key(r, ("receipt", "receipt_line"))
        if (not all(key) or not _dated(r, gate["date"], as_of) or not _quantity(r) or _balance(r) is None
                or (r.get("counted") is not None and _quantity(r, "counted") is None)):
            issues.append("Thiếu số, dòng, xác nhận, ngày, số lượng hoặc phần giữ và đã dành trên phiếu nhập.")
        else:
            by_receipt[key] = r
    gate_out, returned = _ZERO, Counter()
    for r in returns:
        if not _dated(r, gate["date"], as_of) or not _quantity(r) or not _text(r.get("reason")):
            issues.append("Phiếu trả thiếu xác nhận, ngày, lượng hoặc lý do.")
        elif r.get("stage") == "gate" and not r.get("receipt") and not r.get("receipt_line"):
            gate_out += _quantity(r)
        elif r.get("stage") == "warehouse":
            pair = _key(r, ("receipt", "receipt_line"))
            original = by_receipt.get(pair)
            if original and original["date"] <= r["date"]:
                returned[pair] += _quantity(r)
            else:
                issues.append("Phiếu trả chưa ghép đúng dòng nhập hoặc sớm hơn ngày nhập.")
        else:
            issues.append("Cần xác định hàng trả tại cổng hay sau khi nhập kho.")
    if issues:
        return item, issues, []
    qty = sum(_quantity(r) for r in receipts)
    net = qty - sum(returned.values())
    if qty + gate_out > _quantity(gate) or any(returned[k] > _balance(r) for k, r in by_receipt.items()):
        return item, ["Lượng nhập, trả, giữ và đã dành vượt chứng từ đối chiếu."], []
    held, reserved = (sum(_quantity(r, k) for r in receipts) for k in ("held", "reserved"))
    item.update(received=_n(qty), held=_n(held), reserved=_n(reserved), available=_n(net-held-reserved),
                returned=_n(qty-net), gate_returned=_n(gate_out), net=_n(net),
                unentered=_n(_quantity(gate)-qty), missing=_n(_quantity(gate)-net))
    confirmed = []
    for k, r in by_receipt.items():
        clean = _pick(r, (*_BATCH, "id", "ref", "receipt", "receipt_line", "delivery_id", "date", "confirmed",
                          "quantity", "held", "reserved", "counted"))
        clean.update(returned=_n(returned[k]), net=_n(_quantity(r)-returned[k]), available=_n(_balance(r)-returned[k]))
        confirmed.append(clean)
    return item, issues, confirmed


def _warehouse(t, as_of):
    orders = _index(t["orders"], "po", "line")
    groups = {name: _index(t[name], "delivery_id") for name in ("receipts", "weighing", "returns")}
    receipt_counts = _index(t["receipts"], "receipt", "receipt_line")
    batches = _index(t["deliveries"], "po", "line", "batch")
    gates = _index(t["deliveries"], "gate")
    ledger, notes = {}, []
    lines = defaultdict(list)
    for gate in t["deliveries"]:
        code = gate["id"]
        pos = _line(gate)
        line = orders[pos]
        rec, mass, ret = [by_id.pop((code,), []) for by_id in groups.values()]
        duplicate = (len(batches[_key(gate, ("po", "line", "batch"))]) > 1
                     or len(gates[_key(gate, ("gate",))]) > 1
                     or any(len(receipt_counts[_key(r, ("receipt", "receipt_line"))]) > 1 for r in rec))
        item, issues, confirmed = _warehouse_batch(gate, line, rec, mass, ret, duplicate, as_of)
        ledger[code] = dict(item=item, issues=issues, receipts=confirmed, gate=gate,
                            evidence=[gate, *line, *rec, *mass, *ret])
        lines[pos].append(code)

    # Only a later, expressly linked delivery may close an earlier shortage.
    for entry in sorted(ledger.values(), key=lambda e: str(e["item"]["date"])):
        item, gate = entry["item"], entry["gate"]
        if item["compensates"] is None or entry["issues"]:
            continue
        refs = batches.get((*_line(gate), item["compensates"]), []) if _text(item["compensates"]) else []
        parent = ledger[refs[0]["id"]] if len(refs) == 1 else None
        if (not parent or parent["issues"] or parent["item"]["compensates"] is not None
                or not _text(gate.get("authorization")) or parent["item"]["date"] >= item["date"]
                or parent["item"]["lot_id"] != item["lot_id"] or item["net"] <= 0
                or item["net"] > parent["item"]["missing"]):
            entry["issues"].append("Cần căn cứ giao bù đúng đợt thiếu, ngày, lô và lượng còn thiếu.")
            continue
        previous = parent["item"]
        previous["compensated"] = _n(Decimal(str(previous["compensated"])) + Decimal(str(item["net"])))
        previous["missing"] = _n(Decimal(str(previous["missing"])) - Decimal(str(item["net"])))
        entry["evidence"].append(parent["gate"])
        parent["evidence"].extend(entry["evidence"])

    totals, handoff = [], []
    for pos, order in orders.items():
        group = [ledger[code] for code in lines[pos]]
        if not group:
            notes.append(_finding("R11", order[0]["id"], "missing_gate", order,
                                  ["Đơn chưa có chứng từ giao tại cổng."], ""))
            continue
        ok = len(order) == 1 and all(not e["issues"] for e in group)
        total = dict(_pick(order[0], _SKU), ordered=order[0].get("quantity")) if order else dict(zip(("po", "line"), pos))
        for name in ("received", "returned", "net", "held", "reserved", "available"):
            total[name] = _n(sum(Decimal(str(e["item"][name])) for e in group)) if ok else None
        if ok:
            balance = _quantity(order[0]) - Decimal(str(total["net"]))
            total["balance"] = _n(balance)
            if balance < 0 or (balance > 0 and not any(e["item"]["missing"] for e in group)):
                notes.append(_finding("R11", order[0]["id"], "purchase_balance", [r for e in group for r in e["evidence"]],
                                      ["Lượng nhập ròng chưa khớp dòng mua. Kiểm phần giao thừa hoặc còn thiếu."],
                                      "", **total))
        totals.append(total)
    for key, entry in ledger.items():
        item, issues = entry["item"], entry["issues"]
        item["verified"] = not issues
        if not issues:
            handoff.extend(entry["receipts"])
            if item["missing"]:
                issues.append(f'Còn thiếu {item["missing"]} {item["unit"]} sau nhập, trả và giao bù đã xác nhận.')
        notes.append(_finding("R11", key, "delivery_receipt", entry["evidence"], issues,
                              "Đã nối phiếu cổng với nhập, phần trả, giữ và giao bù.", **item))
    for name, rest in groups.items():
        for rows in rest.values():
            notes.append(_finding("R11", rows[0]["id"], "orphan_" + name, rows,
                                  ["Chưa xác định đúng đợt giao của chứng từ."], ""))
    return notes, dict(batches=len(ledger), receipt_rows=len(handoff)), dict(
        orders=totals, batches=[e["item"] for e in ledger.values()], receipts=handoff)


def _rank(demands, priorities, as_of):
    """No implicit front order. A later demand may not consume stock ahead of an earlier deadline."""
    if len(priorities) != len(demands):
        return {}
    demand_by_id = {r["id"]: r for r in demands}
    decision_date = min(as_of, min(r["need_date"] for r in demands))
    ranks = {}
    for row in priorities:
        key = row.get("demand_id")
        if not _text(key) or key not in demand_by_id:
            return {}
        demand = demand_by_id[key]
        if (not _dated(row, "0001-01-01", decision_date)
                or _key(row, (*_SKU, "front", "need_date")) != _key(demand, (*_SKU, "front", "need_date"))
                or type(row.get("rank")) is not int or row["rank"] < 1 or key in ranks):
            return {}
        ranks[key] = row["rank"]
    if len(set(ranks.values())) != len(ranks):
        return {}
    dates = [demand_by_id[k]["need_date"] for k in sorted(ranks, key=ranks.get)]
    return ranks if sorted(dates) == dates else {}


def _supply_check(demands, stock, arrivals, snapshot_counts, delivery_counts, as_of):
    if not demands:
        return "Không có dòng nhu cầu tương ứng."
    if not stock:
        return "Thiếu số tồn có xác nhận, kể cả trường hợp tồn bằng không."
    if any(not r["_valid"] or not _text(r.get("front")) or not _day(r.get("need_date"))
           or not _quantity(r) or not _quantity(r, "pack") for r in demands):
        return "Cần nguồn nhu cầu đúng mũi, ngày, đơn vị và quy cách kiện."
    keys = {_key(r, _SKU) for r in [*demands, *stock, *arrivals]}
    if len(keys) != 1 or len({_quantity(r, "pack") for r in demands}) > 1:
        return "Đơn mua, mã hàng, kho, quy cách, đơn vị hoặc cỡ kiện chưa thống nhất."
    if len(_index(demands, "front", "need_date")) != len(demands):
        return "Trùng nhu cầu tại một mũi và ngày cần."
    first = min(d["need_date"] for d in demands)
    if any(not _dated(r, "0001-01-01", min(as_of, first)) or not _text(r.get("lot_id"))
           or len(snapshot_counts[_key(r, ("warehouse", "item_code", "lot_id"))]) != 1
           or _balance(r) is None or _balance(r) != _quantity(r, "available") for r in stock):
        return "Kiểm ngày chốt, lô trùng, phần giữ, đã dành và khả dụng của tồn chung."
    if len({r["date"] for r in stock}) != 1:
        return "Các lô tồn chưa cùng thời điểm chốt."
    for r in arrivals:
        if (not _dated(r, stock[0]["date"], "9999-12-31") or r["date"] == stock[0]["date"]
                or not _text(r.get("batch")) or not _text(r.get("lot_id")) or _balance(r) is None
                or ("available" in r and _quantity(r, "available") != _balance(r))
                or len(delivery_counts[_key(r, ("po", "line", "batch"))]) != 1):
            return "Đợt giao chưa xác nhận, bị lặp, lẫn kỳ tồn hoặc thiếu lượng có thể dùng."
    return None


def _take(pool, day, need):
    uses = []
    for source in pool:
        if not need or source["date"] > day:
            break
        used = min(need, source["left"])
        if used:
            source["left"] -= used
            need -= used
            uses.append(dict(origin=source["origin"], source_id=source["source_id"],
                             date=source["date"], lot_id=source["lot_id"], quantity=_n(used)))
    return uses, need


def _allocate(demands, stock, arrivals, ranks):
    sku = _pick(demands[0], _SKU)
    pack = _quantity(demands[0], "pack")
    pool = [dict(origin=kind, source_id=r["id"], date=r["date"], lot_id=r["lot_id"], batch=r.get("batch"),
                 available=_n(_balance(r)), left=_balance(r), ref=r["ref"])
            for kind, group in (("stock", stock), ("deliveries", arrivals)) for r in group]
    pool.sort(key=lambda r: (r["date"], r["source_id"]))
    allocations, daily = [], []
    dates = _index(demands, "need_date")
    cumulative = _ZERO
    for (day,), items in sorted(dates.items()):
        total = sum(_quantity(r) for r in items)
        uses, short = [], _ZERO
        if ranks:
            for d in sorted(items, key=lambda r: ranks[r["id"]]):
                quantity = _quantity(d)
                sources, missing = _take(pool, day, quantity)
                short += missing
                uses.extend(sources)
                allocations.append(dict(sku, demand_id=d["id"], front=d["front"], need_date=day, rank=ranks[d["id"]],
                                        quantity=_n(quantity), covered=_n(quantity-missing),
                                        shortage=_n(missing), used=sources))
        else:
            uses, short = _take(pool, day, total)
        cumulative += short
        daily.append(dict(sku, need_date=day, assigned=bool(ranks), used=uses, quantity=_n(total), covered=_n(total-short),
                          shortage=_n(short), cumulative_shortage=_n(cumulative), pack=_n(pack),
                          rounded=_n((short/pack).to_integral_value(rounding=ROUND_CEILING)*pack)))
    for source in pool:
        source.update(sku, used=_n(Decimal(str(source["available"]))-source["left"]), left=_n(source["left"]),
                      late=source["date"] > daily[-1]["need_date"])
    return daily, allocations, pool, cumulative


def _supply(t, as_of):
    indexes = [_index(t[k], "po", "line") for k in ("demands", "stock", "deliveries", "priorities")]
    snapshots = _index(t["stock"], "warehouse", "item_code", "lot_id")
    deliveries = _index(t["deliveries"], "po", "line", "batch")
    notes, by_date, allocations, sources = [], [], [], []
    units, shortage, incomplete = set(), _ZERO, False
    for pos in sorted(set().union(*indexes)):
        demands, stock, arrivals, priorities = [idx[pos] for idx in indexes]
        evidence = [*demands, *stock, *arrivals, *priorities]
        check(len(evidence) <= 500, "SPLIT_SUPPLY_EVIDENCE")
        reason = _supply_check(demands, stock, arrivals, snapshots, deliveries, as_of)
        subject = ".".join(pos) if all(pos) else evidence[0]["id"]
        if reason:
            incomplete = True
            notes.append(_finding("R13", subject, "dated_supply", evidence, [reason], "", shortage=None))
            continue
        ranks = _rank(demands, priorities, as_of)
        daily, fronts, pool, missing = _allocate(demands, stock, arrivals, ranks)
        units.add(demands[0]["unit"])
        shortage += missing
        by_date.extend(daily)
        allocations.extend(fronts)
        sources.extend(pool)
        problems = [] if ranks else ["Thiếu thứ tự ưu tiên đã xác nhận. Chỉ có số thiếu theo ngày của nhóm."]
        notes.append(_finding("R13", subject, "dated_supply", evidence, problems,
                              "Đã phân nguồn theo ngày cần và lịch ưu tiên được cung cấp.",
                              **_pick(demands[0], _SKU), assigned=bool(ranks), shortage=_n(missing),
                              need_dates=[d["need_date"] for d in daily]))
    summary = dict(pools=len(notes), assigned_fronts=len(allocations),
                   unit=next(iter(units)) if len(units) == 1 and not incomplete else None,
                   shortage=_n(shortage) if len(units) == 1 and not incomplete else None)
    return notes, summary, dict(by_date=by_date, allocations=allocations, sources=sources)


def review(code, header, tables):
    t, repeated = _inputs(code, header, tables)
    rows, summary, data = (_warehouse if code == "R11" else _supply)(t, header["as_of"])
    check(rows, "SUPPLY_EMPTY")
    summary.update(pending=sum(r["outcome"] == "unknown" for r in rows), repeated=repeated)
    data.update(status="draft")
    return dict(rows=rows, summary=summary, data=data)
