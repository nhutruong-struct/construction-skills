"""Evaluate a rule denominator and reconcile a separate owner's asset register."""

from collections import Counter, defaultdict
from decimal import Decimal
import math

from servers.commercial_sources import day
from servers.site_design_data import text
from servers.storage import check, encode, valid_id


_R34 = {
    "rules": "rule_id rule_revision class_revision kind selector tests current issued_on approved source",
    "objects": "object_id kind type_id level room serial source",
    "classifications": "object_id class_revision classification verified source",
    "properties": "object_id type_id level class_revision instance type source",
    "exceptions": "object_id rule_id rule_revision field approved approved_by issued_on expires_on source",
}
_R35 = {
    "requirements": "requirement_id requirements_revision register_id register_revision package_id package_revision file_revision milestone criterion goal threshold_percent fields rule_id rule_revision approved approved_by issued_on source",
    "register": "asset_id register_id register_revision serial level room system_name issued_by independent source",
    "delivery": "asset_id requirement_id requirements_revision package_id package_revision file_revision milestone serial level room system_name fields source",
    "exceptions": "asset_id requirement_id requirements_revision field approved approved_by issued_on expires_on source",
    "rule_evidence": "asset_id serial level room rule_id rule_revision class_revision outcome project scope source",
}
_TYPES = {"text", "integer", "number", "boolean", "date"}
_CONTEXT = ("requirement_id", "requirements_revision", "package_id", "package_revision", "file_revision", "milestone")
_IDENTITY = ("serial", "level", "room", "system_name")


def _index(rows, *keys):
    grouped = defaultdict(list)
    for row in rows:
        values = tuple(row[key] for key in keys)
        if all(text(v) for v in values):
            grouped[values[0] if len(values) == 1 else values].append(row)
    return grouped


def _one(rows):
    return rows[0] if len(rows) == 1 else {}


def _distinct(rows):
    unique = {}
    for row in sorted(rows, key=lambda item: item["id"]):
        unique.setdefault(encode({k: v for k, v in row.items() if k != "id"}), row)
    return list(unique.values())


def _matches(a, b, fields):
    return bool(a and b) and all(text(a[k]) and a[k] == b[k] for k in fields)


def _number(value):
    return type(value) in (int, float) and -10**12 <= value <= 10**12 and math.isfinite(value)


def _value(value, kind):
    if kind == "text":
        return text(value)
    if kind == "integer":
        return type(value) is int and _number(value)
    if kind == "number":
        return _number(value)
    if kind == "boolean":
        return type(value) is bool
    if kind == "date":
        return day(value) is not None
    return False


def _approved(row, cutoff):
    issued = day(row.get("issued_on"))
    return bool(row.get("approved") is True and issued and issued <= cutoff and text(row.get("source")))


def _exception(rows, cutoff):
    item = _one(rows)
    expires = day(item.get("expires_on"))
    return item if (_approved(item, cutoff) and text(item.get("approved_by")) and expires and cutoff <= expires) else {}


def _links(*groups):
    pairs = dict.fromkeys((table, row["id"]) for table, rows in groups for row in rows)
    check(len(pairs) <= 500, "ASSET_REQUIREMENTS_SPLIT_SOURCES")
    return [list(x) for x in pairs]


def _percent(n, d):
    return round(100 * n / d, 6) if d else None


def _row(subject, rule, outcome, detail, recipient, links, **fields):
    return dict(subject=subject, rule=rule, outcome=outcome, detail=detail[:512], recipient=recipient,
                links=links, **fields)


def _tests(tests, scoped):
    fields = {"field", "kind", "unit"} | ({"level"} if scoped else set())
    check(isinstance(tests, list) and 0 < len(tests) <= 24, "ASSET_REQUIREMENTS_FIELDS")
    names = set()
    for test in tests:
        check(isinstance(test, dict) and set(test) == fields and text(test["field"])
              and isinstance(test["kind"], str) and test["kind"] in _TYPES
              and (test["unit"] is None or (test["kind"] in ("integer", "number") and text(test["unit"])))
              and (not scoped or test["level"] in ("instance", "type")), "ASSET_REQUIREMENTS_FIELDS")
        check(test["field"] not in names, "ASSET_REQUIREMENTS_FIELD_DUPLICATE")
        names.add(test["field"])


def _matches_value(fields, test):
    field = fields.get(test["field"]) if isinstance(fields, dict) else None
    return (isinstance(field, dict) and field.keys() == {"value", "unit"}
            and _value(field["value"], test["kind"]) and field["unit"] == test["unit"])


def _rule_config(rule, cutoff):
    check(_approved(rule, cutoff) and all(text(rule[k]) for k in ("rule_id", "rule_revision", "class_revision", "kind")),
          "ASSET_REQUIREMENTS_RULE_SOURCE")
    values = rule["selector"]
    check(isinstance(values, list) and 0 < len(values) <= 24 and all(text(x) for x in values)
          and len(set(values)) == len(values), "ASSET_REQUIREMENTS_SELECTOR")
    _tests(rule["tests"], scoped=True)


def _applicability(obj, classifications, rule):
    if not obj or not text(obj["source"]) or not text(obj["kind"]) or not text(obj["level"]) or not text(obj["room"]):
        return "undetermined"
    if obj["kind"] != rule["kind"]:
        return "outside"
    row = _one(classifications)
    if not row or row["verified"] is not True or not text(row["source"]) or not text(row["classification"]):
        return "undetermined"
    return "applies" if row["classification"] in rule["selector"] else "outside"


def _property_review(subject, obj, rules, group, exceptions, cutoff):
    prop = _one(group)
    if not _matches(prop, obj, ("type_id", "level")) or not text(prop["source"]):
        return "unknown", ["Thiếu hoặc trùng bản trích thuộc tính đúng đối tượng, cấp kiểu và tầng."], [], []
    errors, waived, refs = [], [], []
    for test in rules["tests"]:
        name = test["field"]
        source = prop[test["level"]]
        if _matches_value(source, test) and (name != "serial" or source[name]["value"] == obj["serial"]):
            continue
        options = exceptions[subject, rules["rule_id"], rules["rule_revision"], name]
        refs.extend(options)
        if name != "serial" and _exception(options, cutoff):
            waived.append(name)
        else:
            errors.append(name)
    return ("fail", ["Thiếu, sai cấp, kiểu dữ liệu hoặc đơn vị ở trường " + ", ".join(errors)], waived, refs) if errors else (
        "pass", ["Đạt kiểm dữ liệu. Ngoại lệ đã xác nhận cho " + ", ".join(waived)] if waived else [], waived, refs)


def _r34(header, tables, cutoff):
    active = _one([r for r in tables["rules"] if r["current"] is True])
    previous = [r for r in tables["rules"] if r["current"] is False]
    check(active and 1 <= len(tables["rules"]) <= 2 and len(tables["rules"]) == 1 + len(previous),
          "ASSET_REQUIREMENTS_RULE_AMBIGUOUS")
    others = _one(previous)
    for rule in tables["rules"]:
        _rule_config(rule, cutoff)
    check(not others or (others["rule_id"] == active["rule_id"] and others["rule_revision"] != active["rule_revision"]
                        and day(others["issued_on"]) < day(active["issued_on"])), "ASSET_REQUIREMENTS_RULE_SEQUENCE")
    objs = _index(tables["objects"], "object_id")
    classes = _index(tables["classifications"], "object_id", "class_revision")
    properties = _index(tables["properties"], "object_id", "class_revision")
    exceptions = _index(tables["exceptions"], "object_id", "rule_id", "rule_revision", "field")
    recipients = "Quản lý thư viện, nhóm dựng hình và BIM Manager"
    rows, assets = [], []
    for subject, group in sorted(objs.items()):
        obj = _one(group)
        current_classes = classes[subject, active["class_revision"]]
        old_classes = classes[subject, others["class_revision"]] if others else []
        state = _applicability(obj, current_classes, active)
        old_state = _applicability(obj, old_classes, others) if others else None
        prop, related, waived = [], [], []
        outcome, notes = "info", ["Đối tượng nằm ngoài bộ lọc phân loại của quy tắc."]
        if state == "undetermined":
            outcome, notes = "unknown", ["Thiếu hoặc trùng mã đối tượng và phân loại đã xác nhận."]
        if state == "applies":
            prop = properties[subject, active["class_revision"]]
            outcome, notes, waived, related = _property_review(subject, obj, active, prop, exceptions, cutoff)
        notes = notes or ["Đủ dữ liệu tại cấp quy tắc yêu cầu."]
        if old_state and old_state != state:
            notes.append("Phạm vi thay đổi theo điều kiện hoặc lần phân loại của phiên bản quy tắc.")
        refs = _links(("objects", group), ("rules", [active] + previous),
                      ("classifications", current_classes + old_classes), ("properties", prop), ("exceptions", related))
        rows.append(_row(subject, "rule_scope", outcome, " ".join(notes), recipients, refs, applicability=state,
                         previous_applicability=old_state, rule_id=active["rule_id"], rule_revision=active["rule_revision"],
                         class_revision=active["class_revision"], level=obj.get("level"), room=obj.get("room"),
                         waived=waived))
        serial = obj.get("serial")
        if outcome == "pass" and text(serial):
            assets.append(dict(id=obj["id"], asset_id=subject, serial=serial, level=obj["level"], room=obj["room"],
                               rule_id=active["rule_id"], rule_revision=active["rule_revision"],
                               class_revision=active["class_revision"], outcome=outcome, project=header["project"],
                               scope=header["scope"], source=_one(prop)["source"]))
    states = Counter(r["applicability"] for r in rows)
    checked = Counter(r["outcome"] for r in rows if r["applicability"] == "applies")
    previous_count = sum(r["previous_applicability"] == "applies" for r in rows) if others else None
    return dict(rows=rows, summary=dict(objects=len(rows), applies=states["applies"], outside=states["outside"],
                                      undetermined=states["undetermined"], passed=checked["pass"], failed=checked["fail"],
                                      unchecked=checked["unknown"], previous_applies=previous_count,
                                      rate_percent=_percent(checked["pass"], states["applies"])),
                data=dict(asset_evidence=assets, rule_revision=active["rule_revision"],
                          previous_rule_revision=others.get("rule_revision"),
                          changed_scope=[r["subject"] for r in rows if others and r["applicability"] != r["previous_applicability"]]))


def _requirements_config(req, cutoff):
    keys = (*_CONTEXT, "register_id", "register_revision", "goal", "criterion", "approved_by")
    target = req["threshold_percent"]
    check(_approved(req, cutoff) and all(text(req[k]) for k in keys) and _number(target) and 0 <= target <= 100
          and ((req["rule_id"] is None and req["rule_revision"] is None)
               or (text(req["rule_id"]) and text(req["rule_revision"]))), "ASSET_REQUIREMENTS_CRITERIA")
    _tests(req["fields"], scoped=False)


def _delivery_scope(row, req):
    return _matches(row, req, _CONTEXT) and text(row["source"])


def _asset_review(asset, group, req, proofs, allowances, header, cutoff):
    distinct = _distinct(group)
    delivery = _one(distinct)
    if not delivery:
        return "unknown", "Thiếu dòng giao hoặc có nhiều dòng giao mâu thuẫn cùng mã tài sản.", {}, [], []
    if not _delivery_scope(delivery, req) or not _matches(delivery, asset, _IDENTITY):
        return "fail", "Sai sê-ri, vị trí, gói, mốc hoặc lần sửa giao so với hồ sơ xác nhận.", delivery, [], []
    if req["rule_id"] is not None:
        proof = _one(proofs)
        if (not _matches(proof, asset, ("serial", "level", "room")) or not _matches(proof, req, ("rule_id", "rule_revision"))
                or not _matches(proof, header, ("project", "scope")) or proof["outcome"] != "pass"
                or not text(proof["class_revision"]) or not text(proof["source"])):
            return "unknown", "Chưa có kết quả quy tắc đủ căn cứ cho đúng tài sản, vị trí và phạm vi.", delivery, [], []
    missing, waived, refs = [], [], []
    for test in req["fields"]:
        if _matches_value(delivery["fields"], test):
            continue
        key = test["field"]
        options = allowances[asset["asset_id"], req["requirement_id"], req["requirements_revision"], key]
        refs.extend(options)
        if _exception(options, cutoff):
            waived.append(key)
        else:
            missing.append(key)
    if missing:
        return "fail", "Thiếu, sai kiểu hoặc đơn vị tại trường " + ", ".join(missing), delivery, waived, refs
    detail = "Đủ dữ liệu. Ngoại lệ được bên nhận xác nhận cho " + ", ".join(waived) if waived else "Dữ liệu khớp danh mục độc lập và yêu cầu."
    return "pass", detail, delivery, waived, refs


def _r35(header, tables, cutoff):
    req = _one(tables["requirements"])
    check(req, "ASSET_REQUIREMENTS_ONE_CRITERION")
    _requirements_config(req, cutoff)
    register = _index(tables["register"], "asset_id")
    serials = Counter(r["serial"].casefold() for r in tables["register"] if text(r["serial"]))
    recipient = "Đại diện chủ đầu tư và bộ phận vận hành"
    rows, assets = [], []
    valid_register = (bool(register) and all(len(group) == 1 for group in register.values()) and all(
        _matches(row, req, ("register_id", "register_revision")) and row["independent"] is True
        and all(text(row[k]) for k in (*_IDENTITY, "issued_by", "source")) and serials[row["serial"].casefold()] == 1
        for row in tables["register"]))
    if not valid_register:
        rows.append(_row(req["requirement_id"], "asset_coverage", "unknown", "Thiếu hoặc mâu thuẫn danh mục độc lập của bên nhận.",
                         recipient, _links(("requirements", [req]), ("register", tables["register"]))))
        return dict(rows=rows, summary=dict(register_assets=None, valid_assets=None, coverage_percent=None,
                                          threshold_percent=req["threshold_percent"], meets_threshold=None),
                    data=dict(assets=[], missing_assets=None))
    deliveries = _index(tables["delivery"], "asset_id")
    proofs = _index(tables["rule_evidence"], "asset_id")
    allowances = _index(tables["exceptions"], "asset_id", "requirement_id", "requirements_revision", "field")
    missing = []
    for key, entries in sorted(register.items()):
        asset = _one(entries)
        group = deliveries[key]
        evidence = proofs[key] if req["rule_id"] is not None else []
        outcome, message, delivery, waived, refs = _asset_review(asset, group, req, evidence, allowances, header, cutoff)
        locations = _links(("requirements", [req]), ("register", entries), ("delivery", group),
                           ("rule_evidence", evidence), ("exceptions", refs))
        identity = {k: asset[k] for k in _IDENTITY}
        context = {k: req[k] for k in _CONTEXT}
        rows.append(_row(key, "asset_coverage", outcome, message, recipient, locations, **identity, **context,
                         delivered_id=delivery.get("id"), waived=waived))
        if outcome != "pass":
            missing.append(key)
            continue
        assets.append(dict(asset_id=key, **identity, **context, space_name=identity["room"],
                           delivery_id=delivery["id"], source=delivery["source"]))
    rate = _percent(len(assets), len(register))
    meets = Decimal(100 * len(assets)) >= Decimal(str(req["threshold_percent"])) * len(register)
    return dict(rows=rows, summary=dict(register_assets=len(register), valid_assets=len(assets), coverage_percent=rate,
                                      threshold_percent=req["threshold_percent"], meets_threshold=meets,
                                      duplicate_delivery_rows=sum(len(deliveries[k])-len(_distinct(deliveries[k]))
                                                                  for k in register)),
                data=dict(assets=assets, missing_assets=missing, unexpected_asset_ids=sorted(set(deliveries)-set(register)),
                          requirement={k: req[k] for k in (*_CONTEXT, "goal", "criterion", "approved_by", "source")}))


def review(code, header, tables):
    spec = {"R34": _R34, "R35": _R35}.get(code)
    cutoff = day(header.get("as_of"))
    check(spec and isinstance(tables, dict) and spec.keys() == tables.keys() and cutoff
          and text(header.get("project")) and text(header.get("scope")), "ASSET_REQUIREMENTS_PACKAGE")
    for table, fields in spec.items():
        rows = tables[table]
        check(isinstance(rows, list) and len(rows) <= 256, "ASSET_REQUIREMENTS_SPLIT_SOURCES")
        seen = set()
        for row in rows:
            check(isinstance(row, dict) and {"id", *fields.split()} <= row.keys(), "ASSET_REQUIREMENTS_ROW")
            valid_id(row["id"])
            check(row["id"] not in seen, "ASSET_REQUIREMENTS_DUPLICATE_ID")
            check(all(text(row[key]) for key in ("asset_id", "object_id") if key in row), "ASSET_REQUIREMENTS_OBJECT_KEY")
            seen.add(row["id"])
    doc = (_r34 if code == "R34" else _r35)(header, tables, cutoff)
    check(doc["rows"], "ASSET_REQUIREMENTS_NO_OBJECTS")
    return doc
