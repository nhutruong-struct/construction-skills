"""Review a BIM client's explicit requirement-to-evidence links."""

from collections import Counter
from functools import lru_cache

from servers.onboarding_schema import obj, pick
from servers.package_common import (
    DAY, KEY, REPORT_ROW, SOURCE, TEXT, Evidence, array, asset, document, group, nullable, row,
)


_REQUIREMENT = obj(id=KEY, priority=pick("mandatory", "advisory"),
                   basis=pick("contract", "client_requirement", "recommendation", "current_state"),
                   objective=TEXT, user=TEXT, deliverable=TEXT, format=TEXT, target_revision=KEY,
                   objects=TEXT, criterion=nullable(TEXT), check_method=TEXT, reviewer=TEXT,
                   owner=TEXT, due=nullable(DAY), source=SOURCE)
REQUIREMENTS = document("bim-requirements-v1", revision=KEY, scope=KEY, milestone=KEY,
                        requirements=array(_REQUIREMENT, 512, 1))
SCOPE = document("bim-requirements-scope-v1", scope=KEY, milestone=KEY,
                 requirements_revision=KEY, client_decision_owner=TEXT,
                 pilot=obj(area=TEXT, readiness_condition=TEXT, recipients=array(TEXT, 24, 1, distinct=True),
                           alternatives=array(obj(id=KEY, resources=TEXT, gaps=TEXT,
                                                  owner=TEXT, milestone=KEY, cost_basis=nullable(SOURCE)), 12)))
_RESULT = pick("pass", "fail", "unknown")
EVIDENCE = document("bim-requirement-evidence-v1",
                    links=array(obj(id=KEY, requirement_id=KEY, scope=KEY, milestone=KEY,
                                    format=TEXT, confirmer=TEXT, source=SOURCE,
                                    report=nullable(REPORT_ROW), outcome=_RESULT), 2048))
CONFIRMATIONS = document("bim-requirement-confirmations-v1", scope=KEY, milestone=KEY, revision=KEY,
                         records=array(obj(locator=TEXT, requirement_id=KEY, format=TEXT, confirmer=TEXT,
                                           outcome=_RESULT, basis=nullable(SOURCE), report=nullable(REPORT_ROW)),
                                       2048, 1))


_MESSAGES = {
    "supported": ("pass", "Có bằng chứng phù hợp với yêu cầu, phạm vi, mốc và lần sửa."),
    "missing": ("unknown", "Chưa có bằng chứng cho yêu cầu trong mốc này."),
    "wrong_revision": ("unknown", "Có bằng chứng đúng phạm vi và mốc nhưng khác lần sửa yêu cầu."),
    "not_met": ("fail", "Bằng chứng phù hợp cho thấy chưa đáp ứng yêu cầu."),
    "conflicting": ("unknown", "Có bằng chứng trái chiều, cần người xác nhận đối chiếu."),
    "insufficient": ("unknown", "Căn cứ chưa đủ về phạm vi, định dạng, người xác nhận hoặc phép kiểm."),
    "invalid_requirement": ("unknown", "Thiếu tiêu chí đo được, căn cứ không hợp lệ hoặc trùng mã yêu cầu."),
}


def _read_confirmations(ctx, key):
    try:
        doc = asset(ctx, key, CONFIRMATIONS)
    except ValueError:
        return None, {}
    return doc, group(doc["records"], lambda item: item["locator"])


def _link_state(link, requirement, scope, evidence, confirmations, duplicate, reused):
    if duplicate or reused:
        return "ambiguous"
    if link["scope"] != scope["scope"] or link["milestone"] != scope["milestone"]:
        return "outside_scope"
    source = link["source"]
    if (link["format"] != requirement["format"] or link["confirmer"] != requirement["reviewer"]
            or not evidence.source(source)):
        return "unverified"
    doc, by_locator = confirmations(source["asset_id"])
    entries = by_locator.get(source["locator"], [])
    if (doc is None or len(entries) != 1 or doc["revision"] != source["revision"]
            or any(doc[key] != link[key] for key in ("scope", "milestone"))):
        return "unbound_source"
    confirmed = entries[0]
    if any(confirmed[key] != link[key] for key in ("requirement_id", "format", "confirmer", "report")):
        return "unbound_source"
    basis = confirmed["basis"]
    if basis is not None and (basis["asset_id"] == source["asset_id"] or not evidence.source(basis)):
        return "unverified_basis"
    if source["revision"] != requirement["target_revision"]:
        return "wrong_revision"
    if confirmed["outcome"] != link["outcome"]:
        return "contradicted_by_source"
    if link["report"] is not None:
        observed = evidence.report(link["report"])
        if observed is None or observed["outcome"] not in {"pass", "fail"}:
            return "unverified_report"
        if observed["outcome"] != link["outcome"]:
            return "contradicted_by_report"
    return link["outcome"]


def _verdict(states):
    if not states:
        return "missing"
    if states & {"contradicted_by_report", "contradicted_by_source"} or {"pass", "fail"} <= states:
        return "conflicting"
    if "fail" in states:
        return "not_met"
    if "pass" in states:
        return "supported"
    if "wrong_revision" in states and states <= {"wrong_revision", "outside_scope"}:
        return "wrong_revision"
    return "insufficient"


def _location(item):
    citation = item["source"]
    return citation["asset_id"], citation["locator"]


def review(args, ctx):
    requirements = asset(ctx, args["requirements_id"], REQUIREMENTS)
    scope = asset(ctx, args["scope_id"], SCOPE)
    supplied = asset(ctx, args["evidence_id"], EVIDENCE)["links"]
    if (requirements["scope"] != scope["scope"] or requirements["milestone"] != scope["milestone"]
            or requirements["revision"] != scope["requirements_revision"]):
        raise ValueError("PACKAGE_REQUIREMENTS_SCOPE_MISMATCH")
    evidence = Evidence(ctx)
    confirmations = lru_cache(maxsize=64)(lambda key: _read_confirmations(ctx, key))
    by_requirement = group(requirements["requirements"], lambda item: item["id"])
    links = group(supplied, lambda item: item["requirement_id"])
    link_ids = Counter(item["id"] for item in supplied)
    locations = group(supplied, _location)
    rows, decisions = [], []
    mandatory, all_states = Counter(), Counter()
    excluded = 0
    for key, items in by_requirement.items():
        requirement = items[0]
        evidence_rows = []
        for link in links.get(key, []):
            reused = len({item["requirement_id"] for item in locations[_location(link)]}) > 1
            state = _link_state(link, requirement, scope, evidence, confirmations, link_ids[link["id"]] > 1, reused)
            evidence_rows.append(dict(**link, state=state))
        if (len(items) != 1 or requirement["criterion"] is None
                or not evidence.source(requirement["source"])):
            verdict = "invalid_requirement"
        else:
            verdict = _verdict({item["state"] for item in evidence_rows})
        all_states[verdict] += 1
        is_mandatory = any(item["priority"] == "mandatory" for item in items)
        outcome, message = _MESSAGES[verdict]
        if is_mandatory:
            mandatory[verdict] += 1
            if verdict != "supported":
                decisions.append(dict(requirement_id=key, state=verdict, criterion=requirement["criterion"],
                                      next_owner=requirement["owner"], confirmer=requirement["reviewer"],
                                      decision_owner=scope["client_decision_owner"], due=requirement["due"]))
        rows.append(row(key, "BIM_REQUIREMENT", outcome, message, state=verdict,
                        scope=scope["scope"], milestone=scope["milestone"],
                        requirements_revision=requirements["revision"], decision_owner=scope["client_decision_owner"],
                        requirement=requirement, evidence=evidence_rows, mandatory=is_mandatory))

    for key in sorted(links.keys() - by_requirement.keys()):
        excluded += len(links[key])
        rows.append(row(key, "BIM_REQUIREMENT_UNLISTED", "warning", "Bằng chứng trỏ đến mã yêu cầu chưa được kê.",
                        link_ids=[item["id"] for item in links[key]]))
    pilot = scope["pilot"]
    alternatives = []
    for alt in pilot["alternatives"]:
        cost = alt["cost_basis"]
        alternatives.append(dict(**alt, cost_basis_verified=cost is not None and evidence.source(cost)))
    summary = dict(requirements=len(by_requirement), mandatory=sum(mandatory.values()),
                   supported=mandatory["supported"], missing=mandatory["missing"],
                   wrong_revision=mandatory["wrong_revision"], pending=len(decisions),
                   not_met=mandatory["not_met"], conflicting=mandatory["conflicting"],
                   insufficient=mandatory["insufficient"], invalid_requirements=all_states["invalid_requirement"],
                   advisory_supported=all_states["supported"] - mandatory["supported"], unmatched_evidence=excluded,
                   ready_for_client_review=bool(mandatory) and not decisions)
    return dict(rows=rows, summary=summary,
                data=dict(decision_items=decisions, pilot=dict(pilot, alternatives=alternatives),
                          status="needs_clarification" if decisions or not mandatory else "client_review_draft"))
