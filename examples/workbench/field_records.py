"""Fictional +07:00 field records for R01–04, with pseudonymous person codes only."""
from copy import deepcopy


def _at(clock, day="2026-07-24"):
    return day + "T" + clock + ":00+07:00"


def _shift():
    return dict(id="S1", start=_at("07:00"), end=_at("16:00"), briefing_at=_at("07:00"), topic="PB-01")


def _work(pid, crew="TO-A", front="B4", start="07:00", end="16:00"):
    key = "H-" + pid + "-" + front
    return dict(id=key, ref="CLOCK-" + key, person_id=pid, shift="S1", crew=crew, front=front,
                start=_at(start), end=_at(end))


def _move():
    return dict(id="LC2", ref="MOVE-2", shift="S1", person_id="P2", from_crew="TO-A", from_front="B4",
                to_crew="TO-B", to_front="B5", at=_at("11:00"), received_at=_at("11:05"), confirmed=True)


def _clock():
    labor = [_work("P2", end="11:00"), _work("P2", "TO-B", "B5", "12:00"), _work("P9", end="09:00")]
    rest = dict(id="NG2", ref="REST-02", person_id="P2", shift="S1", transfer_ref="MOVE-2",
                start=_at("11:00"), end=_at("12:00"), received_at=_at("12:15"), confirmed=True)
    base = dict(shifts=[_shift()], labor=labor, transfers=[_move()], breaks=[rest])
    invalid, revised = deepcopy(base), deepcopy(base)
    invalid["breaks"] = []
    revised["breaks"][0].update(ref="REST-03", received_at=_at("17:10"))
    return dict(
        key="P2.S1", fault="P2 chuyển lúc 11 giờ, tổ nhận bắt đầu ghi lúc 12 giờ. Còn một giờ chưa giải trình.",
        request="Xin hai đội trưởng đối chiếu phiếu MOVE-2, bảng công hai tổ và căn cứ nghỉ của P2.",
        change="Bổ sung phiếu REST-03 sau ca, xác nhận nghỉ 11–12 giờ. P2 vẫn có 8 giờ công.",
        base=(base, {"summary.transfer_hours": 8, "summary.known_person_hours": 10, "summary.unexplained_minutes": 0}),
        invalid=(invalid, {"summary.unexplained_minutes": 60, "rows.0.known_hours": 8, "summary.pending": 1}),
        revised=(revised, {"summary.transfer_hours": 8, "summary.late_documents": 1, "summary.unexplained_minutes": 0}))


def _people():
    labor = [_work("P" + str(i), end="11:00" if i == 2 else "16:00") for i in range(1, 16)]
    labor.append(_work("P2", "TO-B", "B5", "12:00"))
    logs = [dict(id=f"PB{i}", ref=f"PB-01-{i}", person_id=f"P{i}", shift="S1", crew="TO-A", front="B4",
                 at=_at("07:00"), topic="PB-01") for i in range(1, 16)]
    logs.append(dict(logs[0], id="PB16"))
    received = dict(id="RC2", ref="RC-01", shift="S1", person_id="P2", crew="TO-B", front="B5",
                    topic="PB-01", transfer_ref="MOVE-2", at=_at("12:00"), confirmed=True)
    base = dict(labor=labor, shifts=[_shift()], transfers=[_move()], briefings=logs, handoffs=[received])
    invalid, revised = deepcopy(base), deepcopy(base)
    invalid["labor"][14] = _work("P16")
    revised["labor"][14] = _work("P16")
    revised["briefings"][14].update(person_id="P16", ref="PB-01-15B")
    return dict(
        key="S1", fault="Có P15 trong sổ phổ biến và P16 trong bảng công. Chỉ 14 mã trùng giữa hai danh sách.",
        request="Xin cán bộ HSE và đội trưởng đối chiếu dòng 15 với bản điểm danh gốc và phiếu chuyển tổ.",
        change="Bản đối chứng PB-01-15B xác nhận P16. Kiểm riêng căn cứ RC-01 tại B5 của P2.",
        base=(base, {"summary.raw_briefings": 16, "summary.repeated": 1, "summary.common": 15}),
        invalid=(invalid, {"summary.briefed": 15, "summary.present": 15, "summary.common": 14,
                           "data.sessions.0.only_briefed.0": "P15", "data.sessions.0.only_present.0": "P16"}),
        revised=(revised, {"summary.common": 15, "summary.pending": 0, "summary.transfer_checks": 1}))


def _diary():
    locations = [dict(wbs="2.1.04", level="T04", front=front, opening="LO-" + front, sheet="BV-04")
                 for front in ("B4", "B5")]
    issues = [dict(pos, id=f"D{i}", ref=f"PH-{i}", issue="R02", width=width, width_unit="mm",
                   received_at=_at("06:00"), confirmed_at=_at("06:10"), effective_at=_at("06:30"),
                   confirmed=True, authorization="PH-02") for i, (pos, width) in enumerate(zip(locations, [500, 400]), 1)]
    lines, inspections = [], []
    for i, (pos, start, end, quantity, rework, doc) in enumerate(
            [(0, "08:00", "10:00", 20, 2, 15), (0, "13:00", "15:00", 12, 2, 8),
             (1, "12:00", "14:00", 5, 0, 5)], 1):
        fields = dict(locations[pos], shift="S1", issue="R02", unit="m²")
        key = "WK-" + fields["front"] + "-" + str(i)
        lines.append(dict(fields, id=key, ref=f"NK-{i}", crew="TO-B" if pos else "TO-A",
                          width=issues[pos]["width"], width_unit="mm", start=_at(start), end=_at(end),
                          quantity=quantity, rework=rework))
        inspections.append(dict(fields, id=f"BB{i}", ref=f"BB-{10+i}-A", work_id=key, record=f"BB-{10+i}",
                                revision="A", line="01", confirmed=True, at=_at("15:10"),
                                received_at=_at("15:30"), documented=doc, accepted=doc))
    base = dict(shifts=[_shift()], issues=issues, diary=lines, inspections=inspections)
    invalid = deepcopy(base)
    invalid["issues"].append(dict(locations[0], id="D3", ref="PH-3", issue="R03", width=520, width_unit="mm",
                                  received_at=_at("11:00"), replaces="R02", confirmed=False))
    revised = deepcopy(invalid)
    revised["issues"][-1].update(authorization="PH-03", confirmed=True, confirmed_at=_at("17:00"),
                                 effective_at=_at("18:00"))
    revised["inspections"].append(dict(inspections[1], id="BB2B", ref="BB-12-B", replaces="BB-12-A",
                                         revision="B", authorization="DC-12", received_at=_at("17:30"),
                                         documented=10, accepted=9))
    return dict(
        key="WK-B4-1", fault="Ô LO-B4 tăng 20 mm trên bản R03 nhận giữa ca, chưa có giờ áp dụng.",
        request="Xin quản lý hồ sơ xác nhận giờ áp dụng PH-3 và đối chiếu hai dòng B4 với chỉ huy trưởng.",
        change="PH-03 xác nhận R03 áp dụng lúc 18 giờ. Giữ R02 trong ca, cập nhật BB-12-B theo DC-12.",
        base=(base, {"summary.new_quantity_total": 33, "summary.rework_total": 4, "summary.awaiting_check_total": 5}),
        invalid=(invalid, {"summary.held_rows": 2, "summary.new_quantity_total": 5, "data.changes.0.delta_mm": 20,
                           "rows.2.outcome": "pass"}),
        revised=(revised, {"summary.held_rows": 0, "summary.accepted_total": 29,
                           "summary.awaiting_check_total": 3, "data.work.1.applicable_issue": "R02"}))


def qa_inputs():
    """Two separate ITP work records and a site extract using TN1 on lot LOT-1."""
    from examples.workbench import shifts

    packet = shifts._qa()
    src = packet["assets"][packet["args"]["source_id"]]
    src["cases"] = src["cases"][:2]
    src["evidence"] = [r for r in src["evidence"] if r["inspection_id"] in ("T01", "T02")]
    material = next(r for r in src["evidence"] if r["kind"] == "material")
    src["evidence"].append(dict(material, row_id="T02-material", inspection_id="T02", locator="T02/material"))
    requests = []
    for i, case in enumerate(src["cases"], 1):
        case.update(material_lot="LOT-1", required_measurement=True, measurement_unit="MPa")
        key = case["inspection_id"]
        src["evidence"].append(dict(material, row_id=key+"-measurement", inspection_id=key, kind="measurement",
                                    document_id="TN1", locator=key+"/TN1", measurement=dict(value=29.8, unit="MPa")))
        source = dict(source=case["itp_item"], revision=case["itp_revision"], scope=case["material_lot"])
        docs = [dict(id=source["source"], revision=source["revision"]), dict(id="TN1", revision="R01")]
        requests.append(dict(**source, owner="QA", reviewer="GS", request=dict(source, id=f"BB-{10+i}"),
                             required_documents=docs, attachments=[dict(d, scope=source["scope"]) for d in docs],
                             checklist=[dict(id="CS28", kind="measurement", unit="MPa", criterion="Dữ liệu mẫu",
                                             minimum=0, maximum=None, document="TN1", owner="QA", hold_point=False)],
                             results=[dict(item="CS28", document="TN1", value=29.8, unit="MPa", observation="measured")],
                             ncr_reviewed=True, ncrs=[], holds=[]))
    packet["expect"] = dict(reviewed_cases=2, pending=0)
    return requests, packet


def _citations(sample):
    from examples.workbench.trial import Samples
    from servers import qa_inspection_dossier, reviews, shift_review

    requests, packet = qa_inputs()
    store = reviews.Sources(Samples(packet["assets"]))
    report = shift_review.review("site_evidence_review", packet["args"], store)
    citations = []
    for req, item in zip(requests, report["data"]["cases"], strict=True):
        dossier = qa_inspection_dossier.run(req)
        measure, = [r for r in item["evidence"] if r["kind"] == "measurement"]
        record, = [r for r in item["evidence"] if r["kind"] == "record"]
        site = dict(state=item["state"], record_id=item["record_id"], record_revision=record["revision"],
                    case=item["originals"][0], measurement=measure, record=record)
        citations.append(dict(sample, id=record["document_id"], ref=record["row_id"], sample_id="M01",
                              report="TN1", report_revision="R01", record=record["document_id"],
                              record_revision=record["revision"], at=record["reviewed_at"], dossier=dossier, site=site))
    return citations


def _samples():
    one = dict(sample_code="M01", batch="DOT-1", lot="LOT-1", level="T04", front="B4", indicator="CS28",
               unit="MPa", age_days=28)
    two = dict(one, sample_code="M02", lot="LOT-2", front="B5")
    shared = dict(itp="ITP-WALL-05", itp_issue="I02", sampled_at=_at("08:00", "2026-06-26"))
    samples = [dict(fields, id=fields["sample_code"], ref="SM-" + fields["sample_code"], **shared) for fields in (one, two)]
    tests = [dict(fields, id=ref, ref=ref+"-R01", report=ref, revision="R01", sample_id=fields["sample_code"],
                  tested_at=_at("08:00"), received_at=_at("10:00"), value=value)
             for fields, ref, value in ((one, "TN1", 29.8), (two, "TN3", 31))]
    base = dict(samples=samples, tests=tests, citations=_citations(one))
    invalid = deepcopy(base)
    invalid["tests"].append(dict(tests[0], id="TN2", ref="TN2-R01", report="TN2", value=30.4, replaces="TN1",
                                 replaces_revision="R01", confirmed=False, received_at=_at("17:00")))
    revised = deepcopy(invalid)
    revised["tests"][-1].update(confirmed=True, authorization="QC-02", confirmed_at=_at("17:30"))
    return dict(
        key="M01", fault="Chưa xác nhận dùng TN2 thay TN1 của mẫu M01. Chưa cập nhật danh sách biên bản.",
        request="Xin phòng thí nghiệm và trưởng QA/QC xác nhận quan hệ TN2 thay TN1, đúng mẫu và lô.",
        change="Đối chiếu QC-02, ghi nhận chênh +0,6 MPa và chuyển BB-11, BB-12 cho tư vấn giám sát xem lại.",
        base=(base, {"summary.samples": 2, "summary.recheck_count": 0, "data.history.0.current_report": "TN1"}),
        invalid=(invalid, {"summary.pending": 1, "summary.recheck_count": 0, "rows.1.outcome": "pass"}),
        revised=(revised, {"summary.pending": 0, "summary.recheck_count": 2, "data.history.0.delta": 0.6,
                           "data.recheck_records.0": "BB-11", "data.recheck_records.1": "BB-12"}))


def cases():
    return {"R01": _clock(), "R02": _diary(), "R03": _samples(), "R04": _people()}
