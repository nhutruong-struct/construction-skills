"""Compare machine time and ticket quantities without inferring operating permission."""

from collections import Counter
from itertools import combinations

from servers.onboarding_schema import obj, pick
from servers.package_common import FLAG, KEY, TEXT, array, document, group, nullable, row
from servers.shift_common import BASE, LINE, QTY, STAMP, identity, json_number, number, ready, same, scoped, stamp


_INTERVAL = obj(**LINE, machine_id=KEY, area=KEY, start_at=STAMP, end_at=STAMP,
                kind=pick("work", "wait", "maintenance"))
_TICKET = obj(**LINE, machine_id=KEY, area=KEY, ticket_id=KEY, line_id=KEY, occurred_at=STAMP,
              quantity=nullable(QTY), unit=pick("trip", "turn", "m3"), confirmed_by=nullable(TEXT))
SCHEMA = document("equipment-shift-v1", **BASE, role_id=pick("vn-equipment-operator"), machine_id=KEY, area=KEY,
                  start_at=STAMP, end_at=STAMP, machine_source=obj(**LINE),
                  meter_start=nullable(QTY), meter_end=nullable(QTY), meter_unit=pick("h", "km", "cycle"),
                  safety_alert=FLAG, mechanic_contact=TEXT, safety_contact=TEXT,
                  intervals=array(_INTERVAL, 1024), output=array(_TICKET, 2048))


def _hours(seconds):
    return json_number(number(seconds) / 3600)


def _timeline(doc, source, start, end):
    notes, intervals = [], []
    bad = 0
    for key, entries in group(doc["intervals"], lambda item: item["row_id"]).items():
        event = same(entries)
        if (event is None or not source.link(event) or event["area"] != doc["area"]
                or event["machine_id"] != doc["machine_id"]):
            notes.append(row(key, "EQUIPMENT_INTERVAL_SOURCE", "unknown", "Khoảng ca trùng mã, sai máy, vị trí hoặc nguồn.",
                             originals=entries, recipient=doc["mechanic_contact"]))
            bad += 1
            continue
        left, right = stamp(event["start_at"]), stamp(event["end_at"])
        if not start <= left < right <= end:
            notes.append(row(key, "EQUIPMENT_INTERVAL_RANGE", "fail", "Khoảng thời gian phải dương và nằm trong ca máy.",
                             original=event, recipient=doc["mechanic_contact"]))
            bad += 1
            continue
        intervals.append((left, right, event))
    overlap = set()
    for (left, right, event), (a, b, other) in combinations(intervals, 2):
        if left < b and a < right:
            overlap.update((event["row_id"], other["row_id"]))
    seconds = Counter()
    for left, right, event in intervals:
        key = event["row_id"]
        if key in overlap:
            notes.append(row(key, "EQUIPMENT_INTERVAL_OVERLAP", "fail", "Khoảng thời gian trùng với dòng khác trong nhật trình.",
                             original=event, recipient=doc["mechanic_contact"]))
        else:
            duration = (right - left).total_seconds()
            seconds[event["kind"]] += number(duration)
            notes.append(row(key, "EQUIPMENT_INTERVAL", "pass", "Khoảng giờ khớp máy và thời gian của ca.",
                             hours=_hours(duration), original=event, recipient=doc["mechanic_contact"]))
    uncovered = number((end - start).total_seconds()) - sum(seconds.values())
    if uncovered > 0:
        notes.append(row(doc["machine_id"], "EQUIPMENT_UNVERIFIED_TIME", "unknown", "Còn khoảng thời gian chưa thể phân loại.",
                         hours=_hours(uncovered), recipient=doc["mechanic_contact"]))
    return notes, seconds, bad, len(overlap), uncovered


def _tickets(doc, source, start, end):
    totals, bad, notes = Counter(), Counter(), []
    duplicates, invalid_groups = 0, 0
    rows = doc["output"]
    conflict = {key for key, copies in group(rows, lambda item: item["row_id"]).items() if same(copies) is None}
    for (ticket_id, line_id), entries in group(rows, lambda item: (item["ticket_id"], item["line_id"])).items():
        ticket = same(entries)
        if (ticket is None or any(item["row_id"] in conflict for item in entries) or not source.link(ticket)
                or ticket["machine_id"] != doc["machine_id"] or ticket["area"] != doc["area"]
                or ticket["confirmed_by"] is None or ticket["quantity"] is None
                or not start <= stamp(ticket["occurred_at"]) <= end
                or (ticket["unit"] != "m3" and ticket["quantity"] % 1 != 0)):
            bad.update({item["unit"] for item in entries})
            invalid_groups += 1
            notes.append(row(ticket_id, "EQUIPMENT_TICKET", "unknown", source.explanation(entries[0]) or
                             "Phiếu thiếu căn cứ, trùng mã, sai máy, phạm vi, giờ hoặc đơn vị.",
                             line_id=line_id, state="CHO", originals=entries, recipient=doc["mechanic_contact"]))
        else:
            duplicates += len(entries) - 1
            totals[ticket["unit"]] += number(ticket["quantity"])
            notes.append(row(ticket_id, "EQUIPMENT_TICKET", "pass", "Đối chiếu lượng ghi trực tiếp trên phiếu theo đơn vị gốc.",
                             line_id=line_id, original=ticket, recipient=doc["mechanic_contact"]))
    return notes, totals, bad, duplicates, invalid_groups


def review(doc, source_id, ctx):
    source = ready(doc, SCHEMA, source_id, ctx)
    start, end = stamp(doc["start_at"]), stamp(doc["end_at"])
    machine = doc["machine_id"]
    # work_day and as_of share the local calendar of the shift's starting offset.
    try:
        closing_day = end.astimezone(start.tzinfo).date().isoformat()
    except OverflowError:
        closing_day = None
    if (not scoped(doc, doc) or not source.link(doc["machine_source"]) or not start < end
            or start.date().isoformat() != doc["work_day"] or not closing_day or closing_day > doc["as_of"]):
        return dict(rows=[row(machine, "EQUIPMENT_SHIFT_SOURCE", "unknown", "Chưa xác minh được máy, phạm vi, thời điểm chốt hoặc phiếu ca.",
                              source=identity(doc["machine_source"]), recipient=doc["mechanic_contact"])],
                    summary=dict(shift_hours=None, work_hours=None, wait_hours=None, maintenance_hours=None, meter_delta=None,
                                 trips=None, volume_m3=None, time_complete=False, safety_alert=doc["safety_alert"]),
                    data=dict(source_checks=source.report(), status="hold", machine_id=machine))
    notes, seconds, bad, overlap, uncovered = _timeline(doc, source, start, end)
    ticket_rows, totals, bad_units, duplicates, invalid_groups = _tickets(doc, source, start, end)
    notes.extend(ticket_rows)
    opening, ending = number(doc["meter_start"]), number(doc["meter_end"])
    meter = None if opening is None or ending is None or ending < opening else ending - opening
    notes.append(row(machine, "EQUIPMENT_METER", "unknown" if meter is None else "pass",
                     "Chỉ số thiếu hoặc giảm. Chuyển cơ giới xác minh đồng hồ và lần đọc." if meter is None else
                     "Ghi chênh lệch chỉ số theo đơn vị đồng hồ của máy.", opening=doc["meter_start"], closing=doc["meter_end"],
                     difference=json_number(meter), unit=doc["meter_unit"], recipient=doc["mechanic_contact"]))
    if doc["safety_alert"]:
        notes.append(row(machine, "EQUIPMENT_SAFETY", "fail", "Có ghi nhận bất thường. Chuyển cơ giới và HSE xử lý.",
                         recipient=doc["safety_contact"], copied_to=doc["mechanic_contact"]))
    complete = not (bad or overlap or uncovered)
    def quantity(unit):
        return json_number(totals[unit]) if unit in totals and unit not in bad_units else None

    summary = dict(shift_hours=_hours((end - start).total_seconds()), work_hours=_hours(seconds["work"]) if complete else None,
                   wait_hours=_hours(seconds["wait"]) if complete else None,
                   maintenance_hours=_hours(seconds["maintenance"]) if complete else None,
                   time_complete=complete, unverified_hours=_hours(uncovered), overlapping_intervals=overlap,
                   meter_delta=json_number(meter), trips=quantity("trip"), turns=quantity("turn"), volume_m3=quantity("m3"),
                   duplicate_tickets=duplicates, invalid_ticket_groups=invalid_groups, safety_alert=doc["safety_alert"])
    return dict(rows=notes, summary=summary, data=dict(source_checks=source.report(), status="hold" if doc["safety_alert"] or not complete or meter is None or invalid_groups else "draft",
                machine_id=machine, scope=doc["scope"], machine_source=doc["machine_source"],
                known_hours={key: _hours(value) for key, value in seconds.items()}, ticket_totals={k: json_number(v) for k, v in totals.items()}))
