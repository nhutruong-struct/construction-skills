"""Independent example packets for the seven 0.20 specialist field roles."""

from hashlib import sha256

from servers.storage import encode


def _line(key, source, revision="R01"):
    return dict(row_id=key, source=source, revision=revision)


def _base(*areas, scope="BLOCK-B", shift="S1", as_of="2026-07-24"):
    return dict(scope=scope, areas=list(areas), as_of=as_of, work_day="2026-07-24", shift=shift)


def _sample(key, doc, expect, origins):
    assets, sources = {}, []
    for source, revision in origins:
        asset_id = f"{key}-{source.lower()}"
        contents = dict(simulated=True, ref=source, revision=revision)
        assets[asset_id] = contents
        sources.append(dict(source=source, revision=revision, asset_id=asset_id, digest=sha256(encode(contents)).hexdigest()))
    assets[key] = dict(**doc, sources=sources)
    return dict(args=dict(source_id=key), assets=assets, expect=expect)


def _equipment():
    base = _base("B4", shift="DEM", as_of="2026-07-25")
    machine = dict(machine_id="MX03", area="B4")
    times = ["2026-07-24T20:00:00+07:00", "2026-07-25T01:00:00+07:00",
             "2026-07-25T03:00:00+07:00", "2026-07-25T04:00:00+07:00"]
    doc = dict(profile="equipment-shift-v1", **base, role_id="vn-equipment-operator", **machine,
               start_at=times[0], end_at=times[-1], machine_source=_line("M-03", "SHIFT"), meter_start=120,
               meter_end=125, meter_unit="h", safety_alert=False, mechanic_contact="Điều phối cơ giới", safety_contact="Phụ trách HSE",
               intervals=[dict(**_line(f"I-{i}", "SHIFT"), **machine, kind=kind, start_at=times[i], end_at=times[i+1])
                          for i, kind in enumerate(("work", "wait", "maintenance"))],
               output=[dict(**_line("CV-18", "TICKET"), **machine, ticket_id="CV-18", line_id="01", occurred_at=times[1],
                            quantity=18, unit="trip", confirmed_by="Người giao nhận chuyến")])
    return _sample("demo-equipment-shift", doc, dict(shift_hours=8, work_hours=5, wait_hours=2, maintenance_hours=1,
                                                    time_complete=True, meter_delta=5, trips=18, volume_m3=None),
                   [("SHIFT", "R01"), ("TICKET", "R01")])


def transfer_ticket(item, tx, origin, destination, quantity, *, holder=None, kind="transfer"):
    return [dict(**_line(f"{tx}-{side}", "TRANSFER"), **item, holder_id=holder, transfer_id=tx, line_id="01",
                 ticket_id=f"{tx}-{side}", kind=kind, side=side, from_area=origin, to_area=destination,
                 quantity=quantity, date="2026-07-24", confirmed_by="Đầu mối giao" if side == "out" else "Đầu mối nhận")
            for side in ("out", "in")]


def _formwork():
    panels = dict(item_code="TAM-F2", spec="Tấm cốp pha F2", lot_id="F2-L01", unit="panel")
    bracket = dict(item_code="CHOT-F2", spec="Chốt bộ F2", lot_id="F2-L02", unit="ea")
    move = transfer_ticket(panels, "LC-7", "A", "C", 10, holder="F2")
    move.append(dict(move[1], row_id="LC-7-in-copy"))
    doc = dict(profile="site-transfer-formwork-v1", **_base("A", "C"), project="DEMO-CS", role_id="vn-formwork-worker",
               warehouse_contact="Thủ kho công trường", foreman="Đội trưởng cốp pha", transfers=move, sets=[
                   dict(**_line("F2-PA", "SET"), **panels, area="A", set_id="F2", element_id="S-05", item_kind="panel",
                        received=40, in_use=24, on_site=4, transferred=10, returned=0, pending_check=2, reported_area_m2=36),
                   dict(**_line("F2-CH", "SET"), **bracket, area="A", set_id="F2", element_id="S-05", item_kind="accessory",
                        received=42, in_use=40, on_site=2, transferred=0, returned=0, pending_check=0, reported_area_m2=None),
               ])
    return _sample("demo-formwork-shift", doc, dict(set_rows=2, received_panels=40, in_use_panels=24, transferred_panels=10,
                                                   pending_check_panels=2, on_site_panels=4, matched_transfers=1,
                                                   duplicate_tickets=1, reported_area_m2=36), [("TRANSFER", "R01"), ("SET", "R01")])


def _masonry():
    wall = dict(area="B4", room="P302", wall_id="M12", face="HALL", activity="plaster", drawing_revision="D02")
    a = dict(**_line("MA-12", "WORK"), **wall, work_kind="new", gross_m2=24, rework_m2=None, deduction_rule="R-OPEN",
             openings_complete=True, material_ticket_id="VT-17")
    b = dict(a, row_id="MA-09", wall_id="M09", work_kind="repair", gross_m2=None, rework_m2=2,
             deduction_rule=None, openings_complete=False, material_ticket_id=None)
    doc = dict(profile="masonry-shift-output-v1", **_base("B4"), role_id="vn-mason", foreman="Đội trưởng xây trát",
               work=[a, b], openings=[dict(**_line("OP-12", "PLAN", "D02"), **wall, work_row_id="MA-12", opening_id="D1", area_m2=3)],
               rules=[dict(**_line("R-OPEN", "RULE"), rule_id="R-OPEN", method="all", minimum_m2=None, activity="plaster")],
               material_tickets=[dict(**_line("VT-17", "PAPER"), area="B4", room="P302", wall_id="M12", material_code="VUA-1",
                                      ticket_id="VT-17", confirmed_by="Người nhận tổ nề")])
    return _sample("demo-masonry-shift", doc, dict(work_rows=2, held_rows=0, known_new_m2=21, known_rework_m2=2),
                   [("WORK", "R01"), ("PLAN", "D02"), ("RULE", "R01"), ("PAPER", "R01")])


def _mep():
    route = dict(area="B4", level="T03", room="302", system="NUOC", route_id="N3", start_point="A", end_point="B", drawing_revision="D02")
    circuit = dict(route, system="DIEN", route_id="E3", start_point="X", end_point="Y")
    work = [dict(**_line("MEP-N3", "SITE"), **route, case_id="N3", drawing_id="MEP-302", quantity=12, unit="m",
                 material_codes=["ONG-01"], route_changed=False),
            dict(**_line("MEP-E3", "SITE"), **circuit, case_id="E3", drawing_id="MEP-302", quantity=4, unit="point",
                 material_codes=[], route_changed=False)]

    def proof(case, dims, kind, file, *, vendor="PROOF", revision="R01", result="recorded", time="14:00"):
        return dict(**_line(f"{case}-{kind}", vendor, revision), **dims, case_id=case, document_id=file, locator=f"{case}/{kind}",
                    reviewed_at=f"2026-07-24T{time}:00+07:00", reviewer="Người kiểm MEP", kind=kind,
                    material_code="ONG-01" if kind == "material" else None, conclusion=result)

    evidence = [proof("N3", route, "drawing", "MEP-302", vendor="DRAWING", revision="D02"), proof("N3", route, "photo", "PIC-N3"),
                proof("N3", route, "material", "VT-N3"), proof("N3", route, "test", "TEST-N3", result="pass"),
                proof("E3", circuit, "drawing", "MEP-302", vendor="DRAWING", revision="D02"), proof("E3", circuit, "photo", "PIC-E3"),
                proof("E3", dict(circuit, route_id="E2"), "test", "TEST-E2", result="pass")]
    doc = dict(profile="mep-installation-handover-v1", **_base("B4"), role_id="vn-mep-installer", mep_contact="Kỹ sư MEP",
               qa_contact="Kỹ sư QA/QC", cases=work, evidence=evidence)
    return _sample("demo-mep-shift", doc, dict(runs=2, installed_runs=2, tested_runs=1, accepted_runs=0, pending_runs=2),
                   [("SITE", "R01"), ("PROOF", "R01"), ("DRAWING", "D02")])


def _rebar():
    item = dict(item_code="THEP-R12", spec="Thép phi 12", lot_id="LO-T11", unit="bar")
    bundle = dict(area="B4", bundle_id="BO-11", element_id="D5", mark="R12", bbs_revision="B02")
    doc = dict(profile="site-transfer-rebar-v1", **_base("B4"), project="DEMO-CS", role_id="vn-rebar-worker",
               warehouse_contact="Thủ kho công trường", foreman="Đội trưởng thép", structure_contact="Kỹ sư kết cấu", transfers=[],
               bundles=[dict(**_line("BO-11", "BUNDLE"), **item, **bundle, opening=8, counted=7)],
               bbs=[dict(**_line("BBS-R12", "BBS", "B02"), area="B4", element_id="D5", mark="R12", bbs_revision="B02")],
               movements=[dict(**_line(f"R12-{kind}", "RECORD"), **item, **bundle, ticket_id=f"{kind}-R12", line_id="01",
                               event=kind, date="2026-07-24", quantity=qty, confirmed_by="Đội trưởng thép")
                          for kind, qty in [("received", 32), ("fabricated", 30), ("installed", 30), ("returned", 2)]])
    return _sample("demo-rebar-shift", doc, dict(book=8, count=7, difference=-1, fabricated=30, discrepancies=1),
                   [("BUNDLE", "R01"), ("RECORD", "R01"), ("BBS", "B02")])


def _weld():
    joins = [dict(area="B4", element_id="KC-1", weld_id=key, repair_no=repair) for key, repair in [("W21", 0), ("W22", 0), ("W18", 1)]]
    doc = dict(profile="weld-history-v1", **_base("B4"), role_id="vn-welder", welding_contact="Kỹ sư hàn", qa_contact="Kỹ sư QA/QC",
               welds=[dict(**_line(f"LOG-{item['weld_id']}", "WELD"), **item, map_revision="K02", welder_id="TH-01", wps_id="WPS-04",
                           material_lot="LH-01", performed_on="2026-07-24", reported_shift="S1") for item in joins],
               inspections=[dict(**_line("KT-5-01", "NDT"), **joins[0], report_id="KT-5", inspection_no=1, map_revision="K02",
                                 inspected_on="2026-07-24", kind="ndt", reviewer="Người kiểm tra hàn", result="pass")])
    return _sample("demo-weld-shift", doc, dict(new_welds=2, repairs=1, inspected=1, pending=2), [("WELD", "R01"), ("NDT", "R01")])


def _stock(*, handoff=False):
    if handoff:
        item = dict(item_code="DN100", spec="Ống thép DN100 SCH40", area="T08", unit="m", lot_id="LO-11")
        opening, counted, held, pending, reserved, status = 220, 220, 6, 4, 30, "partial"
    else:
        item = dict(item_code="XM-PCB40", spec="Xi măng PCB40 50 kg/bao", area="A", unit="bag", lot_id="LO-06")
        opening, counted, held, pending, reserved, status = 120, 138, 0, 0, 0, "cleared"
    lots = [dict(**_line("LOT-1", "CARD", "R02"), **item, locator="Dòng 1", opening=opening, counted=counted,
                 counted_on="2026-07-24", counted_by="Thủ kho", hold=held, pending_check=pending, reserved=reserved,
                 qa_status=status, qa_confirmed_by="Kỹ sư QA/QC", qa_confirmed_on="2026-07-24", reservations_confirmed=True)]
    moves = [dict(**_line(f"XM-{event}", "PAPER"), **item, ticket_id=f"PT-{event}", line_id="01", date="2026-07-24",
                  event=event, quantity=value, confirmed_by="Thủ kho") for event, value in [
                      ("receipt", 80), ("return_from_work", 5), ("issue", 65),
                  ]] if not handoff else []
    doc = dict(profile="site-stock-v1", **_base(item["area"]), project="DEMO-CS", role_id="vn-site-storekeeper",
               warehouse_contact="Thủ kho", accounting_contact="Kế toán vật tư", procurement_contact="Phòng mua hàng",
               transfer_state="none", transfer_source_id=None, transfer_review_id=None, lots=lots, movements=moves)
    expected = dict(book=220, counted=220, difference=0, available=180, procurement_rows=1) if handoff else dict(
        book=140, counted=138, difference=-2, available=None, discrepancies=1, procurement_rows=0)
    return _sample("demo-stock-handoff" if handoff else "demo-stock-shift", doc, expected, [("CARD", "R02"), ("PAPER", "R01")])


def stock_handoff_case():
    return _stock(handoff=True)


def store_transfer():
    source = stock_handoff_case()
    stock = source["assets"][source["args"]["source_id"]]
    item = {k: stock["lots"][0][k] for k in ("item_code", "spec", "lot_id", "unit")}
    doc = dict(profile="site-transfer-stock-v1", **_base("WH-A", "T08"), project=stock["project"],
               role_id="vn-site-storekeeper", warehouse_contact="Thủ kho", foreman="Đội trưởng",
               transfers=transfer_ticket(item, "LC-7", "WH-A", "T08", 10))
    return dict(tool="site_transfer_reconcile", **_sample("demo-store-transfer", doc,
                dict(matched_transfers=1, held_transfers=0), [("TRANSFER", "R01")]))


def cases():
    return {"equipment_shift_review": _equipment(), "weld_history_review": _weld(), "stock_movement_review": _stock()}


def role_cases():
    return {"vn-equipment-operator": dict(tool="equipment_shift_review", **_equipment()),
            "vn-formwork-worker": dict(tool="site_transfer_reconcile", **_formwork()),
            "vn-mason": dict(tool="site_output_reconcile", **_masonry()),
            "vn-mep-installer": dict(tool="site_evidence_review", **_mep()),
            "vn-rebar-worker": dict(tool="site_transfer_reconcile", **_rebar()),
            "vn-welder": dict(tool="weld_history_review", **_weld()),
            "vn-site-storekeeper": dict(tool="stock_movement_review", **_stock())}
