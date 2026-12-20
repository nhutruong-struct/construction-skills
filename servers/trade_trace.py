"""Document relationships for installed equipment, rebar bundles and weld repairs."""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from math import isfinite

from servers.storage import check, valid_id


_VN = timezone(timedelta(hours=7))
_FIELDS = {
    "R08": {
        "stock": "serial equipment issue label_ref verified issued_at shift zone quantity unit",
        "placements": "serial equipment issue label_ref verified stock_id stock_issue zone room installed_at shift",
        "transfers": "serial equipment origin origin_issue destination destination_issue from_room to_room "
                     "zone to_zone shift removed_at delivered_at confirmed",
        "tests": "serial equipment placement_id placement_issue zone room shift tested_at received_at confirmed",
    },
    "R09": {
        "bbs": "source verified member mark revision grade diameter length unit",
        "cards": "bundle card_issue bbs_id bbs_source issued_at shift zone pieces count_unit confirmed "
                 "member mark revision grade diameter length unit",
        "receipts": "bundle card_id card_issue received_at shift zone pieces count_unit confirmed",
    },
    "R10": {
        "passes": "weld repair revision shift zone crew welder material performed_at",
        "reports": "pass_id pass_revision weld repair inspected_at received_at confirmed zone crew welder material",
        "issues": "issue lot issued_at shift confirmed zone crew welder material",
        "returns": "issue_id issue_revision lot returned_at shift confirmed zone crew welder material",
        "allocations": "pass_id pass_revision weld repair issue_id issue_revision lot confirmed",
    },
}


def _text(value):
    return type(value) is str and 0 < len(value) <= 120 and value.strip() == value and value.isprintable()


def _same(first, second, *fields):
    return all(_text(first.get(k)) and first[k] == second.get(k) for k in fields)


def _ordinal(n):
    return type(n) is int and 0 <= n <= 1000000


def _mm(n):
    return type(n) in (float, int) and 0 < n <= 100000000 and Decimal(str(n)).as_tuple().exponent >= -6


def _time(value):
    if _text(value):
        try:
            parsed = datetime.fromisoformat(value)
            if parsed.tzinfo == _VN and parsed.isoformat() == value:
                return parsed
        except ValueError:
            pass
    return None


class _Clock:
    def __init__(self, header, shifts):
        self.cutoff = date.fromisoformat(header["as_of"])
        check(self.cutoff.isoformat() == header["as_of"], "TRACE_CUTOFF")
        self.slots = {}
        for r in shifts:
            start, end = _time(r.get("start")), _time(r.get("end"))
            check(start and end and start < end and r.get("scope") == header["scope"]
                  and _text(r.get("zones")), "TRACE_SHIFT")
            self.slots[r["id"]] = start, end, r["zones"].split()

    def read(self, row, field):
        value = _time(row.get(field))
        return value if value and value.date() <= self.cutoff else None

    def event(self, row, field, *, closing=False):
        value = self.read(row, field)
        slot = self.slots.get(row.get("shift"))
        if value and slot and row.get("zone") in slot[2] and slot[0] <= value:
            if value < slot[1] or (closing and value == slot[1]):
                return value
        return None


def _group(rows, field):
    groups = defaultdict(list)
    for row in rows:
        check(_text(row.get(field)), "TRACE_KEY")
        groups[row[field]].append(row)
    return groups


def _one(rows):
    return rows[0] if len(rows) == 1 else None


def _latest(rows, clock, field):
    """One explicit chain of replacements. A later timestamp alone never wins."""
    ordered = sorted(rows, key=lambda r: str(r.get(field)))
    previous, stamp = None, None
    for record in ordered:
        instant = clock.read(record, field)
        if not instant or (stamp and instant <= stamp) or record.get("replaces") != previous:
            return None
        previous, stamp = record["id"], instant
    return ordered[-1] if ordered and ordered[-1].get("confirmed") is True else None


def _refs(table, rows):
    return [[table, r["id"]] for r in rows]


def _finding(subject, rule, outcome, detail, links, recipient, **fields):
    unique = [list(pair) for pair in dict.fromkeys(tuple(p) for p in links)]
    check(0 < len(unique) <= 500, "TRACE_SPLIT_RECORD")
    return dict(subject=subject, rule=rule, outcome=outcome, detail=detail, links=unique,
                recipient=recipient, **fields)


def _moved(clock, move, old, new):
    if not move or move.get("confirmed") is not True or not _same(move, old, "serial", "equipment", "zone"):
        return False
    removed, delivery = clock.event(move, "removed_at"), clock.event(move, "delivered_at", closing=True)
    return (move.get("origin") == old["id"] and move.get("origin_issue") == old.get("issue")
            and move["destination"] == new["id"] and move.get("destination_issue") == new.get("issue")
            and move.get("from_room") == old.get("room") and move.get("to_room") == new.get("room")
            and move.get("to_zone") == new.get("zone")
            and removed and delivery and clock.event(old, "installed_at") < removed <= delivery
            <= clock.event(new, "installed_at"))


def _tested(clock, place, records, removed):
    log = _latest(records, clock, "received_at")
    if not log or not _same(log, place, "serial", "equipment", "room", "zone"):
        return None
    when = clock.event(log, "tested_at")
    if (log.get("placement_issue") == place.get("issue") and when
            and clock.event(place, "installed_at") <= when <= clock.read(log, "received_at")
            and (not removed or when < removed)):
        return log["id"]


def _equipment(tables, clock):
    target = "Kỹ sư cơ điện, QA/QC và bộ phận vận hành"
    groups = {k: _group(tables[k], "serial") for k in ("stock", "placements", "transfers", "tests")}
    rows, history = [], []
    current = held = pending = tested = 0
    for serial in sorted(set().union(*groups.values())):
        stock, places, moves, tests = (groups[k][serial] for k in ("stock", "placements", "transfers", "tests"))
        links = [link for name, records in groups.items() for link in _refs(name, records[serial])]
        places = sorted(places, key=lambda p: str(p.get("installed_at")))
        source = _one(stock)
        start = source and clock.event(source, "issued_at")
        valid = bool(places and start and source.get("verified") is True
                     and _ordinal(source.get("quantity")) and source["quantity"] == 1 and source.get("unit") == "ea"
                     and source.get("zone") == places[0].get("zone") and _text(source.get("issue"))
                     and len(moves) == len(places)-1)
        for p in places:
            when = clock.event(p, "installed_at")
            valid = bool(valid and when and start <= when and p.get("stock_id") == source["id"]
                         and p.get("stock_issue") == source["issue"] and p.get("verified") is True
                         and _same(source, p, "serial", "equipment", "label_ref")
                         and _text(p.get("issue")) and _text(p.get("room")))
        destinations = _group(moves, "destination")
        log = _group(tests, "placement_id")
        removed = {}
        if valid:
            for old, new in zip(places, places[1:]):
                move = _one(destinations[new["id"]])
                if not _moved(clock, move, old, new):
                    valid = False
                    break
                removed[old["id"]] = clock.event(move, "removed_at")
        test_id = None
        for i, p in enumerate(places):
            end = removed.get(p["id"]) if valid else None
            test_id = _tested(clock, p, log[p["id"]], end) if valid else None
            history.append(dict(serial=serial, placement_id=p["id"], room=p.get("room"), zone=p.get("zone"),
                                installed_at=p.get("installed_at"), removed_at=end.isoformat() if end else None,
                                state=("current" if i == len(places)-1 else "closed") if valid else "hold",
                                test_id=test_id))
        orphan = log.keys() - {p["id"] for p in places}
        current += valid
        pending += 0 if valid else len(places)
        held += not valid
        tested += bool(valid and test_id and not orphan)
        detail = ("Hai đầu chuyển, thời điểm hoặc nhãn máy chưa đủ căn cứ xác định vị trí." if not valid else
                  "Cần phiếu thử đúng sê-ri, phòng và lần lắp." if not test_id or orphan else
                  "Xác định được vị trí hiện tại và phiếu thử tương ứng. Chưa xác nhận nghiệm thu.")
        rows.append(_finding(serial, "location", "pass" if valid and test_id and not orphan else "unknown",
                             detail, links, target, current_room=places[-1]["room"] if valid else None,
                             pending_positions=0 if valid else len(places), test_id=test_id if not orphan else None))
    return dict(rows=rows, summary=dict(serials=len(rows), current_positions=current, tested_current=tested,
                                       pending_positions=pending, held_serials=held, pending_tests=current-tested),
                data=dict(history=history))


def _steel(tables, clock):
    target = "Đội trưởng thép, kỹ sư kết cấu và thủ kho"
    groups = _group(tables["cards"], "bundle")
    handovers = _group(tables["receipts"], "bundle")
    specs = defaultdict(list)
    identity = ("member", "mark", "revision")
    for row in tables["bbs"]:
        specs[tuple(row.get(k) for k in identity)].append(row)
    rows, history = [], []
    bars = matched = differences = uncounted = 0
    for bundle in sorted(groups.keys() | handovers.keys()):
        cards, receipts = groups[bundle], handovers[bundle]
        card = _latest(cards, clock, "issued_at")
        received = _latest(receipts, clock, "received_at")
        candidates = specs[tuple(card.get(k) for k in identity)] if card else []
        spec = _one(candidates)
        links = [*_refs("cards", cards), *_refs("receipts", receipts), *_refs("bbs", candidates)]
        issue = card and clock.event(card, "issued_at")
        arrival = received and clock.event(received, "received_at")
        linked = bool(issue and arrival and issue <= arrival and _same(card, received, "bundle", "zone", "card_issue")
                      and received.get("card_id") == card["id"]
                      and all(_same(card, other, "bundle", "zone", "member", "mark")
                              and clock.event(other, "issued_at") for other in cards)
                      and len({c.get("card_issue") for c in cards}) == len(cards))
        count_ok = (linked and _ordinal(card.get("pieces")) and _ordinal(received.get("pieces"))
                    and card["pieces"] == received["pieces"] > 0
                    and card.get("count_unit") == received.get("count_unit") == "bar")
        bars += card["pieces"] if count_ok else 0
        uncounted += not count_ok
        ready = (linked and spec and spec["id"] == card.get("bbs_id") and _same(card, spec, *identity)
                 and spec.get("verified") is True and _text(spec.get("source"))
                 and spec["source"] == card.get("bbs_source")
                 and all(_text(r.get("grade")) and _mm(r.get("diameter")) and _mm(r.get("length"))
                         and r.get("unit") == "mm" for r in (card, spec)))
        delta = None
        if ready:
            delta = float(Decimal(str(card["length"])) - Decimal(str(spec["length"])))
        if ready and (delta or card["grade"] != spec["grade"] or card["diameter"] != spec["diameter"]):
            differences += 1
            outcome, detail = "fail", "Mác, đường kính hoặc chiều dài từng thanh khác bảng cắt uốn."
        elif ready and count_ok:
            matched += 1
            outcome, detail = "pass", "Đã đối chiếu quy cách từng thanh và số thanh nhận riêng."
        else:
            outcome, detail = "unknown", "Cần đúng bảng đã kiểm, thẻ bó, quy cách mm và phiếu nhận cùng lần sửa."
        history.extend(dict(bundle=bundle, card_id=c["id"], card_issue=c.get("card_issue"),
                            current=c is card, replaces=c.get("replaces")) for c in cards)
        rows.append(_finding(bundle, "bundle", outcome, detail, links, target, delta_mm=delta,
                             card_id=card["id"] if card else None, counted_bars=card["pieces"] if count_ok else None,
                             expected_mm=spec["length"] if ready else None, card_mm=card["length"] if ready else None))
    return dict(rows=rows, summary=dict(bundles=len(rows), matched=matched, differences=differences,
                                       unresolved=len(rows)-matched-differences,
                                       counted_bars=bars, uncounted_bundles=uncounted), data=dict(history=history))


_CREW = ("zone", "crew", "welder", "material")


def _pass_ref(row, work):
    return (_same(row, work, "weld") and _ordinal(row.get("repair")) and row["repair"] == work["repair"]
            and _text(work.get("revision")) and row.get("pass_revision") == work["revision"])


def _trace_lot(clock, work, when, candidates, returns, notes, links):
    explicit = _one(notes)
    if notes and (not explicit or not _pass_ref(explicit, work) or explicit.get("confirmed") is not True):
        return None
    options = []
    uncertain = False
    for issue in candidates:
        if explicit and explicit.get("issue_id") != issue["id"]:
            continue
        group = returns[issue["id"]]
        links.extend([["issues", issue["id"]], *_refs("returns", group)])
        back = _one(group)
        first = clock.event(issue, "issued_at")
        last = back and clock.event(back, "returned_at", closing=True)
        if not (first and last and first < last and _same(work, issue, *_CREW, "shift")
                and _same(issue, back, *_CREW, "shift", "lot") and _text(issue.get("issue"))
                and issue["issue"] == back.get("issue_revision")
                and issue.get("confirmed") is True and back.get("confirmed") is True):
            uncertain = True
            continue
        if explicit and (explicit.get("lot") != issue["lot"] or explicit.get("issue_revision") != issue["issue"]):
            return None
        if first <= when < last:
            options.append(issue)
    return _one(options) if not uncertain else None


def _welding(tables, clock):
    target = "Kỹ sư hàn và QA/QC"
    groups = _group(tables["passes"], "weld")
    notes = _group(tables["allocations"], "pass_id")
    reports = _group(tables["reports"], "pass_id")
    returns = _group(tables["returns"], "issue_id")
    issues = {r["id"]: r for r in tables["issues"]}
    by_crew = defaultdict(list)
    for issue in tables["issues"]:
        by_crew[tuple(issue.get(k) for k in (*_CREW, "shift"))].append(issue)
    rows, history = [], []
    traced = traced_passes = 0
    for weld, work in sorted(groups.items()):
        ordered = sorted(work, key=lambda r: r["repair"] if _ordinal(r.get("repair")) else -1)
        links = _refs("passes", ordered)
        counts = Counter(r.get("repair") for r in ordered)
        previous, known, last = None, 0, None
        for i, entry in enumerate(ordered):
            key = entry["id"]
            when = clock.event(entry, "performed_at")
            sequential = (when and _ordinal(entry.get("repair")) and entry["repair"] == i and counts[i] == 1
                          and (not i or previous and when > previous))
            previous = when
            report = _latest(reports[key], clock, "received_at")
            links.extend([*_refs("reports", reports[key]), *_refs("allocations", notes[key])])
            inspected = report and clock.read(report, "inspected_at")
            following = clock.event(ordered[i+1], "performed_at") if i+1 < len(ordered) else None
            documented = (sequential and inspected and when <= inspected <= clock.read(report, "received_at")
                          and (not following or inspected < following)
                          and _pass_ref(report, entry) and _same(report, entry, *_CREW))
            options = by_crew[tuple(entry.get(k) for k in (*_CREW, "shift"))]
            if notes[key]:
                options = [issues[n["issue_id"]] for n in notes[key] if n.get("issue_id") in issues]
            source = _trace_lot(clock, entry, when, options, returns, notes[key], links) if documented else None
            last = source["lot"] if source else None
            known += source is not None
            history.append(dict(weld=weld, pass_id=key, repair=entry.get("repair"), performed_at=entry.get("performed_at"),
                                lot=last, issue_id=source["id"] if source else None,
                                report_id=report["id"] if documented else None))
        traced_passes += known
        complete = known == len(ordered)
        traced += complete
        detail = ("Đã truy từng lượt về báo cáo và lô cấp trong khoảng giờ tương ứng." if complete else
                  "Kiểm phiếu cấp, hoàn, chứng từ chỉ đích danh mối và báo cáo đúng lượt. Không chọn lô theo giờ gần nhất.")
        rows.append(_finding(weld, "weld_lots", "pass" if complete else "unknown", detail, links, target,
                             passes=len(work), traced_passes=known, last_lot=last))
    for table, key, valid in (("reports", "pass_id", "passes"), ("allocations", "pass_id", "passes"),
                              ("returns", "issue_id", "issues")):
        ids = {r["id"] for r in tables[valid]}
        for row in tables[table]:
            if row[key] not in ids:
                rows.append(_finding(row["id"], "orphan_"+table, "unknown",
                                     "Không nối được chứng từ với lượt hoặc phiếu cấp trong sổ.",
                                     [[table, row["id"]]], target))
    return dict(rows=rows, summary=dict(welds=len(groups), traced=traced, held_welds=len(groups)-traced,
                                       passes=len(history), traced_passes=traced_passes,
                                       unmatched_records=len(rows)-len(groups)), data=dict(history=history))


def review(code, header, tables):
    check(code in _FIELDS and isinstance(header, dict) and _text(header.get("scope"))
          and _text(header.get("as_of")) and len(header["as_of"]) == 10
          and isinstance(tables, dict) and tables.keys() == {"shifts", *_FIELDS[code]}, "TRACE_INPUT")
    fields = dict(_FIELDS[code], shifts="start end scope zones")
    for key, values in tables.items():
        check(isinstance(values, list) and len(values) <= 1000, "TRACE_SIZE")
        allowed = {"id", *fields[key].split()}
        if key in {"tests", "reports", "cards", "receipts"}:
            allowed.add("replaces")
        seen = set()
        for r in values:
            check(isinstance(r, dict) and r.keys() <= allowed and all(
                v is None or type(v) in (int, bool, str) or type(v) is float and isfinite(v) for v in r.values()),
                "TRACE_FIELDS")
            valid_id(r.get("id"))
            check(r["id"] not in seen, "TRACE_DUPLICATE_ID")
            seen.add(r["id"])
    clock = _Clock(header, tables["shifts"])
    result = {"R08": _equipment, "R09": _steel, "R10": _welding}[code](tables, clock)
    check(result["rows"], "TRACE_NO_WORK")
    # Include the specific shift records used for the local-time checks.
    shifts = {(table, r["id"]): r.get("shift") for table, rows in tables.items() for r in rows}
    for row in result["rows"]:
        used = {shifts[tuple(link)] for link in row["links"]}
        row["links"].extend(["shifts", shift] for shift in sorted(clock.slots.keys() & used))
        check(len(row["links"]) <= 500, "TRACE_SPLIT_RECORD")
    return result
