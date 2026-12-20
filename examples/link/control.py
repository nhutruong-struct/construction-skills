"""Independent arithmetic for the synthetic DEMO-VN/T02 example only.

The two reference reports are fixtures, not sign-offs by Planning or QS.
The control assumes this single FS chain and whole đồng per allocation.
"""
from collections import Counter
from datetime import date, timedelta
from fractions import Fraction
from hashlib import sha256
import json


_PROFILE = dict(model="QTO", schedule="PLAN", boq="BOQ", mapping="MAP")
_TRACE = "source revision data_date"


def _json(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))


def _digest(data):
    return sha256(_json(data).encode()).hexdigest()


def _same(actual, expected, label):
    if _json(actual) != _json(expected):
        raise ValueError(f"Không khớp mẫu DEMO-VN/T02 ở {label}")


def _pick(data, fields):
    return {k: data[k] for k in fields.split()}


def _profile(sources, stage):
    a = stage == "before"
    revision, cutoff = ("A", "2026-04-24") if a else ("B", "2026-04-28")
    model, schedule, boq, mapping = (sources[k][stage] for k in _PROFILE)
    for key, source in _PROFILE.items():
        doc = sources[key]
        _same(_pick(doc, "project scope"), dict(project="DEMO-VN", scope="T02"), key)
        _same(_pick(doc[stage], _TRACE), dict(source=source, revision=revision, data_date=cutoff), key)
        if key != "mapping":
            _same([mapping[key + "_source"], mapping[key + "_revision"]], [source, revision], "MAP")
    _same(_pick(schedule, "baseline_id calendar_id timezone lookahead_days calendar"),
          dict(baseline_id="BL-01", calendar_id="VN-5D", timezone="Asia/Ho_Chi_Minh", lookahead_days=14,
               calendar=dict(weekdays=[1, 2, 3, 4, 5], holidays=["2026-04-30", "2026-05-01"])), "lịch VN")
    _same([(r["wbs_id"], r["kind"]) for r in schedule["wbs"]],
          [("02", "summary"), ("02.01", "work"), ("02.02", "work")], "WBS")
    _same(_pick(boq, "region currency price_source price_revision price_date valid_until"),
          dict(region="HCM", currency="VND", price_source="DEMO-RATES", price_revision="P01" if a else "P02",
               price_date="2026-04-01" if a else "2026-04-27", valid_until="2026-05-31"), "nguồn giá")
    _same([(r["item_code"], r["unit"], r["unit_price_vnd"]) for r in boq["items"]],
          [("001", "m3", "1250000" if a else "1300000"), ("002", "m2", "180000"),
           ("003", "ea", "30000") if a else ("004", "m", "50000")], "đơn giá")
    _same([(r["measure_id"], r["element_id"], r["basis"], r["rule"], r["quantity"], r["unit"])
           for r in model["measurements"]],
          [("M01", "SLAB-2", "CONCRETE", "NET-01", "12" if a else "14.4", "m3"),
           ("M02", "SLAB-2", "FORMWORK", "CONTACT-01" if a else "CONTACT-02", "60" if a else "66", "m2"),
           ("M03", "CAP-2", "CAP", "COUNT-01", "2", "ea") if a else
           ("M04", "EDGE-2", "EDGE", "LENGTH-01", "8.5", "m")], "phép đo")
    return model, schedule, boq, mapping


def _plan(schedule, forecast):
    # Enumerate local working dates for the example's two months. The cut-off
    # is inclusive, as is the last workday of each predecessor.
    calendar = schedule["calendar"]
    dates = (date(2026, 4, 1) + timedelta(days=i) for i in range(61))
    days = [d.isoformat() for d in dates if d.isoweekday() in calendar["weekdays"]
            and d.isoformat() not in calendar["holidays"]]
    first = days.index(schedule["data_date"]) + 1
    finish, rows, details, alerts = {}, [], [], []
    a = schedule["revision"] == "A"
    for task, (activity, wbs, begin, end, duration, pred_id) in zip(schedule["activities"], [
            ("F", "02.01", "2026-04-27", "2026-04-28", 2 if a else 1, None),
            ("C1", "02.02", "2026-04-29", "2026-04-29", 1, "F"),
            ("C2", "02.02", "2026-05-04", "2026-05-05", 2 if a else 3, "C1")], strict=True):
        started = not a and activity == "F"
        _same(task, dict(activity_id=activity, wbs_id=wbs, baseline_start=begin, baseline_finish=end,
                         status="in_progress" if started else "not_started", remaining_days=duration,
                         actual_start=begin if started else None, actual_finish=None,
                         predecessors=[dict(activity_id=pred_id, relation="FS", lag_days=0)] if pred_id else []),
              activity)
        key = task["activity_id"]
        start = first
        for pred in task["predecessors"]:
            start = max(start, finish[pred["activity_id"]] + 1 + pred["lag_days"])
        finish[key] = start + task["remaining_days"] - 1
        rows.append(dict(activity_id=key, wbs_id=task["wbs_id"],
                         forecast_start=task["actual_start"] or days[start],
                         forecast_finish=days[finish[key]],
                         finish_variance_days=finish[key] - days.index(task["baseline_finish"])))
        # A single uninterrupted critical chain has no slack.
        details.append(dict(rows[-1], **_pick(task, "baseline_start baseline_finish remaining_days status"),
                            early_start=days[start], late_start=days[start], late_finish=days[finish[key]],
                            float_days=0, critical_predecessors=[pred_id] if pred_id else [],
                            start_variance_days=days.index(rows[-1]["forecast_start"]) - days.index(begin)))
        blockers = [dict(activity_id=pred_id, reason="unfinished", lag_days=0,
                         release_date=days[start])] if pred_id else []
        signal = "finish_late" if rows[-1]["finish_variance_days"] > 0 else "critical"
        alerts.append(dict(activity_id=key, signal=signal, blockers=blockers))

    trace = _pick(schedule, _TRACE + " baseline_id")
    _same(schedule["planning_report"], dict(trace, calendar_id=schedule["calendar_id"], activities=rows),
          "Planning")
    _same(forecast["activities"], details, "lịch công việc")
    _same([_pick(r, "activity_id signal blockers") for r in forecast["lookahead"]], alerts, "trở ngại")
    summary = dict(trace, **_pick(rows[-1], "forecast_finish finish_variance_days"),
                   baseline_finish=schedule["activities"][-1]["baseline_finish"],
                   window_start=days[first], window_end=days[first + schedule["lookahead_days"] - 1],
                   late_count=sum(row["finish_variance_days"] > 0 for row in rows),
                   critical_path=list(finish))
    _same({k: forecast[k] for k in summary}, summary, "tổng hợp lịch")
    return dict(summary, activities=rows)


def _plain(value):
    # This fixture has at most two decimal places, and no fractional đồng.
    scaled = value * 100
    if scaled.denominator != 1:
        raise ValueError("Ngoài độ chính xác của mẫu")
    whole, part = divmod(int(scaled), 100)
    return f"{whole}.{part:02}".rstrip("0").rstrip(".")


def _qs(model, mapping, boq, plan, result):
    measures = {r["measure_id"]: r for r in model["measurements"]}
    rates = {r["item_code"]: r for r in boq["items"]}
    tasks = {r["activity_id"]: r for r in plan["activities"]}
    quantities, weights, by_task = Counter(), Counter(), Counter()
    lines = []
    a = model["revision"] == "A"
    shares = ["0.25", "0.75", "1", "1"] if a else ["0.40", "0.60", "1", "1"]
    for link, share in zip(mapping["allocations"], shares, strict=True):
        mid, code, key = link["measure_id"], link["item_code"], link["activity_id"]
        measure, rate, task = measures[mid], rates[code], tasks[key]
        _same(link["wbs_id"], task["wbs_id"], key)
        _same(measure["unit"], rate["unit"], code)
        _same(link["weight"], share, mid)
        weight = Fraction(link["weight"])
        quantity = Fraction(measure["quantity"]) * weight
        amount = quantity * int(rate["unit_price_vnd"])
        if amount.denominator != 1:
            raise ValueError("Mẫu yêu cầu số đồng nguyên")
        weights[mid] += weight
        quantities[code] += quantity
        by_task[key] += amount
        lines.append(dict({**measure, **link, **task, **rate}, weight=_plain(weight),
                          quantity=_plain(quantity), amount_vnd=str(amount)))
    _same({k: str(v) for k, v in weights.items()}, dict.fromkeys(measures, "1"), "trọng số")
    _same([(r["activity_id"], r["quantity"]) for r in lines],
          [("C1", "3"), ("C2", "9"), ("F", "60"), ("F", "2")] if a else
          [("C1", "5.76"), ("C2", "8.64"), ("F", "66"), ("F", "8.5")], "phân bổ")
    _same(result["lines"], lines, "phân bổ từng công việc")

    items = [dict(rate, quantity=_plain(quantities[code]),
                  amount_vnd=str(quantities[code] * int(rate["unit_price_vnd"])))
             for code, rate in rates.items()]
    _same(result["items"], items, "dòng BOQ")
    total = str(sum(int(row["amount_vnd"]) for row in items))
    _same(str(sum(by_task.values())), total, "tổng công việc")
    _same([result["subtotal_vnd"], result["total_vnd"]], [total, total], "tổng BOQ")
    trace = _pick(boq, _TRACE + " region currency price_source price_revision")
    report = [_pick(row, "item_code unit quantity amount_vnd") for row in items]
    _same(boq["qs_report"], dict(trace, items=report, total_vnd=total), "QS")
    return dict(lines=lines, items=items, total_vnd=total,
                by_activity_vnd={k: str(v) for k, v in by_task.items()})


def _effects(qs, changes):
    old, new = ({r["item_code"]: r for r in qs[stage]["items"]} for stage in ("before", "after"))
    totals = Counter()
    flags = [["quantity", "rate"], ["quantity"], ["removed"], ["added"]]
    for code, row, reasons in zip(sorted(old.keys() | new.keys()), changes["items"], flags, strict=True):
        x, y = old.get(code), new.get(code)
        delta = (int(y["amount_vnd"]) if y else 0) - (int(x["amount_vnd"]) if x else 0)
        quantity = rate = scope = 0
        if x and y:
            quantity = (Fraction(y["quantity"]) - Fraction(x["quantity"])) * int(x["unit_price_vnd"])
            rate = Fraction(y["quantity"]) * (int(y["unit_price_vnd"]) - int(x["unit_price_vnd"]))
        else:
            scope = delta
        effects = dict(quantity_vnd=quantity, rate_vnd=rate, scope_vnd=scope)
        totals.update(effects)
        expected = dict(item_code=code, before=x, after=y, delta_vnd=str(delta), changes=reasons,
                        **{k: str(v) for k, v in effects.items()})
        _same(row, expected, code)
    _same(changes["effects"], {k: str(v) for k, v in totals.items()}, "nguyên nhân")
    _same(str(sum(totals.values())), "5165000", "tổng chênh lệch")


def _changes(model, planning, changes):
    old, new = ({r["measure_id"]: r for r in model[s]["measurements"]} for s in ("before", "after"))
    flags = [["quantity", "allocation"], ["rule", "quantity"], ["removed"], ["added"]]
    _same(changes["measurements"],
          [dict(measure_id=k, before=old.get(k), after=new.get(k), changes=f)
           for k, f in zip(sorted(old.keys() | new.keys()), flags, strict=True)], "thay đổi phép đo")
    shifts = []
    for x, y in zip(planning["before"]["activities"], planning["after"]["activities"], strict=True):
        key = x["activity_id"]
        start, end = x["forecast_finish"], y["forecast_finish"]
        shifts.append(dict(activity_id=key, before_finish=start, after_finish=end,
                           changes=["forecast"] if key == "C1" else ["forecast", "progress"],
                           shift_calendar_days=(date.fromisoformat(end) - date.fromisoformat(start)).days))
    _same(changes["activities"], sorted(shifts, key=lambda r: r["activity_id"]), "dịch ngày")
    _same(changes["finish_shift_calendar_days"], shifts[-1]["shift_calendar_days"], "ngày cuối")


def audit(sources, review):
    """Reject missing or divergent evidence. Never recompute through servers."""
    try:
        _same(sorted(sources), sorted(_PROFILE), "nguồn")
        _same(_pick(review, "project scope complete issues unmatched ambiguous"),
              dict(project="DEMO-VN", scope="T02", complete=True, issues=[], unmatched=0, ambiguous=0),
              "phạm vi")
        planning, qs = {}, {}
        for stage in ("before", "after"):
            result = review[stage]
            model, schedule, boq, mapping = _profile(sources, stage)
            _same(result["sources"], {k: _pick(v[stage], _TRACE) for k, v in sources.items()}, stage)
            _same(_pick(result, "complete issues unmatched ambiguous calendar_id timezone"),
                  dict(complete=True, issues=[], unmatched=[], ambiguous=[],
                       **_pick(schedule, "calendar_id timezone")), stage)
            _same(result["prices"], _pick(boq, "currency region price_source price_revision price_date valid_until"),
                  "nguồn giá")
            planning[stage] = _plan(schedule, result["forecast"])
            qs[stage] = _qs(model, mapping, boq, planning[stage], result)
        _same(review["fingerprints"], {k: _digest(v) for k, v in sources.items()}, "mã băm")
        _changes(sources["model"], planning, review["changes"])
        _effects(qs, review["changes"])
        delta = str(int(qs["after"]["total_vnd"]) - int(qs["before"]["total_vnd"]))
        _same([review["delta_vnd"], review["changes"]["delta_vnd"], review["changes"]["issues"]],
              [delta, delta, []], "chênh lệch")
        return dict(planning=planning, qs=qs, delta_vnd=delta, matched=True)
    except (KeyError, TypeError, IndexError, AttributeError, ZeroDivisionError) as exc:
        raise ValueError("Thiếu hoặc sai cấu trúc dữ liệu đối chứng DEMO-VN/T02") from exc
