"""Independent hand-checked coordination examples. Identifiers and dimensions are synthetic."""
from copy import deepcopy


def _job(prefix, expected, **tables):
    args, assets = {}, {}
    for name, records in tables.items():
        key = "dc-" + prefix + "-" + name.replace("_", "-")
        args[name + "_id"] = key
        revision = "A" if name == "before" else "B"
        assets[key] = dict(scope="Block-B", revision=revision, rows=deepcopy(records))
        if name == "control" and any(isinstance(row.get("x"), str) for row in records):
            assets[key]["number_format"] = dict(decimal=".", thousands=None)
    return dict(args=args, assets=assets, expect=expected)


def mep_case(air=False):
    diagram, schedule, model, rules = [], [], [], []
    if air:
        rules.append(dict(parameter="flow", source="QT-01", unit="L/s", confirmed=True, tolerance=0))
        for i, (v1, v2, v3) in enumerate(zip([50, 50, 60, 70], [180, 180, 216, 252], [180, 216, 216, 252]), 1):
            point = dict(system="SA1", equipment="AHU-03", point=f"D{i:02}", parameter="flow",
                         direction="supply", location=f"L2/{i}", issue="B")
            diagram.append(dict(point, sheet="M-201", value=v1, unit="L/s"))
            schedule.append(dict(point, value=v2, unit="m³/h"))
            model.append(dict(point, value=v3, unit="m³/h", element_id=f"UID-{i}"))
        expected = dict(open_items=1, matched=3, differences=1, unresolved=0)
    else:
        values = [
            ("P01", "power", "kW", 9, 11, "E-01"),
            ("P02", "voltage", "V", 380, 380, "E-02"),
            ("C01", "drain", "mm", 25, 32, "P-01"),
            ("O01", "opening", "mm", 450, 450, "S-03"),
            ("A01", "clearance", "mm", 900, 900, "A-03"),
        ]
        for point, parameter, unit, old, new, sheet in values:
            base = dict(system="HVAC-1", equipment="AHU-03", point=point, parameter=parameter,
                        direction="out" if parameter == "drain" else "in", location="Roof-3")
            if parameter in ("power", "voltage"):
                base.update(panel="DB-3", circuit="C12")
            changed = old != new
            diagram.append(dict(base, sheet=sheet, issue="A" if changed else "B",
                                manufacturer="H1" if changed else "H2", unit=unit, value=old))
            schedule.append(dict(base, issue="B", manufacturer="H2", unit=unit, value=new, vendor_ref="CAT-2"))
            model.append(dict(base, issue="B", manufacturer="H2", unit=unit, value=new, element_id="AHU-03-UID"))
            rules.append(dict(parameter=parameter, source="QT-02", unit=unit, confirmed=True, tolerance=0))
        expected = dict(open_items=2, matched=3, differences=0, unresolved=2)
    return _job("air" if air else "ahu", expected, schematic=diagram, schedule=schedule, model_extract=model,
                unit_rules=rules)


def change_case(lights=False):
    count = 6 if lights else 18
    ids = [("L" if lights else "D") + f"{i:02}" for i in range(1, count + 1)]
    targets = ids[:4] if lights else ids[:3]
    base = dict(document_id="RVT-B", before_revision="A", after_revision="B",
                ticket="T20" if lights else "A17", kind="move" if lights else "parameter")
    scope = dict(base, elements=ids, targets=targets, expected_count=count, crs="Local", group="L2")
    if not lights:
        scope.update(parameter="Width", value_unit="mm")
    before, after, tickets = [], [], []
    for i, code in enumerate(ids, 1):
        item = dict(document_id="RVT-B", element_id=code, group="L2", crs="Local", axes="XYZ", level="L2",
                    host="C-01" if lights else "W-01", type_id="LT1" if lights else "DT1",
                    family="Light" if lights else "Door", x=i * 1000, y=2000, z=3000, unit="mm", complete=True)
        ticket = dict(base, element_id=code, confirmed=True)
        if lights:
            after.append(dict(item, x=item["x"] + [150, 150, 150, 130, 0, 0][i - 1]))
            ticket.update(dx_mm=150, dy_mm=0, dz_mm=0)
        else:
            item.update(parameter="Width", binding="instance", value=900, value_unit="mm")
            after.append(dict(item, value=950 if code in targets else 900))
            ticket.update(parameter="Width", binding="instance", value=950, value_unit="mm")
        before.append(item)
        if code in targets:
            tickets.append(ticket)
    expected = dict(target_changed=len(targets), outside_changed=0, outside_unchanged=count-len(targets),
                    differences=1 if lights else 0, complete=True, verified=not lights)
    return _job("light" if lights else "door", expected, ticket=tickets, before=before, after=after, scope=[scope])


def federation_case(offset=False):
    manifest, controls = [], []
    frame = dict(crs="Local", axes="XYZ", datum="M-0", unit="m")
    for i in range(1, 4):
        controls.append(dict(frame, model_id="REF", point_id=f"M{i:02}", x=110 + 10*i, y=200, z=0,
                             limit_mm=10, source="KS-demo", independent=True))
    for code, discipline in (("ARC", "Kiến trúc"), ("STR", "Kết cấu"), ("MEP", "Ống")):
        present = code != "MEP" or offset
        manifest.append(dict(frame, model_id=code, discipline=discipline, owner="Chủ trì " + discipline,
                             present=present, revision="B" if present else "", expected_revision="B",
                             points=["M01", "M02", "M03"]))
        if present:
            for i in range(1, 4):
                x = "140.030" if code == "MEP" and i == 3 else 110 + 10*i
                controls.append(dict(frame, model_id=code, revision="B", point_id=f"M{i:02}", x=x, y=200, z=0))
    test = dict(test_id="T-01", model_a="STR", model_b="MEP", zone="L2", selection="S1",
                owner="Điều phối BIM")
    matrix = [dict(test, revision_a="B", revision_b="B", run_id="W31", complete=True, clashes=0)]
    issues = [dict(test, issue_id=f"BCF-{i:02}", run_id="W30") for i in range(1, 9)]
    expected = dict(models=3, models_ready=2, missing_models=0 if offset else 1, pairs_ready=0, issues_on_hold=8)
    return _job("offset" if offset else "pipes", expected, manifest=manifest, control=controls,
                clash_matrix=matrix, previous_scope=issues)


def options_case():
    grid = [dict(span_id="S1", axis_a="A", axis_b="B", length=6000, unit="mm", source="GRID-B"),
            dict(span_id="S2", axis_a="B", axis_b="C", length=7, unit="m", source="GRID-B")]
    basis = [dict(option_id=code, system=system, material=material, span_ids=["S1", "S2"],
                  load_cases=["Q1"], assumed_by="KS-DEMO", approved_by="CT-DEMO", approved=True,
                  source="BK-01", grid_revision="B", loads_revision="B",
                  assumptions=["Lưới trục bản B", "Tải do người lập cung cấp"],
                  not_checked=["Nội lực", "Ổn định", "Liên kết"])
             for code, system, material in (("PA1", "Khung 1", "VL1"), ("PA2", "Khung 2", "VL2"))]
    loads = [dict(span_id=code, load_case="Q1", value=value, unit="kN/m²", direction="Z xuống",
                  source="LOAD-DEMO", confirmed=True) for code, value in (("S1", 3), ("S2", 4))]
    return _job("structure", {}, grid=grid, basis=basis, loads=loads)


def cases():
    return {"mep_connection_reconcile": mep_case(), "revit_change_reconcile": change_case(),
            "bim_federation_preflight": federation_case()}
