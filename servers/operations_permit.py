"""Reconcile supplied dossier extracts. Do not determine legal applicability or eligibility."""
from servers import controls_management
from servers.commercial_sources import REF, day, instant, label, quantity, select
from servers.storage import check


KEY = ("block", "indicator")
MATCH = ("issue_id", "issue_revision", "discipline", "transmittal")
SOURCES = ("application", "indicator_table", "drawing")


def _valid_on(row, at):
    start, end = day(row["valid_from"]), day(row["valid_until"])
    return start <= at <= end


def _procedure(p, scope):
    basis = p.source("procedure", scope, labels=("verified_by", "source"),
                     dates=("checked_on", "valid_from", "valid_until"),
                     flags=("verified", "requires_authorization"))
    at = p.cutoff.date()
    if (not basis or not basis["verified"] or not day(basis["date"]) <= day(basis["checked_on"]) <= at
            or not _valid_on(basis, at)):
        p.note(basis, "procedure_scope", "unknown",
               "Chuyển pháp chế kiểm lại nguồn, địa bàn, ngày tra cứu và thời hạn do người dùng cung cấp.")
        return False
    if basis["requires_authorization"]:
        auth = p.source("authorization", scope, labels=("representative", "procedure_revision"),
                        dates=("valid_from", "valid_until"), flags=("confirmed",))
        if (not auth or not auth["confirmed"] or auth["procedure_revision"] != basis["revision"]
                or not _valid_on(auth, at)):
            p.note(auth, "authorization_scope", "unknown",
                   "Kiểm lại bản trích ủy quyền theo lần sửa thủ tục và ngày chốt.")
            return False
    return True


def _responses(p, ctx):
    key = p.raw.get("rfi_id")
    if not key:
        return {}
    doc = ctx.json(key)
    check(isinstance(doc, dict) and doc.get("project") == p.raw["project"], "PERMIT_RFI_PROJECT")
    cutoff = instant(doc.get("as_of"))
    check(cutoff and cutoff <= p.cutoff, "PERMIT_RFI_DATE")
    result = controls_management.review("rfi_revision_review", {"source_id": key}, ctx)
    return {tuple(r[k] for k in MATCH): r for r in result["data"]["register"]}


def _key(row):
    return tuple(row[k] for k in KEY)


def permit(p, ctx):
    scope = {k: p.raw.get(k) for k in ("procedure_id", "locality")}
    check(all(label(v) for v in scope.values()), "PERMIT_SCOPE")
    verified = _procedure(p, scope)
    expected = {_key(r): r for r in p.series(
        "requirements", scope, key=KEY, labels=("unit", "method", "procedure_revision", "owner",
                                                *(kind + suffix for kind in SOURCES for suffix in ("_ref", "_revision"))),
        flags=("supplement_required",))}
    sources = [{_key(r): r for r in p.series(kind, scope, key=KEY,
                                            labels=("unit", "method"), qty=("value",))} for kind in SOURCES]
    requests = {_key(r): r for r in p.series(
        "requests", scope, key=KEY, labels=(*MATCH, "sheet", "receipt_id", "milestone", "owner", "change"),
        dates=("due",))}
    receipts = {_key(r): r for r in p.series(
        "receipts", scope, key=KEY, labels=(*MATCH, "receipt_id", "sheet"), flags=("confirmed",))}
    responses = _responses(p, ctx)
    if not expected:
        p.note(None, "permit_requirements", "unknown", "Chưa có danh mục chỉ tiêu cần đối chiếu.")
    opened, handoff, comparisons = [], [], []
    mismatches, overdue, extra = 0, 0, 0
    keys = set().union(expected, requests, receipts, *sources)
    for key in sorted(keys):
        need = expected.get(key)
        a, table, drawing = (s.get(key) for s in sources)
        request, receipt = requests.get(key), receipts.get(key)
        if not need:
            extra += 1
            p.note(a or table or drawing or request or receipt, "permit_extra", "unknown",
                   "Có nguồn ngoài danh mục chỉ tiêu đã giao, kiểm lại mã khối và chỉ tiêu.",
                   block=key[0], indicator=key[1])
            continue
        prior = responses.get(tuple(request[k] for k in MATCH)) if request else None
        reasons = []
        sources_ok = verified and need["procedure_revision"] == p.raw["procedure"].get("revision")
        if not sources_ok:
            reasons.append("Kiểm lại căn cứ thủ tục và ủy quyền")
        for kind, doc in zip(SOURCES, (a, table, drawing)):
            if not doc:
                reasons.append("Thiếu nguồn " + kind)
            elif (doc["ref"], doc["revision"]) != (need[kind + "_ref"], need[kind + "_revision"]):
                reasons.append("Sai mã hoặc lần sửa " + kind)
            elif doc["unit"] != need["unit"] or doc["method"] != need["method"]:
                reasons.append("Sai đơn vị hoặc cách đo " + kind)
        delta, table_delta, mismatch = None, None, False
        if not reasons:
            delta = drawing["value"] - a["value"]
            table_delta = table["value"] - a["value"]
            mismatch = bool(delta or table_delta)
            if mismatch:
                mismatches += 1
                unit = "m²" if need["unit"] == "m2" else need["unit"]
                reasons.append(f'{drawing["ref"]} {drawing["revision"]} trừ {a["ref"]} '
                               f'{delta.normalize():+f} {unit}, bảng chỉ tiêu trừ đơn '
                               f'{table_delta.normalize():+f} {unit}')

        needs_reply = need["supplement_required"] or request is not None or receipt is not None
        linked = bool(request and request["sheet"] == need["drawing_ref"]
                      and request["issue_revision"] == need["drawing_revision"])
        response_ok = False
        if needs_reply:
            if not linked:
                reasons.append("Thiếu phiếu yêu cầu hoặc sai lần phát hành tờ")
            else:
                if delta is not None:
                    handoff.append(dict(**select(drawing, *REF), **select(request, *MATCH, "milestone", "owner", "change"),
                                        kind="rfi", indicator=key[1], baseline=a["value"], value=drawing["value"],
                                        unit=need["unit"], basis_ref=a["ref"]))
                response_ok = bool(prior and prior["state"] == "answered" and delta is not None
                                   and prior.get("ref") == drawing["ref"]
                                   and prior.get("revision") == drawing["revision"]
                                   and prior.get("indicator") == key[1] and prior.get("unit") == need["unit"]
                                   and prior.get("basis_ref") == a["ref"]
                                   and quantity(prior.get("baseline")) == a["value"]
                                   and quantity(prior.get("value")) == drawing["value"])
                if not response_ok:
                    reasons.append("Chờ phản hồi đúng lần phát hành và trị số")
            if (not receipt or not request or not receipt["confirmed"] or
                    any(receipt[k] != request[k] for k in (*MATCH, "sheet", "receipt_id"))
                    or receipt["date"] < request["date"]):
                reasons.append("Thiếu biên nhận đúng hồ sơ và phiên bản")
            elif response_ok and (receipt.get("resubmission") is not True or receipt["date"] < prior["response_date"]):
                reasons.append("Thiếu biên nhận nộp lại sau phản hồi")
            if request and request["due"] < request["date"]:
                reasons.append("Hạn trước ngày yêu cầu, kiểm lại phiếu")
        pending = bool(reasons)
        late = bool(pending and request and request["date"] <= request["due"] < p.cutoff.date().isoformat())
        overdue += int(late)
        entry = dict(block=key[0], indicator=key[1], unit=need["unit"], method=need["method"],
                     delta=delta, table_delta=table_delta, receipt_id=request and request["receipt_id"],
                     issue_id=request and request["issue_id"], issue_revision=request and request["issue_revision"],
                     transmittal=request and request["transmittal"], due=request and request["due"],
                     overdue=late, response_matched=response_ok, owner=need["owner"],
                     response=prior and prior.get("response_ref"), state="open" if pending else "review")
        for prefix, doc in zip(SOURCES, (a, table, drawing)):
            for field in ("ref", "revision", "locator", "value", "unit"):
                entry[prefix + "_" + field] = doc and doc[field]
        comparisons.append(entry)
        if pending:
            opened.append(dict(entry, reasons=reasons))
        p.note(drawing or need, "permit_indicator", "fail" if mismatch else "unknown" if pending else "pass",
               ". ".join(reasons)[:512] if pending else "Các nguồn đã ghép khớp, chuyển người phụ trách rà.",
               recipient="Chủ trì thiết kế và pháp chế" if pending else "Trưởng nhóm pháp lý", **entry)
    p.data.update(comparisons=comparisons, open_items=opened, rfi_inputs=handoff, submitted=False)
    return p.finish("Thiết kế rà số liệu, pháp chế xác minh căn cứ. Không tự kết luận cấp phép hoặc nộp hồ sơ.",
                    indicators=len(comparisons), discrepancies=mismatches, open_items=len(opened),
                    overdue=overdue, extra_indicators=extra, procedure_evidence=verified)
