"""Review linked extracts without opening a model or changing any issue state."""
from collections import defaultdict
from decimal import Decimal

from servers.design_coordination_bim import federation, model_change
from servers.design_coordination_options import structural_options
from servers.onboarding_schema import obj, string
from servers.site_design_data import finding, groups, number, pack, references, registers, single, text, yes
from servers.storage import check


_FIELDS = {
    "flow": ("L/s", "Chủ trì thông gió"),
    "power": ("kW", "Chủ trì điện và bộ môn đặt thiết bị"),
    "voltage": ("V", "Chủ trì điện và bộ môn đặt thiết bị"),
    "drain": ("mm", "Chủ trì cấp thoát nước"),
    "opening": ("mm", "Kết cấu"),
    "clearance": ("mm", "Kiến trúc"),
}
_TO_BASE = {
    "L/s": {"L/s": (1, 1), "m³/h": (10, 36)},
    "kW": {"kW": (1, 1), "W": (1, 1000)},
    "V": {"V": (1, 1)},
    "mm": {"mm": (1, 1), "m": (1000, 1)},
}


def _quantity(r, target):
    value = number(r.get("value"))
    unit = r.get("unit")
    if value is not None and value >= 0 and text(unit) and unit in _TO_BASE.get(target, {}):
        numerator, denominator = _TO_BASE[target][unit]
        return value * numerator / denominator
    return None


def _connections(data):
    fields = ("system", "equipment", "point", "parameter")
    catalogs, rows = [], []
    incomplete = set()
    unclear_flow = set()
    for table in ("schematic", "schedule", "model_extract"):
        complete = []
        for r in data[table]:
            if all(text(r.get(k)) for k in fields):
                complete.append(r)
            else:
                source_system = r["system"] if text(r.get("system")) else None
                if text(r.get("point")):
                    incomplete.add((source_system, r["point"]))
                if r.get("parameter") == "flow" or not text(r.get("parameter")):
                    unclear_flow.add(source_system)
                rows.append(finding(r["point"] if text(r.get("point")) else r["_ref"], "mep_key", "unknown",
                                    "Thiếu mã hệ, thiết bị, đầu nối hoặc đại lượng", "Chủ trì cơ điện",
                                    source=r["_ref"], value=r.get("value"), unit=r.get("unit")))
        catalogs.append(groups(complete, *fields))
    rules = groups(data["unit_rules"], "parameter")
    totals = defaultdict(list)
    for key in sorted(set().union(*catalogs)):
        system, machine, point, parameter = key
        records = [c.get(key, []) for c in catalogs]
        diagram, schedule, model = map(single, records)
        all_records = [r for group in records for r in group]
        rule = single(rules.get((parameter,), []))
        target, recipient = _FIELDS.get(parameter, (None, "Chủ trì cơ điện"))
        limit = number(rule.get("tolerance"))
        x, y, z = [_quantity(r, target) for r in (diagram, schedule, model)]
        status, schedule_delta, model_delta = "unknown", None, None
        if (system, point) in incomplete or (None, point) in incomplete or not all((diagram, schedule, model)):
            reason = "Thiếu hoặc trùng dòng theo hệ, thiết bị và đầu nối"
        elif (not target or rule.get("unit") != target or not text(rule.get("source"))
              or not yes(rule.get("confirmed")) or limit is None or limit < 0 or None in (x, y, z)):
            reason = "Thiếu giá trị, quy đổi đơn vị hoặc dung sai đã xác nhận"
        elif not all(text(r.get(k)) for r in all_records for k in ("location", "direction", "issue")):
            reason = "Thiếu vị trí, chiều hoặc phiên bản nguồn"
        elif not text(diagram.get("sheet")) or not text(model.get("element_id")):
            reason = "Thiếu mã tờ hoặc phần tử mô hình"
        elif (len({r["direction"] for r in all_records}) > 1 or len({r["location"] for r in all_records}) > 1
              or parameter == "flow" and diagram["direction"] not in ("supply", "return")):
            reason = "Xác minh vị trí, chiều cấp và hồi hoặc chiều kết nối"
        elif parameter != "flow" and (not text(schedule.get("vendor_ref"))
                                      or not all(text(r.get("manufacturer")) for r in all_records)):
            reason = "Thiếu thông số hãng hoặc mã hãng trong nguồn"
        elif parameter in ("power", "voltage") and any(
                not text(r.get(k)) or r[k] != schedule.get(k) for r in all_records for k in ("panel", "circuit")):
            reason = "Thiếu hoặc khác mã tủ, số mạch"
        elif schedule["issue"] != model["issue"]:
            reason = "Bảng máy và bản trích khác lần sửa"
        elif diagram["issue"] != schedule["issue"]:
            reason = f'Tờ {diagram["sheet"]} ở {diagram["issue"]}, cần kiểm với bảng máy {schedule["issue"]}'
        elif parameter != "flow" and len({r["manufacturer"] for r in all_records}) > 1:
            reason = f'Khác hãng, rà lại tờ {diagram["sheet"]} và thông số máy'
        else:
            schedule_delta, model_delta = y - x, z - x
            status = "pass" if max(abs(schedule_delta), abs(model_delta)) <= limit else "fail"
            reason = (f'{diagram["sheet"]} · Bảng trừ sơ đồ {schedule_delta.normalize():+f} {target}'
                      f' · Mô hình trừ sơ đồ {model_delta.normalize():+f} {target}')
            if status == "pass":
                recipient = "Chủ trì cơ điện và vận hành"
        if parameter == "flow":
            # A missing schematic row must not remove the point from the system total.
            directions = {r["direction"] for r in all_records if r.get("direction") in ("supply", "return")}
            if len(directions) != 1:
                unclear_flow.add(system)
            direction = next(iter(directions)) if len(directions) == 1 else ""
            totals[(system, direction)].append((x, y, z) if model_delta is not None else None)
        rows.append(finding(point, "mep_connection", status, f"{machine} · {parameter} · {reason}",
                            recipient, system=system, equipment=machine, parameter=parameter,
                            location=diagram.get("location"), direction=diagram.get("direction"),
                            sources=references(all_records), rule_source=rule.get("source"),
                            sheet=diagram.get("sheet"), sheet_issue=diagram.get("issue"),
                            schedule_issue=schedule.get("issue"), model_issue=model.get("issue"),
                            original_vendor=diagram.get("manufacturer"), vendor=schedule.get("manufacturer"),
                            vendor_source=schedule.get("vendor_ref"), element=model.get("element_id"),
                            schematic_value=diagram.get("value"), schematic_unit=diagram.get("unit"),
                            schedule_value=schedule.get("value"), schedule_unit=schedule.get("unit"),
                            model_value=model.get("value"), model_unit=model.get("unit"), unit=target,
                            schedule_delta=float(schedule_delta) if schedule_delta is not None else None,
                            model_delta=float(model_delta) if model_delta is not None else None))
    result = pack(rows)
    result["summary"]["open_items"] = sum(r["outcome"] != "pass" for r in rows)
    flow = []
    for (system, direction), values in totals.items():
        entry = dict(system=system, direction=direction, unit="L/s", points=len(values))
        if None not in unclear_flow and system not in unclear_flow and None not in values:
            entry.update({k: float(sum(v, Decimal(0))) for k, v in zip(
                ("schematic", "schedule", "model"), zip(*values))})
        flow.append(entry)
    result["data"] = dict(flow_totals=flow)
    return result


_TOOLS = {
    "mep_connection_reconcile": ("Compare schematics, supplier schedules and MEP model connection extracts.",
                                 ("schematic", "schedule", "model_extract", "unit_rules"), _connections),
    "revit_change_reconcile": ("Review a change ticket against before and after extracts including unaffected items.",
                               ("ticket", "before", "after", "scope"), model_change),
    "bim_federation_preflight": ("Check linked models, control points, pair coverage and unresolved issues.",
                                 ("manifest", "control", "clash_matrix", "previous_scope"), federation),
}


def contracts():
    return {name: ("design", desc, obj(**{k + "_id": string() for k in fields}))
            for name, (desc, fields, _) in _TOOLS.items()}


def review(name, args, ctx):
    check(name in _TOOLS, "COORDINATION_UNKNOWN_TOOL")
    _, fields, worker = _TOOLS[name]
    independent = {_connections: ("schematic", "schedule", "model_extract"),
                   model_change: ("before", "after", "ticket")}
    return worker(registers(args, ctx, fields, independent=independent.get(worker, ())))
