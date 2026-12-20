"""Synthetic black-box inputs for the six site and design roles."""
from copy import deepcopy


def _case(expected, prefix="sd", **sources):
    args = {k + "_id": prefix + "-" + k.replace("_", "-") for k in sources}
    assets = {args[k + "_id"]: dict(scope="B-demo", revision="R2", rows=deepcopy(v))
              for k, v in sources.items()}
    for asset in assets.values():
        if any(isinstance(row.get("z"), str) for row in asset["rows"]):
            asset["number_format"] = dict(decimal=".", thousands=None)
    return dict(args=args, assets=assets, expect=expected)


def _survey(built):
    observed, control, transform, tolerance = [], [], [], []
    frame = dict(axes="XYZ", crs="Local-B", datum="D1", benchmark="M01")
    for survey in (["HC"] if built else ["D1", "D2"]):
        transform.append(dict(**frame, survey_id=survey, source="HT-01", confirmed=True,
                              kind="identity", compare_axes="XYZ" if built else "Z",
                              fit_points=["M01"], adjustment="BS-01"))
        for axis in ("XYZ" if built else "Z"):
            tolerance.append(dict(survey_id=survey, source="DEMO-TOL-R1", axis=axis, unit="mm",
                                  limit=5 if built else 10, inclusive=True))
    if built:
        for code in ("P7", "P8"):
            control.append(dict(**frame, point_id=code, survey_id="HC", zone="Sân", unit="mm",
                                x=1000, y=2000, z=3000))
        observed.append(dict(control[0], x=1003, y=1998, z=3001))
    else:
        for i, z in enumerate(("30.000", "30.005", "29.990", "30.012", "30.001"), 1):
            row = dict(**frame, point_id=f"P{i:02}", survey_id="D2" if i == 5 else "D1",
                       zone="Sân đông" if i == 5 else "Sân tây", unit="m", x=100 + i, y=200 + i, z="30.000")
            control.append(row)
            observed.append(dict(row, z=z, datum="" if i == 5 else "D1"))
    case = _case(dict(points=2 if built else 5, matched=1 if built else 3, differences=0 if built else 1,
                      unresolved=1, blocked_surveys=0 if built else 1),
                 prefix="sd-hc" if built else "sd-ks",
                 observed=observed, control=control, transform=transform, tolerance=tolerance)
    case["args"]["mode"] = "as_built" if built else "control"
    return case


def as_built_case():
    return _survey(True)


def _geo():
    logs, samples, lab, usage = [], [], [], []
    for i in (1, 2, 3):
        logs.append(dict(hole=f"HK-{i:02}", layer=f"L{i}", collar_m=13, from_m=0, to_m=10))
    for i, value in enumerate([16, 18, 20, 22, 15, 17], 1):
        hole = 1 if i <= 4 else i - 3
        specimen = dict(hole=f"HK-{hole:02}", sample_id=f"M{i:02}" if i <= 4 else "M07",
                        from_m=i, to_m=i + 1)
        samples.append(specimen)
        record = dict(**specimen, indicator="w", unit="%", condition="TN", method="PP01",
                      value=value, report_id=f"TN{i}", issue="A")
        lab.append(dict(record, stage="previous" if i == 2 else "current"))
        if i == 2:
            lab.append(dict(record, value="19.5", stage="current", replaces="TN2", report_id="TN2B", issue="B"))
        for table in (["B01", "B03"] if i == 2 else [f"T{i}"]):
            usage.append(dict(record, table=table, layer=f"L{hole}"))
    return _case(dict(duplicate_codes=1, affected_tables=4, changed_results=1, unresolved=3, matched=3),
                 boreholes=logs, samples=samples, lab_reports=lab, usage=usage)


def _rooms():
    base = dict(level="L3", purpose="Văn phòng", method="Thông thủy")
    original = dict(**base, room_id="P301", issue="A", area_m2=30)
    new = [dict(**base, room_id=code, issue="B", area_m2=area) for code, area in (("P301A", 12), ("P301B", 18))]
    plans = [dict(original, phase="before", sheet="A-301A", closed=True)]
    plans += [dict(row, phase="after", sheet="A-301B", closed=True) for row in new]
    change = dict(level="L3", from_rooms=["P301"], to_rooms=["P301A", "P301B"], ticket="PC01",
                  confirmed=True, from_issue="A", to_issue="B")
    return _case(dict(changes=1, stale_codes=1, delta_m2=0, matched=1, differences=1), brief=new, plans=plans,
                 room_schedule=new + [dict(original, issue="B")], changes=[change])


def _finishes():
    specs, drawings, approvals, measured = [], [], [], []
    for item, qty in (("T01", 70), ("T02", 18), ("T03", 12), ("V01", 8)):
        key = dict(level="L3", room_id="P301A", item=item, issue="B",
                   surface="Vách" if item == "V01" else "Trần")
        spec = dict(**key, material="VL07", sample_id="S07", thickness_mm=12)
        specs.append(dict(spec, unit="m²", plan_qty=qty, as_of="2026-07-01", needs_mep=False))
        drawings.append(dict(spec, sheet="I-307"))
        approvals.append(dict(spec, material="VL09" if item == "V01" else "VL07",
                              ticket="PD-" + item, status="approved", valid_from="2026-01-01",
                              valid_until="2026-06-30" if item == "T02" else "2026-12-31"))
        measured.append(dict(key, quantity=None if item == "T03" else qty, unit="m²"))
    return _case(dict(ready_m2=70, ready_pieces=0, on_hold=3, matched=1, differences=1, unresolved=2),
                 finishes=specs, drawings=drawings, approvals=approvals, measurements=measured)


def landscape_case(plant=True):
    survey, grading, details = [], [], []
    for i in range(1, 17 if plant else 5):
        base = dict(point_id=("CT" if plant else "C") + f"{i:02}", zone="Sân", datum="D1",
                    benchmark="M01", unit="m")
        survey.append(dict(base, x_m=i, y_m=3, z=4))
        item = dict(base, kind="plant" if plant else "door")
        if plant:
            item.update(tree_id=f"T{i:02}", material="Cây A")
        details.append(dict(item, sheet="LC-01", confirmed=True, z=f"5.{i-1}00" if not plant else 5))
        plan = dict(item, sheet="LC-02", z=5 if plant else ["5.000", "5.105", "5.212", "5.320"][i - 1])
        if plant:
            plan.update(utility_ref="HT-01", utility_state="pending" if i in (5, 6) else "clear",
                        quantity=1, quantity_unit="cây")
        grading.append(plan)
    tolerance = [dict(zone="Sân", axis="Z", limit=15, inclusive=True, unit="mm", source="DEMO-LC")]
    return _case(dict(trees=14 if plant else 0, matched=14 if plant else 3, unresolved=2 if plant else 0,
                      differences=0 if plant else 1), prefix="sd-tree" if plant else "sd-door",
                 survey=survey, grading=grading, details=details,
                 tolerance=tolerance)


def layout_case():
    brief = [dict(room=room, min_m2=6, target_m2=9) for room in ("A", "B", "C")]
    rules = dict(source="NV-01", required_pairs=[["A", "B"]], preferred_pairs=[["B", "C"]],
                 min_clear_m=1, target_clear_m=2, weights=dict(area=50, adjacency=25, circulation=25))
    spaces = []
    for code, xs, clearance in (("PA1", (0, 3, 6), 2), ("PA2", (2, 5, 8), 2),
                                ("PA3", (0, 3, 8), 1), ("PA4", (0, 4, 7), 2), ("PA5", (0, 3, 6), None)):
        sketch = [dict(room=room, x_m=x, y_m=0, width_m=3, height_m=3) for room, x in zip("ABC", xs)]
        spaces.append(dict(layout_id=code, sketch=sketch, clear_m=clearance, clear_source="KT-" + code))
    return _case(dict(feasible=3, rejected=1), prefix="sd-pa", spaces=spaces, brief=brief, constraints=[rules])


def cases():
    return {"survey_point_compare": _survey(False), "geo_sample_trace": _geo(),
            "design_room_reconcile": _rooms(), "design_finish_reconcile": _finishes(),
            "landscape_interface_review": landscape_case()}
