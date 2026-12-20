"""Read-only reconciliation for site management, meeting actions and forecast changes."""

from collections import Counter, defaultdict
from decimal import Decimal

from servers.commercial_sources import day
from servers.site_design_data import text
from servers.storage import check, valid_id


_TABLES = {
    "R17": {
        "fronts": "work_day shift zone work_id work_revision unit reported crew_ref",
        "certificates": "work_day accepted_on shift record_no line_no issue unit accepted confirmed",
        "allocations": "certificate_id certificate_issue front_id work_day shift zone work_id work_revision unit quantity record confirmed",
    },
    "R19": {
        "meetings": "record issue held_on chair confirmed",
        "rfis": "code status drawing_id drawing_revision reply_revision reply_on response",
        "actions": "meeting_id meeting_issue decision_line rfi_id drawing_id drawing_revision owner due_on reviewer depends_on",
        "handoffs": "action_id from_owner to_owner assigned_on due_on record confirmed",
        "completions": "action_id meeting_id meeting_issue decision_line drawing_id drawing_revision completed_on recipient checked_by record confirmed",
    },
    "R20": {
        "comparisons": "before_id after_id payment_complete",
        "forecasts": "package wbs cost_code zone issue period cutoff unit price_basis actual remaining",
        "events": "comparison_id before_id after_id before_issue after_issue package wbs cost_code zone unit price_basis kind bucket amount record record_line approved_on confirmed",
        "payments": "comparison_id package wbs cost_code zone unit amount receipt receipt_line paid_on confirmed",
    },
}
_UNITS = {"m", "m2", "m3", "ea", "kg", "t"}
_WORK_KEYS = ("work_day", "shift", "zone", "work_id", "work_revision", "unit")
_COST_KEYS = ("package", "wbs", "cost_code", "zone", "unit")
_MAX = 10**15
_ZERO = Decimal(0)


def _amount(value, *, whole=False):
    if type(value) not in (int, float) or not 0 <= value <= _MAX:
        return None
    number = Decimal(str(value)).normalize()
    if number.as_tuple().exponent < (-6 if not whole else 0):
        return None
    return number


def _number(value):
    if value is None:
        return None
    return int(value) if value == int(value) else float(value)


def _required(values):
    return all(text(value) for value in values)


def _indexed(rows, *keys):
    result = defaultdict(list)
    for row in rows:
        values = tuple(row[key] for key in keys)
        if _required(values):
            result[values[0] if len(values) == 1 else values].append(row)
    return result


def _links(*groups):
    keys = dict.fromkeys((table, row["id"]) for table, rows in groups for row in rows if row)
    return [list(key) for key in keys]


def _finding(subject, rule, outcome, detail, links, recipient, **fields):
    return dict(subject=subject, rule=rule, outcome=outcome, detail=detail, links=links,
                recipient=recipient, **fields)


def _valid_front(row, cutoff):
    worked_on = day(row["work_day"])
    return (_required(row[k] for k in (*_WORK_KEYS, "crew_ref")) and row["unit"] in _UNITS
            and worked_on is not None and worked_on <= cutoff
            and _amount(row["reported"]) is not None)


def _allocation_certificates(tables, crew_lines, cutoff):
    fronts = {row["id"]: row for row in tables["fronts"]}
    allocations = _indexed(tables["allocations"], "certificate_id")
    references = _indexed(tables["allocations"], "front_id")
    papers = _indexed(tables["certificates"], "record_no", "line_no")
    rows, certified = [], {}
    for cert in tables["certificates"]:
        group = allocations[cert["id"]]
        accepted = _amount(cert["accepted"])
        worked_on, accepted_on = day(cert["work_day"]), day(cert["accepted_on"])
        row_keys = ("record_no", "line_no", "shift", "issue", "unit")
        issue = ""
        if (not _required(cert[k] for k in row_keys) or cert["unit"] not in _UNITS or accepted is None
                or worked_on is None or accepted_on is None or not worked_on <= accepted_on <= cutoff
                or cert["confirmed"] is not True):
            issue = "Biên bản thiếu căn cứ, chưa xác nhận, sai đơn vị hoặc số lượng."
        elif len(papers[(cert["record_no"], cert["line_no"])]) != 1:
            issue = "Cùng số và dòng biên bản xuất hiện nhiều lần."
        elif not group:
            issue = "Chưa có bảng phân bổ được xác nhận cho dòng biên bản."
        mapped = [fronts.get(line["front_id"]) if text(line["front_id"]) else None for line in group]
        amounts = [_amount(line["quantity"]) for line in group]
        for line, front, qty in zip(group, mapped, amounts):
            if (front is None or not _valid_front(front, cutoff) or qty is None or not text(line["record"])
                    or line["confirmed"] is not True or line["certificate_issue"] != cert["issue"]
                    or any(line[k] != cert[k] for k in ("unit", "work_day", "shift"))
                    or any(line[k] != front[k] for k in _WORK_KEYS)):
                issue = issue or "Dòng phân bổ chưa khớp ca, khu, mã việc, lần sửa, đơn vị hoặc chứng từ của mũi."
            elif len(crew_lines[front["crew_ref"]]) != 1 or len(references[front["id"]]) != 1:
                issue = issue or "Mũi được kê nhiều lần. Cần xác định phần việc riêng trước khi cộng."
            elif qty > _amount(front["reported"]):
                issue = issue or "Phân bổ vượt sản lượng tổ báo trên một mũi."
        comparable = (bool(group) and None not in amounts and text(cert["unit"]) and cert["unit"] in _UNITS
                      and all(row["unit"] == cert["unit"] for row in group)
                      and all(front is not None for front in mapped)
                      and len({front["id"] for front in mapped}) == len(mapped))
        allocated = sum(amounts, _ZERO) if comparable else None
        variance = allocated - accepted if allocated is not None and accepted is not None else None
        if variance:
            issue = issue or f"Tổng phân bổ lệch biên bản {variance:+f} {cert['unit']}."
        if not issue:
            certified.update({front["id"]: qty for front, qty in zip(mapped, amounts)})
        rows.append(_finding(cert["id"], "shift_allocation", "unknown" if issue else "pass",
                             issue or "Tổng phân bổ khớp biên bản và có căn cứ cho từng mũi.",
                             _links(("certificates", [cert]), ("allocations", group), ("fronts", mapped)),
                             "Kỹ sư thi công và QA/QC" if issue else "Kỹ sư thi công, QA/QC và kế hoạch",
                             record=cert["record_no"], record_line=cert["line_no"], issue=cert["issue"],
                             work_day=cert["work_day"], accepted_on=cert["accepted_on"],
                             unit=cert["unit"], certificate_quantity=_number(accepted),
                             allocated_quantity=_number(allocated), difference=_number(variance),
                             verified_quantity=_number(allocated) if not issue else None))
    cert_ids = {row["id"] for row in tables["certificates"]}
    for line in tables["allocations"]:
        if not text(line["certificate_id"]) or line["certificate_id"] not in cert_ids:
            rows.append(_finding(line["id"], "allocation_orphan", "unknown", "Dòng phân bổ thiếu biên bản tương ứng.",
                                 _links(("allocations", [line])), "QA/QC"))
    return rows, certified, references


def _r17(tables, cutoff):
    crew_lines = _indexed(tables["fronts"], "crew_ref")
    rows, certified, references = _allocation_certificates(tables, crew_lines, cutoff)
    totals = defaultdict(lambda: dict(reported=_ZERO, accepted=_ZERO, waiting=_ZERO, held=_ZERO))
    fronts = []
    for front in tables["fronts"]:
        key, unit = front["id"], front["unit"]
        reported = _amount(front["reported"])
        accepted = certified.get(key)
        waiting = reported - accepted if accepted is not None else None
        linked = references[key]
        if _valid_front(front, cutoff) and len(crew_lines[front["crew_ref"]]) == 1:
            values = totals[unit]
            values["reported"] += reported
            if accepted is None:
                values["held"] += reported
            else:
                values["accepted"] += accepted
                values["waiting"] += waiting
        if not linked:
            rows.append(_finding(key, "front_unallocated", "unknown", "Mũi chưa có dòng phân bổ đủ căn cứ.",
                                 _links(("fronts", [front])), "Kỹ sư thi công và QA/QC"))
        fronts.append(dict(id=key, zone=front["zone"], work_day=front["work_day"], shift=front["shift"],
                           unit=unit, work_id=front["work_id"],
                           work_revision=front["work_revision"], reported=_number(reported), accepted=_number(accepted),
                           waiting=_number(waiting), status="checked" if accepted is not None else "hold",
                           links=_links(("fronts", [front]), ("allocations", linked))))
    units = {unit: {k: _number(amount) for k, amount in values.items()} for unit, values in totals.items()}
    square = units.get("m2", {})
    return dict(rows=rows, summary=dict(accepted_m2=square.get("accepted"), waiting_m2=square.get("waiting"),
                                        held_m2=square.get("held"),
                                        held_certificates=sum(row["rule"] == "shift_allocation" and row["outcome"] != "pass"
                                                              for row in rows)),
                data=dict(fronts=fronts, by_unit=units))


def _handoff(actions, original, cutoff, held_on, records):
    history = []
    current, due = original["owner"], day(original["due_on"])
    if any(day(event["assigned_on"]) is None for event in actions):
        return current, due, history, "Thiếu ngày giao nhận hợp lệ."
    dates = Counter(event["assigned_on"] for event in actions)
    for event in sorted(actions, key=lambda row: row["assigned_on"]):
        effective = day(event["assigned_on"])
        new_due = day(event["due_on"])
        if (dates[event["assigned_on"]] != 1 or held_on is None or not held_on <= effective <= cutoff
                or event["from_owner"] != current or not _required([event["to_owner"], event["record"]])
                or len(records[event["record"]]) != 1
                or event["confirmed"] is not True or (event["due_on"] is not None and new_due is None)):
            return current, due, history, "Phiếu chuyển thiếu xác nhận hoặc không nối đúng người, ngày và hạn."
        due = new_due or due
        history.append(dict(id=event["id"], previous=current, recipient=event["to_owner"],
                            assigned_on=event["assigned_on"], due_on=due.isoformat() if due else None,
                            record=event["record"]))
        current = event["to_owner"]
    return current, due, history, ""


def _rfi_issue(rfi, action, cutoff):
    if not rfi or not text(rfi["code"]) or rfi["status"] not in ("open", "answered"):
        return "Thiếu RFI hoặc trạng thái chưa xác minh."
    if action["drawing_id"] is None and action["drawing_revision"] is None:
        return ""
    if (not _required([action["drawing_id"], action["drawing_revision"]])
            or action["drawing_id"] != rfi["drawing_id"] or action["drawing_revision"] != rfi["drawing_revision"]):
        return "Việc phụ thuộc bản vẽ cần kiểm lại đúng lần sửa hiện tại."
    if (rfi["status"] != "answered" or rfi["reply_revision"] != action["drawing_revision"]
            or not text(rfi["response"]) or not day(rfi["reply_on"]) or day(rfi["reply_on"]) > cutoff):
        return "Thiếu phản hồi RFI có ngày và căn cứ cho đúng lần sửa bản vẽ."
    return ""


def _complete(proof, action, owner, held_on, cutoff, earliest):
    return (held_on is not None and day(proof["completed_on"]) is not None
            and max(held_on, earliest) <= day(proof["completed_on"]) <= cutoff
            and all(proof[k] == action[k] for k in ("meeting_id", "meeting_issue", "decision_line",
                                                   "drawing_id", "drawing_revision"))
            and text(owner) and proof["recipient"] == owner and proof["checked_by"] == action["reviewer"]
            and text(proof["record"]) and proof["confirmed"] is True)


def _r19(tables, cutoff):
    meetings = {row["id"]: row for row in tables["meetings"]}
    rfis = {row["id"]: row for row in tables["rfis"]}
    handoffs = _indexed(tables["handoffs"], "action_id")
    completions = _indexed(tables["completions"], "action_id")
    handoff_records = _indexed(tables["handoffs"], "record")
    completion_records = _indexed(tables["completions"], "record")
    decisions = _indexed(tables["actions"], "meeting_id", "meeting_issue", "decision_line")
    agenda = {row["id"]: row for row in tables["actions"]}
    rows, possible = {}, {}
    for action in tables["actions"]:
        key = action["id"]
        meeting = meetings.get(action["meeting_id"], {}) if text(action["meeting_id"]) else {}
        rfi = rfis.get(action["rfi_id"], {}) if text(action["rfi_id"]) else {}
        held_on = day(meeting.get("held_on"))
        transfers, proofs = handoffs[key], completions[key]
        owner, due, history, issue = _handoff(transfers, action, cutoff, held_on, handoff_records)
        bind = tuple(action[k] for k in ("meeting_id", "meeting_issue", "decision_line"))
        deps = action["depends_on"]
        if (not _required(bind) or len(decisions[bind]) != 1 or held_on is None or held_on > cutoff
                or meeting["issue"] != action["meeting_issue"] or not _required([meeting["record"], meeting["chair"]])
                or meeting["confirmed"] is not True):
            issue = "Thiếu hoặc trùng dòng quyết định đúng biên bản họp và lần sửa."
        elif (not text(action["reviewer"]) or (action["owner"] is not None and not text(action["owner"]))
              or (action["due_on"] is not None and not day(action["due_on"]))
              or not isinstance(deps, list) or len(deps) > 128 or not _required(deps)
              or len(set(deps)) != len(deps) or key in deps or not set(deps) <= agenda.keys()):
            issue = issue or "Thiếu hoặc sai thông tin người, hạn hoặc việc phụ thuộc."
        else:
            issue = issue or _rfi_issue(rfi, action, cutoff)
        earliest = day(history[-1]["assigned_on"]) if history else held_on
        if not issue and proofs:
            if action["drawing_id"] is not None:
                earliest = max(earliest, day(rfi["reply_on"]))
            if (len(proofs) != 1 or not _complete(proofs[0], action, owner, held_on, cutoff, earliest)
                    or len(completion_records[proofs[0]["record"]]) != 1):
                issue = "Bằng chứng hoàn thành chưa khớp người nhận, dòng họp, bản vẽ hoặc ngày."
            else:
                possible[key] = set(deps)
        overdue = due is not None and due < cutoff
        state = "hold" if issue else "unassigned" if not owner else "overdue" if overdue else "open"
        chair = meeting.get("chair")
        dependencies = [agenda[dep] for dep in deps if text(dep) and dep in agenda] if isinstance(deps, list) else []
        rows[key] = _finding(key, "meeting_action", "unknown" if issue else "info",
                             issue or {"unassigned": "Chủ trì họp cần phân người nhận.",
                                       "overdue": "Việc còn mở và đã quá hạn.",
                                       "open": "Việc còn mở, tiếp tục theo dõi chứng cứ."}[state],
                             _links(("actions", [action, *dependencies]), ("meetings", [meeting]), ("rfis", [rfi]),
                                    ("handoffs", transfers), ("completions", proofs)),
                             owner if text(owner) else chair if text(chair) else "Chủ trì họp",
                             state=state, owner=owner, due_on=due.isoformat() if due else None,
                             review_record=action["decision_line"], rfi=rfi.get("code"),
                             rfi_status=rfi.get("status"), drawing_revision=action["drawing_revision"],
                             recipient_history=history, overdue=overdue, unassigned=not owner)
    completed = set()
    while possible:
        eligible = {key for key, dependencies in possible.items() if dependencies <= completed}
        if not eligible:
            break
        for key in eligible:
            rows[key].update(state="completed", outcome="pass", overdue=False,
                             detail="Đã đối chiếu bằng chứng hoàn thành và các việc phụ thuộc.")
            del possible[key]
        completed.update(eligible)
    for key in possible:
        rows[key].update(state="hold", outcome="unknown", detail="Việc phụ thuộc chưa hoàn thành hoặc quan hệ bị vòng.")
    for table in ("handoffs", "completions"):
        for record in tables[table]:
            if not text(record["action_id"]) or record["action_id"] not in agenda:
                orphan = _finding(record["id"], "orphan_" + table, "unknown", "Thiếu mã việc tương ứng với chứng từ.",
                                  _links((table, [record])), "Trưởng điều phối dự án")
                rows[(table, record["id"])] = orphan
    actions = [rows[row["id"]] for row in tables["actions"]]
    return dict(rows=list(rows.values()), summary=dict(open=len(actions)-len(completed), completed=len(completed),
                        overdue=sum(row["overdue"] for row in actions),
                        unassigned=sum(row["unassigned"] for row in actions)),
                data=dict(open_actions=[row["subject"] for row in actions if row["state"] != "completed"],
                          closed_rfi=False))


def _same_cost(before, after, cutoff):
    old, new = day(before["cutoff"]), day(after["cutoff"])
    return (_required(before[k] for k in (*_COST_KEYS, "price_basis", "period", "issue"))
            and _required(after[k] for k in ("period", "issue"))
            and before["unit"] == "VND" and before["period"] != after["period"]
            and all(before[k] == after[k] for k in (*_COST_KEYS, "price_basis"))
            and old is not None and new is not None and old < new <= cutoff)


def _event_amount(event, before, after, duplicates):
    number = _amount(event["amount"], whole=True)
    stamp = day(event["approved_on"])
    ref = (event["record"], event["record_line"])
    if (number is None or number == 0 or not _required(ref) or len(duplicates[ref]) != 1
            or event["before_id"] != before["id"] or event["after_id"] != after["id"]
            or event["before_issue"] != before["issue"] or event["after_issue"] != after["issue"]
            or any(event[k] != before[k] for k in (*_COST_KEYS, "price_basis"))
            or stamp is None or not day(before["cutoff"]) < stamp <= day(after["cutoff"])
            or event["confirmed"] is not True):
        return None
    kind, bucket = event["kind"], event["bucket"]
    if kind == "remaining_to_actual" and bucket is None:
        return number, -number, number
    if kind == "actual_to_remaining" and bucket is None:
        return -number, number, -number
    if kind in ("increase", "decrease") and bucket in ("actual", "remaining"):
        signed = number if kind == "increase" else -number
        return (signed, _ZERO, _ZERO) if bucket == "actual" else (_ZERO, signed, _ZERO)
    return None


def _payments(records, duplicates, before, after, complete):
    totals = [_ZERO, _ZERO]
    invalid = []
    for row in records:
        ref = (row["receipt"], row["receipt_line"])
        value, stamp = _amount(row["amount"], whole=True), day(row["paid_on"])
        if (value is None or stamp is None or not _required(ref) or len(duplicates[ref]) != 1
                or stamp > day(after["cutoff"]) or row["confirmed"] is not True
                or any(row[k] != before[k] for k in _COST_KEYS)):
            invalid.append(row["id"])
            continue
        totals[int(stamp > day(before["cutoff"]))] += value
    return dict(paid_before_vnd=_number(totals[0]) if complete and not invalid else None,
                paid_between_vnd=_number(totals[1]) if complete and not invalid else None,
                paid_after_vnd=_number(sum(totals, _ZERO)) if complete and not invalid else None,
                known_paid_vnd=_number(sum(totals, _ZERO)) if records else None,
                payment_state="hold" if invalid or not complete else "checked", invalid_payments=invalid)


def _r20(tables, cutoff):
    snapshots = {row["id"]: row for row in tables["forecasts"]}
    periods = _indexed(tables["forecasts"], *_COST_KEYS, "period")
    changes = _indexed(tables["events"], "comparison_id")
    banking = _indexed(tables["payments"], "comparison_id")
    event_keys = _indexed(tables["events"], "record", "record_line")
    receipt_keys = _indexed(tables["payments"], "receipt", "receipt_line")
    pairs = _indexed(tables["comparisons"], "before_id", "after_id")
    used = _indexed(tables["comparisons"], "after_id")
    rows, confirmed_net = [], _ZERO
    for pair in tables["comparisons"]:
        key = pair["id"]
        first, last = pair["before_id"], pair["after_id"]
        before = snapshots.get(first) if text(first) else None
        after = snapshots.get(last) if text(last) else None
        events, payments = changes[key], banking[key]
        links = _links(("comparisons", [pair]), ("forecasts", [before, after]), ("events", events), ("payments", payments))
        if (not before or not after or not _same_cost(before, after, cutoff)
                or any(len(periods[tuple(item[k] for k in (*_COST_KEYS, "period"))]) != 1 for item in (before, after))
                or type(pair["payment_complete"]) is not bool
                or len(pairs[first, last]) != 1 or len(used[last]) != 1):
            rows.append(_finding(key, "forecast_bridge", "unknown",
                                 "Thiếu hoặc trùng hai kỳ cùng gói, mã chi phí, phạm vi, đồng tiền và cơ sở giá.",
                                 links, "QS và kế toán trưởng", net_change_vnd=None))
            continue
        old_actual, old_remaining, new_actual, new_remaining = (
            _amount(row[field], whole=True) for row in (before, after) for field in ("actual", "remaining"))
        if None in (old_actual, old_remaining, new_actual, new_remaining):
            rows.append(_finding(key, "forecast_bridge", "unknown", "Thiếu số tiền VND nguyên hoặc có số âm.",
                                 links, "QS và kế toán trưởng", net_change_vnd=None))
            continue
        actual_delta, remaining_delta = new_actual-old_actual, new_remaining-old_remaining
        approved, invalid = [_ZERO, _ZERO, _ZERO], []
        for event in events:
            amount = _event_amount(event, before, after, event_keys)
            if amount is None:
                invalid.append(event["id"])
            else:
                approved = [a+b for a, b in zip(approved, amount)]
        unexplained_actual, unexplained_remaining = actual_delta-approved[0], remaining_delta-approved[1]
        gap = bool(invalid or unexplained_actual or unexplained_remaining)
        money = _payments(payments, receipt_keys, before, after, pair["payment_complete"] is True)
        net = actual_delta + remaining_delta
        outcome = "unknown" if gap or money["invalid_payments"] else "pass"
        if outcome == "pass":
            confirmed_net += net
        detail = ("Chênh lệch chưa ghép đủ chứng từ hoặc có dòng chứng từ trùng, sai lần sửa."
                  if gap else "Đã giải trình chênh lệch dự báo và tách riêng chứng từ đã chi.")
        if money["invalid_payments"]:
            detail += " Giữ chứng từ thanh toán bị lỗi cho kế toán kiểm."
        rows.append(_finding(key, "forecast_bridge", outcome, detail, links, "QS, kế toán trưởng và PM",
                             package=before["package"], wbs=before["wbs"], cost_code=before["cost_code"],
                             zone=before["zone"], unit="VND", before_period=before["period"], after_period=after["period"],
                             before_revision=before["issue"], after_revision=after["issue"],
                             before_forecast_vnd=_number(old_actual+old_remaining),
                             after_forecast_vnd=_number(new_actual+new_remaining), actual_change_vnd=_number(actual_delta),
                             remaining_change_vnd=_number(remaining_delta), net_change_vnd=_number(net),
                             forecast_state="hold" if gap else "explained",
                             reclassified_vnd=_number(approved[2]), unexplained_actual_vnd=_number(unexplained_actual),
                             unexplained_remaining_vnd=_number(unexplained_remaining),
                             unexplained_vnd=_number(unexplained_actual+unexplained_remaining),
                             invalid_events=invalid, **money))
    comparison_ids = {row["id"] for row in tables["comparisons"]}
    for table in ("events", "payments"):
        for record in tables[table]:
            if not text(record["comparison_id"]) or record["comparison_id"] not in comparison_ids:
                rows.append(_finding(record["id"], "orphan_" + table, "unknown", "Chứng từ chưa nối với hai kỳ chốt.",
                                     _links((table, [record])), "QS và kế toán trưởng"))
    count = sum(row["outcome"] == "pass" for row in rows)
    total = _number(confirmed_net)
    return dict(rows=rows, summary=dict(explained_changes=count, unexplained_changes=len(rows)-count,
                                      net_change_vnd=total if count == len(rows) else None,
                                      verified_net_change_vnd=total),
                data=dict(reviewed_as_of=cutoff.isoformat(), posting_performed=False))


def review(code, header, tables):
    check(code in _TABLES and isinstance(header, dict) and isinstance(tables, dict), "PERIOD_MANAGEMENT_INPUT")
    cutoff = day(header.get("as_of"))
    check(cutoff is not None and tables.keys() == _TABLES[code].keys(), "PERIOD_MANAGEMENT_TABLES")
    for name, fields in _TABLES[code].items():
        rows = tables[name]
        check(isinstance(rows, list) and len(rows) <= 512, "PERIOD_MANAGEMENT_TABLE_LIMIT")
        ids = set()
        for row in rows:
            check(isinstance(row, dict) and {"id", *fields.split()} <= row.keys(), "PERIOD_MANAGEMENT_FIELDS")
            valid_id(row["id"])
            check(row["id"] not in ids, "PERIOD_MANAGEMENT_DUPLICATE_ID")
            ids.add(row["id"])
    result = {"R17": _r17, "R19": _r19, "R20": _r20}[code](tables, cutoff)
    check(result["rows"], "PERIOD_MANAGEMENT_NO_ROWS")
    return result
