"""Document-only contract chronology and purchase matching. No entitlements, posting or payments."""
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from math import isfinite

from servers.storage import check, encode, valid_id


_EVENT = ("contract_id", "instruction", "instruction_issue")
_ORDER = ("order_id", "line_id")
_ITEM = (*_ORDER, "order_issue", "item", "spec", "unit", "store")
_INVOICE = ("invoice_id", "invoice_line")
_RECEIPT = ("receipt_id", "receipt_line")
_IDENTITY = {
    "orders": _ORDER, "receipts": _RECEIPT, "invoices": _INVOICE,
    "returns": ("return_id", "return_line"), "adjustments": ("adjustment_id", "adjustment_line"),
    "allocations": ("allocation_id",), "payments": ("payment_id", "payment_line"),
}
_TABLES = {"R15": {"events", "rules", "calendar", "receipts", "diary", "notices", "responses"},
           "R16": set(_IDENTITY)}
_MAX = 10**15


def _text(v):
    return type(v) is str and 0 < len(v) <= 120 and v.strip() == v and v.isprintable()


def _key(r, fields):
    return tuple(r.get(k) for k in fields)


def _present(r, *fields):
    return all(_text(r.get(k)) for k in fields)


def _day(value):
    if _text(value) and len(value) == 10:
        try:
            d = date.fromisoformat(value)
            if d.isoformat() == value:
                return d
        except ValueError:
            pass


def _positive(n):
    return type(n) is int and 0 < n <= _MAX


def _quantity(row):
    n = row.get("quantity")
    check(type(n) in (float, int) and 0 < n <= 10**10 and Decimal(str(n)).as_tuple().exponent >= -6,
          "INVOICE_QUANTITY")
    amount = Decimal(str(n))
    unit = row.get("unit")
    check(not _text(unit) or unit.casefold() != "ea" or amount == amount.to_integral_value(), "INVOICE_QUANTITY")
    return amount


def _number(n):
    if n is None:
        return None
    return int(n) if n == int(n) else float(n)


def _finding(key, rule, state, detail, links, recipient, **fields):
    check(0 < len(links) <= 500, "EVIDENCE_SPLIT_LINE")
    return dict(subject=key, rule=rule, outcome=state, detail=detail,
                links=links, recipient=recipient, **fields)


def _one(group):
    return group[0] if len(group) == 1 else {}


def _events(tables, cutoff):
    target = "Trưởng hợp đồng, điều phối dự án và kỹ sư tiến độ"
    rules = {r["id"]: r for r in tables["rules"]}
    links_by_event = defaultdict(lambda: defaultdict(list))
    for name in ("receipts", "diary", "notices", "responses"):
        for row in tables[name]:
            check(_text(row.get("event_id")), "EVENT_REFERENCE")
            links_by_event[row["event_id"]][name].append(row)
    occurrences = Counter(_key(r, _EVENT) for r in tables["events"])
    proofs = Counter(r.get("proof") for r in tables["receipts"])
    rows, timeline = [], []
    for event in sorted(tables["events"], key=lambda r: r["id"]):
        key = event["id"]
        sources = links_by_event.pop(key, defaultdict(list))
        links = [["events", key], *[[k, r["id"]] for k, vv in sources.items() for r in vv]]
        rule = rules.get(event.get("rule_id"), {})
        if rule:
            links.append(["rules", rule["id"]])
        receipt, diary, notice, answer = (_one(sources[k]) for k in ("receipts", "diary", "notices", "responses"))
        issued, recorded = _day(event.get("issued_on")), _day(event.get("recorded_on"))
        received, logged = _day(receipt.get("received_on")), _day(receipt.get("recorded_on"))
        sent, entry = _day(notice.get("sent_on")), _day(diary.get("day"))
        responded, registered = _day(answer.get("responded_on")), _day(answer.get("recorded_on"))
        linked = (_present(event, *_EVENT) and occurrences[_key(event, _EVENT)] == 1
                  and event.get("confirmed") is True and _positive(event.get("page"))
                  and issued and recorded and issued <= recorded <= cutoff)

        def related(record):
            return (linked and record.get("confirmed") is True
                    and _key(record, _EVENT) == _key(event, _EVENT))

        receipt_ok = (related(receipt) and _present(receipt, "proof", "channel") and proofs[receipt["proof"]] == 1
                      and received and logged and issued <= received <= logged <= cutoff)
        reply_ok = (related(answer) and related(notice)
                    and _present(notice, "source", "notice_issue") and _present(answer, "source")
                    and _positive(notice.get("page")) and _positive(answer.get("page"))
                    and answer.get("notice_id") == notice["id"] and answer.get("notice_issue") == notice["notice_issue"]
                    and sent and responded and registered and issued <= sent <= responded <= registered <= cutoff)
        basis = rule.get("basis")
        elapsed = None
        if (receipt_ok and reply_ok and received <= sent and related(diary)
                and _present(diary, "work_id", "schedule_revision", "source") and entry and issued <= entry <= cutoff
                and _present(rule, "calendar_id", "calendar_revision", "source") and rule.get("confirmed") is True
                and rule.get("contract_id") == event["contract_id"] and basis in ("calendar_days", "working_days")):
            days = []
            for row in tables["calendar"]:
                if _key(row, ("calendar_id", "calendar_revision")) != _key(rule, ("calendar_id", "calendar_revision")):
                    continue
                day = _day(row.get("day"))
                if day and received <= day <= responded:
                    days.append((day, row))
                    links.append(["calendar", row["id"]])
            if (len(days) == (responded-received).days + 1 == len({d for d, _ in days})
                    and all(type(r.get("working")) is bool and r.get("confirmed") is True for _, r in days)):
                elapsed = ((responded-received).days if basis == "calendar_days"
                           else sum(d > received and r["working"] for d, r in days))
        item = dict(event_id=key, instruction=event.get("instruction"), instruction_issue=event.get("instruction_issue"),
                    page=event.get("page"), issued_on=issued.isoformat() if linked else None,
                    recorded_on=recorded.isoformat() if linked else None,
                    receipt_id=receipt.get("id") if receipt_ok else None,
                    received_on=received.isoformat() if receipt_ok else None,
                    receipt_recorded_on=logged.isoformat() if receipt_ok else None,
                    notice_on=sent.isoformat() if reply_ok else None, responded_on=responded.isoformat() if reply_ok else None,
                    response_recorded_on=registered.isoformat() if reply_ok else None, work_id=diary.get("work_id"),
                    schedule_revision=diary.get("schedule_revision"), basis=basis, elapsed_days=elapsed)
        timeline.append(item)
        detail = ("Chưa có biên nhận duy nhất khớp chỉ thị, lần sửa và ngày nhận." if not receipt_ok else
                  "Cần đối chiếu thông báo, phản hồi, nhật ký và lịch được xác nhận." if elapsed is None else
                  f"Từ ngày nhận đến ngày phản hồi có {elapsed} ngày theo quy ước trong hồ sơ.")
        rows.append(_finding(key, "event_trace", "pass" if elapsed is not None else "unknown",
                             detail, links, target, **item))
    for key, sources in links_by_event.items():
        rows.append(_finding(key, "event_orphan", "unknown", "Không tìm được chỉ thị của sự kiện.",
                            [[k, r["id"]] for k, vv in sources.items() for r in vv], target))
    dated = sum(r["elapsed_days"] is not None for r in timeline)
    return dict(rows=rows, summary=dict(events=len(timeline), dated=dated, held=len(timeline)-dated,
                                       orphans=len(links_by_event)), data=dict(timeline=timeline))


def _index(tables):
    grouped = defaultdict(lambda: defaultdict(list))
    conflicts, copies = defaultdict(set), []
    for name, rows in tables.items():
        documents = defaultdict(list)
        for r in rows:
            check(_present(r, *_ORDER, *_IDENTITY[name]) and "/" not in "".join(_key(r, _ORDER)),
                  "INVOICE_KEY")
            documents[_key(r, _IDENTITY[name])].append(r)
        for group in documents.values():
            versions = {encode({k: v for k, v in r.items() if k != "id"}) for r in group}
            if len(versions) > 1:
                for r in group:
                    conflicts[_key(r, _ORDER)].add(name)
            elif len(group) > 1:
                copies.append([[name, r["id"]] for r in group])
            for r in group:
                grouped[_key(r, _ORDER)][name].append(r)
    return grouped, conflicts, copies


def _date(row, field, minimum, cutoff):
    value = _day(row.get(field))
    check(value and minimum <= value <= cutoff, "INVOICE_DATE")
    return value


def _line(row, order):
    check(_key(row, _ITEM) == _key(order, _ITEM) and row.get("confirmed") is True, "INVOICE_ITEM")
    return _quantity(row)


def _goods(group, order, placed, cutoff):
    records, gross, returned = {}, Decimal(), Decimal()
    for r in group["receipts"]:
        qty = _line(r, order)
        check(_present(r, "receipt_revision", "delivery_id"), "INVOICE_RECEIPT")
        when = _date(r, "received_on", placed, cutoff)
        records[_key(r, _RECEIPT)] = dict(row=r, net=qty, returned=Decimal(), latest=when, day=when)
        gross += qty
    for r in group["returns"]:
        qty = _line(r, order)
        record = records.get(_key(r, _RECEIPT))
        check(record and r.get("receipt_revision") == record["row"]["receipt_revision"]
              and qty <= record["net"], "INVOICE_RETURN")
        when = _date(r, "returned_on", record["day"], cutoff)
        record["latest"] = max(record["latest"], when)
        record["net"] -= qty
        record["returned"] += qty
        returned += qty
    check(records and gross-returned <= _quantity(order), "INVOICE_RECEIPT_TOTAL")
    return records, gross, returned


def _amount(row, order, qty):
    value = row.get("amount_vnd")
    check(row.get("currency") == "VND" and _positive(value)
          and _positive(row.get("unit_price_vnd")) and row["unit_price_vnd"] == order["unit_price_vnd"]
          and value == qty*order["unit_price_vnd"], "INVOICE_AMOUNT")
    return value


def _bills(group, order, placed, cutoff):
    records, original, adjustments = {}, 0, 0
    for r in group["invoices"]:
        qty = _line(r, order)
        check(_text(r.get("invoice_revision")), "INVOICE_REVISION")
        when = _date(r, "issued_on", placed, cutoff)
        amount = None
        try:
            amount = _amount(r, order, qty)
        except ValueError:
            original = None
        if original is not None:
            original += amount
        records[_key(r, _INVOICE)] = dict(row=r, net=qty, latest=when, day=when, amount=amount)
    for r in group["adjustments"]:
        qty = _line(r, order)
        record = records.get(_key(r, _INVOICE))
        check(record and r.get("invoice_revision") == record["row"]["invoice_revision"]
              and r.get("direction") in ("credit", "debit"), "INVOICE_ADJUSTMENT")
        when = _date(r, "issued_on", record["day"], cutoff)
        sign = -1 if r["direction"] == "credit" else 1
        try:
            amount = sign*_amount(r, order, qty)
        except ValueError:
            adjustments = None
            record["amount"] = None
        else:
            if adjustments is not None:
                adjustments += amount
            if record["amount"] is not None:
                record["amount"] += amount
        record["net"] += sign*qty
        record["latest"] = max(record["latest"], when)
    check(records and all(r["net"] >= 0 for r in records.values()), "INVOICE_TOTAL")
    if original is not None and original > _MAX:
        original = None
    if adjustments is not None and abs(adjustments) > _MAX:
        adjustments = None
    return records, original, adjustments


def _allocate(allocations, order, goods, invoices, cutoff):
    by_receipt, by_invoice, seen = defaultdict(Decimal), defaultdict(Decimal), set()
    for r in allocations:
        quantity = _line(r, order)
        gr, inv = _key(r, _RECEIPT), _key(r, _INVOICE)
        check(gr in goods and inv in invoices and (gr, inv) not in seen, "INVOICE_ALLOCATION_KEY")
        seen.add((gr, inv))
        check(r.get("receipt_revision") == goods[gr]["row"]["receipt_revision"]
              and r.get("invoice_revision") == invoices[inv]["row"]["invoice_revision"], "INVOICE_ALLOCATION_REVISION")
        _date(r, "allocated_on", max(goods[gr]["latest"], invoices[inv]["latest"]), cutoff)
        by_receipt[gr] += quantity
        by_invoice[inv] += quantity
        check(by_receipt[gr] <= goods[gr]["net"] and by_invoice[inv] <= invoices[inv]["net"],
              "INVOICE_ALLOCATION_LIMIT")
    check(all(by_invoice[k] == r["net"] for k, r in invoices.items()), "INVOICE_INCOMPLETE")
    return by_receipt


def _payments(group, order, placed, cutoff):
    """A payment needs its own dated evidence, never inferred from invoice or receipt totals."""
    paid_by_invoice = Counter()
    for r in group["payments"]:
        check(r.get("currency") == "VND" and r.get("confirmed") is True and _positive(r.get("amount_vnd"))
              and r.get("order_issue") == order["order_issue"] and _present(r, *_INVOICE, "invoice_revision"),
              "INVOICE_PAYMENT")
        matching = [bill for bill in group["invoices"] if _key(bill, _INVOICE) == _key(r, _INVOICE)
                    and bill.get("invoice_revision") == r["invoice_revision"]]
        check(len(matching) == 1, "INVOICE_PAYMENT_TARGET")
        issued = _date(matching[0], "issued_on", placed, cutoff)
        _date(r, "paid_on", issued, cutoff)
        paid_by_invoice[_key(r, _INVOICE)] += r["amount_vnd"]
    paid = sum(paid_by_invoice.values())
    check(paid <= _MAX, "INVOICE_PAYMENT_LIMIT")
    return paid if group["payments"] else None, paid_by_invoice


def _payment_overages(paid_by_invoice, bills):
    rows = []
    for key, paid in sorted(paid_by_invoice.items()):
        bill = bills.get(key, {})
        amount = bill.get("amount")
        if amount is not None and 0 <= amount <= _MAX and paid > amount:
            rows.append(dict(invoice_id=key[0], invoice_line=key[1], invoice_revision=bill["row"]["invoice_revision"],
                             invoice_vnd=amount, paid_vnd=paid, excess_vnd=paid-amount))
    return rows


def _main_line(group, conflicts, cutoff):
    order = _one(group["orders"])
    if ("orders" in conflicts or not _present(order, *_ITEM)
            or order.get("confirmed") is not True or order.get("currency") != "VND"
            or not _positive(order.get("unit_price_vnd"))):
        return {}, [], [], ["INVOICE_ORDER"]
    try:
        placed = _date(order, "ordered_on", date.min, cutoff)
        _quantity(order)
    except ValueError as err:
        return {}, [], [], [str(err)]

    # A failed physical reconciliation must not manufacture a cash change.
    issues = []
    line = {k: order[k] for k in (*_ITEM, "unit_price_vnd")}
    goods, bills, allocation = {}, {}, None
    try:
        check(not conflicts.intersection({"receipts", "returns"}), "INVOICE_GOODS_CONFLICT")
        goods, gross, returned = _goods(group, order, placed, cutoff)
        line.update(received=_number(gross), returned=_number(returned), net_received=_number(gross-returned))
    except ValueError as err:
        issues.append(str(err))
    try:
        check(not conflicts.intersection({"invoices", "adjustments"}), "INVOICE_BILL_CONFLICT")
        bills, original, adjustments = _bills(group, order, placed, cutoff)
        billed = sum(r["net"] for r in bills.values())
        line.update(invoiced=_number(billed), gross_invoice_vnd=original, adjustment_vnd=adjustments)
        if original is None or adjustments is None or original + adjustments > _MAX:
            issues.append("INVOICE_AMOUNT")
        else:
            line["invoice_vnd"] = original+adjustments
    except ValueError as err:
        issues.append(str(err))
    if goods and bills:
        line["balance"] = _number(gross-returned-billed)
        try:
            check("allocations" not in conflicts, "INVOICE_ALLOCATION_CONFLICT")
            allocation = _allocate(group["allocations"], order, goods, bills, cutoff)
            line["allocated"] = _number(sum(allocation.values()))
        except ValueError as err:
            issues.append(str(err))
    try:
        check("payments" not in conflicts, "INVOICE_CASH_CONFLICT")
        line["paid_vnd"], paid_by_invoice = _payments(group, order, placed, cutoff)
        line["payment_overages"] = _payment_overages(paid_by_invoice, bills)
        if line["payment_overages"]:
            issues.append("PAYMENT_OVER_INVOICE")
    except ValueError as err:
        issues.append(str(err))
    receipts = []
    for key, info in sorted(goods.items()):
        r = info["row"]
        receipts.append(dict({k: r[k] for k in (*_ITEM, *_RECEIPT, "delivery_id", "received_on")},
                             received=r["quantity"], returned=_number(info["returned"]),
                             net_received=_number(info["net"]),
                             allocated=_number(allocation[key]) if allocation is not None else None,
                             remaining=_number(info["net"]-allocation[key]) if allocation is not None else None))
    return line, receipts, group["payments"] if line.get("paid_vnd") is not None else [], issues


def _materials(tables, cutoff):
    groups, conflicts, copies = _index(tables)
    rows, lines, receipts, payments = [], [], [], []
    for key, records in sorted(groups.items()):
        links = [[name, row["id"]] for name, values in records.items() for row in values]
        group = {name: list({encode({k: v for k, v in r.items() if k != "id"}): r
                            for r in records[name]}.values()) for name in _IDENTITY}
        line, items, cash, issues = _main_line(group, conflicts[key], cutoff)
        line.update(order_id=key[0], line_id=key[1], issues=issues)
        for field in ("received", "returned", "net_received", "invoiced", "balance", "allocated",
                      "gross_invoice_vnd", "adjustment_vnd", "invoice_vnd", "paid_vnd"):
            line.setdefault(field, None)
        line.setdefault("payment_overages", [])
        lines.append(line)
        receipts.extend(items)
        payments.extend(dict(p) for p in cash)
        if not issues:
            outcome, detail = "pass", "Đã ghép theo dòng đơn mua, phiếu nhập và hóa đơn. Tiền chi chỉ theo phiếu riêng."
        elif line["balance"] is not None and line["balance"] < 0:
            outcome, detail = "fail", "Lượng hóa đơn vượt lượng nhập sau trả hàng. Cần kiểm chứng từ điều chỉnh."
        elif line["balance"] is not None and line["allocated"] is None:
            outcome, detail = "unknown", "Thiếu hoặc sai bảng phân bổ. Chỉ giữ chênh tổng, chưa quy cho phiếu nào."
        elif "INVOICE_AMOUNT" in issues:
            outcome, detail = "unknown", "Giữ số lượng đã ghép, đối chiếu lại giá, tiền và chứng từ điều chỉnh."
        elif "PAYMENT_OVER_INVOICE" in issues:
            outcome, detail = "warning", "Tiền trên phiếu chi vượt tiền của dòng hóa đơn sau điều chỉnh. Đề nghị xác minh."
        elif line["allocated"] is not None:
            outcome, detail = "unknown", "Giữ kết quả phân bổ, kiểm riêng chứng từ chi và mã hóa đơn liên quan."
        else:
            outcome, detail = "unknown", "Kiểm nguồn, đơn vị, lần sửa, số lượng, đơn giá và chứng từ trùng."
        rows.append(_finding("/".join(key), "purchase_match", outcome, detail, links,
                             "Mua hàng, thủ kho và kế toán tổng hợp", **line))
    matched = sum(r["outcome"] == "pass" for r in rows)
    return dict(rows=rows, summary=dict(lines=len(lines), matched=matched, held=len(lines)-matched,
                                       duplicates=sum(len(g)-1 for g in copies), payment_records=len(payments)),
                data=dict(lines=lines, receipts=receipts, payments=payments, duplicates=copies))


def review(code, header, tables):
    check(code in _TABLES and isinstance(header, dict) and isinstance(tables, dict)
          and tables.keys() == _TABLES[code], "EVIDENCE_TABLES")
    cutoff = _day(header.get("as_of"))
    check(cutoff, "EVIDENCE_CUTOFF")
    for records in tables.values():
        check(isinstance(records, list) and len(records) <= 1500, "EVIDENCE_TABLE_SIZE")
        ids = set()
        for row in records:
            check(isinstance(row, dict) and all(
                v is None or type(v) in (str, bool, int) or type(v) is float and isfinite(v) for v in row.values()),
                "EVIDENCE_FIELDS")
            valid_id(row.get("id"))
            check(all(k not in row or row[k] == header.get(k) for k in ("project", "scope")), "EVIDENCE_SCOPE")
            check(row["id"] not in ids, "EVIDENCE_DUPLICATE_ID")
            ids.add(row["id"])
    result = (_events if code == "R15" else _materials)(tables, cutoff)
    check(result["rows"], "EVIDENCE_NO_WORK")
    return result
