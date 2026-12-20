"""R01–04 · Source-based field handoffs. Local time is explicit. No operational decisions."""
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
import re

from servers.storage import check, encode, valid_id


_TABLES = {
    "R01": {"shifts", "labor", "transfers", "breaks"},
    "R02": {"shifts", "issues", "diary", "inspections"},
    "R03": {"samples", "tests", "citations"},
    "R04": {"shifts", "labor", "transfers", "briefings", "handoffs"},
}
_OWNER = {
    "R01": "Đội trưởng hai tổ và kỹ sư thi công",
    "R02": "Quản lý hồ sơ, chủ trì thiết kế và chỉ huy trưởng",
    "R03": "Phòng thí nghiệm, trưởng QA/QC và tư vấn giám sát",
    "R04": "Cán bộ HSE và đội trưởng",
}


def _text(value):
    return type(value) is str and 0 < len(value) <= 128 and value.isprintable() and value == value.strip()


def _has(row, *fields):
    return all(_text(row.get(k)) for k in fields)


def _stamp(value):
    if _text(value) and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:00\+07:00", value):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            pass
    return None


def _seen(row, field, header):
    return _stamp(row.get(field)) is not None and row[field][:10] <= header["as_of"]


def _numeric(value):
    return type(value) in (float, int) and 0 <= value <= 10**12


def _num(d):
    return int(d) if int(d) == d else float(d)


def _minutes(start, end):
    return int((_stamp(end) - _stamp(start)).total_seconds() // 60)


def _group(rows, *keys):
    grouped = defaultdict(list)
    for r in rows:
        grouped[tuple(r.get(k) if _text(r.get(k)) else "" for k in keys)].append(r)
    return grouped


def _prepare(code, header, tables):
    check(code in _TABLES and set(tables) == _TABLES[code], "FIELD_TABLES")
    result, repeated = {}, 0
    for table, records in tables.items():
        check(isinstance(records, list) and all(isinstance(r, dict) for r in records), "FIELD_ROWS")
        index, ids = {}, set()
        for row in records:
            valid_id(row.get("id"))
            check(row["id"] not in ids, "FIELD_DUPLICATE_ID")
            ids.add(row["id"])
            check(not {"name", "phone", "full_name", "person_name", "face_id", "biometrics"}.intersection(row),
                  "FIELD_ANONYMOUS_IDS_ONLY")
            if table in ("labor", "transfers", "breaks", "briefings", "handoffs"):
                check(_text(row.get("person_id")) and re.fullmatch(r"P-?[0-9]+", row["person_id"]),
                      "FIELD_ANONYMOUS_IDS_ONLY")
            scope_ok = all(row.get(k, header[k]) == header[k] for k in ("project", "scope"))
            check(all(not k.startswith("_") for k in row), "FIELD_RESERVED_COLUMN")
            key = row.get("ref") if _text(row.get("ref")) else row["id"]
            index.setdefault(key, []).append((row, scope_ok))
        result[table] = []
        for copies in index.values():
            originals = {encode({k: v for k, v in r.items() if k != "id"}) for r, _ in copies}
            if len(originals) == 1:
                repeated += len(copies) - 1
                row, ok = copies[0]
                result[table].append(dict(row, _ok=ok, _links=[[table, r["id"]] for r, _ in copies]))
            else:
                result[table].extend(dict(row, _ok=False, _links=[[table, row["id"]]]) for row, _ in copies)
    return result, repeated


def _note(code, subject, rule, sources, issues, detail, **fields):
    links = list(dict.fromkeys(tuple(pair) for r in sources for pair in r["_links"]))
    check(0 < len(links) <= 500, "SPLIT_FIELD_EVIDENCE")
    return dict(subject=subject, rule=rule, outcome="unknown" if issues else "pass",
                detail=" ".join(dict.fromkeys(issues)) if issues else detail,
                recipient=_OWNER[code], links=[list(pair) for pair in links], **fields)


def _shifts(tables, header):
    shifts = {}
    for shift in tables.get("shifts", []):
        check(shift["_ok"] and _stamp(shift.get("start")) and _seen(shift, "end", header)
              and 0 < _minutes(shift["start"], shift["end"]) <= 1440, "FIELD_SHIFT_WINDOW")
        shifts[shift["id"]] = shift
    return shifts


def _inside(r, shift):
    return (shift and _stamp(r.get("start")) and _stamp(r.get("end"))
            and shift["start"] <= r["start"] < r["end"] <= shift["end"])


def _work_intervals(tables, shifts):
    groups = _group(tables["labor"], "person_id", "shift")
    bad, overlaps = set(), defaultdict(dict)
    active = defaultdict(list)
    for key, work in groups.items():
        for r in work:
            if not r["_ok"] or not _has(r, "crew", "front", "ref") or not _inside(r, shifts.get(key[1])):
                bad.add(key)
            else:
                active[key[0]].append(r)
    for person, work in active.items():
        prior = None
        for r in sorted(work, key=lambda x: x["start"]):
            if prior and r["start"] < prior["end"]:
                overlaps[person, r["shift"]][prior["id"]] = prior
                overlaps[person, prior["shift"]][r["id"]] = r
            if prior is None or prior["end"] < r["end"]:
                prior = r
    return groups, bad, overlaps


def _move_matches(row, origin, target, header):
    return (row["_ok"] and _has(row, "ref") and row.get("confirmed") is True
            and _stamp(row.get("at")) and _seen(row, "received_at", header)
            and origin["end"] <= row["at"] <= target["start"] and row["at"] <= row["received_at"]
            and (row.get("from_crew"), row.get("from_front")) == (origin["crew"], origin["front"])
            and (row.get("to_crew"), row.get("to_front")) == (target["crew"], target["front"]))


def _movement(tables, shifts, header):
    groups, bad, overlaps = _work_intervals(tables, shifts)
    moves = _group(tables["transfers"], "person_id", "shift")
    rests = _group(tables.get("breaks", []), "person_id", "shift")
    for person, shift in sorted(groups.keys() | moves.keys() | rests.keys()):
        key = person, shift
        window = shifts.get(shift)
        work, transfer, breaks = groups[key], moves[key], rests[key]
        issues, gaps, transitions = [], [], []
        minutes = None
        if not work or key in bad:
            issues.append("Kiểm ca, giờ, mũi và chứng từ của từng tổ.")
        elif key in overlaps:
            issues.append("Giờ công chồng nhau, kể cả giữa hai ca. Tạm tách nhóm giờ của người này.")
        else:
            work.sort(key=lambda r: r["start"])
            minutes = sum(_minutes(r["start"], r["end"]) for r in work)
            taken, consumed = set(), set()
            for a, b in zip(work, work[1:]):
                changed = (a["crew"], a["front"]) != (b["crew"], b["front"])
                refs = [r for r in transfer if _move_matches(r, a, b, header)] if changed else []
                move = refs[0] if len(refs) == 1 else None
                if changed:
                    if not move:
                        issues.append("Thiếu hoặc trùng phiếu chuyển đúng hai tổ, mũi và thời điểm.")
                    else:
                        taken.add(move["id"])
                        transitions.append(move)
                cursor = a["end"]
                matches = [r for r in breaks if r["_ok"] and r.get("confirmed") is True
                           and _has(r, "ref") and r.get("transfer_ref") == (move["ref"] if move else None)
                           and (move or not changed) and _inside(r, window)
                           and cursor <= r["start"] < r["end"] <= b["start"]
                           and _seen(r, "received_at", header) and r["received_at"] >= r["end"]]
                for rest in sorted(matches, key=lambda r: r["start"]):
                    if rest["start"] < cursor:
                        issues.append("Các phiếu nghỉ chồng giờ.")
                        continue
                    if cursor < rest["start"]:
                        gaps.append(dict(start=cursor, end=rest["start"]))
                    cursor = rest["end"]
                    consumed.add(rest["id"])
                if cursor < b["start"]:
                    gaps.append(dict(start=cursor, end=b["start"]))
            if len(taken) != len(transfer) or len(consumed) != len(breaks):
                issues.append("Có phiếu chuyển hoặc nghỉ chưa ghép đúng hai khoảng công.")
        if gaps and "breaks" in tables:
            issues.append("Còn khoảng chờ giải trình, chưa phân bổ giờ.")
        sources = [*work, *transfer, *breaks] + ([window] if window else [])
        if key in overlaps:
            sources.extend(overlaps[key].values())
        yield key, sources, issues, minutes, gaps, transitions, key in overlaps


def _hours(header, t, shifts):
    rows, people, teams = [], [], Counter()
    for (pid, shift), sources, issues, minutes, gaps, transfers, conflict in _movement(t, shifts, header):
        work = [r for r in sources if r["_links"][0][0] == "labor"]
        counts = Counter()
        if minutes is not None:
            for r in work:
                counts[r["crew"]] += _minutes(r["start"], r["end"])
            teams.update(counts)
        gap = sum(_minutes(r["start"], r["end"]) for r in gaps)
        late = sum(1 for r in sources if _seen(r, "received_at", header) and shift in shifts
                   and r["received_at"] > shifts[shift]["end"])
        item = dict(person_id=pid, shift=shift, known_minutes=minutes, overlap=conflict,
                    known_hours=minutes/60 if minutes is not None else None, by_crew_minutes=dict(counts),
                    transfers=[r["ref"] for r in transfers], unexplained_minutes=gap, gaps=gaps, late_documents=late)
        people.append(item)
        rows.append(_note("R01", pid + "." + shift, "crew_hours", sources, issues,
                          "Đã đối chiếu các khoảng công và căn cứ chuyển tổ.", **item))
    summary = dict(known_person_hours=sum(teams.values())/60, known_person_minutes=sum(teams.values()),
                   transfer_hours=sum(p["known_minutes"] or 0 for p in people if p["transfers"])/60,
                   unexplained_minutes=sum(p["unexplained_minutes"] for p in people),
                   labor_overlaps=sum(p["overlap"] for p in people),
                   late_documents=sum(p["late_documents"] for p in people))
    return rows, summary, dict(people=people, crew_minutes=dict(teams))


def _roster(header, t, shifts):
    rows, sessions, moves = [], [], []
    briefings = _group(t["briefings"], "shift")
    attendance = _group(t["labor"], "shift")
    handoffs = _group(t["handoffs"], "person_id", "shift")
    processed = set()
    for (pid, sid), evidence, issues, _, _, transfers, _ in _movement(t, shifts, header):
        records = handoffs[pid, sid]
        processed.add((pid, sid))
        if not transfers and not issues and not records:
            continue
        for a in transfers:
            matched = [r for r in records if r["_ok"] and r.get("transfer_ref") == a["ref"]
                       and (r.get("crew"), r.get("front")) == (a["to_crew"], a["to_front"])
                       and r.get("topic") == shifts[sid].get("topic") and _has(r, "topic", "ref")
                       and r.get("confirmed") is True and _seen(r, "at", header)
                       and a["at"] <= r["at"] < shifts[sid]["end"]
                       and any(w.get("crew") == a["to_crew"] and w.get("front") == a["to_front"]
                               and w["start"] <= r["at"] < w["end"] for w in evidence
                               if w["_links"][0][0] == "labor")]
            if len(matched) != 1:
                issues.append("Đối chiếu chứng từ tại mũi nhận theo thời điểm người này chuyển tổ.")
        if len(records) != len(transfers):
            issues.append("Số căn cứ của tổ nhận chưa khớp số lần chuyển.")
        move = dict(person_id=pid, shift=sid, transferred=[r["ref"] for r in transfers], pending=bool(issues))
        moves.append(move)
        rows.append(_note("R04", pid + "." + sid, "move_evidence", [*evidence, *records], issues,
                          "Đã nối phiếu chuyển và căn cứ của tổ nhận theo thời điểm.", **move))
    for key, records in handoffs.items():
        if key not in processed and records:
            rows.append(_note("R04", records[0]["id"], "orphan_handoff", records,
                              ["Chưa có giờ công tương ứng với căn cứ của tổ nhận."], ""))
    for sid in sorted({*shifts, *(k[0] for k in briefings), *(k[0] for k in attendance)}):
        session = shifts.get(sid)
        logs, labor = briefings[sid,], attendance[sid,]
        evidence = [*logs, *labor] + ([session] if session else [])
        issues, people, listed = [], {}, {}
        if (not session or not _stamp(session.get("briefing_at")) or not _has(session, "topic")
                or not session["start"] <= session["briefing_at"] < session["end"]):
            issues.append("Thiếu ca, chủ đề hoặc giờ phổ biến.")
        else:
            for r in logs:
                if (not r["_ok"] or not _has(r, "ref", "front", "crew") or r.get("at") != session["briefing_at"]
                        or r.get("topic") != session["topic"] or r["person_id"] in listed):
                    issues.append("Dòng dự phổ biến trùng người, sai giờ, thiếu nguồn hoặc khác chủ đề.")
                else:
                    listed[r["person_id"]] = (r["crew"], r["front"])
            for r in labor:
                if r["_ok"] and _inside(r, session) and r["start"] <= session["briefing_at"] < r["end"]:
                    if r["person_id"] in people or not _has(r, "crew", "front", "ref"):
                        issues.append("Bảng công tại giờ phổ biến có dòng chồng hoặc thiếu mũi.")
                    else:
                        people[r["person_id"]] = (r["crew"], r["front"])
            if not listed or not people:
                issues.append("Thiếu danh sách dự hoặc bảng công tại giờ phổ biến.")
        common = listed.keys() & people.keys()
        wrong = sorted(k for k in common if people[k] != listed[k])
        a, b = sorted(listed.keys() - people.keys()), sorted(people.keys() - listed.keys())
        later = sorted({r["person_id"] for r in labor} - people.keys())
        if a or b or wrong or later:
            issues.append("Kiểm mã chỉ có ở một bên, người khác mũi hoặc vào sau giờ phổ biến.")
        item = dict(shift=sid, raw_briefings=sum(len(r["_links"]) for r in logs), briefed=len(listed),
                    present=len(people), common=len(common) - len(wrong), only_briefed=a, only_present=b,
                    different_front=wrong, other_times=later)
        sessions.append(item)
        rows.append(_note("R04", sid or evidence[0]["id"], "briefing_match", evidence, issues,
                          "Hai danh sách khớp mã, tổ và mũi tại thời điểm đối chiếu.", **item))
    summary = {key: sum(s[key] for s in sessions) for key in ("raw_briefings", "briefed", "present", "common")}
    summary.update(transfer_checks=len(moves), transfer_pending=sum(x["pending"] for x in moves))
    return rows, summary, dict(sessions=sessions, moves=moves)


_POSITION = ("wbs", "level", "front", "opening", "sheet")
_WORK_SLOT = (*_POSITION, "shift", "crew", "start", "end")


def _drawing(timeline, header):
    """Keep receipt and effective timestamps distinct. Never infer the latter from the former."""
    entries = sorted(timeline, key=lambda r: str(r.get("received_at")))
    valid, previous = True, None
    for row in entries:
        valid = valid and (row["_ok"] and _has(row, *_POSITION, "issue", "ref", "authorization")
                            and _seen(row, "received_at", header) and _seen(row, "confirmed_at", header)
                            and _stamp(row.get("effective_at")) is not None
                            and row["received_at"] <= row["confirmed_at"]
                            and row["received_at"] <= row["effective_at"]
                            and row.get("confirmed") is True
                            and _numeric(row.get("width")) and row.get("width_unit") == "mm"
                            and row.get("replaces") == (previous["issue"] if previous else None)
                            and (not previous or previous["effective_at"] < row["effective_at"]))
        previous = row
    return entries, valid and len({r["issue"] for r in entries}) == len(entries)


def _record(work, records, header, quantity):
    if not records:
        return Decimal(0), Decimal(0), False
    previous, doc, accepted = None, Decimal(0), Decimal(0)
    revisions = set()
    for r in sorted(records, key=lambda r: str(r.get("received_at"))):
        if (not r["_ok"] or not _has(r, "ref", "record", "revision", "line")
                or r.get("confirmed") is not True or r.get("unit") != work["unit"]
                or any(r.get(k) != work[k] for k in (*_POSITION, "issue", "shift"))
                or not _numeric(r.get("documented")) or not _numeric(r.get("accepted"))
                or not _stamp(r.get("at")) or not _seen(r, "received_at", header)
                or not work["end"] <= r["at"] <= r["received_at"]
                or r.get("replaces") != (previous["ref"] if previous else None)
                or (previous and (not _has(r, "authorization") or r["received_at"] <= previous["received_at"]))
                or (r["record"], r["revision"], r["line"]) in revisions):
            return None, None, True
        doc, accepted = Decimal(str(r["documented"])), Decimal(str(r["accepted"]))
        if not 0 <= accepted <= doc <= quantity:
            return None, None, True
        revisions.add((r["record"], r["revision"], r["line"]))
        previous = r
    return doc, accepted, False


def _diary(header, t, shifts):
    notes, work, changes = [], [], []
    dates = _group(t["issues"], *_POSITION)
    # Identical imports with one ref have already been consolidated in _prepare.
    # Quantity, revision and drawing size are claims, not identities for separate work.
    slots = _group((r for r in t["diary"] if r["_ok"] and _has(r, *_WORK_SLOT, "ref")), *_WORK_SLOT)
    register = _group(t["inspections"], "work_id")
    physical = _group(t["inspections"], "record", "revision", "line")
    timelines = {}
    for key, sources in dates.items():
        entries, valid = _drawing(sources, header)
        timelines[key] = entries, valid
        for old, new in zip(entries, entries[1:]):
            comparable = (old.get("width_unit") == new.get("width_unit") == "mm"
                          and _numeric(old.get("width")) and _numeric(new.get("width"))
                          and _has(old, "issue") and new.get("replaces") == old["issue"])
            changes.append(dict(front=key[2], sheet=key[4], opening=key[3], previous=old.get("issue"),
                                issue=new.get("issue"), confirmed=bool(valid),
                                delta_mm=_num(Decimal(str(new["width"])) - Decimal(str(old["width"])))
                                if comparable else None))
    totals = Counter()
    blocked, pending = [], []
    for line in t["diary"]:
        key = tuple(line.get(k) if _text(line.get(k)) else "" for k in _POSITION)
        timeline, ok = timelines.get(key, ([], False))
        sid = line.get("shift")
        shift = shifts.get(sid) if _text(sid) else None
        records = register.pop((line["id"],), [])
        sources = [line, *timeline, *records] + ([shift] if shift else [])
        problems = []
        current = None
        if (not line["_ok"] or not _has(line, *_POSITION, "ref", "issue", "crew")
                or not _inside(line, shift) or not _numeric(line.get("width"))
                or line.get("width_unit") != "mm" or line.get("unit") != "m²"
                or not _numeric(line.get("quantity")) or not _numeric(line.get("rework"))
                or line["rework"] > line["quantity"]):
            problems.append("Thiếu hoặc sai vị trí, khoảng thi công, chứng từ, lượng mới, làm lại hoặc đơn vị.")
        elif not ok:
            problems.append("Cần xác nhận bản vẽ thay thế và giờ áp dụng đúng vị trí.")
        else:
            active = [d for d in timeline if d["effective_at"] <= line["start"]]
            current = active[-1] if active else None
            if current and current["confirmed_at"] > line["start"]:
                current = None
                problems.append("Bản vẽ được xác nhận sau giờ bắt đầu. Cần đối chiếu căn cứ áp dụng tại giờ làm.")
            elif any(line["start"] < d["effective_at"] < line["end"] for d in timeline):
                problems.append("Tách dòng thi công đi qua thời điểm đổi bản vẽ.")
            elif not current or current["issue"] != line["issue"] or current["width"] != line["width"]:
                problems.append("Bản vẽ hoặc kích thước khác căn cứ tại giờ thi công.")
        if line["_ok"] and _has(line, *_WORK_SLOT, "ref"):
            peers = slots[tuple(line[k] for k in _WORK_SLOT)]
            if len(peers) > 1:
                sources.extend(peers)
                problems.append("Nhiều phiếu cùng vị trí, tổ, ca và khoảng giờ. Cần tách rõ từng phần việc.")
        item = dict(work_id=line["id"], **{k: line.get(k) for k in (*_POSITION, "shift", "crew", "start", "end",
                                                                  "issue", "width", "width_unit", "unit")},
                    applicable_issue=current["issue"] if current else None, new_quantity=None, rework=None,
                    documented=None, accepted=None, awaiting_check=None, late_records=0)
        if problems:
            blocked.append(line["id"])
        else:
            rework = Decimal(str(line["rework"]))
            new = Decimal(str(line["quantity"])) - rework
            totals["new_quantity"] += new
            totals["rework"] += rework
            item.update(new_quantity=_num(new), rework=_num(rework))
            docs, accepted, hold = _record(line, records, header, new)
            if hold or any(len(physical[r["record"], r["revision"], r["line"]]) > 1 for r in records):
                problems.append("Biên bản sai lô, mã, số, thời điểm, lượng hoặc chưa rõ quan hệ thay thế.")
                pending.append(line["id"])
                totals["awaiting_check"] += new
                item["awaiting_check"] = _num(new)
            else:
                totals["documented"] += docs
                totals["accepted"] += accepted
                totals["awaiting_check"] += new - docs
                item.update(documented=_num(docs), accepted=_num(accepted), awaiting_check=_num(new-docs),
                            late_records=sum(r["received_at"] > shift["end"] for r in records))
        work.append(item)
        notes.append(_note("R02", line["id"], "drawing_at_work", sources, problems,
                           "Đã đối chiếu bản vẽ tại giờ làm. Phần chưa có biên bản được giữ riêng.", **item))
    for records in register.values():
        notes.append(_note("R02", records[0]["id"], "orphan_inspection", records,
                           ["Chưa nối được biên bản với dòng nhật ký."], ""))
    summary = {name + "_total": _num(totals[name]) for name in
               ("new_quantity", "rework", "documented", "accepted", "awaiting_check")}
    summary.update(unit="m²", held_rows=len(blocked), record_holds=len(pending),
                   late_records=sum(w["late_records"] for w in work))
    return notes, summary, dict(work=work, changes=changes, blocked=blocked, inspection_pending=pending)


_SAMPLE = ("sample_code", "batch", "lot", "level", "front", "indicator", "unit")


def _same_sample(row, sample):
    return (row["_ok"] and all(row.get(k) == sample[k] for k in _SAMPLE)
            and type(row.get("age_days")) is int and row["age_days"] == sample["age_days"])


def _test_history(sample, tests, header, unique):
    if (not sample["_ok"] or not _has(sample, *_SAMPLE, "itp", "itp_issue", "ref")
            or not _seen(sample, "sampled_at", header) or type(sample.get("age_days")) is not int
            or sample["age_days"] < 1 or not tests or not unique):
        return "Thiếu thông tin mẫu, đợt lấy, tuổi, chỉ tiêu, phiếu hoặc trùng mẫu."
    reports = set()
    previous = None
    for r in tests:
        if (not _same_sample(r, sample) or not _has(r, "report", "revision", "ref")
                or (r["report"], r["revision"]) in reports or not _numeric(r.get("value"))
                or not _seen(r, "tested_at", header) or not _seen(r, "received_at", header)
                or r["tested_at"] > r["received_at"] or
                (_stamp(r["tested_at"]).date() - _stamp(sample["sampled_at"]).date()).days != sample["age_days"]):
            return "Đối chiếu lại lô, vị trí, tuổi mẫu, chỉ tiêu, đơn vị, số và ngày phiếu."
        if previous is None:
            if r.get("replaces") or r.get("replaces_revision"):
                return "Thiếu phiếu gốc cần thay."
        elif (r.get("replaces") != previous["report"] or r.get("replaces_revision") != previous["revision"]
              or r.get("confirmed") is not True or not _has(r, "authorization")
              or not _seen(r, "confirmed_at", header) or r["received_at"] > r["confirmed_at"]
              or previous["received_at"] >= r["received_at"]
              or (previous.get("confirmed_at") and (not _stamp(previous["confirmed_at"])
                                                   or previous["confirmed_at"] > r["confirmed_at"]))):
            return "Thiếu căn cứ thay phiếu, sai lần sửa hoặc chưa xác nhận quyền dùng bản thay thế."
        reports.add((r["report"], r["revision"]))
        previous = r
    return None


def _citation(c, sample, test, header):
    if (not _same_sample(c, sample) or not _has(c, "record", "record_revision", "ref")
            or not _seen(c, "at", header)):
        return False
    # Both excerpts point to the same report, measurement, lot, ITP, and inspection record.
    dossier, site = c.get("dossier"), c.get("site")
    if not isinstance(dossier, dict) or not isinstance(site, dict):
        return False
    try:
        measure = site["measurement"]
        original = site["case"]
        record = site["record"]
        attachment = dict(id=test["report"], revision=test["revision"], scope=sample["lot"])
        request = dict(source=sample["itp"], revision=sample["itp_issue"], scope=sample["lot"], id=c["record"])
        matches = [r for r in dossier["draft"]["checks"] if r["rule"]["id"] == sample["indicator"]]
        return (dossier["source"] == sample["itp"] and dossier["revision"] == sample["itp_issue"]
                and dossier["scope"] == sample["lot"] and dossier["draft"]["request"] == request
                and attachment in dossier["draft"]["attachments"] and len(matches) == 1
                and matches[0]["rule"]["document"] == test["report"]
                and matches[0]["result"]["item"] == sample["indicator"]
                and matches[0]["result"]["document"] == test["report"]
                and matches[0]["result"]["unit"] == sample["unit"]
                and _numeric(matches[0]["result"]["value"]) and matches[0]["result"]["value"] == test["value"]
                and site["record_id"] == c["record"] and site["record_revision"] == c["record_revision"]
                and site["state"] == "DA_DOI_CHIEU" and original["material_lot"] == sample["lot"]
                and original["itp_item"] == sample["itp"] and original["itp_revision"] == sample["itp_issue"]
                and record["document_id"] == c["record"] and record["revision"] == c["record_revision"]
                and record["reviewed_at"] == c["at"] and record["kind"] == "record"
                and original["area"] == sample["level"] + "-" + header["scope"]
                and all(r[k] == original[k] for r in (measure, record)
                        for k in ("inspection_id", "round", "case_revision", "itp_item", "area"))
                and _seen(measure, "reviewed_at", header)
                and measure["document_id"] == test["report"] and measure["revision"] == test["revision"]
                and measure["material_lot"] == sample["lot"] and measure["kind"] == "measurement"
                and _numeric(measure["measurement"]["value"])
                and measure["measurement"] == dict(value=test["value"], unit=sample["unit"]))
    except (TypeError, KeyError, IndexError):
        return False


def _qa(header, t, shifts):
    tests = _group(t["tests"], "sample_id")
    citations = _group(t["citations"], "sample_id")
    samples = _group(t["samples"], "sample_code", "batch", "indicator")
    notes, history, affected = [], [], []
    for sample in t["samples"]:
        key = sample["id"]
        reports = sorted(tests.pop((key,), []), key=lambda r: str(r.get("received_at")))
        records = citations.pop((key,), [])
        sample_key = tuple(sample.get(k) if _text(sample.get(k)) else "" for k in ("sample_code", "batch", "indicator"))
        problem = _test_history(sample, reports, header, len(samples[sample_key]) == 1)
        issues = [problem] if problem else []
        to_recheck = []
        delta = None
        if not issues:
            by_ref = {(r["report"], r["revision"]): r for r in reports}
            if len(reports) > 1:
                delta = _num(Decimal(str(reports[-1]["value"])) - Decimal(str(reports[-2]["value"])))
            for c in records:
                doc = by_ref.get((c.get("report"), c.get("report_revision"))) if _has(c, "report", "report_revision") else None
                if not doc or not _citation(c, sample, doc, header):
                    issues.append("Có biên bản chưa khớp phiếu, lô hoặc hai bộ hồ sơ kiểm tra.")
                    continue
                # A matched record still needs review if either excerpt used a report too soon.
                available = doc["confirmed_at"] if doc.get("replaces") else doc["received_at"]
                timely = available <= c["site"]["measurement"]["reviewed_at"] <= c["at"]
                if not timely:
                    issues.append("Kiểm thứ tự giờ nhận hoặc xác nhận thay phiếu, đối chiếu số đo và lập biên bản.")
                if not timely or doc is not reports[-1]:
                    to_recheck.append(c["record"])
        recheck = sorted(set(to_recheck))
        affected.extend(recheck)
        item = dict(sample_id=key, lot=sample.get("lot"), sample_code=sample.get("sample_code"),
                    batch=sample.get("batch"), age_days=sample.get("age_days"), unit=sample.get("unit"),
                    reports=[{k: r.get(k) for k in ("report", "revision", "value", "received_at", "replaces",
                                                   "replaces_revision", "authorization", "confirmed_at")} for r in reports],
                    current_report=reports[-1]["report"] if not problem else None,
                    delta=delta, recheck_records=recheck)
        history.append(item)
        notes.append(_note("R03", key, "sample_trace", [sample, *reports, *records], issues,
                           f"Đã nối lịch sử phiếu. Có {len(recheck)} biên bản cần xem lại. Chưa kết luận chất lượng.",
                           **item))
    for table, extras in (("tests", tests), ("citations", citations)):
        for records in extras.values():
            notes.append(_note("R03", records[0]["id"], "unlinked_" + table, records,
                               ["Chưa xác định mẫu và đợt tương ứng."], ""))
    recheck = sorted(set(affected))
    return notes, dict(samples=len(history), replacements=sum(h["delta"] is not None for h in history),
                       recheck_count=len(recheck)), dict(history=history, recheck_records=recheck)


def review(code, header, tables):
    prepared, repeated = _prepare(code, header, tables)
    worker = {"R01": _hours, "R02": _diary, "R03": _qa, "R04": _roster}[code]
    rows, summary, data = worker(header, prepared, _shifts(prepared, header))
    check(rows, "FIELD_EMPTY")
    summary.update(pending=sum(r["outcome"] == "unknown" for r in rows), repeated=repeated)
    data.update(status="draft", utc_offset="+07:00")
    return dict(rows=rows, summary=summary, data=data)
