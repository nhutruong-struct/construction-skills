"""Read-only BOQ addendum history and conserved quantities across model changes."""

from collections import Counter, defaultdict
from decimal import Decimal

from servers.commercial_sources import day
from servers.site_design_data import text
from servers.storage import check, valid_id


_TABLES = {
    "R12": {
        "boq": "boq_code package area item_code spec unit revision issued_on quantity unit_price_vnd record",
        "addenda": "boq_code package area item_code spec unit revision replaces issued_on quantity unit_price_vnd record confirmed",
        "decisions": "boq_code package area replaced_revision candidates selected_revision decided_on decided_by record confirmed",
        "offers": "boq_code package area item_code spec unit revision quantity unit_price_vnd supplier record submitted_on",
    },
    "R14": {
        "before": "guid model_id model_revision package wbs cost_code boq_code area unit measure quantity record",
        "after": "guid model_id model_revision package wbs cost_code boq_code area unit measure quantity record",
        "groups": "group_code kind model_id package wbs cost_code boq_code area unit measure before_revision after_revision before_ids after_ids prior_cutoff prior_complete unit_rate_vnd rate_record",
        "mappings": "group_id model_id package wbs cost_code boq_code area unit measure before_revision after_revision before_ids after_ids accepted_by record confirmed",
        "certificates": "group_id package wbs cost_code boq_code area unit before_revision record line_no quantity certified_on confirmed",
    },
}
_TENDER = ("boq_code", "package", "area", "item_code", "spec", "unit")
_QTO = ("package", "wbs", "cost_code", "boq_code", "area", "unit")
_ZERO = Decimal(0)
_UNITS = {"m", "m2", "m3", "ea", "kg", "t"}
_QTO_UNITS = {"m", "m2", "m3"}


def _text(values):
    return all(text(v) for v in values)


def _amount(value, *, whole=False):
    if type(value) not in (float, int) or not 0 <= value <= 10**12:
        return None
    number = Decimal(str(value)).normalize()
    return number if number.as_tuple().exponent >= (0 if whole else -6) else None


def _out(value):
    return None if value is None else int(value) if value == int(value) else float(value)


def _vnd(value):
    return (_out(value) if value is not None and abs(value) <= 10**15 and value == int(value)
            else None)


def _one(rows):
    return rows[0] if len(rows) == 1 else None


def _index(rows, *keys):
    result = defaultdict(list)
    for row in rows:
        values = tuple(row[k] for k in keys)
        if _text(values):
            result[values[0] if len(values) == 1 else values].append(row)
    return result


def _ids(rows):
    return {row["id"]: row for row in rows}


def _sequence(values):
    return isinstance(values, list) and len(values) <= 64 and _text(values) and len(values) == len(set(values))


def _links(*inputs):
    linked = dict.fromkeys((table, row["id"]) for table, rows in inputs for row in rows if row)
    check(len(linked) <= 500, "QUANTITY_REVISION_SPLIT")
    return [list(key) for key in linked]


def _row(subject, rule, outcome, detail, recipient, links, **columns):
    return dict(subject=subject, rule=rule, outcome=outcome, detail=detail[:512],
                recipient=recipient, links=links, **columns)


def _same(first, second, keys):
    return bool(first and second) and all(text(first[k]) and first[k] == second[k] for k in keys)


def _commercial_line(row, cutoff):
    if not row or not _text(row[k] for k in (*_TENDER, "revision", "record")) or row["unit"] not in _UNITS:
        return False
    qty, rate = _amount(row["quantity"]), _amount(row["unit_price_vnd"], whole=True)
    issued = day(row["issued_on"])
    return (qty is not None and rate is not None and _vnd(qty*rate) is not None
            and issued is not None and issued <= cutoff)


def _choose(node, branches, decisions, base, cutoff):
    current = [d for d in decisions if d["replaced_revision"] == node["revision"]]
    if len(branches) == 1 and not current:
        return branches[0], None
    proof = _one(current)
    ids = {d["revision"] for d in branches}
    if (not proof or not _same(proof, base, ("boq_code", "package", "area")) or proof["confirmed"] is not True
            or not _text([proof["decided_by"], proof["record"]]) or not _sequence(proof["candidates"])
            or set(proof["candidates"]) != ids or not text(proof["selected_revision"])
            or proof["selected_revision"] not in ids or not day(proof["decided_on"])
            or not max(day(d["issued_on"]) for d in branches) <= day(proof["decided_on"]) <= cutoff):
        return None, None
    return next(d for d in branches if d["revision"] == proof["selected_revision"]), proof


def _chain(base, addenda, decisions, cutoff):
    if not _commercial_line(base, cutoff):
        return [], [], "Dòng BOQ gốc thiếu căn cứ, phiên bản, đơn vị hoặc lượng và giá hợp lệ."
    unique = {base["revision"]: base}
    successors = defaultdict(list)
    for item in addenda:
        if (not _commercial_line(item, cutoff) or not _same(item, base, _TENDER)
                or item["confirmed"] is not True or not text(item["replaces"])
                or item["revision"] in unique):
            return [base], [], "Phụ lục trùng lần sửa, khác quy cách/phạm vi/đơn vị hoặc chưa được xác nhận."
        unique[item["revision"]] = item
        successors[item["replaces"]].append(item)
    for item in addenda:
        prior = unique.get(item["replaces"])
        if prior is None or prior is item or day(prior["issued_on"]) > day(item["issued_on"]):
            return [base], [], "Thiếu bản bị thay, sai thứ tự ngày phát hành hoặc quan hệ tự trỏ."
    reached = {base["revision"]}
    fronts = [base["revision"]]
    while fronts:
        parent = fronts.pop()
        for child in successors[parent]:
            key = child["revision"]
            if key in reached:
                return [base], [], "Chuỗi thay thế bị vòng."
            reached.add(key)
            fronts.append(key)
    if len(reached) != len(unique):
        return [base], [], "Phụ lục có vòng hoặc không nối được về BOQ gốc."
    used = []
    chain = [base]
    node = base
    while successors[node["revision"]]:
        chosen, proof = _choose(node, successors[node["revision"]], decisions, base, cutoff)
        if chosen is None:
            return chain, used, "Nhiều phụ lục cùng thay một bản. Cần quyết định có xác nhận cho đúng các bản cạnh tranh."
        if proof:
            used.append(proof)
        chain.append(chosen)
        node = chosen
    if len(used) != len(decisions):
        return chain, used, "Có quyết định không khớp lịch sử thay thế đã chọn."
    return chain, used, ""


def _lineage(chain):
    output = []
    previous = None
    for node in chain:
        quantity = _amount(node["quantity"])
        rate = _amount(node["unit_price_vnd"], whole=True)
        total = quantity*rate
        output.append(dict(revision=node["revision"], replaces=previous["revision"] if previous else None,
                           quantity=_out(quantity), unit_price_vnd=_out(rate), amount_vnd=_vnd(total),
                           delta_quantity=_out(quantity-_amount(previous["quantity"])) if previous else None,
                           delta_vnd=_vnd(total-_amount(previous["quantity"])*_amount(previous["unit_price_vnd"], whole=True))
                           if previous else None, issued_on=node["issued_on"], record=node["record"]))
        previous = node
    return output


def _offers(rows, base, current, cutoff):
    offers = []
    bad = False
    seen = set()
    for item in rows:
        key = (item["revision"], item["supplier"])
        valid = (_same(item, base, _TENDER) and _text([item["revision"], item["supplier"], item["record"]])
                 and day(item["submitted_on"]) and day(item["submitted_on"]) <= cutoff
                 and _amount(item["quantity"]) is not None
                 and _amount(item["unit_price_vnd"], whole=True) is not None
                 and key not in seen)
        if valid:
            seen.add(key)
        matched = bool(valid and current and item["revision"] == current["revision"]
                       and _amount(item["quantity"]) == _amount(current["quantity"])
                       and day(current["issued_on"]) <= day(item["submitted_on"]))
        if not valid or (current and item["revision"] == current["revision"] and not matched):
            bad = True
        offers.append(dict(id=item["id"], revision=item["revision"], supplier=item["supplier"], record=item["record"],
                           state="matched" if matched else "historical" if valid and
                           (not current or current["revision"] != item["revision"]) else "hold"))
    return offers, bad


def _r12(tables, cutoff):
    bases = _index(tables["boq"], "boq_code")
    addenda = _index(tables["addenda"], "boq_code")
    decisions = _index(tables["decisions"], "boq_code")
    offered = _index(tables["offers"], "boq_code")
    rows, supply, history = [], [], {}
    for code in sorted(bases.keys() | addenda.keys() | decisions.keys() | offered.keys()):
        base = _one(bases[code])
        trail, choices, note = _chain(base, addenda[code], decisions[code], cutoff)
        sequence = _lineage(trail)
        current = trail[-1] if trail and not note else None
        offer_notes, bad = _offers(offered[code], base, current, cutoff)
        valid = current is not None and not bad
        first, last = (sequence[0], sequence[-1]) if sequence else ({}, {})
        if current is not None:
            quantity, rate = _amount(current["quantity"]), _amount(current["unit_price_vnd"], whole=True)
        else:
            quantity = rate = None
        record = dict(revision=current["revision"] if current else None, quantity=_out(quantity),
                      unit_price_vnd=_out(rate), record=current["record"] if current else None)
        if valid:
            supply.append(dict({k: current[k] for k in _TENDER}, **record))
        detail = note or ("Biểu dự thầu chưa khớp phiên bản, khối lượng hoặc mã chứng từ."
                          if bad else "Đã nối chuỗi phát hành và đối chiếu khối lượng từng lần.")
        rows.append(_row(code, "tender_revision_chain", "pass" if valid else "unknown", detail,
                         "Trưởng phòng đấu thầu và người lập dự toán",
                         _links(("boq", bases[code]), ("addenda", addenda[code]), ("decisions", decisions[code]),
                                ("offers", offered[code])), **record, unit=base["unit"] if base else None,
                         from_base_quantity=_out(_amount(last["quantity"])-_amount(first["quantity"])) if current else None,
                         from_base_vnd=last["amount_vnd"]-first["amount_vnd"] if current else None,
                         last_step_quantity=last.get("delta_quantity") if current else None,
                         last_step_vnd=last.get("delta_vnd") if current else None,
                         selected_decisions=[d["id"] for d in choices], offers=offer_notes,
                         proposals=[dict(revision=d["revision"], replaces=d["replaces"], record=d["record"],
                                         quantity=_out(_amount(d["quantity"]))) for d in addenda[code]]))
        history[code] = sequence
    for table in ("boq", "addenda", "decisions", "offers"):
        for item in tables[table]:
            if not text(item["boq_code"]):
                rows.append(_row(item["id"], f"tender_unlinked_{table}", "unknown", "Thiếu mã dòng BOQ.",
                                 "Người lập dự toán", _links((table, [item]))))
    return dict(rows=rows, summary=dict(verified_lines=len(supply), held_lines=len(rows)-len(supply)),
                data=dict(procurement=supply, chains=history, released=False))


def _valid_snapshot(row, group, revision):
    return (_same(row, group, (*_QTO, "model_id", "measure")) and _text([row["guid"], row["record"]])
            and row["model_revision"] == revision and row["unit"] in _QTO_UNITS
            and _amount(row["quantity"]) is not None)


def _shape(kind, before, after):
    n, m = len(before), len(after)
    if kind in ("same", "rename") and n == m == 1:
        equal = before[0]["guid"] == after[0]["guid"]
        return equal if kind == "same" else not equal
    return ((kind == "split" and n == 1 and m >= 2)
            or (kind == "merge" and n >= 2 and m == 1)
            or (kind == "addition" and n == 0 and m >= 1)
            or (kind == "removal" and n >= 1 and m == 0))


def _approved(mapping, group):
    return (_same(mapping, group, (*_QTO, "model_id", "measure", "before_revision", "after_revision"))
            and mapping["confirmed"] is True and _text([mapping["accepted_by"], mapping["record"]])
            and all(_sequence(mapping[k]) and set(mapping[k]) == set(group[k]) for k in ("before_ids", "after_ids")))


def _certified(records, group, certificates, cutoff, before):
    previous = day(group["prior_cutoff"])
    if not previous or previous > cutoff or group["prior_complete"] is not True:
        return None, "Thiếu bảng lũy kế kỳ trước có ngày chốt và xác nhận."
    known = _ZERO
    for row in records:
        key = (row["record"], row["line_no"])
        qty, cert_date = _amount(row["quantity"]), day(row["certified_on"])
        if (_text(key) and len(certificates[key]) == 1 and qty is not None
                and _same(row, group, (*_QTO, "before_revision")) and row["confirmed"] is True
                and cert_date and cert_date <= previous):
            known += qty
        else:
            return None, "Lũy kế kỳ trước có biên bản trùng, sai lần sửa hoặc quá ngày chốt."
    if before is not None and known > before:
        return None, "Lũy kế kỳ trước vượt lượng thiết kế của nhóm đang đối chiếu."
    return known, ""


def _group_ids(group, side):
    raw = group[side + "_ids"]
    return raw if _sequence(raw) else []


def _r14(tables, cutoff):
    groups = _index(tables["groups"], "group_code")
    maps = _index(tables["mappings"], "group_id")
    cert = _index(tables["certificates"], "group_id")
    cert_keys = _index(tables["certificates"], "record", "line_no")
    stocks = {side: _ids(tables[side]) for side in ("before", "after")}
    native = {side: _index(tables[side], "model_id", "guid") for side in stocks}
    usages = {side: Counter(key for group in tables["groups"] for key in _group_ids(group, side)) for side in stocks}
    rows, costs = [], []
    total = {unit: _ZERO for unit in _QTO_UNITS}
    for code, options in sorted(groups.items()):
        group = options[0]
        side_data = {side: [stocks[side].get(key) for key in _group_ids(group, side)] for side in stocks}
        approvals, records = maps[group["id"]], cert[group["id"]]
        mapping = _one(approvals)
        amounts = {}
        for side, snapshots in side_data.items():
            revision = group[side + "_revision"]
            opposite = "after" if side == "before" else "before"
            paired = set(_group_ids(group, opposite))
            if (_sequence(group[side + "_ids"]) and text(revision)
                    and all(_valid_snapshot(row, group, revision) and usages[side][row["id"]] == 1
                            and len(native[side][row["model_id"], row["guid"]]) == 1
                            and all(other["id"] in paired for other in native[opposite][row["model_id"], row["guid"]])
                            for row in snapshots)):
                amounts[side] = sum((_amount(row["quantity"]) for row in snapshots), _ZERO)
            else:
                amounts[side] = None
        before, after = amounts["before"], amounts["after"]
        delta = None if before is None or after is None else after-before
        prior, pending = _certified(records, group, cert_keys, cutoff, before)
        note = ""
        if (len(options) != 1 or delta is None or group["before_revision"] == group["after_revision"]
                or group["unit"] not in ("m", "m2", "m3")
                or not _text(group[k] for k in (*_QTO, "model_id", "measure"))
                or not _shape(group["kind"], side_data["before"], side_data["after"])):
            note = "Hai lần trích chưa khớp GUID, khối lượng, vị trí, đơn vị hoặc kiểu thay đổi của nhóm."
        elif not _approved(mapping, group):
            note = "Thiếu bảng chuyển mã được xác nhận đúng nhóm và hai lần sửa."
        elif group["kind"] in ("split", "merge", "rename") and delta:
            note = "Đổi mã, tách hoặc gộp chưa bảo toàn lượng. Giữ phần chênh để xác minh."
        verified = not note
        if verified:
            total[group["unit"]] += delta
        rate = _amount(group["unit_rate_vnd"], whole=True) if text(group["rate_record"]) else None
        impact = _vnd(delta*rate) if verified and rate is not None else None
        if verified and delta and impact is not None:
            costs.append(dict(group_code=code, package=group["package"], wbs=group["wbs"], cost_code=group["cost_code"],
                              zone=group["area"], boq_code=group["boq_code"], unit=group["unit"], quantity_delta=_out(delta),
                              unit_rate_vnd=_out(rate), delta_vnd=impact, before_revision=group["before_revision"],
                              after_revision=group["after_revision"], record=mapping["record"],
                              rate_record=group["rate_record"], source_kind="design_quantity_delta"))
        rows.append(_row(code, "qto_revision_group", "unknown" if note or pending else "pass",
                         note or pending or "Đã đối chiếu bảo toàn nhóm và phần thay đổi thiết kế có căn cứ.",
                         "Chủ trì thiết kế, trưởng QS và hợp đồng",
                         _links(("groups", options), ("before", side_data["before"]), ("after", side_data["after"]),
                                ("mappings", approvals), ("certificates", records)),
                         change_kind=group["kind"], unit=group["unit"], before_quantity=_out(before),
                         after_quantity=_out(after), observed_delta=_out(delta),
                         verified_delta=_out(delta) if verified else None, prior_accepted_quantity=_out(prior),
                         design_state="verified" if verified else "hold",
                         prior_certificate_state="hold" if pending else "verified",
                         current_accepted_quantity=None, proposed_payment_vnd=None, estimated_delta_vnd=impact,
                         old_guids=[item["guid"] for item in side_data["before"] if item],
                         new_guids=[item["guid"] for item in side_data["after"] if item]))
    known_groups = _ids(tables["groups"])
    for side, snapshots in stocks.items():
        for key in sorted(snapshots.keys() - usages[side].keys()):
            rows.append(_row(key, "qto_unmapped_" + side, "unknown", "Cấu kiện chưa có nhóm đối chiếu.",
                             "Chủ trì thiết kế và trưởng QS", _links((side, [snapshots[key]]))))
    for table in ("mappings", "certificates"):
        for row in tables[table]:
            if not text(row["group_id"]) or row["group_id"] not in known_groups:
                rows.append(_row(row["id"], "qto_orphan_" + table, "unknown", "Chứng từ thiếu nhóm khối lượng tương ứng.",
                                 "Trưởng QS", _links((table, [row]))))
    return dict(rows=rows, summary=dict(verified_groups=sum(r["outcome"] == "pass" for r in rows),
                                        held_groups=sum(r["outcome"] == "unknown" for r in rows),
                                        verified_design_delta_m3=_out(total["m3"])),
                data=dict(design_delta_by_unit={key: _out(value) for key, value in sorted(total.items())},
                          forecast_changes=costs, certified_current=False, paid_by_tool=False))


def review(code, header, tables):
    check(code in _TABLES and isinstance(header, dict) and isinstance(tables, dict)
          and tables.keys() == _TABLES[code].keys(), "QUANTITY_REVISIONS_INPUT")
    cutoff = day(header.get("as_of"))
    check(cutoff, "QUANTITY_REVISIONS_CUTOFF")
    for table, fields in _TABLES[code].items():
        rows = tables[table]
        check(isinstance(rows, list) and len(rows) <= 256, "QUANTITY_REVISIONS_LIMIT")
        seen = set()
        for row in rows:
            check(isinstance(row, dict) and {"id", *fields.split()} <= row.keys(), "QUANTITY_REVISIONS_FIELDS")
            valid_id(row["id"])
            check(row["id"] not in seen, "QUANTITY_REVISIONS_DUPLICATE_ID")
            seen.add(row["id"])
    report = _r12(tables, cutoff) if code == "R12" else _r14(tables, cutoff)
    check(report["rows"], "QUANTITY_REVISIONS_NO_ROWS")
    return report
