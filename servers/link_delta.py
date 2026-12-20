"""Compare only explicit, stable identities. Never infer mappings from names or amounts."""
from collections import defaultdict
from datetime import date
from decimal import Context, Decimal, ROUND_HALF_UP, localcontext

from servers.storage import check


def _by(rows, key):
    return {row[key]: row for row in rows}


def _days(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days if a and b else None


def _pair(a, b, key):
    left, right = _by(a, key), _by(b, key)
    for code in sorted(left.keys() | right.keys()):
        yield code, left.get(code), right.get(code)


def _activity_changes(sources, before, after, issue):
    a, b = (sources["schedule"][k] for k in ("before", "after"))
    if a["calendar_id"] == b["calendar_id"]:
        if any(set(a["calendar"][k]) != set(b["calendar"][k]) for k in ("weekdays", "holidays")):
            issue("CALENDAR_REUSED", a["calendar_id"], "Lịch đổi ngày làm hoặc ngày nghỉ nhưng vẫn dùng mã cũ.")
    tasks = []
    old, new = (_by(s["activities"], "activity_id") for s in (a, b))
    for code, first, last in _pair(before["forecast"]["activities"],
                                   after["forecast"]["activities"], "activity_id"):
        flags = []
        if not first or not last:
            flags.append("added" if last else "removed")
        else:
            if first["wbs_id"] != last["wbs_id"]:
                flags.append("wbs")
            if any(first[k] != last[k] for k in ("baseline_start", "baseline_finish")):
                flags.append("baseline")
                if a["baseline_id"] == b["baseline_id"]:
                    issue("BASELINE_REUSED", code, "Mốc gốc của công việc đổi nhưng mã baseline giữ nguyên.")
            if any(first[k] != last[k] for k in ("forecast_start", "forecast_finish")):
                flags.append("forecast")
            if any(first[k] != last[k] for k in ("status", "remaining_days")):
                flags.append("progress")
            if any(old[code][k] and old[code][k] != new[code][k] for k in ("actual_start", "actual_finish")):
                issue("ACTUAL_REVISED", code, "Ngày thực tế đã ghi bị thay đổi hoặc bị xóa. Cần rà nhật ký.")
        start = first and first["forecast_finish"]
        end = last and last["forecast_finish"]
        tasks.append(dict(activity_id=code, changes=flags, before_finish=start, after_finish=end,
                          shift_calendar_days=_days(start, end)))
    return tasks


def _measure_changes(sources, before, after, issue):
    maps = []
    for stage in (before, after):
        assigned = defaultdict(list)
        for row in stage["lines"]:
            assigned[row["measure_id"]].append(tuple(row[k] for k in
                ("activity_id", "wbs_id", "item_code", "weight")))
        maps.append(assigned)
    a, b = (sources["model"][k]["measurements"] for k in ("before", "after"))
    previous = {(r["element_id"], r["basis"]): r["measure_id"] for r in a}
    changes = []
    for key, x, y in _pair(a, b, "measure_id"):
        flags = []
        if y and previous.get((y["element_id"], y["basis"]), key) != key:
            issue("MEASURE_REKEYED", key, "Khác mã cho cùng cấu kiện và cơ sở đo. Cần xác nhận bảng chuyển mã.")
        if not x or not y:
            flags.append("added" if y else "removed")
        else:
            if any(x[k] != y[k] for k in ("element_id", "basis", "unit")):
                issue("MEASURE_REUSED", key, "Mã đo cũ gắn sang cấu kiện, cơ sở đo hoặc đơn vị khác.")
                flags.append("identity")
            if x["rule"] != y["rule"]:
                flags.append("rule")
            if Decimal(x["quantity"]) != Decimal(y["quantity"]):
                flags.append("quantity")
            if sorted(maps[0][key]) != sorted(maps[1][key]):
                flags.append("allocation")
        changes.append(dict(measure_id=key, changes=flags, before=x, after=y))
    return changes


def _boq_changes(sources, before, after, issue):
    a, b = (sources["boq"][stage] for stage in ("before", "after"))
    if a["region"] != b["region"]:
        issue("REGION_CHANGED", b["region"], "Khác vùng giá giữa hai bản. Cần xác nhận cơ sở so sánh.")
    same_book = all(a[k] == b[k] for k in ("price_source", "price_revision"))
    if same_book and any(a[k] != b[k] for k in ("price_date", "valid_until")):
        issue("PRICE_PERIOD_REUSED", b["price_revision"], "Cùng nguồn và bản giá nhưng khác thời hạn.")
    items = []
    for code, x, y in _pair(before["items"], after["items"], "item_code"):
        flags = []
        if not x or not y:
            flags.append("added" if y else "removed")
        else:
            if x["unit"] != y["unit"]:
                issue("UNIT_CHANGED", code, "Cùng mã BOQ nhưng khác đơn vị giữa hai lần sửa.")
                flags.append("unit")
            if x["quantity"] != y["quantity"]:
                flags.append("quantity")
            if x["unit_price_vnd"] != y["unit_price_vnd"]:
                flags.append("rate")
                if same_book and x["unit_price_vnd"] and y["unit_price_vnd"]:
                    issue("PRICE_REUSED", code, "Đơn giá thay đổi dưới cùng mã nguồn và lần sửa giá.")
        items.append(dict(item_code=code, changes=flags, before=x, after=y))
    return items


def _effects(items):
    totals = dict(quantity_vnd=0, rate_vnd=0, scope_vnd=0)
    with localcontext(Context(prec=48, rounding=ROUND_HALF_UP)):
        for row in items:
            x, y = row["before"], row["after"]
            old = int(x["amount_vnd"]) if x else 0
            new = int(y["amount_vnd"]) if y else 0
            if x and y:
                # Reprice the new quantity at the old rate and round once per BOQ code.
                reference = int((Decimal(y["quantity"]) * Decimal(x["unit_price_vnd"])).to_integral_value())
                effects = dict(quantity_vnd=reference-old, rate_vnd=new-reference, scope_vnd=0)
            else:
                effects = dict(quantity_vnd=0, rate_vnd=0, scope_vnd=new-old)
            row["delta_vnd"] = str(new - old)
            for k, value in effects.items():
                totals[k] += value
                row[k] = str(value)
    return {k: str(v) for k, v in totals.items()}


def compare(sources, before, after):
    issues = []

    def issue(code, subject, message):
        issues.append(dict(code=code, subject=subject, message=message))

    activities = _activity_changes(sources, before, after, issue)
    measurements = _measure_changes(sources, before, after, issue)
    items = _boq_changes(sources, before, after, issue)
    effects = delta = None
    if before["complete"] and after["complete"] and not issues:
        delta = str(int(after["total_vnd"]) - int(before["total_vnd"]))
        effects = _effects(items)
        check(sum(map(int, effects.values())) == int(delta), "EFFECT_RECONCILIATION")
    return dict(activities=activities, measurements=measurements, items=items, issues=issues,
                finish_shift_calendar_days=_days(before["forecast"]["forecast_finish"],
                                                 after["forecast"]["forecast_finish"]),
                effects=effects, delta_vnd=delta)
