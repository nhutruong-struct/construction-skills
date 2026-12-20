"""Independent wall classifications and an owner's 50-device pilot register."""

from copy import deepcopy


DAY0, DAY1 = "2026-07-10", "2026-07-20"


def _field(field, kind, unit=None, level=None):
    entry = dict(field=field, kind=kind, unit=unit)
    if level is not None:
        entry["level"] = level
    return entry


def _value(value, unit=None):
    return dict(value=value, unit=unit)


def _rule(rule_id, revision, kind, selector, tests, current=True, issued_on=DAY1):
    return dict(id=f"RULE-{revision}", rule_id=rule_id, rule_revision=revision, class_revision="CL01", kind=kind,
                selector=selector, tests=tests, current=current, issued_on=issued_on,
                approved=True, source=f"RULEBOOK-{revision}#3")


def _objects(rules, lines):
    tables = dict(rules=rules, objects=[], classifications=[], properties=[], exceptions=[])
    for key, kind, serial, level, room, category, fields in lines:
        type_id = f"TYPE-{key}"
        tables["objects"].append(dict(id=f"OBJ-{key}", object_id=key, kind=kind, serial=serial,
                                      type_id=type_id, level=level, room=room, source=f"REGISTER-{key}#1"))
        tables["classifications"].append(dict(id=f"CLASS-{key}", object_id=key, class_revision="CL01",
                                              classification=category, verified=True, source=f"CL01-{key}#1"))
        tables["properties"].append(dict(id=f"PROP-{key}", object_id=key, type_id=type_id, level=level,
                                         class_revision="CL01", instance=fields[0], type=fields[1], source=f"EXTRACT-{key}#3"))
    return tables


def _walls(full=False):
    tests = [_field("fire_rating", "integer", "min", "type")]
    previous = _rule("FIRE", "W01", "wall", ["fire"], tests, False, DAY0)
    active = _rule("FIRE", "W02", "wall", ["fire", "protected"], tests)
    lines = []
    for i in range(1, 13):
        category = "fire" if i <= 6 else "protected" if i == 7 else "non-rated"
        value = 60
        if full:
            category = None if i == 12 else category
            value = "60" if i == 5 else None if i == 6 else value
        lines.append((f"W{i:02}", "wall", None, "L1" if i < 8 else "L2", f"P{i:03}", category,
                      ({}, {"fire_rating": _value(value, "min")})))
    return _objects([previous, active], lines)


def wall_scope():
    """Seven applicable, four outside, one undetermined and five compliant walls."""
    return _walls(full=True)


def _wall_exercise():
    base = _walls()
    invalid, revised = deepcopy(base), deepcopy(base)
    invalid["properties"][4]["type"]["fire_rating"]["value"] = "60"
    revised["properties"][4]["type"]["fire_rating"]["value"] = 90
    revised["properties"][4]["source"] = "ISSUE-C-W05#3"
    good = {"summary.applies": 7, "summary.previous_applies": 6, "summary.outside": 5, "summary.passed": 7,
            "summary.rate_percent": 100, "rows.4.outcome": "pass", "data.changed_scope.0": "W07",
            "rows.7.outcome": "info"}
    bad = {**good, "summary.passed": 6, "summary.rate_percent": 85.714286, "rows.4.outcome": "fail"}
    return dict(key="W05", fault="W05 ghi số phút chống cháy dạng chuỗi ở cấp kiểu.",
                request="Xin quản lý thư viện kiểm và xuất lại thời gian chống cháy kiểu số nguyên cho W05.",
                change="Bản trích C xác nhận W05 có thời gian chống cháy 90 phút ở cấp kiểu.",
                base=(base, good), invalid=(invalid, bad), revised=(revised, good))


def _identity(n, file_revision):
    return dict(asset_id=f"EQ-{n:02}", serial=f"SN{n:02}", level="L1" if n == 1 else "L2",
                room=("P201" if file_revision == "V03" else "P101") if n == 1 else "P102",
                system_name="HVAC")


def _devices(file_revision):
    after = file_revision == "V03"
    required = [_field("serial", "text", level="instance")]
    previous = _rule("ASSET-MARK", "D02", "equipment", ["maintained"], required, not after, DAY0)
    rules = [previous, _rule("ASSET-MARK", "D03", "equipment", ["maintained"], required)] if after else [previous]
    lines = [(x["asset_id"], "equipment", x["serial"], x["level"], x["room"], "maintained", ({"serial": _value(x["serial"])}, {}))
             for x in (_identity(n, file_revision) for n in range(1, 51))]
    tables = _objects(rules, lines)
    tables["properties"][0]["source"] = f"EQ-01-{file_revision}#3"
    return tables


def _requirement(file_revision, linked):
    return dict(id="EIR-EQUIPMENT", requirement_id="EIR-EQ", requirements_revision="E02", register_id="OWNER-EQ",
                register_revision="REG-03" if file_revision == "V03" else "REG-02", package_id="P01", package_revision="R2",
                file_revision=file_revision, milestone="FM-PILOT", criterion="FM-95", goal="Chuẩn bị dữ liệu vận hành",
                threshold_percent=95, fields=[_field("manual", "text"), _field("installed_on", "date"),
                                              _field("capacity_kw", "number", "kW")],
                rule_id="ASSET-MARK" if linked else None,
                rule_revision=("D03" if file_revision == "V03" else "D02") if linked else None,
                issued_on=DAY0, approved=True, approved_by="Chủ đầu tư và bộ phận vận hành", source="EIR-2026#12")


def _receipts(file_revision, count, *, linked=False):
    requirement = _requirement(file_revision, linked)
    tables = dict(requirements=[requirement], register=[], delivery=[], exceptions=[], rule_evidence=[])
    context = {key: requirement[key] for key in ("requirement_id", "requirements_revision", "package_id",
                                                  "package_revision", "file_revision", "milestone")}
    for n in range(1, 51):
        identity = _identity(n, file_revision)
        key = identity["asset_id"]
        tables["register"].append(dict(identity, id=f"OWN-{key}", register_id=requirement["register_id"],
                                      register_revision=requirement["register_revision"], issued_by="Bên thuê", independent=True,
                                      source=f"{requirement['register_revision']}#{n+1}"))
        if n <= count:
            tables["delivery"].append(dict(identity, id=f"DEL-{key}", **context,
                                          fields={"manual": _value(f"OM-{n:02}"), "installed_on": _value("2026-07-05"),
                                                  "capacity_kw": _value(3.5, "kW")}, source=f"P01-{file_revision}#{n+1}"))
    return tables


def _asset_exercise():
    base = _receipts("V02", 50)
    invalid, revised = deepcopy(base), _receipts("V03", 50)
    invalid["delivery"][0]["room"] = "P201"
    good = {"summary.register_assets": 50, "summary.valid_assets": 50, "summary.coverage_percent": 100,
            "summary.meets_threshold": True, "rows.0.room": "P101", "rows.0.outcome": "pass", "rows.1.room": "P102"}
    bad = {**good, "summary.valid_assets": 49, "summary.coverage_percent": 98, "rows.0.outcome": "fail",
           "data.missing_assets.0": "EQ-01"}
    corrected = {**good, "rows.0.room": "P201", "rows.0.file_revision": "V03", "rows.1.serial": "SN02"}
    return dict(key="EQ-01", fault="Tệp V02 kê EQ-01 ở P201 trong khi danh mục độc lập REG-02 còn P101.",
                request="Xin đại diện chủ đầu tư xác nhận bảng chuyển phòng EQ-01/SN01 và bản giao nhận tương ứng.",
                change="REG-03 và P01/R2/V03 cùng xác nhận EQ-01 ở P201. EQ-02 vẫn ở P102 tầng L2.",
                base=(base, good), invalid=(invalid, bad), revised=(revised, corrected))


def cases():
    return {"R34": _wall_exercise(), "R35": _asset_exercise()}


def asset_change():
    """Pass R34 data.asset_evidence into R35 rule_evidence at each stage before running R35."""
    before = _receipts("V02", 47, linked=True)
    after = _receipts("V03", 48, linked=True)
    after["delivery"].append(dict(after["delivery"][0], id="DUP-EQ-01"))
    return {"before": {"R34": _devices("V02"), "R35": before}, "after": {"R34": _devices("V03"), "R35": after}}
