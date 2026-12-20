"""Read-only checks of survey points, ground interfaces and design registers."""
from collections import Counter
from decimal import Decimal

from servers.onboarding_schema import obj, pick, string
from servers.site_design_campaign import campaign_evidence, date_value, read_campaign
from servers.site_design_data import finding, groups, no, number, pack, references, registers, single, text, yes
from servers.site_design_records import finishes, geotech, rooms
from servers.site_design_layouts import rank_layouts
from servers.storage import check


def _mm(value, unit):
    n = number(value, canonical=True)
    if n is None or unit not in ("mm", "m"):
        return None
    return n * (1000 if unit == "m" else 1)


def _status(deltas, axes, rules, group):
    decisions, evidence = [], []
    for axis in axes:
        candidates = rules.get((group, axis), [])
        rule = single(candidates)
        limit = _mm(rule.get("limit"), rule.get("unit"))
        if (limit is None or limit < 0 or not text(rule.get("source"))
                or not (yes(rule.get("inclusive")) or no(rule.get("inclusive")))):
            return "unknown", f"Thiếu hoặc trùng căn cứ dung sai {axis}", references(candidates)
        inclusive = yes(rule["inclusive"])
        delta = abs(deltas[axis])
        decisions.append(delta <= limit if inclusive else delta < limit)
        evidence.append(f'{rule["source"]} {rule["_ref"]} |Δ{axis}| {"≤" if inclusive else "<"} {limit} mm')
    return ("pass" if all(decisions) else "fail",
            "Trong dung sai đã khai" if all(decisions) else "Vượt dung sai, đề nghị kiểm lại điểm đo",
            " · ".join(evidence))


def _survey(data, mode, *, campaign=None, campaign_declared=False):
    actual, control = [groups(data[k], "survey_id", "point_id") for k in ("observed", "control")]
    transforms = groups(data["transform"], "survey_id")
    rules = groups(data["tolerance"], "survey_id", "axis")
    control_mode = mode == "control"
    recipient = ("Chủ nhiệm khảo sát" if control_mode else "Tổ trưởng trắc đạc và kỹ sư thi công")
    blocked = set()
    for r in data["observed"] + data["control"]:
        survey = r["survey_id"]
        tr = single(transforms.get((survey,), []))
        if (r.get("axes") != "XYZ" or r.get("unit") not in ("m", "mm")
                or any(not text(r.get(k)) or r[k] != tr.get(k) for k in ("benchmark", "crs", "datum", "axes"))):
            blocked.add(survey)
    rows = []
    for survey, point in sorted(set(actual) | set(control)):
        a = actual.get((survey, point), [])
        b = control.get((survey, point), [])
        tr = single(transforms.get((survey,), []))
        axes = tr.get("compare_axes")
        fit = tr.get("fit_points")
        reason = ""
        if survey in blocked:
            reason = "Kiểm lại hệ tọa độ, hệ cao độ, thứ tự trục XYZ, đơn vị hoặc mốc của đợt đo"
        elif (not yes(tr.get("confirmed")) or tr.get("kind") != "identity" or not text(tr.get("source"))
              or axes not in ("X", "Y", "Z", "XY", "XZ", "YZ", "XYZ")):
            reason = "Thiếu quy ước chuyển hệ đã xác nhận hoặc phạm vi trục cần kiểm"
        elif control_mode and (not text(tr.get("adjustment")) or not isinstance(fit, list)
                               or not all(text(k) for k in fit) or point in fit):
            reason = "Thiếu báo cáo bình sai hoặc điểm chưa độc lập với tập xác lập phép chuyển"
        elif len(a) > 1 or len(b) > 1:
            reason = "Trùng mã điểm trong đợt đo, giữ các dòng để kiểm lại"
        elif not a or not b:
            reason = "Thiếu điểm thực đo hoặc điểm đối chứng, đề nghị bổ sung"
        elif not text(a[0].get("zone")) or a[0]["zone"] != b[0].get("zone"):
            reason = "Thiếu hoặc sai khu vực đo"

        # Retain each source of a duplicate without multiplying unmatched pairs.
        for i in range(max(len(a), len(b))):
            measured = a[i] if i < len(a) else {}
            expected = b[i] if i < len(b) else {}
            values = {axis: (_mm(measured.get(axis.lower()), measured.get("unit")),
                             _mm(expected.get(axis.lower()), expected.get("unit"))) for axis in "XYZ"}
            deltas = {}
            outcome, detail, tolerance = "unknown", reason, ""
            if not reason:
                if any(None in pair for pair in values.values()):
                    detail = "Thiếu tọa độ XYZ, đưa vào danh sách đo lại"
                else:
                    deltas = {axis: x - y for axis, (x, y) in values.items()}
                    outcome, detail, tolerance = _status(deltas, axes, rules, survey)
                    offsets = ", ".join(f"Δ{k} {deltas[k].normalize():+f}" for k in "XYZ")
                    detail = f"{offsets} mm · {detail}"
            evidence = {}
            if mode == "as_built":
                coordinate_outcome = outcome
                state, campaign_detail, locators, recorded = campaign_evidence(campaign, measured, survey, point)
                claimed = campaign_declared or any(k in measured for k in ("station", "date"))
                if claimed and state != "verified":
                    if outcome == "pass":
                        outcome = "unknown"
                    detail = f"{detail} · {campaign_detail}"
                evidence = dict(coordinate_outcome=coordinate_outcome, campaign_state=state,
                                campaign_detail=campaign_detail, campaign_source=" | ".join(locators),
                                observed_station=measured.get("station"), observed_date=date_value(measured.get("date")),
                                campaign_station=recorded.get("station"), campaign_date=recorded.get("date"),
                                handoff_ready=coordinate_outcome == "pass" and state == "verified")
            zone = (measured or expected).get("zone")
            detail = f'{survey} · {zone if text(zone) else "Chưa rõ khu"} · {detail}'
            row = finding(point, "survey_point", outcome, detail, recipient, mode=mode,
                          survey_id=survey, zone=(measured or expected).get("zone"),
                          benchmark=(measured or expected).get("benchmark"),
                          control=expected.get("_ref"), observation=measured.get("_ref"),
                          transform=tr.get("_ref"), basis=tr.get("source"), tolerance=tolerance,
                          observed_unit=measured.get("unit"), control_unit=expected.get("unit"), **evidence)
            for axis in "XYZ":
                row["observed_" + axis.lower()] = measured.get(axis.lower())
                row["control_" + axis.lower()] = expected.get(axis.lower())
                row["d" + axis.lower() + "_mm"] = float(deltas[axis]) if axis in deltas else None
            rows.append(row)
    result = pack(rows, blocked_surveys=len(blocked), points=len(set(actual) | set(control)))
    if mode == "as_built":
        result["summary"].update(coordinate_matched=sum(r.get("coordinate_outcome") == "pass" for r in rows),
                                 handoff_ready_points=sum(r.get("handoff_ready", False) for r in rows))
    return result


def _landscape(data):
    sources = [groups(data[k], "zone", "point_id") for k in ("survey", "grading", "details")]
    rules = groups(data["tolerance"], "zone", "axis")
    trees = Counter((r["zone"], r["tree_id"]) for r in data["grading"]
                    if r.get("kind") == "plant" and text(r.get("tree_id")))
    frames = {}
    for source in sources:
        for (zone, _), records in source.items():
            for r in records:
                ref = (r.get("datum"), r.get("benchmark"))
                if not all(text(v) for v in ref) or frames.setdefault(zone, ref) != ref:
                    frames[zone] = None
    rows = []
    totals = {"cây": Decimal(0), "m": Decimal(0), "m²": Decimal(0)}
    for zone, point in sorted(set().union(*sources)):
        records = [s.get((zone, point), []) for s in sources]
        ground, plan, detail = map(single, records)
        all_rows = [r for source in records for r in source]
        elevations = [_mm(r.get("z"), r.get("unit")) for r in (ground, plan, detail)]
        kind = plan.get("kind")
        qty, unit = number(plan.get("quantity")), plan.get("quantity_unit")
        status, delta, tolerance = "unknown", None, ""
        recipient = "Kiến trúc và hạ tầng"
        if not frames.get(zone):
            reason = "Khác hoặc thiếu mốc, hệ cao độ trong khu vực"
        elif not all((ground, plan, detail)) or None in elevations:
            reason = "Thiếu cao độ, thiếu nguồn hoặc trùng mã điểm"
        elif (not text(plan.get("sheet")) or not text(detail.get("sheet")) or not yes(detail.get("confirmed"))
              or kind not in ("door", "paving", "drain", "plant") or kind != detail.get("kind")):
            reason = "Thiếu tờ mặt cắt hoặc chi tiết xác nhận tại vị trí"
        elif kind == "plant" and (not text(plan.get("tree_id")) or plan["tree_id"] != detail.get("tree_id")
                                  or trees[(zone, plan["tree_id"])] != 1
                                  or not text(plan.get("utility_ref")) or plan.get("utility_state") != "clear"
                                  or any(number(ground.get(k)) is None for k in ("x_m", "y_m"))):
            reason = "Kiểm mã cây, tọa độ hố trồng hoặc tuyến ngầm tại vị trí"
            recipient = "Hạ tầng và chủ trì cảnh quan"
        elif (kind == "plant" or unit or qty is not None) and (
                unit not in ("m", "m²", "cây") or qty is None or qty < 0
                or not text(plan.get("material")) or plan["material"] != detail.get("material")
                or (kind == "plant" and (unit != "cây" or qty != 1)) or (kind != "plant" and unit == "cây")):
            reason = "Kiểm vật liệu, đơn vị và số lượng theo chi tiết"
        else:
            delta = elevations[1] - elevations[2]
            status, reason, tolerance = _status({"Z": delta}, "Z", rules, zone)
            reason = f"ΔZ {delta.normalize():+f} mm · {reason}"
            if status == "pass":
                recipient = "QS và vận hành"
                if qty is not None:
                    totals[unit] += qty
        rows.append(finding(point, "landscape_point", status, reason, recipient, zone=zone,
                            sources=references(all_rows), sheet=detail.get("sheet"), kind=kind,
                            benchmark=plan.get("benchmark"), datum=plan.get("datum"),
                            ground_z=ground.get("z"), ground_unit=ground.get("unit"),
                            grading_z=plan.get("z"), grading_unit=plan.get("unit"),
                            detail_z=detail.get("z"), detail_unit=detail.get("unit"),
                            dz_mm=float(delta) if delta is not None else None, tolerance=tolerance,
                            tree_id=plan.get("tree_id"), material=plan.get("material"), quantity=plan.get("quantity"),
                            quantity_unit=unit, utility=plan.get("utility_ref")))
    return pack(rows, trees=int(totals["cây"]), length_m=float(totals["m"]), area_m2=float(totals["m²"]))


_TOOLS = {
    "survey_point_compare": ("Compare independent survey control points or as-built coordinates.",
                             ("observed", "control", "transform", "tolerance"), _survey),
    "geo_sample_trace": ("Trace sample identities, replacement lab results and affected tables.",
                         ("boreholes", "samples", "lab_reports", "usage"), geotech),
    "design_room_reconcile": ("Compare room use, splits, areas and retired room codes.",
                              ("brief", "plans", "room_schedule", "changes"), rooms),
    "design_finish_reconcile": ("Match finishes, drawings, samples and measured quantities.",
                                ("finishes", "drawings", "approvals", "measurements"), finishes),
    "landscape_interface_review": ("Review interface elevations, planting pits and utility evidence.",
                                   ("survey", "grading", "details", "tolerance"), _landscape),
}

_INDEPENDENT = {
    _survey: ("observed", "control"),
    geotech: ("lab_reports", "usage"),
    rooms: ("brief", "plans", "room_schedule"),
    finishes: ("finishes", "drawings", "approvals", "measurements"),
    _landscape: ("survey", "grading", "details"),
}


def contracts():
    result = {}
    for name, (description, fields, handler) in _TOOLS.items():
        inputs = {key + "_id": string() for key in fields}
        if handler is _survey:
            inputs["mode"] = pick("control", "as_built")
        result[name] = "design", description, obj(**inputs)
    return result


def review(name, args, ctx):
    check(name in _TOOLS, "DESIGN_UNKNOWN_TOOL")
    _, names, handler = _TOOLS[name]
    as_built = handler is _survey and args.get("mode") == "as_built"
    headers = {} if as_built else None
    data = registers(args, ctx, names, independent=_INDEPENDENT[handler], headers=headers)
    if handler is _survey:
        check(args.get("mode") in ("control", "as_built"), "DESIGN_UNKNOWN_SURVEY_MODE")
        if as_built:
            observed = headers["observed"]
            campaign = read_campaign(ctx, args["observed_id"], observed)
            return handler(data, args["mode"], campaign=campaign, campaign_declared="campaign_id" in observed)
        return handler(data, args["mode"])
    return handler(data)
