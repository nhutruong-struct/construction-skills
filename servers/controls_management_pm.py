"""One scoped cost forecast, with separate receipted cash and unapproved scenarios."""
from servers import commercial_review
from servers.commercial_sources import day, label, select, vnd
from servers.controls_management_rfi import rfi
from servers.storage import check, valid_id


SCOPE = ("package", "wbs", "cost_code", "period")
LINKS = {"contract_change": ("contract_id", "contract_period_review"),
         "advance_expense": ("advance_id", "site_advance_review")}


def _linked_cost(p, ctx, row):
    kind = row["kind"]
    field, name = LINKS[kind]
    source_id = p.raw.get(field)
    try:
        valid_id(source_id)
        source = ctx.json(source_id)
        if (not isinstance(source, dict) or source.get("ref") != row.get("source_ref")
                or any(source.get(k) != p.raw[k] for k in ("as_of", "period", "project"))
                or kind == "advance_expense" and source.get("cost_code") != p.raw["cost_code"]
                or kind == "contract_change" and source.get("contract") != row.get("contract")):
            raise ValueError("FORECAST_SOURCE_SCOPE")
        result = commercial_review.review(name, {"source_id": source_id}, ctx)
    except ValueError as exc:
        if str(exc).startswith("AMBIGUOUS_DECIMAL_SEPARATOR"):
            raise
        p.note(row, "actuals", "unknown", "Kiểm mã bản trích, dự án, kỳ, phạm vi và ngày chốt.")
        return None
    summary = result["summary"]
    p.data[kind] = dict(source_id=source_id, source_ref=source["ref"], summary=summary)
    if kind == "contract_change":
        p.note(row, "cash", "info", "Thực nhận theo chứng từ, tách khỏi giá trị công việc đã xác nhận.",
               source_id=source_id, received_vnd=summary["received_vnd"], proposal_vnd=summary["proposal_vnd"])
        return summary["change_vnd"] if summary["proposal_vnd"] is not None else None
    return summary["approved_vnd"]


def _cost_rows(p, table, scope, sources, **checks):
    for row in p.series(table, scope, key=("cost_id",), **checks):
        # A later revision of the same source line is not a new cost allocation.
        line = (row["project"], row["ref"], row["locator"])
        original = sources.setdefault(line, row["cost_id"])
        if original != row["cost_id"]:
            p.note(row, table, "fail", "Một dòng chứng từ mang nhiều mã chi phí. Kiểm lại phân bổ và lần sửa.",
                   cost_id=row["cost_id"], original_cost_id=original)
            continue
        yield row


def _actuals(p, ctx, scope, sources):
    actuals, used_sources = {}, set()
    for row in _cost_rows(p, "actuals", scope, sources, labels=("kind",), flags=("confirmed",)):
        kind = row["kind"]
        if kind != "booked" and kind in used_sources:
            p.note(row, "actuals", "fail", "Trùng chứng từ hoặc lấy lại cả bảng nguồn vào dòng khác.")
            continue
        used_sources.add(kind)
        if not row["confirmed"] or kind not in ("booked", *LINKS):
            p.note(row, "actuals", "unknown", "Kế toán cần kiểm loại chi phí và xác nhận không trùng khoản khác.")
            continue
        amount = row.get("amount_vnd") if kind == "booked" else _linked_cost(p, ctx, row)
        if not vnd(amount) or kind != "booked" and "amount_vnd" in row:
            p.note(row, "actuals", "unknown", "Thiếu giá trị hợp lệ hoặc vừa nhập số vừa dẫn sổ nguồn.")
            continue
        actuals[row["cost_id"]] = amount
        p.note(row, "actual_cost", "info", "Chi phí thực tế đã đối chiếu theo dòng ghi nhận.",
               cost_id=row["cost_id"], kind=kind, amount_vnd=amount)
    return actuals


def _costs(p, ctx, scope):
    sources = {}
    actuals = _actuals(p, ctx, scope, sources)
    remaining, pending = {}, {}
    for table in ("remaining", "commitments", "changes"):
        for row in _cost_rows(p, table, scope, sources, money=("amount_vnd",)):
            key, amount = row["cost_id"], row["amount_vnd"]
            included = key in actuals or key in remaining
            if table == "remaining":
                if included:
                    p.note(row, table, "fail", "Ước tính còn lại trùng mã đã hạch toán.", cost_id=key)
                    continue
            elif table == "commitments":
                if (row.get("confirmed") is not True or row.get("included") is not included
                        or included and amount != actuals.get(key, remaining.get(key))):
                    p.note(row, table, "fail", "Cần xác nhận cam kết và vị trí đã tính trong số cơ sở.", cost_id=key)
                    continue
            else:
                if row.get("approved") is not False:
                    p.note(row, table, "unknown", "Kiểm trạng thái phát sinh trước khi lập kịch bản.", cost_id=key)
                    continue
                if not included:
                    pending[key] = amount
            if included:
                p.note(row, "covered", "warning" if table == "changes" else "info",
                       "Mã chi phí đã nằm trong cơ sở. Không cộng lần nữa.", cost_id=key, amount_vnd=amount)
                continue
            if table != "changes":
                remaining[key] = amount
            p.note(row, "scenario" if table == "changes" else "remaining_cost",
                   "warning" if table == "changes" else "info",
                   "Phát sinh chờ ngoài cơ sở." if table == "changes" else "Tính vào phần còn lại một lần.",
                   cost_id=key, amount_vnd=amount)
    p.data.update(actuals=actuals, remaining=remaining, pending=pending)
    return (None if "actuals" in p.blocked else sum(actuals.values()),
            None if p.blocked.intersection(("remaining", "commitments")) else sum(remaining.values()),
            None if "changes" in p.blocked else sum(pending.values()))


def _decisions(p, ctx, scope):
    decisions = []
    milestones = set()
    for row in p.series("milestones", scope, key=("milestone",), dates=("planned", "forecast")):
        lag = (day(row["forecast"]) - day(row["planned"])).days
        milestones.add(row["milestone"])
        p.note(row, "milestone", "warning" if lag > 0 else "info",
               "Độ lệch ngày lịch theo hai mốc đã cấp.", milestone=row["milestone"], days=lag)
    for row in p.series("decisions", scope, labels=("task", "milestone", "owner"), dates=("due",)):
        if row["milestone"] not in milestones:
            p.note(row, "decision_link", "unknown", "Chưa tìm thấy mốc trong bảng tiến độ.")
        decisions.append(select(row, "ref", "task", "milestone", "owner", "due"))
    source_id = p.raw.get("rfi_id")
    if source_id is not None:
        try:
            valid_id(source_id)
            register = type(p)(ctx.json(source_id))
            check(all(register.raw.get(k) == p.raw[k] for k in ("project", "as_of")), "RFI_DATE")
            doc = rfi(register, ctx)
            check(not register.blocked.difference({"due_basis", "missing_transfer"}), "RFI_REGISTER")
        except ValueError:
            p.note(None, "rfi_link", "unknown", "Kiểm dự án, ngày chốt và các lần phát hành trong sổ RFI.")
        else:
            for item in doc["data"]["open_items"]:
                if item["milestone"] in milestones:
                    decisions.append(dict(**select(item, "ref", "milestone", "owner", "due", "issue_id", "issue_revision"),
                                          task=item["change"], **{k: item[k] for k in (
                                              "indicator", "basis_ref", "value", "baseline", "difference", "unit") if k in item}))
                else:
                    p.note(item, "rfi_milestone", "unknown", "Chưa ghép được mốc RFI với tiến độ gói.",
                           milestone=item["milestone"], issue_id=item["issue_id"])
    decisions.sort(key=lambda item: (item["due"] or "9999-12-31", item["ref"]))
    p.data["decisions"] = decisions
    for item in decisions:
        fields = {k: v for k, v in item.items() if k != "ref"}
        p.note({"ref": item["ref"]}, "decision_needed", "warning", "Chờ người có thẩm quyền xem xét.", **fields)
    return len(decisions)


def forecast(p, ctx):
    check(all(label(p.raw.get(key)) for key in SCOPE), "FORECAST_SCOPE")
    scope = dict(**select(p.raw, *SCOPE), cutoff=p.cutoff.date().isoformat())
    cost_scope = dict(**scope, currency="VND", tax_basis="before_tax")
    source = p.source("budget", cost_scope, money=("amount_vnd",), flags=("approved",))
    budget = source and source["amount_vnd"]
    if source and not source["approved"]:
        budget = None
        p.note(source, "budget", "unknown", "Chờ ngân sách được xác nhận cho gói này.")
    actual, remaining, pending = _costs(p, ctx, cost_scope)
    count = _decisions(p, ctx, scope)
    base = actual + remaining if actual is not None and remaining is not None else None
    scenario = base + pending if base is not None and pending is not None else None
    variance = base - budget if budget is not None and base is not None else None
    summary = dict(budget_vnd=budget, actual_vnd=actual, remaining_vnd=remaining, forecast_vnd=base,
                   variance_vnd=variance, pending_vnd=pending, scenario_vnd=scenario, decisions=count)
    p.note(p.raw, "forecast", "unknown" if variance is None else "warning" if variance > 0 else "info",
           "So dự báo cơ sở với ngân sách, tách kịch bản gồm khoản chờ.", **cost_scope, **summary)
    return p.finish("QS, kế toán và kế hoạch xác minh trước khi trình giám đốc dự án.", **summary)
