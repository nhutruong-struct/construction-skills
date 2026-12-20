"""Three independent shift handoffs. Times and identifiers are synthetic."""
from copy import deepcopy


def at(clock):
    day = 25 if int(clock[:2]) < 7 else 24
    return f"2026-07-{day}T{clock}:00+07:00"


def shifts():
    return [dict(id=code, scope="B", zones="B4 B5", start=at(start), end=at(end))
            for code, start, end in (("S1", "07:00", "16:00"), ("S2", "20:00", "04:00"))]


def _test(place, clock):
    return dict(id="TEST-"+place["id"], placement_id=place["id"], placement_issue=place["issue"],
                serial=place["serial"], equipment=place["equipment"], room=place["room"], zone=place["zone"],
                tested_at=at(clock), received_at=at(clock), shift=place["shift"], confirmed=True)


def _equipment():
    stock, placements, tests = [], [], []
    for i, zone in ((1, "B4"), (2, "B5")):
        common = dict(serial=f"SN0{i}", equipment=f"EQ-0{i}", label_ref=f"PHOTO-{i}", verified=True)
        stock.append(dict(id=f"OUT-{i}", issue="A", issued_at=at("07:15"), shift="S1", zone=zone,
                          quantity=1, unit="ea", **common))
        placements.append(dict(id=f"P{i}1", issue="A", stock_id=f"OUT-{i}", stock_issue="A", zone=zone,
                               room=f"R4{i}", installed_at=at("09:00"), shift="S1", **common))
        tests.append(_test(placements[-1], "11:00"))
    base = dict(shifts=shifts(), stock=stock, placements=placements, transfers=[], tests=tests)
    invalid = deepcopy(base)
    invalid["placements"].append(dict(placements[0], id="P12", issue="B", zone="B5", room="R51",
                                      shift="S2", installed_at=at("00:15")))
    revised = deepcopy(invalid)
    revised["transfers"].append(dict(id="MOVE-01", serial="SN01", equipment="EQ-01",
                                     origin="P11", origin_issue="A", destination="P12", destination_issue="B",
                                     from_room="R41", to_room="R51", zone="B4", to_zone="B5", shift="S2",
                                     removed_at=at("23:30"), delivered_at=at("00:05"), confirmed=True))
    revised["tests"].append(_test(revised["placements"][-1], "01:00"))
    return dict(key="SN01", fault="R41 và R51 cùng ghi SN01 nhưng chưa có phiếu chuyển.",
                request="Kỹ sư cơ điện và QA/QC kiểm phiếu tháo, giao nhận và phiếu thử tại R51.",
                change="Đối chiếu MOVE-01 qua nửa đêm và TEST-P12 riêng cho vị trí R51.",
                base=(base, {"summary.current_positions": 2, "rows.0.current_room": "R41",
                             "summary.tested_current": 2}),
                invalid=(invalid, {"summary.pending_positions": 2, "summary.held_serials": 1,
                                   "summary.current_positions": 1, "rows.0.current_room": None}),
                revised=(revised, {"summary.current_positions": 2, "summary.pending_positions": 0,
                                   "summary.tested_current": 2, "rows.0.current_room": "R51"}))


def _steel():
    base = dict(shifts=shifts(), bbs=[], cards=[], receipts=[])
    for i, member, qty, zone in ((11, "D5", 7, "B4"), (12, "D6", 8, "B5")):
        spec = dict(member=member, mark="R12", revision="K04", grade="G1",
                    diameter=12, length=6000, unit="mm")
        base["bbs"].append(dict(id=f"BBS-{i}", source="BBS-07", verified=True, **spec))
        base["cards"].append(dict(id=f"C{i}", bundle=f"BO-{i}", card_issue="A", bbs_id=f"BBS-{i}",
                                  bbs_source="BBS-07",
                                  issued_at=at("14:00"), shift="S1", zone=zone, pieces=qty,
                                  count_unit="bar", confirmed=True, **spec))
        base["receipts"].append(dict(id=f"REC-{i}", bundle=f"BO-{i}", card_id=f"C{i}", card_issue="A",
                                     received_at=at("20:15"), shift="S2", zone=zone, pieces=qty,
                                     count_unit="bar", confirmed=True))
    invalid = deepcopy(base)
    invalid["cards"][1].update(length=5800)
    revised = deepcopy(invalid)
    revised["cards"].append(dict(base["cards"][1], id="C12B", replaces="C12", card_issue="B",
                                 issued_at=at("23:55"), shift="S2"))
    revised["receipts"].append(dict(base["receipts"][1], id="REC-12B", replaces="REC-12", card_id="C12B",
                                    card_issue="B", received_at=at("00:30")))
    return dict(key="BO-12", fault="Thẻ C12 ghi 5.800 mm thay vì 6.000 mm mỗi thanh R12 của D6.",
                request="Đội trưởng thép và kỹ sư kết cấu đối chiếu lại thẻ C12 với BBS-12 và phiếu nhận.",
                change="Thẻ C12B thay C12, đối chiếu lại phiếu nhận REC-12B sau nửa đêm.",
                base=(base, {"summary.matched": 2, "summary.counted_bars": 15, "rows.1.delta_mm": 0}),
                invalid=(invalid, {"summary.matched": 1, "summary.differences": 1,
                                   "rows.1.delta_mm": -200, "summary.counted_bars": 15}),
                revised=(revised, {"summary.matched": 2, "summary.counted_bars": 15,
                                   "rows.1.card_id": "C12B", "rows.1.delta_mm": 0}))


def _welding():
    base = dict(shifts=shifts(), passes=[], reports=[], issues=[], returns=[], allocations=[])
    common = dict(crew="T1", welder="P2", material="VL-1", zone="B4")
    for n, shift, start, end in ((1, "S1", "07:20", "15:40"), (2, "S2", "20:10", "03:45"),
                                 (3, "S2", "21:00", "03:30")):
        base["issues"].append(dict(id=f"I{n}", issue="A", lot=f"L{n}", issued_at=at(start), shift=shift,
                                   confirmed=True, **common))
        base["returns"].append(dict(id=f"RET{n}", issue_id=f"I{n}", issue_revision="A", lot=f"L{n}",
                                    returned_at=at(end), shift=shift, confirmed=True, **common))
    for weld, repair, shift, time, log, issue in (
            ("W18", 0, "S1", "08:00", "09:00", 1), ("W18", 1, "S1", "13:00", "14:30", 1),
            ("W18", 2, "S2", "00:30", "02:00", 2), ("W19", 0, "S2", "22:00", "23:15", 2),
            ("W21", 0, "S2", "23:35", "01:15", 3)):
        key = f"{weld}-{repair}"
        base["passes"].append(dict(id=key, weld=weld, repair=repair, revision="A", shift=shift,
                                   performed_at=at(time), **common))
        base["reports"].append(dict(id="NDT-"+key, pass_id=key, pass_revision="A", weld=weld,
                                    repair=repair, inspected_at=at(log), received_at=at(log),
                                    confirmed=True, **common))
        if shift == "S2":
            base["allocations"].append(dict(id="ALLOC-"+key, pass_id=key, pass_revision="A", weld=weld,
                                            repair=repair, issue_id=f"I{issue}", issue_revision="A",
                                            lot=f"L{issue}", confirmed=True))
    invalid = deepcopy(base)
    invalid["allocations"].pop(0)
    revised = deepcopy(invalid)
    revised["allocations"].append(dict(base["allocations"][0], id="FIX-W18-2", issue_id="I3", lot="L3"))
    return dict(key="W18", fault="W18 lượt sửa 2 nằm trong khoảng cấp hai lô L2 và L3, thiếu dòng chỉ đích danh.",
                request="Kỹ sư hàn và QA/QC xác minh phiếu cấp, hoàn và chỉ định lô cho lượt W18-2.",
                change="Bổ sung FIX-W18-2 dẫn đến I3, giữ lô của hai lượt trước.",
                base=(base, {"summary.traced": 3, "summary.traced_passes": 5, "rows.0.last_lot": "L2"}),
                invalid=(invalid, {"summary.traced": 2, "summary.held_welds": 1,
                                   "summary.traced_passes": 4, "rows.0.last_lot": None}),
                revised=(revised, {"summary.traced": 3, "summary.traced_passes": 5, "rows.0.last_lot": "L3"}))


def cases():
    return {"R08": _equipment(), "R09": _steel(), "R10": _welding()}
