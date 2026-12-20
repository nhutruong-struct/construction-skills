"""Recompute three discipline extracts before reviewing a single wall lot."""
from servers import lot_cost, lot_schedule, lot_sources
from servers import planning_lookahead, qa_inspection_dossier, qs_wall_boq
from servers.onboarding_schema import obj, pick, string, tool
from servers.storage import check, encode


def definition():
    qs, qa, plan = (worker.spec() for worker in (qs_wall_boq, qa_inspection_dossier, planning_lookahead))
    records = lot_sources.records_schema()
    identity = records["items"]["properties"]
    trace = {k: identity[k] for k in ("source", "revision", "scope", "data_date")}
    wall = qs["outputSchema"]["properties"]["lines"]["items"]["properties"]
    quantity = obj(**{k: wall[k] for k in ("wall_id", "net_m2", "net_m3")},
                   unlocated_count={"type": "integer", "minimum": 0})
    action = qa["outputSchema"]["properties"]["findings"]["items"]
    no = {"type": "boolean", "const": False}
    spec = tool(
        "wall_lot_review",
        "Đối chiếu khối lượng xây tường, hồ sơ QA/QC, tiến độ theo WBS và đơn giá theo BOQ tại cùng ngày chốt số liệu. Đơn giá tính bằng VND. "
        "Use original extracts, four declared source records and one activity per wall line. "
        "Recompute quantities, evidence gaps, workday variances and indicative costs. "
        "No live access, approval or payment. Up to 64 wall rows and 256 KiB per lot.",
        obj(**trace, records=records, qs=qs["inputSchema"], qa=qa["inputSchema"],
            planning=plan["inputSchema"], prices=lot_cost.prices_schema(), links=lot_schedule.links_schema()),
        obj(**trace, records=records, baseline_id=string(), request_id=string(),
            qa_status=pick("needs_action", "ready_for_review"), status=pick("needs_action", "ready_for_review"),
            approved=no, write_allowed=no,
            quantities=dict(type="array", items=quantity, minItems=1, maxItems=64),
            schedule=lot_schedule.output_schema(), cost=lot_cost.output_schema(),
            actions=dict(type="array", items=action, maxItems=512)))
    return dict(spec, domain="coordination", phase=1, effect="read", strict=True)


_PRICE_ACTIONS = {
    "unmapped": "Xác nhận mã BOQ và đơn vị đo cho tường.",
    "missing_price": "Xin đơn giá đúng mã BOQ và đơn vị đo.",
    "unit_mismatch": "Đối chiếu đơn vị BOQ với đơn giá. Không tự quy đổi diện tích sang thể tích.",
}


def run(args):
    check(len(encode(args)) <= 256 * 1024, "LOT_INPUT_TOO_LARGE")
    lot_sources.verify(args)
    qs = qs_wall_boq.run(args["qs"])
    qa = qa_inspection_dossier.run(args["qa"])
    plan = planning_lookahead.run(args["planning"])
    schedule = lot_schedule.evaluate(qs, plan, args["links"])
    cost = lot_cost.evaluate(qs, args["prices"])
    actions = list(qa["findings"])
    quantities = []
    for row in qs["lines"]:
        missing = len(row["unlocated_ids"])
        quantities.append(dict(wall_id=row["wall_id"], net_m2=row["net_m2"],
                               net_m3=row["net_m3"], unlocated_count=missing))
        if missing:
            actions.append(dict(code="unlocated_opening", subject=row["wall_id"], owner="QS",
                                action=f"Kiểm tra vị trí và khả năng chồng lấn của {missing} lỗ mở."))
    for row in cost["lines"]:
        if row["status"] != "priced":
            actions.append(dict(code=row["status"], owner="QS", subject=row["wall_id"],
                                action=_PRICE_ACTIONS[row["status"]]))
    for row in schedule["lines"]:
        if row["status"] == "unmapped":
            actions.append(dict(code="missing_link", owner="PLANNING", subject=row["wall_id"],
                                action="Xác nhận công việc và mã WBS của dòng tường."))
    for activity in schedule["late_activities"]:
        actions.append(dict(code="late_activity", owner="PLANNING", subject=activity,
                            action="Đối chiếu dự báo với mốc gốc và xác nhận phương án xử lý chậm."))
    trace = {k: args[k] for k in ("source", "revision", "scope", "data_date", "records")}
    return dict(**trace, baseline_id=plan["baseline_id"], request_id=qa["draft"]["request"]["id"],
                qa_status=qa["status"], status="needs_action" if actions else "ready_for_review",
                approved=False, write_allowed=False, quantities=quantities,
                schedule=schedule, cost=cost, actions=actions)
