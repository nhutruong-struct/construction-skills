"""Self-contained, fictional site packets for the first four field roles."""

from hashlib import sha256

from servers.storage import encode


def _base(scope="T04-B", shift="S1"):
    return dict(scope=scope, areas=[scope], as_of="2026-07-24", work_day="2026-07-24", shift=shift)


def _line(row_id, source, revision="R01"):
    return dict(row_id=row_id, source=source, revision=revision)


def _packet(key, doc, source_codes, expect):
    assets, sources = {}, []
    for source, revision in source_codes:
        asset_id = f"{key}-{source.lower()}"
        assets[asset_id] = dict(sample="Bản trích giả định", document=source, revision=revision)
        sources.append(dict(source=source, revision=revision, asset_id=asset_id,
                            digest=sha256(encode(assets[asset_id])).hexdigest()))
    assets[key] = dict(**doc, sources=sources)
    return dict(args=dict(source_id=key), assets=assets, expect=expect)


def _production(role):
    engineer = role == "vn-site-engineer"
    work = dict(**_line("WK-B4", "CREW"), task_id="WALL-T04", wbs=None, TaskUID=None, area="T04-B", crew_id="TO-A",
                scope_ids=["B4-WALL-01"], unit="m2", planned=80 if engineer else None,
                reported=65 if engineer else 32, rework=0 if engineer else 4, includes_rework=not engineer,
                recipient="Kỹ sư thi công")
    mapping = dict(**_line("MAP-B4", "PLAN", "P02"), task_id=work["task_id"], wbs="2.1.04", TaskUID="123",
                   area=work["area"], unit="m2", effective_on="2026-07-23")
    verified = dict(**_line("QA-11", "QA"), work_row_id=work["row_id"], qa_row_id="POS-1", record_id="BB-11",
                    task_id=work["task_id"], area=work["area"], unit="m2", scope_ids=["B4-WALL-01"],
                    documented=50, accepted=45, conclusion="partial", checked_on="2026-07-24")
    labor = [dict(**_line(f"H-{idx}", "CLOCK"), person_id=f"P{idx}", crew_id="TO-A", area="T04-B",
                  start="2026-07-24T07:00:00+07:00", end="2026-07-24T11:00:00+07:00") for idx in (1, 2)]
    blocker = dict(**_line("B4-BLOCK", "CREW"), task_id=work["task_id"], area=work["area"], location="Trục B4",
                   issue="Mặt bằng trục B4 chờ bàn giao cho ca sau.", recipient="Chỉ huy trưởng", due="2026-07-25", status="open")
    doc = dict(profile="site-output-v1", **_base(), role_id=role, construction_contact="Chỉ huy trưởng",
               qa_contact="Kỹ sư QA/QC", shift_start="2026-07-24T07:00:00+07:00", shift_end="2026-07-24T16:00:00+07:00",
               task_map=[mapping] if engineer else [], work=[work], inspections=[verified] if engineer else [],
               labor=labor, blockers=[blocker] if engineer else [])
    expect = (dict(planned_total=80, reported_total=65, documented_total=50, accepted_total=45,
                   not_done_total=15, awaiting_check_total=15, blockers=1) if engineer else
              dict(reported_total=32, rework_total=4, new_quantity_total=28))
    expect.update(work_rows=1, held_rows=0, known_person_hours=8, unit="m2")
    key = "demo-site-output" if engineer else "demo-crew-output"
    return _packet(key, doc, [("CREW", "R01"), ("PLAN", "P02"), ("QA", "R01"), ("CLOCK", "R01")], expect)


def _tools():
    tools = [dict(**_line(f"TOOLS-{idx}", "INV"), tool_id=f"MC-{idx}", item_code="MAY-KHOAN", lot_id=None,
                  area="T04-B", crew_id="TO-A") for idx in range(1, 7)]

    def movement(idx, event, origin, target, hour, line_id="01", transfer_id=None):
        return dict(**_line(f"{event}-{idx}", "TICKETS"), tool_id=f"MC-{idx}", item_code="MAY-KHOAN", lot_id=None,
                    area="T04-B", ticket_id=f"{event}-{idx}", event=event, from_location=origin,
                    to_location=target, receiver="Thủ kho" if target == "KHO" else "Tổ trưởng trực ca",
                    quantity=1, unit="ea", occurred_at=f"2026-07-24T{hour}:00+07:00", line_id=line_id, transfer_id=transfer_id)

    movements = [movement(idx, "received", "KHO", "TO-A", "07:10") for idx in range(1, 7)]
    movements.extend(movement(idx, "returned", "TO-A", "KHO", "15:35") for idx in range(1, 5))
    movements.extend([movement(5, "transferred", "TO-A", "TO-B", "15:42", transfer_id="LC-7"),
                      movement(5, "transfer_received", "TO-A", "TO-B", "15:45", transfer_id="LC-7")])
    return _packet("demo-crew-tools", dict(profile="site-transfer-tools-v1", **_base(), role_id="vn-foreman",
                                           warehouse_contact="Thủ kho công trường", tools=tools, movements=movements),
                   [("INV", "R01"), ("TICKETS", "R01")], dict(tools=6, received=6, returned=4, transferred=1, unaccounted=1))


def _qa():
    cases, evidence = [], []
    for idx in (1, 2, 3):
        key = f"T0{idx}"
        item = dict(**_line(f"QA-T0{idx}-2", "REGISTER"), case_revision="Q02", inspection_id=key,
                    round=2, area="T04-B", itp_item="ITP-WALL-05", itp_revision="I02", drawing_id="BV-04",
                    drawing_revision="D03", material_lot=f"LOT-{idx}", ncr_id="NCR-08" if idx == 3 else None,
                    ncr_status="open" if idx == 3 else "none", hold_status="not_required",
                    due="2026-07-23" if idx == 3 else "2026-07-25", qa_reviewer="Kỹ sư QA/QC",
                    supervisor="Tư vấn giám sát", official_result="accepted" if idx < 3 else "not_recorded")
        cases.append(item)

        def proof(kind, source, doc_id, revision="R01", reviewer=None, outcome="recorded"):
            return dict(**_line(f"{key}-{kind}", source, revision), case_revision="Q02", round=2, area=item["area"],
                        inspection_id=key, itp_item=item["itp_item"], kind=kind, ncr_id=None,
                        material_lot=item["material_lot"] if kind == "material" else None, measurement=None,
                        document_id=doc_id, locator=f"{key}/{kind}", reviewer=reviewer,
                        reviewed_at="2026-07-24T11:20:00+07:00", result=outcome)

        evidence.extend([proof("drawing", "DRAWING", "BV-04", "D03"), proof("itp", "ITP", "ITP-04", "I02"),
                         proof("qa_confirm", "RECORD", "QA-CONF", reviewer="Kỹ sư QA/QC", outcome="pass"),
                         proof("supervisor_confirm", "RECORD", "GS-CONF", reviewer="Tư vấn giám sát", outcome="pass")])
        if idx != 2:
            evidence.append(proof("material", "MATERIAL", f"V-{idx}"))
        if idx < 3:
            evidence.append(proof("record", "RECORD", f"BB-{10 + idx}", outcome="accepted"))
        else:
            evidence.append(proof("photo", "PHOTO", "IMG-08"))
    cases.append(dict(cases[0], row_id="QA-T01-1", case_revision="Q01", round=1, official_result="not_recorded"))
    doc = dict(profile="site-evidence-qa-v1", **_base(), role_id="vn-site-qa-qc", qa_contact="Trưởng QA/QC",
               cases=cases, evidence=evidence)
    sources = [("REGISTER", "R01"), ("DRAWING", "D03"), ("ITP", "I02"), ("RECORD", "R01"), ("PHOTO", "R01"), ("MATERIAL", "R01")]
    return _packet("demo-site-qa", doc, sources, dict(cases=3, reviewed_cases=1, pending=2, historical_rounds=1, overdue=1))


def _hse():
    cases, evidence = [], []
    for idx in (1, 2, 3):
        key = f"H0{idx}"
        status = {1: "closed", 2: "corrected", 3: "open"}[idx]
        item = dict(**_line(f"HSE-{idx}", "HSE"), case_revision="H01", observation_id=key, round=1,
                    area="T04-B", crew_id="TO-A", owner="Tổ trưởng ca chiều" if idx < 3 else None,
                    reviewer="Cán bộ HSE", status=status, due="2026-07-23" if idx == 2 else "2026-07-25")
        cases.append(item)
        for kind, clock in (("before_photo", "08:30"), ("after_photo", "12:10"),
                            ("reinspection", "14:00"), ("closure", "14:15")):
            if idx == 3 or (idx == 2 and kind not in {"before_photo", "after_photo"}):
                continue
            signed = kind in {"reinspection", "closure"}
            evidence.append(dict(**_line(f"{key}-{kind}", "HSE" if signed else "PHOTO"),
                                 case_revision="H01", round=1, area=item["area"], observation_id=key, kind=kind,
                                 document_id=f"HSE-{kind}", locator=key, reviewer="Cán bộ HSE" if signed else None,
                                 reviewed_at=f"2026-07-24T{clock}:00+07:00", result="pass" if signed else "recorded"))
    doc = dict(profile="site-evidence-hse-v1", **_base(shift="S2"), role_id="vn-hse-engineer", hse_contact="Phụ trách HSE",
               emergency_active=False, emergency_contact="Đầu mối khẩn cấp dự án", cases=cases, evidence=evidence)
    return _packet("demo-site-hse", doc, [("HSE", "R01"), ("PHOTO", "R01")],
                   dict(cases=3, closed=1, pending=2, unassigned=1, overdue=1, emergency_blocked=False))


def cases():
    return {"site_output_reconcile": _production("vn-site-engineer"),
            "site_transfer_reconcile": _tools(), "site_evidence_review": _qa()}


def role_cases():
    return {
        "vn-foreman": dict(tool="site_output_reconcile", **_production("vn-foreman")),
        "vn-site-engineer": dict(tool="site_output_reconcile", **_production("vn-site-engineer")),
        "vn-site-qa-qc": dict(tool="site_evidence_review", **_qa()),
        "vn-hse-engineer": dict(tool="site_evidence_review", **_hse()),
    }
