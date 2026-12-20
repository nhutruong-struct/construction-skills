"""Bounded enumeration of non-preemptive activity modes on a working-minute grid."""
from collections import Counter, defaultdict
from dataclasses import dataclass

from servers.schedule_analysis import COMMON, integer
from servers.storage import check
from servers.tables import _finding, _object, _text

MAX_SLOT_CHECKS = 2_000_000


@dataclass(frozen=True)
class Mode:
    key: str
    duration: int
    cost: int | None
    crews: tuple
    people: int
    area: str | None
    skilled: bool


@dataclass(frozen=True)
class Placement:
    start: int
    mode: Mode

    @property
    def end(self):
        return self.start + self.mode.duration


@dataclass
class Activity:
    release: int
    due: int
    fixed: int | None
    base: Mode
    modes: list
    predecessors: dict

    def earliest(self, placed):
        return max([self.release] + [placed[p].end + lag for p, lag in self.predecessors.items()])


def _modes(uid, spec, config, net, objective):
    baseline = net.tasks[uid][0]
    area, skill = spec["area"], spec["skill"]
    crews, slot = config["crews"], config["slot_minutes"]
    if baseline:
        check(_text(area) in config["area_limits"], "UNKNOWN_WORK_AREA")
        _text(skill)
    else:
        check(area is None and skill is None, "MILESTONE_RESOURCES")
    variants = spec["modes"]
    check(isinstance(variants, list) and 1 <= len(variants) <= 12, "INVALID_MODE_COUNT")
    modes = {}
    for variant in variants:
        _object(variant, ("id", "duration_work_min", "crews", "cost_vnd"))
        key = _text(variant["id"])
        check(key not in modes, "DUPLICATE_ACTIVITY_MODE")
        team = variant["crews"]
        check(isinstance(team, list) and len(team) <= 16 and all(_text(k) in crews for k in team)
              and len(team) == len(set(team)) and bool(team) == bool(baseline), "BAD_MODE_CREWS")
        people = sum(crews[k]["people"] for k in team)
        duration, cost = variant["duration_work_min"], variant["cost_vnd"]
        if uid in net.controls:
            check(key in net.controls[uid] and duration == "from_report", "UNVERIFIED_CONTROLS_MODE")
            source = net.controls[uid][key]
            check(source["base"] == (key == spec["base_mode"]) and people == source["people"]
                  and area == source["Area"], "CONTROLS_CREW_OR_BASE_MISMATCH")
            duration = source["shifts"] * net.calendar["minutes"]
        integer(duration, 0, 9999999)
        check(bool(duration) == bool(baseline) and duration % slot == 0, "MODE_DURATION_OFF_GRID")
        if cost is not None or objective == "cost":
            integer(cost, 0, 10**14)
        modes[key] = Mode(key, duration//slot, cost, tuple(sorted(team)), people, area,
                          all(skill in crews[k]["skills"] for k in team))
    check(spec["base_mode"] in modes and modes[spec["base_mode"]].duration*slot == baseline,
          "BASE_MODE_MUST_PRESERVE_SCHEDULE_DURATION")
    return modes[spec["base_mode"]], list(modes.values())


def _prepare(config, net, objective):
    _object(config, (*COMMON, "slot_minutes", "horizon_slots", "node_limit", "people_limit",
                     "area_limits", "crews", "activities"), ("area_unavailable_slots",))
    horizon = integer(config["horizon_slots"], 1, 512)
    slot = integer(config["slot_minutes"], 1, net.calendar["minutes"])
    check(net.calendar["minutes"] % slot == 0, "SLOT_MUST_DIVIDE_SHIFT")
    integer(config["node_limit"], 1, 50000)
    integer(config["people_limit"], 0, 100000)
    areas, crews = config["area_limits"], config["crews"]
    check(isinstance(areas, dict) and isinstance(crews, dict)
          and len(areas) <= 64 and len(crews) <= 128, "BAD_RESOURCE_LIMITS")
    for area, limit in areas.items():
        _text(area)
        integer(limit, 0, 100000)
    closures = config.get("area_unavailable_slots", {})
    check(isinstance(closures, dict) and closures.keys() <= areas.keys(), "UNKNOWN_CLOSED_AREA")
    for slots in closures.values():
        check(isinstance(slots, list) and len(slots) <= horizon
              and len({integer(i, 0, horizon-1) for i in slots}) == len(slots), "BAD_AREA_CLOSURES")
    absent = {}
    for key, crew in crews.items():
        _text(key)
        _object(crew, ("people", "skills", "unavailable_slots"))
        integer(crew["people"], 1, 100000)
        skills = crew["skills"]
        check(isinstance(skills, list) and 0 < len(skills) <= 64 and all(_text(s) for s in skills)
              and len(set(skills)) == len(skills), "BAD_CREW_SKILLS")
        slots = crew["unavailable_slots"]
        check(isinstance(slots, list) and len(slots) <= horizon, "BAD_ABSENCES")
        absent[key] = {integer(i, 0, horizon-1) for i in slots}
        check(len(slots) == len(absent[key]), "DUPLICATE_ABSENCE")
    specs = config["activities"]
    check(isinstance(specs, dict) and specs.keys() == net.tasks.keys(), "ACTIVITY_SCOPE_MISMATCH")
    activities = {}
    for uid in net.order:
        spec = _object(specs[uid], ("area", "skill", "release_slot", "due_slot", "fixed_start_slot",
                                    "base_mode", "modes"))
        release = integer(spec["release_slot"], 0, horizon)
        due = integer(spec["due_slot"], 0, horizon)
        fixed = spec["fixed_start_slot"]
        if fixed is not None:
            integer(fixed, 0, horizon)
        base, modes = _modes(uid, spec, config, net, objective)
        check(all(lag % slot == 0 for lag in net.links[uid].values()), "LAG_OFF_GRID")
        predecessors = {p: lag//slot for p, lag in net.links[uid].items()}
        activities[uid] = Activity(release, due, fixed, base, modes, predecessors)
    return activities, absent


REASONS = {
    "late": "vượt hạn hoặc khoảng lịch đã cấp",
    "fixed": "mốc khóa trái thời điểm có thể bắt đầu",
    "skill": "tổ thiếu kỹ năng",
    "absent": "tổ chưa sẵn sàng",
    "busy": "tổ đang ở mũi khác",
    "people": "vượt trần nhân lực",
    "area": "vượt sức chứa khu vực",
    "closed": "mặt bằng chưa bàn giao",
}


class Capacity:
    def __init__(self, config, absent):
        self.people_limit = config["people_limit"]
        self.area_limits = config["area_limits"]
        self.closed = {area: set(slots) for area, slots in config.get("area_unavailable_slots", {}).items()}
        self.absent = absent
        self.people = Counter()
        self.area = Counter()
        self.busy = Counter()

    def conflict(self, placement):
        mode = placement.mode
        if not mode.skilled:
            return "skill"
        for t in range(placement.start, placement.end):
            if t in self.closed.get(mode.area, ()):
                return "closed"
            for crew in mode.crews:
                if t in self.absent[crew]:
                    return "absent"
                if self.busy[crew, t]:
                    return "busy"
            if self.people[t] + mode.people > self.people_limit:
                return "people"
            if self.area[mode.area, t] + mode.people > self.area_limits[mode.area]:
                return "area"
        return None

    def reserve(self, placement, sign):
        peak = 0
        mode = placement.mode
        for t in range(placement.start, placement.end):
            for crew in mode.crews:
                self.busy[crew, t] += sign
            self.people[t] += sign*mode.people
            self.area[mode.area, t] += sign*mode.people
            peak = max(peak, self.people[t])
        return peak


def _baseline(config, activities, absent):
    """Earliest dates from original durations and releases, before any resource leveling."""
    capacity = Capacity(config, absent)
    placed, conflicts = {}, {}
    for uid, activity in activities.items():
        early = activity.earliest(placed)
        start = max(early, activity.fixed or 0)
        placed[uid] = item = Placement(start, activity.base)
        if activity.fixed is not None and early > activity.fixed:
            conflicts[uid] = "fixed"
        elif item.end > activity.due:
            conflicts[uid] = "late"
        else:
            reason = capacity.conflict(item)
            if reason:
                conflicts[uid] = reason
        if item.end <= config["horizon_slots"]:
            capacity.reserve(item, 1)
    return placed, conflicts


def _search(config, activities, absent, objective):
    """Enumerate each grid start and mode once, pruning by nondecreasing partial objectives."""
    capacity = Capacity(config, absent)
    order = list(activities)
    rejections = defaultdict(Counter)
    placed, best, best_score = {}, None, None
    nodes, checks, stopped = 0, 0, None

    def score(end, cost, peak):
        return {"finish": (end, peak), "cost": (cost, end, peak), "peak": (peak, end)}[objective]

    def visit(index, end, cost, peak):
        nonlocal best, best_score, nodes, checks, stopped
        if index == len(order):
            best_score, best = score(end, cost, peak), placed.copy()
            return
        uid = order[index]
        activity = activities[uid]
        early = activity.earliest(placed)
        modes = [activity.base] if activity.fixed is not None else activity.modes
        if activity.fixed is not None and activity.fixed < early:
            rejections[uid]["fixed"] += 1
            return
        for mode in modes:
            start = early if activity.fixed is None else activity.fixed
            last = activity.due - mode.duration
            if start > last:
                rejections[uid]["late"] += 1
                continue
            if activity.fixed is not None or not mode.duration:
                last = start
            for at in range(start, last+1):
                if nodes == config["node_limit"]:
                    stopped = "node_limit"
                    return
                nodes += 1
                item = Placement(at, mode)
                finish, amount = max(end, item.end), cost + (mode.cost or 0)
                if best_score is not None and score(finish, amount, max(peak, mode.people)) >= best_score:
                    break
                checks += mode.duration * (1 + len(mode.crews))
                if checks > MAX_SLOT_CHECKS:
                    stopped = "slot_check_limit"
                    return
                reason = capacity.conflict(item)
                if reason:
                    rejections[uid][reason] += 1
                    continue
                placed[uid] = item
                next_peak = max(peak, capacity.reserve(item, 1))
                if best_score is None or score(finish, amount, next_peak) < best_score:
                    visit(index+1, finish, amount, next_peak)
                capacity.reserve(item, -1)
                del placed[uid]
                if stopped:
                    return

    visit(0, 0, 0, 0)
    return best, nodes, stopped, dict(rejections)


def _summary(net, activities, placed, slot):
    if placed is None:
        return None
    finish = max(item.end for item in placed.values())
    stamp = net.clock(finish * slot)
    latest = {uid: min(finish, activity.due) for uid, activity in activities.items()}
    for uid in reversed(net.order):
        latest[uid] -= placed[uid].mode.duration
        if activities[uid].fixed is not None:
            latest[uid] = min(latest[uid], activities[uid].fixed)
        for pred, lag in activities[uid].predecessors.items():
            latest[pred] = min(latest[pred], latest[uid]-lag)
    events, tasks = Counter(), {}
    for uid, item in placed.items():
        mode = item.mode
        events[item.start] += mode.people
        events[item.end] -= mode.people
        tasks[uid] = dict(mode=mode.key, people=mode.people, crews=list(mode.crews), area=mode.area,
                          start_slot=item.start, end_slot=item.end, cost_vnd=mode.cost,
                          wbs_id=net.tasks[uid][2], baseline_start=net.tasks[uid][3], baseline_finish=net.tasks[uid][4],
                          start=stamp(item.start*slot, not mode.duration), finish=stamp(item.end*slot, True),
                          float_min=(latest[uid]-item.start)*slot)
    used, peak = 0, 0
    for t in sorted(events):
        used += events[t]
        peak = max(peak, used)
    costs = [item.mode.cost for item in placed.values()]
    return dict(finish=stamp(finish*slot, True), finish_slot=finish, cost_vnd=None if None in costs else sum(costs),
                peak=peak, activities=tasks)


def optimize(args, ctx, net, config):
    objective = args["objective"]
    activities, absent = _prepare(config, net, objective)
    original, conflicts = _baseline(config, activities, absent)
    baseline = _summary(net, activities, original, config["slot_minutes"])
    selected, nodes, stopped, rejections = _search(config, activities, absent, objective)
    solution = _summary(net, activities, selected, config["slot_minutes"])
    feasible = solution is not None
    if stopped:
        status = "unproven" if feasible else "undetermined"
        detail = ("Có lịch khả thi nhưng chưa chứng minh tối ưu." if feasible else
                  "Chạm giới hạn tìm kiếm. Chưa tìm được lịch và chưa chứng minh bất khả thi.")
    else:
        status = "optimal_on_grid" if feasible else "infeasible"
        detail = ("Đã kiểm các lựa chọn trên lưới và loại nhánh bằng cận mục tiêu." if feasible else
                  "Không có lịch thỏa các ràng buộc trên lưới đã giao.")
    scenario = dict(type="schedule-scenario-v1", **args, as_of=config["as_of"], data_date=config["data_date"],
                    calendar_id=config["calendar_id"], slot_minutes=config["slot_minutes"],
                    controls_report_id=net.report_id, status=status, feasible=feasible, nodes=nodes,
                    limit_hit=bool(stopped), limit_reason=stopped,
                    baseline=baseline, baseline_conflicts=conflicts, solution=solution,
                    rejections=rejections)
    rows = [_finding(args["schedule_id"], status, f"{detail} Mục tiêu {objective}, xét {nodes} lượt.",
                     "unknown" if stopped else "info" if feasible else "fail"),
            _finding(args["constraints_id"], "limits", f"Chốt {config['as_of']}. Lịch {config['calendar_id']}, "
                     f"bước {config['slot_minutes']} phút. Dự trữ tính theo quan hệ, hạn và mốc khóa. "
                     "Cần kiểm lại nguồn lực khi thay đổi lịch. Giữ nguyên bản gốc.")]
    for label, plan in (("baseline", baseline), ("solution", solution)):
        if plan:
            price = "chưa đủ giá" if plan["cost_vnd"] is None else f"{plan['cost_vnd']} VND"
            rows.append(_finding(label, "comparison", f"Kết thúc {plan['finish']}, đỉnh {plan['peak']} người, {price}."))
    for uid in net.order:
        if uid in conflicts:
            rows.append(_finding(uid, "baseline_conflict", "Phương án gốc " + REASONS[conflicts[uid]] + ".", "warning"))
        if uid in rejections:
            reasons = ", ".join(f"{REASONS[k]} ({n})" for k, n in sorted(rejections[uid].items()))
            rows.append(_finding(uid, "excluded_choices", "Loại lượt xếp vì " + reasons + "."))
        if feasible:
            old, new = baseline["activities"][uid], solution["activities"][uid]
            rows.append(_finding(uid, "impact", f"Phương án {old['mode']} → {new['mode']}. "
                                 f"Bắt đầu {old['start']} → {new['start']}. Kết thúc {old['finish']} → {new['finish']}. "
                                 f"Dự trữ {old['float_min']} → {new['float_min']} phút."))
    return dict(feasible=feasible, scenario_id=ctx.put("json", scenario), report_id=ctx.report(rows))
