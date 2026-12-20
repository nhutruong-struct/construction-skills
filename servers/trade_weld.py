"""Tie weld inspection history to an explicit original weld and repair number."""

from collections import Counter

from servers.onboarding_schema import obj, pick
from servers.package_common import DAY, KEY, TEXT, array, document, group, nullable, row
from servers.shift_common import BASE, LINE, ready, same, scoped


_COUNT = dict(type="integer", minimum=0, maximum=10000)
_IDENTITY = dict(area=KEY, element_id=KEY, weld_id=KEY, repair_no=_COUNT)
_WELD = obj(**LINE, **_IDENTITY, map_revision=KEY, welder_id=nullable(KEY), wps_id=nullable(KEY), material_lot=nullable(KEY),
            performed_on=DAY, reported_shift=KEY)
_INSPECTION = obj(**LINE, **_IDENTITY, map_revision=KEY, report_id=KEY, inspection_no=_COUNT, inspected_on=DAY,
                  kind=pick("ndt", "visual", "record", "photo"), reviewer=nullable(TEXT), result=pick("pass", "fail", "pending"))
SCHEMA = document("weld-history-v1", **BASE, role_id=pick("vn-welder"), welding_contact=TEXT, qa_contact=TEXT,
                  welds=array(_WELD, 2048, 1), inspections=array(_INSPECTION, 4096))


def _key(item):
    return item["element_id"], item["weld_id"], item["repair_no"]


def _inspections(weld, items, source, as_of, clash):
    reports, unmatched = [], []
    for copies in group(items, lambda i: (i["kind"], i["inspection_no"])).values():
        test = same(copies)
        if (test is None or any(i["row_id"] in clash for i in copies) or not source.link(test)
                or test["map_revision"] != weld["map_revision"] or test["area"] != weld["area"]
                or not weld["performed_on"] <= test["inspected_on"] <= as_of):
            unmatched.extend(copies)
            continue
        reports.append(test)
    candidates = [test for test in reports if test["kind"] != "photo"]
    if not candidates:
        return None, reports, unmatched
    latest_index = max(item["inspection_no"] for item in candidates)
    latest = [item for item in candidates if item["inspection_no"] == latest_index]
    values = {item["result"] for item in latest}
    if (len(values) != 1 or any(item["reviewer"] is None for item in latest)
            or max(x["inspected_on"] for x in latest) < max(x["inspected_on"] for x in candidates)):
        return None, reports, unmatched
    return latest, reports, unmatched


def review(doc, source_id, ctx):
    source = ready(doc, SCHEMA, source_id, ctx)
    items = group(doc["welds"], _key)
    by_weld_id = group(doc["welds"], lambda item: item["weld_id"])
    duplicated_ids = {key for key, copies in group(doc["welds"], lambda item: item["row_id"]).items() if same(copies) is None}
    observed = group(doc["inspections"], _key)
    # Check line identities before grouping by joint, so an edited weld ID cannot reuse a report line.
    clash = {key for key, copies in group(doc["inspections"], lambda i: i["row_id"]).items() if same(copies) is None}
    notes, records, counts = [], [], Counter()
    for key, entries in items.items():
        element, weld_id, repair = key
        weld = entries[0]
        latest, checks, excluded = _inspections(weld, observed.get(key, []), source, doc["as_of"], clash)
        verified_weld = (same(entries) is not None and not any(i["row_id"] in duplicated_ids for i in entries)
                         and len({i["element_id"] for i in by_weld_id[weld_id]}) == 1 and source.link(weld) and scoped(doc, weld)
                         and weld["performed_on"] <= doc["as_of"])
        in_shift = weld["performed_on"] == doc["work_day"] and weld["reported_shift"] == doc["shift"]
        pending = []
        if not verified_weld:
            pending.append("Xác minh mã mối gốc, cấu kiện, lần sửa hoặc nguồn nhật ký.")
        if not all(weld[k] for k in ("welder_id", "wps_id", "material_lot")):
            pending.append("Thiếu mã thợ, mã quy trình hàn hoặc lô vật liệu.")
        if excluded:
            pending.append("Có phiếu sai nguồn, thời điểm, lần sửa sơ đồ hoặc mã lượt kiểm.")
        result = latest[0]["result"] if latest else None
        if result is None or result == "pending":
            pending.append("Chờ báo cáo kiểm đúng lượt sửa và kết luận gốc.")
        if result == "fail":
            pending.append("Báo cáo gốc chưa đạt, chuyển người phụ trách rà lại.")
        if in_shift and verified_weld:
            counts["repairs" if repair else "new_welds"] += 1
        counts["inspected"] += bool(latest and verified_weld)
        counts["pending"] += bool(pending)
        draft = dict(weld_id=weld_id, element_id=element, repair_no=repair, in_shift=in_shift, result_as_recorded=result,
                     inspection_round=latest[0]["inspection_no"] if latest else None,
                     reports=[item["report_id"] for item in latest or []], records=checks, excluded=excluded, originals=entries,
                     state="CHO" if pending else "DA_DOI_CHIEU", recipient=doc["welding_contact"], qa_contact=doc["qa_contact"])
        records.append(draft)
        notes.append(row(weld_id, "WELD_HISTORY", "fail" if result == "fail" else "unknown" if pending else "pass",
                         " ".join(pending) if pending else "Có báo cáo khớp mối, cấu kiện và đúng lượt sửa.", **draft))
    for key in sorted(observed.keys() - items.keys()):
        notes.append(row(key[1], "WELD_INSPECTION_UNLINKED", "unknown", "Báo cáo chưa ghép được cấu kiện, mối hoặc lượt sửa.",
                         element_id=key[0], repair_no=key[2], originals=observed[key], recipient=doc["qa_contact"]))
    return dict(rows=notes, summary=dict(new_welds=counts["new_welds"], repairs=counts["repairs"], inspected=counts["inspected"],
                                        pending=counts["pending"], unmatched_inspection_groups=len(observed.keys() - items.keys())),
                data=dict(source_checks=source.report(), status="draft", scope=doc["scope"], shift=doc["shift"], history=records))
