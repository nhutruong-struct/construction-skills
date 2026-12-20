"""Synthetic instruction timelines and purchase-line evidence, without live records."""
from copy import deepcopy


def events():
    rules = [dict(id="TIME-01", contract_id="HD-15", source="QT-15#2", confirmed=True,
                  basis="calendar_days", calendar_id="CAL-07", calendar_revision="A")]
    calendar = [dict(id=f"D{d}", calendar_id="CAL-07", calendar_revision="A",
                     day=f"2026-07-0{d}", working=d <= 3, confirmed=True) for d in range(2, 6)]
    tables = dict(rules=rules, calendar=calendar, events=[], receipts=[], diary=[], notices=[], responses=[])
    for n in range(1, 4):
        key = f"EV-0{n}"
        common = dict(contract_id="HD-15", instruction=f"CT-0{n}", instruction_issue="A", confirmed=True)
        tables["events"].append(dict(id=key, **common, rule_id="TIME-01", page=n,
                                     issued_on="2026-07-01", recorded_on="2026-07-04"))
        ref = dict(common, event_id=key)
        tables["receipts"].append(dict(id=f"RC-{n}", **ref, channel="C01", proof=f"PT-{n}",
                                       received_on="2026-07-02" if n < 3 else "2026-07-03",
                                       recorded_on="2026-07-04"))
        tables["diary"].append(dict(id=f"LOG-{n}", **ref, work_id=f"W0{n}", schedule_revision="R03",
                                    day="2026-07-03", source=f"NK-{n}#1"))
        tables["notices"].append(dict(id=f"NT-{n}", **ref, notice_issue="A", page=1,
                                      sent_on="2026-07-03", source=f"TB-{n}"))
        tables["responses"].append(dict(id=f"RP-{n}", **ref, notice_id=f"NT-{n}", notice_issue="A",
                                        page=1, source=f"PH-{n}", responded_on="2026-07-05",
                                        recorded_on="2026-07-06"))
    return tables


def materials():
    tables = dict(orders=[], receipts=[], returns=[], invoices=[], adjustments=[], allocations=[], payments=[])
    for n, item, spec, unit, ordered, price, billed in (
            (1, "PIPE-A", "DN100", "m", 100, 380000, 90), (2, "VALVE-B", "DN80", "ea", 2, 500000, 2)):
        order = dict(order_id="PO-03", line_id=f"L0{n}", order_issue="A",
                     item=item, spec=spec, unit=unit, store="K1", confirmed=True)
        tables["orders"].append(dict(id=f"OL-{n}", **order, ordered_on="2026-07-08",
                                     quantity=ordered, unit_price_vnd=price, currency="VND"))
        ref = dict(invoice_id=f"INV-0{n}", invoice_line="01", invoice_revision="A")
        tables["invoices"].append(dict(id=f"IN-{n}", **order, **ref, issued_on="2026-07-15",
                                       quantity=billed, unit_price_vnd=price, amount_vnd=price*billed, currency="VND"))
        for i, qty, matched, day in ([(1, 60, 60, 12), (2, 40, 30, 14)] if n == 1 else [(3, 2, 2, 12)]):
            goods = dict(receipt_id=f"GR-0{i}", receipt_line="01", receipt_revision="A")
            tables["receipts"].append(dict(id=f"GR-0{i}", **order, **goods, delivery_id=f"D{i}",
                                           quantity=qty, received_on=f"2026-07-{day}"))
            tables["allocations"].append(dict(id=f"A{i}", allocation_id=f"AL-0{i}", **order, **goods, **ref,
                                              allocated_on="2026-07-16", quantity=matched))
        if n == 1:
            tables["payments"].append(dict(id="PAY-01", payment_id="PAY-01", payment_line="01",
                                           order_id=order["order_id"], line_id=order["line_id"],
                                           order_issue=order["order_issue"], **ref, confirmed=True, currency="VND",
                                           paid_on="2026-07-24", amount_vnd=20_000_000))
    return tables


def returned(*, adjusted=False):
    tables = materials()
    received = tables["receipts"][1]
    tables["returns"].append(dict(id="RT-01", return_id="RT-01", return_line="01",
                                  returned_on="2026-07-17", **{k: v for k, v in received.items()
                                  if k not in ("id", "received_on", "delivery_id")}))
    if adjusted:
        bill = tables["invoices"][0]
        tables["adjustments"].append(dict(bill, id="CR-01", adjustment_id="CR-01", adjustment_line="01",
                                          direction="credit", issued_on="2026-07-18", quantity=30,
                                          amount_vnd=11_400_000))
        tables["allocations"].pop(1)
        tables["allocations"][0].update(allocated_on="2026-07-19")
    return tables


def cases():
    full = events()
    missing = deepcopy(full)
    missing["receipts"].pop(0)
    revised = deepcopy(full)
    revised["receipts"][0].update(id="RC-1B", channel="C02", proof="PT-1B", recorded_on="2026-07-06")
    purchase = materials()
    unallocated = deepcopy(purchase)
    unallocated["allocations"] = unallocated["allocations"][-1:]
    supplied = deepcopy(purchase)
    supplied["allocations"][0].update(id="B1", allocation_id="AL-B1", allocated_on="2026-07-18")
    supplied["allocations"][1].update(id="B2", allocation_id="AL-B2", allocated_on="2026-07-18")
    return {
        "R15": dict(key="EV-01", fault="Chỉ thị CT-01 thiếu biên nhận, còn ngày phát hành và ngày ghi sổ.",
                     request="Trưởng hợp đồng và điều phối xác nhận chứng cứ nhận CT-01, lần A.",
                     change="Bổ sung PT-1B xác nhận nhận ngày 02/07 qua kênh C02. Ghi sổ ngày 06/07.",
                     base=(full, {"summary.dated": 3, "data.timeline.0.elapsed_days": 3}),
                     invalid=(missing, {"summary.dated": 2, "summary.held": 1, "data.timeline.0.elapsed_days": None}),
                     revised=(revised, {"summary.dated": 3, "data.timeline.0.elapsed_days": 3,
                                        "data.timeline.0.receipt_id": "RC-1B"})),
        "R16": dict(key="PO-03/L01", fault="Hóa đơn INV-01 gộp 90 m ống nhưng thiếu bảng phân bổ từng phiếu nhập.",
                     request="Mua hàng và thủ kho xác nhận lượng ghép GR-01, GR-02 cho kế toán tổng hợp.",
                     change="Bổ sung AL-B1 và AL-B2, phân bổ 60 m và 30 m, giữ riêng PAY-01.",
                     base=(purchase, {"data.lines.0.received": 100, "data.lines.0.invoice_vnd": 34_200_000,
                                      "data.lines.0.balance": 10, "data.receipts.1.remaining": 10}),
                     invalid=(unallocated, {"data.lines.0.balance": 10, "data.receipts.1.remaining": None,
                                            "data.lines.0.paid_vnd": 20_000_000, "summary.held": 1}),
                     revised=(supplied, {"data.lines.0.allocated": 90, "data.lines.0.paid_vnd": 20_000_000,
                                         "data.receipts.0.remaining": 0, "data.receipts.1.remaining": 10})),
    }
