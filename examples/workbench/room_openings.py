"""Common room renumbering and survey dates for doors and fitted furniture."""

from copy import deepcopy


E1, E2 = "2026-07-10", "2026-07-20"


def _common():
    return dict(
        room_aliases=[dict(id="PT-P101", old_room="P101", new_room="P201", level="L1",
                           before_revision="A01", after_revision="A02", verified_on=E2,
                           record="PT-P101#2", confirmed=True)],
        epochs=[dict(id="SURVEY-" + code, epoch=code, survey_revision=rev, measured_on=date,
                     unit="mm", datum="M01", record=f"TRICH-{code}#2", confirmed=True)
                for code, rev, date in (("E1", "M01", E1), ("E2", "M02", E2))],
    )


def _anchor(independent=False):
    return dict(level="L1", room="P102" if independent else "P201", room_revision="A01" if independent else "A02",
                drawing_revision="R01" if independent else "R02", sheet="A-02" if independent else "A-01",
                view_id="AV-02" if independent else "AV-01")


def _reading(anchor, key, measure):
    linked = {k: v for k, v in anchor.items() if k in ("opening_id", "level", "room", "room_revision",
                                                     "drawing_revision", "sheet", "view_id")}
    if measure == "E1" and linked["room"] == "P201":
        linked.update(room="P101", room_revision="A01", drawing_revision="R01")
    return dict(linked, id=key, epoch=measure, survey_revision="M01" if measure == "E1" else "M02",
                measured_on=E1 if measure == "E1" else E2, unit="mm", datum="M01", record=key + "#2")


def _doors():
    jobs = dict(_common(), door_register=[], plans=[], elevations=[], orientations=[], measurements=[])
    for i in range(1, 4):
        independent = i == 3
        door = f"D{i:02}"
        anchor = dict(_anchor(independent), opening_id=f"DO{i:02}")
        epoch = "E1" if independent else "E2"
        elevation = "EV-02" if independent else "EV-01"
        common = dict(anchor, door_id=door, width_mm=900, height_mm=2100, unit="mm", dimension_kind="clear")
        jobs["door_register"].append(dict(common, id=f"DOOR-{i}", swing="left", elevation_sheet=anchor["sheet"],
                                          elevation_view=elevation, required_epoch=epoch,
                                          baseline_epoch=None if independent else "E1", record=f"DK-{i}#2"))
        plan = dict(common, id=f"PLAN-{i}", swing="left", orientation_id=f"OR-PLAN-{i}", record=f"MB-{i}#2")
        if not independent:
            plan.update(room="P101", room_revision="A01")
        jobs["plans"].append(plan)
        elevation_data = dict(common, id=f"ELEV-{i}", view_id=elevation, swing="right",
                              orientation_id=f"OR-ELEV-{i}", record=f"MD-{i}#2")
        jobs["elevations"].append(elevation_data)
        for source, flip in ((plan, False), (elevation_data, True)):
            fields = {k: source[k] for k in ("level", "sheet", "view_id", "drawing_revision")}
            jobs["orientations"].append(dict(fields, id=source["orientation_id"], flip=flip, confirmed=True,
                                             record=f'{source["orientation_id"]}#2'))
        for code in ("E1",) if independent else ("E1", "E2"):
            jobs["measurements"].append(dict(_reading(anchor, f'D-{i}-{code}', code),
                                             width_mm=900, height_mm=2100, dimension_kind="clear"))
    invalid, revised = deepcopy(jobs), deepcopy(jobs)
    invalid["elevations"][0]["swing"] = "left"
    revised["elevations"][0]["record"] = "MD-01B#2"
    good = {"summary.doors": 3, "summary.matched": 3, "rows.0.outcome": "pass",
            "rows.0.room": "P201", "rows.0.room_aliases.0": "PT-P101", "rows.2.room": "P102"}
    return dict(key="D01", fault="Mặt đứng ghi chiều mở của D01 sai sau khi xét hướng nhìn.",
                request="Xin chủ trì kiến trúc kiểm lại hướng nhìn và mặt đứng D01 trên sơ đồ P201.",
                change="Trích lại mặt đứng đúng chiều tại MD-01B. Giữ bằng chứng đổi mã phòng PT-P101.",
                base=(jobs, good),
                invalid=(invalid, {**good, "summary.matched": 2, "rows.0.outcome": "fail",
                                   "rows.0.swing_mismatches.0": "elevation", "rows.2.outcome": "pass"}),
                revised=(revised, good))


def _cabinets():
    jobs = dict(_common(), cabinets=[], clearances=[], measurements=[], electrical=[])
    for i in range(1, 3):
        independent = i == 2
        epoch = "E1" if independent else "E2"
        item = f"T{i:02}"
        anchor = dict(_anchor(independent), opening_id=f"OC-{i:02}")
        jobs["cabinets"].append(dict(anchor, id=f"CAB-{i}", item_id=item, required_epoch=epoch,
                                     baseline_epoch=None if independent else "E1", unit="mm",
                                     width_mm=800 if independent else 1200, height_mm=2100, depth_mm=630,
                                     required_points=["TOP", "BOTTOM"], requires_power=not independent,
                                     power_zone=None if independent else [50, 150, 100, 400], record=f"TC-{i}#2"))
        jobs["clearances"].append(dict(anchor, id=f"KHE-{i}", item_id=item, unit="mm", left_mm=3, right_mm=3,
                                       top_mm=5, back_mm=8, finish_width_mm=8, finish_height_mm=6,
                                       finish_depth_mm=5, approved=True, record=f"PK-{i}#2"))
        samples = [("E1", "TOP", 812), ("E1", "BOTTOM", 810)] if independent else [
            ("E1", "TOP", 1213), ("E1", "BOTTOM", 1210), ("E2", "TOP", 1210), ("E2", "BOTTOM", 1208)]
        for code, point, width in samples:
            jobs["measurements"].append(dict(_reading(anchor, f'T-{i}-{code}-{point}', code), point_id=point,
                                             width_mm=width, height_mm=2200, depth_mm=650, finish_state="finished"))
        if not independent:
            jobs["electrical"].append(dict(anchor, id="DIEN-01", item_id=item, epoch=epoch, unit="mm",
                                          basis="opening_lower_left", x_mm=100, z_mm=200,
                                          approved=True, record="DN-01#2"))
    invalid, revised = deepcopy(jobs), deepcopy(jobs)
    next(row for row in invalid["measurements"] if row["id"] == "T-1-E2-TOP")["width_mm"] = 1192
    next(row for row in revised["measurements"] if row["id"] == "T-1-E2-TOP").update(width_mm=1209, record="DO-E2B#2")
    good = {"summary.cabinets": 2, "summary.matched": 2, "rows.0.outcome": "pass",
            "rows.0.room": "P201", "rows.0.required_width_mm": 1206, "rows.0.width_delta_mm": 2,
            "rows.0.previous_width_mm": 1210, "rows.1.room": "P102", "rows.1.outcome": "pass"}
    return dict(key="T01", fault="Tại E2, ô T01 hẹp nhất 1.192 mm, cần 1.206 mm cả hai khe.",
                request="Xin chủ trì nội thất và người đo kiểm lại điểm TOP và đầu chờ điện của ô OC-01.",
                change="Phiếu DO-E2B xác nhận lại TOP 1.209 mm. BOTTOM 1.208 mm là điểm khống chế cuối.",
                base=(jobs, good),
                invalid=(invalid, {**good, "summary.matched": 1, "rows.0.outcome": "fail",
                                   "rows.0.width_point": "TOP", "rows.0.measured_width_mm": 1192,
                                   "rows.0.width_delta_mm": -14}),
                revised=(revised, {**good, "rows.0.width_point": "BOTTOM"}))


def cases():
    return {"R24": _doors(), "R25": _cabinets()}


def room_change():
    """Show both door discrepancies and the revised opening after the common room renumbering."""
    doors = _doors()["invalid"][0]
    next(row for row in doors["measurements"] if row["id"] == "D-2-E2").update(width_mm=850, record="DO-E2-D02#2")
    furniture = _cabinets()["invalid"][0]
    return {"R24": doors, "R25": furniture}
