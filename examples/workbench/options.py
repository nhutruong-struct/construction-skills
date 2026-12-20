"""Separate time-risk and resource-leveling examples, with no desktop application."""
from copy import deepcopy


CALENDAR = dict(calendar_id="DAY", weekdays=[1, 2, 3, 4, 5], holidays=[], start="08:00",
                minutes=480, utc_offset="+07:00")


def row(uid, minutes, pred="", lag=0):
    return dict(activity_id=uid, wbs_id="WBS-" + uid, duration_work_min=str(minutes), calendar_id="DAY",
                predecessor_id=pred, relation="FS" if pred else "", lag_work_min=str(lag) if pred else "")


def _model(schedule):
    return dict(schedule_id=schedule, calendar_id="cal-w30", as_of="2026-07-24", data_date="2026-07-27")


def risk():
    rows = [row("A", 480), row("B", 960, "A"), row("C", 480, "A"),
            row("D", 480, "B"), row("D", 480, "C")]
    model = dict(**_model("net-w30"), distributions={
        "A": {"kind": "fixed"}, "B": dict(kind="uniform", low=480, high=1440),
        "C": dict(kind="uniform", low=240, high=1200), "D": {"kind": "fixed"}},
        correlations=[dict(a="B", b="C", rho=1)])
    milestone = dict(schedule_id="net-w30", activity_id="D", target="2026-07-30T16:00:00+07:00")
    args = dict(schedule_id="net-w30", risk_model_id="risk-w30", milestone_id="handover-b", trials=1000, seed=42)
    return args, {"net-w30": dict(type="schedule-v1", rows=rows), "cal-w30": deepcopy(CALENDAR),
                  "risk-w30": model, "handover-b": milestone}


def _activity(area, skill, due, modes):
    return dict(area=area, skill=skill, release_slot=0, due_slot=due, fixed_start_slot=None,
                base_mode=modes[0]["id"], modes=modes)


def leveling(controls_report_id=None, scope=None):
    """Walls gain two workers. The adjacent activity must wait for their return."""
    base, fast = ("from_report", "from_report") if controls_report_id else (2400, 1920)
    rows = [row("wall", base), row("side", 480), row("handover", 0, "wall"), row("handover", 0, "side")]
    if controls_report_id:
        wall = dict(TaskUID="001", BOQ="W01", Area="B", Unit="m²")
        network = dict(type="controls-forward-v1", controls_report_id=controls_report_id,
                       scope=deepcopy(scope), mapping={"wall": wall}, rows=rows)
    else:
        network = dict(type="schedule-v1", rows=rows)
    crews = {"N1": dict(people=8, skills=["wall"], unavailable_slots=[]),
             "N2": dict(people=2, skills=["wall", "side"], unavailable_slots=[])}
    wall_modes = [dict(id="A", crews=["N1"], duration_work_min=base, cost_vnd=8000000),
                  dict(id="B", crews=["N1", "N2"], duration_work_min=fast, cost_vnd=8800000)]
    side = [dict(id="S", crews=["N2"], duration_work_min=480, cost_vnd=500000)]
    handover = [dict(id="M", crews=[], duration_work_min=0, cost_vnd=0)]
    activities = {"wall": _activity("B", "wall", 4, wall_modes),
                  "side": _activity("C", "side", 5, side),
                  "handover": _activity(None, None, 5, handover)}
    config = dict(**_model("pkg-w30"), slot_minutes=480, horizon_slots=5, node_limit=10000,
                  people_limit=12, area_limits={"B": 10, "C": 2}, crews=crews, activities=activities)
    args = dict(schedule_id="pkg-w30", constraints_id="crew-w30", objective="finish")
    return args, {"pkg-w30": network, "cal-w30": deepcopy(CALENDAR), "crew-w30": config}


def cases():
    risk_args, risk_assets = risk()
    opt_args, opt_assets = leveling()
    return {
        "schedule_risk": dict(args=risk_args, assets=risk_assets, expect=dict(
            p50="2026-07-30T15:52:00+07:00", p80="2026-07-31T12:44:00+07:00", late_trials=486)),
        "schedule_optimize": dict(args=opt_args, assets=opt_assets, expect=dict(feasible=True)),
    }
