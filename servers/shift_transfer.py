"""Reconcile serialized tools and the two receipts of a shift handover."""

from collections import Counter

from servers.onboarding_schema import obj, pick
from servers.package_common import KEY, TEXT, array, document, group, nullable, row
from servers.shift_common import BASE, LINE, QTY, STAMP, UNIT, identity, ready, same, scoped, stamp, unique_rows


_TOOL = obj(**LINE, tool_id=KEY, item_code=KEY, lot_id=nullable(KEY), area=KEY, crew_id=KEY)
_MOVEMENT = obj(**LINE, tool_id=KEY, item_code=KEY, lot_id=nullable(KEY), area=KEY, ticket_id=KEY,
                transfer_id=nullable(KEY), line_id=KEY, event=pick("received", "returned", "transferred", "transfer_received"),
                from_location=KEY, to_location=KEY, receiver=nullable(TEXT), quantity=QTY, unit=UNIT, occurred_at=STAMP)
SCHEMA = document("site-transfer-tools-v1", **BASE, role_id=pick("vn-foreman"), warehouse_contact=TEXT,
                  tools=array(_TOOL, 1024, 1), movements=array(_MOVEMENT, 4096))


def _events(doc):
    notes, clean = [], []
    conflict = set()
    duplicate = 0
    for key, entries in unique_rows(doc["movements"]).items():
        if same(entries) is None:
            conflict.update(item["tool_id"] for item in entries)
            notes.append(row(key, "SHIFT_MOVEMENT_DUPLICATE", "unknown", "Cùng mã dòng phiếu nhưng nội dung khác nhau.",
                             sources=[identity(item) for item in entries], recipient=doc["warehouse_contact"]))
    for entries in group(doc["movements"], lambda item: (item["ticket_id"], item["line_id"], item["event"])).values():
        event = same(entries)
        if event is None:
            conflict.update(item["tool_id"] for item in entries)
        else:
            duplicate += len(entries) - 1
            clean.append(event)
    transfers = group((item for item in clean if item["transfer_id"] is not None),
                      lambda item: (item["transfer_id"], item["line_id"]))
    for entries in transfers.values():
        if len({item["tool_id"] for item in entries}) != 1:
            conflict.update(item["tool_id"] for item in entries)
    return group(clean, lambda item: item["tool_id"]), duplicate, conflict, notes


def _valid_event(item, tool, source, doc):
    return (source.link(item) and scoped(doc, item)
            and all(item[key] == tool[key] for key in ("item_code", "lot_id", "area"))
            and item["quantity"] == 1 and item["unit"] == "ea" and item["receiver"] is not None
            and item["from_location"] != item["to_location"]
            and doc["work_day"] <= stamp(item["occurred_at"]).date().isoformat() <= doc["as_of"])


def _reconcile(tool, events, source, doc):
    by_event = group(events, lambda item: item["event"])
    starts, returns = by_event["received"], by_event["returned"]
    start_verified = (len(starts) == 1 and _valid_event(starts[0], tool, source, doc)
                      and starts[0]["transfer_id"] is None and starts[0]["to_location"] == tool["crew_id"])
    if not start_verified:
        return "hold", "Thiếu hoặc trùng phiếu giao dụng cụ đầu ca đã có người nhận.", False
    if not all(_valid_event(item, tool, source, doc) for item in events):
        return "hold", "Có phiếu sai nguồn, phạm vi, số lượng, đơn vị, giờ hoặc thiếu người nhận.", True
    sent, received = by_event["transferred"], by_event["transfer_received"]
    if not returns and not sent and not received:
        return "missing", "Chưa có phiếu trả hoặc bàn giao cuối ca.", True
    if (returns and (sent or received)) or max(len(returns), len(sent), len(received)) > 1:
        return "hold", "Dụng cụ vừa có phiếu trả vừa chuyển hoặc có nhiều phiếu cùng trạng thái.", True
    origin = starts[0]
    if returns:
        end = returns[0]
        if (end["transfer_id"] is None and end["from_location"] == origin["to_location"]
                and end["to_location"] == origin["from_location"] and end["ticket_id"] != origin["ticket_id"]
                and stamp(end["occurred_at"]) >= stamp(origin["occurred_at"])):
            return "returned", "Đã đối chiếu phiếu trả, kho nhận và dụng cụ.", True
        return "hold", "Phiếu trả sai nơi giao nhận, trùng phiếu hoặc sai thứ tự thời gian.", True
    if not sent or not received:
        return "hold", "Chưa có đủ phiếu ở cả đầu giao và đầu nhận bàn giao.", True
    outgoing, incoming = sent[0], received[0]
    fields = ("transfer_id", "line_id", "tool_id", "item_code", "lot_id", "from_location", "to_location", "quantity", "unit")
    if (outgoing["transfer_id"] is None or outgoing["from_location"] != origin["to_location"]
            or len({outgoing["ticket_id"], incoming["ticket_id"], origin["ticket_id"]}) != 3
            or any(outgoing[key] != incoming[key] for key in fields)
            or not stamp(origin["occurred_at"]) <= stamp(outgoing["occurred_at"]) <= stamp(incoming["occurred_at"])):
        return "hold", "Hai đầu chuyển giao khác giao dịch, phạm vi, số lượng, đơn vị hoặc thời gian.", True
    return "transferred", "Đã ghép hai phiếu giao nhận theo giao dịch, dòng và mã dụng cụ.", True


def review(doc, source_id, ctx):
    source = ready(doc, SCHEMA, source_id, ctx)
    events, duplicates, conflict, notes = _events(doc)
    tools = group(doc["tools"], lambda item: item["tool_id"])
    invalid_rows = {item["tool_id"] for items in unique_rows(doc["tools"]).values() if same(items) is None
                    for item in items}
    states = Counter()
    verified_received = 0
    draft = []
    for tool_id, entries in tools.items():
        tool = same(entries)
        movements = events.get(tool_id, [])
        if tool is None or tool_id in invalid_rows or not source.link(tool) or not scoped(doc, tool):
            status, detail, received = "hold", "Mã dụng cụ trùng, sai phạm vi hoặc chưa xác minh được nguồn.", False
        else:
            status, detail, received = _reconcile(tool, movements, source, doc)
        if tool_id in conflict:
            status, detail = "hold", "Mã dòng phiếu hoặc mã giao dịch xuất hiện với thông tin mâu thuẫn."
        if received:
            verified_received += 1
        states[status] += 1
        disposition = next((item for item in movements if item["event"] == (
            "returned" if status == "returned" else "transfer_received")), None) if status in {"returned", "transferred"} else None
        item = dict(tool_id=tool_id, item_code=entries[0]["item_code"], area=entries[0]["area"],
                    crew_id=entries[0]["crew_id"], unit="ea", disposition=status,
                    state="DA_DOI_CHIEU" if disposition else "CHO", received=received,
                    counted_out=int(disposition is not None),
                    recipient=disposition["receiver"] if disposition is not None else doc["warehouse_contact"],
                    transfer_id=disposition["transfer_id"] if disposition is not None else None,
                    receipt_id=disposition["ticket_id"] if disposition is not None else None,
                    originals=entries, movements=movements)
        draft.append(item)
        notes.append(row(tool_id, "SHIFT_TOOL", "pass" if disposition else "unknown", detail, **item))
    for tool_id in sorted(events.keys() - tools.keys()):
        notes.append(row(tool_id, "SHIFT_TOOL_UNLISTED", "unknown", "Có phiếu cho dụng cụ ngoài danh mục ca.",
                         movements=events[tool_id], recipient=doc["warehouse_contact"]))
    summary = dict(tools=len(tools), received=verified_received, returned=states["returned"],
                   transferred=states["transferred"], unaccounted=states["missing"], held=states["hold"],
                   unreconciled=verified_received - states["returned"] - states["transferred"],
                   duplicate_movements=duplicates, unlisted_tools=len(events.keys() - tools.keys()))
    return dict(rows=notes, summary=summary, data=dict(source_checks=source.report(), role_id=doc["role_id"], scope=doc["scope"], shift=doc["shift"],
                work_day=doc["work_day"], as_of=doc["as_of"], status="draft", tools=draft))
