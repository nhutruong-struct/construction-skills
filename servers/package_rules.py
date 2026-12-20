"""Evaluate versioned BIM rules on explicit, object-level observations."""

from collections import Counter
from itertools import combinations
import re

from servers.onboarding_schema import obj, pick
from servers.package_common import (
    DAY, FLAG, KEY, NUMBER, REPORT_ROW, SOURCE, TEXT, Evidence, array, asset, document,
    group, nullable, overdue, row,
)


_TYPE = pick("text", "number", "integer", "boolean")
_SCALAR = {"anyOf": [{"type": "string", "maxLength": 240}, NUMBER, FLAG, {"type": "null"}]}
_FORMAT = pick("IFC2X3", "IFC4", "IFC4X3_ADD2", "REVIT")
_BINDING = pick("type", "instance", "property-set")
_META = dict(guid=nullable(TEXT), data_type=_TYPE, unit=TEXT, binding=_BINDING)
_RULE = obj(id=KEY, version=KEY, category=KEY, property=TEXT, **_META,
            test=pick("present", "nonblank", "allowed", "forbidden"),
            allowed=array(_SCALAR, 64, distinct=True), severity=pick("error", "warning"),
            source=SOURCE, owner=TEXT, due=nullable(DAY))
_EXCEPTION = obj(rule_id=KEY, rule_version=KEY, object_id=TEXT, reason=TEXT, owner=TEXT,
                 expires=DAY, source=SOURCE)
RULES = document("bim-rules-v1", revision=KEY, scope=KEY, rules=array(_RULE, 96, 1),
                 exceptions=array(_EXCEPTION))
_VERSION = dict(model_revision=KEY, rule_pack_revision=KEY, library_version=TEXT)
SCOPE = document("bim-rule-scope-v1", scope=KEY, model_id=KEY, model_revision=KEY, schema=_FORMAT,
                 as_of=DAY, complete=FLAG, previous=nullable(obj(**_VERSION)),
                 changed_families=array(TEXT, 128, distinct=True),
                 objects=array(obj(id=TEXT, category=KEY, family=nullable(TEXT)), 2048))
_CHECK = obj(rule_id=KEY, rule_version=KEY, object_id=TEXT,
             state=pick("observed", "missing", "unread"), property=TEXT,
             metadata=nullable(obj(**_META)), value=_SCALAR, source=SOURCE,
             report=nullable(REPORT_ROW))
RUN = document("bim-rule-observations-v1", scope=KEY, model_id=KEY, schema=_FORMAT,
               **_VERSION, checks=array(_CHECK, 8192))


_IFC_GUID = re.compile(r"[0-3][a-zA-Z0-9_$]{21}")


def _pair(item):
    return item["object_id"], item["rule_id"]


def _typed(value, kind):
    if kind == "number":
        return type(value) in (float, int)
    return type(value) is {"text": str, "integer": int, "boolean": bool}[kind]


def _matches(value, allowed, kind):
    return _typed(value, kind) and value in allowed


def _rule_issues(rules, evidence):
    issues = {}
    by_id = group(rules, lambda item: item["id"])
    for rule_id, definitions in by_id.items():
        if len(definitions) > 1:
            issues[rule_id] = "Trùng mã quy tắc trong cùng bộ."
            continue
        rule = definitions[0]
        if not evidence.source(rule["source"]):
            issues[rule_id] = "Thiếu hoặc sai dấu kiểm của căn cứ quy tắc."
        if (rule["test"] == "allowed") != bool(rule["allowed"]) or any(
            not _typed(value, rule["data_type"]) or (isinstance(value, str) and not value.strip())
            for value in rule["allowed"]
        ):
            issues[rule_id] = "Danh mục giá trị không phù hợp với phép kiểm hoặc kiểu dữ liệu."
    by_parameter = group(rules, lambda item: (item["category"], item["guid"] or item["property"],
                                              item["binding"]))
    for definitions in by_parameter.values():
        for a, b in combinations(definitions, 2):
            ta, tb = a["test"], b["test"]
            if a["id"] == b["id"] or ta == tb == "forbidden":
                continue
            conflict = ("forbidden" in (ta, tb) or a["unit"] != b["unit"]
                        or a["data_type"] != b["data_type"]
                        or (ta == tb == "allowed" and not set(a["allowed"]) & set(b["allowed"])))
            if conflict:
                issues[a["id"]] = f"Xung đột với quy tắc {b['id']} trên cùng tham số."
                issues[b["id"]] = f"Xung đột với quy tắc {a['id']} trên cùng tham số."
        allowed_rules = [rule for rule in definitions if rule["test"] == "allowed"]
        if len(allowed_rules) > 2 and not set.intersection(*(set(r["allowed"]) for r in allowed_rules)):
            for rule in allowed_rules:
                issues[rule["id"]] = "Không có giá trị chung thỏa mãn mọi danh mục cho phép của tham số."
    return issues


def _read_runs(ctx, keys, scope, version, label):
    checks, diagnostics = [], []
    for key in keys:
        try:
            run = asset(ctx, key, RUN)
        except ValueError:
            diagnostics.append(row(key, "RULE_RUN_INVALID", "unknown",
                                   "Thiếu báo cáo quan sát hoặc định dạng không hợp lệ.", stage=label))
            continue
        if (any(run[k] != scope[k] for k in ("scope", "model_id", "schema"))
                or version is None or any(run[k] != version[k] for k in _VERSION)):
            diagnostics.append(row(key, "RULE_RUN_BINDING", "unknown",
                                   "Sai phạm vi, schema, lần sửa mô hình, bộ quy tắc hoặc phiên bản thư viện.",
                                   stage=label, model_revision=run["model_revision"],
                                   rules_revision=run["rule_pack_revision"], library_version=run["library_version"]))
            continue
        checks.extend(dict(item, run_id=key, model_revision=run["model_revision"]) for item in run["checks"])
        if len(checks) > 8192:
            raise ValueError("PACKAGE_RULE_OBSERVATIONS_LIMIT")
    return group(checks, _pair), diagnostics


def _evaluate(rule, check, evidence):
    if check["rule_version"] != rule["version"] or check["property"] != rule["property"]:
        return "unknown", "Quan sát khác phiên bản quy tắc hoặc thuộc tính."
    if check["source"]["revision"] != check["model_revision"] or not evidence.source(check["source"]):
        return "unknown", "Nguồn quan sát thiếu, sai lần sửa mô hình hoặc sai dấu kiểm."
    if check["state"] == "unread":
        return "unknown", "Bản trích chưa xác nhận quan sát thuộc tính này."
    if check["state"] == "missing":
        if check["value"] is not None or check["metadata"] is not None:
            return "unknown", "Trạng thái thiếu mâu thuẫn với dữ liệu quan sát."
        return ("pass", "Thuộc tính cấm không có trong phạm vi đã đọc.") if rule["test"] == "forbidden" else (
            "fail", "Thiếu thuộc tính bắt buộc.")
    if check["metadata"] is None:
        return "unknown", "Thiếu GUID, kiểu, đơn vị hoặc cấp gán trong bản trích."
    if rule["guid"] is not None and check["metadata"]["guid"] is None:
        return "unknown", "Bản trích chỉ có tên hoặc chưa xác định GUID của tham số."
    for field, label in (("guid", "GUID"), ("data_type", "kiểu"), ("unit", "đơn vị"), ("binding", "cấp gán")):
        if (field != "guid" or rule["guid"] is not None) and check["metadata"][field] != rule[field]:
            return "fail", f"Sai {label} của thuộc tính."
    if rule["test"] == "forbidden":
        return "fail", "Có thuộc tính nằm trong danh sách cấm."
    if rule["test"] == "present":
        return "pass", "Có thuộc tính theo định nghĩa và cấp gán yêu cầu."
    value = check["value"]
    if value is None or (isinstance(value, str) and not value.strip()):
        return "fail", "Giá trị thuộc tính rỗng."
    if not _typed(value, rule["data_type"]):
        return "fail", "Giá trị không có kiểu dữ liệu được yêu cầu."
    if rule["test"] == "allowed" and not _matches(value, rule["allowed"], rule["data_type"]):
        return "fail", "Giá trị nằm ngoài danh mục dự án cho phép."
    return "pass", "Quan sát phù hợp với phép kiểm đã khai báo."


def _outcome(rule, checks, evidence):
    if len(checks) != 1:
        message = "Trùng quan sát cho cùng mã đối tượng và quy tắc." if checks else "Thiếu quan sát trong phạm vi."
        return "unknown", message
    check = checks[0]
    outcome, detail = _evaluate(rule, check, evidence)
    if check["report"] is not None:
        pointer = check["report"]
        native = evidence.report(pointer)
        if (pointer["subject"] != check["object_id"] or pointer["rule"] != rule["id"]
                or native is None or native["outcome"] != outcome):
            return "unknown", "Không tìm được dòng duy nhất khớp kết quả, đối tượng và quy tắc trong báo cáo."
    return outcome, detail


def _change(prior_rows, before, now):
    if not prior_rows:
        return "no_baseline"
    if before not in {"pass", "fail"} or now not in {"pass", "fail"}:
        return "unconfirmed"
    return {("fail", "fail"): "persisting_failure", ("pass", "fail"): "new_failure",
            ("fail", "pass"): "resolved_failure", ("pass", "pass"): "unchanged_pass"}[before, now]


def review(args, ctx):
    pack = asset(ctx, args["rules_id"], RULES)
    scope = asset(ctx, args["scope_id"], SCOPE)
    if pack["scope"] != scope["scope"]:
        raise ValueError("PACKAGE_RULE_SCOPE_MISMATCH")
    if set(args["current_report_ids"]) & set(args["previous_report_ids"]):
        raise ValueError("PACKAGE_RULE_RUN_REUSED_ACROSS_VERSIONS")
    evidence = Evidence(ctx)
    version = dict(model_revision=scope["model_revision"], rule_pack_revision=pack["revision"],
                   library_version=args["library_version"])
    current, current_notes = _read_runs(ctx, args["current_report_ids"], scope, version, "current")
    previous, previous_notes = _read_runs(ctx, args["previous_report_ids"], scope, scope["previous"], "previous")
    issue = _rule_issues(pack["rules"], evidence)
    rules = {item["id"]: item for item in pack["rules"]}
    by_category = group(pack["rules"], lambda item: item["category"])
    objects = group(scope["objects"], lambda item: item["id"])
    exceptions = group(pack["exceptions"], _pair)
    rows = [*current_notes, *previous_notes]
    outcomes, changes = Counter(), Counter()
    affected, checked_objects = set(), set()
    changed_families = set(scope["changed_families"])
    impacted = set()
    pairs = set()
    outside_objects = 0
    identity_issues = 0

    if not scope["complete"]:
        rows.append(row(scope["scope"], "RULE_SCOPE_INCOMPLETE", "unknown",
                        "Danh sách đối tượng chưa đầy đủ. Chỉ kiểm được phần tử đã kê."))
    for object_id, matches in objects.items():
        categories = {match["category"] for match in matches}
        ambiguous = len(matches) != 1 or (scope["schema"] != "REVIT" and not _IFC_GUID.fullmatch(object_id))
        if ambiguous:
            identity_issues += 1
            affected.add(object_id)
            rows.append(row(object_id, "RULE_IDENTITY", "unknown", "GlobalId hoặc mã phần tử bị trùng hay sai dạng."))
        family = matches[0]["family"]
        if not ambiguous and family in changed_families:
            impacted.add(object_id)
            affected.add(object_id)
            rows.append(row(object_id, "RULE_LIBRARY_IMPACT", "info", "Đối tượng dùng Family nằm trong danh sách đã đổi.",
                            family=family, library_version=args["library_version"]))
        applicable = sorted({rule["id"] for category in categories for rule in by_category[category]})
        if not applicable:
            outside_objects += 1
        for rule_id in applicable:
            rule = rules[rule_id]
            pair = (object_id, rule_id)
            pairs.add(pair)
            if len(pairs) > 8192:
                raise ValueError("PACKAGE_RULE_SCOPE_LIMIT")
            observations = current.get(pair, [])
            if ambiguous or rule_id in issue:
                state, detail = "unknown", issue.get(rule_id, "Không xác định được đối tượng duy nhất.")
            else:
                state, detail = _outcome(rule, observations, evidence)
            prior_rows = previous.get(pair, [])
            before = _outcome(rule, prior_rows, evidence)[0] if prior_rows and rule_id not in issue else None
            change = _change(prior_rows, before, state)
            changes[change] += 1
            exception_rows = exceptions.get(pair, [])
            exception = exception_rows[0] if len(exception_rows) == 1 else None
            exception_valid = bool(exception and exception["rule_version"] == rule["version"]
                                   and not overdue(exception["expires"], scope["as_of"])
                                   and evidence.source(exception["source"]))
            if exception_rows and not exception_valid:
                rows.append(row(object_id, "RULE_EXCEPTION_INVALID", "warning",
                                f"Không áp dụng ngoại lệ của {rule_id} vì trùng, hết hạn hoặc thiếu căn cứ.",
                                rule_id=rule_id))
            base_outcome = state
            if state in {"pass", "fail"}:
                checked_objects.add(object_id)
            if state == "fail" and exception_valid:
                state = "excepted"
                detail += f" Ngoại lệ có hiệu lực đến {exception['expires']}."
            outcomes[state] += 1
            if state != "pass" or change == "resolved_failure":
                affected.add(object_id)
            observed = observations[0] if len(observations) == 1 else None
            rows.append(row(object_id, rule_id, "warning" if state == "excepted" else state, detail,
                            state=state, base_outcome=base_outcome, previous_outcome=before, change=change,
                            model_id=scope["model_id"], model_revision=scope["model_revision"],
                            rule_pack_revision=pack["revision"], rule_version=rule["version"],
                            library_version=args["library_version"], family=family,
                            property=rule["property"], expected=rule["allowed"] or rule["test"],
                            actual=observed["value"] if observed else None, unit=rule["unit"],
                            severity=rule["severity"], owner=rule["owner"], due=rule["due"],
                            rule_source=rule["source"], source=observed["source"] if observed else None,
                            run_id=observed["run_id"] if observed else None,
                            report=observed["report"] if observed else None,
                            exception=exception if state == "excepted" else None))

    for rule_id, detail in issue.items():
        rows.append(row(rule_id, "RULE_DEFINITION", "unknown", detail))
    for rule_id, rule in rules.items():
        if not any(item["category"] == rule["category"] for item in scope["objects"]):
            rows.append(row(rule_id, "RULE_NO_APPLICABLE_OBJECT", "info", "Chưa có đối tượng thuộc nhóm áp dụng."))
    for pair in sorted(set(exceptions) - pairs):
        rows.append(row(pair[0], "RULE_EXCEPTION_OUTSIDE", "warning", "Ngoại lệ ngoài phạm vi đối tượng hoặc quy tắc.",
                        rule_id=pair[1]))
    for object_id, rule_id in sorted(set(current) - pairs):
        rows.append(row(object_id, "RULE_OUTSIDE_SCOPE", "warning", "Quan sát nằm ngoài phạm vi quy tắc đã kê.",
                        rule_id=rule_id))
    removed = 0
    for object_id, rule_id in sorted(set(previous) - pairs):
        if object_id not in objects and scope["complete"]:
            removed += 1
            affected.add(object_id)
            rows.append(row(object_id, "RULE_LEFT_SCOPE", "info", "Không còn trong phạm vi hiện tại đã kê đầy đủ.",
                            rule_id=rule_id, change="left_scope"))
        else:
            rows.append(row(object_id, "RULE_PRIOR_SCOPE", "unknown", "Phạm vi hoặc quy tắc thay đổi, cần đối chiếu lại.",
                            rule_id=rule_id, change="unconfirmed"))

    summary = dict(expected_objects=len(objects), checked_objects=len(checked_objects), outside_objects=outside_objects,
                   expected_checks=len(pairs), checked=outcomes["pass"] + outcomes["fail"] + outcomes["excepted"],
                   passed=outcomes["pass"], failed=outcomes["fail"], unknown=outcomes["unknown"],
                   excepted=outcomes["excepted"], identity_issues=identity_issues, invalid_rules=len(issue),
                   affected_objects=len(affected), new_failures=changes["new_failure"],
                   persisting_failures=changes["persisting_failure"], resolved_failures=changes["resolved_failure"],
                   left_scope_checks=removed, scope_complete=scope["complete"], library_impacted_objects=len(impacted),
                   invalid_current_runs=len(current_notes), invalid_previous_runs=len(previous_notes))
    if len(rows) > 20000:
        raise ValueError("REPORT_TOO_LARGE_SPLIT_SCOPE")
    return dict(rows=rows, summary=summary,
                data=dict(rule_pack=pack, affected_object_ids=sorted(affected), library_object_ids=sorted(impacted),
                          current_version=version, previous_version=scope["previous"],
                          regression_pairs=[dict(object_id=r["subject"], rule_id=r["rule"], change=r["change"])
                                            for r in rows if "base_outcome" in r]))
