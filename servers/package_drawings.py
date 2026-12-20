"""Review one shop drawing package, including individual dimension segments."""

from collections import Counter, defaultdict, deque
from decimal import Decimal

from servers.onboarding_schema import obj, pick
from servers.package_common import (
    DAY, FLAG, KEY, NUMBER, OUTCOME, REPORT_ROW, SOURCE, TEXT, Evidence, array,
    asset, document, group, nullable, overdue, row,
)


_PACKAGE = dict(scope=KEY, discipline=KEY, package_revision=KEY)
_REV_REF = obj(id=KEY, revision=KEY)
_LAYOUT = obj(title_block=nullable(FLAG), scale=nullable(FLAG), viewport=nullable(FLAG), print=nullable(FLAG))
_SHEET = obj(id=KEY, number=KEY, revision=KEY, title=TEXT, owner=TEXT, reviewer=TEXT,
             due=nullable(DAY), source=SOURCE, references=array(_REV_REF, 32, 1),
             detail_ids=array(KEY, 32, distinct=True), chain_ids=array(KEY, 32, distinct=True),
             required_checks=array(KEY, 32, distinct=True), dimension_exempt_reason=nullable(TEXT),
             layout=_LAYOUT)
REGISTER = document("shop-register-v1", **_PACKAGE, sheets=array(_SHEET, 256, 1))
REFERENCES = document("shop-references-v1", **_PACKAGE,
                      references=array(obj(id=KEY, kind=pick("design", "change", "survey", "method", "material", "xref"),
                                           status=pick("allowed", "superseded", "unverified"),
                                           source=SOURCE, basis_checked=nullable(FLAG)), 1024))
DETAILS = document("shop-details-v1", **_PACKAGE,
                   details=array(obj(id=KEY, sheet=KEY, sheet_revision=KEY, object_id=TEXT, source=SOURCE,
                                     required_sheets=array(_REV_REF, 16), state=OUTCOME), 1536))
_AFFECTED = obj(sheet=KEY, revision=KEY)
_RESOLUTION = obj(source=SOURCE, checked_by=TEXT, covered_sheets=array(_AFFECTED, 32, 1),
                  retest=nullable(REPORT_ROW))
ISSUES = document("shop-issues-v1", **_PACKAGE,
                  issues=array(obj(id=KEY, status=pick("open", "answered", "resolved"), affected=array(_AFFECTED, 32, 1),
                                   question=TEXT, object_id=TEXT, location=TEXT, owner=TEXT, due=nullable(DAY),
                                   references=array(SOURCE, 8), resolution=nullable(_RESOLUTION)), 512))
_SEGMENT = obj(id=KEY, expected=NUMBER, actual=nullable(NUMBER))
_DIMENSION = obj(id=KEY, sheet=KEY, sheet_revision=KEY, object_id=TEXT,
                 unit=pick("mm", "m"), tolerance=nullable(NUMBER), total_tolerance=nullable(NUMBER),
                 source=SOURCE, segments=array(_SEGMENT, 100, 1))
_CHECK = obj(id=KEY, sheet=KEY, sheet_revision=KEY, object_id=TEXT,
             source=SOURCE, outcome=OUTCOME, report=nullable(REPORT_ROW))
CHECKS = document("shop-checks-v1", **_PACKAGE, dimensions=array(_DIMENSION, 512), checks=array(_CHECK, 512))


def _decimal(value):
    return Decimal(str(value))


def _dimension_rows(sheet, dimension, evidence_key, emit, evidence, tally):
    source = dimension["source"]
    segments = dimension["segments"]
    unit = dimension["unit"]
    tolerance, total_tolerance = dimension["tolerance"], dimension["total_tolerance"]
    common = dict(chain_id=dimension["id"], object_id=dimension["object_id"], unit=unit,
                  evidence_id=evidence_key, source=source)
    if (not evidence.source(source) or dimension["sheet_revision"] != sheet["revision"]
            or source["revision"] != sheet["revision"] or len({s["id"] for s in segments}) != len(segments)):
        emit("SHOP_DIMENSION", "unknown", "Nguồn kích thước sai lần sửa, thiếu căn cứ hoặc trùng mã đoạn.", **common)
        tally["unverified_chains"] += 1
        return

    wants, observed = [], []
    state = []
    for segment in segments:
        expected, actual = segment["expected"], segment["actual"]
        want = _decimal(expected)
        got = None if actual is None else _decimal(actual)
        delta = None if got is None else got - want
        wants.append(want)
        observed.append(got)
        if want <= 0 or (got is not None and got <= 0):
            verdict, detail = "unknown", "Chiều dài đoạn phải là số dương."
        elif got is None or tolerance is None or tolerance < 0:
            verdict, detail = "unknown", "Thiếu số đo hoặc dung sai từng đoạn hợp lệ."
        elif abs(delta) > _decimal(tolerance):
            verdict, detail = "fail", "Độ lệch của đoạn vượt dung sai."
        else:
            verdict, detail = "pass", "Độ lệch của đoạn nằm trong dung sai."
        state.append(verdict)
        tally[f"segments_{verdict}"] += 1
        emit("SHOP_SEGMENT", verdict, detail, segment_id=segment["id"], expected=expected, actual=actual,
             delta=float(delta) if delta is not None else None, tolerance=tolerance, **common)

    total_expected = sum(wants)
    total_actual = sum(observed) if all(value is not None and value > 0 for value in observed) else None
    total_delta = None if total_actual is None else total_actual - total_expected
    if (total_delta is None or total_tolerance is None or total_tolerance < 0
            or any(value <= 0 for value in wants)):
        verdict, detail = "unknown", "Thiếu chiều dài dương hoặc dung sai tổng hợp lệ."
    elif abs(total_delta) > _decimal(total_tolerance):
        verdict, detail = "fail", "Tổng chiều dài vượt dung sai."
    else:
        verdict, detail = "pass", "Tổng chiều dài nằm trong dung sai."
        if "fail" in state:
            tally["passing_totals_with_segment_failures"] += 1
            detail += " Vẫn có đoạn vượt dung sai."
    tally[f"totals_{verdict}"] += 1
    emit("SHOP_CHAIN_TOTAL", verdict, detail, expected=float(total_expected), tolerance=total_tolerance,
         actual=float(total_actual) if total_actual is not None else None,
         delta=float(total_delta) if total_delta is not None else None, **common)


def _baseline(ctx, key, register):
    if key is None:
        return None
    prior = asset(ctx, key, REGISTER)
    if (prior["scope"] != register["scope"] or prior["discipline"] != register["discipline"]
            or prior["package_revision"] == register["package_revision"]):
        raise ValueError("SHOP_PREVIOUS_REGISTER_SCOPE_OR_REVISION")
    return group(prior["sheets"], lambda item: item["id"])


def _capture_evidence(ctx, ids, register):
    dimensions, checks, invalid = [], [], []
    for key in ids:
        try:
            data = asset(ctx, key, CHECKS)
        except ValueError:
            invalid.append(key)
            continue
        if any(data[k] != register[k] for k in _PACKAGE):
            invalid.append(key)
            continue
        dimensions.extend(dict(item, evidence_id=key) for item in data["dimensions"])
        checks.extend(dict(item, evidence_id=key) for item in data["checks"])
        if len(dimensions) > 1024 or len(checks) > 1536:
            raise ValueError("SHOP_EVIDENCE_LIMIT")
    key = lambda item: (item["sheet"], item["id"])
    return group(dimensions, key), group(checks, key), invalid


def _reference_state(requirement, items, evidence):
    if len(items) != 1:
        return "unknown", "Thiếu căn cứ hoặc cùng mã tham chiếu xuất hiện nhiều lần."
    ref = items[0]
    if (ref["source"]["revision"] != requirement["revision"] or ref["status"] == "superseded"
            or ref["basis_checked"] is False):
        return "fail", "Căn cứ sai lần sửa, hết hiệu lực hoặc không đạt kiểm nền."
    if ref["status"] != "allowed" or ref["basis_checked"] is not True or not evidence.source(ref["source"]):
        return "unknown", "Chưa xác minh tệp, quyền sử dụng hoặc kiểm nền của căn cứ."
    return "pass", "Căn cứ đúng lần sửa, có ghi nhận kiểm nền và được phép sử dụng theo dữ liệu đã cấp."


def _issue_state(issue, sheet, binding, evidence, references_verified):
    if len(binding) != 1:
        return "unknown", "Tờ xuất hiện nhiều lần trong phạm vi RFI."
    if binding[0]["revision"] != sheet["revision"]:
        return "unknown", "RFI trỏ đến bản cũ, cần xác minh ảnh hưởng ở lần sửa hiện tại."
    resolution = issue["resolution"]
    if issue["status"] != "resolved" or resolution is None:
        return "unknown", "RFI còn mở hoặc có trả lời nhưng thiếu xác nhận đã đưa vào bản vẽ."
    if (sum(item == binding[0] for item in resolution["covered_sheets"]) != 1
            or not evidence.source(resolution["source"]) or resolution["checked_by"] != sheet["reviewer"]):
        return "unknown", "Thiếu căn cứ xử lý hoặc người kiểm cho đúng tờ và lần sửa."
    if resolution["retest"] is not None:
        retest = evidence.report(resolution["retest"])
        if (resolution["retest"]["subject"] != sheet["id"] or retest is None or retest["outcome"] != "pass"):
            return "unknown", "Báo cáo kiểm lại chưa xác nhận đúng tờ."
    if not references_verified:
        return "unknown", "Thiếu dấu kiểm của các nguồn đặt câu hỏi RFI."
    return "pass", "Có căn cứ phản hồi và ghi nhận kiểm lại cho đúng tờ, đúng lần sửa."


def _propagate_holds(states, dependents, status_rows):
    waiting = deque(key for key, item in states.items() if item["state"] == "hold")
    while waiting:
        target = waiting.popleft()
        for cross_reference in dependents[target]:
            sheet_id = cross_reference["sheet_id"]
            item = states[sheet_id]
            cross_reference.update(outcome="unknown", detail="Tờ dẫn chiếu đúng lần sửa nhưng còn ở trạng thái chờ.")
            if "SHOP_CROSS_REFERENCE" not in item["blocking_checks"]:
                item["blocking_checks"] = sorted([*item["blocking_checks"], "SHOP_CROSS_REFERENCE"])
            if item["state"] == "ready_for_review":
                item["state"] = "hold"
                status_rows[sheet_id].update(state="hold", detail="Giữ chờ tờ dẫn chiếu bắt buộc.")
                waiting.append(sheet_id)


def review(args, ctx):
    register = asset(ctx, args["drawing_register_id"], REGISTER)
    if any(register[key] != args[key] for key in ("scope", "discipline")):
        raise ValueError("SHOP_REGISTER_OUTSIDE_SCOPE")
    ref_doc = asset(ctx, args["references_id"], REFERENCES)
    detail_doc = asset(ctx, args["details_id"], DETAILS)
    issue_doc = asset(ctx, args["issue_log_id"], ISSUES)
    metadata = {key: register[key] for key in _PACKAGE}
    trusted = [all(doc[k] == metadata[k] for k in metadata) for doc in (ref_doc, detail_doc, issue_doc)]
    references = group(ref_doc["references"], lambda item: item["id"]) if trusted[0] else {}
    details = group(detail_doc["details"], lambda item: (item["sheet"], item["id"])) if trusted[1] else {}
    issue_ids = Counter(item["id"] for item in issue_doc["issues"])
    by_sheet = group(register["sheets"], lambda item: item["id"])
    sheets = {key: items[0] for key, items in by_sheet.items()}
    numbers = Counter(item["number"].casefold() for item in register["sheets"])
    previous = _baseline(ctx, args["previous_register_id"], register)
    dimensions, checks, invalid = _capture_evidence(ctx, args["evidence_ids"], register)
    issues = group((dict(issue, sheet_id=sheet) for issue in issue_doc["issues"]
                    for sheet in {ref["sheet"] for ref in issue["affected"]}), lambda item: item["sheet_id"])
    evidence = Evidence(ctx)
    rows = [row(key, "SHOP_EVIDENCE_INVALID", "unknown", "Bản kiểm bổ sung thiếu, sai phạm vi hoặc sai lần sửa gói.")
            for key in invalid]
    states, status_rows, changes, issue_items = {}, {}, [], []
    dependents = defaultdict(list)
    tally = Counter()
    for sheet_id, sheet in sheets.items():
        stops = set()

        def emit(rule, outcome, message, **columns):
            if len(rows) >= 20000:
                raise ValueError("REPORT_TOO_LARGE_SPLIT_SCOPE")
            if outcome in {"fail", "unknown"}:
                stops.add(rule)
            result = row(sheet["number"], rule, outcome, message, sheet_id=sheet_id, revision=sheet["revision"],
                         owner=sheet["owner"], reviewer=sheet["reviewer"], due=sheet["due"], **columns)
            rows.append(result)
            return result

        if len(by_sheet[sheet_id]) != 1 or numbers[sheet["number"].casefold()] > 1:
            emit("SHOP_SHEET_DUPLICATE", "fail", "Trùng mã định danh hoặc số tờ trong gói.")
        if sheet["source"]["revision"] != sheet["revision"] or not evidence.source(sheet["source"]):
            emit("SHOP_SHEET_SOURCE", "unknown", "Thiếu nguồn tờ nháp hoặc tệp nguồn khác lần sửa.", source=sheet["source"])
        for name, value in sheet["layout"].items():
            emit("SHOP_LAYOUT", {True: "pass", False: "fail", None: "unknown"}[value],
                 "Kiểm khung tên, tỷ lệ, bố trí khung nhìn hoặc bản in theo ghi nhận đã cấp.", check=name)
        refs = group(sheet["references"], lambda item: item["id"])
        design_basis = False
        for ref_id, expected in refs.items():
            supplied = references.get(ref_id, [])
            if len(expected) != 1:
                outcome, message = "unknown", "Danh mục tờ gán cùng mã căn cứ nhiều lần."
            else:
                outcome, message = _reference_state(expected[0], supplied, evidence)
            design_basis |= outcome == "pass" and supplied[0]["kind"] == "design"
            emit("SHOP_REFERENCE", outcome, message, reference_id=ref_id, expected_revision=expected[0]["revision"],
                 source=supplied[0]["source"] if len(supplied) == 1 else None)
        if not design_basis:
            emit("SHOP_DESIGN_BASIS", "unknown", "Thiếu bản thiết kế đã kiểm cho phép triển khai tờ này.")
        if not trusted[1]:
            emit("SHOP_DETAIL_REGISTER", "unknown", "Sổ chi tiết khác phạm vi, bộ môn hoặc lần sửa gói.")
        for detail_id in sheet["detail_ids"]:
            entries = details.get((sheet_id, detail_id), [])
            detail = entries[0] if len(entries) == 1 else None
            if (detail is None or detail["sheet_revision"] != sheet["revision"]
                    or detail["source"]["revision"] != sheet["revision"] or not evidence.source(detail["source"])):
                emit("SHOP_DETAIL", "unknown", "Thiếu chi tiết, trùng mã hoặc căn cứ khác lần sửa.", detail_id=detail_id)
                continue
            state = detail["state"] if detail["state"] in {"pass", "fail"} else "unknown"
            emit("SHOP_DETAIL", state, "Đối chiếu chi tiết theo kết quả kiểm đã ghi.", detail_id=detail_id,
                 object_id=detail["object_id"], source=detail["source"])
            for required in detail["required_sheets"]:
                target = by_sheet.get(required["id"], [])
                matches = (required["id"] != sheet_id and len(target) == 1
                           and target[0]["revision"] == required["revision"])
                result = emit("SHOP_CROSS_REFERENCE", "pass" if matches else "unknown",
                              "Đối chiếu tờ dẫn chiếu và lần sửa trong gói." if matches else
                              "Thiếu tờ dẫn chiếu khác tờ hiện tại, trùng mã tờ hoặc sai lần sửa.",
                              detail_id=detail_id, target_sheet=required["id"], expected_revision=required["revision"])
                if matches:
                    dependents[required["id"]].append(result)
        if not sheet["chain_ids"] and sheet["dimension_exempt_reason"] is None:
            emit("SHOP_DIMENSION", "unknown", "Chưa kê chuỗi kích thước và chưa có lý do được miễn kiểm.")
        for chain_id in sheet["chain_ids"]:
            entries = dimensions.get((sheet_id, chain_id), [])
            if len(entries) != 1:
                tally["unverified_chains"] += 1
                emit("SHOP_DIMENSION", "unknown", "Thiếu chuỗi kích thước hoặc trùng bản ghi.", chain_id=chain_id)
            else:
                _dimension_rows(sheet, entries[0], entries[0]["evidence_id"], emit, evidence, tally)
        for check_id in sheet["required_checks"]:
            entries = checks.get((sheet_id, check_id), [])
            check = entries[0] if len(entries) == 1 else None
            outcome = "unknown"
            if (check and check["sheet_revision"] == sheet["revision"]
                    and check["source"]["revision"] == sheet["revision"] and evidence.source(check["source"])):
                observed = evidence.report(check["report"]) if check["report"] is not None else None
                if check["report"] is None or (observed is not None and observed["outcome"] == check["outcome"]):
                    outcome = check["outcome"] if check["outcome"] in {"pass", "fail"} else "unknown"
            emit("SHOP_TECHNICAL_CHECK", outcome, "Đối chiếu phép kiểm bổ sung và kết quả đúng lần sửa.",
                 check_id=check_id, evidence=check)
        if not trusted[2]:
            emit("SHOP_RFI_REGISTER", "unknown", "Sổ RFI khác phạm vi, bộ môn hoặc lần sửa gói.")
        else:
            for issue in sorted(issues[sheet_id], key=lambda item: item["id"]):
                binding = [ref for ref in issue["affected"] if ref["sheet"] == sheet_id]
                ref_checks = [evidence.source(item) for item in issue["references"]]
                references_verified = bool(ref_checks) and all(ref_checks)
                if issue_ids[issue["id"]] > 1:
                    outcome, message = "unknown", "Trùng mã RFI trong sổ gói."
                else:
                    outcome, message = _issue_state(issue, sheet, binding, evidence, references_verified)
                item = dict(rfi_id=issue["id"], sheet_id=sheet_id, sheet_number=sheet["number"], revision=sheet["revision"],
                            object_id=issue["object_id"], location=issue["location"], outcome=outcome,
                            question=issue["question"], responder=issue["owner"], response_due=issue["due"],
                            overdue=outcome != "pass" and overdue(issue["due"], args["as_of"]),
                            references=issue["references"], references_verified=references_verified,
                            resolution=issue["resolution"])
                issue_items.append(item)
                emit("SHOP_RFI", outcome, message, rfi=item)

        if previous is not None:
            before = previous.get(sheet_id, [])
            if len(before) > 1:
                emit("SHOP_PREVIOUS_DUPLICATE", "unknown", "Mã tờ trùng trong danh mục cũ, chưa đối chiếu được thay đổi.")
            elif before:
                prior = before[0]
                fields = [key for key in sheet if key != "id" and sheet[key] != prior[key]]
                if fields:
                    changes.append(dict(sheet_id=sheet_id, number=sheet["number"], change="changed",
                                        before_revision=prior["revision"], after_revision=sheet["revision"], fields=fields))
                # Administrative ownership and review status may change without redrawing the sheet.
                controlled = {"title", "number", "source", "references", "detail_ids", "chain_ids"}
                if controlled.intersection(fields) and prior["revision"] == sheet["revision"]:
                    emit("SHOP_UNVERSIONED_CHANGE", "fail", "Nội dung hoặc căn cứ tờ thay đổi nhưng chưa đổi lần sửa.")
            else:
                changes.append(dict(sheet_id=sheet_id, number=sheet["number"], change="added",
                                    before_revision=None, after_revision=sheet["revision"], fields=[]))
        states[sheet_id] = dict(sheet_id=sheet_id, number=sheet["number"], revision=sheet["revision"],
                                owner=sheet["owner"], reviewer=sheet["reviewer"], due=sheet["due"],
                                state="hold" if stops else "ready_for_review", blocking_checks=sorted(stops))
        status_rows[sheet_id] = emit("SHOP_SHEET_STATUS", "info",
                                    "Giữ chờ bổ sung hoặc sửa theo các dòng kiểm." if stops else
                                    "Có thể chuyển bản nháp cho người kiểm hồ sơ.", state=states[sheet_id]["state"])

    _propagate_holds(states, dependents, status_rows)
    if previous is not None:
        for sheet_id in sorted(previous.keys() - sheets.keys()):
            for sheet in previous[sheet_id]:
                changes.append(dict(sheet_id=sheet_id, number=sheet["number"], change="removed",
                                    before_revision=sheet["revision"], after_revision=None, fields=[]))
    if trusted[2]:
        for sheet_id in sorted(issues.keys() - sheets.keys()):
            rows.append(row(sheet_id, "SHOP_RFI_UNLISTED", "warning", "RFI dẫn đến tờ ngoài danh mục gói.",
                            rfi_ids=sorted({item["id"] for item in issues[sheet_id]})))
    for change in changes:
        rows.append(row(change["number"], "SHOP_CHANGE", "info", "Thay đổi danh mục giữa hai lần sửa gói.", **change))
    if len(rows) > 20000:
        raise ValueError("REPORT_TOO_LARGE_SPLIT_SCOPE")
    open_rfis = {item["rfi_id"] for item in issue_items if item["outcome"] != "pass"}
    ready = sum(item["state"] == "ready_for_review" for item in states.values())
    summary = dict(sheets=len(states), ready_for_review=ready, held_sheets=len(states) - ready,
                   failed_segments=tally["segments_fail"], passed_segments=tally["segments_pass"],
                   unknown_segments=tally["segments_unknown"], passed_totals=tally["totals_pass"],
                   failed_totals=tally["totals_fail"], unknown_totals=tally["totals_unknown"],
                   passing_totals_with_segment_failures=tally["passing_totals_with_segment_failures"],
                   unverified_chains=tally["unverified_chains"], open_rfis=len(open_rfis),
                   rfi_links_held=sum(item["outcome"] != "pass" for item in issue_items),
                   changed_sheets=sum(item["change"] == "changed" for item in changes),
                   added_sheets=sum(item["change"] == "added" for item in changes),
                   removed_sheets=sum(item["change"] == "removed" for item in changes), invalid_evidence=len(invalid))
    return dict(rows=rows, summary=summary, data=dict(**metadata, as_of=args["as_of"], sheets=list(states.values()),
                changes=changes, rfis=issue_items, status="review_draft", issued=False))
