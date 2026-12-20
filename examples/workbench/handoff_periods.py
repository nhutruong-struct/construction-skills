"""L01 and L04 · Change the sender's evidence and independently close the affected work in R18."""
from copy import deepcopy
from datetime import datetime

from examples.workbench import practice, proof, replay
from servers.storage import check


def _source(label, content):
    return dict(id=label, sha256=proof.digest(content))


def _tables(code, stage):
    case = practice.case(code, stage)
    manifest = case["assets"][case["args"]["source_id"]]
    return {name: replay.table(case, name) for name in manifest["sources"]}


def _verified(review, code, stage, tables):
    # Recreate the expected packet independently. A fresh hash from another request is not a match.
    expected = practice.case(code, stage)
    for k, records in tables.items():
        replay.replace(expected, k, records)
    doc = review(code, stage, **deepcopy(tables))
    refs = doc["trace"]["sources"]
    check(doc["trace"]["tool"] == expected["tool"]
          and doc["trace"]["inputs_sha256"] == proof.digest(expected["args"])
          and len(refs) == len(expected["assets"])
          and {r["id"]: r["sha256"] for r in refs} == {k: proof.digest(v) for k, v in expected["assets"].items()},
          "HANDOFF_PERIOD_SOURCE")
    manifest = expected["assets"][expected["args"]["source_id"]]
    check(doc["data"]["assignment"] == {k: v for k, v in manifest.items() if k != "sources"},
          "HANDOFF_PERIOD_SCOPE")
    return doc


def _periods(first, checkpoint, day, revision):
    scope = dict(project="DEMO", utc_offset="+07:00", baseline_id="BL01")
    key = "STATUS-" + checkpoint
    return dict(periods=[dict(scope, id="OLD", period_start=first, as_of=checkpoint, revision="R03",
                              history="full", checkpoint=key),
                         dict(scope, id="NOW", period_start=day, as_of=day, revision=revision, history="delta",
                              previous=key, previous_revision="R03")],
                tasks=[], plan=[], diary=[], acceptance=[], hours=[], uid_map=[])


def _add_work(t, uid, boq, name, opening, current, hours):
    # Synthetic BOQ crosswalk. Source m2 and target m² denote the same square metre.
    start, finish = t["periods"]
    first = start["period_start"]
    new_day = finish["period_start"]
    old_gross, old_qa, record, revision = opening
    shift, actual, accepted = current
    resource, people, begin, end, planned_hours, worked = hours
    link = dict(TaskUID=uid, BOQ=boq, Area="B", Unit="m²")
    task = dict(link, Name=name, WBS="1." + uid, Start=first, Finish="2026-07-31",
                ActualStart=first, ActualFinish=None, BLStart=first, BLFinish="2026-07-31", Approved=100,
                RemainingMin=960, Summary=False, Milestone=False, CalendarUID="CAL01", CalendarRevision="V1")
    t["uid_map"].append(dict(id="MAP-"+boq, from_uid=uid, to_uid=uid, from_export=start["revision"],
                             to_export=finish["revision"], confirmed_by="KS-"+boq))
    for period, day, crew_shift, quantity, qa in ((start, first, "S1", old_gross, old_qa),
                                                  (finish, new_day, shift, actual, accepted)):
        old = period is start
        row_id = period["id"] + "-" + boq
        status = dict(id=row_id, period=period["id"], export=period["revision"])
        line = dict(link, **status)
        totals = dict(planned=old_gross, actual=old_gross, accepted=old_qa, rework=0) if old else {}
        t["tasks"].append(dict(task, **status, **totals))
        t["plan"].append(dict(line, Day=day, Shift=crew_shift, Planned=quantity))
        t["diary"].append(dict(line, Day=day, Shift=crew_shift, Ticket="T-"+row_id,
                               Gross=quantity, Rework=0, Mode="delta", Revision="A"))
        t["acceptance"].append(dict(line, Day=period["as_of"], Record=record if old else "BB-"+row_id,
                                    Revision=revision if old else "A", Mode="delta", Accepted=qa))
    t["hours"].append(dict(link, id="H-"+boq, period="NOW", export=finish["revision"], Day=new_day,
                           AssignmentUID="ASG-"+boq, Shift=shift, ResourceUID=resource, People=people,
                           Capacity=people, HourUnit="h", Start=begin, End=end, ActualHours=worked,
                           PlannedHours=planned_hours))


_FRONTS = {
    "M01": ("001", "TRAT", "B1", "BB50", "PB-2", "BB-50", 30),
    "M02": ("002", "TRAT", "B2", "BB50", "PB-3", "BB-50", 25),
    "M03": ("003", "XAY", "B3", "BB10", "PB-4", "BB-10", 10),
}


def _allocation_inputs(doc, source):
    check(doc["summary"]["held_certificates"] == 0 and len(doc["data"]["fronts"]) == 3
          and doc["summary"]["accepted_m2"] == 60 and doc["summary"]["waiting_m2"] == 5,
          "L01_CERTIFICATE_HELD")
    ledger = {}
    for key, (uid, work, zone, cert_id, split_id, paper, gross) in _FRONTS.items():
        front = replay.one(doc["data"]["fronts"], id=key)
        split = replay.one(source["allocations"], id=split_id)
        cert = replay.one(doc["rows"], subject=cert_id, rule="shift_allocation")
        check(cert["outcome"] == "pass" and cert["record"] == paper and cert["record_line"] == "01"
              and cert["verified_quantity"] == cert["certificate_quantity"] == cert["allocated_quantity"]
              == (50 if cert_id == "BB50" else 10)
              and cert["issue"] == split["certificate_issue"] == "NT01" and split["certificate_id"] == cert_id
              and cert["work_day"] == front["work_day"] == split["work_day"] == "2026-07-29"
              and cert["accepted_on"] == "2026-07-30" and front["status"] == "checked"
              and front["unit"] == cert["unit"] == split["unit"] == "m2"
              and front["reported"] == gross and front["work_revision"] == split["work_revision"] == "W02"
              and front["zone"] == split["zone"] == zone and front["work_id"] == split["work_id"] == work
              and front["shift"] == split["shift"] == "S1" and split["front_id"] == key
              and split["confirmed"] is True and split["quantity"] == front["accepted"]
              and gross-front["accepted"] == front["waiting"]
              and all(["allocations", split_id] in x["links"] and ["fronts", key] in x["links"] for x in (front, cert)),
              "L01_FRONT_EVIDENCE")
        ledger[key] = dict(uid=uid, name=work+"-"+zone, accepted=front["accepted"], gross=front["reported"],
                           record=cert["record"]+"-"+cert["record_line"]+"-"+key, ref=split["record"])
    return ledger


def _allocation_tables(opening, amendment=None):
    t = _periods("2026-07-29", "2026-07-30", "2026-07-31", "R04")
    for key, line in opening.items():
        rev = line["ref"].split("#")[0]
        _add_work(t, line["uid"], key, line["name"], (line["gross"], line["accepted"], line["record"], rev),
                  ("S2", 5, 4), ("TO-"+key, 1, "07:00", "11:00", 4, 4))
        if amendment and amendment[key] != line:
            updated = amendment[key]
            check(key in ("M01", "M02") and updated == dict(line, accepted=updated["accepted"], ref=updated["ref"])
                  and updated["ref"] == line["ref"].replace("PB-01#", "PB-02#"), "L01_REVISION_SCOPE")
            prior = replay.one(t["acceptance"], id="OLD-"+key)
            t["acceptance"].append(dict(prior, id="CHANGE-"+key, Revision=updated["ref"].split("#")[0],
                                        period="NOW", export="R04", replaces=prior["Record"]+"@"+rev,
                                        confirmed_by=updated["ref"], Accepted=updated["accepted"]))
    return t


def _line(doc, key):
    return replay.one(doc["data"]["lines"], BOQ=key)


def _allocation(review):
    start, bad, end = [_tables("R17", stage) for stage in ("base", "invalid", "revised")]
    first = _verified(review, "R17", "base", start)
    rejected = _verified(review, "R17", "invalid", bad)
    last = _verified(review, "R17", "revised", end)
    check(replay.one(rejected["rows"], subject="BB50", rule="shift_allocation")["difference"] == 1
          and replay.one(rejected["data"]["fronts"], id="M01")["accepted"] is None
          and replay.one(rejected["data"]["fronts"], id="M03")["accepted"] == 10, "L01_OVER_ALLOCATION")
    initial, changed = _allocation_inputs(first, start), _allocation_inputs(last, end)
    check([x["accepted"] for x in initial.values()] == [28, 22, 10]
          and [x["accepted"] for x in changed.values()] == [29, 21, 10]
          and [x["ref"] for x in initial.values()] == ["PB-01#2", "PB-01#3", "PB-01#4"]
          and initial["M03"] == changed["M03"], "L01_DISTRIBUTION")
    before_tables = _allocation_tables(initial)
    after_tables = _allocation_tables(initial, changed)
    before = _verified(review, "R18", "base", before_tables)
    after = _verified(review, "R18", "revised", after_tables)
    wrong = deepcopy(after_tables)
    replay.one(wrong["acceptance"], id="CHANGE-M01")["replaces"] = "BB-50-01-M02@PB-01"
    denied = _verified(review, "R18", "invalid", wrong)
    check(_line(denied, "M01")["ready"] is False and _line(denied, "M01")["accepted"] is None
          and _line(denied, "M03") == _line(before, "M03"), "L01_WRONG_ANCHOR")
    check(before["data"]["opening_inputs"] == after["data"]["opening_inputs"]
          and _line(before, "M03") == _line(after, "M03") and len(after["data"]["corrections"]) == 2,
          "L01_ORIGINAL_CHANGED")
    for doc, accepted, waiting, adjustments in ((before, [32, 26, 14], [3, 4, 1], [0, 0, 0]),
                                                (after, [33, 25, 14], [2, 5, 1], [1, -1, 0])):
        items = [_line(doc, key) for key in _FRONTS]
        check(doc["summary"]["held"] == doc["summary"]["hours_held"] == 0
              and len(doc["data"]["lines"]) == 3 and all(r["Unit"] == "m²" and r["Area"] == "B"
              and r["TaskUID"] == _FRONTS[r["BOQ"]][0] and r["period_accepted"] == 4 for r in items)
              and [r["opening_accepted"] for r in items] == [28, 22, 10]
              and [r["actual"] for r in items] == [35, 30, 15] and [r["pending"] for r in items] == waiting
              and [r["accepted"] for r in items] == accepted
              and [r["accepted_adjustment"] for r in items] == adjustments, "L01_RECIPIENT_BALANCE")
    for key in ("M01", "M02"):
        change = replay.one(after["data"]["corrections"], document=initial[key]["record"])
        check(change["source"] == "acceptance" and change["previous"] == initial[key]["accepted"]
              and change["current"] == changed[key]["accepted"] and change["confirmed_by"] == changed[key]["ref"]
              and change["old_revision"] == "PB-01" and change["revision"] == "PB-02" and change["unit"] == "m²"
              and change["links"] == [["acceptance", "OLD-"+key], ["acceptance", "CHANGE-"+key]],
              "L01_RECORD_LINK")
    return dict(sender="R17", recipient="R18", name="Thay phân bổ BB-50 sau chốt ngày 30/07",
                en="Reallocate BB-50 after the 30 July close",
                changed={key+"_accepted_m2": [_line(d, key)["accepted"] for d in (before, after)]
                         for key in ("M01", "M02")},
                unchanged=dict(certificate_m2=50, opening_accepted_m2=60, actual_m2=80, accepted_m2=72,
                               pending_m2=8, M03_accepted_m2=_line(after, "M03")["accepted"]),
                checks=dict(over_allocation_held=True, recipient_rejected_wrong_record=True,
                            old_and_new_linked=True, independent_M03=True, opening_preserved=True),
                sources=[_source("R17-PB-01", start), _source("R17-PB-02", end),
                         _source("R18-INITIAL", before), _source("R18-REALLOCATED", after)],
                detail=dict(corrections=after["data"]["corrections"], checkpoint="2026-07-30"))


_CLOCK = {
    "B4": ("004", "TO-A", "S1", 2, "07:00", "11:00", 18, 16),
    "B5": ("005", "TO-B", "S1", 1, "12:00", "16:00", 12, 10),
    "B6": ("006", "TO-C", "S2", 1, "16:00", "18:00", 4, 4),
}
_CUTOFF = "2026-07-24T18:00:00+07:00"


def _clock_packets():
    original = _tables("R01", "base")
    original["shifts"].append(dict(id="S2", start="2026-07-24T16:00:00+07:00", end=_CUTOFF))
    original["labor"].append(dict(id="H-P9-B6", ref="CLOCK-H-P9-B6", person_id="P9", shift="S2",
                                  crew="TO-C", front="B6", start="2026-07-24T16:00:00+07:00", end=_CUTOFF))
    revised = deepcopy(original)
    line = replay.one(revised["labor"], id="H-P2-B5")
    old = proof.digest(line)
    line.update(ref="CLOCK-H-P2-B5-B", replaces=line["ref"], replaces_sha256=old, authority="DC-H24",
                received_at="2026-07-25T08:00:00+07:00", end="2026-07-24T15:00:00+07:00")
    return original, revised


def _clock_change(original, amended):
    old = replay.one(original["labor"], id="H-P2-B5")
    new = replay.one(amended["labor"], id="H-P2-B5")
    check(old["ref"] == "CLOCK-H-P2-B5" and old["end"] == "2026-07-24T16:00:00+07:00"
          and new == dict(old, ref="CLOCK-H-P2-B5-B", replaces=old["ref"], replaces_sha256=proof.digest(old),
                          authority="DC-H24", received_at="2026-07-25T08:00:00+07:00", end="2026-07-24T15:00:00+07:00")
          and old["end"] <= _CUTOFF < new["received_at"], "L04_CORRECTION_EVIDENCE")
    restored = deepcopy(amended)
    restored["labor"][amended["labor"].index(new)] = old
    check(restored == original, "L04_UNRELATED_CLOCK_CHANGE")
    return old, new


def _hours_tables(doc, source, revision):
    check(doc["summary"]["pending"] == 0 and doc["summary"]["labor_overlaps"] == 0
          and doc["summary"]["unexplained_minutes"] == 0 and doc["data"]["utc_offset"] == "+07:00",
          "L04_CLOCK_ON_HOLD")
    tables = _periods("2026-07-23", "2026-07-23", "2026-07-24", revision)
    for front, (uid, team, shift, people, start, end, work, qa) in _CLOCK.items():
        labor = [r for r in source["labor"] if r["front"] == front]
        check(len(labor) == people == len({r["person_id"] for r in labor}), "L04_CREW_COUNT")
        total = 0
        for r in labor:
            person = replay.one(doc["data"]["people"], person_id=r["person_id"], shift=shift)
            line = replay.one(doc["rows"], subject=r["person_id"]+"."+shift, rule="crew_hours")
            minutes = (datetime.fromisoformat(r["end"])-datetime.fromisoformat(r["start"])).total_seconds()/60
            check(r["crew"] == team and r["shift"] == shift and r["start"] == "2026-07-24T"+start+":00+07:00"
                  and r["end"] <= "2026-07-24T"+end+":00+07:00" and r["end"].endswith("+07:00")
                  and line["outcome"] == "pass" and ["labor", r["id"]] in line["links"]
                  and person["by_crew_minutes"][team] == line["by_crew_minutes"][team] == minutes,
                  "L04_CLOCK_LINE")
            total += minutes
        # Independent minutes from source timestamps must match the sender's actual crew total.
        check(total == doc["data"]["crew_minutes"][team] and total > 0, "L04_TEAM_MINUTES")
        hours = doc["data"]["crew_minutes"][team]/60
        planned = people * (int(end[:2])-int(start[:2]))
        last = max(r["end"] for r in labor)[11:16]
        _add_work(tables, uid, front, "XAY-"+front, (40, 38, "BB-23-"+front, "A"),
                  (shift, work, qa), (team, people, start, last, planned, hours))
    return tables


def _clock(review):
    source, revised = _clock_packets()
    old_clock, new_clock = _clock_change(source, revised)
    first = _verified(review, "R01", "base", source)
    last = _verified(review, "R01", "revised", revised)
    check([r["summary"]["late_documents"] for r in (first, last)] == [0, 1]
          and [r["summary"]["known_person_hours"] for r in (first, last)] == [12, 11]
          and [replay.one(r["data"]["people"], person_id="P2", shift="S1")["known_hours"]
               for r in (first, last)] == [8, 7], "L04_CLOCK_CHANGE")
    # R18 compares the same opening status with the original and reissued daily extract.
    # Each extract contains exactly one active assignment per work item and shift.
    before_tables = _hours_tables(first, source, "R04")
    after_tables = _hours_tables(last, revised, "R05")
    before = _verified(review, "R18", "base", before_tables)
    after = _verified(review, "R18", "revised", after_tables)
    wrong = deepcopy(after_tables)
    replay.one(wrong["hours"], BOQ="B5")["HourUnit"] = "min"
    blocked = _verified(review, "R18", "invalid", wrong)
    check(blocked["summary"]["hours_held"] == 1 and _line(blocked, "B5")["required_hours"] is None
          and _line(blocked, "B5")["actual"] == 52 and _line(blocked, "B6") == _line(before, "B6"),
          "L04_WRONG_UNIT")
    check(before["data"]["opening_inputs"] == after["data"]["opening_inputs"]
          and _line(before, "B4") == _line(after, "B4") and _line(before, "B6") == _line(after, "B6"),
          "L04_NEIGHBOUR_CHANGED")
    for doc, hours, rate, remaining_hours, finish in ((before, 4, 3, 16, "16:00"), (after, 3, 4, 12, "15:00")):
        line = _line(doc, "B5")
        received = replay.one(doc["data"]["schedule_inputs"]["pc-hours"]["rows"], AssignmentUID="ASG-B5")
        check(doc["summary"]["held"] == doc["summary"]["hours_held"] == 0
              and len(doc["data"]["lines"]) == 3 and len(doc["data"]["schedule_inputs"]["pc-hours"]["rows"]) == 3
              and line["TaskUID"] == "005" and line["Unit"] == "m²" and line["Area"] == "B"
              and (line["actual_hours"], line["productivity"], line["required_hours"]) == (hours, rate, remaining_hours)
              and (line["period_actual"], line["actual"], line["accepted"], line["remaining"]) == (12, 52, 48, 48)
              and (received["TaskUID"], received["BOQ"], received["Day"], received["Shift"], received["ResourceUID"],
                   received["Start"], received["End"], received["ActualHours"]) ==
                  ("005", "B5", "2026-07-24", "S1", "TO-B", "12:00", finish, hours)
              and (_line(doc, "B4")["actual_hours"], _line(doc, "B6")["actual_hours"]) == (6, 2),
              "L04_RECEIVER_RECONCILIATION")
    changes = {name: [_line(doc, "B5")[field] for doc in (before, after)] for name, field in (
        ("B5_hours", "actual_hours"), ("B5_m2_per_hour", "productivity"), ("B5_required_hours", "required_hours"))}
    return dict(sender="R01", recipient="R18", name="Sửa giờ công của P2 tại B5 sau chốt ca",
                en="Correct P2's hours at B5 after the shift close", changed=changes,
                unchanged=dict(B5_new_m2=12, B5_remaining_m2=48, B5_accepted_m2=48, B4_hours=6, B6_S2_hours=2),
                checks=dict(correction_after_close=True, recipient_rejected_minutes=True, source_hours_checked=True,
                            independent_B4=True, next_shift_unchanged=True, opening_preserved=True),
                sources=[_source("R01-CLOCK-A", source), _source("R01-CLOCK-B", revised),
                         _source("R18-R04", before), _source("R18-R05", after)],
                detail=dict(cutoff=_CUTOFF, previous=old_clock, replacement=new_clock, unit="h"))


def run():
    return {"L01": _allocation(replay.run_role), "L04": _clock(replay.run_role)}
