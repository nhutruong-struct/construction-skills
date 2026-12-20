"""Paired fictional handoffs. Only the injected reviewer executes a tool or opens a store."""
from examples.workbench import commercial, design, management, operations, shifts, trade_shift
from servers.storage import check


DAY = "2026-07-24"
PROJECT = "DEMO-CS"
SHIFT_AREA = "T04-A-B4"
QS_AREA = "T04-A/B4"  # Location index S04: the field identifier cannot contain a slash.


def _source(case):
    return case["assets"][case["args"]["source_id"]]


def _call(review, name, case):
    # The original sample expectations do not apply to the re-issued packet.
    return review(name, dict(args=case["args"], assets=case["assets"], expect={}))


def _one(rows, **wanted):
    hits = [r for r in rows if all(r.get(k) == v for k, v in wanted.items())]
    check(len(hits) == 1, "LINK_EXPECTED_ONE_" + "_".join(wanted))
    return hits[0]


def _fields(row, *keys):
    return {key: row[key] for key in keys}


def _same_sources(received, *issued):
    read = {s["id"]: s["sha256"] for s in received["trace"]["sources"]}
    return all(read.get(s["id"]) == s["sha256"] for doc in issued for s in doc["trace"]["sources"])


def _work(review, measured):
    packet = shifts.role_cases()["vn-foreman"]
    foreman = _source(packet)
    foreman.update(scope=SHIFT_AREA, areas=[SHIFT_AREA], labor=[])
    task = dict(task_id="BT-S04", area=SHIFT_AREA, unit="m3")
    foreman["work"][0].update(**task, scope_ids=["S04-B4"], reported=8, rework=1)
    crew = _one(_call(review, "site_output_reconcile", packet)["rows"], rule="SHIFT_OUTPUT")
    check(crew["state"] == "DA_DOI_CHIEU" and crew["new_quantity"] == 7 and crew["work_day"] == DAY
          and crew["scope_ids"] == ["S04-B4"] and _fields(crew, *task) == task, "LINK_CREW")
    packet = shifts.role_cases()["vn-site-engineer"]
    engineer = _source(packet)
    engineer.update(scope=SHIFT_AREA, areas=[SHIFT_AREA], labor=[], blockers=[])
    engineer["task_map"][0].update(**task, wbs="1.04")
    engineer["work"][0].update(**task, crew_id=crew["crew_id"], scope_ids=crew["scope_ids"],
                               reported=crew["new_quantity"], rework=crew["rework"], includes_rework=False, planned=7)
    engineer["inspections"][0].update(**task, record_id="BB-14", scope_ids=crew["scope_ids"],
                                      documented=measured, accepted=measured, conclusion="accepted")
    work = _one(_call(review, "site_output_reconcile", packet)["rows"], rule="SHIFT_OUTPUT")
    check(work["state"] == "DA_DOI_CHIEU" and work["accepted"] == measured
          and all(work[k] == crew[k] for k in (*task, "crew_id", "scope_ids", "shift", "work_day",
                                                "new_quantity", "rework")), "LINK_ENGINEER")
    return work


def _inspection(review, work):
    log = _one(work["inspection_sources"], record_id="BB-14", checked_on=DAY, unit=work["unit"])
    register = _source(shifts.role_cases()["vn-site-qa-qc"])
    case = _one(register["cases"], inspection_id="T01", round=2)
    case.update(area=work["area"], drawing_id="S04", drawing_revision="R02", inspection_id=work["task_id"],
                itp_item="ITP-S04", due=DAY)
    proofs = [r for r in register["evidence"] if r["inspection_id"] == "T01"]
    for proof in proofs:
        proof.update(area=work["area"], inspection_id=case["inspection_id"], itp_item=case["itp_item"])
        if proof["kind"] == "record":
            proof.update(document_id=log["record_id"], result=log["conclusion"], locator=log["qa_row_id"],
                         measurement=dict(value=work["accepted"], unit=work["unit"]))
        if proof["kind"] == "drawing":
            proof.update(document_id=case["drawing_id"], revision=case["drawing_revision"])
    register.update(scope=work["area"], areas=[work["area"]], cases=[case], evidence=proofs)
    origins = [(r["source"], "R02" if r["source"] == "DRAWING" else r["revision"]) for r in register.pop("sources")]
    packet = shifts._packet("link-bt-s04", register, origins, {})
    qa = _one(_call(review, "site_evidence_review", packet)["data"]["cases"], case_id=work["task_id"])
    check(qa["area"] == SHIFT_AREA and qa["state"] == "DA_DOI_CHIEU" and qa["record_id"] == log["record_id"]
          and qa["official_result"] == "accepted" and qa["qa_confirmed"] and qa["supervisor_confirmed"],
          "LINK_UNCONFIRMED_INSPECTION")
    proof = _one(qa["evidence"], kind="record", document_id=qa["record_id"])
    _one(qa["evidence"], kind="drawing", document_id="S04", revision="R02", inspection_id=work["task_id"])
    check(proof["measurement"] == {"value": work["accepted"], "unit": "m3"}
          and proof["reviewed_at"][:10] == DAY and proof["locator"] == log["qa_row_id"], "LINK_MEASUREMENT")
    return proof


def _certificate(review, work, record):
    suite = commercial.cases()
    packet = suite["qs_period_review"]
    qs = _source(packet)
    check((qs["project"], qs["area"], qs["boq"], qs["unit"], qs["date"]) ==
          (PROJECT, QS_AREA, work["task_id"], record["measurement"]["unit"], DAY), "LINK_QS_SCOPE")
    # Simulate the two revised extracts for this exercise. BB-11 stays at 10 m3.
    updated = _one(qs["records"], ref=record["document_id"])
    updated.update(date=record["reviewed_at"][:10], locator=record["locator"],
                   revision=record["revision"], quantity=record["measurement"]["value"])
    qs["current"]["cumulative"] = qs["previous"]["cumulative"] + sum(r["quantity"] for r in qs["records"])
    measurement = _call(review, "qs_period_review", packet)
    line = measurement["data"].get("qs_line")
    check(line and line["records"] == ["BB-11", "BB-14"] and line["unit"] == "m3"
          and line["boq"] == work["task_id"] and line["area"] == QS_AREA, "LINK_QS_LINE")
    rows = [_one(measurement["rows"], rule="records", ref=ref, outcome="pass") for ref in line["records"]]
    check(rows[0]["quantity"] == 10 and rows[1]["quantity"] == record["measurement"]["value"]
          and rows[1]["locator"] == record["locator"] and rows[1]["revision"] == record["revision"]
          and rows[1]["date"] == record["reviewed_at"][:10] and rows[1]["drawing_revision"] == "R02"
          and all(_fields(r, "project", "contract", "boq", "area", "unit", "drawing_id") ==
                  _fields(line, "project", "contract", "boq", "area", "unit", "drawing_id") for r in rows),
          "LINK_QS_RECORDS")
    packet = suite["contract_period_review"]
    contract = _source(packet)
    contract["qs"] = qs
    current = contract["current"]
    current["qs_ref"] = line["ref"]
    current["certified_vnd"] = (contract["previous"]["certified_vnd"] + current["other_work_vnd"]
                                + line["quantity"] * contract["rate"]["unit_price_vnd"])
    certificate = _call(review, "contract_period_review", packet)
    check(certificate["summary"]["proposal_vnd"] is not None
          and certificate["data"]["qs_review"]["data"]["qs_line"] == line
          and all(_one(certificate["data"]["qs_review"]["rows"], rule="records", ref=r["ref"]) == r for r in rows),
          "LINK_CERTIFICATE")
    return line, packet, certificate


def _accounts(review, contract, certificate):
    period = _one(certificate["rows"], rule="period_value", contract="HD-15", period="K5", project=PROJECT)
    # Independent payment/receipt crosswalk. No money is derived from the proposal.
    voucher = dict(ref="PC-05", revision="R02", locator="Sổ chi dòng 5", receipt_ref="PT-05", receipt_revision="R02",
                   contract="HD-15", period="K5", date=DAY, project=PROJECT, currency="VND",
                   amount_vnd=200000000, confirmed=True)
    receipt = _one(certificate["rows"], rule="receipts", ref=voucher["receipt_ref"], date=DAY)
    check(all(period[k] == voucher[k] for k in ("project", "contract", "period", "currency"))
          and receipt["received_vnd"] == period["received_vnd"] == voucher["amount_vnd"], "LINK_PAYMENT")
    # Mapping in the fictional accounts register: HD-15 / K5 and TU-08 share cost code VT-04.
    # TU-08 tracks distinct site expenses; never post the contract payment to this advance.
    packet = commercial.cases()["site_advance_review"]
    ledger = _source(packet)
    payment_id = "link1-payment-pc-05"
    packet["assets"][payment_id] = voucher
    ledger.update(**_fields(period, "period", "project"), contract_payment_id=payment_id,
                  contract_receipt=dict(**_fields(receipt, "project", "date", "locator", "ref", "revision", "received_vnd"),
                                        **_fields(period, "contract", "period", "currency")))
    accounts = _call(review, "site_advance_review", packet)
    payment = _one(accounts["rows"], rule="contract_payment")
    check(payment["outcome"] == "pass" and payment["source_id"] == payment_id
          and payment["ref"] == "PC-05" and payment["revision"] == "R02" and payment["date"] == DAY
          and payment["receipt_ref"] == receipt["ref"] and payment["receipt_revision"] == receipt["revision"]
          and payment["paid_vnd"] == receipt["received_vnd"]
          and all(payment[k] == period[k] for k in ("contract", "period", "project", "currency"))
          and any(s["id"] == payment_id for s in accounts["trace"]["sources"]), "LINK_PAYMENT")
    statement = _one(accounts["rows"], rule="advance_balance", period=period["period"],
                     project=period["project"], advance_id="TU-08", cost_code="VT-04")
    receivable = _one(accounts["rows"], rule="receivable", project=period["project"], ref="CN-08")
    check(receivable["outcome"] == "pass" and receivable["date"] == DAY
          and receivable["balance_vnd"] == statement["balance_vnd"] == accounts["summary"]["balance_vnd"],
          "LINK_ADVANCE_CLOSING")
    pm_case = management.forecast_case()
    pm = _source(pm_case)
    pm.update(**_fields(statement, "cost_code", "period"))
    pm_case["assets"].update(contract["assets"], **packet["assets"])
    result = _call(review, "project_forecast_review", pm_case)
    check(_same_sources(result, certificate, accounts)
          and result["data"].get("contract_change", {}).get("summary") == certificate["summary"]
          and result["data"].get("advance_expense", {}).get("summary") == accounts["summary"], "LINK_PM_COST")
    return payment["paid_vnd"], result["summary"]["forecast_vnd"]


def _production(review, changed):
    work = _work(review, 5 if changed else 6)
    record = _inspection(review, work)
    qs, contract, certificate = _certificate(review, work, record)
    paid, forecast = _accounts(review, contract, certificate)
    return dict(crew_m3=work["new_quantity"], inspection_m3=record["measurement"]["value"],
                period_m3=qs["quantity"], proposal_vnd=certificate["summary"]["proposal_vnd"],
                paid_vnd=paid, forecast_vnd=forecast)


def _stock_issue(review, order):
    lot = _one(order["data"]["stock_check"], lot_id="LO-11", project=PROJECT, date=DAY)
    delivery = _one(order["data"]["delivery_check"], po="PO-77", line_id="01", batch_id="D1")
    packet = trade_shift.stock_handoff_case()
    card = _source(packet)
    source_lot = card["lots"][0]
    item = _fields(lot, "item_code", "spec", "area", "unit", "lot_id")
    check(item == _fields(source_lot, *item) and _fields(delivery, *commercial.PIPE) == commercial.PIPE
          and lot["held"] == source_lot["hold"] + source_lot["pending_check"]
          and lot["reserved"] == source_lot["reserved"] and lot["available"] >= 12, "LINK_STOCK_SCOPE")
    # The snapshot in the request includes the 30 m already delivered under PO-77.
    # The subsequent warehouse count is independent of the planned outstanding delivery.
    source_lot.update(opening=190, counted=208)
    check(source_lot["opening"] + delivery["received"] == lot["quantity"], "LINK_DUPLICATE_RECEIPT")
    card["movements"] = [
        dict(**trade_shift._line("IN-11", "PAPER"), **item, line_id=delivery["line_id"],
             ticket_id="PN-PO-77-D1", date=delivery["date"], event="receipt", quantity=delivery["received"],
             confirmed_by="Thủ kho"),
        dict(**trade_shift._line("OUT-11", "PAPER"), **item, line_id="01", ticket_id="PX-11",
             date=DAY, event="issue", quantity=12, confirmed_by="Thủ kho")]
    stock = _call(review, "stock_movement_review", packet)
    balance = _one(stock["data"]["lots"], **item)
    check(balance["state"] == "DA_DOI_CHIEU" and balance["difference"] == 0, "LINK_STOCK_COUNT")
    received = _one(balance["verified_movements"], event="receipt", **item)
    check(received["ticket_id"] == f'PN-{delivery["po"]}-{delivery["batch_id"]}'
          and received["line_id"] == delivery["line_id"] and received["date"] == delivery["date"]
          and received["quantity"] == delivery["received"], "LINK_STOCK_RECEIPT")
    ticket = _one(balance["verified_movements"], ticket_id="PX-11", date=DAY, event="issue", line_id="01",
                  quantity=12, **item)
    return ticket, balance["available"]


def _installation(review, ticket):
    packet = trade_shift.role_cases()["vn-mep-installer"]
    mep = _source(packet)
    # The crew register links route N3 to PX-11 line 01. Issued and installed lengths are separate facts.
    route = _one(mep["cases"], case_id="N3")
    check(ticket["ticket_id"] == "PX-11" and ticket["line_id"] == "01" and ticket["lot_id"] == "LO-11"
          and route["unit"] == ticket["unit"] and route["quantity"] <= ticket["quantity"], "LINK_ISSUE_TICKET")
    location = dict(area=ticket["area"], level="T08", room="802")
    route.update(**location, material_codes=[ticket["item_code"]])
    proofs = [r for r in mep["evidence"] if r["case_id"] == "N3"]
    for proof in proofs:
        proof.update(**location)
        if proof["kind"] == "material":
            proof.update(document_id=ticket["ticket_id"], material_code=ticket["item_code"],
                         locator=f'{ticket["lot_id"]}/{ticket["line_id"]}')
    mep.update(areas=[ticket["area"]], cases=[route], evidence=proofs)
    doc = _call(review, "site_evidence_review", packet)
    run = _one(doc["data"]["runs"], case_id="N3", area=ticket["area"], unit=ticket["unit"])
    _one(run["evidence"], kind="material", document_id="PX-11", material_code="DN100", locator="LO-11/01")
    check(not run["excluded_evidence"] and run["quantity"] == route["quantity"]
          and run["state"] == "CHO" and run["acceptance_document"] is None, "LINK_INSTALLATION")
    return run["quantity"]


def _supply(review, changed):
    suite = commercial.cases()
    tender = _call(review, "tender_addendum_review", suite["tender_addendum_review"])
    requirement = tender["data"]["requirement"]
    check(requirement["ref"] == "PL-02" and requirement["date"] == DAY and requirement["revision"] == "R02"
          and _fields(requirement, *commercial.PIPE) == commercial.PIPE, "LINK_ADDENDUM")
    packet = suite["procurement_delivery_review"]
    buying = _source(packet)
    buying["demand"] = dict(requirement, need_by=buying["demand"]["need_by"])
    first = _one(buying["deliveries"], po="PO-77", batch_id="D1")
    first.update(quantity=52, arrival="2026-07-31" if changed else "2026-07-27")
    order = _call(review, "procurement_delivery_review", packet)
    summary = order["summary"]
    check(summary["required"] is not None and summary["available"] == 180, "LINK_PROCUREMENT")
    ticket, available = _stock_issue(review, order)
    installed = _installation(review, ticket)
    return dict(demand_m=requirement["quantity"], on_time_m=summary["on_time"], required_m=summary["required"],
                packed_m=_one(order["rows"], rule="delivered_price", vendor="B")["buy_quantity"],
                issued_m=ticket["quantity"], available_m=available, installed_m=installed)


def _architecture(review, comparison, prior, previous_issue):
    # Fictional area schedule for block A. All areas except hall P301 stay at 4,200 m².
    fixed = 4200
    check(comparison["block"] == "A" and comparison["unit"] == "m2" and comparison["indicator"] == "GFA"
          and comparison["drawing_ref"] == "KT-01" and comparison["delta"] is not None, "LINK_PERMIT_SCOPE")
    room = dict(level="L3", room_id="P301", purpose="Sảnh", method=comparison["method"])
    current = comparison["drawing_revision"]
    plans = [dict(**room, issue=issue, area_m2=total - fixed, sheet="KT-01", phase=phase, closed=True)
             for issue, total, phase in ((previous_issue, prior, "before"),
                                         (current, comparison["drawing_value"], "after"))]
    change = dict(level="L3", from_rooms=["P301"], to_rooms=["P301"], ticket=comparison["transmittal"],
                  from_issue=previous_issue, to_issue=current, confirmed=True)
    case = design._case({}, prefix="link-kt", plans=plans, changes=[change],
                        brief=[dict(**room, issue=current, area_m2=comparison["application_value"] - fixed)],
                        room_schedule=[dict(**room, issue=current, area_m2=comparison["indicator_table_value"] - fixed)])
    for asset in case["assets"].values():
        asset.update(scope="DEMO-CS-A", revision=current)
    doc = _call(review, "design_room_reconcile", case)
    row = _one(doc["rows"], rule="room_change", new_rooms="P301", ticket=comparison["transmittal"])
    check(row["outcome"] in ("pass", "fail") and row["brief_delta_m2"] == comparison["delta"]
          and row["measured_m2"] + fixed == comparison["drawing_value"], "LINK_ARCHITECTURE")
    return fixed + int(row["measured_m2"])


def _permit(review, changed):
    case = operations.permit_case()
    permit = _source(case)
    drawing = permit["drawing"][0]
    prior, previous_issue = (drawing["value"], drawing["revision"]) if changed else (4820, "R02")
    if changed:
        drawing.update(value=4820, revision="R04")
        permit["requirements"][0]["drawing_revision"] = drawing["revision"]
        for row in (permit["requests"][0], permit["receipts"][0]):
            row.update(issue_revision=drawing["revision"], transmittal="PC-04", receipt_id="BN-04", revision="R04")
        permit["receipts"][0]["ref"] = "BN-04"
        permit["requests"][0]["ref"] = "YC-04"
    decision = _call(review, "permit_dossier_review", case)
    revision = drawing["revision"]
    comparison = _one(decision["data"]["comparisons"], drawing_revision=revision, issue_revision=revision)
    verified_area = _architecture(review, comparison, prior, previous_issue)
    handoff = _one(decision["data"]["rfi_inputs"], ref="KT-01", revision=revision, issue_revision=revision)
    check(handoff["value"] == verified_area and handoff["unit"] == comparison["unit"]
          and handoff["basis_ref"] == comparison["application_ref"] and handoff["baseline"] == comparison["application_value"]
          and handoff["indicator"] == comparison["indicator"] and handoff["transmittal"] == comparison["transmittal"],
          "LINK_PERMIT_RFI")
    rfi_case = management.rfi_case(permit=True)
    register = _source(rfi_case)
    if changed:
        # Preserve the prior open issue and its old transmittal. Never transfer a response across revisions.
        register["transfers"].append(dict(register["transfers"][-1], ref=handoff["transmittal"],
                                          transmittal=handoff["transmittal"], issue_revision=revision, revision=revision))
        register["issues"].append(dict(handoff, value=verified_area))
    else:
        register["issues"][-1] = dict(handoff, value=verified_area)
    result = _call(review, "rfi_revision_review", rfi_case)
    _one(result["data"]["register"], issue_revision="R02", response_ref="PH-02", state="answered")
    item = _one(result["data"]["open_items"], issue_id="RFI-17", issue_revision=revision, response_ref=None)
    check(_fields(item, *handoff) == handoff, "LINK_RFI_SOURCE")
    pm_case = management.forecast_case()
    pm = _source(pm_case)
    pm["rfi_id"] = rfi_case["args"]["source_id"]
    pm_case["assets"].update(rfi_case["assets"])
    milestone = _one(pm["milestones"], milestone=item["milestone"])
    check(milestone["project"] == item["project"] == PROJECT and milestone["cutoff"] == item["date"] == DAY,
          "LINK_PERMIT_MILESTONE")
    project = _call(review, "project_forecast_review", pm_case)
    attention = _one(project["data"]["decisions"], issue_id=item["issue_id"], issue_revision=item["issue_revision"])
    check(_same_sources(project, result) and attention["difference"] == item["difference"] == comparison["delta"]
          and all(attention[k] == item[k] for k in ("ref", "unit", "indicator", "basis_ref", "value", "baseline",
                                                     "milestone", "owner", "due")), "LINK_PERMIT_PM")
    return dict(revision=int(revision[1:]), application_m2=comparison["application_value"], drawing_m2=verified_area,
                difference_m2=attention["difference"], open_revisions=result["summary"]["open_items"],
                forecast_vnd=project["summary"]["forecast_vnd"])


def _step(tool, role, key, explanation):
    return dict(tool=tool, role=role, key=key, check=explanation)


def _pair(review, index, procedure, title, change, steps, reviewer, outcome, expected):
    before, after = (procedure(review, revised) for revised in (False, True))
    check(before.keys() == after.keys() == expected.keys()
          and all((before[k], after[k]) == pair for k, pair in expected.items()), f"BUSINESS_LINK_{index}")
    return dict(id=index, title=title, change=change, before=before, after=after, steps=steps,
                reviewer=reviewer, outcome=outcome)


def run(review, *, trace=None):
    """Run all 30 handoff checks. Expected numbers are independent of the callback."""
    return [
        _pair(trace(1, review) if trace else review, 1, _production, "Từ sản lượng tổ đội đến dự báo chi phí",
              "Biên bản BB-14 giảm từ 6 xuống 5 m³ tại sàn S04. Phiếu chi PC-05 giữ nguyên.",
              [_step("site_output_reconcile", "vn-foreman", "BT-S04", "Tổ báo 8 m³ gồm 1 m³ làm lại."),
               _step("site_output_reconcile", "vn-site-engineer", "BT-S04", "Đối chiếu 7 m³ mới với BB-14."),
               _step("site_evidence_review", "vn-site-qa-qc", "BB-14", "Kiểm bản vẽ R02, số đo và xác nhận hai bên."),
               _step("qs_period_review", "vn-quantity-surveyor", "BT-S04", "Ghép BB-11 và BB-14 với lũy kế K4, K5."),
               _step("contract_period_review", "vn-contract-claims", "HD-15", "Tính lại phần QS theo 2 triệu đồng/m³."),
               _step("site_advance_review", "vn-site-accountant", "TU-08", "So PC-05 với PT-05, tách chi phí ứng VT-04."),
               _step("project_forecast_review", "vn-project-manager", "GOI-A", "Kiểm chi phí đã ghi nhận và phần còn lại.")],
              "Trưởng QS, kế toán trưởng và PM",
              "Đề nghị giảm 2 triệu đồng, dự báo giảm cùng mức. Tiền đã chi theo phiếu vẫn là 200 triệu đồng.",
              dict(crew_m3=(7, 7), inspection_m3=(6, 5), period_m3=(16, 15), proposal_vnd=(415000000, 413000000),
                   paid_vnd=(200000000, 200000000), forecast_vnd=(10500000000, 10498000000))),
        _pair(trace(2, review) if trace else review, 2, _supply, "Từ phụ lục DN100 đến phiếu cấp cho đội lắp đặt",
              "Dời 22 m còn lại của PO-77 đợt D1 từ 27/07 sang 31/07, qua ngày cần 30/07.",
              [_step("tender_addendum_review", "vn-tender-engineer", "PL-02", "Lấy 265 m từ phụ lục, giữ cảnh báo đơn cũ."),
               _step("procurement_delivery_review", "vn-procurement", "PO-77", "Tách hàng giữ, đã dành, đã nhận và giao muộn."),
               _step("stock_movement_review", "vn-site-storekeeper", "LO-11", "So phiếu nhập PN-PO-77-D1 và phiếu xuất PX-11."),
               _step("site_evidence_review", "vn-mep-installer", "PX-11", "Truy 12 m lắp ở tuyến N3 về lô LO-11, dòng 01.")],
              "Thủ kho, mua hàng và kỹ sư cơ điện",
              "Nhu cầu mua tăng 22 m. Số kiện quy đổi từ 66 lên 90 m. Tuyến N3 còn chờ biên bản nghiệm thu.",
              dict(demand_m=(265, 265), on_time_m=(22, 0), required_m=(63, 85), packed_m=(66, 90),
                   issued_m=(12, 12), available_m=(168, 168), installed_m=(12, 12))),
        _pair(trace(6, review) if trace else review, 6, _permit, "Từ chỉ tiêu trên đơn đến việc PM cần xem xét",
              "KT-01 đổi R03 sang R04. Diện tích sảnh P301 giảm 60 m², phần còn lại 4.200 m².",
              [_step("permit_dossier_review", "vn-permit-specialist", "DON-01", "So đơn, bảng chỉ tiêu và KT-01 khối A."),
               _step("design_room_reconcile", "vn-architect", "P301", "Đối chiếu diện tích sảnh và phiếu thay đổi."),
               _step("rfi_revision_review", "vn-project-coordinator", "RFI-17", "Giữ phản hồi PH-02 đúng bản R02."),
               _step("project_forecast_review", "vn-project-manager", "MS-A", "Rà chênh diện tích theo đúng lần phát hành.")],
              "Chủ trì kiến trúc, pháp chế và PM",
              "R04 khớp 4.820 m². R03 và R04 vẫn chờ phản hồi. Dự báo chi phí không đổi.",
              dict(revision=(3, 4), application_m2=(4820, 4820), drawing_m2=(4880, 4820), difference_m2=(60, 0),
                   open_revisions=(1, 2), forecast_vnd=(10500000000, 10500000000))),
    ]
