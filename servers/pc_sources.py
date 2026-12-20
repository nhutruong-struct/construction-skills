"""Read a bounded, dated project-controls extract. Never open Project or follow links."""
from collections import Counter
from datetime import date, datetime
import re

from servers import table_numbers
from servers.storage import check
from servers.tables import _table


SCOPE = {"project", "revision", "baseline_id", "as_of", "period_start", "utc_offset"}
WORK = ("TaskUID", "BOQ", "Area", "Unit")
TASKS = ("TaskUID", "WBS", "Name", "Area", "Summary", "Milestone", "Start", "Finish",
         "BLStart", "BLFinish", "ActualStart", "ActualFinish", "RemainingMin", "CalendarUID",
         "Constraint", "Manual", "BaselineID")
HEADERS = {
    "Tasks": TASKS,
    "Quantities": (*WORK, "Approved"),
    "PlanByDay": (*WORK, "Day", "Shift", "Planned"),
    "Progress": (*WORK, "Day", "Shift", "Ticket", "Revision", "Mode", "Gross", "Rework"),
    "Accepted": (*WORK, "Day", "Record", "Revision", "Mode", "Accepted"),
    "Resources": ("ResourceUID", "Capacity"),
    "Assignments": (*WORK, "Day", "Shift", "ResourceUID", "AssignmentUID", "Start", "End",
                    "People", "ActualHours", "PlannedHours"),
    "Options": (*WORK, "OptionUID", "People", "Base"),
    "Shifts": (*WORK, "Day", "Shift", "Start", "End", "Available", "SiteLimit", "Ready", "Skilled")
}


def finding(subject, rule, outcome, detail, **fields):
    return dict(subject=str(subject)[:512], rule=rule, outcome=outcome, detail=detail[:512], **fields)


def label(value):
    check(isinstance(value, str) and 0 < len(value) <= 96 and value.isprintable()
          and value == value.strip() and not value.startswith(("=", "@", "-", "+")), "PC_BAD_LABEL")
    return value


def number(value, *, canonical=False):
    return table_numbers.parse(value, r"[0-9]{1,12}(?:\.[0-9]{1,6})?", canonical=canonical,
                               error="PC_BAD_NUMBER")


def count(value, *, minimum=0):
    n = number(value)
    check(minimum <= n <= 100000 and int(n) == n, "PC_BAD_COUNT")
    return int(n)


def flag(value):
    check(str(value).lower() in ("0", "1", "true", "false"), "PC_BAD_FLAG")
    return str(value).lower() in ("true", "1")


def day(value):
    check(isinstance(value, str) and len(value) == 10 and date.fromisoformat(value).isoformat() == value,
          "PC_BAD_DATE")
    return value


def interval(row):
    def minute(value):
        # Native Excel time cells arrive as HH:MM:SS. Keep whole minutes only.
        check(isinstance(value, str) and re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d(?::00)?", value),
              "PC_BAD_CLOCK")
        return int(value[:2]) * 60 + int(value[3:5])

    start, end = minute(row.get("Start")), minute(row.get("End"))
    check(start < end, "PC_BAD_INTERVAL")
    return start, end


def history_gap(table, mode, task, records, period_start):
    """Check coverage separately for each task, BOQ line, area and unit."""
    if mode == "period":
        return "Chỉ có phát sinh trong kỳ. Cần lịch sử từ đầu công việc để lập lũy kế."
    if mode not in (None, "full"):
        return "Chưa nhận diện được phạm vi lịch sử của bảng."
    actual_start = task["ActualStart"]
    start = (task["BLStart"] if table == "PlanByDay" else actual_start) or task["Start"] or task["BLStart"]
    if not start and not mode:
        return "Thiếu ngày bắt đầu và khai báo phạm vi lịch sử."
    if start and start < period_start:
        first = min((r["Day"] for r in records), default=None)
        if first is None or first >= period_start:
            return "Công việc bắt đầu trước kỳ nhưng thiếu chứng từ của phần trước kỳ."
        if table == "Progress" and actual_start and first > actual_start:
            return "Nhật ký chưa bao phủ ngày bắt đầu thực tế của công việc."
    return None


def scope_of(asset):
    check(isinstance(asset, dict) and isinstance(asset.get("scope"), dict)
          and set(asset["scope"]) == SCOPE, "PC_BAD_SCOPE")
    scope = asset["scope"]
    for key in ("project", "revision"):
        label(scope[key])
    if scope["baseline_id"] is not None:
        label(scope["baseline_id"])
    check(day(scope["period_start"]) <= day(scope["as_of"]), "PC_BAD_PERIOD")
    check(isinstance(scope["utc_offset"], str)
          and re.fullmatch(r"[+-](?:(?:0\d|1[0-3]):[0-5]\d|14:00)", scope["utc_offset"]),
          "PC_BAD_OFFSET")
    return scope


def _project_xml(raw, scope, baseline_index):
    """Only local calendar dates of individual MSPDI tasks. Keep baseline selection explicit."""
    from defusedxml.ElementTree import fromstring
    from xml.etree.ElementTree import ParseError

    check(0 < len(raw) <= 4 * 1024**2, "PC_XML_SIZE")
    try:
        root = fromstring(raw.decode("utf-8-sig"), forbid_dtd=True)
    except (ValueError, ParseError) as exc:
        raise ValueError("PC_BAD_PROJECT_XML") from exc
    ns = "{http://schemas.microsoft.com/project}"
    check(root.tag == ns + "Project" and len(root.findall(ns + "Tasks")) == 1, "PC_BAD_PROJECT_XML")

    def local_day(raw_date):
        if not raw_date or raw_date == "NA":
            return None
        parsed = datetime.fromisoformat(raw_date)
        check(not parsed.tzinfo or parsed.isoformat().endswith(scope["utc_offset"]), "PC_XML_TIMEZONE")
        return parsed.date().isoformat()

    status_date = local_day(root.findtext(ns + "StatusDate"))
    check(not status_date or status_date == scope["as_of"], "PC_XML_STATUS_DATE")
    if scope["baseline_id"] is not None:
        check(type(baseline_index) is int and 0 <= baseline_index <= 10, "PC_XML_BASELINE_INDEX")
    tasks = []
    for task in root.find(ns + "Tasks").findall(ns + "Task"):
        row = {k: task.findtext(ns + k) for k in ("WBS", "Name", "Summary", "Milestone", "CalendarUID",
                                                 "Manual")}
        row["TaskUID"] = task.findtext(ns + "UID")
        if row["CalendarUID"] == "-1":
            row["CalendarUID"] = None
        row["Constraint"] = task.findtext(ns + "ConstraintType")
        for key in ("Start", "Finish", "ActualStart", "ActualFinish"):
            row[key] = local_day(task.findtext(ns + key))
        matches = [b for b in task.findall(ns + "Baseline")
                   if scope["baseline_id"] is not None and b.findtext(ns + "Number") == str(baseline_index)]
        check(len(matches) <= 1, "PC_DUPLICATE_BASELINE")
        if matches:
            for key in ("Start", "Finish"):
                row["BL" + key] = local_day(matches[0].findtext(ns + key))
        tasks.append(row)
    return tasks


def read_rows(asset, name, scope, ctx, notes):
    """One JSON envelope per table, with an optional separate flat file in the same store."""
    check(scope_of(asset) == scope and asset.get("table") == name, "PC_TABLE_OR_SCOPE_MISMATCH")
    check(("rows" in asset) != ("table_id" in asset), "PC_AMBIGUOUS_TABLE")
    allowed = (*HEADERS[name], "Project")
    rows = asset.get("rows")
    if "table_id" in asset:
        key = asset["table_id"]
        if ctx.kind(key) in ("xml", "txt") and name == "Tasks":
            rows = _project_xml(ctx.read(key), scope, asset.get("baseline_index"))
            notes.append(finding(key, "xml_subset", "warning",
                                 "Chỉ trích ngày của công việc và đường cơ sở đã chọn. Cần kiểm lại "
                                 "lịch, thời lượng, quan hệ, nguồn lực và các trường tùy biến."))
        else:
            rows = _table(ctx, key, ("ResourceUID",) if name == "Resources" else ("TaskUID",),
                          aliases=asset.get("columns"), allowed=allowed)
    check(isinstance(rows, list) and len(rows) <= 3000, "PC_TABLE_SIZE")
    if "expected_rows" in asset:
        check(count(asset["expected_rows"]) == len(rows), "PC_ROW_COUNT_MISMATCH")
    spec = table_numbers.number_format(asset)
    counts = {"RemainingMin", "Capacity", "People", "Available", "SiteLimit"}
    numeric = counts | {"Approved", "Planned", "Gross", "Rework", "Accepted", "ActualHours", "PlannedHours"}
    output = []
    for index, row in enumerate(rows, 1):
        check(isinstance(row, dict) and row.keys() <= set(allowed), "PC_UNKNOWN_COLUMN")
        check(row.get("Project", scope["project"]) == scope["project"], "PC_PROJECT_MISMATCH")
        entry = dict(row)
        for field in row:
            if field not in numeric:
                continue
            value = getattr(row, "numbers", {}).get(field, row[field])
            value = table_numbers.localize(value, spec, getattr(row, "line", index), field,
                                          integer=field in counts)
            # Keep a declared three-place value typed across the downstream second read.
            if type(value) is str and re.fullmatch(r"[0-9]{1,12}\.[0-9]{3}", value):
                value = number(value, canonical=True)
            entry[field] = value
        output.append(entry)
    return output


def import_tasks(args, ctx):
    source = ctx.json(args["source_id"])
    scope = scope_of(source)
    notes, tasks = [], {}
    rows = read_rows(source, "Tasks", scope, ctx, notes)
    ids = Counter(label(r.get("TaskUID")) for r in rows)
    check(all(n == 1 for n in ids.values()), "PC_DUPLICATE_UID")
    for pos, row in enumerate(rows, 1):
        uid = row["TaskUID"]
        if flag(row.get("Summary")):
            notes.append(finding(uid, "summary_task", "info", "Tách dòng tổng hợp.", source_row=pos))
            continue
        check(row.get("BaselineID", scope["baseline_id"]) == scope["baseline_id"], "PC_BASELINE_MISMATCH")
        dates = {k: day(row[k]) if row.get(k) else None
                 for k in ("Start", "Finish", "BLStart", "BLFinish", "ActualStart", "ActualFinish")}
        for prefix in ("", "BL", "Actual"):
            start, finish = dates[prefix + "Start"], dates[prefix + "Finish"]
            check(not finish or start and start <= finish, "PC_REVERSED_OR_INCOMPLETE_DATES")
        if any((dates[k] or "") > scope["as_of"] for k in ("ActualStart", "ActualFinish")):
            notes.append(finding(uid, "after_cutoff", "fail",
                                 "Tách việc có ngày thực tế sau ngày chốt.", source_row=pos))
            continue
        if not scope["baseline_id"] or not dates["BLFinish"]:
            dates.update(BLStart=None, BLFinish=None)
            notes.append(finding(uid, "baseline", "unknown", "Thiếu đường cơ sở để so mốc."))
        manual = flag(row.get("Manual") or False)
        constraint = row.get("Constraint")
        restricted = manual or constraint not in (None, "", "0", 0, "ASAP")
        if restricted:
            notes.append(finding(uid, "restricted", "warning",
                                 "Việc thủ công hoặc có ràng buộc. Giữ dự báo chờ kiểm tra."))
        task = dict(**dates, TaskUID=uid, Name=label(row["Name"]) if row.get("Name") else uid,
                    Milestone=flag(row.get("Milestone")), restricted=restricted, source_row=pos)
        for key in ("WBS", "Area", "CalendarUID", "Constraint"):
            task[key] = label(row[key]) if row.get(key) else None
        remaining = row.get("RemainingMin")
        task["RemainingMin"] = None if remaining in ("", None) else count(remaining)
        if dates["ActualFinish"]:
            check(not task["RemainingMin"], "PC_COMPLETED_WITH_REMAINING_DURATION")
        tasks[uid] = task
        notes.append(finding(uid, "task", "pass", "Đã ghép mã công việc trong bản trích.", **task))
    if not tasks:
        notes.append(finding(args["source_id"], "no_tasks", "unknown", "Chưa có công việc đủ dữ liệu."))
    return notes, dict(input_rows=len(rows), tasks=len(tasks), excluded=len(rows)-len(tasks)), dict(
        scope=scope, tasks=tasks)
