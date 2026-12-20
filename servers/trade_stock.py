"""Compare stock cards with counts and prepare a procurement-ready lot balance."""

from collections import Counter

from servers import reviews, trade_transfer
from servers.onboarding_schema import obj, pick
from servers.package_common import DAY, FLAG, KEY, TEXT, array, document, group, nullable, row
from servers.shift_common import BASE, LINE, QTY, json_number, ready, same, scoped
from servers.storage import encode
from servers.trade_tickets import ITEM, material_quantity, ticket_key


_LOT = obj(**LINE, **ITEM, area=KEY, locator=TEXT, opening=nullable(QTY), counted=nullable(QTY),
           counted_on=nullable(DAY), counted_by=nullable(TEXT), hold=nullable(QTY), pending_check=nullable(QTY),
           reserved=nullable(QTY), qa_status=pick("cleared", "partial", "hold", "unknown"),
           qa_confirmed_by=nullable(TEXT), qa_confirmed_on=nullable(DAY), reservations_confirmed=FLAG)
_MOVEMENT = obj(**LINE, **ITEM, area=KEY, ticket_id=KEY, line_id=KEY, quantity=nullable(QTY), date=DAY,
                event=pick("receipt", "issue", "return_from_work", "supplier_return"), confirmed_by=nullable(TEXT))
SCHEMA = document("site-stock-v1", **BASE, role_id=pick("vn-site-storekeeper"), project=KEY,
                  warehouse_contact=TEXT, accounting_contact=TEXT, procurement_contact=TEXT,
                  transfer_state=pick("none", "recorded", "unknown"), transfer_source_id=nullable(KEY),
                  transfer_review_id=nullable(KEY), lots=array(_LOT, 1024, 1), movements=array(_MOVEMENT, 4096))


_KEYS = ("item_code", "lot_id", "area")


def _stock_key(item):
    return tuple(item[k] for k in _KEYS)


def _source_transfers(doc, ctx):
    key, result_id = doc["transfer_source_id"], doc["transfer_review_id"]
    if doc["transfer_state"] == "none" and key is None and result_id is None:
        return [], None
    if doc["transfer_state"] != "recorded" or (key is None) == (result_id is None):
        return [], "Chưa xác định được có điều chuyển hoặc thiếu đúng một bản chuyển để đối chiếu."
    reported = None
    try:
        if result_id is not None:
            result = ctx.json(result_id)
            trace = result.get("trace") if isinstance(result, dict) else None
            reported = result.get("data") if isinstance(result, dict) else None
            if not isinstance(trace, dict) or trace.get("tool") != "site_transfer_reconcile" or not isinstance(reported, dict):
                return [], "Tệp kết quả không có dấu vết của phép kiểm phiếu chuyển."
            key = reported.get("transfer_source_id")
            if not isinstance(key, str):
                return [], "Hồ sơ chuyển thiếu mã gói nguồn để kiểm lại."
        # Capture only the transfer inputs for comparison with the saved review's trace.
        source = reviews.Sources(ctx) if reported is not None else ctx
        packet = source.json(key)
        if not isinstance(packet, dict) or packet.get("profile") not in trade_transfer.PROFILES:
            return [], "Tệp nguồn không có cấu trúc phiếu chuyển vật tư hai đầu."
        if (packet.get("project") != doc["project"] or packet.get("scope") != doc["scope"]
                or packet.get("work_day") != doc["work_day"] or packet.get("as_of") != doc["as_of"]
                or packet.get("shift") != doc["shift"]):
            return [], "Phiếu chuyển khác dự án, phạm vi, mốc chốt hoặc ca."
        verified = trade_transfer.review(packet, key, source)["data"]
    except ValueError:
        return [], "Không đọc lại được đầy đủ tệp nguồn phiếu chuyển."
    if reported is not None and (trace != source.trace("site_transfer_reconcile", {"source_id": key})
                                 or encode(reported) != encode(verified)):
        return [], "Kết quả chuyển lưu khác kết quả kiểm lại từ gói nguồn."
    return verified["transfers"], None


def _overlapping_lots(movements, transfers):
    """Find reused ticket lines even when the second entry silently changes the lot."""
    transfer_keys = {ticket_key(leg) for transfer in transfers for leg in transfer["originals"]}
    reused = [row for row in movements if ticket_key(row) in transfer_keys]
    blocked = {_stock_key(row) for row in reused}
    by_line = {key: same(rows) for key, rows in group(reused, ticket_key).items()}
    for transfer in transfers:
        for leg in transfer["originals"]:
            key = ticket_key(leg)
            if key not in by_line:
                continue
            # An identical posting affects just its own ledger. Conflicting identities
            # also cast doubt on the transfer itself and its opposite endpoint.
            area = leg["to_area"] if leg["side"] == "in" else leg["from_area"]
            events = ("receipt", "return_from_work") if leg["side"] == "in" else ("issue", "supplier_return")
            item = by_line[key]
            if (not item or item["area"] != area or item["event"] not in events
                    or any(item[k] != leg[k] for k in (*ITEM, "quantity", "date"))):
                blocked.update((leg["item_code"], leg["lot_id"], place)
                               for place in (leg["from_area"], leg["to_area"]))
    return blocked


def _flow_totals(items, lot, doc, source, conflict):
    quantities = Counter()
    used = []
    for values in group(items, ticket_key).values():
        entry = same(values)
        if (entry is None or any(item["row_id"] in conflict for item in values) or not source.link(entry)
                or entry["confirmed_by"] is None or not doc["work_day"] <= entry["date"] <= doc["as_of"]
                or any(entry[k] != lot[k] for k in ITEM)):
            return None, used
        value = material_quantity(entry["quantity"], entry["unit"])
        if value is None or value <= 0:
            return None, used
        quantities[entry["event"]] += value
        used.append(entry)
    return quantities, used


def _transfer_totals(lot, transfers):
    by_direction, originals = Counter(), []
    for entry in transfers:
        if not any(leg["item_code"] == lot["item_code"] and leg["lot_id"] == lot["lot_id"]
                   and lot["area"] in (leg["from_area"], leg["to_area"]) for leg in entry["originals"]):
            continue
        originals.append(entry)
        leg = entry["departure"]
        if entry["status"] != "DA_DOI_CHIEU" or any(leg[k] != lot[k] for k in ITEM):
            return None, originals
        direction = "out" if leg["from_area"] == lot["area"] else "in"
        by_direction[direction] += material_quantity(leg["quantity"], leg["unit"])
    return by_direction, originals


def _portable(value):
    return value <= 999_999_999_999 and value.normalize().as_tuple().exponent >= -6


def _decimal_json(value):
    return int(value) if value == int(value) else format(value.normalize(), "f")


def _label_for_handoff(value):
    return len(value) <= 180 and value == value.strip() and value.isprintable()


def review(doc, source_id, ctx):
    source = ready(doc, SCHEMA, source_id, ctx)
    transfers, transfer_problem = _source_transfers(doc, ctx)
    lots = group(doc["lots"], _stock_key)
    movements = group(doc["movements"], _stock_key)
    overlapping = _overlapping_lots(doc["movements"], transfers)
    conflict = {key for key, copies in group(doc["movements"], lambda item: item["row_id"]).items() if same(copies) is None}
    lot_conflict = {key for key, copies in group(doc["lots"], lambda item: item["row_id"]).items() if same(copies) is None}
    for items in group(doc["movements"], ticket_key).values():
        if same(items) is None:
            conflict.update(item["row_id"] for item in items)
    notes, handoff, draft = [], [], []
    counts = Counter()
    for key, items in lots.items():
        lot = items[0]
        raw = movements.get(key, [])
        flows, used = _flow_totals(raw, lot, doc, source, conflict)
        moved, traced = _transfer_totals(lot, transfers)
        qty = {name: material_quantity(lot[name], lot["unit"]) for name in ("opening", "counted", "hold", "pending_check", "reserved")}
        pending = []
        if (same(items) is None or any(item["row_id"] in lot_conflict for item in items) or not source.link(lot)
                or not scoped(doc, lot)):
            pending.append("Cần kiểm lại mã lô, vị trí, đơn vị hoặc lần sửa thẻ kho.")
        if qty["opening"] is None or flows is None:
            pending.append("Thiếu tồn đầu hoặc phiếu nhập, xuất, hoàn đúng ngày, lô và đơn vị.")
        if transfer_problem or moved is None:
            pending.append(transfer_problem or "Có phiếu chuyển chưa đối chiếu được hai đầu hoặc sai đơn vị.")
        if key in overlapping:
            pending.append("Một dòng chứng từ được kê cả ở sổ nhập xuất và sổ điều chuyển.")
        book = None if pending else (qty["opening"] + flows["receipt"] + flows["return_from_work"] + moved["in"]
                                     - flows["issue"] - flows["supplier_return"] - moved["out"])
        count_valid = qty["counted"] is not None and lot["counted_by"] is not None and lot["counted_on"] == doc["as_of"]
        difference = qty["counted"] - book if count_valid and book is not None else None
        if book is not None and book < 0:
            pending.append("Tồn sổ âm. Đối chiếu chứng từ trước khi tính tồn khả dụng.")
        if not count_valid:
            pending.append("Thiếu xác nhận kiểm đếm đúng ngày chốt.")
        if difference:
            pending.append("Thực đếm lệch tồn sổ. Chuyển kế toán vật tư kiểm đếm lại.")
        hold = qty["hold"] + qty["pending_check"] if qty["hold"] is not None and qty["pending_check"] is not None else None
        reserved = qty["reserved"]
        qa_ok = (lot["qa_status"] != "unknown" and lot["qa_confirmed_by"] is not None and lot["qa_confirmed_on"] is not None
                 and lot["qa_confirmed_on"] <= doc["as_of"])
        if not qa_ok or hold is None or reserved is None or not lot["reservations_confirmed"]:
            pending.append("Chưa tách được hàng giữ, hàng chờ kiểm và hàng đã dành có xác nhận.")
        if book is not None and hold is not None and reserved is not None and (
            hold + reserved > book or (lot["qa_status"] == "hold" and hold != book)
            or (lot["qa_status"] == "cleared" and hold != 0)
        ):
            pending.append("Số giữ, chờ kiểm hoặc đã dành mâu thuẫn với tồn và trạng thái QA/QC.")
        available = book - hold - reserved if not pending else None
        if available is not None:
            values = (book, hold, reserved, available)
            if all(_portable(value) for value in values) and all(_label_for_handoff(lot[k]) for k in ("spec", "locator")):
                handoff.append(dict(project=doc["project"], ref=lot["source"], revision=lot["revision"], date=doc["as_of"],
                                    locator=lot["locator"], area=lot["area"], **{field: lot[field] for field in ITEM},
                                    **dict(zip(("quantity", "held", "reserved", "available"), map(_decimal_json, values)))))
            else:
                pending.append("Quy cách, vị trí dòng hoặc độ chính xác số vượt định dạng bàn giao mua hàng.")
        counts["discrepancies"] += difference is not None and difference != 0
        counts["held"] += bool(pending)
        record = dict(**{name: lot[name] for name in (*_KEYS, "unit", "spec")},
                      book=json_number(book), counted=lot["counted"], difference=json_number(difference),
                      held_quantity=json_number(hold), pending_check=lot["pending_check"], available=json_number(available),
                      reserved=lot["reserved"], state="CHO" if pending else "DA_DOI_CHIEU", originals=items,
                      movements=raw, verified_movements=used, transfers=traced, recipient=doc["accounting_contact"] if pending else doc["procurement_contact"])
        draft.append(record)
        notes.append(row(lot["lot_id"], "STOCK_LOT_BALANCE", "fail" if difference else "unknown" if pending else "pass",
                         " ".join(pending) if pending else "Đã đối chiếu tồn sổ, thực đếm, hàng giữ và hàng đã dành.", **record))
    for key in sorted(movements.keys() - lots.keys()):
        notes.append(row(key[1], "STOCK_MOVEMENT_UNLINKED", "unknown", "Phiếu kho chưa ghép được mã hàng, lô và vị trí.",
                         originals=movements[key], recipient=doc["warehouse_contact"]))
    only = draft[0] if len(draft) == 1 else {}
    return dict(rows=notes, summary=dict(lots=len(lots), held_rows=counts["held"], discrepancies=counts["discrepancies"],
                                        procurement_rows=len(handoff), book=only.get("book"), counted=only.get("counted"),
                                        difference=only.get("difference"), available=only.get("available")),
                data=dict(source_checks=source.report(), status="draft", project=doc["project"], scope=doc["scope"], shift=doc["shift"],
                          stock_check=handoff, lots=draft))
