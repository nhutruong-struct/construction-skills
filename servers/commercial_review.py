"""Read-only commercial reviews, including an optional separate contract payment voucher."""
from collections import Counter
from decimal import localcontext

from servers.commercial_orders import procurement, tender
from servers.commercial_periods import contract, qs
from servers.commercial_sources import Packet, label, select
from servers.onboarding_schema import obj, string
from servers.storage import valid_id


def _contract_payment(p, ctx):
    """Match a separate cash disbursement to the contract receipt without posting it to the advance."""
    key = p.raw.get("contract_payment_id")
    try:
        valid_id(key)
        payment = ctx.json(key) if ctx is not None else None
    except ValueError:
        p.note(None, "contract_payment", "unknown", "Cần phiếu chi riêng để kiểm khoản thực trả hợp đồng.")
        return
    scope = dict(period=p.raw["period"], currency="VND")
    receipt = p.source("contract_receipt", scope, labels=("contract",), money=("received_vnd",))
    voucher = p.checked(payment, "contract_payment", scope, labels=("contract", "receipt_ref", "receipt_revision"),
                        money=("amount_vnd",), flags=("confirmed",))
    if not voucher or not receipt:
        return
    if (not voucher["confirmed"] or voucher["contract"] != receipt["contract"]
            or voucher["receipt_ref"] != receipt["ref"] or voucher["receipt_revision"] != receipt["revision"]
            or voucher["date"] != receipt["date"] or voucher["date"] > p.raw["date"]
            or voucher["amount_vnd"] != receipt["received_vnd"]):
        p.note(voucher, "contract_payment", "fail", "Phiếu chi và phiếu thu chưa khớp. Chờ kế toán đối chiếu.",
               source_id=key)
        return
    p.note(voucher, "contract_payment", "pass", "Đối chiếu riêng tiền đã trả theo hợp đồng, tách khỏi sổ tạm ứng.",
           source_id=key, **scope, **select(voucher, "contract", "receipt_ref", "receipt_revision"),
           paid_vnd=voucher["amount_vnd"])


def advance(raw, ctx=None):
    keys = ("advance_id", "party", "cost_code", "period")
    p = Packet(raw, keys)
    if "contract_payment_id" in raw or "contract_receipt" in raw:
        _contract_payment(p, ctx)
    scope = dict(**select(raw, *keys), currency="VND")
    opening = p.source("opening", scope, money=("balance_vnd",))
    if opening and opening["date"] > raw["date"]:
        p.note(opening, "opening", "fail", "Ngày đầu kỳ sau ngày lập bảng tạm ứng.")
        opening = None
    vouchers = list(p.series("vouchers", scope, money=("amount_vnd",), labels=("kind",)))
    invoice_fields = ("seller_tax_id", "invoice_series", "invoice_no")

    def identity(row):
        if row["kind"] == "expense" and all(label(row.get(k)) for k in invoice_fields):
            return tuple(row[k].upper() for k in invoice_fields)

    invoices = Counter(identity(row) for row in vouchers)
    totals = Counter()
    for row in vouchers:
        kind, value, invoice = row["kind"], row["amount_vnd"], identity(row)
        if row["date"] > raw["date"] or opening and row["date"] < opening["date"]:
            p.note(row, "vouchers", "fail", "Chứng từ ngoài khoảng từ đầu kỳ đến ngày lập bảng tạm ứng.")
            continue
        if kind not in ("issued", "returned", "expense"):
            p.note(row, "vouchers", "fail", "Loại chứng từ chưa hỗ trợ.")
            continue
        if invoice and invoices[invoice] > 1:
            p.note(row, "vouchers", "fail", "Trùng mã số thuế, ký hiệu và số hóa đơn. Tách cả nhóm.",
                   **select(row, *invoice_fields), amount_vnd=value)
            continue
        if row.get("confirmed") is not None and type(row["confirmed"]) is not bool:
            p.note(row, "vouchers", "fail", "Cần ghi rõ tình trạng xác nhận của chứng từ.")
            continue
        if not row.get("confirmed") or (kind == "expense" and not invoice):
            if kind == "expense":
                totals["pending"] += value
            p.note(row, "unconfirmed", "warning", "Cần chứng từ và xác nhận, chưa thay đổi số dư.",
                   kind=kind, amount_vnd=value)
            continue
        totals[kind] += value
        p.note(row, "voucher", "pass", "Đối chiếu chứng từ đã xác nhận cùng mã ứng.", **scope, kind=kind,
               amount_vnd=value, **(select(row, *invoice_fields) if invoice else {}))
    balance = unexplained = None
    if opening and "vouchers" not in p.blocked:
        balance = opening["balance_vnd"] + totals["issued"] - totals["expense"] - totals["returned"]
        if balance < totals["pending"]:
            p.note(opening, "overrun", "fail", "Số dư âm hoặc số chờ vượt dư. Cần đối chiếu lại chứng từ.")
        else:
            unexplained = balance - totals["pending"]
            if unexplained:
                p.note(opening, "unexplained", "warning", "Cần người nhận giải trình phần dư chưa có bảng kê.",
                       unexplained_vnd=unexplained)
    if raw.get("receivable") is not None:
        ledger = p.source("receivable", scope, money=("balance_vnd",))
        if ledger and ledger["date"] != raw["date"]:
            p.note(ledger, "receivable", "fail", "Cần sổ công nợ cùng ngày với bảng tạm ứng để đối chiếu số dư.",
                   statement_date=raw["date"])
        elif ledger and balance is not None:
            matches = ledger["balance_vnd"] == balance
            p.note(ledger, "receivable", "pass" if matches else "fail",
                   "Sổ công nợ khớp." if matches else "Công nợ lệch số dư tạm ứng. Chuyển kế toán kiểm tra.",
                   balance_vnd=balance, receivable_vnd=ledger["balance_vnd"],
                   difference_vnd=ledger["balance_vnd"] - balance)
    summary = dict(balance_vnd=balance, unexplained_vnd=unexplained)
    for key, category in (("issued", "issued"), ("approved", "expense"), ("returned", "returned"), ("pending", "pending")):
        summary[key + "_vnd"] = totals[category] if "vouchers" not in p.blocked else None
    p.note(opening or raw, "advance_balance", "info" if balance is not None else "unknown",
           "Dư đầu cộng ứng mới, trừ chi đã duyệt và tiền nộp lại theo phiếu.", **scope,
           opening_vnd=opening and opening["balance_vnd"], **summary)
    return p.finish("Thủ quỹ đối chiếu phiếu và kế toán trưởng kiểm kết quả trước khi ghi sổ.", **summary)


TOOLS = {
    "tender_addendum_review": (tender, "cost", "Compare a tender requirement, addendum, evidence, BOQ and bid."),
    "procurement_delivery_review": (procurement, "cost", "Reconcile usable stock, committed deliveries and landed quotes."),
    "qs_period_review": (qs, "qto", "Reconcile design quantities and certified quantities over two periods."),
    "contract_period_review": (contract, "cost", "Compare QS records, two certificates, deductions, receipts and events."),
    "site_advance_review": (advance, "cost", "Review an advance ledger, returns, confirmed invoices and pending evidence."),
}


def contracts():
    return {name: (domain, description, obj(source_id=string()))
            for name, (_, domain, description) in TOOLS.items()}


def review(name, args, ctx):
    with localcontext() as context:
        context.prec = 72
        raw = ctx.json(args["source_id"])
        return advance(raw, ctx) if name == "site_advance_review" else TOOLS[name][0](raw)
