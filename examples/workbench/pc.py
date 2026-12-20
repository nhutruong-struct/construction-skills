"""Synthetic W30 control packet. All expected values are independent hand calculations."""
from copy import deepcopy

from servers import pc_review as pc


SCOPE = dict(project="DEMO", revision="R03", baseline_id="BL01", period_start="2026-07-20",
             as_of="2026-07-24", utc_offset="+07:00")
WALL = dict(TaskUID="001", BOQ="W01", Area="B", Unit="m²")


def packet(table, rows):
    return dict(scope=SCOPE.copy(), table=table, rows=rows)


def sources():
    tasks = [dict(TaskUID="001", WBS="1.1", Name="Xây tường khu B", Area="B",
                  Summary=False, Milestone=False, Start="2026-07-20", Finish="2026-07-31",
                  BLStart="2026-07-20", BLFinish="2026-07-30", ActualStart="2026-07-20",
                  ActualFinish=None, RemainingMin=2400)]
    plans, diary, accepted, assignments, shifts = [], [], [], [], []
    for d in range(20, 25):
        shift = dict(**WALL, Day=f"2026-07-{d}", Shift="S1")
        plans.append(dict(**shift, Planned=130))
        diary.append(dict(**shift, Ticket=f"T{d}", Revision="A", Mode="delta", Gross=120, Rework=0))
        accepted.append(dict(**WALL, Day=shift["Day"], Record=f"BB{d}", Revision="A", Mode="delta",
                             Accepted=108))
        assignments.append(dict(**shift, ResourceUID="N1", AssignmentUID=f"A{d}", People=12,
                                Start="08:00", End="16:00", ActualHours=96, PlannedHours=96))
    for d in range(27, 32):
        shifts.append(dict(**WALL, Day=f"2026-07-{d}", Shift="S1", Start="08:00", End="16:00",
                           Available=10, SiteLimit=10, Ready=True, Skilled=True))
    options = packet("Options", [dict(**WALL, OptionUID="A", People=8, Base=True),
                                 dict(**WALL, OptionUID="B", People=10, Base=False)])
    options["calendar"] = packet("Shifts", shifts)
    return {"pc-tasks": packet("Tasks", tasks),
            "pc-boq": packet("Quantities", [dict(**WALL, Approved=1000)]),
            "pc-plan": packet("PlanByDay", plans),
            "pc-diary": packet("Progress", diary),
            "pc-qa": packet("Accepted", accepted),
            "pc-resources": packet("Resources", [dict(ResourceUID="N1", Capacity=12)]),
            "pc-hours": packet("Assignments", assignments),
            "pc-options": options}


def requests():
    chain = dict(schedule_id="pc-schedule", progress_id="pc-progress")
    return {
        pc.IMPORT: dict(source_id="pc-tasks"),
        pc.PROGRESS: dict(schedule_id="pc-schedule", plan_by_day_id="pc-plan", boq_links_id="pc-boq",
                          daily_id="pc-diary", accepted_id="pc-qa"),
        pc.LABOR: dict(**chain, resources_id="pc-resources", assignments_id="pc-hours"),
        pc.FORECAST: dict(**chain, labor_id="pc-labor", options_id="pc-options"),
        pc.REPORT: dict(**chain, labor_id="pc-labor", forecast_id="pc-forecast"),
    }


def cases():
    assets = sources()
    expected = {
        pc.IMPORT: dict(input_rows=1, tasks=1, excluded=0),
        pc.PROGRESS: dict(planned=650, actual=600, accepted=540, pending=60, shortfall=50,
                          remaining=400, planned_pct=65, actual_pct=60, accepted_pct=54),
        pc.LABOR: dict(actual_hours=480, productivity=1.25, required_hours=320, overloaded_crew_days=0),
        pc.FORECAST: dict(scenarios=2, feasible_by_due=1, late=1, blocked=0),
        pc.REPORT: dict(planned=650, actual=600, accepted=540, actual_hours=480,
                        required_hours=320, feasible_by_due=1, late=1, draft_changes=1),
    }

    class Demo:
        @staticmethod
        def json(key):
            return deepcopy(assets[key])

    result = {}
    for name, args in requests().items():
        inputs = {key: deepcopy(assets[key]) for key in args.values()}
        result[name] = dict(args=args, assets=inputs, expect=expected[name])
        if name != pc.REPORT:
            key = requests()[pc.REPORT][pc.PREVIOUS[pc.STAGES.index(name)]]
            assets[key] = pc.review(name, args, Demo())
    return result
