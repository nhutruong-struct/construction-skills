"""Compare production, documentary coverage and crew time for one scoped shift."""

from collections import Counter
from itertools import combinations

from servers.onboarding_schema import obj, pick
from servers.package_common import DAY, FLAG, KEY, TEXT, array, document, group, nullable, overdue, row
from servers.shift_common import BASE, LINE, QTY, STAMP, UNIT, identity, json_number, number, ready, same, scoped, stamp, unique_rows


_WORK = obj(**LINE, task_id=KEY, wbs=nullable(KEY), TaskUID=nullable(KEY), area=KEY, crew_id=KEY,
            scope_ids=array(KEY, 128, distinct=True), unit=UNIT, planned=nullable(QTY), reported=nullable(QTY),
            rework=nullable(QTY), includes_rework=nullable(FLAG), recipient=TEXT)
_TASK = obj(**LINE, task_id=KEY, wbs=KEY, TaskUID=nullable(KEY), area=KEY, unit=UNIT, effective_on=DAY)
_QA = obj(**LINE, work_row_id=KEY, qa_row_id=KEY, record_id=KEY, task_id=KEY, area=KEY, unit=UNIT,
          scope_ids=array(KEY, 128, 1, distinct=True), documented=nullable(QTY), accepted=nullable(QTY),
          conclusion=pick("accepted", "partial", "rejected", "recorded"), checked_on=DAY)
_LABOR = obj(**LINE, person_id=KEY, crew_id=KEY, area=KEY, start=STAMP, end=STAMP)
_BLOCKER = obj(**LINE, task_id=KEY, area=KEY, location=TEXT, issue=TEXT, recipient=TEXT,
               due=nullable(DAY), status=pick("open", "cleared"))
SCHEMA = document("site-output-v1", **BASE, role_id=pick("vn-foreman", "vn-site-engineer"),
                  construction_contact=TEXT, qa_contact=TEXT, shift_start=nullable(STAMP), shift_end=nullable(STAMP),
                  task_map=array(_TASK, 1024), work=array(_WORK, 1024, 1), inspections=array(_QA, 2048),
                  labor=array(_LABOR, 2048), blockers=array(_BLOCKER, 512))


def _work_overlaps(items, mapping):
    conflicts = set()
    for entries in group(items, lambda item: item["area"]).values():
        coverage = []
        for item in entries:
            task = same(mapping.get((item["task_id"], item["area"], item["unit"]), [])) or item
            coverage.append((item["row_id"], item["task_id"], task["wbs"], task["TaskUID"], set(item["scope_ids"])))
        for (a, task_a, wbs_a, uid_a, left), (b, task_b, wbs_b, uid_b, right) in combinations(coverage, 2):
            if a == b or (left and right and left.isdisjoint(right)):
                continue
            # A missing optional UID cannot prove two claims against the same WBS are distinct.
            same_plan = uid_a == uid_b if uid_a and uid_b else wbs_a and wbs_a == wbs_b
            if task_a == task_b or same_plan:
                conflicts.update((a, b))
    return conflicts


def _inspections(doc):
    indexed, repeated, conflicting = [], 0, set()
    for copies in group(doc["inspections"], lambda item: (item["record_id"], item["qa_row_id"])).values():
        first = same(copies)
        if first is None:
            conflicting.update(item["work_row_id"] for item in copies)
        else:
            repeated += len(copies) - 1
            indexed.append(first)
    by_work = group(indexed, lambda item: item["work_row_id"])
    for values in unique_rows(doc["inspections"]).values():
        if same(values) is None:
            conflicting.update(item["work_row_id"] for item in values)
    return by_work, repeated, conflicting


def _qa(work, linked, source, total_new, work_day, as_of):
    if not linked:
        return None, None, "Chưa có dòng biên bản đúng phạm vi công tác."
    occupied, verified_qty, accepted_qty = set(), [], []
    for item in linked:
        covered = set(item["scope_ids"])
        if (not source.link(item) or any(item[k] != work[k] for k in ("task_id", "area", "unit"))
                or not work_day <= item["checked_on"] <= as_of
                or not covered <= set(work["scope_ids"]) or occupied & covered):
            return None, None, "Biên bản sai nguồn, ngày, đơn vị, phạm vi hoặc ghi lặp phạm vi nghiệm thu."
        occupied.update(covered)
        documented, accepted = number(item["documented"]), number(item["accepted"])
        if documented is None:
            return None, None, "Biên bản chưa ghi khối lượng có hồ sơ."
        verified_qty.append(documented)
        conclusion = item["conclusion"]
        if accepted is not None and (accepted > documented or (conclusion == "accepted" and accepted != documented)
                                     or (conclusion in {"recorded", "rejected"} and accepted > 0)):
            accepted = None
        accepted_qty.append(accepted)
    documented = sum(verified_qty)
    if total_new is not None and documented > total_new:
        return None, None, "Khối lượng có hồ sơ vượt lượng làm mới đã báo. Cần QA/QC đối chiếu."
    if any(value is None for value in accepted_qty):
        return documented, None, "Có biên bản, khối lượng nghiệm thu chưa được xác nhận đầy đủ."
    return documented, sum(accepted_qty), None


def _hours(doc, source):
    notes, intervals = [], []
    starts, ends = doc["shift_start"], doc["shift_end"]
    limit = (stamp(starts), stamp(ends)) if starts and ends else None
    if limit is not None and (limit[1] <= limit[0] or limit[0].date().isoformat() != doc["work_day"]):
        limit = None
    for key, copies in unique_rows(doc["labor"]).items():
        item = same(copies)
        if item is None or not source.link(item) or not scoped(doc, item) or limit is None:
            notes.append(row(key, "SHIFT_LABOR_SOURCE", "unknown", "Thiếu nguồn, phạm vi hoặc giờ ca để tính giờ công.",
                             sources=[identity(r) for r in copies], recipient=doc["construction_contact"]))
            continue
        start, end = stamp(item["start"]), stamp(item["end"])
        if not limit[0] <= start < end <= limit[1]:
            notes.append(row(key, "SHIFT_LABOR_INTERVAL", "fail", "Giờ vào/ra ngoài ca hoặc khoảng thời gian không hợp lệ.",
                             original=item, recipient=doc["construction_contact"]))
            continue
        intervals.append(dict(item=item, start=start, end=end))
    conflicts = set()
    for entries in group(intervals, lambda interval: interval["item"]["person_id"]).values():
        for left, right in combinations(entries, 2):
            if left["start"] < right["end"] and right["start"] < left["end"]:
                conflicts.update((left["item"]["row_id"], right["item"]["row_id"]))
    seconds_by_crew = Counter()
    for entry in intervals:
        item = entry["item"]
        if item["row_id"] in conflicts:
            notes.append(row(item["row_id"], "SHIFT_LABOR_OVERLAP", "fail",
                             "Một mã nhân sự có hai khoảng giờ trùng, giữ cả hai để tổ trưởng kiểm.",
                             original=item, recipient=doc["construction_contact"]))
            continue
        timedelta = entry["end"] - entry["start"]
        seconds = number(timedelta.total_seconds())
        seconds_by_crew[item["crew_id"]] += seconds
        notes.append(row(item["row_id"], "SHIFT_LABOR", "pass", "Giờ công khớp phạm vi thời gian của ca.",
                         original=item, person_hours=json_number(seconds / 3600), recipient=doc["construction_contact"]))
    totals = {crew: json_number(seconds / 3600) for crew, seconds in sorted(seconds_by_crew.items())}
    hours = json_number(sum(seconds_by_crew.values()) / number(3600)) if seconds_by_crew else None
    return notes, totals, len(conflicts), hours


_METRICS = ("planned", "reported", "rework", "new_quantity", "documented", "accepted", "not_done", "awaiting_check", "over_plan")


def _aggregates(results):
    units = group(results, lambda item: item["unit"])
    totals = {}
    for unit, items in units.items():
        totals[unit] = {}
        for key in _METRICS:
            values = [number(item[key]) for item in items if item[key] is not None]
            totals[unit][key] = dict(quantity=json_number(sum(values)) if values else None,
                                     complete=len(items) == len(values), counted=len(values), expected=len(items))
    summary = {}
    for metric in _METRICS:
        only = next(iter(totals.values()))[metric] if len(totals) == 1 else None
        summary[f"{metric}_total"] = only["quantity"] if only and only["complete"] else None
    return totals, summary


def review(doc, source_id, ctx):
    source = ready(doc, SCHEMA, source_id, ctx)
    engineer = doc["role_id"] == "vn-site-engineer"
    work_groups = unique_rows(doc["work"])
    mapping = group(doc["task_map"], lambda item: (item["task_id"], item["area"], item["unit"]))
    work = (item for item in doc["work"] if scoped(doc, item))
    overlaps = _work_overlaps(work, mapping)
    index, repeated, conflicts = _inspections(doc)
    results, notes, next_shift, qa_queue = [], [], [], []
    for key, linked in index.items():
        if key not in work_groups:
            notes.append(row(key, "SHIFT_QA_ORPHAN", "unknown", "Biên bản chưa ghép được mã dòng công tác.",
                             sources=[identity(item) for item in linked], recipient=doc["qa_contact"]))
    for key, copies in work_groups.items():
        original = same(copies)
        work = original or copies[0]
        expected = (work["task_id"], work["area"], work["unit"])
        candidates = mapping[expected]
        task = same(candidates)
        work_ok = original is not None and key not in overlaps and source.link(work) and scoped(doc, work)
        map_ok = (task is not None and task["effective_on"] <= doc["work_day"] and source.link(task)
                  and all(work[k] is None or work[k] == task[k] for k in ("wbs", "TaskUID")))
        needed = []
        if not work_ok:
            needed.append(dict(code="work_scope", action=source.explanation(work) or
                               "Đối chiếu mã dòng, lần sửa, nguồn và phạm vi trùng giữa các tổ.",
                               recipient=doc["construction_contact"]))
        if engineer and not map_ok:
            needed.append(dict(code="task_map", action="Xác nhận ánh xạ WBS, TaskUID, khu vực và ngày hiệu lực.",
                               recipient=doc["construction_contact"]))
        planned, reported, rework = (number(work[k]) if work_ok else None for k in ("planned", "reported", "rework"))
        new = None
        if work_ok and reported is not None and work["includes_rework"] is not None:
            if work["includes_rework"] is False:
                new = reported
            elif rework is not None and rework <= reported:
                new = reported - rework
        if work_ok and (new is None or rework is None):
            needed.append(dict(code="production", action="Xác nhận phần làm mới, phần sửa lại và cách ghi tổng tổ đội.",
                               recipient=work["recipient"]))
        can_calculate = work_ok and (not engineer or map_ok)
        qa_rows = index.get(key, [])
        documented, accepted = None, None
        if engineer and can_calculate:
            if key in conflicts:
                qa_problem = "Biên bản có cùng khóa nhưng khác nội dung hoặc phạm vi."
            else:
                documented, accepted, qa_problem = _qa(work, qa_rows, source, new, doc["work_day"], doc["as_of"])
            if qa_problem:
                needed.append(dict(code="inspection", action=qa_problem, recipient=doc["qa_contact"]))
        if engineer and work_ok and planned is None:
            needed.append(dict(code="plan", action="Bổ sung khối lượng kế hoạch cùng phạm vi và đơn vị.",
                               recipient=doc["construction_contact"]))
        not_done = max(planned - new, 0) if can_calculate and planned is not None and new is not None else None
        over_plan = max(new - planned, 0) if can_calculate and planned is not None and new is not None else None
        awaiting = new - documented if can_calculate and new is not None and documented is not None else None
        quantities = dict(planned=planned if can_calculate else None, reported=reported if can_calculate else None,
                          rework=rework if can_calculate else None, new_quantity=new if can_calculate else None,
                          documented=documented, accepted=accepted, not_done=not_done, awaiting_check=awaiting, over_plan=over_plan)
        columns = dict(**identity(work), task_id=work["task_id"], wbs=task["wbs"] if map_ok else work["wbs"],
                       TaskUID=task["TaskUID"] if map_ok else work["TaskUID"], area=work["area"], crew_id=work["crew_id"],
                       unit=work["unit"], scope_ids=work["scope_ids"], work_day=doc["work_day"], shift=doc["shift"],
                       state="CHO" if needed else "DA_DOI_CHIEU", recipient=work["recipient"],
                       received_work=copies, task_source=identity(task) if map_ok else None, inspection_sources=qa_rows,
                       pending=needed, **{name: json_number(val) for name, val in quantities.items()})
        results.append(columns)
        notes.append(row(key, "SHIFT_OUTPUT", "unknown" if needed else "pass",
                         " ".join(item["action"] for item in needed) if needed else "Đã đối chiếu số liệu đã cấp của dòng công tác.",
                         **columns))
        target = dict(work_row_id=key, task_id=work["task_id"], wbs=columns["wbs"], area=work["area"], unit=work["unit"])
        if not_done is not None and not_done > 0:
            entry = dict(**target, quantity=json_number(not_done), recipient=doc["construction_contact"])
            next_shift.append(entry)
            notes.append(row(key, "SHIFT_NEXT_WORK", "info", "Khối lượng chưa làm để bố trí ca sau.", **entry))
        if awaiting is not None and awaiting > 0:
            entry = dict(**target, quantity=json_number(awaiting), recipient=doc["qa_contact"])
            qa_queue.append(entry)
            notes.append(row(key, "SHIFT_QA_QUEUE", "warning", "Phần tổ đã báo nhưng chưa có biên bản đối chiếu.", **entry))
        if over_plan is not None and over_plan > 0:
            notes.append(row(key, "SHIFT_OVER_PLAN", "warning", "Khối lượng mới tổ báo vượt kế hoạch trong phạm vi này.",
                             **target, quantity=json_number(over_plan), recipient=doc["construction_contact"]))
    if repeated:
        notes.append(row(doc["scope"], "SHIFT_QA_DUPLICATE", "info", f"Chỉ tính một lần với {repeated} bản lặp biên bản."))
    blockers = []
    for key, copies in unique_rows(doc["blockers"]).items():
        item = same(copies)
        if item is None or not source.link(item) or not scoped(doc, item):
            notes.append(row(key, "SHIFT_BLOCKER_SOURCE", "unknown", "Vướng mắc chưa khớp lại được với phạm vi hoặc nguồn.",
                             sources=[identity(value) for value in copies], recipient=doc["construction_contact"]))
            continue
        is_open = item["status"] == "open"
        entry = dict(**item, overdue=is_open and overdue(item["due"], doc["as_of"]))
        notes.append(row(key, "SHIFT_BLOCKER", "warning" if is_open else "info", item["issue"], **entry))
        if is_open:
            blockers.append(entry)
    labor_notes, crew_hours, overlaps_labor, known_hours = _hours(doc, source)
    totals, metrics = _aggregates(results)
    summary = dict(work_rows=len(results), held_rows=sum(item["state"] == "CHO" for item in results),
                   overlapping_work_rows=len(overlaps), duplicate_inspections=repeated, blockers=len(blockers),
                   labor_overlaps=overlaps_labor, known_person_hours=known_hours,
                   unit=next(iter(totals)) if len(totals) == 1 else None, **metrics)
    return dict(rows=[*notes, *labor_notes], summary=summary, data=dict(source_checks=source.report(),
        role_id=doc["role_id"], scope=doc["scope"], as_of=doc["as_of"], shift=doc["shift"], work_day=doc["work_day"],
        by_unit=totals, crew_hours=crew_hours, blockers=blockers, next_shift=next_shift, qa_queue=qa_queue, status="draft"))
