"""Read two status-date extracts and materialize one checked ledger for pc_review."""
from collections import defaultdict
from decimal import Decimal

from servers import pc_review as pc
from servers.pc_sources import HEADERS, SCOPE, WORK, count, day, label, number, scope_of
from servers.storage import check, encode, valid_id


_LEDGER = {"plan": ("pc-plan", "PlanByDay"), "diary": ("pc-diary", "Progress"),
           "acceptance": ("pc-qa", "Accepted")}
_MEASURES = ("planned", "actual", "accepted", "rework")
_METRICS = (*_MEASURES, "remaining", "pending", "shortfall", "actual_hours", "productivity",
            "required_hours", *(part + field for field in _MEASURES for part in ("opening_", "period_")),
            *(field + part for field in _MEASURES for part in ("_adjustment", "_change")))
_TARGET = "Kỹ sư tiến độ và QS"
_ORDER = {"periods": {*SCOPE, "history", "checkpoint", "previous", "previous_revision"},
          "tasks": {*HEADERS["Tasks"], "CalendarRevision", "BOQ", "Unit", "Approved", *_MEASURES},
          "hours": {*HEADERS["Assignments"], "Capacity", "HourUnit"},
          "uid_map": {"from_uid", "to_uid", "from_export", "to_export", "confirmed_by"},
          **{k: set(HEADERS[name]) for k, (_, name) in _LEDGER.items()}}
for _name in ("tasks", "hours", *_LEDGER):
    _ORDER[_name].update({"period", "export"})
for _name in ("diary", "acceptance"):
    _ORDER[_name].update({"replaces", "confirmed_by"})


def _fields(row, keys):
    return {k: row[k] for k in keys if k in row}


def _packet(period, table, rows):
    packet = dict(scope=_fields(period, sorted(SCOPE)), table=table, rows=rows)
    if table in ("PlanByDay", "Progress", "Accepted"):
        packet["history_mode"] = "full"
    return packet


def _inputs(period, task, values):
    result = {"pc-tasks": _packet(period, "Tasks", [_fields(task, HEADERS["Tasks"])]),
              "pc-boq": _packet(period, "Quantities", [_fields(task, HEADERS["Quantities"])])}
    for key, (name, table) in _LEDGER.items():
        result[name] = _packet(period, table, [_fields(r, HEADERS[table]) for r in values[key].values()])
    return result


def _append(target, packets):
    for key, packet in packets.items():
        if key in target:
            target[key]["rows"].extend(packet["rows"])
        else:
            target[key] = packet


def _replay(packets, *, labor=False):
    """Apply the same cutoff, shift, cumulative acceptance and hours rules as the next commands."""
    assets = dict(packets)

    class Reader:
        @staticmethod
        def json(key):
            return assets[key]

    assets["schedule"] = pc.review(pc.IMPORT, dict(source_id="pc-tasks"), Reader())
    check(all(row["outcome"] == "pass" for row in assets["schedule"]["rows"]), "PERIOD_TASK")
    assets["progress"] = pc.review(pc.PROGRESS, dict(
        schedule_id="schedule", plan_by_day_id="pc-plan", boq_links_id="pc-boq",
        daily_id="pc-diary", accepted_id="pc-qa"), Reader())
    progress = assets["progress"]
    check(not any(row["outcome"] in ("fail", "unknown") for row in progress["rows"]), "PERIOD_BALANCE")
    if labor:
        return pc.review(pc.LABOR, dict(schedule_id="schedule", progress_id="progress",
                         resources_id="pc-resources", assignments_id="pc-hours"), Reader())["data"]["lines"]
    return progress["summary"]


def _finding(subject, rule, links, detail, outcome="pass", recipient=_TARGET, **fields):
    return dict(subject=subject, rule=rule, outcome=outcome, links=links,
                recipient=recipient, detail=detail, **fields)


def _periods(header, tables):
    check(isinstance(header, dict) and {"as_of", "scope", "project"} <= header.keys()
          and isinstance(tables, dict) and tables.keys() == _ORDER.keys(), "PERIOD_TABLES")
    for source, values in tables.items():
        check(isinstance(values, list) and len(values) <= 3000, "PERIOD_SIZE")
        seen = set()
        for r in values:
            check(isinstance(r, dict) and r.keys() <= _ORDER[source] | {"id"}
                  and all(v is None or type(v) in (str, int, float, bool) for v in r.values()), "PERIOD_COLUMNS")
            valid_id(r.get("id"))
            check(r["id"] not in seen, "PERIOD_ROW_ID")
            seen.add(r["id"])
    check(len(tables["periods"]) == 2, "PERIOD_PAIR")
    for p in tables["periods"]:
        scope = scope_of(dict(scope=_fields(p, SCOPE)))
        check(scope["project"] == header["project"], "PERIOD_PROJECT")
        check(p.get("history") in ("full", "delta", "unknown", None), "PERIOD_HISTORY")
    old, new = sorted(tables["periods"], key=lambda p: p["as_of"])
    check(old["as_of"] < new["period_start"] <= new["as_of"] <= day(header["as_of"])
          and old["revision"] != new["revision"], "PERIOD_ORDER")
    return old, new


def _link(old, new, before, task, mappings):
    check(old.get("history") == "full" and old.get("checkpoint")
          and label(old["checkpoint"]) == new.get("previous") and old["revision"] == new.get("previous_revision")
          and new.get("history") in ("full", "delta"), "PERIOD_CHECKPOINT")
    check(old["baseline_id"] and old["baseline_id"] == new["baseline_id"]
          and all(day(before.get(k)) == task.get(k) for k in ("BLStart", "BLFinish")), "PERIOD_BASELINE")
    check(old["utc_offset"] == new["utc_offset"] and all(
        label(before.get(k)) == task.get(k) for k in ("CalendarUID", "CalendarRevision")), "PERIOD_CALENDAR")
    check(all(label(before.get(k)) == task.get(k) for k in ("Area", "BOQ", "Unit", "WBS"))
          and number(before.get("Approved")) == number(task.get("Approved")) > 0
          and before.get("ActualStart") == task.get("ActualStart"), "PERIOD_SCOPE")
    first, last = label(before.get("TaskUID")), label(task.get("TaskUID"))
    if first != last or mappings:
        check(len(mappings) == 1, "PERIOD_MAP")
        mapping = mappings[0]
        check(mapping.get("from_uid") == first and mapping.get("to_uid") == last
              and mapping.get("from_export") == old["revision"] and mapping.get("to_export") == new["revision"]
              and label(mapping.get("confirmed_by")), "PERIOD_MAP")


def _slot(source, row):
    if source == "plan":
        return day(row.get("Day")), label(row.get("Shift"))
    return label(row.get({"diary": "Ticket", "acceptance": "Record", "hours": "AssignmentUID"}[source]))


def _ledger(period, task, records, conflicts):
    values = {s: {} for s in _LEDGER}
    shifts = set()
    for source in values:
        for r in records[source]:
            check(all(label(r.get(k)) == task.get(k) for k in WORK)
                  and r.get("export") == period["revision"], "PERIOD_SOURCE")
            check(day(r.get("Day")) <= period["as_of"], "PERIOD_DATE")
            slot = _slot(source, r)
            check((source, slot) not in conflicts, "PERIOD_DUPLICATE")
            check(slot not in values[source], "PERIOD_DUPLICATE")
            if source != "plan":
                check(r.get("Mode") == "delta" and label(r.get("Revision")), "PERIOD_MODE")
            if source == "diary":
                shift = _slot("plan", r)
                check(shift not in shifts, "PERIOD_DUPLICATE")
                shifts.add(shift)
                check(number(r.get("Gross")) >= number(r.get("Rework")), "PERIOD_REWORK")
            else:
                number(r.get("Accepted" if source == "acceptance" else "Planned"))
            values[source][slot] = r
    return values


def _new_work(values, start, previous):
    slots = {_slot("plan", r) for r in values["diary"].values() if r["Day"] >= start}
    check(slots and slots == {slot for slot in values["plan"] if slot[0] >= start}, "PERIOD_SHIFTS")
    for source in ("diary", "acceptance"):
        keys = {key for key, row in values[source].items() if row["Day"] >= start}
        check(keys and not keys.intersection(_slot(source, row) for row in previous[source]), "PERIOD_DATE")

    def total(source, key):
        return sum((number(r[key]) for r in values[source].values() if r["Day"] >= start), Decimal())

    rework = total("diary", "Rework")
    return dict(period_planned=total("plan", "Planned"), period_actual=total("diary", "Gross") - rework,
                period_accepted=total("acceptance", "Accepted"), period_rework=rework)


class _Unconfirmed(Exception):
    pass


def _quantity(source, row):
    if source == "diary":
        return number(row["Gross"]) - number(row["Rework"])
    return number(row["Accepted"])


def _merge(before, current, period, uid, changes):
    merged = {}
    for source, (_, table) in _LEDGER.items():
        # Both historical exports and corrections must refer to the very same dated work.
        prior = {k: dict(r, TaskUID=uid) for k, r in before[source].items()}
        latest = current[source]
        if period["history"] == "full":
            check(prior.keys() <= latest.keys(), "PERIOD_INCOMPLETE")
        for key, row in latest.items():
            if key not in prior:
                check(row["Day"] >= period["period_start"] and not row.get("replaces"), "PERIOD_DATE")
                continue
            old = prior[key]
            if _fields(old, HEADERS[table]) == _fields(row, HEADERS[table]) and not row.get("replaces"):
                continue
            check(source != "plan", "PERIOD_BASELINE")
            if not (old["Revision"] != row["Revision"] and row.get("replaces") == f"{key}@{old['Revision']}"
                    and row.get("confirmed_by") and label(row["confirmed_by"])
                    and row["Day"] == old["Day"] and row.get("Shift") == old.get("Shift")):
                raise _Unconfirmed(source, key)
            changes.append(dict(source=source, document=key, old_revision=old["Revision"],
                                revision=row["Revision"], confirmed_by=row["confirmed_by"],
                                unit=row["Unit"], previous=_quantity(source, old), current=_quantity(source, row),
                                adjustment=_quantity(source, row)-_quantity(source, old),
                                links=[[source, old["id"]], [source, row["id"]]]))
        merged[source] = {**prior, **latest}
    return merged


def _index(tables, periods):
    groups, owners = defaultdict(lambda: defaultdict(list)), defaultdict(set)
    versions = {p["id"]: p["revision"] for p in periods}
    repeats = []
    for source in ("tasks", *_LEDGER, "hours", "uid_map"):
        seen = {}
        for r in tables[source]:
            signature = encode({k: v for k, v in r.items() if k != "id"})
            if signature in seen:
                repeats.append([[source, seen[signature]], [source, r["id"]]])
                continue
            seen[signature] = r["id"]
            if source == "uid_map":
                groups[None]["uid_map"].append(r)
                continue
            version, boq = label(r.get("period")), label(r.get("BOQ"))
            check(version in versions, "PERIOD_UNKNOWN_EXPORT")
            groups[version, boq][source].append(r)
            if source == "tasks":
                owners[(version, label(r.get("TaskUID")))].add(boq)
            elif source != "plan":
                owners[source, _slot(source, r)].add(boq)
    return groups, {key for key, keys in owners.items() if len(keys) > 1}, repeats


def _hours(records, task, period, conflicts):
    hours, resources = [], {}
    for r in records:
        check(all(r.get(k) == task[k] for k in WORK) and r.get("export") == period["revision"]
              and r.get("HourUnit") == "h" and period["period_start"] <= day(r.get("Day")) <= period["as_of"]
              and ("hours", _slot("hours", r)) not in conflicts, "PERIOD_HOURS")
        uid, capacity = label(r.get("ResourceUID")), count(r.get("Capacity"), minimum=1)
        check(resources.setdefault(uid, capacity) == capacity, "PERIOD_RESOURCE")
        hours.append(_fields(r, HEADERS["Assignments"]))
    return hours, resources


_REASONS = {
    "PERIOD_MAP": "Cần bảng nối UID một đối một đã xác nhận cho đúng hai lần xuất.",
    "PERIOD_BASELINE": "Đường cơ sở hoặc kế hoạch cũ đã đổi. Chưa so sai lệch trên hai cơ sở khác nhau.",
    "PERIOD_CHECKPOINT": "Thiếu bản chốt đã xác nhận hoặc chưa rõ bộ này là toàn lịch sử hay phát sinh.",
    "PERIOD_SCOPE": "Phạm vi, đơn vị, WBS, ngày bắt đầu hoặc khối lượng được giao không còn khớp.",
    "PERIOD_CALENDAR": "Kiểm lại mã lịch, lần sửa lịch và múi giờ của hai kỳ.",
    "PERIOD_INCOMPLETE": "Bộ toàn lịch sử vẫn thiếu chứng từ đã có ở kỳ trước.",
    "PERIOD_DUPLICATE": "Có nhiều dòng khác nhau cùng khóa. Kiểm lại phiên bản và nơi nhận.",
    "PERIOD_OPENING": "Thiếu công việc kỳ trước hoặc số đầu kỳ không khớp chứng từ đã chốt.",
    "PERIOD_SOURCE": "Kiểm mã việc, BOQ, vị trí, đơn vị và lần xuất của từng nguồn.",
    "PERIOD_DATE": "Có chứng từ ngoài ngày chốt hoặc không xác định được kỳ phát sinh.",
    "PERIOD_SHIFTS": "Kiểm phiếu sản lượng và kế hoạch theo từng ngày, ca của kỳ này.",
}


def review(code, header, tables):
    check(code == "R18", "PERIOD_PROFILE")
    old, new = _periods(header, tables)
    groups, conflicts, repeats = _index(tables, (old, new))
    mappings = groups.pop(None, {}).get("uid_map", [])
    keys = sorted({k for _, k in groups})
    check(keys, "PERIOD_NO_WORK")
    rows, lines, changes = [], [], []
    opening, closing, hour_rows, resources = {}, {}, [], {}
    approved, unavailable = {}, set()
    for boq in keys:
        start, finish = groups[old["id"], boq], groups[new["id"], boq]
        links = [["periods", old["id"]], ["periods", new["id"]]]
        links.extend([k, r["id"]] for group in (start, finish) for k, records in group.items() for r in records)
        line = dict.fromkeys(_METRICS)
        line.update(BOQ=boq, ready=False, hours_ready=False)
        lines.append(line)
        try:
            check(len(finish["tasks"]) == 1, "PERIOD_SCOPE")
            task = finish["tasks"][0]
            uid = label(task.get("TaskUID"))
            check(task.get("Area") == header["scope"] and task.get("export") == new["revision"]
                  and (new["id"], uid) not in conflicts, "PERIOD_SOURCE")
            check(label(task.get("Unit")).casefold() not in ("h", "min", "giờ", "giờ công", "ca máy"),
                  "PERIOD_SCOPE")
            line.update(_fields(task, WORK))
            current = _ledger(new, task, finish, conflicts)
            period_work = _new_work(current, new["period_start"], start)
            check(max(period_work["period_" + field] for field in ("planned", "actual", "accepted"))
                  <= number(task.get("Approved")), "PERIOD_SCOPE")
            line.update(period_work)
            check(len(start["tasks"]) == 1, "PERIOD_OPENING")
            before = start["tasks"][0]
            check(not start["hours"] and before.get("export") == old["revision"]
                  and (old["id"], label(before.get("TaskUID"))) not in conflicts, "PERIOD_SOURCE")
            matched = [m for m in mappings if m.get("from_uid") == before["TaskUID"] or m.get("to_uid") == uid]
            links.extend(["uid_map", m["id"]] for m in matched)
            _link(old, new, before, task, matched)
            prior = _ledger(old, before, start, conflicts)
            packets = _inputs(old, before, prior)
            balance = _replay(packets)
            check(all(number(before.get(k)) == number(balance[k]) for k in _MEASURES), "PERIOD_OPENING")
            line.update({"opening_" + k: balance[k] for k in _MEASURES})
            _append(opening, packets)
            replacements = []
            merged = _merge(prior, current, new, uid, replacements)
            packets = _inputs(new, task, merged)
            totals = _replay(packets)
            for k in _MEASURES:
                change = number(totals[k]) - number(balance[k])
                line[k + "_change"] = change
                line[k + "_adjustment"] = change - line["period_" + k]
            line.update(_fields(totals, (*_MEASURES, "pending", "remaining", "shortfall")))
            line["ready"] = True
            changes.extend(replacements)
            _append(closing, packets)
            approved[boq] = (line, links)
            for key, r in merged["diary"].items():
                evidence = [["diary", r["id"]]]
                if key in prior["diary"] and key in current["diary"]:
                    evidence.insert(0, ["diary", prior["diary"][key]["id"]])
                rows.append(_finding(key, "ticket", evidence, "Đã đối chiếu đúng phiếu và lần sửa.",
                                     revision=r["Revision"], quantity=_quantity("diary", r),
                                     unit=r["Unit"], BOQ=boq))
            rows.append(_finding(boq, "balance", links, "Đã tách đầu kỳ, phát sinh và điều chỉnh hồi tố.",
                                 **_fields(line, (*_MEASURES, "actual_adjustment", "remaining", "pending", "Unit"))))
            try:
                hours, pool = _hours(finish["hours"], task, new, conflicts)
            except ValueError:
                unavailable.update(r.get("ResourceUID") for r in finish["hours"])
                hours, pool = [], {}
            for crew, capacity in pool.items():
                if resources.setdefault(crew, capacity) != capacity:
                    unavailable.add(crew)
            hour_rows.extend(hours)
        except _Unconfirmed as exc:
            source, key = exc.args
            rows.append(_finding(key, source + "_replacement", links,
                                 "Không xác nhận được chứng từ gốc, lần sửa hoặc biên bản thay thế.", "unknown"))
            rows.append(_finding(boq, "current", links, "Đã tách phát sinh kỳ này, chưa lập lũy kế.",
                                 period_actual=line["period_actual"], period_accepted=line["period_accepted"]))
        except ValueError as exc:
            detail = _REASONS.get(str(exc), "Kiểm chứng từ, lịch, ca làm, khối lượng và lũy kế nghiệm thu.")
            rows.append(_finding(boq, "balance", links, detail, "unknown", issue=str(exc)))
        check(len(links) <= 500, "PERIOD_SPLIT_SCOPE")

    schedule = {}
    if closing:
        # A crew with a held assignment could still be occupied at another front.
        unavailable.update(r.get("ResourceUID") for r in tables["hours"] if r.get("BOQ") not in approved)
        closing["pc-hours"] = _packet(new, "Assignments", [r for r in hour_rows
                                                          if r["ResourceUID"] not in unavailable])
        closing["pc-resources"] = _packet(new, "Resources", [dict(ResourceUID=k, Capacity=v)
                                                            for k, v in resources.items()])
        for result in _replay(closing, labor=True):
            boq = result["BOQ"]
            line, links = approved[boq]
            line.update(_fields(result, ("actual_hours", "productivity", "required_hours")))
            measured = line["productivity"] is not None
            line["hours_ready"] = measured
            rows.append(_finding(boq, "hours", links,
                                 "Đã ghép giờ công với sản lượng mới trong kỳ." if measured else
                                 "Kiểm lại giờ công, ca, phần làm lại và giới hạn tổ trước khi dự báo.",
                                 "pass" if measured else "unknown", "Chỉ huy trưởng và kỹ sư tiến độ",
                                 actual_hours=line["actual_hours"], productivity=line["productivity"]))
        schedule = {key: closing.pop(key) for key in ("pc-tasks", "pc-hours", "pc-resources")}
    summary = dict(work_items=len(lines), reconciled=len(approved), held=len(lines)-len(approved),
                   hours_held=sum(not row["hours_ready"] for row in lines),
                   corrections=len(changes), repeated=len(repeats), history=new.get("history"))
    if len(lines) == 1:
        summary.update(_fields(lines[0], _METRICS), unit=lines[0].get("Unit"))
    return pc._json(dict(rows=rows, summary=summary, data=dict(
        lines=lines, corrections=changes, duplicates=repeats, opening_inputs=opening,
        progress_inputs=closing, schedule_inputs=schedule)))
