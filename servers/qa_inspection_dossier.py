"""Draft a single-lot inspection record from an ITP and supplied extracts only."""
from collections import defaultdict
from copy import deepcopy
import re


_CODE = r"[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*"


def spec():
    from servers.onboarding_schema import obj, pick, string, tool

    def rows(schema, limit):
        return {"type": "array", "items": schema, "minItems": 0, "maxItems": limit}

    def optional(schema):
        return {"anyOf": [schema, {"type": "null"}]}

    code = {**string(48), "pattern": f"^{_CODE}$"}
    evidence = {**code, "minLength": 0, "pattern": f"^(?:{_CODE})?$"}
    criterion = {"type": "string", "maxLength": 160,
                 "pattern": r"^[a-zA-Z0-9À-ỹ .,_%°±≤≥²³-]*$"}
    unit = {"type": "string", "maxLength": 16,
            "pattern": r"^(?:[A-Za-z0-9°%²³µΩ]+(?:/[A-Za-z0-9²³]+)?)?$"}
    amount = optional({"type": "number", "minimum": -1_000_000_000, "maximum": 1_000_000_000})
    flag = {"type": "boolean"}
    request = optional(obj(id=code, source=code, revision=code, scope=code))
    documents = rows(obj(id=code, revision=code), 16)
    attachments = rows(obj(id=code, revision=code, scope=code), 16)
    rule = obj(id=code, criterion=criterion, owner=code, kind=pick("measurement", "visual"),
               minimum=amount, maximum=amount, unit=unit, document=code, hold_point=flag)
    result = obj(item=code, document=code, value=amount, unit=unit,
                 observation=pick("measured", "conforms", "deviation", "pending"))
    ncrs = rows(obj(id=code, scope=code, owner=code, status=pick("open", "corrected", "closed"),
                    evidence=evidence), 12)
    holds = rows(obj(item=code, status=pick("pending", "released"), evidence=evidence), 12)
    inputs = obj(source=code, revision=code, scope=code, owner=code, reviewer=code,
                 request=request, required_documents=documents, attachments=attachments,
                 checklist=rows(rule, 12), results=rows(result, 24),
                 ncr_reviewed=flag, ncrs=ncrs, holds=holds)
    check = obj(rule=rule, result=optional(result), status=pick("consistent", "pending"))
    draft = obj(title=string(80), request=request, reviewer=code, checks=rows(check, 12),
                attachments=attachments, ncr_reviewed=flag, ncrs=ncrs, holds=holds,
                condition=string(240))
    finding = obj(code=string(40), subject=code, owner=code, action=string(240))
    outputs = obj(source=code, revision=code, scope=code,
                  status=pick("needs_action", "ready_for_review"),
                  draft=draft, findings=rows(finding, 256))
    return tool("qa_inspection_dossier",
                "Lập biên bản nháp cho một lô theo ITP dự án. source và revision là mã và lần sửa "
                "ITP cần áp dụng. request là phiếu thực nhận hoặc null. Tách yêu cầu khỏi chứng cứ. "
                "Dùng null cho cận hoặc số đo còn thiếu. Đối chiếu NCR, điểm dừng và chứng từ. "
                "Chỉ đề xuất trình người kiểm, không ký hay phê duyệt.", inputs, outputs)


def _validate(value, schema):
    """Enforce the bounded input types even when called directly outside the Hub."""
    if "anyOf" in schema:
        if value is None:
            return
        schema = schema["anyOf"][0]
    kind = schema["type"]
    if kind == "object":
        fields = schema["properties"]
        if type(value) is not dict or value.keys() != fields.keys():
            raise ValueError("INVALID_QA_FIELDS")
        for name, field in fields.items():
            _validate(value[name], field)
    elif kind == "array":
        if type(value) is not list or len(value) > schema["maxItems"]:
            raise ValueError("INVALID_QA_BATCH")
        for row in value:
            _validate(row, schema["items"])
    elif kind == "number":
        if type(value) not in (int, float) or not schema["minimum"] <= value <= schema["maximum"]:
            raise ValueError("INVALID_QA_NUMBER")
    elif kind == "boolean":
        if type(value) is not bool:
            raise ValueError("INVALID_QA_FLAG")
    elif "enum" in schema:
        if type(value) is not str or value not in schema["enum"]:
            raise ValueError("INVALID_QA_STATE")
    elif (type(value) is not str or len(value) > schema["maxLength"] or not value.isprintable()
          or not re.fullmatch(schema["pattern"], value)):
        raise ValueError("INVALID_QA_TEXT")


def _group(rows, key):
    groups = defaultdict(list)
    for row in rows:
        groups[row[key]].append(row)
    return groups


def _check_result(rule, result, can_compare, report):
    """A missing or ambiguous reading never participates in a numeric comparison."""
    low, high, unit = rule["minimum"], rule["maximum"], rule["unit"]
    measured = rule["kind"] == "measurement"
    if not any(char.isalnum() for char in rule["criterion"]):
        report("missing_criterion", "Lấy nội dung tiêu chí từ đúng mục ITP.")
    if measured:
        if not unit or (low is None and high is None):
            report("missing_limits", "Bổ sung đơn vị và ít nhất một cận theo ITP.")
            return
        if low is not None and high is not None and low > high:
            report("conflicting_limits", "Làm rõ cận dưới lớn hơn cận trên với người quản lý ITP.")
            return
    elif low is not None or high is not None or unit:
        report("conflicting_criterion", "Xác minh loại kiểm tra vì mục quan sát có thông số đo.")
        return
    if result is None:
        return
    if result["document"] != rule["document"]:
        report("wrong_document", f"Đối chiếu phiếu {result['document']} với chứng từ cần có {rule['document']}.")
        return
    if not can_compare:
        return
    state, value = result["observation"], result["value"]
    if state == "pending":
        report("pending_result", "Bổ sung kết quả kiểm tra có căn cứ cho mục này.")
    elif not measured:
        if value is not None or result["unit"] or state == "measured":
            report("conflicting_result", "Tách số đo khỏi kết quả quan sát và đối chiếu phiếu gốc.")
        elif state == "deviation":
            report("visual_deviation", "Đối chiếu sai khác quan sát với sổ NCR và hẹn kiểm lại.")
    elif state != "measured":
        report("conflicting_result", "Cần số đo gốc thay cho nhận xét định tính.")
    elif value is None:
        report("missing_value", "Bổ sung số đo gốc và mã phiếu.")
    elif unit != result["unit"]:
        report("unit_mismatch", f"Xác minh kết quả theo đơn vị {unit} trong ITP. Không tự quy đổi.")
    elif (low is not None and value < low) or (high is not None and value > high):
        report("outside_limits", f"Số đo {value} {unit} ngoài giới hạn. Đối chiếu NCR và đề nghị tái kiểm.")


def run(args):
    """Compare one submitted dossier with project requirements without deciding acceptance."""
    _validate(args, spec()["inputSchema"])
    source, revision, scope = args["source"], args["revision"], args["scope"]
    request = args["request"]
    findings = []

    def issue(code, subject, action, owner=args["owner"]):
        findings.append(dict(code=code, subject=subject, owner=owner, action=action))

    if request is None:
        issue("missing_request", scope, "Bổ sung phiếu yêu cầu nghiệm thu có mã lô và căn cứ ITP.")
    else:
        for key, label in (("scope", "lô"), ("source", "ITP"), ("revision", "lần sửa ITP")):
            if request[key] != args[key]:
                issue("wrong_" + key, request["id"],
                      f"Đối chiếu {label} trên phiếu {request[key]} với yêu cầu {args[key]}.")
    request_matches = not findings

    required = _group(args["required_documents"], "id")
    attached = _group(args["attachments"], "id")
    # An outdated register and attachment can agree with each other but not the ITP.
    stale_itp = any(row["revision"] != revision for row in required.get(source, []))
    if stale_itp:
        issue("itp_revision", source, f"Đối chiếu danh mục chứng từ với lần sửa ITP {revision} của lô.")
    verified = set()
    if not required:
        issue("missing_document_list", source, "Lấy danh mục chứng từ và lần sửa cần dùng cho lô.")
    for doc, rows in required.items():
        if len(rows) > 1:
            issue("duplicate_requirement", doc, "Chốt một lần sửa áp dụng cho mã chứng từ bị trùng.")
        if doc not in attached:
            version = f" lần sửa {rows[0]['revision']}" if len(rows) == 1 else ""
            if doc == source:
                version = f" lần sửa {revision}"
            issue("missing_attachment", doc, f"Bổ sung chứng từ{version} cho lô {scope}.")
    for doc, rows in attached.items():
        if doc not in required:
            issue("unlisted_attachment", doc, "Xác minh chứng từ ngoài danh mục của lô.")
        if len(rows) > 1:
            issue("duplicate_attachment", doc, "Đối chiếu các bản cùng mã trước khi chọn chứng từ.")
            continue
        if rows[0]["scope"] != scope:
            issue("attachment_scope", doc, f"Bổ sung chứng từ của lô {scope}.")
        if doc == source and stale_itp:
            continue
        if doc in required and len(required[doc]) == 1:
            expected = required[doc][0]["revision"]
            if rows[0]["revision"] != expected:
                issue("attachment_revision", doc, f"Lấy đúng lần sửa {expected} theo danh mục.")
            elif rows[0]["scope"] == scope:
                verified.add(doc)
    itp_matches = (source not in required and source not in attached) or source in verified

    if not args["ncr_reviewed"]:
        issue("ncr_not_reviewed", scope, "Tra sổ điểm không phù hợp của lô và xác minh tình trạng từng mã.")
    for ncr, rows in _group(args["ncrs"], "id").items():
        if len(rows) > 1:
            issue("duplicate_ncr", ncr, "Đối chiếu các bản ghi trùng mã NCR với sổ gốc.")
            continue
        row = rows[0]
        if row["scope"] != scope:
            issue("ncr_scope", ncr, "Xác minh lô của NCR và rà lại sổ theo phạm vi.")
        if row["status"] != "closed":
            issue("ncr_pending", ncr, "Theo dõi khắc phục và đề nghị người có thẩm quyền tái kiểm NCR.",
                  row["owner"])
        elif row["evidence"] not in verified:
            issue("ncr_evidence", ncr, "Bổ sung chứng từ xác nhận đóng NCR đúng lô và lần sửa.", row["owner"])

    checklist = _group(args["checklist"], "id")
    results = _group(args["results"], "item")
    holds = _group(args["holds"], "item")
    checks = []
    if not checklist:
        issue("missing_checklist", source, "Lấy các mục ITP áp dụng cho lô từ hồ sơ dự án.")
    for item in results:
        if item not in checklist:
            issue("unlisted_result", item, "Xác minh số mục ITP của kết quả ngoài danh sách.")
    for item in holds:
        if item not in checklist:
            issue("unexpected_hold", item, "Đối chiếu điểm dừng với danh sách mục ITP.")
    for item, rules in checklist.items():
        if len(rules) > 1:
            issue("duplicate_item", item, "Tách các mục trùng mã và xác minh tiêu chí ITP.")
            continue
        rule = rules[0]
        start = len(findings)

        def report(code, action):
            issue(code, item, action, rule["owner"])

        if rule["document"] not in required:
            report("unlisted_document", f"Xác minh lần sửa cần dùng cho {rule['document']} trong danh mục.")
        matches = results.get(item, [])
        result = matches[0] if len(matches) == 1 else None
        if not matches:
            report("missing_result", "Bổ sung kết quả kiểm tra theo mục ITP.")
        elif len(matches) > 1:
            report("duplicate_result", "Làm rõ các kết quả cùng mã mục. Tách từng điểm đo theo ITP.")
        # Do not compare readings from another lot, revision or ambiguous attachment.
        can_compare = request_matches and itp_matches and rule["document"] in verified
        _check_result(rule, result, can_compare, report)
        if rule["hold_point"]:
            records = holds.get(item, [])
            if len(records) > 1:
                report("duplicate_hold", "Xác minh tình trạng điểm dừng từ các bản ghi trùng.")
            elif not records or records[0]["status"] == "pending":
                report("hold_pending", "Xin xác nhận của bên phụ trách điểm dừng theo ITP.")
            elif records[0]["evidence"] not in verified:
                report("hold_evidence", "Bổ sung chứng từ xác nhận điểm dừng đúng lô và lần sửa.")
        elif item in holds:
            report("unexpected_hold", "Xác minh điểm dừng được ghi cho mục không có yêu cầu này trong ITP.")
        consistent = can_compare and len(findings) == start
        checks.append(dict(rule=rule, result=result, status="consistent" if consistent else "pending"))

    condition = ("Bổ sung và kiểm lại các mục tồn tại trước khi trình người kiểm."
                 if findings else "Trình người kiểm đối chiếu hồ sơ gốc, phạm vi thực tế và thẩm quyền xác nhận.")
    draft = dict(title="Dự thảo biên bản kiểm tra hồ sơ nghiệm thu", request=request,
                 reviewer=args["reviewer"], checks=checks, attachments=args["attachments"],
                 ncr_reviewed=args["ncr_reviewed"], ncrs=args["ncrs"], holds=args["holds"],
                 condition=condition)
    return dict(source=source, revision=revision, scope=scope,
                status="needs_action" if findings else "ready_for_review",
                draft=deepcopy(draft), findings=findings)
