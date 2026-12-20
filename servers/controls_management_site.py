"""Review competing use of areas and machines. A review never grants work permission."""
from collections import Counter
from itertools import combinations

from servers import trade_shift_review
from servers.commercial_sources import day, instant, label, quantity, select
from servers.storage import check, valid_id


LINKS = {"production": ("site_output_reconcile", "site-output-v1"),
         "tools": ("site_transfer_reconcile", "site-transfer-tools-v1"),
         "hse": ("site_evidence_review", "site-evidence-hse-v1"),
         "machine": ("equipment_shift_review", "equipment-shift-v1")}
SLOT = ("slot_id", "task_id", "crew_id", "area", "unit", "drawing_id", "drawing_revision")


def _linked(p, ctx):
    """Replay the original packets using their own trace-aware workers, never user-supplied totals."""
    seen = set()
    holds = set()
    p.data["linked"] = []
    links = list(p.series("links", {}, key=("source_id",), labels=("kind", "scope", "area", "shift"),
                          dates=("work_day",)))
    check(len(links) <= 32, "SPLIT_SHIFT_LINKS")
    for link in links:
        key, kind = link["source_id"], link["kind"]
        if kind not in LINKS:
            p.note(link, "links", "unknown", "Loại sổ bàn giao chưa hỗ trợ.")
            continue
        name, profile = LINKS[kind]
        try:
            valid_id(key)
            doc = ctx.json(key)
            if not isinstance(doc, dict) or doc.get("profile") != profile:
                raise ValueError("SHIFT_LINK_PROFILE")
            if kind == "hse" and doc.get("emergency_active") is True:
                return None
            if (doc.get("work_day") != link["work_day"] or doc.get("shift") != link["shift"]
                    or doc.get("scope") != link["scope"] or doc.get("areas") != [link["area"]]
                    or doc.get("as_of") != p.cutoff.date().isoformat()
                    or doc.get("work_day") > p.raw["work_day"]):
                raise ValueError("SHIFT_LINK_SCOPE")
            result = trade_shift_review.review(name, {"source_id": key}, ctx)
        except ValueError:
            p.note(link, "links", "unknown", "Chưa khớp sổ nguồn, khu vực, ca hoặc ngày chốt.", source_id=key)
            continue
        identity = (kind, link["area"], link["shift"], link["work_day"], doc.get("machine_id"), doc["role_id"])
        if identity in seen:
            p.note(link, "links", "fail", "Hai bản trích cùng ca và phạm vi. Chọn lại nguồn.", source_id=key)
            continue
        seen.add(identity)
        summary, data = result["summary"], result["data"]
        pending = [r for r in result["rows"] if r["outcome"] in ("warning", "unknown", "fail")]
        extra = {}
        if kind == "production":
            extra = select(data, "blockers", "next_shift", "qa_queue")
        elif kind == "hse":
            extra["observations"] = [r["case_id"] for r in data["cases"] if r["state"] == "CHO"]
        elif kind == "tools":
            extra["tools"] = [r["tool_id"] for r in data["tools"] if r["state"] == "CHO"]
        else:
            extra["machine_id"] = doc["machine_id"]
        line = dict(**select(link, "area", "shift", "work_day", "source_id", "kind"), **extra,
                    pending_rows=len(pending), summary=summary)
        p.data["linked"].append(line)
        if pending or extra.get("next_shift"):
            holds.add(link["area"])
        p.note(link, "linked_shift", "warning" if pending else "info",
               "Ca nguồn có việc chờ, chuyển đúng người nhận." if pending else "Đã đối chiếu sổ ca nguồn.",
               **select(line, "source_id", "kind", "area", "pending_rows"))
        for item in pending:
            p.note(link, "source_pending", item["outcome"], item["detail"], source_id=key,
                   source_rule=item["rule"], source_subject=item["subject"], recipient=item.get("recipient"))
        for item in extra.get("next_shift", []):
            p.note(link, "remaining_work", "warning", "Còn khối lượng của ca trước, chuyển chỉ huy trưởng rà.",
                   source_id=key, **item)
    return holds


def _emergency(p):
    p.rows.clear()
    p.data.clear()
    contact = p.raw.get("emergency_contact")
    p.note(p.raw, "emergency", "fail", "Dừng tổng hợp thông thường. Chuyển đầu mối khẩn cấp tại dự án.",
           recipient=contact if label(contact) else "Đầu mối khẩn cấp của dự án")
    return p.finish("Đầu mối khẩn cấp tiếp nhận theo quy trình dự án.", emergency_blocked=True,
                    conflicts=None, missing_handovers=None, independent=None)


def _collisions(p, slots, intervals):
    conflicts, affected = [], set()
    for left, right in combinations(intervals, 2):
        a, b = intervals[left]
        c, d = intervals[right]
        if max(a, c) >= min(b, d):
            continue
        first, second = slots[left], slots[right]
        common = {k: first[k] for k in ("area", "machine_id", "crew_id")
                  if first.get(k) and first[k] == second.get(k)}
        if common:
            entry = dict(first_slot=left, second_slot=right, resources=common,
                         start=max(a, c).isoformat(), end=min(b, d).isoformat())
            conflicts.append(entry)
            affected.update((left, right))
            p.note(first, "conflict", "fail", "Hai đăng ký trùng thời gian sử dụng nguồn lực.",
                   **entry, recipient=first["owner"], other_recipient=second["owner"])
    p.data["conflicts"] = conflicts
    return affected


def _match(p, slots, rule, scope, **kwargs):
    found = {}
    for row in p.series(rule, scope, key=("slot_id",), labels=SLOT, **kwargs):
        key = row["slot_id"]
        if key not in slots or select(row, *SLOT) != select(slots[key], *SLOT):
            p.note(row, rule, "fail", "Sai dòng việc, tổ, khu vực, đơn vị hoặc lần sửa bản vẽ.", slot_id=key)
            continue
        found[key] = row
    return found


def site(p, ctx):
    raw = p.raw
    check(type(raw.get("emergency_active")) is bool, "SHIFT_ALERT_STATUS")
    if raw["emergency_active"]:
        return _emergency(p)
    check(label(raw.get("shift")) and day(raw.get("work_day")), "SHIFT_DATE")
    start, end = instant(raw.get("start")), instant(raw.get("end"))
    check(start and end and start < end and start.date() == day(raw["work_day"]), "SHIFT_INTERVAL")
    held_areas = _linked(p, ctx)
    if held_areas is None:
        return _emergency(p)
    scope = select(raw, "shift", "work_day")
    slots, intervals = {}, {}
    for row in p.series("slots", scope, key=("slot_id",), labels=(*SLOT, "owner")):
        key = row["slot_id"]
        left, right = instant(row.get("start")), instant(row.get("end"))
        if (not left or not right or not start <= left < right <= end
                or "machine_id" not in row or row["machine_id"] is not None and not label(row["machine_id"])):
            p.note(row, "slots", "unknown", "Rà khung giờ và mã máy. Ghi null nếu không đăng ký máy.", slot_id=key)
            continue
        slots[key], intervals[key] = row, (left, right)
    check(len(slots) <= 128, "SPLIT_SHIFT_SLOTS")
    if not slots:
        p.note(raw, "slots", "unknown", "Cần lịch và đăng ký việc trong ca.")
    conflict = _collisions(p, slots, intervals)
    handovers = _match(p, slots, "handovers", scope, flags=("confirmed",))
    logs = _match(p, slots, "logs", scope, qty=("reported",), optional_qty=("accepted",))
    records = Counter(r["record_id"] for r in logs.values() if label(r.get("record_id")))
    missing, independent = 0, 0
    p.data["slots"] = []
    for key, slot in slots.items():
        handover, log = handovers.get(key), logs.get(key)
        confirmed = bool(handover and handover["confirmed"] and label(handover.get("receiver"))
                         and handover["date"] <= raw["work_day"])
        if not confirmed:
            missing += 1
            p.note(slot, "handover_missing", "unknown", "Cần phiếu giao mặt bằng và người nhận xác nhận.",
                   slot_id=key, recipient=slot["owner"])
        reported = log and log["reported"]
        record = log and log.get("record_id")
        accepted = quantity(log.get("accepted"), "logs, cột accepted") if log else None
        if label(record) and records[record] > 1:
            p.note(slot, "record_duplicate", "fail", "Biên bản dùng cho nhiều dòng. Cần bảng phân bổ.",
                   slot_id=key, record_id=record)
            accepted = None
        elif not log or not label(record) or accepted is None or accepted > reported:
            accepted = None
            p.note(slot, "output_check", "unknown", "Tách lượng tổ báo, chuyển QA/QC rà nhật ký và biên bản.",
                   slot_id=key, reported=reported, unit=slot["unit"])
        ready = (confirmed and key not in conflict and slot["area"] not in held_areas
                 and not p.blocked.intersection(("slots", "links")))
        independent += int(ready)
        line = dict(**select(slot, *SLOT, "owner", "machine_id", "start", "end"), handover_confirmed=confirmed,
                    handover_ref=handover and handover["ref"], log_ref=log and log["ref"],
                    record_id=record if label(record) else None, reported=reported, accepted=accepted,
                    independent=ready)
        p.data["slots"].append(line)
        p.note(slot, "shift_slot", "info" if ready else "warning",
               "Trình xem xét độc lập, chưa cấp phép." if ready else "Giữ chờ chỉ huy trưởng rà điều kiện.", **line)
    return p.finish("Đội trưởng, kỹ sư hiện trường và QA/QC kiểm trước khi trình chỉ huy trưởng.",
                    emergency_blocked=False, conflicts=len(p.data["conflicts"]) if "slots" not in p.blocked else None,
                    missing_handovers=missing if slots else None, independent=independent if slots else None,
                    linked_sources=len(p.data["linked"]), held_areas=len(held_areas))
