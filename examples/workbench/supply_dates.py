"""Fictional delivery, warehouse and demand records. Dates are local calendar days."""
from copy import deepcopy


def _day(day):
    return f"2026-07-{day:02}"


def _material(po, line, item, spec, unit, warehouse="K1"):
    return dict(po=po, line=line, item_code=item, spec=spec, unit=unit, warehouse=warehouse)


def _order(material, quantity, weigh=False):
    return dict(material, id=material["po"] + "-" + material["line"], ref=material["po"] + "/" + material["line"],
                date=_day(1), quantity=quantity, require_weighing=weigh, kg_per_unit=50 if weigh else None,
                confirmed=True)


def _delivery(t, material, day, lot, qty, batch, seq, *, received=None, held=0, replaces=None, weigh=False):
    gate = f"G-{seq:02}"
    info = dict(material, lot_id=lot, batch=batch, gate=gate, date=_day(day), confirmed=True)
    t["deliveries"].append(dict(info, id=batch, ref=gate, quantity=qty, compensates=replaces,
                                authorization="BU-04" if replaces else None))
    receipt = f"GR-{seq:02}"
    actual = qty if received is None else received
    t["receipts"].append(dict(info, id=receipt, ref=receipt + "/01", receipt=receipt, receipt_line="01",
                              delivery_id=batch, quantity=actual, held=held, reserved=0, counted=actual))
    if weigh:
        key = "W-" + batch
        t["weighing"].append(dict(info, id=key, ref=key, delivery_id=batch, mass_unit="kg",
                                  gross_kg=3000 + 50 * qty, tare_kg=3000))


def _warehouse(material, quantity, weigh=False):
    return dict(orders=[_order(material, quantity, weigh)], deliveries=[], receipts=[], returns=[], weighing=[])


def invoice_deliveries():
    """Independent 60 + 40 m source for the accounting handoff, outside the R11 assignment."""
    product = _material("PO-03", "L01", "PIPE-A", "DN100", "m")
    t = _warehouse(product, 100)
    _delivery(t, product, 12, "LOT-P1", 60, "D1", 1)
    _delivery(t, product, 14, "LOT-P2", 40, "D2", 2)
    return t


def _store():
    product = _material("PO-02", "L02", "MAT-B", "PCB40", "bao")
    other = _material("PO-09", "L09", "MAT-C", "PCB30", "bao", "K2")
    base = _warehouse(product, 80, True)
    base["orders"].append(_order(other, 10))
    _delivery(base, product, 14, "LOT-B", 80, "D1", 1, held=6, weigh=True)
    _delivery(base, other, 14, "LOT-C", 10, "DX", 9)
    invalid = deepcopy(base)
    invalid["receipts"][0].update(quantity=76, counted=76)
    invalid["receipts"].append(dict(invalid["receipts"][0], id="GR-01-copy"))
    revised = deepcopy(invalid)
    revised["returns"].append(dict(product, id="RT1", ref="RT-01/01", stage="gate", batch="D1", delivery_id="D1",
                                   gate="G-01", date=_day(14), quantity=4, lot_id="LOT-B", confirmed=True,
                                   reason="Bốn bao trả tại cổng theo biên bản RT-01."))
    _delivery(revised, product, 18, "LOT-B", 4, "D2", 2, replaces="D1", weigh=True)
    return dict(
        key="D1", fault="Cổng ghi 80 bao. Hai bản nhập cùng phiếu GR-01 chỉ chứng minh nhập 76 bao.",
        request="Xin thủ kho và mua hàng đối chiếu 4 bao thiếu, phiếu cân và căn cứ giao bù cho D1.",
        change="RT-01 ghi 4 bao trả tại cổng. BU-04 nối đợt D2 giao bù 4 bao vào D1. Còn 6 bao bị giữ.",
        base=(base, {"data.batches.0.received": 80, "data.batches.0.available": 74, "summary.pending": 0}),
        invalid=(invalid, {"data.batches.0.gate_qty": 80, "data.batches.0.received": 76,
                           "data.batches.0.missing": 4, "summary.repeated": 1}),
        revised=(revised, {"data.batches.0.missing": 0, "data.batches.0.compensated": 4, "summary.pending": 0,
                           "data.orders.0.received": 80, "data.orders.0.available": 74}))


def _supply():
    pipe = _material("PO-01", "L01", "PIPE-A", "DN100", "m")
    other = _material("PO-09", "L09", "PIPE-X", "DN50", "m", "K2")
    base = dict(stock=[], deliveries=[], demands=[], priorities=[])
    for material, front, quantity, day, priority in ((pipe, "B4", 100, 15, 1), (pipe, "B5", 80, 20, 2),
                                                      (other, "C1", 10, 19, 1)):
        base["demands"].append(dict(material, id=front, ref="YC-" + front, front=front, quantity=quantity,
                                    need_date=_day(day), pack=12 if front != "C1" else 5))
        base["priorities"].append(dict(material, id="UT-" + front, ref="UT-01/" + front, front=front,
                                       demand_id=front, need_date=_day(day), rank=priority, confirmed=True, date=_day(9)))
    for material, lot, total, held, reserved in ((pipe, "LOT-A", 85, 5, 20), (other, "LOT-X", 10, 0, 0)):
        base["stock"].append(dict(material, id=lot, ref="KK-" + lot, lot_id=lot, date=_day(10), confirmed=True,
                                  quantity=total, held=held, reserved=reserved, available=total-held-reserved))
    for batch, day, amount in (("D1", 14, 50), ("D2", 21, 30)):
        base["deliveries"].append(dict(pipe, id=batch, ref="GH-" + batch, batch=batch, lot_id="LOT-" + batch,
                                       date=_day(day), quantity=amount, held=0, reserved=0, confirmed=True))
    invalid = deepcopy(base)
    invalid["priorities"] = invalid["priorities"][2:]
    revised = deepcopy(base)
    revised["deliveries"][1].update(date=_day(18), ref="GH-D2-B")
    return dict(
        key="PO-01.L01", fault="Chưa có lịch ưu tiên xác nhận cho B4 và B5. Thiếu chung 70 m nhưng chưa chia cho từng mũi.",
        request="Xin kế hoạch và mua hàng xác nhận thứ tự, ngày cần ở hai mũi và ngày về của đợt D2.",
        change="Đối chiếu UT-01 và lịch GH-D2-B. Đợt 30 m về 18/07 nên B5 còn thiếu 40 m.",
        base=(base, {"summary.shortage": 70, "data.allocations.0.shortage": 0,
                     "data.allocations.1.shortage": 70, "data.by_date.1.rounded": 72}),
        invalid=(invalid, {"summary.shortage": 70, "summary.pending": 1, "data.by_date.1.assigned": False}),
        revised=(revised, {"summary.shortage": 40, "summary.pending": 0,
                           "data.allocations.1.shortage": 40, "data.by_date.1.rounded": 48}))


def cases():
    return {"R11": _store(), "R13": _supply()}
