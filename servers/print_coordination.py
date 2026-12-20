"""Reconcile model publication, coordination topics and measured PDF proofs."""

from base64 import b64decode
from binascii import Error as Base64Error
from collections import Counter, defaultdict
from decimal import Decimal
from hashlib import sha256
import re

from servers.site_design_data import text
from servers.storage import check, encode, valid_id


_TABLES = {
    "R29": {
        "changes": "equipment_id level model_id before_revision after_revision old_guid new_guid old_mm new_mm unit approved record",
        "objects": "phase equipment_id level model_id model_revision guid size_mm unit",
        "relations": "equipment_id level model_id model_revision guid sheet_id view_id kind",
        "sheets": "phase sheet_id sheet_number sheet_revision level views",
        "renames": "sheet_id before_number after_number before_revision after_revision confirmed record",
        "exports": "sheet_id sheet_number sheet_revision filename page pdf_sha256 transmittal",
    },
    "R30": {
        "previous": "topic_id test_id run model_a revision_a guid_a model_b revision_b guid_b zone selection equipment_id xyz unit receipt_id tolerance_mm tolerance_record",
        "current": "topic_id test_id run model_a revision_a guid_a model_b revision_b guid_b zone selection equipment_id xyz unit receipt_id",
        "aliases": "model_id before_revision after_revision old_guid new_guids zone equipment_id relation confirmed record",
        "receipts": "scope result_id sha256 result",
    },
    "R36": {
        "sheets": "sheet_id sheet_number sheet_revision package_revision level equipment_id paper_width_mm paper_height_mm requires receipt_id",
        "views": "sheet_id sheet_revision view_id page reference_id scale model_length_mm unit tolerance_mm",
        "pdfs": "sheet_id sheet_revision filename page width_mm height_mm sha256 content_b64",
        "measurements": "sheet_id sheet_revision view_id page reference_id pdf_id pdf_sha256 measured_mm unit method checked_by record",
        "receipts": "scope result_id sha256 result",
    },
}
_SHA = re.compile(r"[0-9a-f]{64}")


def _num(value, *, signed=False):
    if type(value) not in (int, float) or not (-10**9 if signed else 0) <= value <= 10**9:
        return None
    decimal = Decimal(str(value)).normalize()
    return decimal if decimal.as_tuple().exponent >= -6 else None


def _out(number):
    if number is None:
        return None
    return int(number) if number == int(number) else float(number)


def _sha(value):
    return isinstance(value, str) and _SHA.fullmatch(value) is not None


def _required(values):
    return all(text(value) for value in values)


def _sequence(value):
    return isinstance(value, list) and len(value) <= 64 and _required(value) and len(set(value)) == len(value)


def _page(value):
    return type(value) is int and 1 <= value <= 10000


def _index(rows, *fields):
    grouped = defaultdict(list)
    for row in rows:
        key = tuple(row[field] for field in fields)
        if _required(key):
            grouped[key[0] if len(key) == 1 else key].append(row)
    return grouped


def _one(rows):
    return rows[0] if len(rows) == 1 else {}


def _refs(*groups):
    result = dict.fromkeys((table, item["id"]) for table, rows in groups for item in rows if item)
    check(len(result) <= 500, "PRINT_SPLIT_EVIDENCE")
    return [list(link) for link in result]


def _row(subject, rule, verdict, detail, recipient, links, **fields):
    return dict(subject=subject, rule=rule, outcome=verdict, detail=detail[:512],
                recipient=recipient, links=links, **fields)


def _result(receipt, header, tool):
    if not receipt or receipt["scope"] != header["scope"] or not _sha(receipt["sha256"]):
        return {}
    try:
        valid_id(receipt["result_id"])
        data = receipt["result"]
        if not isinstance(data, dict) or sha256(encode(data)).hexdigest() != receipt["sha256"]:
            return {}
    except (TypeError, ValueError, RecursionError, UnicodeError):
        return {}
    trace = data.get("trace")
    if (not isinstance(trace, dict) or trace.get("tool") != tool or not isinstance(trace.get("sources"), list)
            or not trace["sources"] or not isinstance(data.get("rows"), list) or len(data["rows"]) > 10000
            or not all(isinstance(row, dict) for row in data["rows"])):
        return {}
    return data


def _object_transition(objects, tickets):
    old = _one([item for item in objects if item["phase"] == "before"])
    new = _one([item for item in objects if item["phase"] == "after"])
    if not old or not new or not all(
            _required(item[k] for k in ("level", "model_id", "model_revision", "guid"))
            and item["unit"] == "mm" and _num(item["size_mm"]) not in (None, 0) for item in (old, new)):
        return new, "Thiếu bản trích ổn định đúng đối tượng và đơn vị mm."
    if old["level"] != new["level"] or old["model_id"] != new["model_id"]:
        return new, "Đối tượng đổi tầng hoặc mô hình ngoài phép đối chiếu."
    if not tickets:
        if (old["guid"], old["size_mm"]) != (new["guid"], new["size_mm"]):
            return new, "Đối tượng ngoài phiếu có thay đổi quy cách hoặc mã."
        return new, ""
    ticket = _one(tickets)
    if (not ticket or ticket["approved"] is not True or not text(ticket["record"]) or ticket["unit"] != "mm"
            or any(ticket[k] != new[k] for k in ("level", "model_id"))
            or ticket["before_revision"] != old["model_revision"] or ticket["after_revision"] != new["model_revision"]
            or ticket["old_guid"] != old["guid"] or ticket["new_guid"] != new["guid"]
            or _num(ticket["old_mm"]) != _num(old["size_mm"]) or _num(ticket["new_mm"]) != _num(new["size_mm"])):
        return new, "Phiếu thay đổi không khớp mã, tầng, phiên bản hoặc quy cách đã trích."
    return new, ""


def _r29(tables):
    objects = _index(tables["objects"], "equipment_id")
    tickets = _index(tables["changes"], "equipment_id")
    relations = _index(tables["relations"], "sheet_id")
    sheets = _index(tables["sheets"], "sheet_id")
    renames = _index(tables["renames"], "sheet_id")
    exports = _index(tables["exports"], "sheet_id")
    numbers = _index([r for r in tables["sheets"] if r["phase"] == "after"], "sheet_number")
    rows, changed = [], 0
    for key in sorted(sheets.keys() | relations.keys() | exports.keys() | renames.keys()):
        old = _one([r for r in sheets[key] if r["phase"] == "before"])
        new = _one([r for r in sheets[key] if r["phase"] == "after"])
        permit, pdf = _one(renames[key]), _one(exports[key])
        notes = []
        affected_equipment = []
        source_objects, source_tickets = [], []
        previous_views, views = old.get("views"), new.get("views")
        missing_views = []
        if not old or not new or len(sheets[key]) != 2 or not _sequence(previous_views) or not _sequence(views):
            notes.append("Thiếu hoặc trùng tờ trước, sau hoặc danh sách mã khung nhìn.")
        elif not all(_required(item[k] for k in ("sheet_number", "sheet_revision", "level")) for item in (old, new)):
            notes.append("Thiếu số tờ, lần sửa hoặc tầng trên danh mục.")
        else:
            if len(numbers[new["sheet_number"]]) != 1:
                notes.append("Trùng số tờ trong danh mục phát hành.")
            missing_views = sorted(set(previous_views) - set(views))
            if old["level"] != new["level"] or missing_views:
                notes.append("Tờ đổi tầng hoặc thiếu khung nhìn theo mã gốc.")
            if old["sheet_number"] != new["sheet_number"] or renames[key]:
                if (not permit or permit["confirmed"] is not True or not text(permit["record"])
                        or permit["before_number"] != old["sheet_number"] or permit["after_number"] != new["sheet_number"]
                        or permit["before_revision"] != old["sheet_revision"] or permit["after_revision"] != new["sheet_revision"]):
                    notes.append("Thiếu bảng đổi số có xác nhận cho hai lần sửa của tờ.")
        if (not new or not pdf or not _sha(pdf["pdf_sha256"]) or not _page(pdf["page"])
                or not text(pdf["transmittal"]) or pdf["sheet_number"] != new["sheet_number"]
                or pdf["sheet_revision"] != new["sheet_revision"]
                or pdf["filename"] != f'{new["sheet_number"]}-{new["sheet_revision"]}.pdf'):
            notes.append("PDF hoặc phiếu chuyển thiếu, còn số tờ cũ hoặc sai lần sửa.")
        for relation in relations[key]:
            equipment = relation["equipment_id"]
            if not text(equipment):
                notes.append("Thiếu mã thiết bị trên dòng liên kết tờ.")
                continue
            records, approvals = objects[equipment], tickets[equipment]
            source_objects.extend(records)
            source_tickets.extend(approvals)
            observation, issue = _object_transition(records, approvals)
            if (issue or not observation or not _sequence(views) or relation["view_id"] not in views
                    or not new or new["level"] != relation["level"] or relation["kind"] not in ("view", "schedule")
                    or any(relation[k] != observation[k] for k in ("level", "model_id", "model_revision", "guid"))):
                notes.append(issue or "Liên kết đối tượng tới mã khung nhìn hoặc tờ hiện hành không khớp.")
            elif approvals:
                affected_equipment.append(equipment)
        modified = bool(old and new and any(old[k] != new[k] for k in ("sheet_number", "sheet_revision", "views")))
        changed += modified
        links = _refs(("sheets", sheets[key]), ("renames", renames[key]), ("exports", exports[key]),
                      ("relations", relations[key]), ("changes", source_tickets), ("objects", source_objects))
        rows.append(_row(key, "sheet_attachment", "unknown" if notes else "pass",
                         " ".join(dict.fromkeys(notes)) or "Mã khung nhìn, danh mục tờ và bản trích PDF khớp.",
                         "Trưởng nhóm dựng hình và điều phối tài liệu", links, changed=modified,
                         old_sheet=old.get("sheet_number"), sheet_number=new.get("sheet_number"),
                         revision=new.get("sheet_revision"), level=new.get("level"), missing_views=missing_views,
                         views=views, pdf_filename=pdf.get("filename"), pdf_sha256=pdf.get("pdf_sha256"),
                         affected_equipment=sorted(set(affected_equipment))))
    tracked = {row["equipment_id"] for row in tables["relations"] if text(row["equipment_id"])}
    for key in sorted(tickets.keys() - tracked):
        rows.append(_row(key, "missing_sheet_attachment", "unknown", "Phiếu đổi thiết bị thiếu liên kết tới tờ.",
                         "Trưởng nhóm dựng hình", _refs(("changes", tickets[key]), ("objects", objects[key]))))
    return dict(rows=rows, summary=dict(sheets=len(sheets), changed_sheets=changed, unchanged_sheets=len(sheets)-changed,
                                        held_sheets=sum(r["rule"] == "sheet_attachment" and r["outcome"] != "pass" for r in rows)),
                data=dict(released=False))


def _sides(topic):
    values = [tuple(topic[f"{field}_{side}"] for field in ("model", "revision", "guid")) for side in ("a", "b")]
    return tuple(sorted(values)) if all(_required(v) for v in values) and values[0][0] != values[1][0] else None


def _point(topic):
    v = topic["xyz"]
    if topic["unit"] == "mm" and isinstance(v, list) and len(v) == 3:
        point = tuple(_num(x, signed=True) for x in v)
        if None not in point:
            return point
    return None


def _preflight(doc, old, new, target):
    if not doc or new["run"] == old["run"] or not target:
        return False
    pairs = [r for r in doc["rows"] if r.get("rule") == "federation_pair" and r.get("subject") == new["test_id"]
             and r.get("run") == new["run"] and r.get("zone") == new["zone"] and r.get("selection") == new["selection"]
             and _required((r.get("model_a"), r.get("model_b")))
             and {r.get("model_a"), r.get("model_b")} == {m[0] for m in target}]
    if len(pairs) != 1 or pairs[0].get("outcome") != "pass":
        return False
    previous = [r for r in doc["rows"] if r.get("rule") == "federation_issue" and r.get("subject") == old["topic_id"]
                and r.get("previous_run") == old["run"] and r.get("test_id") == old["test_id"]
                and r.get("zone") == old["zone"] and r.get("selection") == old["selection"]
                and _required((r.get("model_a"), r.get("model_b")))
                and {r.get("model_a"), r.get("model_b")} == {m[0] for m in target}]
    if len(previous) != 1 or previous[0].get("outcome") != "info":
        return False
    for model, revision, _ in target:
        points = [r for r in doc["rows"] if r.get("rule") == "federation_point" and r.get("subject") == model]
        if not points or any(r.get("revision") != revision or r.get("outcome") != "pass" for r in points):
            return False
    return True


def _mapped(old, target, aliases, destinations):
    before, desired = _sides(old), _sides(target)
    if before is None or desired is None:
        return None, "bad_pair", []
    now = {model: (revision, guid) for model, revision, guid in desired}
    if set(now) != {s[0] for s in before}:
        return None, "bad_pair", []
    changed, citations = False, []
    for model, revision, guid in before:
        current_revision, current_guid = now[model]
        candidates = aliases[model, guid]
        citations.extend(candidates)
        if not candidates:
            if guid != current_guid:
                return None, "missing_alias", citations
            continue
        alias = _one(candidates)
        if (not alias or alias["confirmed"] is not True or not text(alias["record"])
                or alias["before_revision"] != revision or alias["after_revision"] != current_revision
                or alias["zone"] != old["zone"] or alias["equipment_id"] != old["equipment_id"]
                or not _sequence(alias["new_guids"]) or not alias["new_guids"]):
            return None, "bad_alias", citations
        if alias["relation"] == "split" and len(alias["new_guids"]) > 1:
            return None, "split", citations
        if (alias["relation"] != "one_to_one" or alias["new_guids"] != [current_guid]
                or len(destinations[model, alias["after_revision"], current_guid]) != 1):
            return None, "bad_alias", citations
        changed |= guid != current_guid
    return desired, "mapped" if changed else "stable", citations


def _r30(header, tables):
    previous = _index(tables["previous"], "topic_id")
    current = _index(tables["current"], "test_id", "zone", "selection", "equipment_id")
    aliases = _index(tables["aliases"], "model_id", "old_guid")
    destinations = defaultdict(list)
    for alias in tables["aliases"]:
        if (_required(alias[k] for k in ("model_id", "after_revision")) and _sequence(alias["new_guids"])):
            for guid in alias["new_guids"]:
                destinations[alias["model_id"], alias["after_revision"], guid].append(alias)
    receipts = _index(tables["receipts"], "id")
    docs = {key: _result(_one(values), header, "bim_federation_preflight") for key, values in receipts.items()}
    rows, selected = [], Counter()
    for key, entries in previous.items():
        prior = entries[0]
        scope = tuple(prior[k] for k in ("test_id", "zone", "selection", "equipment_id"))
        related = current.get(scope, []) if _required(scope) else []
        proof = prior["receipt_id"]
        cited = receipts.get(proof, []) if text(proof) else []
        doc = docs.get(proof, {}) if text(proof) else {}
        coords, tolerance = _point(prior), _num(prior["tolerance_mm"])
        possible, used_aliases, issues = {}, [], set()
        if len(entries) != 1 or not text(prior["run"]) or not text(prior["tolerance_record"]) or coords is None or tolerance is None:
            issues.add("invalid_prior")
        else:
            for candidate in related:
                if not text(candidate["topic_id"]) or candidate["receipt_id"] != proof or not _preflight(doc, prior, candidate, _sides(candidate)):
                    issues.add("preflight")
                    continue
                now = _point(candidate)
                if now is None or sum((a-b)**2 for a, b in zip(coords, now)) > tolerance**2:
                    issues.add("position")
                    continue
                sides, state, refs = _mapped(prior, candidate, aliases, destinations)
                used_aliases.extend(refs)
                if sides:
                    logical = (candidate["topic_id"], candidate["run"], sides, now)
                    possible[logical] = (candidate, state)
                else:
                    issues.add(state)
        match = next(iter(possible.items())) if len(possible) == 1 and "split" not in issues else None
        if match:
            logical, (candidate, state) = match
            selected[logical] += 1
            detail = "Nối được chủ đề theo GUID gốc hoặc ánh xạ một đối một có xác nhận."
        else:
            state = ("split" if "split" in issues else "ambiguous" if len(possible) > 1 else
                     "hold" if related or issues else "not_rechecked")
            detail = {"split": "GUID tách thành nhiều đối tượng. Giữ chủ đề để kiểm lại.",
                      "ambiguous": "Có nhiều đối tượng ghép hợp lệ. Giữ chủ đề để đối chiếu.",
                      "hold": "Cần xác minh lượt kiểm, phạm vi, vị trí hoặc ánh xạ GUID.",
                      "not_rechecked": "Chưa có lượt kiểm mới cho chủ đề này."}[state]
            logical, candidate = None, {}
        rows.append((logical, _row(key, "bcf_topic_link", "pass" if match else "unknown", detail,
                                  "Điều phối BIM và chủ trì bộ môn",
                                  _refs(("previous", entries), ("current", related), ("aliases", used_aliases), ("receipts", cited)),
                                  state=state, zone=prior["zone"], equipment_id=prior["equipment_id"],
                                  previous_run=prior["run"], current_run=candidate.get("run"),
                                  current_topic_id=candidate.get("topic_id"), receipt_id=proof,
                                  prior_pair=[list(side) for side in (_sides(prior) or ())],
                                  current_pair=[list(side) for side in _sides(candidate)] if candidate else None,
                                  reasons=[] if match else sorted(issues), closed=False)))
    result = []
    for logical, row in rows:
        if logical is not None and selected[logical] > 1:
            row.update(outcome="unknown", state="ambiguous", current_topic_id=None,
                       detail="Nhiều chủ đề cũ cùng dẫn đến một kết quả mới. Cần kiểm lại trước khi nối.")
        result.append(row)
    for item in tables["previous"]:
        if not text(item["topic_id"]):
            result.append(_row(item["id"], "invalid_topic_key", "unknown", "Thiếu mã chủ đề BCF cũ.",
                               "Điều phối BIM", _refs(("previous", [item]))))
    counts = Counter(r.get("state") for r in result)
    linked = counts["stable"] + counts["mapped"]
    return dict(rows=result, summary=dict(previous_topics=len(previous), linked_topics=linked,
                                           stable_topics=counts["stable"], mapped_topics=counts["mapped"],
                                           held_topics=len(result)-linked, split_topics=counts["split"]),
                data=dict(closed=False))


def _pdf_bytes(pdf):
    raw = pdf["content_b64"]
    if not isinstance(raw, str) or not 0 < len(raw) <= 2**20 or not _sha(pdf["sha256"]):
        return False
    try:
        data = b64decode(raw, validate=True)
    except (Base64Error, ValueError):
        return False
    return data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF") and sha256(data).hexdigest() == pdf["sha256"]


def _shop_checked(doc, sheet, header):
    data = doc.get("data") if doc else None
    if (not isinstance(data, dict) or data.get("scope") != header["scope"]
            or data.get("package_revision") != sheet["package_revision"] or data.get("issued") is not False):
        return False
    rows = [r for r in doc["rows"] if r.get("rule") == "SHOP_SHEET_STATUS" and r.get("sheet_id") == sheet["sheet_id"]]
    return (len(rows) == 1 and rows[0]["subject"] == sheet["sheet_number"]
            and rows[0].get("revision") == sheet["sheet_revision"] and rows[0].get("state") == "ready_for_review")


def _measurement(view, record, pdf, sheet):
    if (view["sheet_revision"] != sheet["sheet_revision"] or not _page(view["page"])
            or view["page"] != pdf["page"] or not text(view["view_id"])):
        return None, None, None, "Khung nhìn, trang và lần sửa chưa khớp bản in."
    size, scale, tolerance = (_num(view[k]) for k in ("model_length_mm", "scale", "tolerance_mm"))
    if view["scale"] is None and all(view[k] is None for k in ("reference_id", "model_length_mm", "tolerance_mm")):
        if record:
            return None, None, None, "Khung ghi không theo tỷ lệ nhưng có phép đo đang gán."
        return None, None, None, ""
    if size in (None, 0) or scale in (None, 0) or tolerance is None or view["unit"] != "mm" or not text(view["reference_id"]):
        return None, None, None, "Thiếu đoạn đối chứng, tỷ lệ hoặc dung sai mm."
    expected = size / scale
    if (not record or record["sheet_revision"] != sheet["sheet_revision"] or record["page"] != pdf["page"]
            or record["pdf_id"] != pdf["id"] or record["pdf_sha256"] != pdf["sha256"]
            or record["reference_id"] != view["reference_id"] or record["unit"] != "mm" or record["method"] != "vector"
            or not _required([record["checked_by"], record["record"]])):
        return expected, None, None, "Phiếu đo thiếu hoặc không khớp đoạn, trang, phương pháp hay SHA-256 của PDF."
    measured = _num(record["measured_mm"])
    if measured in (None, 0):
        return expected, None, None, "Chiều dài đối chứng đo trên trang phải là số dương theo mm."
    delta = measured - expected
    return expected, measured, delta, "Đoạn đối chứng vượt dung sai in thử." if abs(delta) > tolerance else ""


def _r36(header, tables):
    sheets = _index(tables["sheets"], "sheet_id")
    pdfs = _index(tables["pdfs"], "sheet_id")
    views = _index(tables["views"], "sheet_id")
    measurements = _index(tables["measurements"], "sheet_id", "view_id")
    receipts = _index(tables["receipts"], "id")
    docs = {key: _result(_one(items), header, "shopdrawing_package_review") for key, items in receipts.items()}
    results, dependencies = {}, {}
    for key, items in sheets.items():
        sheet = items[0]
        pdf = _one(pdfs[key])
        receipt_id = sheet["receipt_id"]
        proof = docs.get(receipt_id, {}) if text(receipt_id) else {}
        refs = receipts.get(receipt_id, []) if text(receipt_id) else []
        required = sheet["requires"]
        dependencies[key] = required if _sequence(required) and key not in required else []
        notes, detail, checks = [], [], []
        if len(items) != 1 or not _required(sheet[k] for k in ("sheet_number", "sheet_revision", "package_revision", "level")):
            notes.append("Thiếu hoặc trùng mã, tầng hay lần sửa tờ.")
        if not _sequence(required) or key in required or any(dep not in sheets for dep in dependencies[key]):
            notes.append("Danh mục tờ phụ thuộc thiếu, lặp hoặc tự trỏ.")
        if not _shop_checked(proof, sheet, header):
            notes.append("Thiếu kết quả rà bộ Shopdrawing đã đối chiếu đúng gói, tờ và lần sửa.")
        if (not pdf or pdf["sheet_revision"] != sheet["sheet_revision"] or not _page(pdf["page"])
                or pdf["filename"] != f'{sheet["sheet_number"]}-{sheet["sheet_revision"]}.pdf'
                or not _pdf_bytes(pdf)):
            notes.append("Bản sao PDF thiếu hoặc sai tên, trang, lần sửa hay SHA-256.")
        elif (any(_num(pdf[k]) in (None, 0) for k in ("width_mm", "height_mm"))
              or _num(pdf["width_mm"]) != _num(sheet["paper_width_mm"])
              or _num(pdf["height_mm"]) != _num(sheet["paper_height_mm"])):
            notes.append("Khổ PDF khác khổ đã yêu cầu.")
        else:
            seen = Counter(v["view_id"] for v in views[key] if text(v["view_id"]))
            if not seen or len(seen) != len(views[key]):
                notes.append("Thiếu hoặc trùng mã khung nhìn trong phạm vi kiểm.")
            for view in views[key]:
                subject = view["view_id"]
                measured = measurements[key, subject] if text(subject) else []
                detail.extend(measured)
                expected, value, delta, reason = _measurement(view, _one(measured), pdf, sheet)
                if len(measured) > 1:
                    reason = "Trùng phiếu đo trên cùng khung nhìn."
                if reason:
                    notes.append(reason)
                checks.append(dict(view_id=subject, reference_id=view["reference_id"], page=view["page"],
                                   scale=view["scale"], state="hold" if reason else "nts" if view["scale"] is None else "checked",
                                   expected_mm=_out(expected), measured_mm=_out(value), delta_mm=_out(delta),
                                   tolerance_mm=view["tolerance_mm"], detail=reason))
        links = _refs(("sheets", items), ("pdfs", pdfs[key]), ("views", views[key]),
                      ("measurements", detail), ("receipts", refs))
        results[key] = _row(key, "shop_print_sheet", "unknown" if notes else "pass",
                            " ".join(dict.fromkeys(notes)) or "Bản PDF đúng khổ và các đoạn đối chứng đạt kiểm.",
                            "Trưởng nhóm Shopdrawing, chủ trì bộ môn và kiểm soát tài liệu", links,
                            revision=sheet["sheet_revision"], level=sheet["level"], equipment_id=sheet["equipment_id"],
                            pdf_sha256=pdf.get("sha256"), receipt_id=receipt_id, checks=checks, holding_sheets=[])
    blocked = {key for key, row in results.items() if row["outcome"] != "pass"}
    while True:
        new = {key for key, requires in dependencies.items() if key not in blocked and blocked.intersection(requires)}
        if not new:
            break
        blocked.update(new)
    for key, row in results.items():
        waiting = sorted(blocked.intersection(dependencies[key]))
        row["holding_sheets"] = waiting
        if waiting:
            links = row["links"] + _refs(("sheets", [sheets[k][0] for k in waiting]))
            row["links"] = [list(link) for link in dict.fromkeys(tuple(link) for link in links)]
            if row["outcome"] == "pass":
                row.update(outcome="unknown", detail="Tờ phụ thuộc bản in đang chờ xử lý.")
    return dict(rows=list(results.values()), summary=dict(sheets=len(results), ready_sheets=len(results)-len(blocked),
                        held_sheets=len(blocked), dependent_sheets=sum(bool(row["holding_sheets"]) for row in results.values())),
                data=dict(issued=False))


def review(code, header, tables):
    check(code in _TABLES and isinstance(header, dict) and text(header.get("scope"))
          and isinstance(tables, dict) and tables.keys() == _TABLES[code].keys(), "PRINT_COORDINATION_INPUT")
    for key, fields in _TABLES[code].items():
        seen = set()
        rows = tables[key]
        check(isinstance(rows, list) and len(rows) <= 256, "PRINT_COORDINATION_LIMIT")
        for row in rows:
            check(isinstance(row, dict) and {"id", *fields.split()} <= row.keys(), "PRINT_COORDINATION_FIELDS")
            valid_id(row["id"])
            check(row["id"] not in seen, "PRINT_COORDINATION_DUPLICATE_ID")
            seen.add(row["id"])
    doc = _r29(tables) if code == "R29" else _r30(header, tables) if code == "R30" else _r36(header, tables)
    check(doc["rows"], "PRINT_COORDINATION_EMPTY")
    return doc
