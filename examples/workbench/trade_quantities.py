"""Independent handover examples at B4 and B5 across the 24 July shifts."""

from copy import deepcopy


S1_START = "2026-07-24T07:00:00+07:00"
S1_END = "2026-07-24T16:00:00+07:00"
S2_START = "2026-07-24T20:00:00+07:00"
S2_END = "2026-07-25T04:00:00+07:00"
S3_END = "2026-07-25T12:00:00+07:00"
DAY = "2026-07-24"


def _fuel():
    shifts = [dict(id=f"SHIFT-{key}", shift_id=key, start_at=start, end_at=end,
                   boundary="start_inclusive", record=f"LS-{key}")
              for key, start, end in (("S1", S1_START, S1_END), ("S2", S2_START, S2_END), ("S3", S2_END, S3_END))]
    logs = [dict(id=key, machine_id=machine, area=area, shift_id=shift, log_revision="R01",
                 meter_start_h=before, meter_end_h=after, record=key + "#2")
            for key, machine, area, shift, before, after in (
                ("LOG-03-S1", "MX03", "B5", "S1", 60, 67), ("LOG-06-S2", "MX06", "B4", "S2", 110, 115),
                ("LOG-06-S3", "MX06", "B4", "S3", 115, 118), ("LOG-08-S2", "MX08", "B5", "S2", 40, 44))]

    def ticket(key, log, stamp, volume, *, direction="issue"):
        return dict(id=key, ticket_no=key, line_no="01", ticket_revision="A", machine_log_id=log["id"],
                    **{k: log[k] for k in ("machine_id", "area", "shift_id", "log_revision")},
                    occurred_at=stamp, quantity=volume, unit="L", direction=direction,
                    record=key+"#2", recipient="Thủ kho nhiên liệu" if direction == "return" else "NV-NH-01",
                    confirmed=True)

    forty = ticket("P-40", logs[1], "2026-07-24T22:00:00+07:00", 40)
    tickets = [forty, dict(forty, id="P-40-import"),
               ticket("P-20", logs[3], "2026-07-25T01:00:00+07:00", 20),
               ticket("P-TRA", logs[1], "2026-07-25T03:30:00+07:00", 5, direction="return"),
               ticket("P-BOUND", logs[2], S2_END, 8),
               ticket("P-DAY", logs[0], "2026-07-24T10:30:00+07:00", 12)]
    base = dict(shifts=shifts, machine_logs=logs, fuel_tickets=tickets)
    invalid, revised = deepcopy(base), deepcopy(base)
    invalid["fuel_tickets"][2]["machine_log_id"] = "LOG-06-S2"
    revised["fuel_tickets"][2].update(ticket_revision="B", record="P-20B#2")
    good = {"summary.issued_l": 80, "summary.returned_l": 5, "summary.held_tickets": 0,
            "rows.0.copies": 2, "rows.0.counted_l": 40, "rows.1.outcome": "pass",
            "data.totals_by_machine_shift.1.issued_l": 40, "data.totals_by_machine_shift.2.issued_l": 8}
    return dict(key="P-20", fault="Phiếu P-20 ghi MX08 khu B5, lại dẫn nhật trình MX06 khu B4.",
                request="Xin điều phối cơ giới và thủ kho xác nhận nhật trình của phiếu P-20.",
                change="Phiếu P-20B và nhật trình MX08 S2 khớp. MX06 S2 vẫn cấp 40 L, 04:00 thuộc S3.",
                base=(base, good),
                invalid=(invalid, {**good, "summary.issued_l": 60, "summary.held_tickets": 1,
                                   "rows.1.outcome": "unknown", "rows.1.counted_l": None, "rows.3.shift_id": "S3"}),
                revised=(revised, {**good, "rows.1.record": "P-20B#2"}))


def _accessories():
    common = dict(item_code="PK-GONG", spec="Gông M16", shift_id="S1", lot_revision="R01")
    lots = [dict(common, id=key, lot_id=lot, area=area, start_at=S1_START, end_at=S1_END,
                 opening_ea=0, complete=True, record=f"NK-{lot}")
            for key, lot, area in (("PACK-01", "LOT50", "B4"), ("PACK-02", "LOT40", "B5"))]
    labels, moves, counts = [], [], []
    for index, (lot, ratio, boxes) in enumerate(zip(lots, (50, 40), (3, 1)), 1):
        bindings = {k: lot[k] for k in ("lot_id", "item_code", "spec", "lot_revision")}
        labels.append(dict(bindings, id=f"NHAN-{index}", effective_from="2026-07-20", effective_until=None,
                           pieces_per_box=ratio, from_unit="box", to_unit="ea", record=f"NHAN-{index}#2",
                           confirmed=True))
        local = dict(bindings, lot_ref=lot["id"], area=lot["area"], shift_id=lot["shift_id"])
        moves.append(dict(local, id=f"PX-{index}", occurred_at="2026-07-24T08:00:00+07:00",
                          ticket_no=f"PX-{index}", line_no="01", direction="receipt", condition="sealed",
                          quantity=boxes, unit="box", record=f"PX-{index}#2", recipient="Tổ cốp pha",
                          confirmed=True))
        counts.append(dict(local, id=f"KD-{index}", counted_at=S1_END, quantity=boxes*ratio, unit="ea",
                           record=f"KD-{index}#2", counted_by="Thủ kho", confirmed=True))
    base = dict(lots=lots, labels=labels, movements=moves, counts=counts)
    invalid, revised = deepcopy(base), deepcopy(base)
    invalid["counts"][0]["quantity"] = 148
    revised["counts"][0]["record"] = "KD-1B#2"
    good = {"summary.lots": 2, "summary.matched_lots": 2, "rows.0.book_ea": 150, "rows.0.counted_ea": 150,
            "rows.0.received_boxes": 3, "rows.0.outcome": "pass", "rows.1.book_ea": 40}
    return dict(key="LOT50", fault="Đếm 148 cái ở LOT50. Ba hộp nguyên có nhãn 50 cái/hộp, thiếu 2 cái.",
                request="Xin thủ kho kiểm đếm lại LOT50 và cung cấp phiếu đếm đã xác nhận.",
                change="Phiếu KD-1B kiểm lại 150 cái. Giữ LOT40 quy đổi 40 cái/hộp riêng.",
                base=(base, good),
                invalid=(invalid, {**good, "summary.matched_lots": 1, "summary.discrepancies": 1,
                                   "rows.0.counted_ea": 148, "rows.0.delta_ea": -2, "rows.0.outcome": "fail"}),
                revised=(revised, {**good, "rows.0.delta_ea": 0}))


def _masonry():
    keys = ("wall_id", "level", "axis", "area", "drawing_revision")
    walls = [dict(id="VT-18", wall_id="M18", level="L1", axis="4/A-B", area="B4",
                  drawing_revision="R03", room_a="P401", room_b="P402", record="MB-18#2", confirmed=True),
             dict(id="VT-19", wall_id="M19", level="L1", axis="5/A-B", area="B5",
                  drawing_revision="R03", room_a="P501", room_b="P502", record="MB-19#2", confirmed=True)]

    def row(key, wall, room, activity, face, gross, stage="new"):
        return dict(id=key, **{k: wall[k] for k in keys}, work_day=DAY, shift_id="S1",
                    room=room, activity=activity, face=face, stage=stage, unit="m2", gross_m2=gross,
                    openings_complete=True, rule_id=f"RULE-{activity}", ticket_no=key, line_no="01",
                    record=key + "#2", confirmed=True)

    work = [row("X18-A", walls[0], "P401", "build", None, 12),
            row("X18-B", walls[0], "P402", "build", None, 12),
            row("T18-A", walls[0], "P401", "plaster", "A", 12),
            row("T18-B", walls[0], "P402", "plaster", "B", 12),
            row("X19-A", walls[1], "P501", "build", None, 8),
            row("T19-A-SUA", walls[1], "P501", "plaster", "A", 2, "rework")]
    mapping = [dict(id="MAP-18", **{k: walls[0][k] for k in keys}, work_day=DAY, shift_id="S1", stage="new",
                    work_ids=["X18-A", "X18-B"], record="MX-M18#2", confirmed=True)]
    openings = [dict(id="OM18", **{k: walls[0][k] for k in keys}, opening_id="LO18", unit="m2",
                     quantity=2, applies_to=["build", "A", "B"], record="OC18#2", confirmed=True)]
    rules = [dict(id=f"RULE-{k}", activity=k, method="all", unit="m2", minimum_m2=None,
                  drawing_revision="R03", record="PHEP-TRU#2", confirmed=True) for k in ("build", "plaster")]
    base = dict(walls=walls, work=work, wall_links=mapping, openings=openings, rules=rules)
    invalid, revised = deepcopy(base), deepcopy(base)
    invalid["wall_links"].clear()
    revised["wall_links"][0]["record"] = "MX-M18B#2"
    good = {"summary.build_m2": 18, "summary.plaster_m2": 20, "summary.rework_plaster_m2": 2,
            "summary.held_build": 0, "rows.0.net_m2": 10, "rows.0.outcome": "pass",
            "rows.1.net_m2": 10, "rows.2.net_m2": 10, "rows.3.net_m2": 8}
    return dict(key="M18", fault="P401 và P402 đều ghi xây M18 nhưng chưa có bảng xác nhận cùng đoạn.",
                request="Xin kỹ sư thi công và QS xác nhận liên kết hai phiếu về cùng đoạn M18.",
                change="Bảng MX-M18B xác nhận một đoạn xây 10 m². Hai mặt trát vẫn tính riêng 20 m².",
                base=(base, good),
                invalid=(invalid, {**good, "summary.build_m2": 8, "summary.held_build": 1,
                                   "rows.0.net_m2": None, "rows.0.outcome": "unknown"}),
                revised=(revised, good))


def cases():
    return {"R05": _fuel(), "R06": _accessories(), "R07": _masonry()}
