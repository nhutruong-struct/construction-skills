"""Offline evidence checks on CSI table extracts. Never run an analysis or approve a design."""
from collections import Counter, defaultdict

from servers import table_numbers
from servers.csi_tables import (LIMIT, POSITION, PROFILES, RESULTS, dimension, import_data, label,
                                number, read_rows, scaled)
from servers.onboarding_schema import obj, pick, string
from servers.storage import check


def contracts():
    return {
        "csi_tables_import": ("design", "Read a mapped CSI analysis table extract and list unsupported rows.",
                              obj(product=pick(*PROFILES), version=string(), source_id=string(),
                                  mapping_id=string(), units_id=string(), analysis_revision=string(),
                                  scope_id=string())),
        "csi_model_audit": ("design", "Check analysis provenance, member sections and drawing revisions.",
                            obj(analysis_export_id=string(), drawing_register_id=string(),
                                member_map_id=string(), design_basis_id=string())),
        "csi_results_compare": ("design", "Compare matching result components from two analysis runs.",
                                obj(before_id=string(), after_id=string(), member_map_id=string(),
                                    comparison_id=string())),
        "structural_revision_reconcile": ("design", "Reconcile signed reactions with a receiving table.",
                                          obj(analysis_export_id=string(), receiving_table_id=string(),
                                              member_map_id=string(), comparison_id=string())),
    }


def _finding(subject, rule, outcome, detail, **extra):
    return dict(subject=subject, rule=rule, outcome=outcome, detail=detail[:512], **extra)


def _import(args, ctx):
    data = import_data(args, ctx)
    rows = []
    for r in data["records"]:
        outcome = ("warning" if r["kind"] == "warning" else "unknown") if r["issue"] else "pass"
        rows.append(_finding(r["member_id"] or r["ref"], "csi_table", outcome,
                             f'{r["ref"]} · {r["table"]} · {r["issue"] or "Đọc được dòng nguồn"}',
                             source=r["ref"], table=r["table"], revision=r["revision"],
                             element=r["element_id"], value=r["value"], unit=r["unit"]))
    summary = dict(imported=sum(r["outcome"] == "pass" for r in rows), tables=len(data["counts"]),
                   unresolved=sum(r["outcome"] != "pass" for r in rows))
    return dict(data=data, rows=rows, summary=summary)


def _export(ctx, key):
    # A registered JSON may be user-supplied. Replay the original table rather than trusting its values.
    payload = ctx.json(key)
    data = payload.get("data") if isinstance(payload, dict) else None
    check(isinstance(data, dict) and data.get("format") == "csi-extract-1", "CSI_EXPECTED_EXPORT")
    args = data.get("inputs")
    check(isinstance(args, dict) and set(args) == set(contracts()["csi_tables_import"][2]["required"]),
          "CSI_EXPORT_INPUTS")
    original = import_data(args, ctx)
    if ctx.kind(args["source_id"]) == "json":
        # JSON re-import can change whitespace or key ordering. Validate every row and metadata field.
        data = dict(data, source_sha256=original["source_sha256"])
    check(original == data, "CSI_EXPORT_CHANGED")
    return original


def _document(ctx, key, scope):
    doc = ctx.json(key)
    check(isinstance(doc, dict) and doc.get("scope_id") == scope, "CSI_SCOPE_MISMATCH")
    return doc


def _list(doc):
    rows = doc.get("rows")
    check(isinstance(rows, list) and len(rows) <= LIMIT and all(isinstance(r, dict) for r in rows),
          "CSI_EXPECTED_ROWS")
    return rows


def _member(row):
    return row.get("member_id", ""), row.get("element_id", "")


def _members(doc):
    candidates = defaultdict(list)
    for m in _list(doc):
        check(all(label(k) for k in _member(m)), "CSI_INVALID_MEMBER_MAP")
        candidates[_member(m)].append(m)
    return {key: group[0] for key, group in candidates.items()
            if len(group) == 1 and group[0].get("confirmed") is True
            and all(label(group[0].get(k)) for k in ("source", "bim_id", "mark"))}


def _audit(args, ctx, data, members):
    config = data["mapping"]
    scope = config["scope_id"]
    basis = _document(ctx, args["design_basis_id"], scope)
    drawings = _list(_document(ctx, args["drawing_register_id"], scope))
    rows = []
    revision = config["analysis_revision"]
    sections = defaultdict(list)
    available = set()
    result_keys = Counter()
    for r in data["records"]:
        key = _member(r)
        if r["kind"] in ("width", "thickness"):
            sections[key].append(r)
        if r["issue"] or key not in members:
            rows.append(_finding(r["member_id"] or r["ref"], "csi_record",
                                 "warning" if r["kind"] == "warning" else "unknown",
                                 r["issue"] or "Thiếu ánh xạ đã xác nhận cho cấu kiện và phần tử",
                                 source=r["ref"], value=r["value"]))
        elif r["kind"] in RESULTS:
            available.add((*key, r["combination"], r["component"]))
            result_keys[_result_key(r, key, r["combination"])] += 1

    for key, count in result_keys.items():
        if count > 1:
            rows.append(_finding(key[0], "csi_duplicate", "unknown",
                                 f"Trùng {count} dòng {key[3]} {key[4]} tại {key[6]}",
                                 source=data["inputs"]["source_id"], element=key[1]))

    mass = basis.get("mass_source")
    status = ("unknown" if not all(label(v) for v in (mass, config.get("mass_source"), basis.get("source")))
              else "pass" if mass == config["mass_source"] else "warning")
    rows.append(_finding(config["model_id"], "csi_mass", status,
                         {"pass": "Nguồn khối lượng trùng căn cứ", "warning": "Nguồn khối lượng thay đổi",
                          "unknown": "Thiếu căn cứ nguồn khối lượng"}[status],
                         expected=mass if label(mass) else "",
                         actual=config["mass_source"] if label(config.get("mass_source")) else "",
                         source=args["design_basis_id"]))
    expected = basis.get("required_results", [])
    check(isinstance(expected, list) and len(expected) <= LIMIT, "CSI_REQUIRED_RESULTS")
    for spec in expected:
        fields = ("member_id", "element_id", "combination", "component")
        check(isinstance(spec, dict) and all(label(spec.get(k)) for k in fields), "CSI_RESULT_KEY")
        if tuple(spec[k] for k in fields) not in available:
            rows.append(_finding(spec["member_id"], "csi_missing_result", "unknown",
                                 f'Thiếu kết quả {spec["combination"]} {spec["component"]} ở {revision}',
                                 source=args["design_basis_id"], element=spec["element_id"]))

    counts = Counter()
    for drawing in drawings:
        check(all(label(k) for k in _member(drawing)), "CSI_DRAWING_KEY")
        check(all(drawing.get(k) in (None, "") or label(drawing[k]) for k in ("sheet", "revision", "change")),
              "CSI_DRAWING_METADATA")
        counts[_member(drawing)] += 1
    for i, d in enumerate(drawings, 1):
        key = _member(d)
        m = members.get(key, {})
        ref = f'{args["drawing_register_id"]}#{i}'
        where = dict(drawing=ref, sheet=d.get("sheet", ""), member=key[0], element=key[1],
                     bim_id=m.get("bim_id", ""), drawing_revision=d.get("revision", ""),
                     analysis_revision=revision, change=d.get("change", ""))
        mark = m.get("mark", key[0])
        if (not m or counts[key] > 1 or d.get("bim_id") != m.get("bim_id")
                or not all(label(d.get(k)) for k in ("sheet", "revision"))):
            rows.append(_finding(mark, "csi_mapping", "unknown",
                                 "Thiếu hoặc trùng ánh xạ bản vẽ, BIM và phần tử phân tích", **where))
            continue
        same = revision == d["revision"]
        detail = (f'{d["sheet"]} · {revision} → {d["revision"]} · ' +
                  ("Cùng lần sửa" if same else
                   f'{d.get("change", "")} · Chưa có kết quả cùng lần sửa, đề nghị kỹ sư kiểm và tính lại'))
        rows.append(_finding(mark, "csi_revision", "pass" if same else "warning", detail, **where))
        candidates = sections[key]
        if len(candidates) != 1 or candidates[0]["issue"]:
            rows.append(_finding(mark, "csi_section", "unknown", "Thiếu hoặc trùng dòng tiết diện", **where))
            continue
        r = candidates[0]
        actual = scaled(r["value"], r["unit"], "mm", canonical=True)
        expected = scaled(d.get(r["kind"]), d.get("unit"), "mm")
        keys = [k for k in (*POSITION, "section", "material", "connection") if r.get(k) or d.get(k)]
        missing = [k for k in keys if not label(r.get(k)) or not label(d.get(k))]
        changed = [k for k in keys if r.get(k) != d.get(k)]
        if expected is None or expected <= 0 or missing:
            status, detail = "unknown", "Thiếu thông tin " + ", ".join(missing or ["kích thước"])
        elif expected != actual or changed:
            status, detail = "fail", "Khác " + ", ".join(changed + (["kích thước"] if expected != actual else []))
        else:
            status, detail = "pass", f'{r["value"]} {r["unit"]} = {d[r["kind"]]} {d["unit"]}'
        rows.append(_finding(mark, "csi_section", status, detail, source=r["ref"],
                             model_mm=float(actual), drawing_mm=float(expected) if expected is not None else None,
                             **where))
    for key, group in sections.items():
        if key not in counts:
            rows.append(_finding(key[0], "csi_drawing", "unknown", "Thiếu tờ đối chiếu tiết diện",
                                 source=group[0]["ref"]))
    if not drawings and not sections:
        rows.append(_finding(config["model_id"], "csi_drawing", "unknown", "Thiếu danh mục bản vẽ"))
    return dict(rows=rows, summary=dict(
        stale=sum(r["rule"] == "csi_revision" and r["outcome"] == "warning" for r in rows),
        sections_matched=sum(r["rule"] == "csi_section" and r["outcome"] == "pass" for r in rows),
        review_needed=sum(r["outcome"] != "pass" for r in rows)))


def _result_key(row, member, combo):
    location = tuple(row.get(k, "") for k in POSITION)
    return (*member, row["kind"], row.get("component"), combo, row.get("step"), row.get("station"), location)


def _pairs(left, right, members, combos, transfer):
    """Exact joins first. A single leftover on either side can explain a failed match, never authorize one."""
    groups = defaultdict(lambda: ([], []))
    for r in left:
        m = members.get(_member(r), {})
        key = (m.get("target_id"), m.get("target_element_id")) if transfer else _member(r)
        groups[_result_key(r, key, combos.get(r.get("combination")))][0].append(r)
    for r in right:
        groups[_result_key(r, _member(r), r.get("combination"))][1].append(r)
    leftovers = defaultdict(lambda: ([], []))
    for key, (a, b) in groups.items():
        if len(a) > 1 or len(b) > 1:
            for row in a:
                yield row, {}, "Khóa kết quả trùng, cần xác nhận từng phần tử"
            for row in b:
                yield {}, row, "Khóa kết quả trùng, cần xác nhận từng phần tử"
        elif a and b:
            yield a[0], b[0], ""
        else:
            leftovers[key[:4]][0].extend(a)
            leftovers[key[:4]][1].extend(b)
    for a, b in leftovers.values():
        if len(a) == len(b) == 1:
            source, destination = a[0], b[0]
            if combos.get(source.get("combination")) != destination.get("combination"):
                reason = "Khác hoặc thiếu ánh xạ tổ hợp"
            elif source.get("step") != destination.get("step"):
                reason = "Khác bước lấy kết quả"
            else:
                reason = "Khác vị trí, chiều phần tử, nhịp hoặc giai đoạn"
            yield source, destination, reason
        else:
            for row in a:
                yield row, {}, "Thiếu dòng đích cùng cấu kiện, tổ hợp, thành phần, bước và vị trí"
            for row in b:
                yield {}, row, "Thiếu dòng nguồn tương ứng"


def _compare_row(a, b, m, policy, problem):
    origin = a or b
    component = origin.get("component")
    target = dimension(origin["kind"], component)
    sign = policy["signs"].get(component)
    tolerance = number(policy["tolerance"].get(target), canonical=True)
    info = dict(source=a.get("ref"), destination=b.get("ref"), component=component,
                source_member=a.get("member_id"), target_member=b.get("member_id"),
                target_element=b.get("element_id"),
                combination=a.get("combination"), target_combination=b.get("combination"),
                source_value=a.get("value"), source_unit=a.get("unit"),
                target_value=b.get("value"), target_unit=b.get("unit"),
                source_revision=a.get("revision"), target_revision=b.get("revision"),
                source_axis=a.get("axis"), target_axis=b.get("axis"),
                element=origin["element_id"], station=origin.get("station"), step=origin.get("step"),
                unit=target, delta=None, mapping_source=m.get("source"),
                basis=policy["source"] if label(policy.get("source")) else "")
    mark = m.get("mark") or origin["member_id"] or origin["ref"]
    if not problem and not label(policy.get("source")):
        problem = "Thiếu nguồn quy tắc so sánh"
    if not problem and (policy.get("axes_confirmed") is not True or
                        a["axis"] != policy.get("from_axis") or b["axis"] != policy.get("to_axis")):
        problem = "Chưa xác nhận ánh xạ hệ trục"
    if not problem and (type(sign) is not int or sign not in (-1, 1)):
        problem = "Thiếu quy ước dấu đã xác nhận cho thành phần"
    if not problem and (policy["units"].get(component) != target or tolerance is None or tolerance < 0):
        problem = "Thiếu đơn vị hoặc dung sai có căn cứ"
    if problem:
        return _finding(mark, "csi_delta", "unknown", problem, **info)
    x = scaled(a["value"], a["unit"], target, canonical=True)
    y = scaled(b["value"], b["unit"], target, canonical=True)
    delta = y - x * sign
    info.update(delta=float(delta), sign=sign, tolerance=float(tolerance),
                normalized_source=float(x * sign), normalized_target=float(y))
    detail = (f'{component} {a["combination"]} · {b["ref"]} − {a["ref"]} sau quy đổi dấu và đơn vị'
              f' = {delta.normalize():+f} {target}')
    return _finding(mark, "csi_delta", "pass" if abs(delta) <= tolerance else "fail", detail, **info)


def _compare(args, ctx, data, members, transfer):
    config = data["mapping"]
    scope = config["scope_id"]
    policy = dict(_document(ctx, args["comparison_id"], scope))
    for field in ("signs", "combinations", "units", "tolerance"):
        values = policy.setdefault(field, {})
        check(isinstance(values, dict), "CSI_INVALID_POLICY")
    spec = table_numbers.number_format(policy)
    policy["tolerance"] = {unit: table_numbers.localize(value, spec, None, "tolerance." + unit)
                           for unit, value in policy["tolerance"].items()}
    combos = policy["combinations"]
    check(all(label(k) and label(v) for k, v in combos.items())
          and len(set(combos.values())) == len(combos), "CSI_COMBINATIONS")
    kinds = {"reaction"} if transfer else RESULTS
    left = [r for r in data["records"] if r["kind"] in kinds]
    if transfer:
        if "load_evidence" in config:
            # The SAFE load extract must point back to the actual ETABS import, not
            # merely a similarly named model or another export at this revision.
            received = _export(ctx, args["receiving_table_id"])
            target = received["mapping"]
            check(config["product"] == "ETABS" and target["product"] == "SAFE"
                  and "load_evidence" in target and target.get("receiving_from") == args["analysis_export_id"]
                  and all(config[k] == target[k] for k in ("project", "scope_id", "analysis_revision")),
                  "CSI_RECEIVING_RUN_MISMATCH")
            right = [r for r in received["records"] if r["kind"] == "reaction"]
        else:
            _, right = read_rows(ctx, args["receiving_table_id"], config["product"], scope,
                                 config["analysis_revision"])
        targets = {key: (m.get("target_id"), m.get("target_element_id")) for key, m in members.items()}
        counts = Counter(pair for pair in targets.values() if all(label(v) for v in pair))
        members = {key: m for key, m in members.items()
                   if all(label(v) for v in targets[key]) and counts[targets[key]] == 1}
    else:
        after = _export(ctx, args["after_id"])
        check(("load_evidence" in config) == ("load_evidence" in after["mapping"])
              and ("load_evidence" not in config or config["project"] == after["mapping"]["project"]),
              "CSI_INCOMPATIBLE_EVIDENCE")
        check(all(config[k] == after["mapping"][k] for k in ("product", "version", "model_id", "scope_id"))
              and config["run_id"] != after["mapping"]["run_id"], "CSI_INCOMPATIBLE_RUNS")
        right = [r for r in after["records"] if r["kind"] in kinds]
    rows = []
    for a, b, mismatch in _pairs(left, right, members, combos, transfer):
        m = members.get(_member(a), {})
        problem = a.get("issue") or b.get("issue") or mismatch
        if a and not m:
            problem = "Thiếu ánh xạ đã xác nhận của cấu kiện và phần tử"
        rows.append(_compare_row(a, b, m, policy, problem))
    if not rows:
        rows.append(_finding(config["model_id"], "csi_delta", "unknown", "Thiếu bảng kết quả trong phạm vi"))
    counts = Counter(r["outcome"] for r in rows)
    return dict(rows=rows, summary=dict(matched=counts["pass"], differences=counts["fail"],
                                        unresolved=counts["unknown"]))


def review(name, args, ctx):
    check(name in contracts(), "CSI_UNKNOWN_TOOL")
    if name == "csi_tables_import":
        return _import(args, ctx)
    data = _export(ctx, args["before_id" if name == "csi_results_compare" else "analysis_export_id"])
    members = _members(_document(ctx, args["member_map_id"], data["mapping"]["scope_id"]))
    if name == "csi_model_audit":
        return _audit(args, ctx, data, members)
    return _compare(args, ctx, data, members, name == "structural_revision_reconcile")
