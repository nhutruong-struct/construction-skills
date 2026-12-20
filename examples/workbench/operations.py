"""Synthetic dossier and maintenance records, no real procedural or technical thresholds."""
from examples.workbench import management


def _record(ref, revision="R02", date="2026-07-24", locator="Dòng 1", **fields):
    return dict(project="DEMO-CS", ref=ref, revision=revision, date=date, locator=locator, **fields)


def permit_case():
    linked = management.rfi_case(permit=True)
    scope = dict(procedure_id="DEMO-P01", locality="Khu giả định A")
    procedure = _record("TT-01", **scope, source="Nguồn giả định do người kiểm cung cấp", verified=True,
                        verified_by="PC-demo", checked_on="2026-07-24", valid_from="2026-07-01",
                        valid_until="2026-07-31", requires_authorization=True)
    authority = _record("UQ-01", **scope, procedure_revision="R02", representative="ND-demo",
                        valid_from="2026-07-01", valid_until="2026-07-31", confirmed=True)
    key = dict(scope, block="A", indicator="GFA")
    metric = dict(key, unit="m2", method="Tổng diện tích sàn mẫu")
    requirement = _record("DM-01", **metric, procedure_revision="R02", owner="Chủ trì kiến trúc",
                          application_ref="DON-01", application_revision="R02", indicator_table_ref="CT-01",
                          indicator_table_revision="R03", drawing_ref="KT-01", drawing_revision="R03",
                          supplement_required=True)
    codes = dict(key, issue_id="RFI-17", issue_revision="R03", discipline="KT", transmittal="PC-03",
                 receipt_id="BN-03", sheet="KT-01")
    request = _record("YC-03", **codes, revision="R03", milestone="MS-A", owner="Chủ trì kiến trúc",
                      change="Đổi diện tích trong tờ KT-01.", due="2026-07-30")
    payload = _record("HS-01", **scope, profile="permit-v1", as_of="2026-07-24T17:00:00+07:00",
                      procedure=procedure, authorization=authority, requirements=[requirement],
                      application=[_record("DON-01", **metric, value=4820, locator="Trang 2")],
                      indicator_table=[_record("CT-01", **metric, revision="R03", value=4820, locator="Ô D8")],
                      drawing=[_record("KT-01", **metric, revision="R03", value=4880, locator="Tờ 3")],
                      requests=[request], receipts=[_record("BN-03", **codes, revision="R03", confirmed=True,
                                                           resubmission=False)],
                      rfi_id=linked["args"]["source_id"])
    return dict(args=dict(source_id="demo-permit"), assets={"demo-permit": payload, **linked["assets"]},
                expect=dict(indicators=1, discrepancies=1, open_items=1, overdue=0, procedure_evidence=True))


def fm_case(linked=False):
    assets, requirements, orders, proof = [], [], [], []
    for i in range(1, 13):
        identity = dict(asset_id=f"AS-{i:03}", serial=f"SN-{i:03}", space_name=f"P{i:03}", system_name="VENT")
        required = dict(procedure="QT-01", procedure_revision="R01", requirement_id="EIR-04" if i == 1 else "EIR-05")
        assets.append(_record(f"TS-{i:03}", **identity, verified=True, installed_on="2026-01-01",
                              warranty_until="2027-01-01", manual="HD-01", manual_revision="R01"))
        requirements.append(_record(f"DM-{i:03}", **required, asset_id=identity["asset_id"], target_revision="R02",
                                    required_fields=["serial", "space_name", "system_name", "manual"],
                                    approved=True))
        key = dict(identity, unit="day", work_id=f"WO-{i:02}")
        completed = i <= 10
        orders.append(_record(key["work_id"], **key, **required, asset_revision="R02", owner="Tổ bảo trì",
                              date="2026-07-01", due_on=f"2026-07-{i + 9:02}",
                              status="completed" if completed else "open"))
        if completed:
            proof.append(_record(f"BB-{i:02}", **key, work_revision="R02", checked_by="Trưởng ca",
                                 confirmed=True, done_on=f"2026-07-{i + (9 if i <= 9 else 10):02}"))
    doc = _record("SC-07", profile="workorders-v1", as_of="2026-07-24T17:00:00+07:00",
                  period_start="2026-07-01", period_end="2026-07-31", assets=assets, requirements=requirements,
                  orders=orders, evidence=proof, readings=[])
    bundle = {"demo-workorders": doc}
    if linked:
        from examples.workbench import packages
        trace = packages.cases()["bim_requirements_trace"]
        bundle.update(trace["assets"])
        doc["bim_requirements"] = trace["args"]
        for row in requirements:
            row.update(scope="PILOT-B", milestone="M2", requirements_revision="E02",
                       criterion="Có dòng đối chiếu riêng cho " + row["requirement_id"])
    return dict(args=dict(source_id="demo-workorders"), assets=bundle,
                expect=dict(due=12, on_time=9, on_time_pct=75, late=1, open_overdue=2, held_orders=0,
                            affected_assets=0, shift_handover=2))


def cases():
    # This RFI register has extra area declarations and must not replace the
    # management exercise's immutable, differently scoped source.
    permit = permit_case()
    doc = permit["assets"][permit["args"]["source_id"]]
    permit["assets"]["permit-rfi"] = permit["assets"].pop(doc["rfi_id"])
    doc["rfi_id"] = "permit-rfi"
    return {"permit_dossier_review": permit, "fm_workorder_review": fm_case()}
