"""Fictitious supplement requests, maintenance records and handover references."""
from copy import deepcopy


def permit():
    scope = dict(dossier_id="HS-01", site="KHU-1", block="B", indicator="GFA", unit="m2",
                 method="GFA-01", basis_id="DM-01", basis_revision="A")
    basis = dict(id="DM-01", site="KHU-1", block="B", dossier_id="HS-01", revision="A",
                 source="DM-MAU", checked_by="Pháp chế mẫu", verified_on="2026-07-01",
                 valid_from="2026-07-01", valid_until="2026-07-31", confirmed=True)
    t = dict(basis=[basis], requests=[], sheets=[], responses=[], receipts=[])
    for n, revision, version, day in ((1, "R03", "V01", 2), (2, "R04", "V02", 12)):
        request = f"YC-0{n}"
        common = dict(scope, sheet="KT-01", sheet_revision=revision, round_no=n,
                      package_id="P01", package_revision="R2", file_version=version, confirmed=True)
        t["requests"].append(dict(id=request, requested_on=f"2026-07-{day:02}", area=4820,
                                  source=f"DON-{n}", **common))
        t["sheets"].append(dict(id=f"TO-{n}", request_id=request, area=4820,
                                issued_on=f"2026-07-{day+1:02}", source=f"KT-01-{revision}", **common))
        row = dict(common, request_id=request, response_id=f"PH-0{n}", channel="permit")
        t["responses"].append(dict(id=f"REP-{n}", sent_on=f"2026-07-{day+2:02}", source=f"PC-{n}", **row))
        t["receipts"].append(dict(id=f"ACK-{n}", receipt_id=f"BN-0{n}", received_on=f"2026-07-{day+3:02}",
                                  source=f"SO-NHAN-{n}", **row))
    return t


def _identity(asset):
    return {k: asset[k] for k in ("asset_id", "serial", "level", "system", "room")}


def complete(t, work_id, day, ref, hours=None):
    order = next(r for r in t["orders"] if r["id"] == work_id)
    asset = next(r for r in t["assets"] if r["asset_id"] == order["asset_id"])
    n = 1 + sum(r["work_id"] == work_id for r in t["events"])
    common = dict(work_id=work_id, work_revision=order["revision"], confirmed=True,
                  unit=order["unit"], **_identity(asset))
    key = f"{work_id}-{n}"
    t["events"].append(dict(id=key, seq=n, status="completed", changed_on=day, source="EV-"+ref, **common))
    t["evidence"].append(dict(id="E-"+key, event_id=key, ref=ref, done_on=day, checked_on=day,
                              done_hours=hours, checked_by="Trưởng kỹ thuật", **common))


def facility():
    period = dict(id="JUL", start="2026-07-01", end="2026-07-31", scope="B", confirmed=True, source="SC-07")
    t = dict(period=[period], assets=[], register=[], moves=[], orders=[], opening=[], events=[],
             evidence=[], readings=[])
    for i in (1, 2):
        record = dict(asset_id=f"EQ-0{i}", serial=f"SN0{i}", level=f"L{i}", room=f"P10{i}", system="VENT",
                      package_id="P01", package_revision="R2", file_version="V02", confirmed=True)
        t["assets"].append(dict(id=f"BIM-{i}", source="P01-V02", **record))
        t["register"].append(dict(id=f"FM-{i}", source="SO-02", **record))
    for i in range(1, 13):
        key = f"WO-{i:02}"
        opened = "2026-06-20" if i == 12 else "2026-07-01"
        due = "2026-06-25" if i == 12 else f"2026-07-{9+i:02}"
        who = _identity(t["assets"][0 if i == 12 else 1])
        t["orders"].append(dict(id=key, revision="A", unit="day", opened_on=opened, due_on=due,
                                recipient="Trưởng ca", confirmed=True, source="PH-"+key, **who))
        if i <= 10:
            complete(t, key, f"2026-07-{9+i+int(i == 10):02}", f"BB-{i:02}")
        if i == 12:
            t["opening"].append(dict(id="TON-12", work_id=key, work_revision="A", status="open", unit="day",
                                     due_on=due, as_of="2026-06-30", confirmed=True, source="SC-06", **who))
    return t


def moved_equipment(closed=False):
    """The pending export differs only on EQ-01. WO-12 stays at its historical opening location."""
    t = facility()
    for asset in t["assets"]:
        asset.update(file_version="V03", source="P01-V03")
    t["assets"][0].update(room="P201")
    t["register"][1].update(file_version="V03", source="SO-03")
    t["moves"].append(dict(id="MOVE-01", asset_id="EQ-01", serial="SN01", level="L1", system="VENT",
                           from_room="P101", to_room="P201", moved_on="2026-07-21", package_id="P01",
                           package_revision="R2", file_version="V03", source="DC-01", confirmed=True))
    if closed:
        t["register"][0].update(room="P201", file_version="V03", source="SO-03")
        complete(t, "WO-12", "2026-07-24", "BB-12")
    return t


def cases():
    original = permit()
    missing = deepcopy(original)
    missing["receipts"].pop()
    fixed = deepcopy(original)
    fixed["receipts"][1].update(received_on="2026-07-26", receipt_id="BN-02B", source="SO-NHAN-2B")
    return {
        "R32": dict(key="YC-02", fault="KT-01 R04 khớp 4.820 m² nhưng chỉ có biên nhận của vòng một.",
                    request="Người phụ trách hồ sơ và pháp chế kiểm biên nhận PH-02 cho vòng hai với chủ trì kiến trúc.",
                    change="Bổ sung BN-02B ngày 26/07 dẫn đúng PH-02 và KT-01 R04.",
                    base=(original, {"summary.received": 2, "summary.pending": 0}),
                    invalid=(missing, {"summary.received": 1, "summary.pending": 1,
                                       "data.rounds.1.delta_m2": 0, "data.rounds.1.receipt_id": None}),
                    revised=(fixed, {"summary.received": 2, "summary.pending": 0,
                                     "data.rounds.1.receipt_id": "BN-02B"})),
        "R33": dict(key="WO-12", fault="EQ-01 SN01 đã sang P201 nhưng sổ vận hành vẫn ghi P101 ở bản V02.",
                    request="Trưởng ca và trưởng kỹ thuật kiểm chuyển phòng, sổ V03 và chứng từ đóng WO-12.",
                    change="Cấp sổ V03 đúng P201 và BB-12 ngày 24/07. WO-11 của EQ-02 vẫn chuyển ca.",
                    base=(facility(), {"summary.on_time": 9, "summary.due": 11, "summary.on_time_pct": 81.82,
                                       "summary.shift_handover": 2, "summary.carryover_overdue": 1}),
                    invalid=(moved_equipment(), {"summary.on_time_pct": 81.82, "summary.held_orders": 1,
                                                "summary.shift_handover": 2, "data.register.11.state": "hold"}),
                    revised=(moved_equipment(closed=True), {"summary.on_time_pct": 81.82, "summary.due": 11,
                                                            "summary.shift_handover": 1,
                                                            "data.shift_handover.0.work_id": "WO-11",
                                                            "data.register.11.state": "carryover_completed"})),
    }
