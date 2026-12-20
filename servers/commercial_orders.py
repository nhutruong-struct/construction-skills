"""One BOQ requirement or one delivery location per review."""
from decimal import ROUND_CEILING

from servers.commercial_sources import Packet, REF, day, instant, select, vnd


ITEM = ("item_code", "spec", "area", "unit")
PRICE = {"currency": "VND", "tax_basis": "before_tax"}


def _product(p, row, qty, price):
    result = qty * price
    if result != int(result):
        p.note(row, "rounding", "unknown", "Giá trị lẻ đồng. Cần quy tắc làm tròn được xác nhận.")
        return None
    return int(result)


def tender(raw):
    keys = (*ITEM, "package", "requirement")
    p = Packet(raw, keys)
    scope = select(raw, *keys)
    invitation = p.source("invitation", scope, qty=("quantity",))
    addendum = p.source("addendum", {**scope, "revision": raw["revision"]},
                        labels=("replaces", "previous_revision"), qty=("quantity",))
    if addendum and (not invitation or addendum["replaces"] != invitation["ref"]
                     or addendum["previous_revision"] != invitation["revision"]
                     or addendum["date"] < invitation["date"]):
        p.note(addendum, "replacement", "fail", "Chưa khớp số hiệu, ngày hoặc lần sửa của hồ sơ mời thầu.")
        addendum = None
    active = addendum or invitation
    due = instant(active.get("deadline")) if active else None
    if not due or not addendum:
        p.note(active, "deadline", "unknown", "Cần hạn nộp kèm múi giờ của phụ lục hiện hành.")
    else:
        p.note(active, "deadline", "pass" if due > p.cutoff else "fail",
               "Còn thời gian rà soát." if due > p.cutoff else "Đã tới thời điểm đóng thầu theo bản trích.",
               deadline=active["deadline"])
    evidence = p.source("proof", {**scope, "applies_to": raw["revision"]})
    if evidence:
        p.note(evidence, "proof", "info", "Đối chiếu nội dung minh chứng tại vị trí này.", **scope)

    rate = p.source("rate", {**scope, **PRICE, "applies_to": raw["revision"]}, money=("unit_price_vnd",))
    old = invitation["quantity"] if invitation else None
    new = addendum["quantity"] if addendum else None
    delta = new - old if addendum else None
    increase = total = None
    if rate and addendum:
        increase = _product(p, rate, delta, rate["unit_price_vnd"])
        total = _product(p, rate, new, rate["unit_price_vnd"])
    p.note(addendum or raw, "requirement", "info" if total is not None else "unknown",
           "Đối chiếu riêng dòng BOQ với phụ lục và cơ sở giá trước thuế.", **scope,
           invitation_ref=invitation and invitation["ref"], rate_ref=rate and rate["ref"],
           old_quantity=old, new_quantity=new, difference=delta, unit_price_vnd=rate and rate["unit_price_vnd"],
           difference_vnd=increase, revised_vnd=total)
    mismatch = 0
    forms = []
    for key, name in (("boq", "Bảng khối lượng"), ("bid", "Đơn dự thầu")):
        form = p.source(key, {**scope, **PRICE}, qty=("quantity",), money=("amount_vnd",))
        if not form:
            continue
        forms.append(form)
        matches = form["quantity"] == new and form["amount_vnd"] == total and form["revision"] == raw["revision"]
        outcome = "unknown" if total is None else "pass" if matches else "fail"
        mismatch += int(outcome == "fail")
        p.note(form, key, outcome, name + (" khớp phụ lục." if matches else " cần rà số lượng, giá trị và lần sửa."),
               quantity=form["quantity"], amount_vnd=form["amount_vnd"], required_quantity=new, required_vnd=total)
    if len(forms) == 2 and select(forms[0], "quantity", "amount_vnd") != select(forms[1], "quantity", "amount_vnd"):
        for row in forms:
            p.note(row, "form_conflict", "fail", "Đơn và bảng tổng hợp khác nhau. Rà cả hai vị trí.")
    if addendum:
        p.data["requirement"] = dict(**select(addendum, *REF), **scope, quantity=new)
    return p.finish("Trưởng phòng đấu thầu kiểm tra hồ sơ và thời điểm nộp trước khi trình.",
                    old_quantity=old, new_quantity=new, difference=delta, unit=raw["unit"],
                    difference_vnd=increase, revised_vnd=total, mismatched_forms=mismatch)


def _supply(p, scope, need_by):
    stock, incoming, late = 0, 0, 0
    p.data["stock_check"] = []
    p.data["delivery_check"] = []
    for row in p.series("stock", scope, key=("lot_id",), qty=("quantity", "held", "reserved", "available")):
        if day(row["date"]) != p.cutoff.date():
            p.note(row, "stock", "unknown", "Cần tồn khả dụng tại ngày chốt.", lot_id=row["lot_id"])
            continue
        if row["quantity"] - row["held"] - row["reserved"] != row["available"]:
            p.note(row, "stock", "fail", "Tồn khả dụng không khớp tổng trừ hàng giữ và hàng đã dành.",
                   lot_id=row["lot_id"])
            continue
        stock += row["available"]
        line = select(row, "lot_id", "quantity", "held", "reserved", "available")
        p.data["stock_check"].append(dict(**select(row, *REF), **scope, **line))
        p.note(row, "stock", "pass", "Chỉ trừ tồn khả dụng đúng lô và quy cách.", **scope, **line)
    for row in p.series("deliveries", scope, key=("po", "line_id", "batch_id"), dates=("arrival",),
                        qty=("quantity", "received"), flags=("confirmed", "allocated", "on_hold")):
        balance = row["quantity"] - row["received"]
        if balance < 0:
            p.note(row, "deliveries", "fail", "Lượng đã nhận vượt số đặt của đợt giao.")
            continue
        delayed = row["arrival"] > need_by
        if delayed:
            late += balance
        eligible = (p.cutoff.date() <= day(row["arrival"]) and not delayed
                    and row["confirmed"] and row["allocated"] and not row["on_hold"])
        incoming += balance if eligible else 0
        line = select(row, "po", "line_id", "batch_id", "arrival", "quantity", "received",
                      "confirmed", "allocated", "on_hold")
        line.update(eligible_quantity=balance if eligible else 0)
        p.data["delivery_check"].append(dict(**select(row, *REF), **scope, **line))
        p.note(row, "deliveries", "pass" if eligible else "warning",
               "Trừ phần còn phải giao đúng hạn." if eligible else
               "Kiểm ngày giao, tình trạng giữ hàng và xác nhận dành cho vị trí này. Không trừ.", **scope, **line)
    return stock, incoming, late


def _quotes(p, scope, need_by, required):
    offers = {}
    for row in p.series("quotes", {**scope, **PRICE}, key=("vendor",), money=("unit_price_vnd",),
                        qty=("pack",), dates=("order_by", "arrival"), flags=("freight_included",)):
        freight = row.get("freight_vnd")
        if row["freight_included"] and (freight is None or (vnd(freight) and freight == 0)):
            freight = 0
        elif row["freight_included"] or not vnd(freight):
            p.note(row, "quotes", "unknown", "Bổ sung cước chưa gồm hoặc rà cước tính hai lần.", vendor=row["vendor"])
            continue
        if not row["pack"] or not (p.cutoff.date() <= day(row["order_by"]) <= day(row["arrival"]) <= day(need_by)):
            p.note(row, "quotes", "fail", "Rà bội đóng gói, hạn đặt và ngày giao trước khi so giá.", vendor=row["vendor"])
            continue
        packs = (required / row["pack"]).to_integral_value(rounding=ROUND_CEILING)
        buy = packs * row["pack"]
        cost = _product(p, row, buy, row["unit_price_vnd"])
        if cost is None:
            continue
        total = cost + freight
        offers[row["vendor"]] = total
        p.note(row, "delivered_price", "info", "Giá giao đến trước thuế theo số kiện nguyên.", **scope,
               **select(row, "vendor", "unit_price_vnd", "pack", "order_by", "arrival"),
               packs=packs, buy_quantity=buy, freight_vnd=freight, delivered_vnd=total)
    p.data["offers_vnd"] = offers
    if len(offers) < 2 or p.blocked.intersection(("quotes", "rounding")):
        p.note(None, "comparison", "unknown", "Chờ đủ báo giá có thể so sánh. Chưa xếp hạng.")
        return None, None, None
    ordered = sorted(offers.values())
    lowest = [vendor for vendor in offers if offers[vendor] == ordered[0]]
    p.note(None, "comparison", "info", "Đối chiếu đơn giá và thời hạn. Không tự chọn nhà cung cấp.",
           lowest=lowest, difference_vnd=ordered[1] - ordered[0])
    return lowest[0] if len(lowest) == 1 else None, ordered[0], ordered[1] - ordered[0]


def procurement(raw):
    p = Packet(raw, ITEM)
    scope = select(raw, *ITEM)
    request = p.source("demand", scope, qty=("quantity",), dates=("need_by",))
    reserve = p.source("reserve", scope, qty=("quantity",), flags=("approved",))
    if reserve and not reserve["approved"]:
        p.note(reserve, "reserve", "unknown", "Chờ xác nhận lượng dự trữ. Không tự cộng vào nhu cầu.")
    required = stock = incoming = late = vendor = low = difference = None
    if request:
        need_by = request["need_by"]
        if day(need_by) < p.cutoff.date():
            p.note(request, "demand", "fail", "Ngày cần đã qua. Cần lịch thay thế.")
        stock, incoming, late = _supply(p, scope, need_by)
        if not p.blocked:
            required = max(0, request["quantity"] + reserve["quantity"] - stock - incoming)
            p.note(request, "required", "pass", "Nhu cầu cộng dự trữ đã duyệt, trừ tồn và phần kịp giao.",
                   **scope, need_by=need_by, quantity=request["quantity"], reserve=reserve["quantity"],
                   available=stock, incoming=incoming, required=required)
            if required:
                vendor, low, difference = _quotes(p, scope, need_by, required)
    return p.finish("Thủ kho xác nhận tồn, QS kiểm chi phí trước khi trình trưởng mua hàng.",
                    unit=raw["unit"], available=stock if "stock" not in p.blocked else None,
                    on_time=incoming if "deliveries" not in p.blocked else None,
                    late=late if "deliveries" not in p.blocked else None, required=required,
                    lowest_vendor=vendor, lowest_vnd=low, difference_vnd=difference)
