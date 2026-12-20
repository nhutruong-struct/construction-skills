"""Join installation records to evidence for the same system and run."""

from collections import Counter

from servers.onboarding_schema import obj, pick
from servers.package_common import FLAG, KEY, TEXT, array, document, group, nullable, row
from servers.shift_common import BASE, LINE, QTY, STAMP, ready, same, scoped, stamp


_RUN = dict(area=KEY, level=KEY, room=KEY, system=KEY, route_id=KEY, start_point=KEY, end_point=KEY, drawing_revision=KEY)
_CASE = obj(**LINE, **_RUN, case_id=KEY, drawing_id=KEY, quantity=nullable(QTY), unit=pick("m", "point", "ea"),
            material_codes=array(KEY, 24, distinct=True), route_changed=FLAG)
_PROOF = obj(**LINE, **_RUN, case_id=KEY, document_id=KEY, locator=TEXT, reviewed_at=nullable(STAMP),
             reviewer=nullable(TEXT), kind=pick("drawing", "photo", "material", "test", "acceptance", "change_authorization"),
             material_code=nullable(KEY), conclusion=pick("recorded", "pass", "fail", "accepted", "rejected"))
SCHEMA = document("mep-installation-handover-v1", **BASE, role_id=pick("vn-mep-installer"), mep_contact=TEXT,
                  qa_contact=TEXT, cases=array(_CASE, 1024, 1), evidence=array(_PROOF, 4096))


def _signed(entries, kind, conclusions):
    return [item for item in entries if item["kind"] == kind and item["conclusion"] in conclusions
            and item["reviewer"] is not None and item["reviewed_at"] is not None]


def review(doc, source_id, ctx):
    source = ready(doc, SCHEMA, source_id, ctx)
    cases = group(doc["cases"], lambda item: item["case_id"])
    paths = group(doc["cases"], lambda item: tuple(item[k] for k in _RUN if k != "drawing_revision"))
    duplicate_cases = {entry["case_id"] for values in paths.values() if len({r["case_id"] for r in values}) > 1 for entry in values}
    duplicate_cases.update(entry["case_id"] for values in group(doc["cases"], lambda item: item["row_id"]).values()
                           if same(values) is None for entry in values)
    notes, drafts, counts = [], [], Counter()
    evidence = group(doc["evidence"], lambda item: item["case_id"])
    conflicts = {entry["case_id"] for values in group(doc["evidence"], lambda item: item["row_id"]).values()
                 if same(values) is None for entry in values}
    for key, entries in cases.items():
        case = entries[0]
        pending, matched, removed = [], [], []
        raw = evidence.get(key, [])
        for packed in group(raw, lambda item: (item["kind"], item["document_id"], item["locator"])).values():
            proof = same(packed)
            if (proof is None or not source.link(proof) or any(proof[k] != case[k] for k in _RUN)
                    or (proof["reviewed_at"] is not None and stamp(proof["reviewed_at"]).date().isoformat() > doc["as_of"])):
                removed.extend(packed)
            else:
                matched.append(proof)
        linked = source.link(case)
        # A disputed route-change flag blocks acceptance, without erasing independently matched quantities or tests.
        if not linked:
            pending.append(source.explanation(case))
        production_ok = (same(entries) is not None and key not in duplicate_cases
                         and (linked or source.changed_only(case, "route_changed")) and scoped(doc, case)
                         and case["quantity"] is not None and (case["unit"] == "m" or case["quantity"] % 1 == 0)
                         and case["start_point"] != case["end_point"])
        if not production_ok:
            pending.append("Đối chiếu tuyến, nguồn nhật ký, điểm đầu cuối hoặc số lượng đã lắp.")
        if removed or key in conflicts:
            pending.append("Có phiếu chưa khớp lượt kiểm, vị trí, tuyến/mạch, nguồn hoặc đầu cuối.")
        drawing = [item for item in matched if item["kind"] == "drawing" and item["document_id"] == case["drawing_id"]
                   and item["revision"] == case["drawing_revision"] and item["conclusion"] not in {"fail", "rejected"}]
        if len(drawing) != 1:
            pending.append("Bổ sung bản vẽ đúng số hiệu và lần sửa.")
        negative = [item for item in matched if item["conclusion"] in {"fail", "rejected"}]
        if negative:
            pending.append("Còn chứng từ không đạt hoặc bị từ chối. Đối chiếu " +
                           ", ".join(item["document_id"] for item in negative[:3]) + ".")
        if not any(item["kind"] == "photo" and item["conclusion"] not in {"fail", "rejected"} for item in matched):
            pending.append("Bổ sung ảnh đúng vị trí và tuyến.")
        materials = {item["material_code"] for item in matched if item["kind"] == "material"
                     and item["conclusion"] not in {"fail", "rejected"}}
        if not set(case["material_codes"]) <= materials:
            pending.append("Bổ sung phiếu đúng mã vật tư đã lắp.")
        changes = _signed(matched, "change_authorization", {"pass", "accepted"}) if case["route_changed"] else []
        if case["route_changed"] and len(changes) != 1:
            pending.append("Tuyến đổi hướng đang chờ căn cứ được xác nhận.")
        tests = _signed(matched, "test", {"pass", "fail", "rejected"})
        test_pass = (production_ok and key not in conflicts and bool(tests)
                     and not any(item["kind"] == "test" for item in negative + removed))
        if not test_pass:
            pending.append("Chờ phiếu thử đúng tuyến và kết quả của người kiểm.")
        acceptances = _signed(matched, "acceptance", {"accepted", "rejected"})
        accepted = (not pending and len(acceptances) == 1 and acceptances[0]["conclusion"] == "accepted"
                    and stamp(acceptances[0]["reviewed_at"]) >= max(stamp(item["reviewed_at"]) for item in tests + changes))
        if not accepted:
            pending.append("Chưa có biên bản nghiệm thu phù hợp.")
        counts["installed"] += production_ok
        counts["tested"] += test_pass
        counts["accepted"] += accepted
        draft = dict(case_id=key, **{k: case[k] for k in _RUN}, quantity=case["quantity"] if production_ok else None,
                     unit=case["unit"], test_documents=[item["document_id"] for item in tests],
                     acceptance_document=acceptances[0]["document_id"] if accepted else None,
                     state="DA_DOI_CHIEU" if accepted else "CHO", pending=pending, originals=entries, evidence=raw,
                     excluded_evidence=removed, recipient=doc["mep_contact"], qa_contact=doc["qa_contact"])
        drafts.append(draft)
        notes.append(row(key, "MEP_HANDOVER", "pass" if accepted else "unknown",
                         (" ".join(pending) if pending else "Đã đối chiếu nhật ký lắp đặt, phiếu thử và biên bản nghiệm thu."), **draft))
    for key in sorted(evidence.keys() - cases.keys()):
        notes.append(row(key, "MEP_EVIDENCE_UNLINKED", "warning", "Chứng từ không có mã tuyến trong danh mục bàn giao.",
                         evidence=evidence[key], recipient=doc["mep_contact"]))
    return dict(rows=notes, summary=dict(runs=len(cases), installed_runs=counts["installed"], tested_runs=counts["tested"],
                                        accepted_runs=counts["accepted"], pending_runs=len(cases) - counts["accepted"]),
                data=dict(source_checks=source.report(), status="draft", role_id=doc["role_id"], scope=doc["scope"], shift=doc["shift"], runs=drafts))
