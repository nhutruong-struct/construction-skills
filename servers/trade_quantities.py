"""Evidence-based fuel, packed accessories and wall/face reconciliation."""

from collections import defaultdict
from decimal import Decimal

from servers.commercial_sources import day, instant
from servers.site_design_data import text
from servers.storage import check, encode, valid_id


_TABLES = {
    "R05": {
        "shifts": "shift_id start_at end_at boundary record",
        "machine_logs": "machine_id area shift_id log_revision meter_start_h meter_end_h record",
        "fuel_tickets": "machine_log_id machine_id area shift_id log_revision occurred_at ticket_no line_no ticket_revision quantity unit direction record recipient confirmed",
    },
    "R06": {
        "lots": "lot_id item_code spec area shift_id lot_revision start_at end_at opening_ea complete record",
        "labels": "lot_id item_code spec lot_revision effective_from effective_until pieces_per_box from_unit to_unit record confirmed",
        "movements": "lot_ref lot_id item_code spec area shift_id lot_revision occurred_at ticket_no line_no direction condition quantity unit record recipient confirmed",
        "counts": "lot_ref lot_id item_code spec area shift_id lot_revision counted_at quantity unit record counted_by confirmed",
    },
    "R07": {
        "walls": "wall_id level axis area room_a room_b drawing_revision record confirmed",
        "work": "wall_id level axis area drawing_revision work_day shift_id room activity face stage unit gross_m2 openings_complete rule_id ticket_no line_no record confirmed",
        "wall_links": "wall_id level axis area drawing_revision work_day shift_id stage work_ids record confirmed",
        "openings": "wall_id level axis area drawing_revision opening_id unit quantity applies_to record confirmed",
        "rules": "activity method minimum_m2 unit drawing_revision record confirmed",
    },
}
_ZERO = Decimal(0)
_LOT = ("lot_id", "item_code", "spec", "lot_revision")
_LOT_SCOPE = (*_LOT, "area", "shift_id")
_WALL = ("wall_id", "level", "axis", "area", "drawing_revision")


def _qty(value, *, whole=False):
    if type(value) not in (int, float) or not 0 <= value <= 10**12:
        return None
    n = Decimal(str(value)).normalize()
    return n if n.as_tuple().exponent >= (0 if whole else -6) else None


def _out(n):
    return None if n is None else int(n) if n == int(n) else float(n)


def _text(values):
    return all(text(v) for v in values)


def _index(rows, *fields):
    groups = defaultdict(list)
    for row in rows:
        key = tuple(row[k] for k in fields)
        if _text(key):
            groups[key[0] if len(key) == 1 else key].append(row)
    return groups


def _one(items):
    return items[0] if len(items) == 1 else {}


def _ids(rows):
    return {r["id"]: r for r in rows}


def _matches(a, b, fields):
    return bool(a and b) and all(text(a[k]) and a[k] == b[k] for k in fields)


def _links(*groups):
    pairs = dict.fromkeys((table, row["id"]) for table, records in groups for row in records if row)
    check(len(pairs) <= 500, "TRADE_QUANTITIES_SPLIT_LINKS")
    return [list(pair) for pair in pairs]


def _finding(subject, rule, outcome, detail, recipient, links, **columns):
    return dict(subject=subject, rule=rule, outcome=outcome, detail=detail[:512],
                recipient=recipient, links=links, **columns)


def _copies(records):
    """Accept duplicate copies of the same signed line, keep competing values pending."""
    return len({encode({k: v for k, v in row.items() if k != "id"}) for row in records}) == 1


def _window(row, cutoff):
    if row:
        start, end = instant(row["start_at"]), instant(row["end_at"])
        if (start is not None and end is not None and start < end and end.date() <= cutoff
                and start.utcoffset() == end.utcoffset()):
            return start, end
    return None


def _in_window(stamp, window, *, include_end=False):
    return (stamp is not None and window is not None and stamp.utcoffset() == window[0].utcoffset()
            and window[0] <= stamp and (stamp <= window[1] if include_end else stamp < window[1]))


def _r05(tables, cutoff):
    shifts = _index(tables["shifts"], "shift_id")
    logs = _ids(tables["machine_logs"])
    by_machine = _index(tables["machine_logs"], "machine_id")
    tickets = _index(tables["fuel_tickets"], "ticket_no", "line_no")
    known_logs, overlapping = {}, set()
    for log in logs.values():
        if not _text(log[k] for k in ("machine_id", "area", "shift_id", "log_revision", "record")):
            continue
        shift = _one(shifts[log["shift_id"]])
        window = _window(shift, cutoff)
        if shift and shift["boundary"] == "start_inclusive" and text(shift["record"]) and window:
            known_logs[log["id"]] = (log, shift, window)
    for records in by_machine.values():
        active = sorted((known_logs[r["id"]] for r in records if r["id"] in known_logs), key=lambda item: item[2][0])
        for i, (log, _, (_, end)) in enumerate(active):
            for other, _, (other_start, _) in active[i+1:]:
                if other_start >= end:
                    break
                overlapping.update((log["id"], other["id"]))
    totals = {k: dict(machine_id=log["machine_id"], shift_id=log["shift_id"], area=log["area"],
                      issued_l=_ZERO, returned_l=_ZERO, records=0, held_records=0, window_ok=k not in overlapping,
                      meter_start_h=_out(_qty(log["meter_start_h"])), meter_end_h=_out(_qty(log["meter_end_h"])))
              for k, (log, _, _) in known_logs.items()}
    rows = []
    for group in [*tickets.values(), *([r] for r in tables["fuel_tickets"] if not _text([r["ticket_no"], r["line_no"]]))]:
        ticket = group[0]
        log_id = ticket["machine_log_id"]
        linked = logs.get(log_id, {}) if text(log_id) else {}
        known = known_logs.get(log_id) if linked else None
        shift = known[1] if known else {}
        quantity, stamp = _qty(ticket["quantity"]), instant(ticket["occurred_at"])
        issue = ""
        if not _copies(group):
            issue = "Cùng số và dòng phiếu có nội dung trái nhau."
        elif not known or log_id in overlapping or not _in_window(stamp, known[2]):
            issue = "Phiếu không khớp khung giờ, hoặc hai ca cùng máy chồng nhau."
        elif not _matches(ticket, linked, ("machine_id", "area", "shift_id", "log_revision")):
            issue = "Mã máy, khu, ca hoặc lần sửa khác nhật trình nhận phiếu."
        elif (not _text(ticket[k] for k in ("ticket_no", "line_no", "ticket_revision", "record", "recipient"))
              or ticket["unit"] != "L" or ticket["direction"] not in ("issue", "return")
              or quantity in (None, _ZERO) or ticket["confirmed"] is not True):
            issue = "Phiếu cấp hoặc trả thiếu xác nhận, đơn vị L hoặc lượng dương."
        affected = {r["machine_log_id"] for r in group if text(r["machine_log_id"]) and r["machine_log_id"] in totals}
        if issue:
            for key in affected:
                totals[key]["held_records"] += 1
        else:
            slot = totals[log_id]
            slot["records"] += 1
            slot["issued_l" if ticket["direction"] == "issue" else "returned_l"] += quantity
        evidence_logs = [logs[k] for k in sorted(affected)] if affected else [linked]
        evidence_shifts = [known_logs[k][1] for k in sorted(affected)] if affected else [shift]
        rows.append(_finding(ticket["id"], "fuel_ticket", "unknown" if issue else "pass",
                             issue or "Phiếu khớp đúng máy, ca, thời điểm và người nhận.",
                             "Điều phối cơ giới và kế toán vật tư",
                             _links(("fuel_tickets", group), ("machine_logs", evidence_logs), ("shifts", evidence_shifts)),
                             machine_id=ticket["machine_id"], expected_machine=linked.get("machine_id"),
                             shift_id=ticket["shift_id"], area=ticket["area"], occurred_at=ticket["occurred_at"],
                             declared_l=_out(quantity) if ticket["unit"] == "L" else None,
                             counted_l=_out(quantity) if not issue else None, direction=ticket["direction"],
                             ticket_no=ticket["ticket_no"], copies=len(group), record=ticket["record"]))
    for key in sorted(logs.keys() - known_logs.keys() | overlapping):
        log = logs[key]
        rows.append(_finding(key, "machine_shift_window", "unknown", "Không xác minh được khung giờ của máy.",
                             "Điều phối cơ giới", _links(("machine_logs", [log]))))
    slots = []
    for key, row in sorted(totals.items()):
        volume = row["issued_l"] - row["returned_l"]
        slots.append(dict(row, log_id=key, issued_l=_out(row["issued_l"]), returned_l=_out(row["returned_l"]),
                          net_l=_out(volume) if row["records"] and not row["held_records"] and volume >= 0 else None))
    return dict(rows=rows, summary=dict(issued_l=_out(sum((r["issued_l"] for r in totals.values()), _ZERO)),
                                        returned_l=_out(sum((r["returned_l"] for r in totals.values()), _ZERO)),
                                        held_tickets=sum(r["rule"] == "fuel_ticket" and r["outcome"] != "pass" for r in rows)),
                data=dict(totals_by_machine_shift=slots, consumption_calculated=False))


def _active_label(record, lot, stamp):
    if not stamp or not _matches(record, lot, _LOT):
        return False
    start, end = day(record["effective_from"]), day(record["effective_until"])
    return (start is not None and (record["effective_until"] is None or end is not None and start < end)
            and start <= stamp.date() and (end is None or stamp.date() < end))


def _count_state(counter, lot, window, newest):
    if (not _matches(counter, lot, _LOT_SCOPE) or counter["unit"] != "ea"
            or not _text([counter["counted_by"], counter["record"]]) or counter["confirmed"] is not True):
        return None
    acquired = instant(counter["counted_at"])
    if not _in_window(acquired, window, include_end=True) or newest and acquired < newest:
        return None
    return _qty(counter["quantity"], whole=True)


def _r06(tables, cutoff):
    lots = _ids(tables["lots"])
    lot_names = _index(tables["lots"], "lot_id")
    labels = _index(tables["labels"], "lot_id")
    counts = _index(tables["counts"], "lot_ref")
    movements = _index(tables["movements"], "lot_ref")
    tickets = _index(tables["movements"], "ticket_no", "line_no")
    rows, lots_ok = [], 0
    for key, lot in sorted(lots.items()):
        window = _window(lot, cutoff)
        count = _one(counts[key])
        lot_name = lot["lot_id"] if text(lot["lot_id"]) else key
        subject = lot_name if len(lot_names[lot_name]) <= 1 else f"{lot_name}@{key}"
        issue = []
        opening = _qty(lot["opening_ea"], whole=True) if lot else None
        if not lot or not window or opening is None or lot["complete"] is not True or not text(lot["record"]):
            issue.append("Thiếu tồn đầu, ca hoặc sổ giao nhận đúng lô.")
        balance = opening if opening is not None else _ZERO
        boxes = {"receipt": _ZERO, "return": _ZERO}
        used, label_refs, conversions = set(), [], []
        dated = defaultdict(lambda: _ZERO)
        newest = None
        for move in movements[key]:
            raw_key = (move["ticket_no"], move["line_no"])
            stamp, quantity = instant(move["occurred_at"]), _qty(move["quantity"], whole=True)
            if not _text(raw_key) or not _copies(tickets[raw_key]):
                issue.append("Trùng phiếu có dữ liệu khác hoặc thiếu số dòng chứng từ.")
                continue
            if raw_key in used:
                continue
            used.add(raw_key)
            if (not _matches(move, lot, _LOT_SCOPE) or not _in_window(stamp, window)
                    or quantity in (None, _ZERO) or move["direction"] not in ("receipt", "return")
                    or not _text([move["record"], move["recipient"]]) or move["confirmed"] is not True):
                issue.append("Phiếu thiếu căn cứ hoặc sai mã lô, quy cách, thời điểm hay nơi giao nhận.")
                continue
            newest = max(newest, stamp) if newest else stamp
            if move["unit"] == "box" and move["condition"] == "sealed":
                boxes[move["direction"]] += quantity
                applicable = [r for r in labels[lot_name] if _active_label(r, lot, stamp)]
                label_refs.extend(applicable)
                label = _one(applicable)
                ratio = _qty(label["pieces_per_box"], whole=True) if label else None
                if (not label or ratio in (None, _ZERO) or label["from_unit"] != "box" or label["to_unit"] != "ea"
                        or label["confirmed"] is not True or not text(label["record"])):
                    issue.append("Thiếu một nhãn quy đổi có hiệu lực cho hộp nguyên của lô.")
                    continue
                pieces = quantity*ratio
                if pieces > 10**12:
                    issue.append("Quy đổi vượt giới hạn số lượng của một dòng.")
                    continue
                conversions.append(dict(movement=move["id"], label=label["id"], boxes=_out(quantity),
                                        pieces_per_box=_out(ratio), pieces=_out(pieces)))
            elif move["unit"] == "ea" and move["condition"] in ("opened", "loose"):
                pieces = quantity
            else:
                issue.append("Hộp mở cần số cái đã đếm. Hộp nguyên dùng đơn vị box đúng nhãn.")
                continue
            dated[stamp] += pieces if move["direction"] == "receipt" else -pieces
        for stamp in sorted(dated):
            balance += dated[stamp]
            if balance < 0:
                issue.append("Phiếu trả vượt số cái có căn cứ tại thời điểm giao.")
                break
        counted = _count_state(count, lot, window, newest)
        known_count = _qty(count["quantity"], whole=True) if count and count["unit"] == "ea" else None
        difference = counted-balance if not issue and counted is not None else None
        book = _out(balance) if not issue else None
        if counted is None:
            issue.append("Thiếu phiếu kiểm đếm theo cái, đúng lô và sau giao nhận.")
        outcome = "unknown" if issue else "fail" if difference else "pass"
        lots_ok += outcome == "pass"
        rows.append(_finding(subject, "lot_accessory", outcome,
                             " ".join(dict.fromkeys(issue)) if issue else
                             f"Thực đếm trừ số sổ {difference:+f} cái." if difference else "Số đếm khớp số sổ.",
                             "Đội trưởng cốp pha và thủ kho",
                             _links(("lots", [lot]), ("labels", label_refs), ("movements", movements[key]), ("counts", counts[key])),
                             item_code=lot.get("item_code"), spec=lot.get("spec"), area=lot.get("area"),
                             lot_id=lot_name, lot_ref=key, lot_revision=lot.get("lot_revision"), shift_id=lot.get("shift_id"),
                             received_boxes=_out(boxes["receipt"]), returned_boxes=_out(boxes["return"]),
                             reported_count=_out(_qty(count["quantity"], whole=True)) if count else None,
                             count_unit=count.get("unit"), counted_ea=_out(known_count),
                             book_ea=book, delta_ea=_out(difference), conversions=conversions))
    for table in ("movements", "counts"):
        for row in tables[table]:
            if not text(row["lot_ref"]) or row["lot_ref"] not in lots:
                rows.append(_finding(row["id"], f"accessory_orphan_{table}", "unknown", "Thiếu dòng lô nhận chứng từ.",
                                     "Thủ kho", _links((table, [row]))))
    return dict(rows=rows, summary=dict(lots=len(lots), matched_lots=lots_ok,
                                      held_lots=sum(r["rule"] == "lot_accessory" and r["outcome"] == "unknown" for r in rows),
                                      discrepancies=sum(r["outcome"] == "fail" for r in rows)),
                data=dict(lot_ids=[r["subject"] for r in rows]))


def _wall_openings(openings, wall, surface, rule):
    if rule["method"] == "none":
        return _ZERO, [], ""
    total, seen, refs = _ZERO, set(), []
    threshold = _qty(rule["minimum_m2"]) if rule["method"] == "at_least" else _ZERO
    if threshold is None:
        return None, [], "Quy tắc trừ ô thiếu ngưỡng đã xác nhận."
    for item in openings:
        target = item["applies_to"]
        if (not isinstance(target, list) or not target or len(target) > 3 or not _text(target)
                or not set(target) <= {"build", "A", "B"}):
            return None, [*refs, item], "Ô mở chưa ghi công tác hoặc mặt chịu ảnh hưởng."
        if surface not in target:
            continue
        refs.append(item)
        area = _qty(item["quantity"])
        if (not _matches(item, wall, _WALL) or item["confirmed"] is not True or item["unit"] != "m2"
                or not _text([item["opening_id"], item["record"]]) or item["opening_id"] in seen or area in (None, _ZERO)):
            return None, refs, "Ô mở trùng hoặc khác mã, khu, lần sửa hay đơn vị của đoạn."
        seen.add(item["opening_id"])
        if area >= threshold:
            total += area
    return total, refs, ""


def _wall_link(link, wall, work, copies):
    ids = link["work_ids"] if link else None
    originals = _ids(copies)
    return (_matches(link, wall, _WALL) and isinstance(ids, list) and _text(ids)
            and len(ids) == len(set(ids)) and set(ids) <= originals.keys()
            and {(originals[k]["ticket_no"], originals[k]["line_no"]) for k in ids}
            == {(row["ticket_no"], row["line_no"]) for row in work}
            and link["stage"] == work[0]["stage"] and text(link["record"]) and link["confirmed"] is True
            and all(row["work_day"] == link["work_day"] and row["shift_id"] == link["shift_id"] for row in work))


def _wall_work(group, wall, links, openings, rules, tickets, cutoff):
    issues, link_refs, amounts, evidence, inputs = [], [], [], [], []
    active, taken = [], set()
    for item in group:
        key = (item["ticket_no"], item["line_no"])
        if not _text(key) or not _copies(tickets[key]):
            issues.append("Phiếu tổ trùng nhưng khác nội dung hoặc thiếu số dòng.")
        elif key not in taken:
            active.append(item)
            taken.add(key)
    if not active:
        return None, issues, link_refs, evidence, inputs
    first = active[0]
    activity, face = first["activity"], first["face"]
    surface = "build" if activity == "build" else face
    if len(active) > 1:
        matches = [line for line in links if line["stage"] == first["stage"]]
        if (activity != "build" or len({item["room"] for item in active if text(item["room"])}) != len(active)
                or not _wall_link(_one(matches), wall, active, group)):
            issues.append("Thiếu liên kết xác nhận các phiếu thuộc cùng đoạn xây hoặc mặt trát bị kê lặp.")
        link_refs.extend(matches)
    for item in active:
        gross, work_day = _qty(item["gross_m2"]), day(item["work_day"])
        rule = rules.get(item["rule_id"], {}) if text(item["rule_id"]) else {}
        if rule:
            evidence.append(rule)
        room_ok = (wall and item["room"] in (wall["room_a"], wall["room_b"]) if activity == "build" else
                   wall and item["room"] == wall["room_a" if face == "A" else "room_b"])
        if (not _matches(item, wall, _WALL) or not room_ok
                or not _text([item["room"], item["shift_id"], item["record"]]) or work_day is None or work_day > cutoff
                or item["confirmed"] is not True or gross is None or item["unit"] != "m2"
                or item["openings_complete"] is not True):
            issues.append("Phiếu tổ sai phòng, mặt, ngày, lần sửa hoặc chưa đủ số đo m².")
        elif (not rule or rule["activity"] != activity or rule["unit"] != "m2"
              or rule["drawing_revision"] != item["drawing_revision"] or not text(rule["record"])
              or rule["confirmed"] is not True or rule["method"] not in ("all", "none", "at_least")):
            issues.append("Thiếu quy tắc trừ ô đúng công tác và lần sửa.")
        else:
            deduction, used, note = _wall_openings(openings, wall, surface, rule)
            inputs.extend(used)
            if note or deduction is None or deduction > gross:
                issues.append(note or "Tổng ô mở vượt diện tích gộp.")
            else:
                amounts.append((gross, deduction, item["rule_id"]))
    if len(set(amounts)) > 1:
        issues.append("Hai phiếu xây xác nhận khác số đo hoặc cách trừ ô. Giữ đoạn để kiểm.")
    value = amounts[0][0]-amounts[0][1] if amounts and not issues else None
    return value, issues, link_refs, evidence, inputs


def _r07(tables, cutoff):
    walls = _index(tables["walls"], "wall_id")
    links = _index(tables["wall_links"], "wall_id")
    openings = _index(tables["openings"], "wall_id")
    work = _index(tables["work"], "wall_id")
    rates = _ids(tables["rules"])
    tickets = _index(tables["work"], "ticket_no", "line_no")
    rows, total = [], defaultdict(lambda: _ZERO)
    for key in sorted(walls.keys() | work.keys()):
        wall = _one(walls[key])
        if wall and (not _text([wall["room_a"], wall["room_b"], wall["record"]]) or wall["room_a"] == wall["room_b"]
                     or wall["confirmed"] is not True):
            wall = {}
        groups = defaultdict(list)
        for item in work[key]:
            if (item["stage"] in ("new", "rework") and
                    (item["activity"] == "build" and item["face"] is None
                     or item["activity"] == "plaster" and item["face"] in ("A", "B"))):
                groups[item["activity"], item["face"], item["stage"]].append(item)
            else:
                rows.append(_finding(item["id"], "masonry_work_type", "unknown", "Sai công tác, mã mặt hoặc loại việc.",
                                     "Đội trưởng xây trát", _links(("work", [item]))))
        for (activity, face, stage), records in groups.items():
            value, issues, mapping, used_rules, used_openings = _wall_work(
                records, wall, links[key], openings[key], rates, tickets, cutoff)
            subject = key if activity == "build" else f"{key}-{face}"
            rule = f"masonry_{activity}_{stage}"
            if value is not None:
                total[activity, stage] += value
            rows.append(_finding(subject, rule, "unknown" if issues else "pass",
                                 " ".join(dict.fromkeys(issues)) or "Đã kiểm riêng phạm vi và phần trừ ô của dòng.",
                                 "Đội trưởng xây trát, kỹ sư thi công và QS",
                                 _links(("walls", walls[key]), ("work", records), ("wall_links", mapping),
                                        ("rules", used_rules), ("openings", used_openings)),
                                 wall_id=key, area=wall.get("area"), face=face, activity=activity, stage=stage,
                                 drawing_revision=wall.get("drawing_revision"), unit="m2", net_m2=_out(value),
                                 reported_gross_m2=[_out(_qty(item["gross_m2"])) for item in records]))
    for item in tables["work"]:
        if not text(item["wall_id"]):
            rows.append(_finding(item["id"], "masonry_unlinked", "unknown", "Phiếu tổ thiếu mã đoạn vật lý.",
                                 "Đội trưởng xây trát", _links(("work", [item]))))
    return dict(rows=rows, summary=dict(build_m2=_out(total.get(("build", "new"))),
                        plaster_m2=_out(total.get(("plaster", "new"))),
                        rework_build_m2=_out(total.get(("build", "rework"))),
                        rework_plaster_m2=_out(total.get(("plaster", "rework"))),
                        held_build=sum(row.get("activity") == "build" and row["outcome"] != "pass" for row in rows),
                        held_rows=sum(row["outcome"] != "pass" for row in rows)),
                data=dict(unit="m2", counted_separately=["build", "plaster", "rework"]))


def review(code, header, tables):
    check(code in _TABLES and isinstance(header, dict) and isinstance(tables, dict)
          and tables.keys() == _TABLES[code].keys(), "TRADE_QUANTITIES_INPUT")
    cutoff = day(header.get("as_of"))
    check(cutoff is not None, "TRADE_QUANTITIES_CUTOFF")
    for name, fields in _TABLES[code].items():
        seen = set()
        rows = tables[name]
        check(isinstance(rows, list) and len(rows) <= 256, "TRADE_QUANTITIES_LIMIT")
        for row in rows:
            check(isinstance(row, dict) and {"id", *fields.split()} <= row.keys(), "TRADE_QUANTITIES_FIELDS")
            valid_id(row["id"])
            check(row["id"] not in seen, "TRADE_QUANTITIES_DUPLICATE_ID")
            seen.add(row["id"])
    result = {"R05": _r05, "R06": _r06, "R07": _r07}[code](tables, cutoff)
    check(result["rows"], "TRADE_QUANTITIES_NO_ROWS")
    return result
