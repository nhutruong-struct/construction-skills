"""Reconcile formwork sets, rebar bundles and material transfer receipts."""

from collections import Counter

from servers.onboarding_schema import obj, pick
from servers.package_common import DAY, KEY, TEXT, array, document, group, nullable, row
from servers.shift_common import BASE, LINE, QTY, json_number, number, ready, same, scoped
from servers.trade_tickets import ITEM, TICKET, material_quantity, reconcile, ticket_key


_BASE = dict(**BASE, project=KEY, warehouse_contact=TEXT, foreman=TEXT, transfers=array(TICKET, 4096))
_SET = obj(**LINE, **ITEM, area=KEY, set_id=KEY, element_id=KEY, item_kind=pick("panel", "accessory"),
           received=nullable(QTY), in_use=nullable(QTY),
           on_site=nullable(QTY), transferred=nullable(QTY), returned=nullable(QTY), pending_check=nullable(QTY),
           reported_area_m2=nullable(QTY))
FORMWORK = document("site-transfer-formwork-v1", **_BASE, role_id=pick("vn-formwork-worker"), sets=array(_SET, 1024, 1))
_BUNDLE = obj(**LINE, **ITEM, area=KEY, bundle_id=KEY, element_id=KEY, mark=KEY, bbs_revision=KEY,
              opening=nullable(QTY), counted=nullable(QTY))
_MOVEMENT = obj(**LINE, **ITEM, area=KEY, bundle_id=KEY, element_id=KEY, mark=KEY, bbs_revision=KEY, ticket_id=KEY,
                line_id=KEY, event=pick("received", "installed", "returned", "fabricated"), quantity=nullable(QTY),
                date=DAY, confirmed_by=nullable(TEXT))
_BBS = obj(**LINE, area=KEY, element_id=KEY, mark=KEY, bbs_revision=KEY)
REBAR = document("site-transfer-rebar-v1", **_BASE, role_id=pick("vn-rebar-worker"), structure_contact=TEXT,
                 bundles=array(_BUNDLE, 1024, 1), movements=array(_MOVEMENT, 4096), bbs=array(_BBS, 1024))
STOCK = document("site-transfer-stock-v1", **_BASE, role_id=pick("vn-site-storekeeper"))
PROFILES = {"site-transfer-formwork-v1": FORMWORK, "site-transfer-rebar-v1": REBAR, "site-transfer-stock-v1": STOCK}


def _related(transfers, holder, item):
    return [entry for entry in transfers if any(
        leg["holder_id"] == holder and leg["item_code"] == item["item_code"] and leg["lot_id"] == item["lot_id"]
        and item["area"] in (leg["from_area"], leg["to_area"]) for leg in entry["originals"])]


def _movement_totals(transfers, item):
    totals = Counter()
    for entry in transfers:
        leg = entry["departure"]
        if entry["status"] != "DA_DOI_CHIEU" or any(leg[k] != item[k] for k in ITEM):
            return None
        which = leg["kind"] if leg["from_area"] == item["area"] else "incoming"
        totals[which] += material_quantity(leg["quantity"], leg["unit"])
    return totals


def _formwork(doc, source, transfers):
    notes, totals = [], Counter()
    grouped = group(doc["sets"], lambda item: (item["set_id"], item["item_code"], item["lot_id"], item["area"]))
    areas = {}
    fields = ("received", "in_use", "on_site", "transferred", "returned", "pending_check")
    for key, entries in grouped.items():
        item = entries[0]
        set_id, code, lot, area = key
        related = _related(transfers, set_id, item)
        moved = _movement_totals(related, item)
        quantities = {k: material_quantity(item[k], item["unit"]) for k in fields}
        complete = all(value is not None for value in quantities.values())
        reason = []
        if same(entries) is None or not source.link(item) or not scoped(doc, item):
            reason.append("Xác minh mã bộ, cấu kiện, mã hàng, vị trí và lần sửa nguồn.")
        if not complete or quantities["received"] != sum(quantities[k] for k in fields[1:]):
            reason.append("Số nhận chưa khớp tổng đang dùng, tại khu, chuyển, trả và chờ kiểm.")
        if (moved is None or moved["transfer"] != quantities["transferred"] or moved["return"] != quantities["returned"]
                or (quantities["received"] is not None and moved["incoming"] > quantities["received"])):
            reason.append("Phiếu hai đầu chưa khớp phần chuyển hoặc trả đã kê.")
        balance_verified = not reason
        if quantities["pending_check"]:
            reason.append("Giữ riêng phần chưa kiểm đếm.")
        if reason:
            totals["held_rows"] += 1
        if balance_verified and item["item_kind"] == "panel" and item["unit"] in {"ea", "panel"}:
            for name, value in quantities.items():
                totals[name] += value
            totals["verified_panel_rows"] += 1
        area_m2 = item["reported_area_m2"]
        if area_m2 is not None and same(entries) is not None and source.link(item) and scoped(doc, item):
            areas.setdefault((set_id, item["element_id"], area), set()).add(area_m2)
        notes.append(row(set_id, "FORMWORK_BALANCE", "unknown" if reason else "pass", " ".join(reason) if reason else
                         "Đã đối chiếu từng nhóm tấm, phụ kiện và phiếu chuyển.", item_code=code, lot_id=lot,
                         area=area, unit=item["unit"], item_kind=item["item_kind"], element_id=item["element_id"], reported_area_m2=area_m2,
                         original=entries, transfers=related, state="CHO" if reason else "DA_DOI_CHIEU",
                         recipient=doc["foreman"], warehouse_contact=doc["warehouse_contact"], **item_quantities(quantities)))
    for (set_id, element, area), values in areas.items():
        if len(values) != 1:
            notes.append(row(set_id, "FORMWORK_AREA_CONFLICT", "unknown", "Cùng bộ và cấu kiện có nhiều diện tích đã báo.",
                             element_id=element, area=area, recipient=doc["foreman"]))
    area_total = sum(next(iter(values)) for values in areas.values()) if areas and all(len(v) == 1 for v in areas.values()) else None
    summary = dict(set_rows=len(grouped), held_rows=totals["held_rows"], reported_area_m2=area_total,
                   **{k + "_panels": json_number(totals[k]) if totals["verified_panel_rows"] else None for k in fields})
    return notes, summary


def item_quantities(values):
    return {k: json_number(value) for k, value in values.items()}


def _rebar_movements(doc, bundle, rows, source, conflicts):
    totals = Counter()
    for values in group(rows, ticket_key).values():
        item = same(values)
        if (item is None or any(item["row_id"] in conflicts for item in values) or not source.link(item)
                or item["confirmed_by"] is None or not doc["work_day"] <= item["date"] <= doc["as_of"]
                or any(item[k] != bundle[k] for k in (*ITEM, "area", "element_id", "mark", "bbs_revision"))):
            return None
        qty = material_quantity(item["quantity"], item["unit"])
        if qty is None or qty <= 0:
            return None
        totals[item["event"]] += qty
    return totals


def _rebar(doc, source, transfers, reused):
    notes, counts = [], Counter()
    bundles = group(doc["bundles"], lambda item: item["bundle_id"])
    bbs = group(doc["bbs"], lambda item: (item["element_id"], item["mark"], item["area"]))
    movements = group(doc["movements"], lambda item: item["bundle_id"])
    conflicts = {key for key, values in group(doc["movements"], lambda item: item["row_id"]).items() if same(values) is None}
    for key, values in group(doc["movements"], ticket_key).items():
        if key in reused or same(values) is None:
            conflicts.update(item["row_id"] for item in values)
    for bundle_id, entries in bundles.items():
        item = entries[0]
        bbs_line = same(bbs.get((item["element_id"], item["mark"], item["area"]), []))
        matches_bbs = (bbs_line is not None and source.link(bbs_line) and bbs_line["bbs_revision"] == item["bbs_revision"])
        related = _related(transfers, bundle_id, item)
        transferred = _movement_totals(related, item)
        raw = movements.get(bundle_id, [])
        amount = _rebar_movements(doc, item, raw, source, conflicts)
        opening = material_quantity(item["opening"], "bar")
        counted = material_quantity(item["counted"], "bar")
        pending = []
        if any(ticket_key(row) in reused for row in raw):
            pending.append("Dòng phiếu đã kê ở cả sổ bó thép và sổ điều chuyển.")
        linked = source.link(item)
        count_conflict = source.changed_only(item, "counted")
        if (same(entries) is None or item["unit"] != "bar" or not scoped(doc, item)
                or (not linked and not count_conflict) or not matches_bbs):
            pending.append("Chưa khớp mã bó, lô, ký hiệu thanh, khu vực hoặc lần sửa BBS.")
        if opening is None or amount is None or transferred is None:
            pending.append("Thiếu tồn đầu hoặc phiếu nhập, lắp, trả và nhận chuyển hợp lệ.")
        book = None if pending else opening + amount["received"] + transferred["incoming"] - amount["installed"] - (
            amount["returned"] + transferred["transfer"] + transferred["return"])
        if book is not None and book < 0:
            pending.append("Sổ cho kết quả âm, cần kiểm lại các phiếu trừ.")
        comparison = {}
        if not linked:
            pending.append(source.explanation(item))
            counted = None
            if count_conflict and book is not None:
                issued = source.conflict(item)["differences"][0]["issued"]
                if type(issued) in (int, float) and 0 <= issued <= QTY["maximum"] and issued % 1 == 0:
                    comparison = dict(issued_count=issued, issued_difference=json_number(number(issued) - book))
                    pending.append(f'Phiếu gốc lệch {comparison["issued_difference"]} thanh. Xin phiếu đếm lại trước khi thay số.')
        delta = counted - book if counted is not None and book is not None else None
        if counted is None:
            pending.append("Chưa có thực đếm đúng đơn vị thanh.")
        if delta:
            pending.append("Thực đếm lệch tồn sổ, chuyển kho và đội trưởng đối chiếu.")
        counts["held"] += bool(pending)
        counts["discrepancies"] += bool(delta or comparison.get("issued_difference"))
        notes.append(row(bundle_id, "REBAR_BUNDLE_BALANCE", "fail" if delta else "unknown" if pending else "pass",
                         " ".join(pending) if pending else "Đã đối chiếu tồn bó. Thanh đã gia công được theo dõi riêng.",
                         element_id=item["element_id"], mark=item["mark"], bbs_revision=item["bbs_revision"],
                         lot_id=item["lot_id"], area=item["area"], opening=json_number(opening), count=json_number(counted),
                         book=json_number(book), difference=json_number(delta), unit=item["unit"], originals=entries,
                         fabricated=json_number(amount["fabricated"]) if amount is not None else None, movements=raw,
                         transfers=related, recipient=doc["foreman"], warehouse_contact=doc["warehouse_contact"],
                         structure_contact=doc["structure_contact"], **comparison))
    for bundle_id in sorted(movements.keys() - bundles.keys()):
        notes.append(row(bundle_id, "REBAR_BUNDLE_UNLISTED", "warning", "Phiếu chưa ghép được mã bó trong bản kê.",
                         originals=movements[bundle_id], recipient=doc["foreman"]))
    balances = [item for item in notes if item["rule"] == "REBAR_BUNDLE_BALANCE"]
    metrics = {k: balances[0][k] if len(balances) == 1 else None for k in ("book", "count", "difference", "fabricated")}
    return notes, dict(bundle_rows=len(bundles), held_rows=counts["held"], discrepancies=counts["discrepancies"], **metrics)


def review(doc, source_id, ctx):
    schema = PROFILES.get(doc.get("profile"))
    if schema is None:
        raise ValueError("TRADE_TRANSFER_PROFILE")
    source = ready(doc, schema, source_id, ctx)
    reused = {ticket_key(r) for r in doc.get("movements", [])} & {ticket_key(r) for r in doc["transfers"]}
    transfers, notes, duplicates = reconcile(doc, doc["transfers"], source, doc["warehouse_contact"], reused)
    if schema is FORMWORK:
        extra, details = _formwork(doc, source, transfers)
    elif schema is REBAR:
        extra, details = _rebar(doc, source, transfers, reused)
    else:
        extra, details = [], {}
    ok = sum(item["status"] == "DA_DOI_CHIEU" for item in transfers)
    return dict(rows=[*notes, *extra], summary=dict(matched_transfers=ok, held_transfers=len(transfers) - ok,
                                                   duplicate_tickets=duplicates, **details),
                data=dict(source_checks=source.report(), status="draft", role_id=doc["role_id"], project=doc["project"], scope=doc["scope"],
                          areas=doc["areas"], work_day=doc["work_day"], as_of=doc["as_of"], shift=doc["shift"],
                          transfer_source_id=source_id, transfers=transfers))
