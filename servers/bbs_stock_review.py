"""Recompute a measured BBS, allocate verified lots and estimate incremental cash outlay."""
from servers import bbs_stock_audit, bbs_stock_cost, bbs_stock_cut, revit_bbs_review
from servers.onboarding_schema import obj, pick, string, tool
from servers.storage import check

NAME = "bbs_stock_review"


def definition():
    schedule = revit_bbs_review.definition()["inputSchema"]
    fields = schedule["properties"]
    bar = fields["bars"]["items"]["properties"]
    code = fields["document"]
    size = dict(grade=code, diameter_mm=bar["diameter_mm"])
    length = fields["stock_mm"]

    def integer(high, low=0):
        return dict(type="integer", minimum=low, maximum=high)

    def many(items, limit=256, minimum=0):
        return dict(type="array", items=items, minItems=minimum, maxItems=limit)

    count = integer(256)
    money = integer(10**9, 1)
    amount = integer(260_000_000_000)
    nullable = dict(type=["integer", "null"], minimum=0, maximum=260_000_000_000)
    flag = dict(type="boolean")
    lot = dict(**size, lot_id=code, length_mm=length, quantity=integer(256, 1),
               status=pick("available", "reserved", "blocked"))
    rate = obj(**size, stock_mm=length, bar_vnd=money)
    meta = dict(as_of=dict(string(10), format="date"), inventory_source=code,
                price_source=code, cut_vnd=integer(10_000_000))
    inputs = obj(bbs=schedule, **meta, inventory=many(obj(**lot), 64), rates=many(rate, 64))
    totals = dict(new_count=count, inventory_count=count, pieces=count)
    mm = integer(25_600_000)
    balance = obj(**totals, input_mm=mm, cut_mm=mm, loss_mm=mm, offcut_mm=mm,
                  lots=many(obj(**lot, used=count, remaining=count), 64))
    pattern = obj(**size, origin=pick("inventory", "new"), lot_id={"anyOf": [code, pick("")]},
                  length_mm=length, marks=many(code, minimum=1), cuts_mm=many(length, minimum=1),
                  loss_mm=mm, offcut_mm=mm)
    charges = dict(purchase_vnd=nullable, cutting_vnd=amount, total_vnd=nullable)
    group = obj(**size, **totals, bar_vnd={"anyOf": [money, {"type": "null"}]}, **charges)
    cost = obj(complete=flag, **charges, by_size=many(group, 64, 1))
    outputs = obj(**meta, document=code, revision=code, stock_mm=length, kerf_mm=fields["kerf_mm"],
                  patterns=many(pattern, minimum=1), balance=balance, cost=cost, optimal=flag,
                  explanation=string(480), status=pick("review_required"), write_allowed={"const": False, **flag})
    return dict(tool(NAME, "Đối chiếu cây thép tồn với bản trích BBS theo mác, đường kính và lô. "
                     "Minimize new bars, then total input length. Rates in VND per new bar, cutting fee per piece. "
                     "Read-only scenario. No inventory update, purchase order or fabrication approval.",
                     inputs, outputs), phase=1, domain="qto", effect="read", strict=True)


def run(args):
    # The caller supplies measurements. Never trust client-calculated quantities or cuts.
    bbs = revit_bbs_review.run(args["bbs"])
    rows, stock, kerf = bbs["rows"], bbs["stock_mm"], bbs["kerf_mm"]
    inventory = args["inventory"]
    plan = bbs_stock_cut.plan(rows, inventory, stock, kerf)
    patterns = plan["patterns"]
    balance = bbs_stock_audit.verify(rows, inventory, stock, kerf, patterns)
    cost = bbs_stock_cost.price(patterns, args["rates"], stock, args["cut_vnd"])
    for key in ("new_count", "inventory_count", "pieces"):
        check(sum(g[key] for g in cost["by_size"]) == balance[key], "BBS_STOCK_COST_COUNT")
    check(balance["pieces"] == bbs["pieces"] and
          balance["cut_mm"] == sum(row["cut_mm"] * row["quantity"] for row in rows),
          "BBS_STOCK_DEMAND")
    optimal = plan["optimal"]
    message = ("Theo giả định miễn hao nhát cuối khi vừa khít, phương án dùng ít cây mới nhất, "
               "sau đó ít tổng chiều dài đầu vào nhất trong phạm vi đã khai báo."
               if optimal else "Đã chạm giới hạn tìm kiếm. Phương án đủ thanh và cân chiều dài, chưa chứng minh tối ưu.")
    message += " Phí tính theo số thanh thành phẩm."
    if not cost["complete"]:
        message += " Thiếu đơn giá cây mới. Chưa đủ căn cứ tính tổng tiền."
    return dict(document=bbs["document"], revision=bbs["revision"], stock_mm=stock, kerf_mm=kerf,
                **{k: args[k] for k in ("as_of", "inventory_source", "price_source", "cut_vnd")},
                **plan, balance=balance, cost=cost, explanation=message,
                status="review_required", write_allowed=False)
