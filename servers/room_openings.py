"""Read-only comparisons of door information and measured joinery openings."""

from collections import defaultdict
from decimal import Decimal

from servers.commercial_sources import day
from servers.site_design_data import text
from servers.storage import check, valid_id


_COMMON = {
    "room_aliases": "old_room new_room level before_revision after_revision verified_on record confirmed",
    "epochs": "epoch survey_revision measured_on unit datum record confirmed",
}
_ANCHOR = "opening_id level room room_revision drawing_revision sheet view_id"
_DOOR = f"{_ANCHOR} door_id width_mm height_mm unit dimension_kind"
_MEASURE = f"{_ANCHOR} epoch survey_revision measured_on unit datum width_mm height_mm record"
_TABLES = {
    "R24": {
        **_COMMON,
        "door_register": f"{_DOOR} swing elevation_sheet elevation_view required_epoch baseline_epoch record",
        "plans": f"{_DOOR} swing orientation_id record",
        "elevations": f"{_DOOR} swing orientation_id record",
        "orientations": "level sheet view_id drawing_revision flip confirmed record",
        "measurements": f"{_MEASURE} dimension_kind",
    },
    "R25": {
        **_COMMON,
        "cabinets": f"{_ANCHOR} item_id required_epoch baseline_epoch unit width_mm height_mm depth_mm required_points requires_power power_zone record",
        "clearances": f"{_ANCHOR} item_id unit left_mm right_mm top_mm back_mm finish_width_mm finish_height_mm finish_depth_mm approved record",
        "measurements": f"{_MEASURE} point_id depth_mm finish_state",
        "electrical": f"{_ANCHOR} item_id epoch unit basis x_mm z_mm approved record",
    },
}


def _value(value):
    if type(value) not in (int, float) or not 0 <= value <= 10**8:
        return None
    number = Decimal(str(value)).normalize()
    return number if number.as_tuple().exponent >= -6 else None


def _out(number):
    return None if number is None else int(number) if number == int(number) else float(number)


def _text(items):
    return all(text(item) for item in items)


def _index(rows, *fields):
    result = defaultdict(list)
    for row in rows:
        values = tuple(row[field] for field in fields)
        if _text(values):
            result[values[0] if len(values) == 1 else values].append(row)
    return result


def _one(rows):
    return rows[0] if len(rows) == 1 else {}


def _same(first, second, keys):
    return bool(first and second) and all(text(first[k]) and first[k] == second[k] for k in keys)


def _links(*groups):
    result = dict.fromkeys((table, row["id"]) for table, rows in groups for row in rows if row)
    check(len(result) <= 500, "ROOM_OPENINGS_SPLIT_SOURCES")
    return [list(pair) for pair in result]


def _finding(key, rule, notes, fail, recipient, links, **fields):
    detail = " ".join(dict.fromkeys(notes + fail))
    return dict(subject=key, rule=rule, outcome="unknown" if notes else "fail" if fail else "pass",
                detail=detail[:512] or "Đủ căn cứ đối chiếu theo phòng, tờ và lần sửa.",
                recipient=recipient, links=links, **fields)


def _room(source, target, aliases, inbound, cutoff):
    fields = ("level", "room", "room_revision")
    if _same(source, target, fields):
        return True, []
    if not source or not _text(source[k] for k in fields) or source["level"] != target["level"]:
        return False, []
    matches = aliases[source["level"], source["room"], source["room_revision"]]
    record = _one(matches)
    verified = day(record.get("verified_on"))
    return bool(record and record["confirmed"] is True and verified and verified <= cutoff
                and text(record["record"]) and record["new_room"] == target["room"]
                and record["after_revision"] == target["room_revision"]
                and len(inbound[target["level"], target["room"], target["room_revision"]]) == 1), matches


def _survey(row, epoch, cutoff):
    if not row or not epoch or not _same(row, epoch, ("epoch", "survey_revision", "datum", "unit")):
        return False
    measured = day(row["measured_on"])
    return (measured is not None and measured <= cutoff and row["measured_on"] == epoch["measured_on"]
            and epoch["confirmed"] is True and text(epoch["record"]) and text(row["record"]) and row["unit"] == "mm")


def _dimensions(row, names, *, positive=True):
    if not row or row["unit"] != "mm":
        return None
    sizes = tuple(_value(row[name]) for name in names)
    return sizes if None not in sizes and (not positive or all(sizes)) else None


def _door_view(req, shown, kind, aliases, inbound, orientations, cutoff):
    valid, room_sources = _room(shown, req, aliases, inbound, cutoff)
    sheet = "sheet" if kind == "plan" else "elevation_sheet"
    view = "view_id" if kind == "plan" else "elevation_view"
    if (not valid or not _same(shown, req, ("door_id", "opening_id", "drawing_revision", "dimension_kind"))
            or not text(shown["record"]) or shown["sheet"] != req[sheet] or shown["view_id"] != req[view]):
        return None, None, room_sources, [], "Tờ cửa khác phòng, loại kích thước, mã khung nhìn hoặc lần sửa."
    sizes = _dimensions(shown, ("width_mm", "height_mm"))
    key = shown["orientation_id"]
    entries = orientations.get(key, []) if text(key) else []
    orientation = _one(entries)
    verified = (_same(shown, orientation, ("level", "sheet", "view_id", "drawing_revision"))
                and text(orientation["record"]) and type(orientation["flip"]) is bool
                and orientation["confirmed"] is True and shown["swing"] in ("left", "right"))
    swing = ({"left": "right", "right": "left"}[shown["swing"]] if orientation["flip"] else shown["swing"]) if verified else None
    return sizes, swing, room_sources, entries, ""


def _reading_scope(row, target, alias, inbound, cutoff, *, prior=False):
    room_ok, room_sources = _room(row, target, alias, inbound, cutoff)
    matching = ("opening_id", "sheet", "view_id") if prior else ("opening_id", "sheet", "view_id", "drawing_revision")
    return bool(room_ok and _same(row, target, matching)), room_sources


def _epoch_context(table):
    return (_index(table["room_aliases"], "level", "old_room", "before_revision"),
            _index(table["room_aliases"], "level", "new_room", "after_revision"),
            _index(table["epochs"], "epoch"))


def _epoch_row(req, name, readings, epochs):
    key = req[name]
    if not text(key) or not text(req["opening_id"]):
        return [], []
    return readings[req["opening_id"], key], epochs[key]


def _earlier(old, current):
    left = day(_one(old).get("measured_on"))
    right = day(_one(current).get("measured_on"))
    return bool(left and right and left < right)


def _door_measure(req, name, readings, epochs, aliases, inbound, cutoff):
    found, epoch = _epoch_row(req, name, readings, epochs)
    observed = _one(found)
    current = name == "required_epoch"
    aligned, room_sources = _reading_scope(observed, req, aliases, inbound, cutoff, prior=not current)
    sizes = (_dimensions(observed, ("width_mm", "height_mm"))
             if aligned and _survey(observed, _one(epoch), cutoff) and observed["dimension_kind"] == req["dimension_kind"]
             else None)
    return sizes, found, epoch, room_sources


def _r24(tables, cutoff):
    aliases, inbound, epochs = _epoch_context(tables)
    doors = _index(tables["door_register"], "door_id")
    plans = _index(tables["plans"], "door_id")
    elevations = _index(tables["elevations"], "door_id")
    orientations = _index(tables["orientations"], "id")
    readings = _index(tables["measurements"], "opening_id", "epoch")
    rows = []
    for key in sorted(doors.keys() | plans.keys() | elevations.keys()):
        req = _one(doors[key])
        if not req or not _text(req[k] for k in ("opening_id", "level", "room", "room_revision",
                     "drawing_revision", "sheet", "view_id", "elevation_sheet", "elevation_view", "record")):
            rows.append(_finding(key, "door_schedule", ["Danh mục cửa thiếu hoặc trùng mã và nguồn tờ."], [],
                                 "Chủ trì kiến trúc", _links(("door_register", doors[key]), ("plans", plans[key]),
                                                            ("elevations", elevations[key]))))
            continue
        notes, fail = [], []
        expected = _dimensions(req, ("width_mm", "height_mm"))
        if (expected is None or req["dimension_kind"] not in ("clear", "rough")
                or req["swing"] not in ("left", "right")):
            notes.append("Danh mục thiếu kích thước mm, loại kích thước hoặc chiều mở chuẩn.")
            expected = None
        room_sources, frame_sources, deltas, swings = [], [], {}, {}
        unknown_sides = set()
        for kind, group in (("plan", plans[key]), ("elevation", elevations[key])):
            sizes, direction, room, frames, issue = _door_view(req, _one(group), kind, aliases, inbound,
                                                               orientations, cutoff)
            room_sources.extend(room)
            frame_sources.extend(frames)
            if issue:
                notes.append(issue)
                unknown_sides.add(kind)
            elif direction is None:
                notes.append("Thiếu quy ước hướng nhìn đã xác nhận. Chưa xác định chiều cửa.")
                unknown_sides.add(kind)
            if sizes is None:
                notes.append("Thiếu kích thước mm cùng loại trên mặt bằng hoặc mặt đứng.")
                unknown_sides.add(kind)
            if sizes and expected:
                deltas[kind] = (sizes[0]-expected[0], sizes[1]-expected[1])
            swings[kind] = direction
        measured, used, ep, room = _door_measure(req, "required_epoch", readings, epochs, aliases, inbound, cutoff)
        old, prior, prior_epoch, old_room = _door_measure(req, "baseline_epoch", readings, epochs, aliases, inbound, cutoff)
        if not _earlier(prior_epoch, ep):
            old = None
        room_sources.extend(room + old_room)
        if req["required_epoch"] is not None and measured is None:
            notes.append("Thiếu số đo đúng cửa, hướng tham chiếu, mốc hoặc lần trích đo.")
            unknown_sides.add("measurement")
        if measured and expected:
            deltas["measurement"] = (measured[0]-expected[0], measured[1]-expected[1])
        sized = [k for k, (x, z) in deltas.items() if x or z]
        changed = [k for k, v in swings.items() if v is not None and req["swing"] in ("left", "right") and v != req["swing"]]
        if sized:
            fail.append("Có nguồn khác kích thước danh mục theo cùng loại số đo.")
        if changed:
            fail.append("Chiều mở khác danh mục sau khi đối chiếu hướng nhìn.")
        delta = max((item[0] for item in deltas.values()), key=abs, default=None)
        impacted = sorted({req["elevation_sheet"] if part == "elevation" else req["sheet"]
                           for part in unknown_sides | set(sized) | set(changed)})
        if notes and not impacted:
            impacted = sorted({req["sheet"], req["elevation_sheet"]})
        rows.append(_finding(key, "door_schedule", notes, fail, "Chủ trì kiến trúc, nội thất, cơ điện và nhóm triển khai",
                             _links(("door_register", [req]), ("plans", plans[key]), ("elevations", elevations[key]),
                                    ("orientations", frame_sources), ("measurements", used + prior),
                                    ("epochs", ep + prior_epoch), ("room_aliases", room_sources)),
                             room=req["room"], room_revision=req["room_revision"], level=req["level"], sheet=req["sheet"],
                             view_id=req["view_id"], drawing_revision=req["drawing_revision"], epoch=req["required_epoch"],
                             elevation_sheet=req["elevation_sheet"], elevation_view=req["elevation_view"],
                             sheets_to_review=impacted,
                             width_delta_mm=_out(delta), dimensions={k: {"width_delta_mm": _out(v[0]),
                                                                         "height_delta_mm": _out(v[1])} for k, v in deltas.items()},
                             swing=req["swing"], compared_swings=swings, swing_mismatches=changed,
                             measured_width_mm=_out(measured[0]) if measured else None,
                             previous_width_mm=_out(old[0]) if old else None,
                             measurement_change_mm=_out(measured[0]-old[0]) if measured and old else None,
                             room_aliases=list(dict.fromkeys(row["id"] for row in room_sources))))
    count = sum(r["outcome"] == "pass" for r in rows)
    return dict(rows=rows, summary=dict(doors=len(rows), matched=count, held=len(rows)-count,
                                      swing_conflicts=sum(bool(r.get("swing_mismatches")) for r in rows)),
                data=dict(sheets_to_review=sorted({sheet for r in rows for sheet in r.get("sheets_to_review", [])})))


def _fit_sizes(req, found, epoch, finish, aliases, inbound, cutoff, *, prior=False):
    ids = req["required_points"]
    if (not isinstance(ids, list) or not 2 <= len(ids) <= 16 or not _text(ids) or len(set(ids)) != len(ids)):
        return {}, [], ["Thiếu danh sách vị trí bắt buộc đo ở các cao độ."]
    need = _index(found, "point_id")
    readings, old_rooms, notes = {}, [], []
    for key in ids:
        row = _one(need[key])
        scope_ok, room_sources = _reading_scope(row, req, aliases, inbound, cutoff, prior=prior)
        old_rooms.extend(room_sources)
        sizes = _dimensions(row, ("width_mm", "height_mm", "depth_mm"))
        if not scope_ok or not _survey(row, epoch, cutoff) or sizes is None:
            notes.append(f"Thiếu số đo tại {key} đúng phòng, vị trí và lần đo.")
        elif row["finish_state"] == "finished":
            readings[key] = sizes
        elif row["finish_state"] == "rough" and finish and all(s > f for s, f in zip(sizes, finish)):
            readings[key] = tuple(s-f for s, f in zip(sizes, finish))
        else:
            notes.append(f"Chưa quy đổi được lớp hoàn thiện tại {key}.")
    return readings, old_rooms, notes


def _power(req, supplied, aliases, inbound, cutoff):
    if req["requires_power"] is False:
        return "", "", [], None
    outlet = _one(supplied)
    allowed = req["power_zone"]
    aligned, room_sources = _reading_scope(outlet, req, aliases, inbound, cutoff)
    if (req["requires_power"] is not True or not aligned or not _same(outlet, req, ("item_id",))
            or outlet["epoch"] != req["required_epoch"] or outlet["basis"] != "opening_lower_left"
            or outlet["unit"] != "mm" or outlet["approved"] is not True or not text(outlet["record"])
            or not isinstance(allowed, list) or len(allowed) != 4):
        return "Thiếu vị trí đầu chờ điện đúng ô, mốc đo hoặc vùng tiếp cận đã xác nhận.", "", room_sources, None
    limits = [_value(n) for n in allowed]
    x, z = _value(outlet["x_mm"]), _value(outlet["z_mm"])
    if None in (*limits, x, z) or not limits[0] < limits[1] or not limits[2] < limits[3]:
        return "Tọa độ đầu chờ hoặc giới hạn tiếp cận chưa hợp lệ.", "", room_sources, None
    inside = limits[0] <= x <= limits[1] and limits[2] <= z <= limits[3]
    evidence = dict(x_mm=_out(x), z_mm=_out(z), zone_mm=[_out(v) for v in limits], inside=inside)
    return "", "" if inside else "Đầu chờ điện ngoài vùng tiếp cận của tủ.", room_sources, evidence


def _r25(tables, cutoff):
    aliases, inbound, epochs = _epoch_context(tables)
    cabinets = _index(tables["cabinets"], "item_id")
    clearances = _index(tables["clearances"], "item_id")
    electrical = _index(tables["electrical"], "item_id")
    readings = _index(tables["measurements"], "opening_id", "epoch")
    rows = []
    for key in sorted(cabinets.keys() | clearances.keys() | electrical.keys()):
        req, terms = _one(cabinets[key]), _one(clearances[key])
        if not req or not _text(req[k] for k in ("opening_id", "level", "room", "room_revision",
                                                "drawing_revision", "sheet", "view_id", "required_epoch", "record")):
            rows.append(_finding(key, "cabinet_fit", ["Thiếu hoặc trùng hồ sơ triển khai tủ."], [],
                                 "Chủ trì nội thất và cơ điện", _links(("cabinets", cabinets[key]),
                                                                      ("clearances", clearances[key]),
                                                                      ("electrical", electrical[key]))))
            continue
        notes, fail = [], []
        aligned, terms_room = _reading_scope(terms, req, aliases, inbound, cutoff)
        gaps = _dimensions(terms, ("left_mm", "right_mm", "top_mm", "back_mm"), positive=False)
        finish = _dimensions(terms, ("finish_width_mm", "finish_height_mm", "finish_depth_mm"), positive=False)
        work = _dimensions(req, ("width_mm", "height_mm", "depth_mm"))
        required = None
        if (not aligned or not _same(terms, req, ("item_id",)) or not text(terms["record"])
                or terms["approved"] is not True or gaps is None or finish is None or work is None):
            notes.append("Thiếu kích thước tủ, lớp hoàn thiện hoặc khe lắp có căn cứ mm.")
        else:
            required = work[0]+gaps[0]+gaps[1], work[1]+gaps[2], work[2]+gaps[3]
        current, ep = _epoch_row(req, "required_epoch", readings, epochs)
        previous, old_ep = _epoch_row(req, "baseline_epoch", readings, epochs)
        sizes, current_map, gaps_report = _fit_sizes(req, current, _one(ep), finish, aliases, inbound, cutoff)
        first, prior_map, prior_gaps = _fit_sizes(req, previous, _one(old_ep), finish, aliases, inbound, cutoff, prior=True)
        notes.extend(gaps_report)
        bounds, point, delta = None, None, None
        if sizes and not gaps_report:
            bounds = tuple(min(sample[i] for sample in sizes.values()) for i in range(3))
            point = min(sizes, key=lambda p: sizes[p][0])
            if required:
                delta = tuple(a-b for a, b in zip(bounds, required))
                if any(d < 0 for d in delta):
                    fail.append("Ô chờ thiếu kích thước sau khi tính khe theo phiếu.")
        connection_note, connection_fail, socket_map, outlet = _power(req, electrical[key], aliases, inbound, cutoff)
        if connection_note:
            notes.append(connection_note)
        if connection_fail:
            fail.append(connection_fail)
        prior_width = min(s[0] for s in first.values()) if first and not prior_gaps and _earlier(old_ep, ep) else None
        rows.append(_finding(key, "cabinet_fit", notes, fail, "Chủ trì nội thất và cơ điện",
                             _links(("cabinets", [req]), ("clearances", clearances[key]), ("electrical", electrical[key]),
                                    ("measurements", current + previous), ("epochs", ep + old_ep),
                                    ("room_aliases", terms_room + current_map + prior_map + socket_map)),
                             room=req["room"], room_revision=req["room_revision"], level=req["level"], sheet=req["sheet"],
                             view_id=req["view_id"], drawing_revision=req["drawing_revision"], epoch=req["required_epoch"],
                             measured_width_mm=_out(bounds[0]) if bounds else None,
                             previous_width_mm=_out(prior_width), width_point=point,
                             required_width_mm=_out(required[0]) if required else None,
                             width_delta_mm=_out(delta[0]) if delta else None,
                             height_delta_mm=_out(delta[1]) if delta else None,
                             depth_delta_mm=_out(delta[2]) if delta else None,
                             power_check=outlet,
                             measurements_mm={p: [_out(n) for n in values] for p, values in sizes.items()},
                             room_aliases=list(dict.fromkeys(row["id"] for row in terms_room + current_map + prior_map + socket_map)),
                             released=False))
    count = sum(r["outcome"] == "pass" for r in rows)
    return dict(rows=rows, summary=dict(cabinets=len(rows), matched=count, held=len(rows)-count),
                data=dict(sheets_to_review=sorted({r["sheet"] for r in rows if r["outcome"] != "pass" and r.get("sheet")}),
                          released=False))


def review(code, header, tables):
    check(code in _TABLES and isinstance(header, dict) and isinstance(tables, dict)
          and tables.keys() == _TABLES[code].keys(), "ROOM_OPENINGS_INPUT")
    cutoff = day(header.get("as_of"))
    check(cutoff is not None, "ROOM_OPENINGS_CUTOFF")
    for table, fields in _TABLES[code].items():
        seen = set()
        rows = tables[table]
        check(isinstance(rows, list) and len(rows) <= 256, "ROOM_OPENINGS_LIMIT")
        for row in rows:
            check(isinstance(row, dict) and {"id", *fields.split()} <= row.keys(), "ROOM_OPENINGS_FIELDS")
            valid_id(row["id"])
            subject = "door_id" if "door_id" in row else "item_id" if "item_id" in row else None
            check(subject is None or text(row[subject]), "ROOM_OPENINGS_SUBJECT")
            check(row["id"] not in seen, "ROOM_OPENINGS_DUPLICATE_ID")
            seen.add(row["id"])
    result = (_r24 if code == "R24" else _r25)(tables, cutoff)
    check(result["rows"], "ROOM_OPENINGS_NO_ROWS")
    return result
