"""Check one local end-of-day schedule against a WBS register and Planning's report."""
from servers import planning_lookahead as planning
from servers.onboarding_schema import obj, pick


_TIMEZONE = "Asia/Ho_Chi_Minh"
_MAX_WBS = 128
_KINDS = ("summary", "work")
_EXTRA = ("calendar_id", "timezone", "wbs", "planning_report")


def input_schema():
    """Extend the lookahead input and compare only the reported forecast columns."""
    contract = planning.spec()
    base = contract["inputSchema"]["properties"]
    activity = contract["outputSchema"]["properties"]["activities"]["items"]["properties"]
    code = base["source"]
    wbs = obj(wbs_id=code, kind=pick(*_KINDS))
    row = obj(**{k: activity[k] for k in ("activity_id", "wbs_id", "forecast_start",
                                        "forecast_finish", "finish_variance_days")})
    report = obj(source=code, revision=code, data_date=base["data_date"], baseline_id=code,
                 calendar_id=code, activities=dict(type="array", items=row, minItems=0,
                                                  maxItems=planning._MAX_TASKS))
    return obj(**base, calendar_id=code, timezone=pick(_TIMEZONE),
               wbs=dict(type="array", items=wbs, minItems=0, maxItems=_MAX_WBS),
               planning_report=report)


def _wbs_index(rows):
    register = {}
    for row in planning._batch(rows, _MAX_WBS):
        planning._fields(row, "wbs_id kind")
        key = planning._code(row["wbs_id"])
        planning._require(key not in register, "DUPLICATE_WBS")
        planning._require(row["kind"] in _KINDS, "BAD_WBS_KIND")
        register[key] = row["kind"]
    return register


def _report_index(report):
    planning._fields(report, "source revision data_date baseline_id calendar_id activities")
    for field in ("source", "revision", "baseline_id", "calendar_id"):
        planning._code(report[field])
    planning._date(report["data_date"])
    rows = {}
    for row in planning._batch(report["activities"], planning._MAX_TASKS):
        planning._fields(row, "activity_id wbs_id forecast_start forecast_finish finish_variance_days")
        key = planning._code(row["activity_id"])
        planning._require(key not in rows, "DUPLICATE_PLANNING_ACTIVITY")
        planning._code(row["wbs_id"])
        planning._date(row["forecast_start"])
        planning._date(row["forecast_finish"])
        planning._integer(row["finish_variance_days"], -2 * planning._HORIZON, 2 * planning._HORIZON)
        rows[key] = row
    return rows


def evaluate(schedule):
    """Keep the full CPM result. Only a missing or summary WBS blocks an activity link."""
    planning._require(isinstance(schedule, dict) and all(k in schedule for k in _EXTRA), "BAD_FIELDS")
    planning._require(schedule["timezone"] == _TIMEZONE, "BAD_TIMEZONE")
    planning._code(schedule["calendar_id"])
    register = _wbs_index(schedule["wbs"])
    report = schedule["planning_report"]
    reported = _report_index(report)
    forecast = planning.run({k: v for k, v in schedule.items() if k not in _EXTRA})
    tasks = {row["activity_id"]: row for row in forecast["activities"]}
    issues, blocked = [], []

    def issue(code, subject, message):
        issues.append(dict(code=code, subject=subject, message=message))

    for field, code, title in (
        ("source", "PLANNING_SOURCE_MISMATCH", "Nguồn tiến độ"),
        ("revision", "PLANNING_REVISION_MISMATCH", "Lần sửa"),
        ("data_date", "PLANNING_DATE_MISMATCH", "Ngày chốt"),
        ("baseline_id", "PLANNING_BASELINE_MISMATCH", "Mã kế hoạch gốc"),
        ("calendar_id", "PLANNING_CALENDAR_MISMATCH", "Mã lịch làm việc"),
    ):
        if schedule[field] != report[field]:
            issue(code, field, f"{title} trong bản trích là {schedule[field]}, "
                  f"báo cáo Planning ghi {report[field]}.")

    used = {task["wbs_id"] for task in tasks.values()}
    for wbs in sorted(register.keys() - used):
        if register[wbs] == "work":
            issue("EXTRA_WBS", wbs, "Mã WBS thi công chưa gắn với công việc nào trong bản trích.")

    for key in sorted(tasks):
        task = tasks[key]
        wbs = task["wbs_id"]
        if wbs not in register:
            issue("MISSING_WBS", key, f"Công việc dùng mã {wbs} đang thiếu trong danh mục WBS.")
            blocked.append(key)
        elif register[wbs] == "summary":
            issue("SUMMARY_WBS", key, f"Công việc gắn vào nút tổng hợp {wbs}. Cần mã WBS thi công.")
            blocked.append(key)

        if key not in reported:
            issue("MISSING_PLANNING_ACTIVITY", key, "Báo cáo Planning thiếu công việc này.")
            continue
        other = reported[key]
        for field, code, title in (
            ("wbs_id", "PLANNING_WBS_MISMATCH", "Mã WBS"),
            ("forecast_start", "PLANNING_START_MISMATCH", "Ngày bắt đầu dự báo"),
            ("forecast_finish", "PLANNING_FINISH_MISMATCH", "Ngày kết thúc dự báo"),
            ("finish_variance_days", "PLANNING_VARIANCE_MISMATCH", "Chênh lệch kết thúc theo ngày làm việc"),
        ):
            if task[field] != other[field]:
                issue(code, key, f"{title} theo bản trích là {task[field]}, "
                      f"báo cáo Planning ghi {other[field]}.")

    for key in sorted(reported.keys() - tasks.keys()):
        issue("EXTRA_PLANNING_ACTIVITY", key, "Báo cáo Planning có công việc ngoài bản trích.")
    return dict(forecast=forecast, issues=issues, blocked_activities=blocked)
