"""Fictional coordination, shift, and forecast examples with reusable cross-team handoffs."""
from examples.workbench import commercial, shifts, trade_shift


def _record(ref, scope, **attrs):
    return commercial._record(ref, scope, **attrs)


def _header(ref, **attrs):
    return _record(ref, {}, profile="management-v1", as_of="2026-07-24T17:00:00+07:00", **attrs)


def _case(key, doc, expected, **assets):
    return dict(args={"source_id": key}, assets={key: doc, **assets}, expect=expected)


def _stamp(hour):
    return f"2026-07-24T{hour:02d}:00:00+07:00"


def _site(area="T05-B"):
    scope = dict(work_day="2026-07-24", shift="S1")
    slots, logs, handovers = [], [], []
    for i, (place, left, right) in enumerate(((area, 7, 10), (area, 9, 11), ("T05-C", 7, 11)), 1):
        task = dict(**scope, area=place, crew_id=f"TO-{i}", task_id=f"CV-{i}", slot_id=f"CA-{i}",
                    unit="m2", drawing_id="KT-05", drawing_revision="R03")
        slots.append(_record(f"KH-{i}", task, start=_stamp(left), end=_stamp(right), machine_id=None,
                             owner=f"Đội trưởng {i}"))
        handovers.append(_record(f"BG-{i}", task, confirmed=i != 1, receiver=None if i == 1 else f"Tổ {i}"))
        logs.append(_record(f"NK-{i}", task, reported=12 + i, accepted=10, record_id=f"BB-{i}"))
    doc = _header("GB-05", **scope, start=_stamp(7), end=_stamp(12), emergency_active=False,
                  emergency_contact="Đầu mối khẩn cấp dự án", slots=slots, handovers=handovers, logs=logs, links=[])
    return _case("demo-management-site", doc, dict(conflicts=1, missing_handovers=1, independent=1))


def _machine():
    # Same operator format as the overnight example, aligned to this day's area and hours.
    case = trade_shift.cases()["equipment_shift_review"]
    machine = case["assets"].pop(case["args"]["source_id"])
    case["args"]["source_id"] = "demo-management-machine"
    case["assets"]["demo-management-machine"] = machine
    machine.update(area="T04-B", areas=["T04-B"], shift="S1", as_of="2026-07-24", start_at=_stamp(7), end_at=_stamp(15))
    for interval, (start, end) in zip(machine["intervals"], ((7, 12), (12, 14), (14, 15)), strict=True):
        interval.update(area="T04-B", start_at=_stamp(start), end_at=_stamp(end))
    machine["output"][0].update(area="T04-B", occurred_at=_stamp(12))
    return case


def linked_shift():
    case = _site("T04-B")
    doc = case["assets"][case["args"]["source_id"]]
    sources = (("tools", shifts.cases()["site_transfer_reconcile"]),
               ("production", shifts.role_cases()["vn-foreman"]),
               ("production", shifts.role_cases()["vn-site-engineer"]),
               ("hse", shifts.role_cases()["vn-hse-engineer"]),
               ("machine", _machine()))
    for kind, source in sources:
        key = source["args"]["source_id"]
        case["assets"].update(source["assets"])
        raw = case["assets"][key]
        doc["links"].append(_record(key, {"scope": raw["scope"]}, kind=kind, source_id=key, area=raw["areas"][0],
                                    work_day=raw["work_day"], shift=raw["shift"]))
    case["expect"].update(linked_sources=5, held_areas=1)
    return case


def rfi_case(permit=False):
    identity = dict(issue_id="RFI-17", discipline="KT")
    older = dict(**identity, issue_revision="R02", transmittal="PC-02")
    latest = dict(**identity, issue_revision="R03", transmittal="PC-03")
    change = (dict(change="Đổi diện tích trong tờ KT-01.", indicator="GFA", baseline=4820, value=4880,
                   unit="m2", basis_ref="DON-01") if permit else dict(change="Đổi cao độ sàn tại trục B4."))
    common = dict(owner="Chủ trì kiến trúc", milestone="MS-A", kind="rfi")
    doc = _header("SO-RFI",
                  issues=[_record("KT-01-A", older, date="2026-07-16", **common, change="Rà cao độ bản gốc."),
                          _record("KT-01", latest, revision="R03", **common, **change)],
                  transfers=[_record("PC-02", older, date="2026-07-17", received_on="2026-07-17",
                                     calendar_days=5, basis="Quy tắc giả định 1"),
                             _record("PC-03", latest, received_on="2026-07-24", calendar_days=None, basis=None)],
                  responses=[_record("PH-02", older, date="2026-07-19", responder="Chủ trì kiến trúc",
                                     answer="Giữ cao độ theo hồ sơ R02.", confirmed=True)],
                  minutes=[_record("HOP-03", latest, text="Đề nghị rà phạm vi mới.", confirmed=False)])
    return _case("demo-management-rfi", doc, dict(revisions=2, answered=1, open_items=1, confirmed_decisions=0))


def forecast_case(permit=False):
    scope = dict(package="GOI-A", wbs="1.04", cost_code="VT-04", period="K5")
    dated = dict(**scope, cutoff="2026-07-24")
    costs = dict(**dated, currency="VND", tax_basis="before_tax")
    suite = commercial.cases()
    contract, advance = suite["contract_period_review"], suite["site_advance_review"]
    assets = {**contract["assets"], **advance["assets"]}
    doc = _header("PM-A", **scope,
                  contract_id=contract["args"]["source_id"], advance_id=advance["args"]["source_id"],
                  budget=_record("NS-A", costs, amount_vnd=10000000000, approved=True),
                  actuals=[_record("CP-1", costs, cost_id="DT-1", kind="booked", amount_vnd=5479000000, confirmed=True),
                           _record("CP-2", costs, cost_id="HD-15", kind="contract_change", contract="HD-15",
                                   source_ref="DH-05", confirmed=True),
                           _record("CP-3", costs, cost_id="TU-08", kind="advance_expense", source_ref="SO-08", confirmed=True)],
                  remaining=[_record("CL-1", costs, cost_id="PO-01", amount_vnd=500000000),
                             _record("CL-2", costs, cost_id="CL-02", amount_vnd=4000000000)],
                  commitments=[_record("CK-1", costs, cost_id="PO-01", amount_vnd=500000000, confirmed=True, included=True)],
                  changes=[_record("PS-1", costs, cost_id="PS-01", amount_vnd=300000000, approved=False)],
                  milestones=[_record("TIEN-DO", dated, milestone="MS-A", planned="2026-07-30", forecast="2026-08-01")],
                  decisions=[_record("VV-1", dated, milestone="MS-A", task="Rà nguồn lực trước bàn giao.",
                                     owner="Chỉ huy trưởng", due="2026-07-27")])
    if permit:
        case = rfi_case(permit=True)
        doc["rfi_id"] = case["args"]["source_id"]
        assets.update(case["assets"])
    return _case("demo-management-pm", doc, dict(forecast_vnd=10500000000, variance_vnd=500000000,
                                                scenario_vnd=10800000000), **assets)


def cases():
    return {"site_shift_review": _site(), "rfi_revision_review": rfi_case(), "project_forecast_review": forecast_case()}
