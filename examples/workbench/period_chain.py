"""Replay the isolated W30/W31 handoff with actual Hub result IDs. No live planning system."""
import argparse
from copy import deepcopy
import csv
from datetime import date, timedelta
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

from examples.workbench import extended, options, pc, practice, trial
from servers import pc_review as control, period_report, runtime, tables
from servers.storage import Project, check, encode
from servers.workbench_input import _local


PERIOD = "project_controls_reconcile_periods"
CUTOFF = "2026-07-27"
SCOPE = dict(pc.SCOPE, revision="R04", period_start=CUTOFF, as_of=CUTOFF)
CALENDAR = dict(options.CALENDAR, holidays=["2026-07-29"])
START = "2026-07-28"
UID, SIDE, HANDOVER = "001", "002", "003"
HORIZON = 5


class _Replay:
    def __init__(self, ctx):
        self.ctx = ctx
        self.steps = []
        self.receipts = {}

    def register(self, value, kind="json"):
        identifier = self.ctx.put(kind, value)
        check(self.ctx.read(identifier) == encode(value), "PERIOD_CHAIN_INPUT_CHANGED")
        return identifier

    def call(self, label, tool, args):
        check(label not in self.receipts, "PERIOD_CHAIN_DUPLICATE_STAGE")
        result = runtime.run(self.ctx, tool, deepcopy(args))
        evidence = {}
        if "report_id" in result:
            rows = self.ctx.rows(result["report_id"])
            evidence["report_sha256"] = sha256(encode(rows)).hexdigest()
        for field in ("result_id", "scenario_id", "schedule_id"):
            if field in result:
                evidence[field + "_sha256"] = self.ctx.revision(result[field])
        self.receipts[label] = result
        self.steps.append(dict(stage=label, tool=tool, args=args, response=result, **evidence))
        return result

    def review(self, label, tool, **args):
        result = self.call(label, tool, args)
        key = result["result_id"]
        doc = self.ctx.json(key)
        trace = doc.get("trace", {})
        check(trace.get("tool") == tool and trace.get("inputs_sha256") == sha256(encode(args)).hexdigest(),
              "PERIOD_CHAIN_WRONG_TRACE")
        for source in trace["sources"]:
            check(source["sha256"] == self.ctx.revision(source["id"]), "PERIOD_CHAIN_CHANGED_SOURCE")
        check(set(args.values()) <= {r["id"] for r in trace["sources"]}, "PERIOD_CHAIN_MISSING_SOURCE")
        if tool in control.STAGES:
            check(doc["data"]["inputs"] == args, "PERIOD_CHAIN_WRONG_INPUTS")
        return key, doc


def _dates(calendar):
    """Enumerate the same single daily shift independently from the date solver."""
    check(set(calendar) == set(CALENDAR) and calendar["minutes"] == 480 and calendar["start"] == "08:00"
          and calendar["utc_offset"] == SCOPE["utc_offset"], "PERIOD_UNSUPPORTED_SHIFT")
    days = []
    for offset in range(60):
        day = date.fromisoformat(START) + timedelta(days=offset)
        if day.isoweekday() in calendar["weekdays"] and day.isoformat() not in calendar["holidays"]:
            days.append(day.isoformat())
        if len(days) == HORIZON:
            return days
    raise ValueError("PERIOD_SHORT_CALENDAR")


def _options(days):
    settings = deepcopy(pc.sources()["pc-options"])
    shift = settings["calendar"]["rows"][0]
    settings["scope"] = SCOPE.copy()
    settings["calendar"] = dict(scope=SCOPE.copy(), table="Shifts", rows=[dict(shift, Day=day) for day in days])
    return settings


def _week(session, assets, label, days=None):
    """Register the actual exports in the same store. Never use the sample placeholder IDs."""
    names = ["pc-tasks", "pc-boq", "pc-plan", "pc-diary", "pc-qa"]
    if days:
        names += ["pc-hours", "pc-resources"]
    ids = {key: session.register(assets[key]) for key in names}
    if days:
        ids["pc-options"] = session.register(_options(days))
    docs = {}
    for index, (name, params) in enumerate(pc.requests().items()):
        args = {k: ids[v] for k, v in params.items()}
        key, doc = session.review(label + "/" + name, name, **args)
        docs[name] = doc
        if index < len(control.PREVIOUS):
            ids[pc.requests()[control.REPORT][control.PREVIOUS[index]]] = key
        if name == control.PROGRESS and not days:
            break
    return ids, docs


def _crosscheck(old, current, days):
    previous = old[control.PROGRESS]["summary"]
    report = current[control.REPORT]
    summary = report["summary"]
    check((previous["planned"], previous["actual"], previous["accepted"]) == (650, 600, 540),
          "PERIOD_OPENING_MISMATCH")
    task = current[control.IMPORT]["data"]["tasks"][UID]
    prior = old[control.IMPORT]["data"]["tasks"][UID]
    check(all(task[k] == prior[k] for k in ("TaskUID", "Area", "WBS", "BLStart", "BLFinish", "CalendarUID"))
          and task["CalendarUID"] == "CAL01" and task["WBS"] == "1.1"
          and not task["restricted"] and task["RemainingMin"] == 2400, "PERIOD_TASK_CHANGED")
    items = current[control.PROGRESS]["data"]["lines"]
    check(len(items) == 1 and all(items[0][k] == v for k, v in pc.WALL.items()), "PERIOD_WORK_CHANGED")
    check((summary["period_actual"], summary["period_accepted"], summary["period_planned"],
           summary["approved"], summary["planned"], summary["accepted"]) == (100, 90, 130, 1000, 780, 630),
          "PERIOD_MEASURES_CHANGED")
    adjustment = summary["actual"] - previous["actual"] - summary["period_actual"]
    check(adjustment in (0, -5) and summary["remaining"] == 300 - adjustment
          and summary["pending"] == 70 + adjustment, "PERIOD_CLOSING_MISMATCH")
    hours = report["data"]["crew_shifts"]
    check(len(hours) == 1 and hours[0]["subject"] == "A27" and hours[0]["Day"] == CUTOFF
          and hours[0]["People"] == 12 and hours[0]["Start"] == "08:00" and hours[0]["End"] == "16:00"
          and hours[0]["TaskUID"] == UID and hours[0]["ResourceUID"] == "N1"
          and summary["planned_hours"] == 96 and summary["actual_hours"] == 80
          and summary["productivity"] == 1.25 and summary["required_hours"] * 5 == 4 * summary["remaining"],
          "PERIOD_CREW_HOURS")
    forecasts = {line["option"]: line for line in report["data"]["scenarios"]}
    check(set(forecasts) == {"A", "B"}, "PERIOD_MISSING_OPTION")
    for mode, expected_people in (("A", 8), ("B", 10)):
        row = forecasts[mode]
        shifts = (summary["required_hours"] + 8 * expected_people - 1) // (expected_people * 8)
        check(row["shifts"] == shifts and row["people"] == expected_people and row["forecast_finish"] == days[shifts - 1]
              and row["deadline"] == task["BLFinish"] and row["base"] == (mode == "A"), "PERIOD_FORECAST_MISMATCH")
    return task, forecasts, adjustment


def _network_rows(task, mode):
    wall = dict(options.row(UID, mode["shifts"] * 480), wbs_id=task["WBS"])
    return [wall, dict(options.row(SIDE, 480), wbs_id="1.2"),
            dict(options.row(HANDOVER, 0, UID), wbs_id="1.3"),
            dict(options.row(HANDOVER, 0, SIDE), wbs_id="1.3")]


def _validate_network(rows, calendar):
    _dates(calendar)
    check(all(row["calendar_id"] == calendar["calendar_id"] for row in rows), "PERIOD_MIXED_CALENDARS")
    check(all(row["relation"] == "FS" and row["lag_work_min"].isdigit()
              if row["predecessor_id"] else not row["relation"] for row in rows), "PERIOD_UNSUPPORTED_RELATION")


def _schedule(session, task, mode, report_id, calendar):
    rows = _network_rows(task, mode)
    _validate_network(rows, calendar)
    text = StringIO(newline="")
    writer = csv.DictWriter(text, fieldnames=tables.ACTIVITY)
    writer.writeheader()
    writer.writerows(rows)
    imported = session.call("network", "schedule_import", dict(
        source_id=session.register(text.getvalue().encode("utf-8-sig"), "csv"), format="csv",
        mapping_id=session.register(dict(columns={}))))
    check(imported["warnings"] == 0 and imported["activities"] == 3, "PERIOD_NETWORK_WARNING")
    network_id = imported["schedule_id"]
    original = session.ctx.json(network_id)
    check(original == dict(type="schedule-v1", rows=rows), "PERIOD_NETWORK_MISMATCH")
    calendar_id = session.register(calendar)
    cpm = session.call("cpm", "schedule_cpm", dict(schedule_id=network_id, calendar_id=calendar_id, data_date=START))
    plan = dict(activity_id=UID, wbs_id=task["WBS"], baseline_start=task["BLStart"], baseline_finish=task["BLFinish"],
                actual_start=task["ActualStart"], actual_finish=None, remaining_days=mode["shifts"],
                status="in_progress", predecessors=[])
    look = session.call("lookahead", "planning_lookahead", dict(source=network_id, revision=SCOPE["revision"],
                        baseline_id=SCOPE["baseline_id"], data_date=CUTOFF, lookahead_days=14, activities=[plan],
                        calendar={k: calendar[k] for k in ("weekdays", "holidays")}))
    check(cpm["finish"] == mode["forecast_finish"] + "T16:00:00+07:00"
          and look["forecast_finish"] == mode["forecast_finish"], "PERIOD_FORECAST_DIVERGENCE")
    # The network stores integer minutes. The optimizer independently binds the wall
    # modes to the saved controls report via its explicit from_report marker.
    linked = deepcopy(original["rows"])
    linked[0]["duration_work_min"] = "from_report"
    forward = dict(type="controls-forward-v1", controls_report_id=report_id, scope=SCOPE.copy(),
                   mapping={UID: pc.WALL.copy()}, rows=linked)
    params = dict(schedule_id=session.register(forward), calendar_id=calendar_id, as_of=CUTOFF, data_date=START)
    return cpm, look, params, rows


def _risk(session, common, target, minutes):
    dist = {UID: dict(kind="triangular", low=minutes-480, mode=minutes, high=minutes+480),
            SIDE: dict(kind="fixed"), HANDOVER: dict(kind="fixed")}
    model = dict(**common, distributions=dist, correlations=[])
    milestone = dict(schedule_id=common["schedule_id"], activity_id=HANDOVER, target=target)
    args = dict(schedule_id=common["schedule_id"], risk_model_id=session.register(model),
                milestone_id=session.register(milestone), trials=1000, seed=42)
    first = session.call("risk", "schedule_risk", args)
    second = session.call("risk-repeat", "schedule_risk", args)
    check(session.ctx.rows(first["report_id"]) == session.ctx.rows(second["report_id"])
          and all(first[k] == second[k] for k in ("p50", "p80", "late_trials")), "PERIOD_RISK_REPLAY")
    return dict(**first, target=target, trials=args["trials"], seed=args["seed"], distributions=dist)


def _capacity(common, limit):
    crews = {"N1": dict(people=8, skills=["wall"], unavailable_slots=[]),
             "N2": dict(people=2, skills=["wall"], unavailable_slots=[]),
             "N3": dict(people=2, skills=["side"], unavailable_slots=[])}
    modes = [dict(id="A", crews=["N1"], duration_work_min="from_report", cost_vnd=8000000),
             dict(id="B", crews=["N1", "N2"], duration_work_min="from_report", cost_vnd=8800000)]
    side = [dict(id="S", crews=["N3"], duration_work_min=480, cost_vnd=500000)]
    finish = [dict(id="M", crews=[], duration_work_min=0, cost_vnd=0)]
    activities = {UID: options._activity("B", "wall", HORIZON, modes),
                  SIDE: options._activity("C", "side", HORIZON, side),
                  HANDOVER: options._activity(None, None, HORIZON, finish)}
    return dict(**common, slot_minutes=480, horizon_slots=HORIZON, node_limit=10000,
                people_limit=limit, area_limits={"B": 10, "C": 2}, crews=crews, activities=activities)


def _daily(plan, days, settings):
    people = [0] * len(days)
    check(set(plan["activities"]) == set(settings["activities"]), "PERIOD_ACTIVITY_SET")
    for uid, row in plan["activities"].items():
        if uid == HANDOVER:
            continue
        first, last = row["start_slot"], row["end_slot"]
        check(0 <= first < last <= len(days) and row["start"] == days[first] + "T08:00:00+07:00"
              and row["finish"] == days[last-1] + "T16:00:00+07:00"
              and sum(settings["crews"][k]["people"] for k in row["crews"]) == row["people"],
              "PERIOD_STAFFING_CALENDAR")
        for i in range(first, last):
            people[i] += row["people"]
    check(max(people) == plan["peak"] <= settings["people_limit"]
          and sum(item["cost_vnd"] for item in plan["activities"].values()) == plan["cost_vnd"],
          "PERIOD_PLAN_TOTALS")
    return people


def _scenarios(session, common, days, report_id):
    plans, daily = {}, [{"day": day} for day in days]
    for name, objective, limit in (("finish", "finish", 12), ("peak", "peak", 12), ("blocked", "finish", 7)):
        settings = _capacity(common, limit)
        args = dict(schedule_id=common["schedule_id"], constraints_id=session.register(settings), objective=objective)
        out = session.call(name, "schedule_optimize", args)
        scenario = session.ctx.json(out["scenario_id"])
        check(all(scenario[k] == v for k, v in {**common, **args}.items())
              and scenario["controls_report_id"] == report_id and not scenario["limit_hit"],
              "PERIOD_SCENARIO_SCOPE")
        plans[name] = scenario
        if name == "blocked":
            check(not scenario["feasible"] and scenario["status"] == "infeasible"
                  and scenario["solution"] is None, "PERIOD_BAD_BLOCKED_OPTION")
            continue
        check(scenario["feasible"] and scenario["status"] == "optimal_on_grid", "PERIOD_GRID_NOT_PROVEN")
        for line, count in zip(daily, _daily(scenario["solution"], days, settings), strict=True):
            line[name] = count
    fast, reduced = plans["finish"]["solution"], plans["peak"]["solution"]
    check(fast["peak"] > reduced["peak"] and fast["finish"] < reduced["finish"], "PERIOD_PEAK_TRADEOFF")
    return plans, daily


def _decisions(session, docs, plans, risk):
    summary = docs[control.REPORT]["summary"]
    quick, low = plans["finish"]["solution"], plans["peak"]["solution"]
    receipts = session.receipts
    return [
        dict(owner="QS và QA/QC", item=f'Đối chiếu {summary["pending"]} m² chưa có xác nhận nghiệm thu.',
             source=receipts["W31/" + control.PROGRESS]["result_id"]),
        dict(owner="Chỉ huy trưởng", item="Xác minh 80 giờ công so với 96 giờ kế hoạch của tổ N1 ngày 27/07.",
             source=receipts["W31/" + control.LABOR]["result_id"]),
        dict(owner="Kỹ sư tiến độ", item=f'Kiểm mốc cơ sở 30/07, ngày nghỉ 29/07 và P80 {risk["p80"]}.',
             source=risk["report_id"]),
        dict(owner="PM", item=f'So lịch sớm nhất {quick["finish"][:10]} với lịch giảm đỉnh từ {quick["peak"]} '
             f'xuống {low["peak"]} người, xong {low["finish"][:10]}. Kiểm chi phí và khả năng giao mặt bằng.',
             source=receipts["finish"]["scenario_id"], comparison=receipts["peak"]["scenario_id"]),
        dict(owner="PM và chỉ huy trưởng", item="Chưa có lịch đáp ứng giới hạn 7 người. Xác minh lại giả định nguồn lực.",
             source=receipts["blocked"]["scenario_id"]),
    ]


def _unsupported(rows, calendar):
    # Negative cases remain separate from the dated, supported network.
    results = []
    for code, label in (("PERIOD_UNSUPPORTED_SHIFT", "Nhiều ca một ngày"),
                        ("PERIOD_MIXED_CALENDARS", "Hai lịch công việc"),
                        ("PERIOD_UNSUPPORTED_RELATION", "Liên kết bắt đầu – bắt đầu")):
        acts, clock = deepcopy(rows), deepcopy(calendar)
        if code == "PERIOD_UNSUPPORTED_SHIFT":
            clock["shifts"] = ["08:00", "16:00"]
        elif code == "PERIOD_MIXED_CALENDARS":
            acts[1]["calendar_id"] = "OTHER"
        else:
            acts[-1]["relation"] = "SS"
        try:
            _validate_network(acts, clock)
        except ValueError as exc:
            check(str(exc) == code, "PERIOD_UNEXPECTED_REJECTION")
            results.append(dict(reason=code, description=label, status="Chưa tính"))
        else:
            raise ValueError("PERIOD_ACCEPTED_UNSUPPORTED_NETWORK")
    return results


def _ledger(previous, current):
    # Check the actual source rows, not just totals which can remain unchanged when two lines are swapped.
    for section, count in ((previous, 5), (current, 6)):
        for key in ("pc-plan", "pc-diary", "pc-qa"):
            check(section[key]["history_mode"] == "full" and len(section[key]["rows"]) == count,
                  "PERIOD_HISTORY_LINK")
    check(previous["pc-boq"]["rows"] == current["pc-boq"]["rows"]
          and {r["Day"]: r for r in previous["pc-plan"]["rows"]} ==
              {r["Day"]: r for r in current["pc-plan"]["rows"] if r["Day"] != CUTOFF},
          "PERIOD_PLAN_LINK")
    old = {r["Ticket"]: r for r in previous["pc-diary"]["rows"]}
    now = {r["Ticket"]: r for r in current["pc-diary"]["rows"]}
    check(old.keys() == {f"T{day}" for day in range(20, 25)} and now.keys() == old.keys() | {"T27"}
          and old["T24"]["Gross"] == 120 and old["T24"]["Revision"] == "A"
          and all(now[k] == old[k] for k in old if k != "T24"), "PERIOD_DIARY_LINK")
    correction = now["T24"]["Gross"] - old["T24"]["Gross"]
    check(now["T24"] in (old["T24"], dict(old["T24"], Gross=115, Revision="B"))
          and now["T27"]["Day"] == CUTOFF and now["T27"]["Gross"] == 100, "PERIOD_TICKET_REPLACEMENT")
    accepted = {r["Record"]: r for r in current["pc-qa"]["rows"]}
    check(accepted.keys() == {f"BB{day}" for day in (20, 21, 22, 23, 24, 27)}
          and all(accepted.get(r["Record"]) == r for r in previous["pc-qa"]["rows"])
          and accepted.get("BB27", {}).get("Accepted") == 90 and accepted["BB27"]["Day"] == CUTOFF,
          "PERIOD_ACCEPTANCE_LINK")
    return correction


def _chain(session, period_id):
    source = session.ctx.json(period_id)
    data = source["data"]
    check(source["summary"].get("actual") is not None and source["summary"].get("held") == 0
          and source["summary"].get("hours_held") == 0 and data.get("opening_inputs")
          and data.get("progress_inputs") and data.get("schedule_inputs"), "PERIOD_SOURCE_ON_HOLD")
    current = {**data["progress_inputs"], **data["schedule_inputs"]}
    check(set(data["schedule_inputs"]) == {"pc-tasks", "pc-hours", "pc-resources"}
          and set(data["progress_inputs"]) == {"pc-boq", "pc-plan", "pc-diary", "pc-qa"}
          and all(asset["scope"] == SCOPE for asset in current.values()), "PERIOD_SCOPE_MISMATCH")
    prior = data["opening_inputs"]
    check(set(prior) == {"pc-tasks", *data["progress_inputs"]}
          and all(asset["scope"] == pc.SCOPE for asset in prior.values()), "PERIOD_WRONG_OPENING")
    correction = _ledger(prior, current)
    days = _dates(CALENDAR)
    opening_ids, opening = _week(session, prior, "W30")
    ids, docs = _week(session, current, "W31", days)
    task, modes, adjustment = _crosscheck(opening, docs, days)
    report = docs[control.REPORT]
    summary = report["summary"]
    check(all(summary[k] == source["summary"].get(k) for k in
              ("planned", "actual", "accepted", "remaining", "pending", "required_hours", "productivity",
               "actual_hours", "period_planned", "period_actual", "period_accepted"))
          and adjustment == source["summary"]["actual_adjustment"] == correction, "PERIOD_RESULT_DIVERGENCE")
    report_id = session.receipts["W31/" + control.REPORT]["result_id"]
    cpm, look, common, rows = _schedule(session, task, modes["A"], report_id, CALENDAR)
    risk = _risk(session, common, cpm["finish"], modes["A"]["shifts"] * CALENDAR["minutes"])
    plans, daily = _scenarios(session, common, days, report_id)
    return dict(status="draft", scope=SCOPE.copy(), period_id=period_id, controls_id=report_id,
                steps=session.steps, opening_ids=opening_ids, current_ids=ids,
                opening=opening[control.PROGRESS]["summary"], summary=summary, adjustment=adjustment,
                calendar=deepcopy(CALENDAR), calendar_uid=task["CalendarUID"], network=rows,
                task=task, corrections=data["corrections"],
                curve=report["data"]["curve"], staffing=modes,
                cpm=cpm, lookahead=look, risk=risk, scenarios=plans, daily=daily,
                decisions=_decisions(session, docs, plans, risk), unsupported=_unsupported(rows, CALENDAR))


def _export(path, session, result):
    ctx = session.ctx
    period = ctx.json(result["period_id"])
    controls = ctx.json(result["controls_id"])
    book_id = session.receipts["W31/" + control.REPORT]["workbook_id"]
    book = period_report.workbook(ctx.read(book_id) if book_id else None, result, period)
    text = StringIO(newline="")
    writer = csv.DictWriter(text, fieldnames=["owner", "item", "source", "comparison"])
    writer.writeheader()
    writer.writerows(result["decisions"])
    files = {"period.json": encode(period), "controls.json": encode(controls),
             "decisions.csv": text.getvalue().encode("utf-8-sig")}
    if book is not None:
        files["weekly.xlsx"] = book
    result["files"] = sorted([*files, "chain.json", ctx.path.name])
    files["chain.json"] = encode(result)
    path.mkdir(parents=True, exist_ok=False)
    # Preserve the exact store containing every source, review and evidence row.
    stored = Project(path, ctx.project, "read_only")
    with stored.db() as dest:
        ctx.connection.backup(dest)
    check(stored.json(result["period_id"]) == period and stored.json(result["controls_id"]) == controls,
          "PERIOD_EXPORT_MISMATCH")
    for name, content in files.items():
        with (path / name).open("xb") as stream:
            stream.write(content)


def run(case, *, output=None):
    """Run only the synthetic R18 handoff, in a fresh in-memory Hub."""
    check(case.get("tool") == PERIOD, "PERIOD_EXPECTED_R18")
    request = trial.packet(PERIOD, case)
    header = request["assets"][request["args"]["source_id"]]
    check(header.get("mode") == "sample" and header.get("project") == "DEMO"
          and header.get("scope") == "B" and header.get("role_id") == "vn-planning-engineer"
          and header.get("as_of") == "2026-07-31", "PERIOD_EXPECTED_SAMPLE")
    path = _local(output) if output is not None else None
    if path is not None and path.exists():
        raise FileExistsError(path)
    ctx = extended.Scratch("read_only")
    try:
        trial.import_packet(ctx, request)
        session = _Replay(ctx)
        period_id, _ = session.review("period", PERIOD, **request["args"])
        result = _chain(session, period_id)
        result["files"] = []
        if path is not None:
            _export(path, session, result)
        return result
    finally:
        ctx.connection.close()


def main():
    parser = argparse.ArgumentParser(description="Đối chiếu hai tuần trên dữ liệu thử R18.")
    parser.add_argument("--case", choices=["base", "revised"], default="base")
    parser.add_argument("--output", type=Path, help="Thư mục mới để lưu kho thử và báo cáo.")
    args = parser.parse_args()
    result = run(practice.case("R18", args.case), output=args.output)
    summary = result["summary"]
    plans = {}
    for name, scenario in result["scenarios"].items():
        chosen = scenario["solution"] or {}
        plans[name] = dict(status=scenario["status"], finish=chosen.get("finish"),
                           peak=chosen.get("peak"), cost_vnd=chosen.get("cost_vnd"))
    print(json.dumps(dict(case=args.case, status=result["status"], steps=len(result["steps"]),
                          planned=summary["planned"], actual=summary["actual"], accepted=summary["accepted"],
                          pending=summary["pending"], remaining=summary["remaining"], unit="m²",
                          required_hours=summary["required_hours"], plans=plans,
                          unsupported=result["unsupported"], files=result["files"]), indent=2))


if __name__ == "__main__":
    main()
