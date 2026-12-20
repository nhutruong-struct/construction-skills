"""Preserve every issued revision, including open changes after an earlier answer."""
from datetime import timedelta

from servers.commercial_sources import REF, day, label, quantity, select


IDENTITY = ("issue_id", "issue_revision", "discipline")
MATCH = (*IDENTITY, "transmittal")


def _key(row):
    return tuple(row[field] for field in IDENTITY)


def _deadline(p, transfer):
    if not transfer:
        return None
    days = transfer.get("calendar_days")
    if not (type(days) is int and 0 <= days <= 3660 and label(transfer.get("basis"))):
        p.note(transfer, "due_basis", "unknown", "Cần căn cứ và số ngày lịch tính từ ngày nhận. Giữ trống hạn.")
        return None
    try:
        return (day(transfer["received_on"]) + timedelta(days=days)).isoformat()
    except OverflowError:
        p.note(transfer, "due_basis", "fail", "Hạn nằm ngoài dải ngày hỗ trợ.")
        return None


def _indicator(p, issue):
    if not any(k in issue for k in ("indicator", "baseline", "value", "unit")):
        return {}
    before, after = quantity(issue.get("baseline")), quantity(issue.get("value"))
    if before is None or after is None or not all(label(issue.get(k)) for k in ("indicator", "unit", "basis_ref")):
        p.note(issue, "indicator", "unknown", "Cần tên chỉ tiêu, hai số đo, đơn vị và mã hồ sơ đối chứng.")
        return {"difference": None}
    return dict(**select(issue, "indicator", "unit", "basis_ref"), baseline=before, value=after, difference=after-before)


def rfi(p, ctx):
    issues = {_key(row): row for row in p.series("issues", {}, key=IDENTITY,
              optional_qty=("baseline", "value"),
              labels=("kind", "transmittal", "change", "milestone", "owner"))}
    if not issues:
        p.note(None, "issues", "unknown", "Chưa có dòng yêu cầu đủ mã và lần phát hành.")
    transfers, answers = {}, {}
    for table, target, fields in (
            ("transfers", transfers, dict(dates=("received_on",))),
            ("responses", answers, dict(labels=("responder", "answer"), flags=("confirmed",)))):
        for row in p.series(table, {}, key=MATCH, **fields):
            issue = issues.get(_key(row))
            if not issue or issue["transmittal"] != row["transmittal"] or row["date"] < issue["date"]:
                p.note(row, "unmatched", "fail", "Sai mã, lần phát hành, bộ môn, phiếu chuyển hoặc ngày.", **select(row, *MATCH))
                continue
            if table == "transfers" and not (row["date"] <= row["received_on"] <= p.cutoff.date().isoformat()):
                p.note(row, "transfers", "fail", "Kiểm ngày nhận với ngày chuyển và ngày chốt.")
                continue
            target[_key(row)] = row
    confirmed_decisions = 0
    for row in p.series("minutes", {}, labels=(*MATCH, "text"), flags=("confirmed",)):
        issue = issues.get(_key(row))
        if not issue or issue["transmittal"] != row["transmittal"] or row["date"] < issue["date"]:
            p.note(row, "unmatched", "unknown", "Biên bản họp chưa ghép được đúng lần phát hành.")
            continue
        confirmed_decisions += int(row["confirmed"])
        p.note(row, "decision" if row["confirmed"] else "discussion", "info",
               "Quyết định đã ghi trong biên bản." if row["confirmed"] else "Ý kiến thảo luận, chưa có xác nhận.",
               **select(row, *MATCH, "text"))
    p.data.update(register=[], open_items=[])
    answered = overdue = 0
    for key, issue in issues.items():
        transfer, response = transfers.get(key), answers.get(key)
        due = _deadline(p, transfer)
        if not transfer:
            p.note(issue, "missing_transfer", "unknown", "Cần phiếu chuyển và ngày nhận đúng bản.")
        if response and (not transfer or response["date"] < transfer["received_on"]):
            p.note(response, "response_date", "fail", "Chưa có phiếu nhận phù hợp trước ngày phản hồi.")
            response = None
        metric = _indicator(p, issue)
        supported = issue["kind"] in ("rfi", "submittal") and metric.get("difference", 0) is not None
        if not supported:
            p.note(issue, "issue_scope", "unknown", "Rà loại hồ sơ và bảng chỉ tiêu.")
        matched = bool(supported and response and response["confirmed"])
        late = bool(not matched and due and day(due) < p.cutoff.date())
        answered += int(matched)
        overdue += int(late)
        entry = dict(**select(issue, *MATCH, "kind", "change", "owner", "milestone"), **metric,
                     received_on=transfer and transfer["received_on"], due=due, overdue=late,
                     response_ref=response and response["ref"], responder=response and response["responder"],
                     response_date=response and response["date"], answer=response and response["answer"],
                     state="answered" if matched else "open")
        p.note(issue, "revision", "pass" if matched else "warning",
               "Có phản hồi xác nhận đúng bản." if matched else "Giữ mở lần phát hành này, chuyển chủ trì rà lại.", **entry)
        line = dict(**select(issue, *REF), **entry)
        p.data["register"].append(line)
        if not matched:
            p.data["open_items"].append(line)
    return p.finish("Chủ trì kiểm nội dung, điều phối kiểm phiếu chuyển, kế hoạch rà mốc ảnh hưởng.",
                    revisions=len(issues), answered=answered, open_items=len(issues)-answered,
                    overdue=overdue, confirmed_decisions=confirmed_decisions)
