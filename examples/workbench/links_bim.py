"""Replay the same synthetic model and register against two versions of EIR-04."""
from copy import deepcopy
from hashlib import sha256

from examples.workbench import coordination, delivery, operations, packages
from servers.storage import check, encode


DAY = "2026-07-24"
SCOPE = "PILOT-B"
FAN_LEVEL = "L5"
REVISIONS = {
    "R02": dict(criterion="AS-001 phải có số sê-ri SN-001.", field="serial", value="SN-001"),
    "R03": dict(criterion="AS-001 cần thêm mã tem TAG-001.", field="asset_tag", value="TAG-001"),
}


def _one(rows, **keys):
    matches = [r for r in rows if all(r.get(k) == v for k, v in keys.items())]
    check(len(matches) == 1, "LINK_BIM_EXPECTED_ONE_" + "_".join(keys))
    return matches[0]


def _call(review, tool, case):
    args, assets = case["args"], case["assets"]
    expected = dict(tool=tool, inputs_sha256=sha256(encode(args)).hexdigest(),
                    sources=[dict(id=key, kind="json", sha256=sha256(encode(value)).hexdigest())
                             for key, value in sorted(assets.items())])
    doc = review(tool, dict(args=deepcopy(args), assets=deepcopy(assets), expect={}))
    check(doc.get("trace") == expected, "LINK_BIM_TRACE " + tool)
    return doc


def _requirements(review, revision):
    job = packages.cases()["bim_requirements_trace"]
    assets = job["assets"]
    # The source defines both options. Only the selected EIR-04 line changes.
    basis = "demo-eir-basis"
    assets[basis] = dict(revision="E02", scope=SCOPE, options=deepcopy(REVISIONS),
                         control="Có dòng đối chiếu riêng cho EIR-05")
    req = assets["demo-eir"]["requirements"]
    req[:] = [r for r in req if r["id"] in ("EIR-04", "EIR-05")]
    links = assets["demo-eir-evidence"]["links"]
    links[:] = [r for r in links if r["requirement_id"] in ("EIR-04", "EIR-05")]
    del assets["demo-eir-delivery-r01"]
    for line in req:
        line["source"] = packages._source(assets, basis, "E02", line["id"])
    _one(req, id="EIR-04").update(target_revision=revision, criterion=REVISIONS[revision]["criterion"],
                                   objects="AS-001 · Quạt tầng 5")
    trace = _call(review, "bim_requirements_trace", job)
    current = _one(trace["rows"], subject="EIR-04", rule="BIM_REQUIREMENT")
    control = _one(trace["rows"], subject="EIR-05", rule="BIM_REQUIREMENT")
    check(current["scope"] == SCOPE and current["milestone"] == "M2"
          and current["requirements_revision"] == "E02" and current["requirement"] == _one(req, id="EIR-04")
          and control["requirement"] == _one(req, id="EIR-05") and control["state"] == "supported",
          "LINK_BIM_SCOPE")
    # Hand off the reviewed requirements, keeping citations and the evidence register intact.
    assets["demo-eir"]["requirements"] = [r["requirement"] for r in trace["rows"] if r["rule"] == "BIM_REQUIREMENT"]
    return assets, current, trace["summary"]["supported"]


def _manager(review, sources, current):
    job = delivery.delivery_case(linked=True)
    del job["assets"]["demo-eir-delivery-r01"]
    job["assets"].update(deepcopy(sources))
    plan = job["assets"]["dl-expected"]
    check(plan["as_of"] == DAY, "LINK_BIM_DATE")
    for key in ("packages", "team_plan"):
        _one(plan[key], package_id="P03")["criterion"] = REVISIONS["R02"]["criterion"]
    doc = _call(review, "cde_check_delivery", job)
    binding = _one(doc["data"]["asset_requirements"], requirement_id=current["subject"], asset_id="AS-001",
                   package_id="P03")
    line = _one(doc["rows"], subject="P03", rule="delivery_readiness")
    evidence = job["assets"]["dl-evidence"]
    delivered = _one(evidence["received"], package_id="P03")
    inspected = _one(evidence["checks"], package_id="P03", asset_id=binding["asset_id"],
                     requirement_id=binding["requirement_id"])
    check(line["scope"] == current["scope"] and line["milestone"] == current["milestone"]
          and line["received_unit"] == line["expected_unit"] == delivered["unit"] == "mm" and line["discipline"] == "MEP"
          and line["received_revision"] == binding["target_revision"] == delivered["revision"] == inspected["revision"]
          and line["received_file"] == delivered["filename"] == inspected["filename"]
          and line["received_format"] == delivered["format"] == inspected["format"]
          and line["received_on"] == delivered["received_on"] and line["checked_on"] == inspected["checked_on"]
          and binding["current_requirement"] == current["requirement"]["target_revision"]
          and line["record"] == binding["review_record"] == inspected["record_id"]
          and line["locator"] == inspected["locator"] and line["ready"] == binding["ready"]
          and not doc["data"]["released"], "LINK_BIM_DELIVERY")
    return line, binding, doc["summary"]["ready"]


def _specialist(review, sources, current, line, binding):
    revision = binding["current_requirement"]
    basis = current["requirement"]["source"]
    option = sources[basis["asset_id"]]["options"][revision]
    check(option["criterion"] == current["requirement"]["criterion"], "LINK_BIM_CRITERION")
    model = dict(scope=line["scope"], model_id=line["discipline"], model_revision=line["received_revision"],
                 schema="REVIT")
    # Independent extract of the instance at R02. A missing tag is an observation, not an unread record.
    element = dict(id=binding["asset_id"], category="MechanicalEquipment", family="Fan")
    extract = dict(**model, **element, serial="SN-001", complete=True, unit=line["received_unit"])
    args = dict(rules_id="fan-rules", scope_id="fan-scope", current_report_ids=["fan-run"],
                previous_report_ids=[], library_version="L02")
    assets = {basis["asset_id"]: sources[basis["asset_id"]], "fan-extract": extract}
    meta = dict(guid=None, data_type="text", unit="text", binding="instance")
    field = option["field"]
    rule = dict(id=binding["requirement_id"], version=revision, category=element["category"], property=field,
                **meta, test="allowed", allowed=[option["value"]], severity="error", source=basis,
                owner=line["owner"], due=line["due"])
    assets["fan-rules"] = dict(profile="bim-rules-v1", revision=revision, scope=model["scope"],
                               rules=[rule], exceptions=[])
    assets["fan-scope"] = dict(profile="bim-rule-scope-v1", **model, as_of=DAY, complete=extract["complete"],
                               previous=None, changed_families=[], objects=[element])
    observation = dict(rule_id=rule["id"], rule_version=revision, object_id=element["id"], property=field,
                       state="observed" if field in extract else "missing", value=extract.get(field),
                       metadata=meta if field in extract else None, report=None,
                       source=packages._source(assets, "fan-extract", model["model_revision"], element["id"]))
    assets["fan-run"] = dict(profile="bim-rule-observations-v1", **model, rule_pack_revision=revision,
                             library_version=args["library_version"], checks=[observation])
    doc = _call(review, "bim_rule_pack_review", dict(assets=assets, args=args))
    result = _one(doc["rows"], subject=element["id"], rule=rule["id"])
    check(result["model_id"] == model["model_id"] and result["model_revision"] == model["model_revision"]
          and result["rule_version"] == revision and result["property"] == field and result["unit"] == "text"
          and result["family"] == extract["family"] and result["rule_source"] == basis
          and result["run_id"] == "fan-run" and result["source"] == observation["source"]
          and result["actual"] == extract.get(field)
          and result["expected"] == rule["allowed"] and result["outcome"] in ("pass", "fail"),
          "LINK_BIM_OBSERVATION")
    return result


def _modeler(review, result):
    identity = dict(document_id=result["model_id"], ticket=result["rule"], kind="parameter",
                    before_revision="R01", after_revision=result["rule_version"],
                    parameter=result["property"], value_unit=result["unit"])
    key = result["subject"]
    scope = dict(identity, elements=[key], targets=[key], expected_count=1, group="VENT", crs="Local")
    ticket = dict(identity, element_id=key, confirmed=True, binding="instance", value=result["expected"][0])
    element = dict(document_id=identity["document_id"], group=scope["group"], crs=scope["crs"], axes="XYZ",
                   element_id=key, family=result["family"], level=FAN_LEVEL, host="P001", type_id="F01",
                   x=121000, y=200000, z=3000, unit="mm", complete=True, binding="instance",
                   parameter=result["property"], value_unit=result["unit"])
    prior = dict(element, value={"serial": "SN-OLD"}.get(result["property"]))
    job = coordination._job("fan", {}, ticket=[ticket], scope=[scope],
                            before=[prior], after=[dict(element, value=result["actual"])])
    for name, key_id in job["args"].items():
        revision = {"before_id": "R01", "after_id": result["model_revision"]}.get(name, result["rule_version"])
        job["assets"][key_id].update(scope=SCOPE, revision=revision)
    doc = _call(review, "revit_change_reconcile", job)
    change = _one(doc["rows"], subject=key, rule="model_element")
    args = job["args"]
    locators = {name: f'{asset_id}@{job["assets"][asset_id]["revision"]}#2'
                for name, asset_id in args.items()}
    evidence = [locators[name] for name in ("before_id", "after_id", "ticket_id")]
    check(change["target"] is True and change["ticket"] == result["rule"] and change["document_id"] == result["model_id"]
          and change["family"] == change["after_family"] == element["family"]
          and change["level"] == change["after_level"] == element["level"]
          and change["type_id"] == change["after_type"] == element["type_id"]
          and change["host"] == change["after_host"] == element["host"]
          and change["parameter"] == result["property"] and change["unit"] == result["unit"]
          and change["before"] == prior["value"] and change["after"] == result["actual"]
          and change["requested"] == ticket["value"] and change["evidence"].split(" | ") == evidence
          and change["scope_source"] == locators["scope_id"], "LINK_BIM_MODEL")
    return change, doc["summary"]["verified"]


def _coordinator(review, result, change, verified):
    job = coordination.federation_case(offset=True)
    tables = {}
    for name, key in job["args"].items():
        sheet = job["assets"][key]
        sheet.update(scope=SCOPE, revision="R02")
        tables[name] = sheet["rows"]
    for model in tables["manifest_id"]:
        model.update(revision="R02", expected_revision="R02", unit="mm")
    mep = _one(tables["manifest_id"], model_id=change["document_id"])
    mep.update(discipline="Thông gió", revision=result["model_revision"], expected_revision=result["rule_version"])
    for point in tables["control_id"]:
        # Use the independent 120/130/140 m survey grid, expressed in model millimetres.
        point.update(x=110000 + int(point["point_id"][1:]) * 10000, y=200000, unit="mm")
        if point["model_id"] != "REF":
            point["revision"] = "R02"
    for pair in tables["clash_matrix_id"] + tables["previous_scope_id"]:
        pair.update(zone=change["after_level"], selection=change["subject"])
    planned, = tables["clash_matrix_id"]
    planned.update(revision_a="R02", revision_b="R02", complete=verified)
    doc = _call(review, "bim_federation_preflight", job)
    pair = _one(doc["rows"], rule="federation_pair", subject=planned["test_id"], model_a=planned["model_a"],
                model_b=change["document_id"], selection=change["subject"])
    check(pair["zone"] == change["after_level"] == FAN_LEVEL and pair["run"] == planned["run_id"]
          and pair["clashes"] == planned["clashes"] == 0
          and pair["sources"] == f'{job["args"]["clash_matrix_id"]}@R02#2', "LINK_BIM_PAIR")
    return pair, doc["summary"]


def _facility(review, sources, binding, change, pair, verified):
    job = operations.fm_case(linked=True)
    del job["assets"]["demo-eir-delivery-r01"]
    job["assets"].update(deepcopy(sources))
    register = job["assets"]["demo-workorders"]
    check(register["as_of"][:10] == DAY, "LINK_BIM_CUTOFF")
    # Two open candidate orders, including an unaffected control outside the EIR-04 scope.
    for key in ("assets", "orders", "requirements"):
        register[key] = register[key][:2]
    register["evidence"] = []
    for order in register["orders"]:
        order.update(status="open", due_on=DAY)
    asset = _one(register["assets"], asset_id=pair["selection"])
    rule = _one(register["requirements"], asset_id=asset["asset_id"], requirement_id=binding["requirement_id"])
    rule["criterion"] = REVISIONS["R02"]["criterion"]
    field = change["parameter"]
    # A model value can invalidate the register, never populate it or grant verification.
    asset["verified"] = (asset["verified"] and binding["ready"] and verified and pair["outcome"] == "pass"
                         and change["after_host"] == asset["space_name"] and asset.get(field) == change["after"]
                         and change["after"] is not None)
    doc = _call(review, "fm_workorder_review", job)
    data = doc["data"]
    check(not data["closed_by_tool"] and
          _one(data["register"], work_id="WO-02", asset_id="AS-002")["state"] == "due_today",
          "LINK_BIM_CONTROL")
    entry = _one(data["register"], work_id="WO-01", asset_id=asset["asset_id"], requirement_id=rule["requirement_id"])
    check(entry["room"] == asset["space_name"] and entry["system"] == asset["system_name"]
          and entry["serial"] == asset["serial"] and entry["asset_revision"] == asset["revision"]
          and entry["due_on"] == DAY, "LINK_BIM_REGISTER")
    if data["affected_assets"]:
        affected = _one(data["affected_assets"], asset_id=entry["asset_id"], requirement_id=entry["requirement_id"])
        check(affected["work_ids"] == [entry["work_id"]] and entry["state"] == "hold"
              and affected["current_requirement"] == binding["current_requirement"], "LINK_BIM_AFFECTED")
    candidates = [r["work_id"] for r in data["shift_handover"]]
    check(candidates == (["WO-02"] if entry["state"] == "hold" else ["WO-01", "WO-02"]),
          "LINK_BIM_HANDOVER")
    return doc["summary"]


def _route(review, revision):
    sources, current, supported = _requirements(review, revision)
    line, binding, ready = _manager(review, sources, current)
    result = _specialist(review, sources, current, line, binding)
    change, verified = _modeler(review, result)
    pair, federation = _coordinator(review, result, change, verified)
    fm = _facility(review, sources, binding, change, pair, verified and result["outcome"] == "pass")
    missing = result["outcome"] == "fail" and result["actual"] is None
    return dict(supported=supported, packages_ready=ready, missing_fields=int(missing),
                verified_models=int(verified), pairs_ready=federation["pairs_ready"],
                issues_on_hold=federation["issues_on_hold"], affected_assets=fm["affected_assets"],
                held_orders=fm["held_orders"], shift_handover=fm["shift_handover"])


def run(review, *, trace=None):
    review = trace(5, review) if trace else review
    before, after = _route(review, "R02"), _route(review, "R03")
    check(before == dict(supported=2, packages_ready=3, missing_fields=0, verified_models=1, pairs_ready=1,
                         issues_on_hold=0, affected_assets=0, held_orders=0, shift_handover=2)
          and after == dict(supported=1, packages_ready=2, missing_fields=1, verified_models=0, pairs_ready=0,
                            issues_on_hold=8, affected_assets=1, held_orders=1, shift_handover=1), "LINK_BIM_COUNTS")
    steps = [
        ("bim_requirements_trace", "vn-bim-consultant", "EIR-04", "Đối chiếu bằng chứng R02 tại mốc M2."),
        ("cde_check_delivery", "vn-bim-manager", "P03", "Kiểm gói cơ điện và biên bản BB-P03 theo yêu cầu mới."),
        ("bim_rule_pack_review", "vn-bim-specialist", "AS-001", "Tìm mã tem TAG-001 trên từng phần tử quạt."),
        ("revit_change_reconcile", "vn-bim-modeler", "AS-001", "So phiếu R03 với bản trích MEP còn ở R02."),
        ("bim_federation_preflight", "vn-bim-coordinator", "AS-001", "Kiểm lại cặp kết cấu và cơ điện tầng 5."),
        ("fm_workorder_review", "vn-facility-manager", "WO-01", "Đối chiếu sổ tài sản và hai phiếu ngày 24/07/2026."),
    ]
    return [dict(id=5, title="Từ yêu cầu thông tin BIM đến phiếu bảo trì quạt",
                 change="EIR-04 chuyển từ R02 sang R03, yêu cầu thêm mã tem TAG-001 cho quạt AS-001.",
                 before=before, after=after,
                 steps=[dict(tool=t, role=r, key=k, check=c) for t, r, k, c in steps],
                 reviewer="Quản lý BIM và trưởng kỹ thuật vận hành",
                 outcome="Giữ WO-01 cho đến khi kiểm lại mô hình và sổ AS-001 có mã tem đúng bản R03. "
                         "Còn 8 vấn đề phối hợp cần kiểm lại. WO-02 của AS-002 vẫn chuyển ca.")]
