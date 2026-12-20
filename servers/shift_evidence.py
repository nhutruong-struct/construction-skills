"""Follow QA and HSE records through explicit inspection rounds."""

from collections import Counter

from servers.onboarding_schema import obj, pick
from servers.package_common import DAY, FLAG, KEY, NUMBER, TEXT, array, document, group, nullable, overdue, row
from servers.shift_common import BASE, LINE, STAMP, identity, ready, same, scoped, stamp, unique_rows


_ROUND = {"type": "integer", "minimum": 1, "maximum": 999}
_TRACK = dict(**LINE, case_revision=KEY, round=_ROUND, area=KEY)
_PROOF = dict(**_TRACK, document_id=KEY, locator=TEXT, reviewer=nullable(TEXT), reviewed_at=nullable(STAMP),
              result=pick("accepted", "rejected", "pass", "fail", "recorded"))
_QA_CASE = obj(**_TRACK, inspection_id=KEY, itp_item=KEY, itp_revision=KEY, drawing_id=KEY, drawing_revision=KEY,
               material_lot=nullable(KEY), ncr_id=nullable(KEY), ncr_status=pick("none", "open", "closed", "unknown"),
               hold_status=pick("not_required", "open", "released", "unknown"), due=nullable(DAY),
               qa_reviewer=TEXT, supervisor=TEXT, official_result=pick("accepted", "rejected", "not_recorded"))
_QA_CASE["properties"].update(required_measurement=FLAG, measurement_unit=TEXT)
_QA_PROOF = obj(**_PROOF, inspection_id=KEY, itp_item=KEY,
                kind=pick("drawing", "itp", "material", "record", "photo", "measurement", "hold_release", "ncr_closure",
                          "qa_confirm", "supervisor_confirm"),
                ncr_id=nullable(KEY), material_lot=nullable(KEY),
                measurement=nullable(obj(value=NUMBER, unit=TEXT)))
QA = document("site-evidence-qa-v1", **BASE, role_id=pick("vn-site-qa-qc"), qa_contact=TEXT,
              cases=array(_QA_CASE, 512), evidence=array(_QA_PROOF, 3072))
_HSE_CASE = obj(**_TRACK, observation_id=KEY, crew_id=KEY, status=pick("open", "corrected", "closed"),
                owner=nullable(TEXT), reviewer=TEXT, due=nullable(DAY))
_HSE_PROOF = obj(**_PROOF, observation_id=KEY, kind=pick("before_photo", "after_photo", "reinspection", "closure"))
HSE = document("site-evidence-hse-v1", **BASE, role_id=pick("vn-hse-engineer"), hse_contact=TEXT,
               emergency_active=FLAG, emergency_contact=nullable(TEXT), cases=array(_HSE_CASE, 512),
               evidence=array(_HSE_PROOF, 3072))


def _emergency(doc):
    contact = doc.get("emergency_contact")
    if type(contact) is not str or not contact.strip() or len(contact) > 240 or not contact.isprintable():
        contact = "Đầu mối khẩn cấp của dự án"
    line = row("HSE", "SHIFT_HSE_EMERGENCY", "fail", "Dừng tổng hợp ca. Báo ngay đầu mối khẩn cấp của dự án.",
               state="CHO", recipient=contact)
    return dict(rows=[line], summary=dict(emergency_blocked=True, cases=0, reviewed_cases=0, pending=0, closed=0),
                data=dict(role_id="vn-hse-engineer", status="emergency_escalation", recipient=contact))


def _find(proofs, kind, predicate):
    candidates = [proof for proof in proofs if proof["kind"] == kind and predicate(proof)]
    return next(iter(candidates), None) if len(candidates) == 1 else None


def _affirmed(proof, person):
    return proof["reviewed_at"] is not None and proof["reviewer"] == person and proof["result"] in {"pass", "accepted"}


def _qa(case, proofs, doc):
    missing = []
    qa = case["qa_reviewer"]
    supervisor = case["supervisor"]
    if not _find(proofs, "drawing", lambda p: p["document_id"] == case["drawing_id"]
                 and p["revision"] == case["drawing_revision"] and p["result"] not in {"fail", "rejected"}):
        missing.append("bản vẽ đúng số hiệu và lần sửa")
    if not _find(proofs, "itp", lambda p: p["revision"] == case["itp_revision"]
                 and p["result"] not in {"fail", "rejected"}):
        missing.append("mục ITP đúng lần sửa")
    if case["material_lot"] and not _find(proofs, "material", lambda p: p["material_lot"] == case["material_lot"]
                                          and p["result"] not in {"fail", "rejected"}):
        missing.append("phiếu vật tư đúng mã lô")
    if case.get("required_measurement") or "measurement_unit" in case:
        if not any(p["kind"] == "measurement" and p["measurement"] is not None
                   and p["result"] not in {"fail", "rejected"} for p in proofs):
            missing.append("phiếu đo bắt buộc đúng lô, vòng kiểm và đơn vị")
    official = case["official_result"]
    record = _find(proofs, "record", lambda p: p["result"] == official and p["reviewed_at"] is not None)
    if record is None:
        missing.append("biên bản có kết luận gốc khớp vòng kiểm")
    qa_record = _find(proofs, "qa_confirm", lambda p: _affirmed(p, qa))
    supervisor_record = _find(proofs, "supervisor_confirm", lambda p: _affirmed(p, supervisor))
    if qa_record is None:
        missing.append("xác nhận QA/QC")
    if supervisor_record is None:
        missing.append("xác nhận giám sát")
    hold = case["hold_status"]
    if hold in {"open", "unknown"} or (hold == "released" and not _find(proofs, "hold_release", lambda p: _affirmed(p, supervisor))):
        missing.append("xác nhận xử lý điểm dừng")
    ncr = case["ncr_status"]
    ncr_id = case["ncr_id"]
    if (ncr in {"open", "unknown"} or (ncr == "none" and ncr_id is not None)
            or (ncr == "closed" and (ncr_id is None or not _find(proofs, "ncr_closure",
                                                                lambda p: p["ncr_id"] == ncr_id and _affirmed(p, qa))))):
        missing.append(f"xác nhận báo cáo không phù hợp {ncr_id or 'chưa rõ mã'}")
    if any(item["kind"] in {"measurement", "record", "hold_release", "ncr_closure", "qa_confirm", "supervisor_confirm"}
           and item["result"] in {"fail", "rejected"} for item in proofs):
        missing.append("xử lý dòng kết quả không đạt trong vòng kiểm")
    return (missing, doc["qa_contact"], dict(record_id=record["document_id"] if record else None,
                                             official_result=official, qa_confirmed=qa_record is not None,
                                             supervisor_confirmed=supervisor_record is not None,
                                             itp_item=case["itp_item"], ncr_id=ncr_id, ncr_status=ncr, hold_status=hold))


def _hse(case, proofs, doc):
    missing = []
    owner = case["owner"]
    if owner is None:
        missing.append("phân công đầu mối tiếp nhận")
    reinspection = _find(proofs, "reinspection", lambda p: _affirmed(p, case["reviewer"]))
    if reinspection is None:
        missing.append("xác nhận kiểm lại của cán bộ HSE")
    closure = _find(proofs, "closure", lambda p: _affirmed(p, case["reviewer"]))
    if (closure is None or case["status"] != "closed"
            or (reinspection is not None and stamp(closure["reviewed_at"]) < stamp(reinspection["reviewed_at"]))):
        missing.append("xác nhận đóng việc đúng vòng và sau kiểm lại")
    if any(item["kind"] in {"reinspection", "closure"} and item["result"] in {"fail", "rejected"} for item in proofs):
        missing.append("xử lý kết quả kiểm lại không đạt")
    return missing, owner or doc["hse_contact"], dict(original_status=case["status"], owner=owner,
                                                      reinspected=reinspection is not None,
                                                      closure_id=closure["document_id"] if closure else None)


def _checks(case, items, source, doc, qa):
    verified, excluded, reasons = [], [], []
    for item in items:
        date = stamp(item["reviewed_at"]).date().isoformat() if item["reviewed_at"] else None
        reason = None
        if (not source.link(item) or item["case_revision"] != case["case_revision"] or item["area"] != case["area"]
                or (qa and item["itp_item"] != case["itp_item"]) or (date is not None and date > doc["as_of"])):
            reason = source.explanation(item) or "Sai ngày, lần sửa, mục ITP hoặc phạm vi."
        elif qa and (item["kind"] == "measurement" or (item["measurement"] is not None and item["material_lot"])):
            if item["material_lot"] != case["material_lot"]:
                reason = f'Phiếu đo ghi lô {item["material_lot"] or "chưa rõ"}, hồ sơ ghi {case["material_lot"] or "chưa rõ"}.'
            elif item["kind"] == "measurement" and (not item["measurement"] or
                   ("measurement_unit" in case and item["measurement"]["unit"] != case["measurement_unit"])):
                reason = "Phiếu thiếu số đo hoặc khác đơn vị yêu cầu."
        if reason is None:
            verified.append(item)
        else:
            excluded.append(item)
            reasons.append(dict(**identity(item), document_id=item["document_id"], reason=reason))
    return verified, excluded, reasons


def review(doc, source_id, ctx):
    is_hse = doc.get("role_id") == "vn-hse-engineer" or doc.get("profile") == "site-evidence-hse-v1"
    if is_hse and doc.get("emergency_active") is True:
        return _emergency(doc)
    source = ready(doc, HSE if is_hse else QA, source_id, ctx)
    code = "observation_id" if is_hse else "inspection_id"
    contact = doc["hse_contact"] if is_hse else doc["qa_contact"]
    records = group(doc["cases"], lambda item: item[code])
    evidence = group(doc["evidence"], lambda item: (item[code], item["round"]))
    record_conflicts = {item[code] for copies in unique_rows(doc["cases"]).values() if same(copies) is None for item in copies}
    proof_conflicts = {(item[code], item["round"]) for copies in unique_rows(doc["evidence"]).values()
                       if same(copies) is None for item in copies}
    notes, drafts = [], []
    counts = Counter()
    processed = set()
    for key, items in records.items():
        rounds = group(items, lambda item: item["round"])
        latest = max(rounds)
        for cycle, copies in sorted(rounds.items()):
            case = same(copies)
            proofs = evidence.get((key, cycle), [])
            processed.add((key, cycle))
            base = copies[0]
            historical = cycle != latest
            if historical:
                counts["historical"] += 1
                notes.append(row(key, "SHIFT_REVIEW_HISTORY", "info", "Giữ kết luận và bằng chứng gốc của vòng trước.",
                                 round=cycle, case_revision=base["case_revision"], originals=copies, evidence=proofs))
                continue
            duplicate_proof = group(proofs, lambda item: (item["kind"], item["document_id"], item["locator"]))
            proof_rows = [entry for values in duplicate_proof.values() if (entry := same(values)) is not None]
            verified, excluded, reasons = _checks(base, proof_rows, source, doc, not is_hse)
            missing, recipient, fields = (_hse if is_hse else _qa)(base, verified, doc)
            if (case is None or key in record_conflicts or not scoped(doc, base) or not source.link(base)):
                missing.insert(0, "mã ghi nhận, phạm vi và lần sửa của vòng kiểm")
            if ((key, cycle) in proof_conflicts or any(same(values) is None for values in duplicate_proof.values())):
                missing.insert(0, "các dòng chứng cứ trùng mã nhưng khác nội dung")
            # An unrelated lot is not evidence for this case, including a failed test.
            # The required checks above still have to be satisfied by the correct lot.
            if any(is_hse or e["kind"] != "measurement" or e["material_lot"] == base["material_lot"]
                   or source.conflict(e) for e in excluded):
                missing.append("phiếu bị loại do sai nguồn, ngày, lần sửa hoặc phạm vi")
            is_pending = bool(missing)
            is_late = is_pending and overdue(base["due"], doc["as_of"])
            counts["pending"] += is_pending
            counts["overdue"] += is_late
            counts["verified"] += not is_pending
            counts["closed"] += is_hse and not is_pending
            counts["unassigned"] += is_hse and base["owner"] is None
            counts["excluded"] += len(excluded)
            draft = dict(case_id=key, area=base["area"], round=cycle, case_revision=base["case_revision"],
                         due=base["due"], overdue=is_late, recipient=recipient, state="CHO" if is_pending else "DA_DOI_CHIEU",
                         missing=missing, originals=copies, evidence=proofs, excluded_sources=reasons, **fields)
            drafts.append(draft)
            detail = ("Cần bổ sung " + ", ".join(missing) + ".") if missing else (
                "Đã thấy xác nhận đóng và kiểm lại đúng vòng." if is_hse else "Đã đối chiếu hồ sơ và kết luận gốc của vòng kiểm.")
            notes.append(row(key, "SHIFT_HSE" if is_hse else "SHIFT_QA", "unknown" if is_pending else "pass", detail, **draft))
            for proof, reason in zip(excluded, reasons):
                if not is_hse and proof["kind"] == "measurement":
                    notes.append(row(proof["row_id"], "SHIFT_QA_EXCLUDED_MEASUREMENT", "warning", reason["reason"],
                                     case_id=key, round=cycle, original=proof, recipient=recipient))
    for key, cycle in sorted(evidence.keys() - processed):
        notes.append(row(key, "SHIFT_EVIDENCE_UNLISTED", "warning", "Bằng chứng chưa ghép được mã ghi nhận và vòng kiểm.",
                         round=cycle, originals=evidence[key, cycle], recipient=contact))
    summary = dict(emergency_blocked=False, cases=len(records), reviewed_cases=counts["verified"], pending=counts["pending"],
                   overdue=counts["overdue"], closed=counts["closed"], unassigned=counts["unassigned"],
                   historical_rounds=counts["historical"], excluded_evidence=counts["excluded"],
                   orphan_rounds=len(evidence.keys() - processed))
    return dict(rows=notes, summary=summary, data=dict(source_checks=source.report(), role_id=doc["role_id"], scope=doc["scope"], shift=doc["shift"],
                work_day=doc["work_day"], as_of=doc["as_of"], cases=drafts, status="draft"))
