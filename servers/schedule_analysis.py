"""Dated, fixed-calendar FS networks and reproducible owner-supplied risk models."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from graphlib import CycleError, TopologicalSorter
from math import erf, floor, isfinite, sqrt
from random import Random

from servers.pc_sources import WORK, scope_of
from servers.storage import check, valid_id
from servers.tables import _date, _finding, _network, _object, _text, _work_clock


COMMON = ("schedule_id", "calendar_id", "as_of", "data_date")
RISK = "schedule_risk"
OPTIMIZE = "schedule_optimize"


def integer(value, low, high):
    check(type(value) is int and low <= value <= high, "BAD_SCHEDULE_INTEGER")
    return value


@dataclass
class Network:
    tasks: dict
    links: dict
    order: tuple
    calendar: dict
    data_date: str
    controls: dict
    report_id: str | None

    def clock(self, minutes):
        return _work_clock(self.calendar, self.data_date, minutes)


def _controls(source, config, calendar, ctx):
    """Resolve reviewed remaining quantities in a separate network supplied by Planning."""
    _object(source, ("type", "scope", "controls_report_id", "mapping", "rows"))
    report = ctx.json(source["controls_report_id"])
    data = report["data"]
    scope = scope_of(data)
    check(data["stage"] == "project_controls_report" and scope == source["scope"]
          and scope["as_of"] == config["as_of"] == report["summary"]["as_of"]
          and scope["utc_offset"] == calendar["utc_offset"], "CONTROLS_SCOPE_MISMATCH")
    mapping = source["mapping"]
    check(isinstance(mapping, dict) and 1 <= len(mapping) <= 64, "MISSING_CONTROLS_MAPPING")
    check(isinstance(data["scenarios"], list) and len(data["scenarios"]) <= 3000, "INVALID_CONTROLS_OPTIONS")
    grouped, selected, used = defaultdict(dict), {}, set()
    hours = {}
    for row in report["rows"]:
        if row["rule"] == "productivity" and row["outcome"] == "pass" and row.get("required_hours"):
            key = tuple(_text(row[k]) for k in WORK)
            check(key not in hours and type(row["required_hours"]) in (int, float)
                  and isfinite(row["required_hours"]) and row["required_hours"] > 0, "AMBIGUOUS_CONTROLS_HOURS")
            hours[key] = Decimal(str(row["required_hours"]))
    for line in data["scenarios"]:
        if line["outcome"] not in ("pass", "warning") or not line["shifts"]:
            continue
        key = tuple(_text(line[k]) for k in WORK)
        option = _text(line["option"])
        check(option not in grouped[key], "DUPLICATE_CONTROLS_OPTION")
        grouped[key][option] = line
    for activity, work in mapping.items():
        key = tuple(_text(_object(work, WORK)[k]) for k in WORK)
        check(key not in used and key in grouped and key in hours, "UNKNOWN_OR_DUPLICATE_CONTROLS_WORK")
        used.add(key)
        modes = grouped[key]
        check(len(modes) <= 12 and sum(mode["base"] is True for mode in modes.values()) == 1,
              "MISSING_CONTROLS_BASE_OR_EXCESS_MODES")
        for mode in modes.values():
            duration = integer(mode["shifts"], 1, 3660) * calendar["minutes"]
            stamp = _work_clock(calendar, config["data_date"], duration)
            check(stamp(duration, True)[:10] == mode["forecast_finish"], "CONTROLS_CALENDAR_MISMATCH")
            _date(mode["deadline"])
            people = integer(mode["people"], 1, 100000)
            check((duration-calendar["minutes"])*people < hours[key]*60 <= duration*people,
                  "CONTROLS_SHIFT_LENGTH_MISMATCH")
        selected[_text(activity)] = modes
    rows, applied = [], set()
    check(isinstance(source["rows"], list) and 0 < len(source["rows"]) <= 512, "BAD_CONTROLS_NETWORK")
    for row in source["rows"]:
        uid = row["activity_id"]
        if uid in selected:
            check(row["duration_work_min"] == "from_report", "MANUAL_CONTROLS_DURATION")
            base = next(mode for mode in selected[uid].values() if mode["base"] is True)
            row = {**row, "duration_work_min": str(base["shifts"] * calendar["minutes"])}
            applied.add(uid)
        rows.append(row)
    check(applied == selected.keys(), "UNUSED_CONTROLS_MAPPING")
    return rows, selected


def _load(args, config, ctx):
    check(config["schedule_id"] == args["schedule_id"], "SCHEDULE_REVISION_MISMATCH")
    check(_date(config["as_of"]) < _date(config["data_date"]), "DATA_DATE_NOT_AFTER_CUTOFF")
    calendar = ctx.json(config["calendar_id"])
    _work_clock(calendar, config["data_date"], 1)
    source = ctx.json(args["schedule_id"])
    controls, report_id = {}, None
    if source["type"] == "controls-forward-v1":
        rows, controls = _controls(source, config, calendar, ctx)
        report_id = source["controls_report_id"]
    else:
        _object(source, ("type", "rows"))
        check(source["type"] == "schedule-v1", "EXPECTED_SCHEDULE_OR_CONTROLS_LINK")
        rows = source["rows"]
    check(isinstance(rows, list) and len(rows) <= 512, "SPLIT_SCHEDULE_LINKS")
    tasks, predecessors, warnings = _network(rows)
    check(not warnings, "UNSUPPORTED_LINK_CONSTRAINT_OR_CALENDAR")
    check(1 <= len(tasks) <= 64, "SPLIT_SCHEDULE_ACTIVITIES")
    check(all(task[1] == calendar["calendar_id"] for task in tasks.values()), "WRONG_WORK_CALENDAR")
    links = {key: dict(sorted(predecessors[key].items())) for key in sorted(tasks)}
    try:
        order = tuple(TopologicalSorter(links).static_order())
    except CycleError as exc:
        raise ValueError("CYCLIC_SCHEDULE_LOGIC") from exc
    return Network(tasks, links, order, calendar, config["data_date"], controls, report_id)


def _distribution(spec, nominal):
    kind = spec["kind"]
    if kind == "fixed":
        _object(spec, ("kind",))
        return None
    check(kind in ("uniform", "triangular") and nominal > 0, "INVALID_DURATION_DISTRIBUTION")
    _object(spec, ("kind", "low", "high", "mode") if kind == "triangular" else ("kind", "low", "high"))
    low, high = (integer(spec[k], 1, 9999999) for k in ("low", "high"))
    check(low < high, "INVALID_DURATION_RANGE")
    if kind == "uniform":
        return lambda u: min(high, low + floor(u * (high-low+1)))
    mode = integer(spec["mode"], low, high)
    split = (mode-low)/(high-low)

    def draw(u):
        raw = (low + sqrt(u*(high-low)*(mode-low)) if u < split else
               high - sqrt((1-u)*(high-low)*(high-mode)))
        return floor(raw + 0.5)

    return draw


def _correlations(pairs, keys):
    """Sparse lower triangular factor of the requested latent normal correlation matrix."""
    n = len(keys)
    check(isinstance(pairs, list) and len(pairs) <= n*(n-1)//2, "MISSING_OR_EXCESS_CORRELATIONS")
    matrix = [[float(i == j) for j in range(n)] for i in range(n)]
    seen = set()
    for pair in pairs:
        _object(pair, ("a", "b", "rho"))
        a, b, rho = pair["a"], pair["b"], pair["rho"]
        check(a in keys and b in keys and a != b, "UNKNOWN_CORRELATION_PAIR")
        check(type(rho) in (int, float) and -1 <= rho <= 1 and isfinite(rho), "INVALID_CORRELATION")
        i, j = sorted((keys.index(a), keys.index(b)))
        check((i, j) not in seen, "DUPLICATE_CORRELATION")
        seen.add((i, j))
        matrix[i][j] = matrix[j][i] = rho
    factor = [[0.0]*n for _ in range(n)]
    for i in range(n):
        for j in range(i+1):
            r = matrix[i][j] - sum(factor[i][k]*factor[j][k] for k in range(j))
            if i == j:
                check(r >= -1e-10, "NON_PSD_CORRELATION")
                factor[i][j] = sqrt(max(0.0, r))
            elif factor[j][j]:
                factor[i][j] = r / factor[j][j]
            else:
                check(abs(r) <= 1e-10, "NON_PSD_CORRELATION")
    return [[(j, weight) for j, weight in enumerate(row) if weight] for row in factor]


def _risk(args, ctx):
    model = _object(ctx.json(args["risk_model_id"]), (*COMMON, "distributions", "correlations"))
    net = _load(args, model, ctx)
    milestone = _object(ctx.json(args["milestone_id"]), ("schedule_id", "activity_id", "target"))
    key = milestone["activity_id"]
    check(milestone["schedule_id"] == args["schedule_id"] and key in net.tasks, "WRONG_MILESTONE")
    target = datetime.fromisoformat(_text(milestone["target"]))
    check(target.tzinfo and target.isoformat().endswith(net.calendar["utc_offset"]), "MILESTONE_TIMEZONE")
    trials = integer(args["trials"], 100, 100000)
    rng = Random(integer(args["seed"], 0, 2147483647))
    distributions = model["distributions"]
    check(isinstance(distributions, dict) and distributions.keys() == net.tasks.keys(),
          "MISSING_OR_UNKNOWN_DURATION_DISTRIBUTION")
    methods = {k: _distribution(distributions[k], task[0]) for k, task in net.tasks.items()}
    random_keys = sorted(k for k, draw in methods.items() if draw)
    factors = _correlations(model["correlations"], random_keys)
    work = len(net.order) + sum(map(len, net.links.values())) + sum(map(len, factors))
    check(work*trials <= 24000000, "REDUCE_TRIALS_OR_SPLIT_NETWORK")
    durations = {k: task[0] for k, task in net.tasks.items()}
    finishes = []
    for _ in range(trials):
        normals = [rng.gauss(0, 1) for _ in random_keys]
        for activity, weights in zip(random_keys, factors):
            z = sum(weight*normals[j] for j, weight in weights)
            durations[activity] = methods[activity]((1 + erf(z / sqrt(2)))/2)
        end = {}
        for uid in net.order:
            end[uid] = durations[uid] + max((end[p]+lag for p, lag in net.links[uid].items()), default=0)
        finishes.append(end[key])
    finishes.sort()
    stamp = net.clock(finishes[-1])
    # Working minutes map monotonically to local timestamps. Find the first late trial.
    low, high = 0, trials
    while low < high:
        middle = (low+high)//2
        if datetime.fromisoformat(stamp(finishes[middle], True)) <= target:
            low = middle+1
        else:
            high = middle
    late = trials-low
    p50, p80 = (stamp(finishes[(trials*p+99)//100-1], True) for p in (50, 80))
    rows = [_finding(key, "risk", f"Đích {target.isoformat()}. P50 {p50}, P80 {p80}. "
                     f"Muộn {late}/{trials} lượt. Hạt giống {args['seed']}.", "warning" if late else "info"),
            _finding(args["schedule_id"], "risk_source",
                     f"Chốt {model['as_of']}, tính từ {model['data_date']}, lịch {model['calendar_id']}, "
                     f"mô hình {args['risk_model_id']}, mốc {args['milestone_id']}."),
            _finding(key, "risk_scope", f"{len(random_keys)} thời lượng biến thiên và "
                     f"{len(model['correlations'])} cặp tương quan chuẩn ẩn. Tính theo quan hệ FS. "
                     "Chưa cân bằng nhân lực hoặc xác nhận phân bố thực địa.")]
    if net.report_id:
        rows.append(_finding(net.report_id, "controls", "Dùng riêng thời lượng còn lại theo phương án gốc."))
    return dict(report_id=ctx.report(rows), p50=p50, p80=p80, late_trials=late)


def run(name, args, ctx):
    check(name in (RISK, OPTIMIZE), "UNKNOWN_SCHEDULE_ANALYSIS")
    fields = (("schedule_id", "risk_model_id", "milestone_id", "trials", "seed") if name == RISK else
              ("schedule_id", "constraints_id", "objective"))
    _object(args, fields)
    for field in fields:
        if field.endswith("_id"):
            valid_id(args[field])
    try:
        if name == RISK:
            return _risk(args, ctx)
        from servers.schedule_analysis_options import optimize
        check(args["objective"] in ("finish", "cost", "peak"), "INVALID_SCHEDULE_OBJECTIVE")
        config = ctx.json(args["constraints_id"])
        return optimize(args, ctx, _load(args, config, ctx), config)
    except (KeyError, IndexError, TypeError, ArithmeticError, AttributeError) as exc:
        raise ValueError("INVALID_SCHEDULE_ANALYSIS_SOURCE") from exc
