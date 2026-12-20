"""Trace maintenance records to asset data, dated requirements and completion evidence."""
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_UP

from servers import fm_exchange, package_requirements
from servers.commercial_sources import day, label, quantity
from servers.storage import check


IDENTITY = ("asset_id", "serial", "space_name", "system_name")


def _assets(p, ctx):
    package_id = p.raw.get("fm_package_id")
    if package_id:
        check("assets" not in p.raw, "OPERATIONS_AMBIGUOUS_ASSET_REGISTER")
        package = ctx.json(package_id)
        check(isinstance(package, dict) and package.get("project_id") == p.raw["project"],
              "OPERATIONS_FM_PROJECT")
        # Reuse CS-FM-1 validation of the verified package and its review digest.
        values = fm_exchange._rows(package)
        p.raw = dict(p.raw, assets=[dict(row, project=p.raw["project"], ref=package_id,
                     date=row["observed_on"], locator=f'Dòng {i}', verified=True)
                     for i, row in enumerate(values, 2)])
    return {r["asset_id"]: r for r in p.series("assets", {}, key=("asset_id",))}


def _matches(r, a):
    return all(label(r.get(k)) and r[k] == a.get(k) for k in IDENTITY)


def _trace(p, ctx):
    args = p.raw.get("bim_requirements")
    if args is None:
        return None
    check(isinstance(args, dict) and args.keys() == {"requirements_id", "scope_id", "evidence_id"},
          "OPERATIONS_REQUIREMENT_BINDING")
    result = package_requirements.review(args, ctx)
    return {r["subject"]: r for r in result["rows"] if r["rule"] == "BIM_REQUIREMENT"}


def _changed(rule, trace):
    if trace is None:
        return False
    row = trace.get(rule["requirement_id"])
    return (not row or row["state"] != "supported"
            or any(row[k] != rule.get(k) for k in ("scope", "milestone", "requirements_revision"))
            or any(row["requirement"][k] != rule.get(k) for k in ("target_revision", "criterion")))


def _asset_issue(asset, requirement, serials, at):
    if not requirement or requirement.get("approved") is not True:
        return "Thiếu hoặc chưa xác nhận yêu cầu bảo trì"
    if not asset or asset.get("verified") is not True or not _matches(asset, asset):
        return "Thiếu tài sản, số sê-ri, vị trí, hệ thống hoặc xác nhận bàn giao"
    if serials[asset["serial"].casefold()] != 1:
        return "Số sê-ri trùng tài sản khác"
    if asset["revision"] != requirement.get("target_revision"):
        return "Lần sửa sổ tài sản khác hồ sơ yêu cầu"
    fields = requirement.get("required_fields")
    if (not isinstance(fields, list) or not fields or len(fields) > 64 or not all(label(k) for k in fields)
            or len(fields) != len(set(fields))):
        return "Thiếu danh sách thông tin bắt buộc"
    absent = [k for k in fields if not label(asset.get(k)) and quantity(asset.get(k)) is None]
    if absent:
        return "Thiếu thông tin tài sản " + ", ".join(absent)[:300]
    start, warranty = day(asset.get("installed_on")), day(asset.get("warranty_until"))
    if not start or not warranty or start > min(at, warranty):
        return "Kiểm ngày lắp đặt và hạn bảo hành"
    if asset.get("effective_on") and (not day(asset["effective_on"]) or day(asset["effective_on"]) > at):
        return "Bản bàn giao chưa có hiệu lực tại ngày chốt"
    if not label(asset.get("manual")) or not label(asset.get("manual_revision")):
        return "Thiếu mã hoặc lần sửa hướng dẫn bảo trì"
    return ""


def _timing(order, reading, start, cutoff):
    if order.get("unit") == "day":
        due = day(order.get("due_on"))
        if not due or order.get("due_hours") is not None:
            return None, None, "Thiếu hoặc lẫn hạn ngày và giờ chạy"
        if due < start:
            return due, "carryover_overdue", ""
        if due > cutoff:
            return due, "outside_period", ""
        return due, "overdue" if due < cutoff else "due_today", ""
    if order.get("unit") == "h":
        due = quantity(order.get("due_hours"))
        hours = quantity(reading.get("hours")) if reading else None
        if (due is None or order.get("due_on") is not None or hours is None or reading.get("unit") != "h"
                or reading.get("serial") != order.get("serial") or day(reading["date"]) != cutoff):
            return None, None, "Thiếu ngưỡng hoặc số giờ chạy cùng thiết bị tại ngày chốt"
        return due, "overdue" if hours > due else "due_now" if hours == due else "upcoming", ""
    return None, None, "Sai đơn vị kỳ bảo trì"


def _completion(order, proof, asset, due, reading, at):
    if (not proof or not _matches(proof, asset) or proof.get("work_revision") != order["revision"]
            or proof.get("unit") != order["unit"] or proof.get("confirmed") is not True
            or not label(proof.get("checked_by"))):
        return None, "Thiếu minh chứng đúng tài sản, đơn vị và lần sửa phiếu"
    done = day(proof.get("done_on"))
    if not done or not day(order["date"]) <= done <= day(proof["date"]) <= at:
        return None, "Kiểm ngày thực hiện, ngày lập phiếu và ngày xác nhận"
    if done < day(asset["installed_on"]):
        return None, "Ngày hoàn tất trước ngày lắp đặt tài sản"
    if order["unit"] == "h":
        done = quantity(proof.get("done_hours"))
        if done is None or done > quantity(reading["hours"]):
            return None, "Thiếu số giờ lúc hoàn tất hoặc số đọc cao hơn mốc chốt"
    return "on_time" if done <= due else "late", ""


def maintenance(p, ctx):
    start, end, cutoff = day(p.raw.get("period_start")), day(p.raw.get("period_end")), p.cutoff.date()
    check(start and end and start <= cutoff <= end, "OPERATIONS_PERIOD")
    assets = _assets(p, ctx)
    rules = {r["asset_id"]: r for r in p.series("requirements", {}, key=("asset_id",),
             labels=("requirement_id", "target_revision", "procedure", "procedure_revision"), flags=("approved",))}
    orders = {r["work_id"]: r for r in p.series("orders", {}, key=("work_id",), labels=("asset_id",),
              optional_qty=("due_hours",))}
    proofs = {r["work_id"]: r for r in p.series("evidence", {}, key=("work_id",), optional_qty=("done_hours",))}
    proof_lines = Counter((r["ref"], r["revision"], r["locator"]) for r in proofs.values())
    readings = {r["asset_id"]: r for r in p.series("readings", {}, key=("asset_id",), optional_qty=("hours",))}
    trace = _trace(p, ctx)
    serials = Counter(a["serial"].casefold() for a in assets.values() if label(a.get("serial")))
    affected = {}
    held = {}
    asset_ids = set(assets) | set(rules) | {o["asset_id"] for o in orders.values()}
    for key in sorted(asset_ids):
        a, rule = assets.get(key, {}), rules.get(key, {})
        reason = _asset_issue(a, rule, serials, cutoff)
        if rule and _changed(rule, trace):
            reason = "Yêu cầu thông tin BIM đã đổi hoặc thiếu bằng chứng đúng mốc, kiểm lại sổ tài sản"
        if reason:
            held[key] = reason
            affected[key] = dict(asset_id=key, requirement_id=rule.get("requirement_id"),
                                 target_revision=rule.get("target_revision"), asset_revision=a.get("revision"),
                                 current_requirement=(trace or {}).get(rule.get("requirement_id"), {}).get(
                                     "requirement", {}).get("target_revision"),
                                 reason=reason, work_ids=[])
            p.note(a or rule or None, "fm_asset", "unknown", f"{key} · {reason}",
                   recipient="Quản lý BIM và trưởng kỹ thuật", **affected[key])
    for key in sorted(set(proofs) - set(orders)):
        p.note(proofs[key], "fm_extra_evidence", "unknown", "Minh chứng ngoài danh sách phiếu", work_id=key)
    for key in sorted(set(readings) - set(assets)):
        p.note(readings[key], "fm_extra_meter", "unknown", "Số đo không có tài sản đối chiếu", asset_id=key)
    if not orders:
        p.note(None, "fm_orders", "unknown", "Chưa có phiếu đủ mã trong kỳ, kiểm lại sổ công việc.")
    dated, hourly, carryover = Counter(), Counter(), Counter()
    uncertain_daily = False
    entries, shifts, faults = [], [], defaultdict(list)
    for key, order in sorted(orders.items()):
        asset_id = order["asset_id"]
        a, rule = assets.get(asset_id, {}), rules.get(asset_id, {})
        proof, reading = proofs.get(key), readings.get(asset_id)
        due, state, reason = _timing(order, reading, start, cutoff)
        prior = state == "carryover_overdue"
        if asset_id in held:
            reason = held[asset_id]
            affected[asset_id]["work_ids"].append(key)
        elif (not _matches(order, a) or not label(order.get("owner"))
              or any(order.get(k) != rule[k] for k in ("procedure", "procedure_revision", "requirement_id"))
              or order.get("asset_revision") != a["revision"]):
            reason = "Phiếu khác tài sản, vị trí, quy trình hoặc lần sửa. Tra lại hồ sơ bàn giao"
        elif order.get("status") not in ("open", "completed"):
            reason = "Chưa rõ tình trạng phiếu"
        elif proof and proof_lines[proof["ref"], proof["revision"], proof["locator"]] > 1:
            reason = "Cùng dòng biên bản được dùng cho nhiều phiếu, cần trưởng ca kiểm"
        elif not reason and order["status"] == "completed" and state != "outside_period":
            state, reason = _completion(order, proof, a, due, reading, cutoff)
            if prior and not reason:
                state = "carryover_completed"
        elif order["status"] == "open" and proof:
            reason = "Phiếu còn mở nhưng có minh chứng thực hiện, cần trưởng ca kiểm"
        if reason:
            state = "hold"
            if not prior and order.get("unit") != "h":
                uncertain_daily = True
        transfer = state in ("overdue", "carryover_overdue", "due_today", "due_now")
        outcome = ("unknown" if state == "hold" else "warning" if state == "late" or transfer
                   else "pass" if state == "on_time" else "info")
        message = reason or {"on_time": "Có minh chứng hoàn tất đúng hạn", "late": "Hoàn tất trễ",
            "overdue": "Còn mở và quá hạn, chuyển ca", "due_today": "Đến hạn hôm nay, chuyển ca",
            "carryover_overdue": "Quá hạn từ kỳ trước, chuyển ca riêng ngoài số đến hạn trong kỳ",
            "carryover_completed": "Phiếu có hạn trước kỳ đã có minh chứng hoàn tất, tách khỏi tỷ lệ trong kỳ",
            "due_now": "Đã tới mốc giờ chạy, chuyển ca", "upcoming": "Chưa đến ngưỡng giờ chạy",
            "outside_period": "Ngoài kỳ chốt"}[state]
        if prior:
            carryover[state] += 1
        elif order.get("unit") == "day" and due is not None and start <= due <= cutoff:
            dated[state] += 1
        if order.get("unit") == "h":
            hourly[state] += 1
        if label(order.get("fault_code")) and not prior and state not in ("hold", "outside_period"):
            faults[(asset_id, order["fault_code"])].append(key)
        row = dict(work_id=key, work_revision=order["revision"], asset_id=asset_id, serial=order.get("serial"),
                   room=order.get("space_name"), system=order.get("system_name"), owner=order.get("owner"),
                   asset_revision=a.get("revision"), warranty_until=a.get("warranty_until"),
                   requirement_id=rule.get("requirement_id"), target_revision=rule.get("target_revision"),
                   procedure=order.get("procedure"), procedure_revision=order.get("procedure_revision"),
                   unit=order.get("unit"), due_on=order.get("due_on"), due_hours=order.get("due_hours"),
                   observed_hours=reading and reading.get("hours"), done_on=proof and proof.get("done_on"),
                   done_hours=proof and proof.get("done_hours"), evidence=proof and proof.get("ref"), state=state)
        entries.append(row)
        if transfer:
            shifts.append(row)
        p.note(order, "fm_order", outcome, f"{key} · {asset_id} · {message}", **row)
    repeated = [dict(asset_id=k[0], fault_code=k[1], work_ids=v) for k, v in faults.items() if len(v) > 1]
    p.data.update(register=entries, shift_handover=shifts, affected_assets=list(affected.values()),
                  repeat_faults=repeated, closed_by_tool=False)
    due_count = sum(dated.values())
    ratio = None
    # A disputed prior-period order still needs review, but its known due date
    # cannot affect the denominator for the current period.
    if due_count and not uncertain_daily and "orders" not in p.blocked:
        ratio = (Decimal(dated["on_time"]) * 100 / due_count).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return p.finish("Trưởng kỹ thuật đối chiếu phiếu và việc chuyển ca. Không tự đóng việc hay điều khiển thiết bị.",
                    due=due_count, on_time=dated["on_time"], on_time_pct=float(ratio) if ratio is not None else None,
                    late=dated["late"], open_overdue=dated["overdue"], due_today=dated["due_today"],
                    carryover_overdue=carryover["carryover_overdue"],
                    held_orders=sum(r["state"] == "hold" for r in entries), hourly_orders=sum(hourly.values()),
                    hourly_due=hourly["due_now"] + hourly["overdue"], affected_assets=len(affected),
                    shift_handover=len(shifts), repeated_faults=len(repeated))
