"""Five linked, read-only project-controls reviews for a dated work package."""
from collections import defaultdict
from decimal import Decimal
from math import isfinite

from servers.onboarding_schema import obj, string
from servers.pc_chain import forecast_totals, validate_forecast, validate_work_results
from servers.pc_sources import (WORK, count, day, finding, flag, history_gap, import_tasks, interval, label,
                                number, read_rows, scope_of)
from servers.storage import check


IMPORT = "project_schedule_import"
PROGRESS = "progress_quantity_track"
LABOR = "labor_capacity_review"
FORECAST = "schedule_update_review"
REPORT = "project_controls_report"
STAGES = (IMPORT, PROGRESS, LABOR, FORECAST, REPORT)
PREVIOUS = ("schedule_id", "progress_id", "labor_id", "forecast_id")


def contracts():
    specifications = (
        ("Read a dated, scoped task export and separate unsupported rows.", ["source_id"]),
        ("Reconcile planned, new, reworked and accepted quantities through the status date.",
         ["boq_links_id", "plan_by_day_id", "daily_id", "accepted_id"]),
        ("Check concurrent crew assignments and measure productivity on matched shifts.",
         ["resources_id", "assignments_id"]),
        ("Compare staffing scenarios against explicit shifts, constraints and baseline dates.",
         ["options_id"]),
        ("Draft a weekly review from linked schedule, production, labor and forecast results.", []),
    )
    return {STAGES[i]: ("schedule", description, obj(**{field: string() for field in (*PREVIOUS[:i], *ids)}))
            for i, (description, ids) in enumerate(specifications)}


def _json(value):
    if isinstance(value, Decimal):
        value = int(value) if value == int(value) else float(value)
    if isinstance(value, float):
        check(isfinite(value), "PC_NONFINITE")
    if isinstance(value, dict):
        return {k: _json(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json(v) for v in value]
    return value


def _work(row):
    return tuple(label(row.get(k)) for k in WORK)


def _fields(key):
    return dict(zip(WORK, key))


def _title(key):
    return " / ".join(key)


def _slot(row):
    return day(row.get("Day")), label(row.get("Shift"))


def _table(args, ctx, scope, notes, parameter, name):
    return read_rows(ctx.json(args[parameter]), name, scope, ctx, notes)


def _unique(rows, fields, notes, name):
    """Exclude all revisions of an unresolved identifier. Count an exact duplicate once."""
    grouped = defaultdict(list)
    for pos, row in enumerate(rows, 1):
        grouped[tuple(label(row.get(k)) for k in fields)].append((pos, row))
    for key, group in grouped.items():
        first = group[0][1]
        conflict = any(row != first for _, row in group)
        if len(group) > 1:
            notes.append(finding(_title(key), "duplicate", "fail" if conflict else "warning",
                                 f"{name} có {len(group)} dòng cùng khóa. " +
                                 ("Tách toàn bộ để xác minh phiên bản." if conflict else "Chỉ tính một lần."),
                                 source_row=group[0][0]))
        if conflict:
            for pos, row in group:
                yield pos, row, True
        else:
            yield group[0][0], first, False


def _acceptance_ahead(done, accepted):
    # Acceptance is dated, not timed. Include all production shifts on that date.
    days = defaultdict(lambda: [0, 0])
    for index, records in enumerate((done, accepted)):
        for record in records.values():
            days[record["Day"]][index] += record["qty"]
    produced = certified = 0
    for when, (work, qa) in sorted(days.items()):
        produced += work
        certified += qa
        if certified > produced:
            return dict(Day=when, actual=produced, accepted=certified)


def _progress(args, ctx, schedule):
    scope, tasks = schedule["scope"], schedule["tasks"]
    notes, approved, lines = [], {}, []
    boq_rows = {}
    boq = _table(args, ctx, scope, notes, "boq_links_id", "Quantities")
    # Each BOQ and area is already allocated to one task. Never fan out a full source quantity.
    for pos, row, conflict in _unique(boq, ("BOQ", "Area"), notes, "Quantities"):
        key = _work(row)
        task = tasks.get(key[0])
        if conflict:
            continue
        if not task or task["Milestone"] or task["Area"] and task["Area"] != key[2]:
            notes.append(finding(_title(key), "unmapped_boq", "fail",
                                 "Kiểm mã việc, vị trí hoặc dòng mốc.", source_row=pos))
            continue
        approved[key] = None if row.get("Approved") in ("", None) else number(row["Approved"])
        boq_rows[key] = pos

    amounts = defaultdict(dict)
    invalid = set()
    sources = (
        ("plan_by_day_id", "PlanByDay", (*WORK, "Day", "Shift")),
        ("daily_id", "Progress", ("Ticket",)),
        ("accepted_id", "Accepted", ("Record",)),
    )
    modes = {}
    for parameter, name, identity in sources:
        packet = ctx.json(args[parameter])
        rows = read_rows(packet, name, scope, ctx, notes)
        modes[name] = packet.get("history_mode")
        check("history_mode" not in packet or modes[name] in ("full", "period"), "PC_BAD_HISTORY_MODE")
        for pos, row, conflict in _unique(rows, identity, notes, name):
            key = _work(row)
            if key not in approved:
                notes.append(finding(_title(key), "unknown_work", "fail",
                                     f"{name} không khớp công việc, BOQ, vị trí và đơn vị.",
                                     source_row=pos, packet_id=args[parameter], source_table=name,
                                     **{key: row.get(key) for key in identity}))
                continue
            if conflict:
                invalid.add((key, name))
                continue
            try:
                when = day(row.get("Day"))
                if when > scope["as_of"]:
                    if name != "PlanByDay":
                        notes.append(finding(_title(key), "after_cutoff", "fail",
                                             f"{name} sau ngày chốt, chưa tính.", source_row=pos, Day=when))
                    continue
                record = dict(Day=when, source_row=pos, source_table=name, packet_id=args[parameter])
                if name != "PlanByDay":
                    check(row.get("Mode") == "delta", "PC_REQUIRE_DELTA")
                    record["Revision"] = label(row.get("Revision"))
                if name == "Accepted":
                    slot = label(row["Record"])
                    accepted = number(row.get("Accepted"))
                    start = tasks[key[0]]["ActualStart"]
                    if start is not None and when < start:
                        invalid.add((key, name))
                        notes.append(finding(_title(key), "acceptance_before_start", "fail",
                                             "Ngày biên bản trước ngày bắt đầu thực tế của công việc. Chờ QA/QC đối chiếu.",
                                             **_fields(key), **record, Record=slot, actual_start=start, qty=accepted))
                        continue
                    record.update(Record=slot, qty=accepted)
                else:
                    slot = _slot(row)
                    record["Shift"] = slot[1]
                    if name == "PlanByDay":
                        record["qty"] = number(row.get("Planned"))
                    else:
                        gross, rework = number(row.get("Gross")), number(row.get("Rework"))
                        check(rework <= gross, "PC_BAD_REWORK")
                        task = tasks[key[0]]
                        check(not gross or ((not task["ActualStart"] or when >= task["ActualStart"])
                                            and (not task["ActualFinish"] or when <= task["ActualFinish"])),
                              "PC_OUTSIDE_EXECUTION")
                        record.update(Ticket=row["Ticket"], qty=gross-rework, rework=rework, gross=gross)
                check(slot not in amounts[key, name], "PC_DUPLICATE_SHIFT")
                amounts[key, name][slot] = record
            except ValueError:
                invalid.add((key, name))
                notes.append(finding(_title(key), "bad_quantity", "fail", f"{name} có ca trùng, ngày ngoài "
                                     "thời gian thực hiện hoặc số phát sinh chưa hợp lệ.", source_row=pos))

    for key, total in approved.items():
        plan, done, accepted = (amounts[key, name] for _, name, _ in sources)
        gaps = set()
        for parameter, name, _ in sources:
            reason = history_gap(name, modes[name], tasks[key[0]], amounts[key, name].values(), scope["period_start"])
            if reason:
                gaps.add(name)
                notes.append(finding(_title(key), "history_gap", "unknown", reason,
                                     **_fields(key), packet_id=args[parameter], source_table=name,
                                     history_mode=modes[name], period_start=scope["period_start"],
                                     actual_start=tasks[key[0]]["ActualStart"], recipient="Kỹ sư tiến độ và QS"))
        missing = set(plan) - set(done)
        if missing:
            gaps.add("Progress")
            if any(when >= scope["period_start"] for when, _ in missing):
                invalid.add((key, "Progress"))
            for when, shift in sorted(missing):
                notes.append(finding(_title(key), "missing_shift", "unknown",
                                     "Chưa có phiếu cho ca trong kế hoạch.", Day=when, Shift=shift))

        def amount(name, period=False, field="qty"):
            if not period and name in gaps:
                return None
            values = [r[field] for r in amounts[key, name].values()
                      if not period or r["Day"] >= scope["period_start"]]
            return sum(values) if values and (key, name) not in invalid else None

        planned, qty, qa = (amount(name) for _, name, _ in sources)
        if qty is not None and qa is not None and qa <= qty:
            ahead = _acceptance_ahead(done, accepted)
            if ahead:
                invalid.add((key, "Accepted"))
                qa = None
                notes.append(finding(_title(key), "acceptance_ahead", "fail",
                                     "Lũy kế nghiệm thu vượt sản lượng đến ngày biên bản. Chờ QA/QC kiểm lại.",
                                     **_fields(key), **ahead, packet_id=args["accepted_id"]))
        period_done = [r for r in done.values() if r["Day"] >= scope["period_start"]]
        inconsistent = ((qty is not None and qa is not None and qa > qty) or
                        (total is not None and any(v > total for v in (planned, qty, qa) if v is not None)))
        complete = all(v is not None for v in (planned, qty, qa)) and bool(total)
        status = "fail" if inconsistent else "unknown" if not complete else "warning" if planned > qty else "pass"
        measures = dict(approved=total, planned=planned, actual=qty, accepted=qa,
                        rework=amount("Progress", field="rework"),
                        period_planned=amount("PlanByDay", True), period_actual=amount("Progress", True),
                        period_accepted=amount("Accepted", True), period_rework=amount("Progress", True, "rework"),
                        shortfall=None if planned is None or qty is None else max(0, planned-qty),
                        variance=None if planned is None or qty is None else qty-planned,
                        pending=None if qty is None or qa is None or qa > qty else qty-qa,
                        remaining=None if total is None or qty is None or qty > total else total-qty)
        for metric in ("planned", "actual", "accepted"):
            value = measures[metric]
            measures[metric + "_pct"] = round(100*value/total, 6) if total and value is not None else None
        detail = {"fail": "Khối lượng vượt phạm vi hoặc nghiệm thu vượt sản lượng.",
                  "unknown": "Thiếu dữ liệu đối chiếu. Giữ trống phần chưa xác định.",
                  "warning": "Sản lượng mới thấp hơn kế hoạch.", "pass": "Đã đối chiếu sản lượng."}[status]
        notes.append(finding(_title(key), "quantity", status, detail, **_fields(key), **measures,
                             source_table="Quantities", source_row=boq_rows[key], packet_id=args["boq_links_id"]))
        for _, name, _ in sources:
            if (key, name) not in invalid:
                for rec in amounts[key, name].values():
                    if name in gaps:
                        if rec["Day"] >= scope["period_start"]:
                            notes.append(finding(_title(key), "period_quantity", "info",
                                                 f"{name} · chỉ tính trong kỳ, chưa đưa vào lũy kế.", **_fields(key), **rec))
                    else:
                        notes.append(finding(_title(key), "source_quantity", "info",
                                             f"{name} · số phát sinh đến ngày chốt.", **_fields(key), **rec))
        lines.append(dict(**_fields(key), **measures, shifts=period_done, inconsistent=inconsistent))
    summary = dict(work_items=len(lines), units=len({r["Unit"] for r in lines}))
    if len(lines) == 1:
        summary.update(unit=lines[0]["Unit"], **measures)
    if not lines:
        notes.append(finding("Quantities", "no_boq", "unknown", "Chưa ghép được dòng khối lượng."))
    data = dict(lines=lines)
    if any(value is not None for value in modes.values()):
        data["history_modes"] = modes
    return notes, summary, data


def _calendar(config, ctx, scope, notes, works):
    rows = read_rows(config, "Shifts", scope, ctx, notes)
    shifts, invalid = defaultdict(list), set()
    for pos, row, conflict in _unique(rows, (*WORK, "Day", "Shift"), notes, "Shifts"):
        key = _work(row)
        try:
            when, shift = _slot(row)
            start, end = interval(row)
            check(not conflict and key in works and when > scope["as_of"], "PC_INVALID_FUTURE_SHIFT")
            shifts[key].append((when, start, end, shift, count(row.get("Available")),
                                count(row.get("SiteLimit")), flag(row.get("Ready")), flag(row.get("Skilled"))))
        except ValueError:
            invalid.add(key)
            notes.append(finding(_title(key), "bad_shift", "fail",
                                 "Kiểm ngày sau kỳ chốt, giờ ca, mặt bằng, tay nghề và quân số khả dụng.",
                                 source_row=pos))
    for key, slots in shifts.items():
        slots.sort()
        if any(a[0] == b[0] and a[2] > b[1] for a, b in zip(slots, slots[1:])):
            invalid.add(key)
            notes.append(finding(_title(key), "shift_overlap", "fail", "Lịch dự kiến có ca chồng giờ."))
    return {key: slots for key, slots in shifts.items() if key not in invalid}, rows


def _estimate(task, work, labor, slots, base, people):
    deadline = task["BLFinish"]
    measures = dict(deadline=deadline, previous_finish=task["Finish"], forecast_finish=None, shifts=None,
                    due_shifts=None, late_shifts=None, added_hours_by_due=None, meets_deadline=None)
    if task["ActualFinish"]:
        if work["remaining"] != 0:
            return "fail", "Mốc hoàn thành và khối lượng còn lại chưa khớp.", measures
        measures.update(forecast_finish=task["ActualFinish"], shifts=0)
        if deadline:
            measures["meets_deadline"] = task["ActualFinish"] <= deadline
        return "info", "Việc đã xong. Giữ nguyên ngày thực tế.", measures
    if task["restricted"] or not slots or not labor or labor["required_hours"] is None:
        return "unknown", "Thiếu lịch, năng suất, khối lượng hoặc cần kiểm ràng buộc.", measures
    if not work["remaining"]:
        return "unknown", "Đã đủ sản lượng. Chờ xác minh ngày hoàn thành thực tế.", measures
    if deadline:
        measures["due_shifts"] = sum(slot[0] <= deadline for slot in slots)
    # Compare cross-products. Rounding a displayed rate must never change the selected shift.
    target = Decimal(str(work["remaining"])) * Decimal(str(labor["actual_hours"])) * 60
    production = Decimal(str(work["period_actual"]))
    minutes = 0
    for i, (when, start, end, shift, available, site_limit, ready, skilled) in enumerate(slots, 1):
        if not ready or not skilled or people > min(available, site_limit):
            return "fail", f"Ca {when} {shift} vướng mặt bằng, tay nghề hoặc giới hạn nhân lực.", measures
        minutes += end-start
        if minutes * people * production >= target:
            measures.update(forecast_finish=when, shifts=i)
            if not deadline:
                return "unknown", "Có dự báo riêng công việc. Thiếu mốc cơ sở để so sánh.", measures
            minutes_by_due = sum(s[2]-s[1] for s in slots[:i] if s[0] <= deadline)
            meets = when <= deadline
            measures.update(late_shifts=max(0, i-measures["due_shifts"]), meets_deadline=meets,
                            added_hours_by_due=Decimal((people-base)*minutes_by_due)/60)
            return ("pass" if meets else "warning",
                    f"Cần {i} ca theo năng suất quan sát. " +
                    ("Kịp mốc công việc." if meets else "Muộn so với mốc công việc."), measures)
    return "unknown", "Hết lịch đã cung cấp trước khi đủ giờ công. Cần bổ sung lịch.", measures


def _forecast(args, ctx, schedule, progress, labor, *, options=None):
    scope = schedule["scope"]
    notes = [*progress.get("balance_issues", []), *labor.get("balance_issues", [])]
    scenarios, lines = defaultdict(list), []
    if options is None:
        options = ctx.json(args["options_id"])
    rows = read_rows(options, "Options", scope, ctx, notes)
    works = {_work(r): r for r in progress["lines"]}
    hours = {_work(r): r for r in labor["lines"]}
    calendar, shifts = _calendar(options.get("calendar"), ctx, scope, notes, works)
    for pos, row, conflict in _unique(rows, (*WORK, "OptionUID"), notes, "Options"):
        key = _work(row)
        if key not in works:
            notes.append(finding(_title(key), "unknown_option", "fail", "Phương án khác phạm vi.",
                                 source_row=pos))
        elif not conflict:
            scenarios[key].append((row["OptionUID"], count(row.get("People"), minimum=1), flag(row.get("Base"))))
    for key, work in works.items():
        bases = [people for _, people, base in scenarios[key] if base]
        if len(bases) != 1:
            notes.append(finding(_title(key), "base_option", "unknown", "Cần đúng một phương án gốc."))
            continue
        for uid, people, base in scenarios[key]:
            status, detail, measures = _estimate(schedule["tasks"][key[0]], work, hours.get(key),
                                                calendar.get(key), bases[0], people)
            line = dict(**_fields(key), option=uid, people=people, base=base, **measures)
            notes.append(finding(_title(key), "scenario", status, detail, **line))
            lines.append(dict(**line, outcome=status))
    notes.append(finding("TaskUID", "scope_limit", "info", "So sánh riêng từng mũi theo lịch đã cấp. "
                         "Kỹ sư tiến độ cần kiểm quan hệ, tổ dùng chung, đường găng và chi phí."))
    # Keep the small, bounded input tables so the weekly report can independently
    # repeat the calculation even when only the four saved results travel together.
    basis = dict(table="Options", scope=scope, rows=rows, calendar=dict(table="Shifts", scope=scope, rows=shifts))
    return notes, forecast_totals(lines), dict(lines=lines, basis=basis)


def _labor(args, ctx, schedule, progress):
    scope = schedule["scope"]
    notes, capacities = list(progress.get("balance_issues", [])), {}
    resources = _table(args, ctx, scope, notes, "resources_id", "Resources")
    for _, row, conflict in _unique(resources, ("ResourceUID",), notes, "Resources"):
        if not conflict:
            capacities[row["ResourceUID"]] = count(row.get("Capacity"), minimum=1)
    shifts = defaultdict(dict)
    for line in progress["lines"]:
        shifts[_work(line)] = {_slot(r): r for r in line["shifts"]}
    rows = _table(args, ctx, scope, notes, "assignments_id", "Assignments")
    # End events sort before starts, so adjoining shifts never overlap.
    events, hours, plans = defaultdict(list), defaultdict(dict), defaultdict(dict)
    invalid = set()
    for pos, row, conflict in _unique(rows, ("AssignmentUID",), notes, "Assignments"):
        key = _work(row)
        if conflict:
            invalid.add(key)
            continue
        try:
            slot = _slot(row)
            when, shift = slot
            if when < scope["period_start"]:
                continue
            check(when <= scope["as_of"], "PC_AFTER_CUTOFF")
            crew = label(row.get("ResourceUID"))
            check(crew in capacities, "PC_UNKNOWN_RESOURCE")
            people = count(row.get("People"), minimum=1)
            start, end = interval(row)
            uid = row["AssignmentUID"]
            # A worker on another front still consumes capacity, even without a BOQ match.
            events[crew, when].extend([(start, 1, uid, people, key), (end, -1, uid, people, key)])
            check(key in shifts, "PC_UNMATCHED_ASSIGNMENT")
            actual = number(row.get("ActualHours"))
            planned = None if row.get("PlannedHours") in (None, "") else number(row["PlannedHours"])
            check(actual*60 <= people*(end-start), "PC_EXCESS_HOURS")
            check(slot not in hours[key], "PC_DUPLICATE_ASSIGNMENT")
            output = shifts[key].get(slot)
            if not actual and output and output["gross"]:
                invalid.add(key)
                notes.append(finding(uid, "work_without_hours", "fail",
                                     "Ca có sản lượng nhưng ghi 0 giờ công. Cần đối chiếu lại phiếu và chấm công.",
                                     **_fields(key), Day=when, Shift=shift, Ticket=output["Ticket"],
                                     gross=output["gross"], ActualHours=actual, source_row=pos,
                                     packet_id=args["assignments_id"]))
                continue
            hours[key][slot], plans[key][slot] = actual, planned
            notes.append(finding(uid, "crew_shift", "info", "Giờ công thực tế trong ca.",
                                 **_fields(key), Day=when, Shift=shift, ResourceUID=crew, People=people,
                                 Start=row["Start"], End=row["End"], ActualHours=actual, PlannedHours=planned,
                                 source_row=pos, source_table="Assignments", packet_id=args["assignments_id"]))
        except ValueError:
            invalid.add(key)
            notes.append(finding(row["AssignmentUID"], "assignment", "fail",
                                 "Kiểm tổ, việc, ca trùng, ngày chốt, khoảng giờ và giờ công.", source_row=pos))
    overloads, peak = 0, 0
    for (crew, when), changes in events.items():
        active, used, max_used = {}, 0, 0
        for minute, sign, uid, people, key in sorted(changes):
            used += sign*people
            if sign > 0:
                active[uid] = key
            else:
                active.pop(uid)
            if used > capacities[crew]:
                invalid.update(active.values())
                if used > max_used:
                    notes.append(finding(crew, "overload", "fail",
                                         f"{when} lúc {minute//60:02d}:{minute%60:02d} có {used} người "
                                         f"so với sức chứa {capacities[crew]}. Phân công {', '.join(active)}.",
                                         Day=when, People=used, Capacity=capacities[crew]))
            max_used = max(max_used, used)
        overloads += max_used > capacities[crew]
        peak = max(peak, max_used)
    lines = []
    for line in progress["lines"]:
        key = _work(line)
        matched = key not in invalid and shifts[key] and shifts[key].keys() == hours[key].keys()
        total = sum(hours[key].values()) if matched else None
        planned = sum(plans[key].values()) if matched and None not in plans[key].values() else None
        actual, remaining = line["period_actual"], line["remaining"]
        rate = needed = None
        if total and actual and line["period_rework"] == 0 and not line["inconsistent"]:
            rate = Decimal(str(actual))/total
            if remaining is not None:
                needed = Decimal(str(remaining))*total/Decimal(str(actual))
        measures = dict(actual_hours=total, planned_hours=planned,
                        hour_variance=total-planned if total is not None and planned is not None else None,
                        productivity=rate, required_hours=needed)
        notes.append(finding(_title(key), "productivity", "pass" if rate else "unknown",
                             "Năng suất theo sản lượng mới và giờ công cùng kỳ." if rate else
                             "Kiểm đủ ca, giờ công, phần làm lại và sản lượng trước khi dự báo.",
                             **_fields(key), **measures))
        lines.append(dict(**_fields(key), **measures))
    summary = dict(overloaded_crew_days=overloads, peak_crew_people=peak if events else None,
                   measured=sum(r["productivity"] is not None for r in lines))
    if len(lines) == 1:
        summary.update(**measures)
    if not lines:
        notes.append(finding("Assignments", "no_labor", "unknown", "Thiếu khối lượng để kiểm giờ công."))
    return notes, summary, dict(lines=lines)


def _report(args, previous):
    rows, issues, deltas = [], [], []
    observed = defaultdict(dict)
    assignments, scenarios = [], []
    scope = previous[0]["data"]["scope"]
    for index, result in enumerate(previous):
        owner = ("Kỹ sư tiến độ", "QS và QA/QC", "Chỉ huy trưởng", "Kỹ sư tiến độ và PM")[index]
        source = args[PREVIOUS[index]]
        for item in result["rows"]:
            if item["rule"] in ("progress_balance", "labor_balance") and item.get("packet_id") != source:
                continue  # The original stage carries the same discrepancy and source.
            row = {**item, "stage": STAGES[index], "source_id": source, "as_of": scope["as_of"]}
            if row["outcome"] in ("fail", "warning", "unknown"):
                row.update(owner=owner, status="CHO")
                issues.append(dict(subject=row["subject"], rule=row["rule"], detail=row["detail"],
                                   source_id=source, owner=owner, status="CHO"))
            if row["rule"] == "source_quantity":
                point = observed[_work(row), row["Day"]]
                metric = {"PlanByDay": "planned", "Progress": "actual", "Accepted": "accepted"}[row["source_table"]]
                point[metric] = point.get(metric, 0) + Decimal(str(row["qty"]))
            elif row["rule"] == "crew_shift":
                assignments.append(row)
            elif row["rule"] == "scenario":
                scenarios.append(row)
                if (row.get("shifts") and row.get("forecast_finish") and row["previous_finish"]
                        and row["forecast_finish"] != row["previous_finish"]):
                    deltas.append(dict(**_fields(_work(row)), option=row["option"], previous=row["previous_finish"],
                                       proposed=row["forecast_finish"], source_id=source, reviewer=owner,
                                       reason=row["detail"], status="CHO"))
            rows.append(row)
    cumulative, curve = defaultdict(dict), []
    for (key, when), point in sorted(observed.items()):
        for metric, delta in point.items():
            cumulative[key][metric] = cumulative[key].get(metric, 0) + delta
        curve.append(dict(**_fields(key), Day=when, **{metric: cumulative[key][metric] for metric in point}))
    production, labor, forecast = (r["summary"] for r in previous[1:])
    summary = {**production, **labor, **forecast, "open_items": len(issues), "draft_changes": len(deltas)}
    return rows, summary, dict(open_items=issues, draft_changes=deltas, curve=curve,
                               crew_shifts=assignments, scenarios=scenarios)


def _previous(args, ctx, stage):
    previous = []
    for i, field in enumerate(PREVIOUS[:stage]):
        result = ctx.json(args[field])
        check(isinstance(result, dict) and isinstance(result.get("data"), dict)
              and isinstance(result.get("rows"), list) and isinstance(result.get("summary"), dict),
              "PC_BAD_RESULT")
        data = result["data"]
        scope = scope_of(data)
        check(scope["as_of"] == result["summary"].get("as_of"), "PC_RESULT_SCOPE_MISMATCH")
        check(data.get("stage") == STAGES[i] and isinstance(data.get("inputs"), dict), "PC_WRONG_STAGE")
        if i:
            check(scope == previous[0]["data"]["scope"], "PC_RESULT_SCOPE_MISMATCH")
            check(all(data["inputs"].get(k) == args[k] for k in PREVIOUS[:i]), "PC_RESULT_CHAIN_MISMATCH")
        previous.append(result)
    return previous


def review(name, args, ctx):
    """Return only serializable evidence. The workbench owns persistence and exports."""
    check(name in STAGES, "PC_UNKNOWN_COMMAND")
    index = STAGES.index(name)
    previous = _previous(args, ctx, index)
    try:
        affected = validate_work_results(previous, args)
        if name == REPORT:
            replay = None
            if "basis" in previous[3]["data"]:
                basis = previous[3]["data"]["basis"]
                check(isinstance(basis, dict), "PC_INVALID_FORECAST_BASIS")
                replay = _json(_forecast({}, None, *(r["data"] for r in previous[:3]), options=basis)[2]["lines"])
            validate_forecast(previous, args["forecast_id"], affected, replay)
            rows, summary, data = _report(args, previous)
        else:
            worker = (import_tasks, _progress, _labor, _forecast)[index]
            rows, summary, data = worker(args, ctx, *(r["data"] for r in previous))
        if previous:
            data["scope"] = previous[0]["data"]["scope"]
        data.update(stage=name, inputs=dict(args))
        summary["as_of"] = data["scope"]["as_of"]
        check(len(rows) <= 20000, "PC_SPLIT_SCOPE")
        return _json(dict(rows=rows, summary=summary, data=data))
    except (KeyError, TypeError, ArithmeticError, AttributeError) as exc:
        raise ValueError("PC_INVALID_SOURCE_OR_RESULT") from exc
