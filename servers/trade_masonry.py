"""Reconcile masonry output on a scoped wall face with a sourced deduction rule."""

from collections import Counter

from servers.onboarding_schema import obj, pick
from servers.package_common import FLAG, KEY, TEXT, array, document, group, nullable, row
from servers.shift_common import BASE, LINE, QTY, json_number, number, ready, same, scoped


_WALL = dict(area=KEY, room=KEY, wall_id=KEY, face=KEY, activity=pick("build", "plaster"), drawing_revision=KEY)
_WORK = obj(**LINE, **_WALL, work_kind=pick("new", "repair"), gross_m2=nullable(QTY), rework_m2=nullable(QTY),
            deduction_rule=nullable(KEY), openings_complete=FLAG, material_ticket_id=nullable(KEY))
_OPENING = obj(**LINE, **_WALL, work_row_id=KEY, opening_id=KEY, area_m2=nullable(QTY))
_RULE = obj(**LINE, rule_id=KEY, method=pick("all", "none", "at_least"), minimum_m2=nullable(QTY),
            activity=pick("build", "plaster"))
_MATERIAL = obj(**LINE, area=KEY, room=KEY, wall_id=KEY, material_code=KEY, ticket_id=KEY, confirmed_by=nullable(TEXT))
SCHEMA = document("masonry-shift-output-v1", **BASE, role_id=pick("vn-mason"), foreman=TEXT,
                  work=array(_WORK, 1024, 1), openings=array(_OPENING, 3072), rules=array(_RULE, 128),
                  material_tickets=array(_MATERIAL, 1024))


def _face(row):
    return tuple(row[k] for k in _WALL if k != "drawing_revision")


def _suspect_openings(items, work):
    suspect = set()
    for copies in group(items, lambda r: r["row_id"]).values():
        if same(copies) is None:
            suspect.update(_face(r) for r in copies)
        for opening in copies:
            parent = same(work.get(opening["work_row_id"], []))
            if not parent or parent["work_kind"] != "new" or _face(parent) != _face(opening):
                suspect.add(_face(opening))
    return suspect


def _deductions(work, rules, children, source):
    gross = number(work["gross_m2"])
    if gross is None or work["deduction_rule"] is None:
        return None, None, "Thiếu diện tích gộp hoặc quy tắc khấu trừ đã giao."
    rule = same(rules.get(work["deduction_rule"], []))
    if rule is None or rule["activity"] != work["activity"] or not source.link(rule):
        return None, None, "Quy tắc khấu trừ sai công tác, sai nguồn hoặc trùng phiên bản."
    method, minimum = rule["method"], number(rule["minimum_m2"])
    if (method == "at_least") != (minimum is not None):
        return None, None, "Thiếu hoặc thừa ngưỡng diện tích trong quy tắc khấu trừ."
    if method != "none" and not work["openings_complete"]:
        return None, None, "Danh sách ô mở chưa đủ để khấu trừ."
    deduction = number(0)
    for entries in group(children, lambda item: item["opening_id"]).values():
        opening = same(entries)
        if (opening is None or not source.link(opening) or any(opening[k] != work[k] for k in _WALL)
                or (method != "none" and opening["area_m2"] is None)):
            return None, None, "Ô mở trùng hoặc khác mặt tường, phòng, bản vẽ hoặc thiếu số đo."
        value = number(opening["area_m2"])
        if method == "all" or (method == "at_least" and value >= minimum):
            deduction += value
    if deduction > gross:
        return None, None, "Diện tích phải trừ vượt diện tích gộp."
    return deduction, gross - deduction, None


def review(doc, source_id, ctx):
    source = ready(doc, SCHEMA, source_id, ctx)
    work = group(doc["work"], lambda item: item["row_id"])
    scoped_works = group(doc["work"], lambda item: (_face(item), item["work_kind"]))
    overlap = {item["row_id"] for values in scoped_works.values() if len({entry["row_id"] for entry in values}) > 1
               for item in values}
    openings = group(doc["openings"], lambda item: item["work_row_id"])
    suspect = _suspect_openings(doc["openings"], work)
    rules = group(doc["rules"], lambda item: item["rule_id"])
    materials = group(doc["material_tickets"], lambda item: item["ticket_id"])
    notes, totals, held = [], Counter(), 0
    for key, entries in work.items():
        original = same(entries)
        item = entries[0]
        related = openings.get(key, [])
        deduction, new, rework = None, None, None
        pending = []
        if original is None or key in overlap or not source.link(item) or not scoped(doc, item):
            pending.append("Đối chiếu dòng trùng, mã phòng, mặt tường, lần sửa và nguồn đo.")
        elif item["work_kind"] == "repair":
            rework = number(item["rework_m2"])
            new = number(0)
            if rework is None:
                pending.append("Bổ sung diện tích sửa lại theo phiếu gốc.")
        elif _face(item) in suspect:
            pending.append("Ô mở cùng mặt tường có mã dòng xung đột hoặc chưa ghép đúng dòng công tác.")
        else:
            deduction, new, problem = _deductions(item, rules, related, source)
            if problem:
                pending.append(problem)
            if item["rework_m2"]:
                pending.append("Tách khối lượng sửa vào dòng sửa riêng để tránh ghi hai lần.")
        ticket_id = item["material_ticket_id"]
        material = same(materials.get(ticket_id, []))
        if ticket_id is not None and (material is None or not source.link(material) or material["confirmed_by"] is None
                                      or any(material[k] != item[k] for k in ("area", "room", "wall_id"))):
            pending.append("Đối chiếu phiếu vật tư đúng khu vực, phòng, tường và người nhận.")
        held += bool(pending)
        for field, value in (("new", new), ("rework", rework)):
            if value is not None:
                totals[field] += value
        notes.append(row(key, "MASONRY_OUTPUT", "unknown" if pending else "pass",
                         " ".join(pending) if pending else "Đã đối chiếu diện tích với phiếu đo và quy tắc áp dụng.",
                         state="CHO" if pending else "DA_DOI_CHIEU", gross_m2=item["gross_m2"], deduction_m2=json_number(deduction),
                         new_m2=json_number(new), rework_m2=json_number(rework), recipient=doc["foreman"],
                         originals=entries, material_ticket=material if ticket_id else None, openings=related,
                         **{k: item[k] for k in _WALL}))
    for key in sorted(openings.keys() - work.keys()):
        notes.append(row(key, "MASONRY_OPENING_UNLINKED", "unknown", "Ô mở chưa ghép được mã dòng công tác.",
                         openings=openings[key], recipient=doc["foreman"]))
    return dict(rows=notes, summary=dict(work_rows=len(work), held_rows=held, known_new_m2=json_number(totals.get("new")),
                                        known_rework_m2=json_number(totals.get("rework"))),
                data=dict(source_checks=source.report(), status="draft", role_id=doc["role_id"], scope=doc["scope"], shift=doc["shift"], unit="m2"))
