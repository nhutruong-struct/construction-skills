"""Reconcile source quantities before comparing certified commercial values."""
from decimal import Decimal

from servers.commercial_sources import Packet, REF, day, label, select
from servers.storage import check


WORK = ("contract", "boq", "area", "unit", "drawing_id")
PERIOD = ("period", "previous_period")
MONEY = {"currency": "VND", "tax_basis": "before_tax"}


def _design(p, scope):
    rule = p.source("measurement", scope, labels=("method",), flags=("confirmed",))
    if not rule:
        return None
    if not rule["confirmed"]:
        p.note(rule, "measurement", "unknown", "Chờ xác nhận quy tắc đo và khấu trừ.")
        return None
    if rule["method"] == "measured":
        drawing = p.source("drawing", scope, qty=("quantity",))
        if not drawing:
            return None
        design = drawing["quantity"]
    elif rule["method"] == "slab_less_openings" and scope["unit"] == "m3":
        drawing = p.source("drawing", scope, qty=("gross_m2", "openings_m2", "thickness_mm"))
        if not drawing:
            return None
        if drawing["gross_m2"] < drawing["openings_m2"] or drawing["thickness_mm"] == 0:
            p.note(drawing, "drawing", "fail", "Diện tích lỗ vượt sàn hoặc chiều dày bằng không.")
            return None
        design = (drawing["gross_m2"] - drawing["openings_m2"]) * drawing["thickness_mm"] / 1000
    else:
        p.note(rule, "measurement", "unknown", "Chưa hỗ trợ cách đo hoặc đơn vị này.")
        return None
    p.note(drawing, "design", "info", "Khối lượng thiết kế theo quy tắc đã ghi.", design=design,
           measurement_ref=rule["ref"], **select(scope, *WORK))
    return design


def qs(raw):
    p = Packet(raw, (*WORK, *PERIOD))
    check(raw["previous_period"] != raw["period"], "COMMERCIAL_SAME_PERIOD")
    scope = dict(**select(raw, *WORK), drawing_revision=raw["revision"])
    design = _design(p, scope)
    previous = p.source("previous", {**scope, "period": raw["previous_period"]}, qty=("cumulative",))
    current = p.source("current", {**scope, "period": raw["period"]}, qty=("cumulative",))
    accepted, refs = 0, []
    for row in p.series("records", {**scope, "period": raw["period"]},
                        qty=("quantity",), flags=("accepted",)):
        if not row["accepted"]:
            p.note(row, "awaiting_record", "warning", "Biên bản chưa xác nhận, không cộng.", quantity=row["quantity"])
            continue
        if (previous and row["date"] <= previous["date"]) or (current and row["date"] > current["date"]):
            p.note(row, "records", "fail", "Ngày biên bản nằm ngoài khoảng hai kỳ.")
            continue
        accepted += row["quantity"]
        refs.append(row["ref"])
        p.note(row, "records", "pass", "Biên bản nghiệm thu thuộc kỳ này.", quantity=row["quantity"], **scope)
    net = difference = delta = None
    if previous and current:
        delta = current["cumulative"] - previous["cumulative"]
        if previous["date"] >= current["date"] or current["ref"] == previous["ref"]:
            p.note(current, "periods", "fail", "Hai mốc phải khác số hiệu và tăng theo ngày.")
        if current["date"] > raw["date"]:
            p.note(current, "periods", "fail", "Lũy kế kỳ này lập sau ngày bảng QS.")
        if design is not None:
            for key in ("drawing", "measurement"):
                if raw[key]["date"] > current["date"]:
                    p.note(raw[key], key, "fail", "Căn cứ đo bóc lập sau mốc lũy kế QS.")
        if delta < 0 or raw.get("correction") is not None:
            correction = p.source("correction", {**scope, "period": raw["period"],
                                  "previous_ref": previous["ref"]}, qty=("decrease",), flags=("confirmed",))
            if correction:
                if correction["confirmed"] and previous["date"] < correction["date"] <= current["date"]:
                    accepted -= correction["decrease"]
                    p.note(correction, "correction", "info", "Giảm theo chứng từ điều chỉnh.",
                           decrease=correction["decrease"])
                else:
                    p.note(correction, "correction", "unknown", "Cần xác nhận và ngày điều chỉnh trong kỳ.")
        if delta != accepted:
            p.note(current, "quantity_conflict", "fail", "Chênh hai kỳ không khớp tổng biên bản và điều chỉnh.",
                   difference=delta, supported=accepted)
        if design is not None:
            difference = design - current["cumulative"]
            if difference > 0:
                p.note(current, "unverified", "warning", "Phần thiết kế còn phải xác minh, chưa tính vào kỳ.",
                       unverified=difference, unit=raw["unit"])
            elif difference < 0:
                p.note(current, "over_design", "fail", "Lũy kế vượt thiết kế. Rà lại phạm vi và phát sinh.",
                       over_design=-difference, unit=raw["unit"])
        if not p.blocked:
            net = delta
            p.data["qs_line"] = dict(**select(raw, *REF, *WORK, *PERIOD), records=refs,
                                     previous_ref=previous["ref"], current_ref=current["ref"], quantity=net)
    p.note(current or raw, "period_quantity", "pass" if net is not None else "unknown",
           "Đối chiếu hai lũy kế với biên bản. Chỉ chuyển phần đã khớp cho hợp đồng.",
           **scope, **select(raw, *PERIOD), previous_ref=previous and previous["ref"],
           previous=previous and previous["cumulative"], current=current and current["cumulative"],
           change=delta, accepted=net, design=design, design_difference=difference)
    return p.finish("QA/QC kiểm biên bản, trưởng QS rà trước khi giao bộ phận hợp đồng.",
                    design=design, accepted=net, unit=raw["unit"], design_difference=difference,
                    records=len(refs), change=delta)


def _linked_qs(p, scope):
    raw = p.raw
    source = p.checked(raw.get("qs"), "qs", {**scope, **select(raw, *PERIOD), "as_of": raw["as_of"],
                                             "profile": raw["profile"], "revision": raw["drawing_revision"]})
    if not source:
        return None
    result = qs(source)
    line = result["data"].get("qs_line")
    p.data["qs_review"] = result
    if not line:
        p.note(source, "qs", "unknown", "Trả lại QS để kiểm phạm vi, số đo hoặc biên bản.")
        return None
    rate = p.source("rate", {**scope, **MONEY, "clause_revision": raw["revision"]}, money=("unit_price_vnd",))
    if not rate:
        return None
    return source, line, rate


def _qs_value(p, evidence, scope, window):
    if not evidence or not window:
        return None
    source, line, rate = evidence
    start, end = window
    valid = True
    if source["previous"]["date"] > start:
        p.note(source["previous"], "qs_link", "fail", "Mốc QS kỳ trước lập sau xác nhận hợp đồng kỳ trước.")
        valid = False
    if source["date"] > end:
        p.note(source, "qs_link", "fail", "Bảng QS lập sau ngày xác nhận hợp đồng kỳ này.")
        valid = False
    if rate["date"] > end:
        p.note(rate, "rate", "fail", "Đơn giá lập sau ngày xác nhận hợp đồng kỳ này.")
        valid = False
    for row in source["records"]:
        if row["accepted"] and not _in_period(p, row, "qs_link", window):
            valid = False
    if source.get("correction") and not _in_period(p, source["correction"], "qs_link", window):
        valid = False
    if not valid:
        return None
    value = line["quantity"]
    amount = Decimal(value) * rate["unit_price_vnd"]
    if amount != int(amount):
        p.note(rate, "rate", "unknown", "Chờ cách làm tròn phần lẻ đồng.")
        return None
    p.note(source, "qs", "info", "Giá trị phần QS theo đơn giá hợp đồng trước thuế.", **scope,
           records=line["records"], quantity=value, rate_ref=rate["ref"], unit_price_vnd=rate["unit_price_vnd"],
           qs_vnd=int(amount))
    return int(amount)


def _events(p, scope, window):
    pending = 0
    p.data["events"] = []
    for row in p.series("events", scope, key=("event_id",), money=("amount_vnd",),
                        flags=("approved", "included"), labels=("instruction",)):
        due = row.get("notice_due")
        if not day(due) or not label(row.get("notice_basis")) or due < row["date"]:
            due = None
            p.note(row, "notice", "unknown", "Thiếu căn cứ hoặc ngày hợp lệ. Chuyển pháp chế rà hạn thông báo.")
        elif day(due) < p.cutoff.date():
            p.note(row, "notice", "warning", "Đã qua ngày ghi trong nguồn. Đối chiếu hồ sơ thông báo.", notice_due=due)
        if row["included"] and not row["approved"]:
            p.note(row, "events", "fail", "Phát sinh chưa duyệt đang nằm trong lũy kế. Trả lại QS.")
        if row["included"] and window and row["date"] > window[1]:
            p.note(row, "events", "fail", "Phát sinh đưa vào lũy kế có ngày sau xác nhận hợp đồng. Trả lại QS.")
        if not row["approved"]:
            pending += row["amount_vnd"]
        event = select(row, "event_id", "instruction", "amount_vnd", "approved", "included")
        event.update(notice_due=due, notice_basis=row["notice_basis"] if due else None)
        p.data["events"].append(dict(**select(row, *REF), **event))
        p.note(row, "event_register", "info" if row["approved"] else "warning",
               "Ghi sổ riêng, không cộng lại vào giá trị kỳ.", **event)
    return None if "events" in p.blocked else pending


def _in_period(p, row, rule, window):
    if window is None:
        p.note(row, rule, "unknown", "Chưa xác định được hai mốc để đối chiếu ngày chứng từ.")
        return False
    start, end = window
    if not start < row["date"] <= end:
        p.note(row, rule, "fail", f"Ngày chứng từ phải sau {start} và đến hết {end}. Kiểm lại kỳ ghi nhận.",
               period_start_exclusive=start, period_end_inclusive=end)
        return False
    return True


def contract(raw):
    p = Packet(raw, (*WORK, *PERIOD, "drawing_revision"))
    check(raw["previous_period"] != raw["period"], "COMMERCIAL_SAME_PERIOD")
    work = select(raw, *WORK)
    evidence = _linked_qs(p, work)
    scope = dict(contract=raw["contract"], clause_revision=raw["revision"], **MONEY)
    this = dict(**scope, period=raw["period"])
    previous = p.source("previous", {**scope, "period": raw["previous_period"]}, money=("certified_vnd",))
    current = p.source("current", this, money=("certified_vnd", "other_work_vnd"), labels=("qs_ref",))
    window = None
    if previous and current:
        if previous["date"] >= current["date"] or previous["ref"] == current["ref"]:
            p.note(current, "periods", "fail", "Kiểm lại thứ tự hoặc số hiệu hai kỳ xác nhận.")
        elif current["date"] > raw["date"]:
            p.note(current, "periods", "fail", "Xác nhận kỳ này lập sau ngày bảng đối chiếu hợp đồng.")
        else:
            window = previous["date"], current["date"]
    qs_amount = _qs_value(p, evidence, work, window)
    deductions = p.source("deductions", this, money=("recovery_vnd", "retention_vnd"))
    if deductions and not _in_period(p, deductions, "deductions", window):
        deductions = None
    adjustment = 0
    for row in p.series("adjustments", this, money=("amount_vnd",), labels=("direction", "basis"), flags=("confirmed",)):
        if not _in_period(p, row, "adjustments", window):
            continue
        if not row["confirmed"] or row["direction"] not in ("add", "subtract"):
            p.note(row, "adjustments", "unknown", "Chờ xác nhận điều chỉnh và chiều tăng giảm.")
            continue
        amount = row["amount_vnd"] * (1 if row["direction"] == "add" else -1)
        adjustment += amount
        p.note(row, "adjustments", "info", "Điều chỉnh có căn cứ ngoài giá trị đã xác nhận.", adjustment_vnd=amount)
    pending = _events(p, this, window)
    received = 0
    for row in p.series("receipts", this, money=("amount_vnd",), flags=("confirmed",)):
        if not _in_period(p, row, "receipts", window):
            continue
        if not row["confirmed"]:
            p.note(row, "receipt_pending", "warning", "Chờ chứng từ xác nhận thực nhận.")
            continue
        received += row["amount_vnd"]
        p.note(row, "receipts", "info", "Số thực nhận theo chứng từ cùng hợp đồng và kỳ.", received_vnd=row["amount_vnd"])
    if window is None or "receipts" in p.blocked:
        received = None
    change = proposal = None
    if window:
        change = current["certified_vnd"] - previous["certified_vnd"]
        if qs_amount is not None and (current["qs_ref"] != raw["qs"]["ref"]
                                      or change != qs_amount + current["other_work_vnd"]):
            p.note(current, "qs_link", "fail", "Chênh hai kỳ khác phần QS cộng công việc khác hoặc sai số hiệu bảng QS.",
                   change_vnd=change, qs_vnd=qs_amount, other_work_vnd=current["other_work_vnd"])
        if qs_amount is not None and deductions and not (p.blocked - {"notice", "receipts"}):
            proposal = change - deductions["recovery_vnd"] - deductions["retention_vnd"] + adjustment
            if proposal < 0:
                p.note(current, "negative", "warning", "Giá trị âm cần đối chiếu riêng, chưa lập đề nghị.")
                proposal = None
    p.note(current or raw, "period_value", "info" if proposal is not None else "unknown",
           "Đối chiếu đề nghị trước thuế, thực nhận và phát sinh chờ ở các cột riêng.",
           **this, previous_ref=previous and previous["ref"], previous_vnd=previous and previous["certified_vnd"],
           current_vnd=current and current["certified_vnd"], change_vnd=change,
           deduction_ref=deductions and deductions["ref"], recovery_vnd=deductions and deductions["recovery_vnd"],
           retention_vnd=deductions and deductions["retention_vnd"], proposal_vnd=proposal,
           adjustment_vnd=adjustment if window and "adjustments" not in p.blocked else None,
           received_vnd=received, pending_vnd=pending)
    return p.finish("Trưởng QS và kế toán kiểm tiền, bộ phận hợp đồng và pháp chế rà điều khoản.",
                    change_vnd=change, qs_vnd=qs_amount, proposal_vnd=proposal, pending_vnd=pending, received_vnd=received)
