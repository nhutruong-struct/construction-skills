"""Run procurement, store, QS, contract and PM reviews from independent evidence."""
import argparse
from copy import deepcopy
from datetime import date
import json
from pathlib import Path

from examples.workbench import payment_evidence, practice, proof, supply_dates, trial
from examples.workbench.replay import invoke, one, publish, run_role, table
from servers.storage import check


def supply_plan(item, delivered):
    # A confirmed release note links a BOQ subset to PO-01. PO-03 is a different order.
    scope = dict(ref="PH-XL03-01", package="XL-03", area="T08", revision="PL-02", boq_code="PIPE-A",
                 item_code="DN100", spec="Ống thép DN100 SCH40", unit="m")
    check(all(item[k] == scope[k] for k in scope if k != "ref"), "SUPPLY_SCOPE")
    case = practice.case("R13", "revised")
    tickets = table(case, "deliveries")
    lot = one(tickets, id="D2", po="PO-01", line="L01")
    lot.update(date=delivered)
    demands = [r for r in table(case, "demands") if r["po"] == "PO-01"]
    for request in demands:
        check((request["item_code"], request["spec"], request["unit"]) ==
              (item["boq_code"], item["item_code"], item["unit"]), "SUPPLY_LINE")
    qty = sum(r["quantity"] for r in demands)
    check(qty <= item["quantity"], "SUPPLY_QUANTITY")
    data = run_role("R13", deliveries=tickets)
    allocations = data["data"]["allocations"]
    rows = []
    for k in ("B4", "B5", "C1"):
        r = one(allocations, front=k)
        check(r["covered"] == sum(a["quantity"] for a in r["used"]) and
              all(a["date"] <= r["need_date"] for a in r["used"]), "SUPPLY_DEADLINE")
        rows.append(dict(front=k, need_date=r["need_date"], order=r["po"], unit=r["unit"],
                         quantity=r["quantity"], covered=r["covered"], shortage=r["shortage"]))
    return dict(release=scope["ref"], planned=qty, outside_this_plan=item["quantity"]-qty,
                date=delivered, shortage=data["summary"]["shortage"], rows=rows)


def stock_and_invoice(returned=False, adjusted=False, *, mismatch=False):
    check(not adjusted or returned, "MISSING_RETURN")
    warehouse = supply_dates.invoice_deliveries()
    if returned:
        warehouse["returns"].append(dict(one(warehouse["receipts"], id="GR-02"), id="RET1", ref="RT-01",
                                     quantity=40, stage="warehouse", reason="Biên bản trả đợt hai", date="2026-07-17"))
    actual = run_role("R11", **warehouse)["data"]["receipts"]
    bill = payment_evidence.returned(adjusted=adjusted) if returned else payment_evidence.materials()
    if mismatch:
        bill["receipts"][0]["store"] = "OTHER"
    # The accountant receives original movements and checks the return separately.
    for intake in actual:
        t = one(bill["receipts"], receipt_id=intake["receipt"], receipt_line=intake["receipt_line"])
        fields = {"po":"order_id", "line":"line_id", "item_code":"item", "unit":"unit", "warehouse":"store",
                  "spec":"spec", "date":"received_on", "delivery_id":"delivery_id", "quantity":"quantity"}
        check(all(intake[k] == t[name] for k, name in fields.items()), "STORE_INVOICE_LINK")
        if intake["returned"]:
            note = one(bill["returns"], receipt_id=intake["receipt"])
            check((note["returned_on"], note["return_id"], note["quantity"]) ==
                  ("2026-07-17", warehouse["returns"][0]["ref"], intake["returned"]), "STORE_RETURN")
    result = run_role("R16", **bill)
    selected = one(result["data"]["lines"], order_id="PO-03", line_id="L01")
    check(sum(r["net"] for r in actual) == selected["net_received"], "INVOICE_NET")
    for r in actual:
        received = one(result["data"]["receipts"], receipt_id=r["receipt"])
        check(r["returned"] == received["returned"] and r["net"] == received["net_received"], "INVOICE_DETAIL")
    repeated = deepcopy(bill)
    repeated["invoices"].append(dict(repeated["invoices"][0], id="COPY"))
    repeat = run_role("R16", **repeated)
    check(repeat["data"]["lines"] == result["data"]["lines"], "DUPLICATE_INVOICE")
    return dict(stage="credit" if adjusted else "returned" if returned else "received",
                **{k:selected[k] for k in ("received","returned","net_received","invoiced","balance",
                                           "invoice_vnd","paid_vnd")})


def application(amended=False, certified_m2=5):
    case = deepcopy(trial.cases()["contract_period_review"])
    src = case["assets"][case["args"]["source_id"]]
    qs = src["qs"]
    # The certified B5 area is a separate item with its own rate. No m² to m³ conversion.
    src["current"]["other_work_vnd"] = 467_500_000 + certified_m2 * 100_000
    if amended:
        original = one(qs["records"], ref="BB-14")
        check(original["quantity"] == 6 and original["revision"] == "R02", "PAYMENT_PRIOR_RECORD")
        original.update(ref="BB-14B", revision="R03", quantity=5)
        # QS and the contract register are separately reissued for this exercise.
        qs["current"].update(cumulative=55)
        src["current"].update(certified_vnd=2_398_000_000)
    reviewed = proof.invoke("contract_period_review", case)
    amount = sum(r["quantity"] for r in qs["records"] if r["accepted"]) * src["rate"]["unit_price_vnd"]
    proposal = amount + src["current"]["other_work_vnd"] - sum(src["deductions"][k]
                   for k in ("recovery_vnd", "retention_vnd"))
    check(reviewed["summary"]["proposal_vnd"] == proposal and reviewed["summary"]["qs_vnd"] == amount,
          "PAYMENT_REVIEW")
    return dict(record=qs["records"][1]["ref"], **reviewed["summary"])


def forecast(change):
    case = practice.case("R20", "revised")
    values = {key:table(case, key) for key in ("forecasts", "events", "payments", "comparisons")}
    check((change["package"], change["wbs"], change["cost_code"], change["zone"], change["unit"]) ==
          ("GOI-A", "1.1", "KC", "B4", "m3"), "FORECAST_SCOPE")
    amount = change["quantity_delta"] * change["unit_rate_vnd"]
    check(amount == change["delta_vnd"] == 4_000_000, "FORECAST_UNIT")
    # Independent PM snapshot, covering B4 only. Other cost groups and bank records are untouched.
    for key in ("forecasts","events","payments"):
        for row in values[key]:
            if row["package"] == "GOI-A":
                row["zone"] = "B4"
    one(values["forecasts"], id="GOI-A-K6")["remaining"] = 4_204_000_000
    record = one(values["events"], id="PS-02")
    values["events"].append(dict(record, id="QS-B4", amount=amount, record="PM-ADD-02",
                                 record_line="02", approved_on="2026-07-29"))
    report = run_role("R20", **values)
    result = one(report["rows"], subject="GOI-A")
    check(result["outcome"] == "pass" and result["net_change_vnd"] == 200_000_000 + amount
          and result["paid_between_vnd"] == 50_000_000, "FORECAST_REVIEW")
    return dict(group=change["group_code"], record=change["record"], rate_record=change["rate_record"],
                forecast_only_vnd=amount, net_change_vnd=result["net_change_vnd"], paid_vnd=result["paid_between_vnd"])


def run(output=None):
    from examples.workbench.shift_chain import allocations
    tender = run_role("R12")
    item = one(tender["data"]["procurement"], boq_code="PIPE-A")
    price = item["unit_price_vnd"]
    primary = one(tender["rows"], subject="PIPE-A")
    check(primary["from_base_vnd"] == (item["quantity"]-240)*price == 11_400_000 and
          primary["last_step_vnd"] == (item["quantity"]-265)*price == 1_900_000, "SUPPLY_RATE")
    on_time = supply_plan(item, "2026-07-18")
    delayed = supply_plan(item, "2026-07-21")
    check((on_time["shortage"],delayed["shortage"]) == (40,70)
          and on_time["rows"][::2] == delayed["rows"][::2], "SUPPLY_UNCHANGED")
    missing = run_role("R11", "invalid")["data"]["batches"]
    recovered = run_role("R11")["data"]["batches"]
    batch = one(missing, batch="D1", po="PO-02")
    fixed = one(recovered, batch="D1", po="PO-02")
    check(batch["gate_qty"]-batch["received"] == batch["missing"] == fixed["compensated"] == 4
          and fixed["missing"] == 0 and fixed["available"] == 70, "STORE_SHORT")
    payments = [stock_and_invoice(),stock_and_invoice(True),stock_and_invoice(True,True)]
    check([r["invoice_vnd"] for r in payments] == [price*q for q in (90,90,60)]
          and {r["paid_vnd"] for r in payments} == {20_000_000}, "SUPPLY_PAYMENT")
    design = run_role("R14")
    event = one(design["data"]["forecast_changes"], group_code="ADD-02")
    pm = forecast(event)
    # The instruction and the project schedule share a work ID but use distinct revisions.
    record = one(run_role("R15")["data"]["timeline"], event_id="EV-01")
    check((date.fromisoformat(record["responded_on"])-date.fromisoformat(record["received_on"])).days
          == record["elapsed_days"] == 3, "EVENT_CALENDAR")
    earlier = one(run_role("R15","invalid")["data"]["timeline"], event_id="EV-01")
    check(earlier["elapsed_days"] is None, "EVENT_UNDATED")
    plan = practice.case("R18","revised")
    source = one(table(plan, "tasks"), BOQ=record["work_id"], export=record["schedule_revision"])
    current = one(table(plan, "tasks"), BOQ=source["BOQ"], period="W31")
    progress = invoke(plan)["summary"]
    check(source["TaskUID"] == current["TaskUID"] and progress["accepted"] == 630
          and progress["actual"] == 695, "SCHEDULE_EVENT")
    site = practice.case("R02","revised")
    accepted = run_role("R17", **allocations(invoke(site), site))
    line = one(accepted["data"]["fronts"], id="WK-B5-3", zone="B5", unit="m2")
    check(line["accepted"] == 5 and line["status"] == "checked", "SITE_TO_APPLICATION")
    applications = [application(b, line["accepted"]) for b in (False,True)]
    check([x["proposal_vnd"] for x in applications] == [415_000_000,413_000_000]
          and all(x["received_vnd"] == 200_000_000 for x in applications), "APPLICATION_AMOUNT")
    report = dict(synthetic=True, issued=False, tender=item, stock_before=batch, stock_after=fixed, timely=on_time,
                  delayed=delayed, payments=payments, applications=applications, forecast=pm,
                  events=[earlier,record], site=dict(source=line["id"], accepted_m2=line["accepted"]),
                  schedule=dict(boq=source["BOQ"], uid=current["TaskUID"], source_issue=source["export"],
                                as_of_issue=current["export"], actual_m2=progress["actual"],
                                accepted_m2=progress["accepted"], pending_m2=progress["pending"]))
    if output is not None:
        publish(output, report, dict(
            dates=("Nhu cầu từng mũi", "PO-01, trước khi làm tròn. C1 là đơn độc lập.",
                   [dict(arrival=g["date"], **row) for g in (on_time,delayed) for row in g["rows"]]),
            store=("Giao và nhập", "PO-02, đơn vị bao. Tách số đến cổng, số nhập và số khả dụng.", [batch,fixed]),
            invoices=("Hóa đơn", "PO-03, đơn vị m và đồng. Giữ nguyên chứng từ chi PAY-01.",payments),
            events=("Thông báo", "EV-01, so ngày nhận với phản hồi theo lịch mẫu.",[earlier,record]),
            application=("Đề nghị", "Hợp đồng HD-15, đơn vị đồng. Biên bản BB-14B thay BB-14.",applications),
            forecast=("Dự báo", "Dự báo gói GOI-A, đơn vị đồng. Tách khoản đã chi.",[pm])))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    report = run(parser.parse_args().output)
    print(json.dumps(dict(shortage_m=[report[t]["shortage"] for t in ("timely","delayed")],
                          forecast=report["forecast"], applications=report["applications"]),ensure_ascii=False))
