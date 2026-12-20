"""Read-only checks for permit supplements and shift handovers from dated evidence."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from math import isfinite

from servers.storage import check, encode, valid_id


_TABLES = {"R32": {"basis", "requests", "sheets", "responses", "receipts"},
           "R33": {"period", "assets", "register", "moves", "orders", "opening", "events", "evidence", "readings"}}
_PACKAGE = ("package_id", "package_revision", "file_version")
_CASE = ("dossier_id", "site", "block")
_SHEET = (*_CASE, "basis_id", "basis_revision", "indicator", "unit", "method", "sheet", "sheet_revision", *_PACKAGE)
_ASSET = ("asset_id", "serial", "system", "level")
_PERMIT = "Người phụ trách hồ sơ, pháp chế và chủ trì kiến trúc"
_FM = "Trưởng ca và trưởng kỹ thuật"


def _text(value):
    return type(value) is str and 0 < len(value) <= 180 and value.strip() == value and value.isprintable()


def _day(value):
    if _text(value):
        try:
            day = date.fromisoformat(value)
            if day.isoformat() == value:
                return day
        except ValueError:
            pass


def _number(value):
    if type(value) in (int, float) and 0 <= value <= 10**12:
        n = Decimal(str(value))
        if n.as_tuple().exponent >= -6:
            return n


def _same(a, b, *keys):
    return all(_text(a.get(k)) and a[k] == b.get(k) for k in keys)


def _source(row):
    return row.get("confirmed") is True and _text(row.get("source"))


def _one(values):
    return values[0] if len(values) == 1 else {}


def _groups(rows, field):
    grouped = defaultdict(list)
    for row in rows:
        check(_text(row.get(field)), "OPERATIONS_LINK " + field)
        grouped[row[field]].append(row)
    return grouped


def _links(name, rows):
    return [[name, r["id"]] for r in rows if r]


def _document_keys(rows, key):
    """Count distinct payloads per business reference, ignoring a copied export row ID."""
    payloads = defaultdict(set)
    for row in rows:
        payloads[row.get(key)].add(encode({k: v for k, v in row.items() if k != "id"}))
    return {k for k, values in payloads.items() if _text(k) and len(values) == 1}


def _permit_round(req, basis, sheet, replies, receipts, response_keys, receipt_keys, scope, at):
    no = req.get("round_no")
    entry = {k: req.get(k) for k in (*_SHEET, "round_no", "requested_on")}
    entry.update(request_id=req["id"], delta_m2=None, response_id=None, receipt_id=None, received_on=None)
    start, end, verified = (_day(basis.get(k)) for k in ("valid_from", "valid_until", "verified_on"))
    issued, requested = _day(sheet.get("issued_on")), _day(req.get("requested_on"))
    if not (_source(basis) and _same(req, basis, *_CASE) and basis.get("revision") == req.get("basis_revision")
            and _text(basis.get("checked_by")) and start and end and verified and requested
            and start <= requested <= end and verified <= at and requested <= at and req.get("block") == scope
            and _source(req) and type(no) is int and no > 0):
        return entry, "unknown", "Kiểm danh mục, căn cứ đã xác minh, địa điểm và ngày của vòng yêu cầu."

    def matches(row):
        return (_source(row) and _same(req, row, *_SHEET) and type(row.get("round_no")) is int
                and row["round_no"] == no)

    area, drawing = _number(req.get("area")), _number(sheet.get("area"))
    if not (matches(sheet) and issued and issued <= at and req.get("unit") == "m2"
            and area is not None and drawing is not None):
        return entry, "unknown", "Đối chiếu lại mã tờ, lần sửa, chỉ tiêu, phương pháp và đơn vị diện tích."
    entry.update(requested_m2=float(area), drawing_m2=float(drawing), delta_m2=float(drawing-area))
    sent = {}
    for reply in replies:
        when = _day(reply.get("sent_on"))
        key = reply.get("response_id")
        if not (matches(reply) and reply.get("channel") == "permit" and key in response_keys
                and when and max(requested, issued) <= when <= min(end, at)):
            return entry, "unknown", "Phản hồi sai vòng, sai tờ hoặc chưa có căn cứ gửi tại ngày chốt."
        sent[key] = when
    if not sent:
        return entry, "unknown", "Cần phản hồi dẫn đúng vòng và lần sửa tờ."
    # Each distinct dispatch needs its own acknowledgment. Identical reimports share the ID.
    entry["response_id"] = next(iter(sent)) if len(sent) == 1 else None
    matched = []
    for ack in receipts:
        response = ack.get("response_id")
        when = _day(ack.get("received_on"))
        key = ack.get("receipt_id")
        if not (matches(ack) and ack.get("channel") == "permit" and key in receipt_keys
                and response in sent and when and sent[response] <= when <= min(end, at)):
            return entry, "unknown", "Biên nhận chưa khớp phản hồi, vòng, thời điểm hoặc kênh hồ sơ giấy phép."
        matched.append((when, key, response))
    if not matched:
        return entry, "unknown", "Chưa có biên nhận hồ sơ giấy phép cho đúng vòng và lần sửa tờ."
    if len(sent) > 1:
        entry["response_history"] = [
            dict(response_id=ref, sent_on=sent[ref].isoformat(),
                 receipts=sorted({key for _, key, response in matched if response == ref}))
            for ref in sorted(sent)]
        missing = [r["response_id"] for r in entry["response_history"] if not r["receipts"]]
        if missing:
            return entry, "unknown", "Còn phản hồi chưa có biên nhận riêng trong vòng này. " + ", ".join(missing)
    when, key, response = min(matched)
    entry.update(response_id=response, receipt_id=key, received_on=when.isoformat())
    if area != drawing:
        return entry, "fail", "Đã có biên nhận nhưng diện tích trên tờ khác số liệu trong yêu cầu."
    return entry, "pass", "Khớp chỉ tiêu và có biên nhận dẫn đúng vòng bổ sung."


def _permit(header, tables, at):
    basis = {r["id"]: r for r in tables["basis"]}
    requests = {r["id"]: r for r in tables["requests"]}
    keys = {tuple(r.get(k) for k in (*_CASE, "indicator", "sheet", "round_no", "source"))
            for r in requests.values()}
    check(len(keys) == len(requests), "PERMIT_DUPLICATE_REQUEST")
    sources = {name: _groups(tables[name], "request_id") for name in ("sheets", "responses", "receipts")}
    check(all(set(g) <= requests.keys() for g in sources.values()), "PERMIT_ORPHAN_DOCUMENT")
    responses = _document_keys(tables["responses"], "response_id")
    receipts = _document_keys(tables["receipts"], "receipt_id")
    rows, history, pending = [], [], []
    for key, req in sorted(requests.items()):
        rule = basis.get(req.get("basis_id"), {})
        links = [["requests", key], *_links("basis", [rule])]
        for name, group in sources.items():
            links.extend(_links(name, group[key]))
        entry, outcome, detail = _permit_round(req, rule, _one(sources["sheets"][key]),
                     sources["responses"][key], sources["receipts"][key], responses, receipts, header["scope"], at)
        history.append(entry)
        if outcome != "pass":
            pending.append(dict(request_id=key, sheet=req.get("sheet"), sheet_revision=req.get("sheet_revision"),
                                question=detail, recipient=_PERMIT))
        rows.append(dict(subject=key, rule="permit_supplement", outcome=outcome, detail=detail, links=links,
                         recipient=_PERMIT, **entry))
    return dict(rows=rows, summary=dict(rounds=len(rows), received=sum(r["receipt_id"] is not None for r in history),
                                      pending=len(pending), discrepancies=sum(r["delta_m2"] not in (None, 0)
                                                                            for r in history)),
                data=dict(rounds=history, questions=pending, submitted_by_tool=False))


def _location(asset, move, day):
    if move and day < _day(move["moved_on"]):
        return move["from_room"]
    return asset["room"]


def _asset_ok(order, asset, register, moves, unique_serial, at):
    if not (_source(asset) and _source(register) and asset["source"] != register["source"] and unique_serial
            and _same(asset, register, *_ASSET, *_PACKAGE, "room") and _same(order, asset, *_ASSET)):
        return False
    if not moves:
        return True
    move = _one(moves)
    return bool(_source(move) and _same(asset, move, *_ASSET, *_PACKAGE) and _text(move.get("from_room"))
                and move["from_room"] != asset["room"] == move.get("to_room")
                and _day(move.get("moved_on")) and _day(move["moved_on"]) <= at)


def _matches(row, order, asset, move, day):
    return (row.get("work_revision") == order["revision"] and _same(row, order, *_ASSET, "unit")
            and row.get("room") == _location(asset, move, day))


def _history(order, asset, move, events, proofs, evidence_refs, meter, opened, start, at, history):
    """Replay all changes since the opening inventory. Reopening invalidates the preceding closure."""
    by_event = defaultdict(list)
    for proof in proofs:
        by_event[proof.get("event_id")].append(proof)
    if not all(type(r.get("seq")) is int for r in events):
        return None, "Thứ tự biến động phiếu không rõ."
    done = None
    last_day = max(opened, start)
    last_hours = Decimal(0)
    for seq, event in enumerate(sorted(events, key=lambda x: x["seq"]), 1):
        day = _day(event.get("changed_on"))
        if not (_source(event) and day and last_day <= day <= at and event["seq"] == seq
                and _matches(event, order, asset, move, day)):
            return None, "Kiểm thời điểm, thứ tự, tài sản và lần sửa của từng biến động."
        status = event.get("status")
        record = dict(event_id=event["id"], status=status, changed_on=day.isoformat())
        if status == "completed" and done is None:
            proof = _one(by_event.pop(event["id"], []))
            stamp, checked = _day(proof.get("done_on")), _day(proof.get("checked_on"))
            if not (stamp and checked and last_day <= stamp <= checked <= day
                    and _matches(proof, order, asset, move, stamp)
                    and proof.get("confirmed") is True and _text(proof.get("checked_by"))
                    and _text(proof.get("ref")) and evidence_refs[proof["ref"]] == 1):
                return None, "Cần chứng từ đóng riêng đúng lần thực hiện, vị trí, phiên bản và người kiểm."
            done = stamp
            if order["unit"] == "h":
                done = _number(proof.get("done_hours"))
                if done is None or not last_hours <= done <= meter:
                    return None, "Số giờ lúc hoàn tất không khớp chuỗi số đọc."
                last_hours = done
            elif proof.get("done_hours") is not None:
                return None, "Phiếu theo ngày lẫn số giờ máy."
            record.update(evidence=proof["ref"], done_on=stamp.isoformat(), done_hours=proof.get("done_hours"))
        elif status == "reopened" and done is not None:
            done = None
        else:
            return None, "Cần kiểm lại trình tự đóng và mở lại phiếu."
        history.append(record)
        last_day = day
    if by_event:
        return None, "Có chứng từ chưa ghép được với biến động đóng tương ứng."
    return done, ""


def _classify(entry, order, asset, register, moves, prior, events, proofs, readings, evidence_refs,
              unique_serial, start, at):
    unit = order.get("unit")
    opened = _day(order.get("opened_on"))
    if not (_source(order) and opened and opened <= at and _text(order.get("revision"))
            and _text(order.get("recipient"))):
        return "hold", "Thiếu ngày mở, lần sửa, nguồn hoặc người nhận ca."
    if not _asset_ok(order, asset, register, moves, unique_serial, at):
        return "hold", "Đối chiếu sổ vận hành với tài sản bàn giao, sê-ri, lần phát hành và chứng cứ chuyển phòng."
    move = _one(moves)
    if order.get("room") != _location(asset, move, opened):
        return "hold", "Phòng trên phiếu khác vị trí tài sản tại ngày mở."
    entry["room"] = asset["room"]
    meter = None
    if unit == "day":
        due = _day(order.get("due_on"))
        if not due or due < opened or order.get("due_hours") is not None:
            return "hold", "Kiểm hạn ngày so với ngày mở và đơn vị."
    elif unit == "h":
        due = _number(order.get("due_hours"))
        reading = _one(readings)
        meter = _number(reading.get("hours"))
        if not (due and order.get("due_on") is None and meter is not None and _source(reading)
                and _same(reading, asset, *_ASSET, "room") and reading.get("unit") == "h"
                and _day(reading.get("date")) == at):
            return "hold", "Cần ngưỡng và số giờ máy riêng đúng thiết bị tại ngày chốt."
        entry["observed_hours"] = float(meter)
    else:
        return "hold", "Chưa xác định loại hạn ngày hoặc giờ máy."
    if opened < start:
        before = _one(prior)
        previous = start - timedelta(days=1)
        if not (_source(before) and _day(before.get("as_of")) == previous and before.get("status") == "open"
                and _matches(before, order, asset, move, previous)
                and all(type(before.get(k)) is type(order.get(k)) and before.get(k) == order.get(k)
                        for k in ("due_on", "due_hours"))):
            return "hold", "Thiếu phiếu mở đầu kỳ đúng ngày chốt trước, tài sản và hạn."
    elif prior:
        return "hold", "Phiếu mở trong kỳ lại xuất hiện ở đầu kỳ."
    done, issue = _history(order, asset, move, events, proofs, evidence_refs, meter, opened, start, at, entry["history"])
    if issue:
        return "hold", issue
    if unit == "day" and due < start:
        if done is not None:
            return "carryover_completed", "Đã có chứng từ đóng phiếu tồn, tách khỏi tỷ lệ trong kỳ."
        return "carryover_overdue", "Tồn từ kỳ trước, đưa vào sổ chuyển ca."
    if unit == "day" and due > at:
        return "outside_period", "Hạn sau ngày chốt."
    if done is not None:
        if done <= due:
            return "on_time", "Có chứng từ hoàn tất đúng hạn."
        return "late", "Có chứng từ hoàn tất trễ."
    if unit == "h":
        if meter < due:
            return "upcoming", "Số giờ chưa tới ngưỡng ghi trên phiếu."
        return "hourly_due", "Đã đến mốc giờ máy, chuyển ca riêng."
    return ("overdue" if due < at else "due_today"), "Phiếu còn mở đến ngày chốt, chuyển ca."


def _facility(header, tables, at):
    period = _one(tables["period"])
    start, end = _day(period.get("start")), _day(period.get("end"))
    check(_source(period) and period.get("scope") == header["scope"] and start and end and start <= at <= end,
          "OPERATIONS_PERIOD")
    by_asset = {name: _groups(tables[name], "asset_id") for name in ("assets", "register", "moves", "readings")}
    by_work = {name: _groups(tables[name], "work_id") for name in ("opening", "events", "evidence")}
    orders = {r["id"]: r for r in tables["orders"]}
    sources = Counter(r.get("source") for r in orders.values())
    refs = Counter(r.get("ref") for r in tables["evidence"])
    serials = [Counter(r["serial"].casefold() for r in tables[name] if _text(r.get("serial")))
               for name in ("assets", "register")]
    rows, register, shifts, dated, hourly, carry = [], [], [], [], [], []
    uncertain = False
    for key in sorted(set(orders).union(*by_work.values())):
        order = orders.get(key, {})
        opening = by_work["opening"][key]
        origin = order or _one(opening)
        aid = origin.get("asset_id")
        unit = origin.get("unit")
        due = _day(origin.get("due_on"))
        asset, book = _one(by_asset["assets"][aid]), _one(by_asset["register"][aid])
        serial = asset.get("serial")
        links = [["period", period["id"]], *_links("orders", [order])]
        for name, group in by_work.items():
            links.extend(_links(name, group[key]))
        for name, group in by_asset.items():
            if name != "readings" or unit == "h":
                links.extend(_links(name, group[aid]))
        entry = dict(work_id=key, work_revision=order.get("revision"), asset_id=aid, serial=origin.get("serial"),
                     level=origin.get("level"), system=origin.get("system"), opening_room=origin.get("room"),
                     room=None, register_room=book.get("room"), handover_room=asset.get("room"),
                     **{k: asset.get(k) for k in _PACKAGE}, unit=unit, due_on=origin.get("due_on"),
                     due_hours=origin.get("due_hours"), history=[], assigned_to=order.get("recipient"))
        repeated = bool(order and _text(order.get("source")) and sources[order["source"]] != 1)
        if not order or repeated:
            state, detail = "hold", "Thiếu phiếu công việc hoặc cùng dòng phiếu xuất hiện với nhiều mã."
        else:
            state, detail = _classify(entry, order, asset, book, by_asset["moves"][aid], opening,
                                      by_work["events"][key], by_work["evidence"][key], by_asset["readings"][aid],
                                      refs, _text(serial) and all(c[serial.casefold()] == 1 for c in serials), start, at)
        entry["state"] = state
        register.append(entry)
        if repeated:
            uncertain |= unit != "h" and not (due and due < start)
        elif unit == "day" and due and due < start:
            carry.append(entry)
        elif unit == "day" and due and due <= at:
            dated.append(entry)
            uncertain |= state == "hold"
        elif unit == "h" and due is None:
            hourly.append(entry)
        elif state == "hold" and not (unit == "day" and due and due > at):
            uncertain = True
        if state in ("overdue", "due_today", "carryover_overdue", "hourly_due", "hold"):
            shifts.append(entry)
        rows.append(dict(subject=key, rule="maintenance_history", outcome="unknown" if state == "hold" else "pass",
                         detail=detail, recipient=_FM, links=links, **entry))
    on_time = sum(r["state"] == "on_time" for r in dated)
    ratio = None
    if dated and not uncertain:
        ratio = float((Decimal(on_time * 100) / len(dated)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    counts = Counter(r["state"] for r in dated)
    summary = dict(due=len(dated), on_time=on_time, on_time_pct=ratio, late=counts["late"],
                   open_overdue=counts["overdue"], due_today=counts["due_today"],
                   carryover_overdue=sum(r["state"] == "carryover_overdue" for r in carry),
                   hourly_orders=len(hourly), hourly_due=sum(r["state"] == "hourly_due" for r in hourly),
                   held_orders=sum(r["state"] == "hold" for r in register), shift_handover=len(shifts))
    return dict(rows=rows, summary=summary,
                data=dict(register=register, period_report=dated, shift_handover=shifts,
                          carryover=carry, hourly=hourly, closed_by_tool=False))


def review(code, header, tables):
    check(code in _TABLES and isinstance(header, dict) and _text(header.get("scope")) and _day(header.get("as_of"))
          and isinstance(tables, dict) and tables.keys() == _TABLES[code], "OPERATIONS_INPUT")
    for values in tables.values():
        check(isinstance(values, list) and len(values) <= 10000, "OPERATIONS_SIZE")
        ids = set()
        for item in values:
            check(isinstance(item, dict) and all(v is None or type(v) in (str, int, bool)
                                               or type(v) is float and isfinite(v) for v in item.values()),
                  "OPERATIONS_ROW")
            valid_id(item.get("id"))
            check(item["id"] not in ids, "OPERATIONS_DUPLICATE_ID")
            ids.add(item["id"])
    result = (_permit if code == "R32" else _facility)(header, tables, _day(header["as_of"]))
    check(result["rows"] and all(0 < len(r["links"]) <= 500 for r in result["rows"]), "OPERATIONS_SCOPE")
    return result
