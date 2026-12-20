"""Coordinated synthetic handoffs from ground survey and field-shift records."""

from copy import deepcopy
from decimal import Decimal
from hashlib import sha256

from examples.workbench import management, options, pc, shifts
from servers.storage import check, encode


ZONE, HOST, OPENING = "T05-B", "D5", "LO-D5"
DESIGN_SHEET, SHOP_SHEET = "M-205", "S-05"
LEFT, RIGHT = "P-L", "P-R"


def _one(rows, rule, subject):
    found = [row for row in rows if row["rule"] == rule and row["subject"] == subject]
    check(len(found) == 1, "FIELD_EXPECTED_RESULT " + rule + " " + subject)
    return found[0]


def _proof(item, subject, expected, **fields):
    check(item["subject"] == subject and item["outcome"] == expected and all(item[k] == v for k, v in fields.items()),
          "FIELD_HANDOFF_MISMATCH " + subject)
    return item


def _tables(prefix, rev, date, overrides=None, **sources):
    args = {key + "_id": prefix + "-" + key.replace("_", "-") for key in sources}
    assets = {args[key + "_id"]: dict(scope=ZONE, revision=(overrides or {}).get(key, rev), date=date, rows=rows)
              for key, rows in sources.items()}
    return dict(args=args, assets=assets)


def _asset_packet(key, document, assets=None):
    return dict(args=dict(source_id=key), assets={**(assets or {}), key: document})


def _checked_review(review, name, case, *, optional=()):
    """Bind the next worker's receipt to the exact inputs prepared by the sender."""
    args_hash = sha256(encode(case["args"])).hexdigest()
    expected = {key: sha256(encode(value)).hexdigest() for key, value in case["assets"].items()}
    result = review(name, case)
    _verify_trace(result, name, args_hash, expected, "FIELD_SOURCE_MISMATCH " + name, optional)
    return result


def _verify_trace(result, name, args_hash, expected, error, optional=()):
    trace = result.get("trace")
    check(isinstance(trace, dict) and trace.get("tool") == name and trace.get("inputs_sha256") == args_hash, error)
    sources = trace.get("sources")
    check(isinstance(sources, list) and all(isinstance(item, dict) and item.get("kind") == "json"
          and isinstance(item.get("id"), str) and item["id"] in expected
          and item.get("sha256") == expected[item["id"]] for item in sources), error)
    actual = {item["id"] for item in sources}
    check(len(sources) == len(actual) and expected.keys() - set(optional) <= actual, error)


def _millimetres(value):
    """Retain fractional millimetres through numeric JSON fields or stop on precision loss."""
    result = int(value) if value == value.to_integral_value() else float(value)
    check(Decimal(str(result)) == value, "FIELD_COORDINATE_PRECISION")
    return result


def _survey(review, prefix, rev, date, mode, rights, *, broken=False, basis="KS-DOI-CHIEU"):
    frame = dict(axes="XYZ", crs="Local-B", datum="D1", benchmark="M01")
    scope = dict(**frame, zone=ZONE, survey_id="HC" if mode == "as_built" else "KS")
    control = [dict(**scope, point_id=code, x=x, y=2000, z=3000, unit="mm")
               for code, x in ((LEFT, 1000), (RIGHT, rights[0]))]
    observed = [dict(row, x=str(Decimal(str(x)) / 1000), y=2, z=3, unit="m")
                for row, x in zip(control, (1000, rights[1]), strict=True)]
    if broken:
        observed[1]["datum"] = ""
    settings = dict(**frame, survey_id=scope["survey_id"], source=basis, confirmed=True,
                    kind="identity", compare_axes="XYZ", fit_points=["M01"], adjustment="BS-T05-01")
    tolerance = [dict(survey_id=scope["survey_id"], source="DUNG-SAI-T05", axis=axis, unit="mm", limit=2, inclusive=True)
                 for axis in "XYZ"]
    case = _tables(prefix, rev, date, control=control, observed=observed, transform=[settings], tolerance=tolerance)
    case["assets"][case["args"]["observed_id"]]["number_format"] = dict(decimal=".", thousands=None)
    case["args"]["mode"] = mode
    return _checked_review(review, "survey_point_compare", case)


def _geometry(review, right_edge, rev, date):
    doc = _survey(review, "field3-ks", rev, date, "control", (right_edge, right_edge))
    left = _proof(_one(doc["rows"], "survey_point", LEFT), LEFT, "pass", zone=ZONE, benchmark="M01", observed_unit="m")
    right = _proof(_one(doc["rows"], "survey_point", RIGHT), RIGHT, "pass", zone=ZONE, benchmark="M01", observed_unit="m")
    check(right["observed_z"] == left["observed_z"], "FIELD_EDGE_ELEVATION_MISMATCH")
    left_mm = Decimal(str(left["observed_x"])) * 1000
    width = Decimal(str(right["observed_x"])) * 1000 - left_mm
    check(width > 0, "FIELD_OPENING_WIDTH")
    return dict(width=_millimetres(width), left_mm=_millimetres(left_mm), collar_m=right["observed_z"],
                survey_ref=right["observation"], benchmark=right["benchmark"])


def _geotech(review, geo, rev, date):
    # The project mapping connects HK-05 to the surveyed collar at P-R. It supplies provenance, not an opening dimension.
    stratum = dict(hole="HK-05", layer="L1", collar_m=geo["collar_m"], from_m=0, to_m=5)
    specimen = dict(hole="HK-05", sample_id="M05", from_m=1, to_m=2)
    lab = dict(**specimen, indicator="w", unit="%", condition="TN", method="PP01", value=18,
               report_id="TN-05", issue="A")
    packet = _tables("field3-geo", rev, date, boreholes=[dict(stratum, collar_point=RIGHT, survey_ref=geo["survey_ref"])],
                     samples=[specimen], lab_reports=[dict(lab, stage="current")], usage=[dict(lab, table="NEN-B4", layer="L1")])
    result = _checked_review(review, "geo_sample_trace", packet)
    return _proof(_one(result["rows"], "geo_sample", "M05"), "M05", "pass", hole="HK-05", collar_m=geo["collar_m"],
                  layer="L1", unit="%", current_report="TN-05")


def _design(review, geo, geotech, rev, date):
    route = dict(system="HVAC-B", equipment="AHU-05", point=OPENING, parameter="opening", issue=rev,
                 direction="in", location=ZONE, manufacturer="H1")
    source_record = dict(survey_ref=geo["survey_ref"], geotech_report=geotech["current_report"],
                         host_id=HOST, cut_date=date, width_basis="Khoảng cách hai mép theo X")
    width = geo["width"]
    packet = _tables("field3-design", rev, date, schematic=[dict(route, sheet=DESIGN_SHEET, value=width, unit="mm", **source_record)],
                     schedule=[dict(route, vendor_ref="CAT-LO-05", value=str(Decimal(str(width)) / 1000), unit="m", **source_record)],
                     model_extract=[dict(route, value=width, unit="mm", element_id=OPENING, **source_record)],
                     unit_rules=[dict(parameter="opening", source="QTO-SO-DO-LO", unit="mm", confirmed=True, tolerance=0)])
    packet["assets"][packet["args"]["schedule_id"]]["number_format"] = dict(decimal=".", thousands=None)
    result = _checked_review(review, "mep_connection_reconcile", packet)
    note = _proof(_one(result["rows"], "mep_connection", OPENING), OPENING, "pass", location=ZONE, element=OPENING,
                  sheet=DESIGN_SHEET, sheet_issue=rev, unit="mm", schematic_value=width, schematic_unit="mm")
    return result, note


def _bim_packet(design_note, rev, date, model_width, *, outside_changed=False):
    prior = "R01" if rev == "R02" else "R00"
    change = dict(document_id="RVT-B", before_revision=prior, after_revision=rev, ticket="A17-LO-D5", kind="parameter")
    scope = dict(**change, elements=[OPENING, "LO-D6"], targets=[OPENING], expected_count=2, crs="Local-B", group=ZONE,
                 parameter="Width", value_unit=design_note["unit"])
    a = dict(document_id="RVT-B", element_id=OPENING, group=ZONE, crs="Local-B", axes="XYZ", level="T05",
             host=HOST, type_id="OP-1", family="Opening", x=1000, y=2000, z=3000, unit="mm", complete=True,
             parameter="Width", binding="instance", value=500, value_unit="mm")
    b = dict(a, element_id="LO-D6", host="D6", x=4000, value=450)
    ticket = dict(**change, element_id=design_note["element"], confirmed=True, parameter="Width", binding="instance",
                  value=design_note["schematic_value"], value_unit=design_note["unit"], sheet=design_note["sheet"],
                  sheet_issue=design_note["sheet_issue"], origin=design_note["sources"])
    return _tables("field3-bim", rev, date, {"before": prior}, ticket=[ticket], before=[a, b],
                   after=[dict(a, value=model_width), dict(b, value=451 if outside_changed else 450)], scope=[scope])


def _cite(assets, asset_id, revision, locator):
    return dict(asset_id=asset_id, revision=revision, locator=locator, digest=sha256(encode(assets[asset_id])).hexdigest())


def _shop_packet(rev, date, design_doc, bim_doc, bim, prior=None, *, outdated=False):
    common = dict(scope=ZONE, discipline="MEP", package_revision=rev)
    assets = {
        "link3-design": design_doc,
        "link3-bim": bim_doc,
        "link3-sheet": dict(sheet=SHOP_SHEET, host=bim["host"], element=bim["subject"], revision=rev, date=date, unit=bim["unit"]),
        "link3-sheet-other": dict(sheet="S-06", revision="R01", title="Sơ đồ nguyên lý đã kiểm"),
        "link3-other-basis": dict(revision="R01", doc="Sơ đồ nguyên lý cấp khí"),
    }
    citation = _cite(assets, "link3-sheet", rev, f"{SHOP_SHEET} · {OPENING} · {HOST} · {ZONE}")
    drawing = _cite(assets, "link3-design", rev, f"{DESIGN_SHEET} · {OPENING} · {date}")
    model = _cite(assets, "link3-bim", rev, f"{OPENING} · A17-LO-D5 · {date}")
    other = _cite(assets, "link3-other-basis", "R01", "Sơ đồ đặt máy")
    layout = dict(title_block=True, scale=True, viewport=True, print=True)
    shared = dict(owner="Nhóm Shopdrawing", reviewer="Chủ trì MEP", due="2026-07-25", layout=layout)
    s05 = dict(**shared, id=SHOP_SHEET, number=SHOP_SHEET, revision=rev, title="Mặt cắt mở lỗ dầm D5", source=citation,
               references=[dict(id=DESIGN_SHEET, revision="R00" if outdated else rev)], detail_ids=["CT-D5"],
               chain_ids=["LO-X"], required_checks=["bim-width"], dimension_exempt_reason=None)
    s06 = dict(**shared, id="S-06", number="S-06", revision="R01", title="Sơ đồ nguyên lý cấp khí",
               source=_cite(assets, "link3-sheet-other", "R01", "Sơ đồ nguyên lý"), references=[dict(id="BASE-OTHER", revision="R01")],
               detail_ids=[], chain_ids=[], required_checks=[], dimension_exempt_reason="Sơ đồ nguyên lý")
    doc = dict(profile="shop-register-v1", **common, sheets=[s05, s06])
    assets["link3-register"] = doc
    assets["link3-refs"] = dict(profile="shop-references-v1", **common, references=[
        dict(id=DESIGN_SHEET, kind="design", status="allowed", source=drawing, basis_checked=True),
        dict(id="BASE-OTHER", kind="design", status="allowed", source=other, basis_checked=True)])
    assets["link3-details"] = dict(profile="shop-details-v1", **common, details=[
        dict(id="CT-D5", sheet=SHOP_SHEET, sheet_revision=rev, object_id=bim["subject"], source=citation, required_sheets=[], state="pass")])
    assets["link3-issues"] = dict(profile="shop-issues-v1", **common, issues=[])
    assets["link3-checks"] = dict(profile="shop-checks-v1", **common, dimensions=[
        dict(id="LO-X", sheet=SHOP_SHEET, sheet_revision=rev, object_id=bim["subject"], unit=bim["unit"], tolerance=2,
             total_tolerance=2, source=citation, segments=[dict(id="LO-RONG", expected=bim["requested"], actual=bim["after"])])],
        checks=[dict(id="bim-width", sheet=SHOP_SHEET, sheet_revision=rev, object_id=bim["subject"],
                     source=model, outcome=bim["outcome"], report=None)])
    if prior is not None:
        assets["link3-previous-register"] = prior
    args = dict(scope=ZONE, discipline="MEP", drawing_register_id="link3-register", references_id="link3-refs",
                details_id="link3-details", issue_log_id="link3-issues", evidence_ids=["link3-checks"],
                previous_register_id="link3-previous-register" if prior is not None else None, as_of=date)
    return dict(args=args, assets=assets)


def _route3_version(review, rev, date, right_edge, prior=None):
    geo = _geometry(review, right_edge, rev, date)
    soil = _geotech(review, geo, rev, date)
    design_doc, design_note = _design(review, geo, soil, rev, date)
    bim_packet = _bim_packet(design_note, rev, date, geo["width"])
    bim = _checked_review(review, "revit_change_reconcile", bim_packet)
    target = _proof(_one(bim["rows"], "model_element", OPENING), OPENING, "pass", host=HOST, after_host=HOST,
                    unit="mm", after=geo["width"], requested=geo["width"])
    check(bim["summary"]["verified"] is True, "FIELD_BIM_SCOPE")
    shop_case = _shop_packet(rev, date, design_doc, bim, target, prior)
    shop = _checked_review(review, "shopdrawing_package_review", shop_case)
    model_check = _proof(_one(shop["rows"], "SHOP_TECHNICAL_CHECK", SHOP_SHEET), SHOP_SHEET, "pass", check_id="bim-width")
    cited = model_check["evidence"]["source"]
    check(cited["asset_id"] == "link3-bim" and cited["revision"] == rev and cited["digest"] == sha256(encode(bim)).hexdigest(),
          "FIELD_SHOP_BIM_PROVENANCE")
    affected = {item["sheet_id"] for item in shop["data"]["changes"]}
    check(affected == ({SHOP_SHEET} if prior else set()), "FIELD_SHOP_WRONG_CHANGE_SCOPE")
    segment = _proof(_one(shop["rows"], "SHOP_SEGMENT", SHOP_SHEET), SHOP_SHEET, "pass", object_id=OPENING,
                     sheet_id=SHOP_SHEET, revision=rev, unit="mm", actual=geo["width"])
    check(any(r["sheet_id"] == SHOP_SHEET and r["state"] == "ready_for_review" for r in shop["data"]["sheets"]),
          "FIELD_SHOP_NOT_READY")
    traced = f'{segment["sheet_id"]}-{segment["revision"]}-{HOST}-{segment["object_id"]}'
    expected = _millimetres(Decimal(str(geo["left_mm"])) + Decimal(str(segment["actual"])))
    built = _survey(review, "field3-hc", rev, date, "as_built", (expected, 1501), basis=traced)
    point = _one(built["rows"], "survey_point", RIGHT)
    delta = Decimal(1501) - Decimal(str(expected))
    check(point["zone"] == ZONE and point["basis"] == traced and point["control_x"] == expected
          and point["dx_mm"] == _millimetres(delta) and point["outcome"] == ("pass" if abs(delta) <= 2 else "fail"),
          "FIELD_AS_BUILT_SOURCE_MISMATCH")
    metrics = dict(opening_mm=geo["width"], survey_edges=2, verified_samples=1, outside_unchanged=bim["summary"]["outside_unchanged"],
                   shop_ready=shop["summary"]["ready_for_review"], changed_sheets=shop["summary"]["changed_sheets"],
                   as_built_dx_mm=_millimetres(Decimal(str(point["dx_mm"]))), as_built_outside=built["summary"]["differences"])
    return metrics, shop_case["assets"]["link3-register"], (design_doc, design_note, bim, target)


def _route3(review):
    before, register, _ = _route3_version(review, "R01", "2026-07-23", 1500)
    after, _, (design_doc, design_note, bim, target) = _route3_version(review, "R02", "2026-07-24", 1520, register)
    check(before == dict(opening_mm=500, survey_edges=2, verified_samples=1, outside_unchanged=1, shop_ready=2,
                         changed_sheets=0, as_built_dx_mm=1, as_built_outside=0), "FIELD_ROUTE3_BEFORE")
    check(after == dict(opening_mm=520, survey_edges=2, verified_samples=1, outside_unchanged=1, shop_ready=2,
                        changed_sheets=1, as_built_dx_mm=-19, as_built_outside=1), "FIELD_ROUTE3_AFTER")
    wrong_datum = _survey(review, "field3-wrong-ks", "R02", "2026-07-24", "control", (1520, 1520), broken=True)
    check(wrong_datum["summary"]["blocked_surveys"] == 1 and wrong_datum["summary"]["unresolved"] == 2, "FIELD_ROUTE3_DATUM")
    wrong_bim = review("revit_change_reconcile", _bim_packet(design_note, "R02", "2026-07-24", 520, outside_changed=True))
    check(wrong_bim["summary"]["outside_changed"] == 1 and wrong_bim["summary"]["verified"] is False, "FIELD_ROUTE3_OUTSIDE_MODEL")
    wrong_sheet = review("shopdrawing_package_review", _shop_packet("R02", "2026-07-24", design_doc, bim, target, register, outdated=True))
    held = [sheet["sheet_id"] for sheet in wrong_sheet["data"]["sheets"] if sheet["state"] == "hold"]
    check(held == [SHOP_SHEET], "FIELD_ROUTE3_STALE_SHEET")
    return dict(id=3, title="Từ mốc khảo sát đến hồ sơ hoàn công lỗ mở", change="Cập nhật mép phải P-R từ 1,500 m lên 1,520 m trong khu T05-B.",
                before=before, after=after, reviewer="Chủ trì thiết kế, trưởng nhóm BIM và tổ trưởng trắc đạc",
                outcome="Tờ S-05 lần R02 theo lỗ D5 rộng 520 mm. Thực đo mép phải lệch −19 mm, chuyển trắc đạc kiểm lại. Ca sai hệ cao độ, sửa ngoài phạm vi và dẫn bản tờ cũ đều bị giữ.",
                steps=[dict(tool=tool, role=role, key=key, check=note) for tool, role, key, note in (
                    ("survey_point_compare", "vn-survey-engineer", RIGHT, "Hai điểm độc lập cùng mốc M01, đổi m sang mm trước khi lấy khoảng cách."),
                    ("geo_sample_trace", "vn-geotechnical-engineer", "HK-05/M05", "Cao độ miệng hố lấy từ P-R, giữ đúng mẫu và phiếu TN-05."),
                    ("mep_connection_reconcile", "vn-mep-engineer", DESIGN_SHEET, "Đối chiếu lỗ LO-D5 đúng tờ M-205 và khu T05-B."),
                    ("revit_change_reconcile", "vn-bim-modeler", OPENING, "Đổi chiều rộng ở cấp phần tử, giữ cấu kiện ngoài phiếu."),
                    ("shopdrawing_package_review", "vn-shopdrawing-engineer", SHOP_SHEET, "Đối chiếu từng kích thước trên tờ S-05 và căn cứ R02."),
                    ("survey_point_compare", "vn-construction-surveyor", RIGHT, "So mép phải thực đo với tọa độ từ chiều rộng đã kiểm trên tờ."),
                )])


FIELD_DAY, NEXT_DAY, DEADLINE = "2026-07-24", "2026-07-27", "2026-07-28"
FIELD_PROJECT = "DEMO-CS"
SHIFT_DATES = (NEXT_DAY, DEADLINE, "2026-07-29", "2026-07-30")
FRONT, OTHER_FRONT, SHIFT = "T04-B", "T04-C", "S1"
TASK, UID, CREW = "WALL-T04", "001", "TO-A"
DRAWING, DWG_REV = "KT-04", "R03"
WORK = dict(TaskUID=UID, BOQ="WALL-04", Area=FRONT, Unit="m²")


def _route4_sources(review):
    foreman = shifts.role_cases()["vn-foreman"]
    source = foreman["assets"][foreman["args"]["source_id"]]
    source["work"][0].update(reported=28, rework=0, includes_rework=False)
    template = source["labor"][0]
    source["labor"] = [dict(template, row_id=f"H-{i}", person_id=f"P{i}", end=f"{FIELD_DAY}T14:00:00+07:00")
                       for i in range(1, 5)]
    production = _checked_review(review, "site_output_reconcile", foreman,
                                 optional=("demo-crew-output-plan", "demo-crew-output-qa"))
    diary = _proof(_one(production["rows"], "SHIFT_OUTPUT", "WK-B4"), "WK-B4", "pass",
                   task_id=TASK, area=FRONT, crew_id=CREW, work_day=FIELD_DAY, shift=SHIFT, unit="m2")
    hours = [r for r in production["rows"] if r["rule"] == "SHIFT_LABOR" and r["outcome"] == "pass"]
    check(len({r["original"]["person_id"] for r in hours}) == len(hours) == 4
          and all(r["original"]["area"] == FRONT and r["original"]["crew_id"] == CREW
                  and r["original"]["start"] == _field_stamp(FIELD_DAY, 7)
                  and r["original"]["end"] == _field_stamp(FIELD_DAY, 14) for r in hours)
          and sum(r["person_hours"] for r in hours) == production["data"]["crew_hours"][CREW] == 28,
          "FIELD_ROUTE4_PRODUCTION_CREW")
    hse = shifts.role_cases()["vn-hse-engineer"]
    hse_source = hse["assets"][hse["args"]["source_id"]]
    hse_source.update(shift=SHIFT, cases=hse_source["cases"][:1],
                      evidence=[r for r in hse_source["evidence"] if r["observation_id"] == "H01"])
    checked = _checked_review(review, "site_evidence_review", hse)
    _proof(_one(checked["rows"], "SHIFT_HSE", "H01"), "H01", "pass", area=FRONT)
    equipment = management._machine()
    machine = _checked_review(review, "equipment_shift_review", equipment)
    check(machine["data"]["machine_id"] == "MX03" and machine["summary"]["shift_hours"] == 8
          and machine["summary"]["trips"] == 18 and machine["summary"]["time_complete"] is True
          and machine["summary"]["volume_m3"] is None, "FIELD_ROUTE4_MACHINE")
    packets = foreman, hse, equipment
    evidence = {item["id"]: item["sha256"] for doc in (production, checked, machine)
                for item in doc["trace"]["sources"]}
    return packets, (diary, hours, evidence)


def _field_stamp(date, hour):
    return f"{date}T{hour:02d}:00:00+07:00"


def _commander_packet(packets, *, confirmed, wrong_scope=False, emergency=False):
    sources, links = {}, []
    for kind, packet in zip(("production", "hse", "machine"), packets, strict=True):
        key = packet["args"]["source_id"]
        data = deepcopy(packet["assets"][key])
        if kind == "hse" and emergency:
            data["emergency_active"] = True
        sources.update(packet["assets"])
        sources[key] = data
        check(data["shift"] == SHIFT and data["work_day"] == FIELD_DAY and data["areas"] == [FRONT],
              "FIELD_ROUTE4_LINK_SCOPE")
        links.append(management._record(key, {"scope": data["scope"]}, kind=kind, source_id=key,
                                        area=OTHER_FRONT if kind == "hse" and wrong_scope else FRONT, work_day=FIELD_DAY, shift=SHIFT))
    slot = dict(work_day=NEXT_DAY, shift=SHIFT, area=FRONT, crew_id=CREW, task_id=TASK, slot_id="CA-B-01", unit="m2",
                drawing_id=DRAWING, drawing_revision=DWG_REV)
    plan = management._record("KH-B-01", slot, start=_field_stamp(NEXT_DAY, 8), end=_field_stamp(NEXT_DAY, 16),
                              machine_id="MX03", owner="Đội trưởng TO-A")
    handover = management._record("MB-T04-B", slot, confirmed=confirmed, receiver="Đội trưởng TO-A" if confirmed else None)
    doc = management._header("GB-T04-B", work_day=NEXT_DAY, shift=SHIFT, start=_field_stamp(NEXT_DAY, 8), end=_field_stamp(NEXT_DAY, 16),
                             emergency_active=False, emergency_contact="Đầu mối khẩn cấp dự án",
                             slots=[plan], handovers=[handover], logs=[], links=links)
    return _asset_packet("field4-site", doc, sources)


def _plan(review, commander):
    slot, = commander["data"]["slots"]
    expected = dict(area=FRONT, task_id=TASK, crew_id=CREW, unit="m2", drawing_id=DRAWING, drawing_revision=DWG_REV,
                    machine_id="MX03", start=_field_stamp(NEXT_DAY, 8), end=_field_stamp(NEXT_DAY, 16))
    check(all(slot[key] == value for key, value in expected.items()) and not commander["summary"]["emergency_blocked"],
          "FIELD_ROUTE4_SCHEDULING_SCOPE")
    check(commander["summary"]["linked_sources"] == 3 and commander["summary"]["held_areas"] == 0
          and slot["independent"] == slot["handover_confirmed"], "FIELD_ROUTE4_SCOPE_BEFORE_SCHEDULING")
    check(all(r["project"] == FIELD_PROJECT for r in commander["data"]["source_rows"]), "FIELD_ROUTE4_PROVENANCE")
    linked = {row["kind"]: row for row in commander["data"]["linked"]}
    check(linked.keys() == {"production", "machine", "hse"} and linked["machine"]["machine_id"] == slot["machine_id"]
          and all(row["area"] == FRONT and row["work_day"] == FIELD_DAY and row["shift"] == SHIFT
                  for row in linked.values()), "FIELD_ROUTE4_LINKED_SHIFT")
    crew = {CREW: dict(people=4, skills=["wall"], unavailable_slots=[]),
            "TO-C": dict(people=2, skills=["side"], unavailable_slots=[])}
    wall = options._activity(FRONT, "wall", 4, [dict(id="A", crews=[CREW], duration_work_min=960, cost_vnd=None)])
    side = options._activity(OTHER_FRONT, "side", 4, [dict(id="A", crews=["TO-C"], duration_work_min=480, cost_vnd=None)])
    side["fixed_start_slot"] = 0
    config = dict(schedule_id="field4-network", calendar_id="field4-calendar", as_of=FIELD_DAY, data_date=NEXT_DAY,
                  slot_minutes=480, horizon_slots=4, node_limit=2000, people_limit=6,
                  area_limits={FRONT: 4, OTHER_FRONT: 2}, crews=crew, activities={UID: wall, "002": side},
                  area_unavailable_slots={FRONT: [] if slot["independent"] else [0]})
    args = dict(schedule_id=config["schedule_id"], constraints_id="field4-capacity", objective="finish")
    packet = dict(args=args, assets={"field4-calendar": deepcopy(options.CALENDAR), "field4-capacity": config,
                                   args["schedule_id"]: dict(type="schedule-v1", rows=[options.row(UID, 960), options.row("002", 480)])})
    requested = {**args, "calendar_id": config["calendar_id"]}
    scenario = review("schedule_optimize", packet)
    check(scenario["feasible"] is True and scenario["data_date"] == NEXT_DAY and scenario["as_of"] == FIELD_DAY
          and scenario["status"] == "optimal_on_grid" and scenario["slot_minutes"] == 480
          and all(scenario.get(key) == value for key, value in requested.items()), "FIELD_ROUTE4_PLANNING_RESULT")
    # The optimizer returns full timestamps, not a review trace. Match both ends to S1.
    for activity in scenario["solution"]["activities"].values():
        first, end = activity["start_slot"], activity["end_slot"]
        check(0 <= first < end <= len(SHIFT_DATES)
              and activity["start"] == SHIFT_DATES[first] + slot["start"][10:]
              and activity["finish"] == SHIFT_DATES[end - 1] + slot["end"][10:], "FIELD_ROUTE4_SHIFT_CALENDAR")
    return scenario["solution"], slot


def _headcounts(solution):
    result = [sum(item["people"] for item in solution["activities"].values()
                  if item["start_slot"] <= index < item["end_slot"]) for index in range(3)]
    check(max(result) == solution["peak"], "FIELD_ROUTE4_STAFFING_TOTAL")
    return result


def _controls(review, production, solution, site_slot):
    diary, hours, _ = production
    planned = solution["activities"][UID]
    check(diary["task_id"] == site_slot["task_id"] == TASK and planned["area"] == diary["area"] == WORK["Area"]
          and planned["crews"] == [diary["crew_id"]] and diary["unit"] == site_slot["unit"] == "m2" and WORK["Unit"] == "m²"
          and planned["wbs_id"] == "WBS-001", "FIELD_ROUTE4_TASK_BRIDGE")
    scope = dict(pc.SCOPE, project=FIELD_PROJECT, revision="F01")
    def table(name, rows):
        return dict(scope=scope, table=name, rows=rows)

    tasks = [dict(TaskUID=UID, WBS=planned["wbs_id"], Name="Xây tường trục B4", Area=FRONT, Summary=False,
                  Milestone=False, Start="2026-07-20", Finish=DEADLINE, BLStart="2026-07-20", BLFinish=DEADLINE,
                  ActualStart=FIELD_DAY, ActualFinish=None, RemainingMin=960)]
    slot = dict(**WORK, Day=diary["work_day"], Shift=diary["shift"])
    packet_assets = {
        "field4-tasks": table("Tasks", tasks),
        "field4-boq": table("Quantities", [dict(**WORK, Approved=84)]),
        "field4-daily-plan": table("PlanByDay", [dict(**slot, Planned=28)]),
        "field4-diary": table("Progress", [dict(**slot, Ticket=diary["row_id"], Revision=diary["revision"], Mode="delta",
                                                Gross=diary["reported"], Rework=diary["rework"])]),
        "field4-qa": table("Accepted", [dict(**WORK, Day=FIELD_DAY, Record="BB-T04-B", Revision="R01", Mode="delta", Accepted=28)]),
        "field4-resources": table("Resources", [dict(ResourceUID=CREW, Capacity=4)]),
        "field4-labor-table": table("Assignments", [dict(**slot, ResourceUID=CREW, AssignmentUID="CC-T04-B", People=len(hours),
                                                           Start="07:00", End="14:00", ActualHours=sum(r["person_hours"] for r in hours),
                                                           PlannedHours=28)]),
    }
    future = [dict(**WORK, Day=SHIFT_DATES[i], Shift=SHIFT, Start=planned["start"][11:16], End=planned["finish"][11:16],
                   Available=planned["people"],
                   SiteLimit=4, Ready=True, Skilled=True) for i in range(planned["start_slot"], planned["end_slot"])]
    check(bool(future) and future[0]["Day"] == planned["start"][:10] and future[-1]["Day"] == planned["finish"][:10],
          "FIELD_ROUTE4_SHIFT_CALENDAR")
    packet_assets["field4-options"] = dict(**table("Options", [dict(**WORK, OptionUID=planned["mode"], People=planned["people"], Base=True)]),
                                            calendar=table("Shifts", future))
    args = (dict(source_id="field4-tasks"),
            dict(schedule_id="field4-import", boq_links_id="field4-boq", plan_by_day_id="field4-daily-plan",
                 daily_id="field4-diary", accepted_id="field4-qa"),
            dict(schedule_id="field4-import", progress_id="field4-progress", resources_id="field4-resources",
                 assignments_id="field4-labor-table"),
            dict(schedule_id="field4-import", progress_id="field4-progress", labor_id="field4-labor", options_id="field4-options"),
            dict(schedule_id="field4-import", progress_id="field4-progress", labor_id="field4-labor", forecast_id="field4-forecast"))
    outputs = ("field4-import", "field4-progress", "field4-labor", "field4-forecast", "field4-final")
    names = ("project_schedule_import", "progress_quantity_track", "labor_capacity_review",
             "schedule_update_review", "project_controls_report")
    for name, params, target in zip(names, args, outputs, strict=True):
        referenced = {value: packet_assets[value] for value in params.values()}
        packet_assets[target] = _checked_review(review, name, dict(args=params, assets=referenced))
    report = packet_assets[outputs[-1]]
    assignment, = report["data"]["crew_shifts"]
    check(assignment["packet_id"] == "field4-labor-table" and assignment["source_row"] == 1
          and assignment["subject"] == "CC-T04-B" and assignment["ResourceUID"] == CREW
          and all(assignment[k] == v for k, v in slot.items())
          and assignment["People"] == len(hours) and assignment["ActualHours"] == sum(r["person_hours"] for r in hours)
          and all(assignment[k] == r["original"][k.lower()][11:16] for k in ("Start", "End") for r in hours),
          "FIELD_ROUTE4_LABOR_TIMES")
    scenario, = report["data"]["scenarios"]
    check(report["data"]["scope"] == scope
          and all(scenario[k] == v for k, v in WORK.items()) and scenario["people"] == planned["people"]
          and scenario["shifts"] == planned["end_slot"] - planned["start_slot"]
          and scenario["forecast_finish"] == planned["finish"][:10], "FIELD_ROUTE4_REPORT_RESULT")
    return report["summary"], scenario


def _route4_version(review, packets, production, *, confirmed):
    case = _commander_packet(packets, confirmed=confirmed)
    key = case["args"]["source_id"]
    expected = {**production[2], key: sha256(encode(case["assets"][key])).hexdigest()}
    args_hash = sha256(encode(case["args"])).hexdigest()
    commander = review("site_shift_review", case)
    _verify_trace(commander, "site_shift_review", args_hash, expected, "FIELD_ROUTE4_PROVENANCE")
    plan, slot = _plan(review, commander)
    control, scenario = _controls(review, production, plan, slot)
    crews = _headcounts(plan)
    return dict(missing_handovers=commander["summary"]["missing_handovers"], first_slot=plan["activities"][UID]["start_slot"],
                finish_slot=plan["activities"][UID]["end_slot"], monday_people=crews[0], tuesday_people=crews[1], wednesday_people=crews[2],
                peak_people=plan["peak"], actual_m2=control["actual"], actual_person_hours=control["actual_hours"],
                remaining_m2=control["remaining"], required_person_hours=control["required_hours"],
                forecast_day=int(scenario["forecast_finish"][-2:]), late=control["late"])


def _route4(review):
    packets, production = _route4_sources(review)
    before = _route4_version(review, packets, production, confirmed=True)
    after = _route4_version(review, packets, production, confirmed=False)
    stable = dict(actual_m2=28, actual_person_hours=28, remaining_m2=56, required_person_hours=56)
    check(before == dict(**stable, missing_handovers=0, first_slot=0, finish_slot=2, monday_people=6, tuesday_people=4,
                         wednesday_people=0, peak_people=6, forecast_day=28, late=0), "FIELD_ROUTE4_BEFORE")
    check(after == dict(**stable, missing_handovers=1, first_slot=1, finish_slot=3, monday_people=2, tuesday_people=4,
                        wednesday_people=4, peak_people=4, forecast_day=29, late=1), "FIELD_ROUTE4_AFTER")
    wrong = review("site_shift_review", _commander_packet(packets, confirmed=True, wrong_scope=True))
    check(wrong["summary"]["linked_sources"] == 2 and wrong["summary"]["independent"] == 0,
          "FIELD_ROUTE4_WRONG_SCOPE_WAS_USED")
    emergency = review("site_shift_review", _commander_packet(packets, confirmed=True, emergency=True))
    check(emergency["summary"]["emergency_blocked"] is True and not emergency["data"].get("slots"), "FIELD_ROUTE4_EMERGENCY")
    return dict(id=4, title="Từ giao ban ca đến lịch dời mũi và biểu nhân lực", change="Mặt bằng T04-B chưa bàn giao ca S1 ngày 27/07/2026.",
                before=before, after=after, reviewer="Chỉ huy trưởng, kỹ sư tiến độ và kỹ sư kiểm soát dự án",
                outcome="Dời mũi T04-B sang ca ngày 28/07. Công việc hoàn thành ngày 29/07, muộn một ca so với mốc gốc. Đỉnh nhân lực giảm từ 6 xuống 4 người. Sổ HSE sai khu và tình huống khẩn cấp đều bị giữ trước khi xếp lịch.",
                steps=[dict(tool=tool, role=role, key=key, check=note) for tool, role, key, note in (
                    ("site_output_reconcile", "vn-foreman", TASK, "Ghép sản lượng 28 m² mới với 28 giờ công của TO-A cùng ca."),
                    ("equipment_shift_review", "vn-equipment-operator", "MX03", "Giữ ca máy 8 giờ và phiếu 18 chuyến theo đơn vị gốc."),
                    ("site_evidence_review", "vn-hse-engineer", "H01", "Dẫn dòng có xác nhận kiểm lại và đóng việc của đúng khu."),
                    ("site_shift_review", "vn-site-manager", "CA-B-01", "Ghép ba sổ nguồn, kiểm phiếu giao mặt bằng MB-T04-B."),
                    ("schedule_optimize", "vn-planning-engineer", UID, "Chặn ô T04-B chưa bàn giao và so quân số từng ca của hai mũi."),
                    ("project_schedule_import", "vn-planning-engineer", UID, "Nhập mã TaskUID và mốc cơ sở ngày 28/07."),
                    ("progress_quantity_track", "vn-planning-engineer", UID, "Nối nhật ký qua mã công việc, ngày, ca, khu và đơn vị diện tích."),
                    ("labor_capacity_review", "vn-planning-engineer", CREW, "Đối chiếu giờ công của bốn người trước khi tính năng suất."),
                    ("schedule_update_review", "vn-planning-engineer", UID, "Dùng đúng hai ca đã bố trí và năng suất đo được để dự báo mốc."),
                    ("project_controls_report", "vn-planning-engineer", UID, "So lịch trước và sau, giữ nguyên sản lượng thực tế và công việc còn lại."),
                )])


def run(review, *, trace=None):
    """Return two checked route summaries using the caller's review implementation."""
    return [_route3(trace(3, review) if trace else review),
            _route4(trace(4, review) if trace else review)]
