"""Match borehole samples, room revisions and finish schedules without guessing missing links."""
from collections import Counter
from datetime import date
from decimal import Decimal

from servers.site_design_data import finding, groups, no, number, pack, references, single, text, yes
from servers.storage import check


def _interval(r):
    a, b = number(r.get("from_m")), number(r.get("to_m"))
    if a is not None and b is not None and 0 <= a < b:
        return a, b
    return None


def geotech(data):
    holes = groups(data["boreholes"], "hole")
    samples = groups(data["samples"], "hole", "sample_id")
    ids = Counter(r["sample_id"] for r in data["samples"])
    reports = groups(data["lab_reports"], "hole", "sample_id", "indicator")
    usage = groups(data["usage"], "hole", "sample_id", "indicator")
    keys = set(reports) | set(usage)
    known = {k[:2] for k in keys}
    keys.update((*pair, "") for pair in samples if pair not in known)
    rows, affected = [], set()
    changes = 0
    for hole, sample, indicator in sorted(keys):
        records = samples.get((hole, sample), [])
        specimen = single(records)
        bounds = _interval(specimen)
        layers = []
        for layer in holes.get((hole,), []):
            depth = _interval(layer)
            if bounds and depth and depth[0] <= bounds[0] and bounds[1] <= depth[1]:
                layers.append(layer)
        log = single(layers)
        lab = reports.get((hole, sample, indicator), [])
        used = usage.get((hole, sample, indicator), [])
        past = [r for r in lab if r.get("stage") == "previous"]
        now = [r for r in lab if r.get("stage") == "current"]
        old, new = single(past), single(now)
        tables = [r.get("table") for r in used if text(r.get("table"))]
        status, stale, delta = "unknown", set(tables), None
        if ids[sample] > 1:
            reason = "Trùng mã mẫu, yêu cầu phòng thí nghiệm xác minh từng hố và lớp đất"
        elif not specimen or not log or not text(log.get("layer")) or number(log.get("collar_m")) is None:
            reason = "Thiếu mẫu, cao độ miệng hố hoặc khoảng sâu không thuộc một lớp duy nhất"
        elif any(r.get("layer", log["layer"]) != log["layer"] for r in records + lab):
            reason = "Lớp đất trên sổ mẫu hoặc phiếu thử khác nhật ký khoan"
        elif not new or len(past) > 1 or len(past) + 1 != len(lab):
            reason = "Thiếu hoặc trùng phiếu thử, kiểm lại phiên bản"
        elif any(_interval(r) != bounds or number(r.get("value")) is None or
                 not all(text(r.get(k)) for k in ("report_id", "issue", "unit", "method", "condition"))
                 for r in lab):
            reason = "Kiểm khoảng sâu, chỉ tiêu, phương pháp, điều kiện và phiếu thử"
        elif old and (new.get("replaces") != old["report_id"] or new["issue"] == old["issue"]
                      or any(old[k] != new[k] for k in ("unit", "method", "condition"))):
            reason = "Giữ riêng hai kết quả, kiểm phiếu thay thế, đơn vị, phương pháp và điều kiện"
        elif (not old and new.get("replaces")) or not used or len(used) != len(set(tables)):
            reason = "Thiếu phiếu cũ hoặc thiếu, trùng bảng sử dụng chỉ tiêu"
        else:
            if old:
                delta = number(new["value"]) - number(old["value"])
                changes += int(delta != 0)
            stale = {r["table"] for r in used
                     if r.get("report_id") != new["report_id"] or r.get("issue") != new["issue"]
                     or r.get("unit") != new["unit"] or number(r.get("value")) != number(new["value"])
                     or r.get("layer") != log["layer"]}
            status = "warning" if stale else "pass"
            reason = "Bảng chưa khớp phiếu hiện hành" if stale else "Khớp mẫu, phiếu thử và bảng sử dụng"
        affected.update(stale)
        reason = f"{hole} · {reason}"
        if stale:
            reason += " · " + ", ".join(sorted(stale))
        rows.append(finding(sample, "geo_sample", status, reason,
                            "Chủ trì địa kỹ thuật" if status == "pass" else "Phòng thí nghiệm và chủ trì địa kỹ thuật",
                            hole=hole, indicator=indicator, layer=log.get("layer"), collar_m=log.get("collar_m"),
                            from_m=specimen.get("from_m"), to_m=specimen.get("to_m"),
                            sample_source=references(records), log_source=references(layers),
                            reports=references(lab), usage=references(used), affected_tables=", ".join(sorted(stale)),
                            previous_report=old.get("report_id"), previous_issue=old.get("issue"),
                            previous_value=old.get("value"), previous_unit=old.get("unit"),
                            previous_method=old.get("method"), previous_condition=old.get("condition"),
                            current_report=new.get("report_id"), current_issue=new.get("issue"),
                            current_value=new.get("value"), unit=new.get("unit"), method=new.get("method"),
                            condition=new.get("condition"), delta=float(delta) if delta is not None else None))
    return pack(rows, duplicate_codes=sum(n > 1 for n in ids.values()), affected_tables=len(affected),
                changed_results=changes)


def _day(value):
    if isinstance(value, str) and len(value) == 10:
        try:
            d = date.fromisoformat(value)
            if d.isoformat() == value:
                return d
        except ValueError:
            pass
    return None


def finishes(data):
    sources = [groups(data[k], "level", "room_id", "surface", "item")
               for k in ("finishes", "drawings", "approvals", "measurements")]
    rows, area, pieces = [], Decimal(0), 0
    for key in sorted(set().union(*sources)):
        groups_for_item = [s.get(key, []) for s in sources]
        spec, drawing, approval, measurement = map(single, groups_for_item)
        records = [r for group in groups_for_item for r in group]
        start, end, cutoff = (_day(approval.get("valid_from")), _day(approval.get("valid_until")),
                              _day(spec.get("as_of")))
        qty, unit = number(measurement.get("quantity")), measurement.get("unit")
        status, recipient = "unknown", "Chủ trì nội thất"
        if not all((spec, drawing, approval, measurement)):
            reason = "Thiếu hoặc trùng nguồn phòng, bề mặt và hạng mục"
        elif (not text(spec.get("issue")) or any(r.get("issue") != spec["issue"] for r in records)
              or not text(drawing.get("sheet")) or not text(approval.get("ticket"))):
            reason = "Thiếu tờ, phiếu hoặc khác lần phát hành"
        elif any(not text(r.get(k)) for k in ("sample_id", "material") for r in (spec, drawing, approval)):
            reason = "Thiếu mã mẫu hoặc vật liệu"
        elif any(r[k] != spec[k] for k in ("material", "sample_id") for r in (drawing, approval)):
            status = "fail"
            reason = (f'Khác vật liệu hoặc mã mẫu · {drawing["sheet"]} {drawing["material"]}'
                      f' · Bảng {spec["material"]} · Phiếu {approval["material"]}')
        elif (number(spec.get("thickness_mm")) is None or number(spec["thickness_mm"]) <= 0
              or any(number(r.get("thickness_mm")) != number(spec["thickness_mm"]) for r in (drawing, approval))):
            reason = "Kiểm chiều dày theo mm"
        elif (not all((start, end, cutoff)) or not start <= cutoff <= end
              or approval.get("status") != "approved"):
            reason = "Phiếu mẫu chưa có hiệu lực tại ngày chốt, xin xác nhận lại"
        elif (qty is None or qty < 0 or unit not in ("m²", "cái") or unit != spec.get("unit")
              or unit == "cái" and int(qty) != qty):
            reason = "Thiếu số đo hoặc sai đơn vị, đề nghị đo lại"
        elif not no(spec.get("needs_mep")) and not (yes(spec.get("needs_mep")) and yes(measurement.get("mep_confirmed"))):
            reason, recipient = "Xác minh thiết bị và đầu chờ", "Cơ điện và chủ trì nội thất"
        else:
            status, reason, recipient = "pass", "Đủ căn cứ trình danh mục", "Chủ trì nội thất và mua sắm"
            if unit == "m²":
                area += qty
            else:
                pieces += int(qty)
        rows.append(finding(key[3], "finish_item", status, f"{key[1]} · {key[2]} · {reason}", recipient,
                            level=key[0], room=key[1],
                            surface=key[2], sources=references(records), sheet=drawing.get("sheet"),
                            approval=approval.get("ticket"), issue=spec.get("issue"), as_of=spec.get("as_of"),
                            valid_until=approval.get("valid_until"), material=spec.get("material"),
                            drawn=drawing.get("material"), approved=approval.get("material"),
                            sample=spec.get("sample_id"), drawn_sample=drawing.get("sample_id"),
                            approved_sample=approval.get("sample_id"), thickness_mm=spec.get("thickness_mm"),
                            planned=spec.get("plan_qty"), measured=measurement.get("quantity"), unit=unit))
    return pack(rows, ready_m2=float(area), ready_pieces=pieces,
                on_hold=sum(r["outcome"] != "pass" for r in rows))


def _room_links(changes, old, current):
    links, used_old, used_new = [], Counter(), Counter()
    for change in changes:
        level = change.get("level")
        check(text(level), "DESIGN_CHANGE_LEVEL")
        groups_of_rooms = []
        for field, index in (("from_rooms", used_old), ("to_rooms", used_new)):
            codes = change.get(field)
            check(isinstance(codes, list) and 1 <= len(codes) <= 50 and all(text(c) for c in codes),
                  "DESIGN_CHANGE_CODES")
            keys = [(level, code) for code in codes]
            index.update(keys)
            groups_of_rooms.append(keys)
        links.append((*groups_of_rooms, change))
    remaining = (set(old) - used_old.keys()) | (set(current) - used_new.keys())
    for key in sorted(remaining):
        before = [key] if key in old and key not in used_old else []
        after = [key] if key in current and key not in used_new else []
        links.append((before, after, {}))
    for before, after, change in links:
        ambiguous = any(used_old[k] > 1 for k in before) or any(used_new[k] > 1 for k in after)
        yield before, after, change, ambiguous


def _area_ok(r):
    area = number(r.get("area_m2"))
    return area is not None and area >= 0 and text(r.get("method"))


def rooms(data):
    keys = ("level", "room_id")
    brief = groups(data["brief"], *keys)
    schedule = groups(data["room_schedule"], *keys)
    plans = data["plans"]
    check(all(r.get("phase") in ("before", "after") for r in plans), "DESIGN_PLAN_PHASE")
    old, current = [groups([r for r in plans if r["phase"] == phase], *keys) for phase in ("before", "after")]
    recipient = "Chủ trì kiến trúc"
    rows, changed, stale, deltas = [], 0, 0, []
    for before, after, change, ambiguous in _room_links(data["changes"], old, current):
        prior = [single(old.get(k, [])) for k in before]
        latest = [single(current.get(k, [])) for k in after]
        targets = [single(brief.get(k, [])) for k in after]
        listed = [single(schedule.get(k, [])) for k in after]
        drawings = prior + latest
        records = drawings + targets + listed
        refs = [r for index, linked in ((old, before), (current, after), (brief, after), (schedule, after))
                for key in linked for r in index.get(key, [])]
        status, delta, required, measured = "unknown", None, None, None
        old_codes, new_codes = [[k[1] for k in link] for link in (before, after)]
        prior_use = [r.get("purpose") for r in prior]
        uses = [r.get("purpose") for r in latest]
        if ambiguous or not before or not after or not all(records):
            reason = "Thiếu hoặc trùng phòng, tờ, nhiệm vụ, bảng phòng hoặc ánh xạ tách gộp"
        elif (not all(text(r.get("issue")) and text(r.get("purpose")) for r in records)
              or not all(text(r.get("sheet")) for r in drawings)
              or any(r["issue"] != latest[0]["issue"] for r in latest + targets + listed)
              or any(r["issue"] != prior[0]["issue"] for r in prior)
              or prior[0]["issue"] == latest[0]["issue"]):
            reason = "Kiểm tờ, công năng và lần phát hành của từng nguồn"
        elif (not all(yes(r.get("closed")) for r in drawings) or not all(_area_ok(r) for r in records)
              or any(r["method"] != latest[0]["method"] for r in records)):
            reason = "Thiếu diện tích, ranh phòng hở hoặc khác cách đo"
        else:
            required = sum(number(r["area_m2"]) for r in targets)
            measured = sum(number(r["area_m2"]) for r in latest)
            delta = measured - sum(number(r["area_m2"]) for r in prior)
            differences = (before != after or prior_use != uses or delta != 0)
            changed += int(differences)
            if (differences or change) and (not yes(change.get("confirmed")) or not text(change.get("ticket"))
                    or change.get("from_issue") != prior[0]["issue"] or change.get("to_issue") != latest[0]["issue"]):
                reason = "Chờ xác nhận phiếu thay đổi đúng lần phát hành"
            elif any(r["purpose"] != actual["purpose"] or number(r["area_m2"]) != number(actual["area_m2"])
                     for expected, actual, entry in zip(targets, latest, listed) for r in (expected, entry)):
                status, reason = "fail", "Khác công năng hoặc diện tích ở từng phòng, kiểm nhiệm vụ và bảng phòng"
            else:
                status, reason = "pass", "Khớp phòng và diện tích theo cùng cách đo"
        deltas.append(delta)
        if delta is not None:
            reason += f" · {', '.join(new_codes)} · Chênh {delta.normalize():+f} m²"
        rows.append(finding(", ".join(old_codes or new_codes), "room_change", status, reason,
                            recipient if status != "pass" else "Kiến trúc, nội thất và cơ điện",
                            level=(before or after)[0][0], old_rooms=", ".join(old_codes), new_rooms=", ".join(new_codes),
                            old_use=", ".join(v for v in prior_use if text(v)),
                            new_use=", ".join(v for v in uses if text(v)),
                            ticket=change.get("ticket"), change_source=change.get("_ref"),
                            sources=references(refs), sheets=", ".join(r["sheet"] for r in drawings if text(r.get("sheet"))),
                            required_m2=float(required) if required is not None else None,
                            measured_m2=float(measured) if measured is not None else None,
                            delta_m2=float(delta) if delta is not None else None,
                            brief_delta_m2=float(measured - required) if required is not None else None))
    for key in sorted((set(schedule) | set(brief)) - set(current)):
        is_stale = key in old and key in schedule
        stale += int(is_stale)
        rows.append(finding(key[1], "room_stale" if is_stale else "room_missing",
                            "fail" if is_stale else "unknown",
                            "Mã phòng cũ còn sót trong bảng phòng" if is_stale else "Chưa ghép được với mặt bằng mới",
                            recipient, level=key[0], sources=references(schedule.get(key, []) + brief.get(key, []))))
    summary = dict(changes=changed, stale_codes=stale)
    if deltas and None not in deltas:
        summary["delta_m2"] = float(sum(deltas))
    return pack(rows, **summary)
