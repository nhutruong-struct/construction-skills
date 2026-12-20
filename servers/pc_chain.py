"""Check conservation at work-item boundaries in saved project-control results."""

from collections import defaultdict
from decimal import Decimal
from math import isclose, isfinite, ulp

from servers.pc_sources import WORK, day, finding, history_gap, interval, label
from servers.storage import encode


_QUANTITY = ("approved", "planned", "actual", "accepted", "rework", "period_planned", "period_actual",
             "period_accepted", "period_rework", "shortfall", "variance", "pending", "remaining",
             "planned_pct", "actual_pct", "accepted_pct")
_HOURS = ("actual_hours", "planned_hours", "hour_variance", "productivity", "required_hours")
_ESTIMATE = ("forecast_finish", "shifts", "due_shifts", "late_shifts", "added_hours_by_due", "meets_deadline")
_SCENARIO = (*WORK, "option", "people", "base", "deadline", "previous_finish", "outcome", *_ESTIMATE)


def _key(item):
    return tuple(label(item[field]) for field in WORK)


def _index(rows):
    result = defaultdict(list)
    for row in rows:
        result[_key(row)].append(row)
    return result


def _numeric(value):
    return type(value) is int or type(value) is float and isfinite(value)


def _same_fields(left, right, fields):
    return {field for field in fields
            if field not in left or field not in right or left[field] != right[field]
            or (left[field] is not None and not (_numeric(left[field]) and _numeric(right[field])))}


def _remaining_ok(approved, actual, remaining):
    if approved is None or actual is None:
        return remaining is None
    if not (_numeric(approved) and _numeric(actual)) or min(approved, actual) < 0:
        return False
    if actual > approved:
        return remaining is None
    if not _numeric(remaining) or remaining < 0:
        return False
    # The saved result uses JSON numbers. Permit only the rounding of each serialized float.
    values = approved, actual, remaining
    error = sum(Decimal(ulp(value)) / 2 for value in values if type(value) is float)
    return abs(Decimal(approved) - Decimal(actual) - Decimal(remaining)) <= error


def _clear(items, fields):
    for item in items:
        for field in fields:
            item[field] = None


def _quantities(line, records, scope):
    amounts = defaultdict(Decimal)
    shifts = []
    for record in records:
        when = day(record["Day"])
        metric = {"PlanByDay": "planned", "Progress": "actual", "Accepted": "accepted"}[record["source_table"]]
        values = {metric: record["qty"]}
        if metric == "actual":
            values["rework"] = record["rework"]
            if when >= scope["period_start"]:
                shifts.append((when, record["Shift"], record["Ticket"], record["qty"], record["gross"], record["rework"]))
        for field, value in values.items():
            if not _numeric(value) or value < 0 or when > scope["as_of"]:
                return {field, "period_" + field}
            if record["rule"] == "source_quantity":
                amounts[field] += Decimal(str(value))
            if when >= scope["period_start"]:
                amounts["period_" + field] += Decimal(str(value))
    fields = {name for metric in ("planned", "actual", "accepted", "rework")
              for name in (metric, "period_" + metric) if not _close(line.get(name), amounts.get(name))}
    if line.get("period_actual") is not None:
        saved = [(r["Day"], r["Shift"], r["Ticket"], r["qty"], r["gross"], r["rework"]) for r in line["shifts"]]
        if encode(sorted(shifts)) != encode(sorted(saved)):
            fields.add("period_actual")
    return fields


def _check_history(records, task, data):
    # Recheck historical coverage before accepting totals in older saved packets.
    affected = set()
    dependencies = {
        "PlanByDay": ("planned", "planned_pct", "shortfall", "variance"),
        "Progress": ("actual", "rework", "actual_pct", "shortfall", "variance", "pending"),
        "Accepted": ("accepted", "accepted_pct", "pending"),
    }
    for table, fields in dependencies.items():
        rows = [r for r in records if r["source_table"] == table and r["rule"] == "source_quantity"]
        mode = data.get("history_modes", {}).get(table)
        if rows and history_gap(table, mode, task, rows, data["scope"]["period_start"]):
            affected.update(fields)
            for row in rows:
                row.update(rule="period_quantity", detail="Kiểm phạm vi lịch sử trước khi dùng dòng này cho lũy kế.")
    return affected


def _progress(result, source_id, tasks):
    data = result["data"]
    data.pop("balance_issues", None)
    by_work = _index(data["lines"])
    by_report = _index(item for item in result["rows"] if item["rule"] == "quantity")
    source = _index(item for item in result["rows"] if item["rule"] in ("source_quantity", "period_quantity"))
    issues, affected = [], set()
    for key in sorted(by_work.keys() | by_report.keys()):
        lines, rows = by_work[key], by_report[key]
        fields = set(_QUANTITY)
        original = lines[0] if lines else rows[0]
        if len(lines) == len(rows) == 1:
            fields = _same_fields(lines[0], rows[0], _QUANTITY)
            fields.update(_check_history(source[key], tasks[key[0]], data))
            fields.update(_quantities(original, source[key], data["scope"]))
            if len(data["lines"]) == 1:
                fields.update(_same_fields(lines[0], result["summary"], _QUANTITY))
            if not _remaining_ok(original.get("approved"), original.get("actual"), original.get("remaining")):
                fields.add("remaining")
        if not fields:
            continue
        affected.add(key)
        issues.append(finding(" / ".join(key), "progress_balance", "fail",
                              "Số lưu không khớp dòng đối chiếu hoặc nguyên tắc còn lại bằng phê duyệt trừ thực hiện.",
                              **dict(zip(WORK, key)), mismatched_fields=sorted(fields), packet_id=source_id,
                              declared_remaining=original.get("remaining"), approved=original.get("approved"),
                              actual=original.get("actual")))
        _clear([*lines, *rows], fields | {"remaining"})
        for item in lines:
            item["inconsistent"] = True
        for item in rows:
            item.update(outcome="fail", detail="Giữ số liệu của công việc này để kiểm lại kết quả bàn giao.")
        if len(data["lines"]) == 1 and lines:
            result["summary"].update({field: lines[0][field] for field in fields | {"remaining"}})
    if issues:
        data["balance_issues"] = issues
        result["rows"].extend(issues)
    return affected


def _close(saved, expected):
    return saved is None if expected is None else _numeric(saved) and isclose(saved, expected, rel_tol=1e-12)


def _hours(line, work, records):
    if line.get("actual_hours") is None:
        return set()
    shifts = {(r["Day"], r["Shift"]): r["gross"] for r in work["shifts"]}
    actual, planned = Decimal(0), Decimal(0)
    for record in records:
        gross = shifts.pop((record["Day"], record["Shift"]), None)
        hours, plan = record["ActualHours"], record["PlannedHours"]
        start, end = interval(record)
        if (gross is None or not _numeric(hours) or hours < 0 or gross and not hours
                or hours * 60 > record["People"] * (end - start)):
            return {"actual_hours", "hour_variance"}
        actual += Decimal(str(hours))
        planned = planned + Decimal(str(plan)) if planned is not None and plan is not None else None
    if shifts or not records or not _close(line["actual_hours"], actual):
        return {"actual_hours", "hour_variance"}
    if not _close(line.get("planned_hours"), planned):
        return {"planned_hours", "hour_variance"}
    variance = actual - planned if planned is not None else None
    return set() if _close(line.get("hour_variance"), variance) else {"hour_variance"}


def _labor(result, progress, affected, source_id):
    data = result["data"]
    data.pop("balance_issues", None)
    by_work = _index(data["lines"])
    by_report = _index(item for item in result["rows"] if item["rule"] == "productivity")
    shifts = _index(item for item in result["rows"] if item["rule"] == "crew_shift")
    production = _index(progress["data"]["lines"])
    issues = []
    for key in sorted(by_work.keys() | by_report.keys()):
        lines, rows = by_work[key], by_report[key]
        fields = set(_HOURS)
        if len(lines) == len(rows) == len(production[key]) == 1:
            line, work = lines[0], production[key][0]
            fields = _same_fields(line, rows[0], _HOURS)
            fields.update(_hours(line, work, shifts[key]))
            if len(data["lines"]) == 1:
                fields.update(_same_fields(line, result["summary"], _HOURS))
            hours, actual, remaining = line.get("actual_hours"), work.get("period_actual"), work.get("remaining")
            if hours is not None and (not _numeric(hours) or hours < 0):
                fields.add("actual_hours")
            if key not in affected and "actual_hours" not in fields:
                productive = (hours and actual and work["period_rework"] == 0 and not work["inconsistent"])
                rate = Decimal(str(actual)) / Decimal(str(hours)) if productive else None
                required = Decimal(str(remaining)) * Decimal(str(hours)) / Decimal(str(actual)) if (
                    productive and remaining is not None) else None
                if not _close(line.get("productivity"), rate):
                    fields.add("productivity")
                if not _close(line.get("required_hours"), required):
                    fields.add("required_hours")
        if not fields and key not in affected:
            continue
        if fields:
            issues.append(finding(" / ".join(key), "labor_balance", "fail",
                                  "Giờ công hoặc năng suất lưu không khớp dòng rà soát và khối lượng cùng công việc.",
                                  **dict(zip(WORK, key)), mismatched_fields=sorted(fields), packet_id=source_id))
        affected.add(key)
        cleared = fields | {"productivity", "required_hours"}
        _clear([*lines, *rows], cleared)
        for item in rows:
            item.update(outcome="unknown", detail="Chờ kiểm lại căn cứ khối lượng và giờ công của công việc này.")
        if len(data["lines"]) == 1 and lines:
            result["summary"].update({field: lines[0][field] for field in cleared})
    result["summary"]["measured"] = sum(item.get("productivity") is not None for item in data["lines"])
    if issues:
        data["balance_issues"] = issues
        result["rows"].extend(issues)


def forecast_totals(lines):
    return dict(scenarios=len(lines), feasible_by_due=sum(r["meets_deadline"] is True for r in lines),
                late=sum(r["meets_deadline"] is False for r in lines),
                blocked=sum(r["outcome"] == "fail" for r in lines))


def _options(items):
    grouped = defaultdict(list)
    for item in items:
        grouped[(*_key(item), label(item["option"]))].append(item)
    return grouped


def _matches(line, row):
    # Do not equate True with 1, or a missing value with an explicit null.
    return all(f in line and f in row and encode(line[f]) == encode(row[f]) for f in _SCENARIO)


def _legacy_dates(line, task, cutoff):
    """Older packets lack the shift table. At least check dates against the original task."""
    if not task or line["deadline"] != task["BLFinish"] or line["previous_finish"] != task["Finish"]:
        return False
    finish, due = line["forecast_finish"], task["BLFinish"]
    if finish is None:
        return line["meets_deadline"] is None and line["shifts"] is None and line["outcome"] in ("unknown", "fail")
    if line["meets_deadline"] is not (day(finish) <= due if due else None):
        return False
    if task["ActualFinish"]:
        return finish == task["ActualFinish"] and line["shifts"] == 0 and line["outcome"] == "info"
    return (not task["restricted"] and finish > cutoff and type(line["shifts"]) is int and line["shifts"] > 0
            and line["outcome"] == ("unknown" if not due else "pass" if finish <= due else "warning"))


def validate_forecast(previous, source_id, affected, replay):
    schedule, _, _, result = previous
    tasks, cutoff = schedule["data"]["tasks"], schedule["data"]["scope"]["as_of"]
    lines = _options(result["data"]["lines"])
    rows = _options(r for r in result["rows"] if r["rule"] == "scenario")
    expected = _options(replay) if replay is not None else lines
    accepted = []
    for key in sorted(lines.keys() | rows.keys() | expected.keys()):
        saved, printed, recalculated = lines[key], rows[key], expected[key]
        held = key[:-1] in affected
        if not held and len(saved) == len(printed) == len(recalculated) == 1:
            if (_matches(saved[0], printed[0]) and _matches(saved[0], recalculated[0])
                    and (replay is not None or _legacy_dates(saved[0], tasks.get(key[0]), cutoff))):
                accepted.append(printed[0])
                continue
        if not held:
            result["rows"].append(finding(" / ".join(key), "forecast_balance", "fail",
                                          "Phương án lưu không khớp dòng báo cáo hoặc lịch và giờ công đã cung cấp.",
                                          **dict(zip(WORK, key)), option=key[-1], packet_id=source_id))
        _clear([*saved, *printed], _ESTIMATE)
        for item in [*saved, *printed]:
            item["outcome"] = "unknown"
            if "detail" in item:
                item["detail"] = "Giữ phương án chờ đối chiếu lại khối lượng, giờ công và lịch dự kiến."
        if printed:
            accepted.append(printed[0])
    totals = forecast_totals(accepted)
    if not affected and any(type(result["summary"].get(k)) is not int or result["summary"][k] != v
                            for k, v in totals.items()):
        result["rows"].append(finding(source_id, "forecast_totals", "fail",
                                      "Số tổng lưu không khớp các phương án. Đã đếm lại từng phương án.",
                                      packet_id=source_id, **totals))
    result["summary"] = dict(**totals, as_of=cutoff)


def validate_work_results(previous, args):
    """Keep accepted previous work items usable when one work item's balance is disputed."""
    if len(previous) < 2:
        return
    affected = _progress(previous[1], args["progress_id"], previous[0]["data"]["tasks"])
    if len(previous) >= 3:
        _labor(previous[2], previous[1], affected, args["labor_id"])
    return affected
