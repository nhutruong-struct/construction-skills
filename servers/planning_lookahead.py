"""Read-only, end-of-day update of a small, single-calendar FS network."""
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date
from heapq import heapify, heappop, heappush
import re

from servers.onboarding_schema import obj, pick, string, tool


_CODE = r"[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*"
_STATES = ("not_started", "in_progress", "completed")
_MAX_TASKS, _MAX_PREDS, _MAX_HOLIDAYS = 64, 12, 128
_MAX_DURATION, _MAX_WINDOW, _HORIZON = 365, 42, 3660


def spec():
    def batch(items, limit, minimum=0):
        return {"type": "array", "items": items, "minItems": minimum, "maxItems": limit}

    def integer(lo, hi):
        return {"type": "integer", "minimum": lo, "maximum": hi}

    def nullable(value):
        return {"anyOf": [value, {"type": "null"}]}

    code = {**string(48), "pattern": "^" + _CODE + "$"}
    day = {**string(10), "minLength": 10, "format": "date"}
    status = pick(*_STATES)
    duration = integer(0, _MAX_DURATION)
    variance = integer(-2 * _HORIZON, 2 * _HORIZON)
    calendar = obj(weekdays={**batch(integer(1, 7), 7, 1), "uniqueItems": True},
                   holidays={**batch(day, _MAX_HOLIDAYS), "uniqueItems": True})
    base = dict(activity_id=code, wbs_id=code, baseline_start=day, baseline_finish=day,
                status=status, remaining_days=duration)
    link = obj(activity_id=code, relation=pick("FS"), lag_days=duration)
    activity = obj(**base, actual_start=nullable(day), actual_finish=nullable(day),
                   predecessors=batch(link, _MAX_PREDS))
    row = obj(**base, forecast_start=day, forecast_finish=day, start_variance_days=variance,
              finish_variance_days=variance, early_start=nullable(day), late_start=nullable(day),
              late_finish=nullable(day), float_days=nullable(integer(0, _HORIZON)),
              critical_predecessors=batch(code, _MAX_PREDS))
    blocker = obj(activity_id=code, reason=pick("unfinished", "lag"), lag_days=duration,
                  release_date=day)
    alert = obj(activity_id=code, signal=pick("pushed_out", "finish_late", "start_late",
                                             "critical", "on_track"),
                blockers=batch(blocker, _MAX_PREDS), recommendation=string(320))
    trace = dict(source=code, revision=code, baseline_id=code, data_date=day)
    return tool(
        "planning_lookahead",
        "Tính CPM và cảnh báo chậm từ bản trích WBS chốt cuối ngày. Một lịch chung "
        "(thứ Hai = 1), FS và lag theo ngày làm việc nguyên. Ngày thực tế chưa có dùng null. "
        "Baseline chỉ để so sánh. Không mở hoặc sửa P6, MS Project.",
        obj(**trace, calendar=calendar, lookahead_days=integer(1, _MAX_WINDOW),
            activities=batch(activity, _MAX_TASKS, 1)),
        obj(**trace, window_start=day, window_end=day, baseline_finish=day, forecast_finish=day,
            finish_variance_days=variance, late_count=integer(0, _MAX_TASKS),
            critical_path=batch(code, _MAX_TASKS), activities=batch(row, _MAX_TASKS, 1),
            lookahead=batch(alert, _MAX_TASKS)))


def _require(valid, error):
    if not valid:
        raise ValueError(error)


def _fields(value, names):
    _require(isinstance(value, dict) and value.keys() == set(names.split()), "BAD_FIELDS")


def _batch(values, maximum, minimum=0):
    _require(isinstance(values, list) and minimum <= len(values) <= maximum, "BAD_SIZE")
    return values


def _integer(value, low, high):
    _require(type(value) is int and low <= value <= high, "BAD_INTEGER")
    return value


def _code(value):
    _require(isinstance(value, str) and len(value) <= 48 and re.fullmatch(_CODE, value), "BAD_CODE")
    return value


def _date(value):
    _require(isinstance(value, str) and len(value) == 10, "BAD_DATE")
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise ValueError("BAD_DATE") from None
    _require(parsed.isoformat() == value, "BAD_DATE")
    return parsed


class _Calendar:
    """Index working days, including actuals before the cut and dates after it."""

    def __init__(self, config, cutoff):
        _fields(config, "weekdays holidays")
        weekdays = [_integer(v, 1, 7) for v in _batch(config["weekdays"], 7, 1)]
        holidays = {_date(v) for v in _batch(config["holidays"], _MAX_HOLIDAYS)}
        _require(len(set(weekdays)) == len(weekdays) and len(holidays) == len(config["holidays"]),
                 "DUPLICATE_CALENDAR_ENTRY")
        first = max(1, cutoff.toordinal() - _HORIZON)
        last = min(date.max.toordinal(), cutoff.toordinal() + _HORIZON)
        self.days = [d for d in map(date.fromordinal, range(first, last + 1))
                     if d.isoweekday() in weekdays and d not in holidays]
        self.first_open = bisect_right(self.days, cutoff)
        self.indices = {d: i for i, d in enumerate(self.days)}
        self.cutoff = cutoff

    def index(self, value):
        day = _date(value)
        _require(abs((day - self.cutoff).days) <= _HORIZON, "DATE_HORIZON")
        _require(day in self.indices, "NONWORKING_DATE")
        return self.indices[day]

    def stamp(self, index):
        if index is None:
            return None
        _require(0 <= index < len(self.days), "DATE_HORIZON")
        return self.days[index].isoformat()


@dataclass(frozen=True)
class _Task:
    wbs: str
    baseline_start: int
    baseline_finish: int
    status: str
    start: int | None
    finish: int | None
    remaining: int
    preds: dict[str, int]


def _tasks(rows, cal):
    tasks = {}
    for row in _batch(rows, _MAX_TASKS, 1):
        _fields(row, "activity_id wbs_id baseline_start baseline_finish status actual_start "
                     "actual_finish remaining_days predecessors")
        key = _code(row["activity_id"])
        _require(key not in tasks, "DUPLICATE_ACTIVITY")
        bs, bf = cal.index(row["baseline_start"]), cal.index(row["baseline_finish"])
        _require(bs <= bf, "BASELINE_ORDER")
        start = None if row["actual_start"] is None else cal.index(row["actual_start"])
        finish = None if row["actual_finish"] is None else cal.index(row["actual_finish"])
        remaining = _integer(row["remaining_days"], 0, _MAX_DURATION)
        state = row["status"]
        _require(state in _STATES and (start is None) == (state == "not_started")
                 and (finish is not None) == (state == "completed")
                 and (remaining == 0) == (state == "completed"), "STATUS_CONFLICT")
        _require(all(i is None or i < cal.first_open for i in (start, finish)), "FUTURE_ACTUAL")
        _require(finish is None or start <= finish, "ACTUAL_ORDER")
        preds = {}
        for link in _batch(row["predecessors"], _MAX_PREDS):
            _fields(link, "activity_id relation lag_days")
            pred = _code(link["activity_id"])
            _require(link["relation"] == "FS", "UNSUPPORTED_RELATION")
            _require(pred not in preds, "DUPLICATE_PREDECESSOR")
            preds[pred] = _integer(link["lag_days"], 0, _MAX_DURATION)
        tasks[key] = _Task(_code(row["wbs_id"]), bs, bf, state, start, finish, remaining, preds)
    return tasks


def _network(tasks):
    children = {key: [] for key in tasks}
    degree = {key: len(t.preds) for key, t in tasks.items()}
    for key, task in tasks.items():
        for pred in task.preds:
            _require(pred in tasks, "MISSING_PREDECESSOR")
            children[pred].append(key)
    ready = [key for key in tasks if not degree[key]]
    heapify(ready)
    order = []
    while ready:
        key = heappop(ready)
        order.append(key)
        for child in children[key]:
            degree[child] -= 1
            if not degree[child]:
                heappush(ready, child)
    _require(len(order) == len(tasks), "CYCLE")
    return order, children


def _cpm(tasks, first_open):
    order, children = _network(tasks)
    early, finish, late = {}, {}, {}
    for key in order:
        task = tasks[key]
        # Inclusive finishes. A zero-lag FS successor starts on the next working day.
        release = first_open
        for pred, lag in task.preds.items():
            after = finish[pred] + 1 + lag
            if task.start is not None:
                _require(tasks[pred].finish is not None and after <= task.start, "ACTUAL_FS_CONFLICT")
            release = max(release, after)
        if task.finish is None:
            early[key] = release
            finish[key] = release + task.remaining - 1
        else:
            finish[key] = task.finish
    end = max(finish.values())
    # Completed nodes retain actuals and have no float in the remaining network.
    for key in reversed(early):
        latest_finish = min((late[c] - 1 - tasks[c].preds[key] for c in children[key]),
                            default=end)
        late[key] = latest_finish - tasks[key].remaining + 1
    return early, finish, late


def _alert(key, task, row, finish, cal, window_end):
    blockers = []
    for pred, lag in task.preds.items():
        release = finish[pred] + 1 + lag
        if release > cal.first_open:
            reason = "unfinished" if finish[pred] >= cal.first_open else "lag"
            blockers.append(dict(activity_id=pred, reason=reason, lag_days=lag,
                                 release_date=cal.stamp(release)))
    # The latest release drives the start. Preserve ties and other open links.
    blockers.sort(key=lambda b: b["activity_id"])
    blockers.sort(key=lambda b: b["release_date"], reverse=True)
    if row["early_start"] > window_end:
        signal = "pushed_out"
    elif row["finish_variance_days"] > 0:
        signal = "finish_late"
    elif row["start_variance_days"] > 0:
        signal = "start_late"
    elif row["float_days"] == 0:
        signal = "critical"
    else:
        signal = "on_track"
    if blockers:
        link = blockers[0]
        action = (f"Đối chiếu bàn giao {link['activity_id']} và thời gian chờ "
                  f"{link['lag_days']} ngày làm việc. Sớm nhất có thể bắt đầu {link['release_date']}.")
        if signal == "pushed_out":
            action += " Báo việc chuyển sang kỳ sau cho đầu mối điều phối."
    elif row["finish_variance_days"] > 0:
        action = (f"Xác minh {task.remaining} ngày còn lại với hiện trường. "
                  f"Dự báo trễ {row['finish_variance_days']} ngày so với mốc {row['baseline_finish']}. ")
        if row["float_days"] == 0:
            action += "Rà phương án rút ngắn phần việc còn lại."
        else:
            action += f"Kiểm tra khả năng hoàn tất chậm nhất ngày {row['late_finish']} để giữ mốc cuối."
    elif task.start is not None:
        action = f"Đối chiếu khối lượng còn lại với năng suất để giữ mốc {row['forecast_finish']}."
    else:
        action = f"Kiểm tra điều kiện bàn giao mặt bằng và vật tư trước ngày {row['early_start']}."
    if row["float_days"] == 0:
        action += " Ưu tiên kiểm tra vì dự trữ bằng 0."
    return dict(activity_id=key, signal=signal, blockers=blockers, recommendation=action)


def run(args):
    """Forecast the supplied snapshot. No external state, file access or updates."""
    _fields(args, "source revision baseline_id data_date calendar lookahead_days activities")
    trace = {k: _code(args[k]) for k in ("source", "revision", "baseline_id")}
    cal = _Calendar(args["calendar"], _date(args["data_date"]))
    span = _integer(args["lookahead_days"], 1, _MAX_WINDOW)
    limit = cal.first_open + span - 1
    window_end = cal.stamp(limit)
    tasks = _tasks(args["activities"], cal)
    early, finish, late = _cpm(tasks, cal.first_open)
    end = max(finish.values())
    baseline = max(t.baseline_finish for t in tasks.values())
    critical = {k for k in early if early[k] == late[k]}
    drivers, rows, alerts = {}, [], []
    for key, ef in finish.items():
        task = tasks[key]
        start = task.start if task.start is not None else early[key]
        lf = late[key] + task.remaining - 1 if key in late else None
        drivers[key] = sorted(p for p, lag in task.preds.items()
                              if key in critical and p in critical and finish[p] + 1 + lag == early[key])
        row = dict(activity_id=key, wbs_id=task.wbs, status=task.status,
                   remaining_days=task.remaining, baseline_start=cal.stamp(task.baseline_start),
                   baseline_finish=cal.stamp(task.baseline_finish), forecast_start=cal.stamp(start),
                   forecast_finish=cal.stamp(ef), start_variance_days=start - task.baseline_start,
                   finish_variance_days=ef - task.baseline_finish, early_start=cal.stamp(early.get(key)),
                   late_start=cal.stamp(late.get(key)), late_finish=cal.stamp(lf),
                   float_days=late[key] - early[key] if key in early else None,
                   critical_predecessors=drivers[key])
        rows.append(row)
        if key in early and min(early[key], task.baseline_start) <= limit:
            alerts.append(_alert(key, task, row, finish, cal, window_end))

    # Return one reproducible chain. Rows retain every tied critical edge.
    path = []
    if early:
        key = min(k for k in critical if finish[k] == end)
        path.append(key)
        while drivers[key]:
            key = drivers[key][0]
            path.append(key)
        path.reverse()
    alerts.sort(key=lambda a: (early[a["activity_id"]], a["activity_id"]))
    return dict(**trace, data_date=args["data_date"], window_start=cal.stamp(cal.first_open),
                window_end=window_end, baseline_finish=cal.stamp(baseline), forecast_finish=cal.stamp(end),
                finish_variance_days=end - baseline, late_count=sum(r["finish_variance_days"] > 0 for r in rows),
                critical_path=path, activities=rows, lookahead=alerts)
