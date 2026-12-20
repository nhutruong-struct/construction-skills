"""Reconcile two-sided transfer tickets by one transaction line and item identity."""

from servers.onboarding_schema import obj, pick
from servers.package_common import DAY, KEY, TEXT, group, nullable, row
from servers.shift_common import LINE, QTY, number, same


MATERIAL_UNIT = pick("m", "m2", "m3", "ea", "kg", "t", "L", "set", "bar", "point", "bag", "panel", "box")
ITEM = dict(item_code=KEY, spec=TEXT, lot_id=KEY, unit=MATERIAL_UNIT)
_MATCH = (*ITEM, "holder_id", "kind", "from_area", "to_area", "quantity")
TICKET = obj(**LINE, **ITEM, holder_id=nullable(KEY), transfer_id=KEY, line_id=KEY, ticket_id=KEY,
             kind=pick("transfer", "return"), side=pick("out", "in"), from_area=KEY, to_area=KEY,
             quantity=nullable(QTY), date=DAY, confirmed_by=nullable(TEXT))


def material_quantity(value, unit):
    quantity = number(value)
    if quantity is not None and unit in {"ea", "set", "bar", "point", "bag", "panel", "box"} and quantity % 1:
        return None
    return quantity


def ticket_key(item):
    # A receipt or issue line keeps its identity across lots, sides and ledgers.
    return item["ticket_id"], item["line_id"]


def _verify(entries, doc, source, conflict):
    sides = group(entries, lambda item: item["side"])
    departure, receipt = same(sides["out"]), same(sides["in"])
    if any(item["row_id"] in conflict for item in entries) or departure is None or receipt is None:
        return "Thiếu một đầu giao nhận hoặc phiếu cùng mã có nội dung khác nhau."
    acceptable = all(source.link(item) and item["confirmed_by"] is not None and doc["work_day"] <= item["date"] <= doc["as_of"]
                     and item["from_area"] in doc["areas"] and item["to_area"] in doc["areas"] for item in (departure, receipt))
    quantity = material_quantity(departure["quantity"], departure["unit"])
    if not acceptable or quantity is None or quantity <= 0 or departure["from_area"] == departure["to_area"]:
        return "Phiếu thiếu người xác nhận, sai nguồn, phạm vi, số lượng hoặc ngày."
    if (departure["ticket_id"] == receipt["ticket_id"] or receipt["date"] < departure["date"]
            or any(departure[k] != receipt[k] for k in _MATCH)):
        return "Hai đầu khác mã phiếu, mã hàng, lô, nơi nhận, đơn vị, số lượng hoặc thứ tự ngày."
    return None


def reconcile(doc, events, source, recipient, reused=frozenset()):
    conflicts = {key for key, copies in group(events, lambda item: item["row_id"]).items() if same(copies) is None}
    for copies in group(events, ticket_key).values():
        if same(copies) is None:
            conflicts.update(item["row_id"] for item in copies)
    result, notes, duplicates = [], [], 0
    grouped = group(events, lambda item: (item["transfer_id"], item["line_id"]))
    for (transfer_id, line_id), entries in grouped.items():
        problem = _verify(entries, doc, source, conflicts)
        if any(ticket_key(item) in reused for item in entries):
            problem = "Cùng dòng phiếu xuất hiện ở sổ bó thép và sổ điều chuyển. Kiểm lại cả hai đầu."
        if not problem:
            duplicates += len(entries) - 2
        change = dict(transfer_id=transfer_id, line_id=line_id, status="CHO" if problem else "DA_DOI_CHIEU",
                      departure=same([item for item in entries if item["side"] == "out"]),
                      receipt=same([item for item in entries if item["side"] == "in"]), originals=entries)
        result.append(change)
        notes.append(row(transfer_id, "TRADE_TRANSFER_TICKET", "unknown" if problem else "pass", problem or
                         "Đã ghép một giao dịch từ hai phiếu có xác nhận.", recipient=recipient, **change))
    return result, notes, duplicates
