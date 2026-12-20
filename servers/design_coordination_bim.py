"""Read-only coverage checks for Revit change extracts and model federation."""
from servers.site_design_data import finding, groups, number, pack, references, single, text, yes
from servers.storage import check


def _codes(values):
    return (isinstance(values, list) and 0 < len(values) <= 2000 and all(text(v) for v in values)
            and len(values) == len(set(values)))


def _point(row):
    coords = tuple(number(row.get(k), canonical=True) for k in ("x", "y", "z"))
    if None in coords or row.get("unit") not in ("mm", "m"):
        return None
    scale = 1000 if row["unit"] == "m" else 1
    return tuple(v * scale for v in coords)


def _value(row):
    v = row.get("value")
    if row.get("value_unit") == "text":
        return v if text(v) else None
    return number(v)


def model_change(data):
    scope = single(data["scope"])
    check(_codes(scope.get("elements")) and _codes(scope.get("targets"))
          and set(scope["targets"]) <= set(scope["elements"]), "COORDINATION_SCOPE_LIST")
    check(all(text(scope.get(k)) for k in ("document_id", "ticket", "before_revision", "after_revision",
                                           "crs", "group", "kind"))
          and scope["before_revision"] != scope["after_revision"]
          and scope["kind"] in ("move", "parameter"), "COORDINATION_SCOPE")
    all_ids, targets = set(scope["elements"]), set(scope["targets"])
    prior, latest, tickets = [groups(data[k], "element_id") for k in ("before", "after", "ticket")]
    union = all_ids | {key[0] for index in (prior, latest, tickets) for key in index}
    package_ok = (number(scope.get("expected_count")) == len(all_ids)
                  and all({k[0] for k in index} == expected and all(len(g) == 1 for g in index.values())
                          for index, expected in ((prior, all_ids), (latest, all_ids), (tickets, targets))))
    rows = []
    outside_changed, unchanged, inside_changed, missing = 0, 0, 0, 0
    is_param = scope["kind"] == "parameter"
    relevant_type = set()
    if is_param:
        for row in data["after"]:
            before = single(prior.get((row["element_id"],), []))
            if (text(row.get("type_id")) and row.get("binding") == "type"
                    and (before.get("binding") != "type" or _value(row) != _value(before))):
                relevant_type.add(row["type_id"])
    type_impact = 0
    for code in sorted(union):
        a_records, b_records, requests = [index.get((code,), []) for index in (prior, latest, tickets)]
        a, b, ticket = map(single, (a_records, b_records, requests))
        target = code in targets
        before, after = _point(a), _point(b)
        status, offsets, error = "unknown", None, None
        impacted = text(b.get("type_id")) and b["type_id"] in relevant_type
        type_impact += int(impacted)
        if not a or not b:
            missing += int(not a_records or not b_records)
            reason = "Thiếu hoặc trùng ID ổn định trong bản trích"
            package_ok = False
        elif code not in all_ids or len(requests) != int(target):
            reason = "Danh sách đích, phiếu và phạm vi không khớp"
        elif (a["_rev"] != scope["before_revision"] or b["_rev"] != scope["after_revision"]
              or any(r.get(k) != scope[k] for r in (a, b) for k in ("document_id", "group", "crs"))
              or any(r.get("axes") != "XYZ" or r.get("unit") != "mm" or not yes(r.get("complete"))
                     for r in (a, b))):
            reason = "Sai tài liệu, nhóm, phiên bản, hệ tọa độ, đơn vị hoặc bản trích không đủ"
            package_ok = False
        elif target and (not yes(ticket.get("confirmed")) or any(
                ticket.get(k) != scope[k] for k in ("document_id", "ticket", "kind",
                                                     "before_revision", "after_revision"))):
            reason = "Chờ phiếu xác nhận đúng tài liệu và cặp lần sửa"
            package_ok = False
        elif (not before or not after or any(not text(r.get(k)) for r in (a, b)
                                             for k in ("level", "host", "family", "type_id"))):
            reason = "Thiếu vị trí, tầng, host hoặc Family/Type"
            package_ok = False
        elif is_param and (not text(scope.get("parameter")) or not text(scope.get("value_unit"))
                           or any(r.get("parameter") != scope["parameter"] or _value(r) is None
                                  or r.get("value_unit") != scope["value_unit"]
                                  or r.get("binding") not in ("instance", "type") for r in (a, b))):
            reason = "Thiếu tham số, đơn vị hoặc cấp gán trước và sau"
            package_ok = False
        else:
            offsets = tuple(y - x for x, y in zip(before, after))
            metadata_changed = any(a[k] != b[k] for k in ("level", "host", "family", "type_id"))
            parameter_changed = is_param and (_value(a) != _value(b) or a["binding"] != b["binding"])
            changed = any(offsets) or metadata_changed or parameter_changed
            outside_changed += int(not target and changed)
            inside_changed += int(target and changed)
            if metadata_changed:
                reason = "Đổi host, tầng hoặc Family/Type ngoài phiếu"
            elif impacted:
                reason = "Thay đổi cấp Type có thể ảnh hưởng cả nhóm, kiểm lại từng phần tử"
            elif not target:
                if changed:
                    status, reason = "fail", "Thay đổi ngoài phạm vi phiếu"
                else:
                    status, reason = "pass", "Ngoài phạm vi và dữ liệu đã kiểm không đổi"
                    unchanged += 1
            elif is_param:
                if (ticket.get("binding") != "instance" or a["binding"] != "instance" or b["binding"] != "instance"
                        or ticket.get("parameter") != scope["parameter"]
                        or ticket.get("value_unit") != scope["value_unit"] or _value(ticket) is None):
                    reason = "Kiểm cấp gán, tham số và đơn vị theo phiếu từng phần tử"
                elif any(offsets) or _value(b) != _value(ticket):
                    status, reason = "fail", "Sai giá trị đích hoặc đổi vị trí ngoài phiếu"
                else:
                    status, reason = "pass", "Đúng giá trị phiếu ở cấp phần tử"
            else:
                requested = tuple(number(ticket.get(k)) for k in ("dx_mm", "dy_mm", "dz_mm"))
                if None in requested:
                    reason = "Thiếu độ dời yêu cầu theo XYZ"
                else:
                    error = tuple(v - t for v, t in zip(offsets, requested))
                    status = "fail" if any(error) else "pass"
                    values = ", ".join(f"{n.normalize():+f}" for n in error)
                    reason = f"Sai lệch XYZ so với phiếu ({values}) mm"
        row = finding(code, "model_element", status, f'{scope["ticket"]} · {reason}', "Trưởng nhóm dựng hình",
                      target=target, ticket=scope["ticket"], document_id=scope["document_id"],
                      evidence=references(a_records + b_records + requests), scope_source=scope["_ref"],
                      level=a.get("level"), after_level=b.get("level"), host=a.get("host"), after_host=b.get("host"),
                      family=a.get("family"), after_family=b.get("family"), type_id=a.get("type_id"),
                      after_type=b.get("type_id"), parameter=scope.get("parameter"), unit=scope.get("value_unit"),
                      before=a.get("value"), after=b.get("value"), requested=ticket.get("value"),
                      before_binding=a.get("binding"), after_binding=b.get("binding"))
        for i, k in enumerate("xyz"):
            row["before_" + k] = a.get(k)
            row["after_" + k] = b.get(k)
            row["d" + k + "_mm"] = float(offsets[i]) if offsets else None
            row["error_" + k + "_mm"] = float(error[i]) if error else None
        rows.append(row)
    if not package_ok:
        rows.append(finding(scope["ticket"], "model_coverage", "unknown",
                            "Chặn kết luận cả gói, kiểm đủ danh sách đích và ngoài phạm vi theo cùng tài liệu",
                            "Trưởng nhóm dựng hình", source=scope["_ref"]))
    return pack(rows, population=len(all_ids), targets=len(targets), target_changed=inside_changed,
                outside_changed=outside_changed, outside_unchanged=unchanged, missing=missing,
                type_impact=type_impact, complete=package_ok, verified=all(r["outcome"] == "pass" for r in rows))


def _check_point(model, ref, actual):
    truth, observed = _point(ref), _point(actual)
    limit = number(ref.get("limit_mm"))
    if (not truth or not observed or not text(ref.get("source")) or not yes(ref.get("independent"))
            or limit is None or limit < 0):
        return "unknown", "Thiếu mốc độc lập, tọa độ hoặc dung sai có nguồn", None
    if (actual.get("revision") != model["revision"] or actual.get("unit") != model.get("unit")
            or model.get("axes") != "XYZ" or any(not text(model.get(k)) or r.get(k) != model[k]
                                                  for k in ("crs", "datum", "axes") for r in (ref, actual))):
        return "unknown", "Sai hệ tọa độ, cao độ, đơn vị hoặc lần sửa điểm kiểm", None
    offsets = tuple(x - y for x, y in zip(observed, truth))
    peak = max(abs(d) for d in offsets)
    status = "pass" if peak <= limit else "fail"
    reason = f"Độ lệch lớn nhất theo trục {peak.normalize():f} mm, giới hạn {limit} mm"
    return status, reason, offsets


def _models(data, pairs, rows):
    manifest = groups(data["manifest"], "model_id")
    invalid = groups([r for r in data["control"] if not text(r.get("point_id"))], "model_id")
    control = groups([r for r in data["control"] if text(r.get("point_id"))], "model_id", "point_id")
    models = {k[0] for k in manifest}
    models.update(m for pair in pairs for m in pair)
    models.update(k[0] for k in control if k[0] != "REF")
    models.update(k[0] for k in invalid if k[0] != "REF")
    references_expected = {k[1] for k in control if k[0] == "REF"}
    check(len(references_expected) * len(models) <= 10000, "COORDINATION_SPLIT_CONTROLS")
    ready, missing = {}, 0
    for code in sorted(models):
        records = manifest.get((code,), [])
        model = single(records)
        recipient = model["owner"] if text(model.get("owner")) else "Điều phối BIM"
        if not model or not yes(model.get("present")):
            missing += 1
            rows.append(finding(code, "federation_model", "unknown", "Thiếu mô hình hoặc trùng mã trong danh mục",
                                recipient, source=references(records)))
            continue
        expected = model.get("points")
        unlinked = invalid.get((code,), []) + invalid.get(("REF",), [])
        if unlinked:
            rows.append(finding(code, "federation_model", "unknown",
                                "Thiếu mã mốc trong nguồn kiểm tra, chưa ghép mô hình này",
                                recipient, source=references(unlinked)))
            continue
        if (not text(model.get("revision")) or model["revision"] != model.get("expected_revision")
                or not text(model.get("discipline")) or not _codes(expected)
                or set(expected) != references_expected):
            rows.append(finding(code, "federation_model", "unknown",
                                "Thiếu bộ môn, sai phiên bản hoặc thiếu danh mục mốc đối chứng",
                                recipient, source=model["_ref"]))
            continue
        passed = True
        for point in expected:
            ref = control.get(("REF", point), [])
            actual = control.get((code, point), [])
            status, reason, offsets = _check_point(model, single(ref), single(actual))
            passed &= status == "pass"
            rows.append(finding(code, "federation_point", status, f"{point} · {reason}", recipient,
                                point=point, revision=model["revision"], discipline=model["discipline"],
                                sources=references(records + ref + actual), limit_mm=single(ref).get("limit_mm"),
                                dx_mm=float(offsets[0]) if offsets else None,
                                dy_mm=float(offsets[1]) if offsets else None,
                                dz_mm=float(offsets[2]) if offsets else None))
        if passed:
            ready[code] = model["revision"]
    return ready, len(models), missing


def federation(data):
    matrix = groups(data["clash_matrix"], "test_id")
    previous = groups(data["previous_scope"], "issue_id")
    pairs = []
    for r in data["clash_matrix"] + data["previous_scope"]:
        pair = r.get("model_a"), r.get("model_b")
        check(all(text(k) and k != "REF" for k in pair) and pair[0] != pair[1], "COORDINATION_PAIR")
        pairs.append(pair)
    rows = []
    ready, total, missing = _models(data, pairs, rows)
    runs = {}
    for (test,), records in matrix.items():
        current = single(records)
        a, b = current.get("model_a"), current.get("model_b")
        owner = current.get("owner")
        status = "unknown"
        count = number(current.get("clashes"))
        if not current or not text(owner) or not all(text(current.get(k)) for k in ("zone", "selection", "run_id")):
            reason = "Trùng phép kiểm hoặc thiếu mô tả lượt kiểm"
        elif (a not in ready or b not in ready or ready[a] != current.get("revision_a")
              or ready[b] != current.get("revision_b")):
            reason = "Mô hình thiếu, sai phiên bản hoặc chưa đủ mốc đối chứng"
        elif not yes(current.get("complete")) or count is None or count < 0 or int(count) != count:
            reason = "Thiếu trang kết quả hoặc chưa có số va chạm hợp lệ"
        else:
            status, reason = "pass", "Đủ nguồn cho cặp kiểm theo phạm vi đã khai"
            runs[test] = current
        rows.append(finding(test, "federation_pair", status, reason, owner if text(owner) else "Điều phối BIM",
                            model_a=a, model_b=b, run=current.get("run_id"), zone=current.get("zone"),
                            selection=current.get("selection"), clashes=current.get("clashes"),
                            sources=references(records)))
    if not matrix:
        rows.append(finding("Ma trận", "federation_pair", "unknown", "Thiếu ma trận cặp bộ môn", "Điều phối BIM"))
    held = 0
    for (issue,), records in previous.items():
        prior = single(records)
        test = prior.get("test_id")
        current = runs.get(test) if text(test) else None
        comparable = (current and text(prior.get("run_id")) and current["run_id"] != prior["run_id"]
                      and all(prior.get(k) == current[k] for k in ("zone", "selection", "model_a", "model_b")))
        if comparable:
            status, reason = "info", "Cùng phạm vi, chuyển điều phối đối chiếu từng vấn đề với lượt mới"
        else:
            status, reason = "unknown", "Chưa kiểm lại BCF, bổ sung nguồn và chạy lại đúng cặp và phạm vi"
            held += 1
        owner = prior.get("owner")
        rows.append(finding(issue, "federation_issue", status, reason, owner if text(owner) else "Điều phối BIM",
                            test_id=test, previous_run=prior.get("run_id"), zone=prior.get("zone"),
                            model_a=prior.get("model_a"), model_b=prior.get("model_b"),
                            selection=prior.get("selection"), sources=references(records)))
    return pack(rows, models=total, models_ready=len(ready), missing_models=missing, pairs_ready=len(runs),
                issues_on_hold=held, issues_for_review=len(previous) - held)
