"""Reconcile a two-shift construction briefing using ten evidence packages and R17."""
import argparse
from datetime import datetime
import json
from pathlib import Path

from examples.workbench import practice, proof
from examples.workbench.replay import invoke, one, publish, replace, run_role, table
from servers.storage import check


def allocations(diary, source):
    """Reconstruct the recipient's inputs from the site output and signed line references."""
    fronts, certificates, lines = [], [], []
    for task in diary["data"]["work"]:
        if task["new_quantity"] is None:
            continue
        event = one(table(source, "diary"), id=task["work_id"])
        check(task["unit"] == event["unit"] == "m²" and task["issue"] == task["applicable_issue"]
              and task["new_quantity"] == event["quantity"] - event["rework"], "SHIFT_WORK")
        records = [r for r in table(source, "inspections") if r["work_id"] == task["work_id"]]
        superseded = {r["replaces"] for r in records if r.get("replaces") and r.get("authorization") and r["confirmed"]}
        valid = [r for r in records if r["ref"] not in superseded]
        common = dict(work_day=task["start"][:10], shift=task["shift"], unit="m2")
        front = dict(**common, zone=task["front"], work_id=task["wbs"], work_revision=task["applicable_issue"])
        key = task["work_id"]
        fronts.append(dict(**front, id=key, reported=task["new_quantity"], crew_ref=event["ref"]))
        if len(valid) != 1 or task["accepted"] is None:
            continue
        cert, = valid
        check(all(cert[k] == task[k] for k in ("level", "front", "opening", "issue", "sheet", "shift",
                                                "wbs", "unit", "accepted", "documented")), "SHIFT_CERTIFICATE")
        certificates.append(dict(**common, id=cert["id"], accepted_on=cert["at"][:10],
                                 record_no=cert["record"], line_no=cert["line"], issue=cert["revision"],
                                 accepted=cert["accepted"], confirmed=cert["confirmed"]))
        lines.append(dict(**front, id="ALLOC-" + cert["id"], certificate_id=cert["id"],
                          certificate_issue=cert["revision"], front_id=key, quantity=task["accepted"],
                          confirmed=cert["confirmed"], record=cert["ref"]))
    return dict(fronts=fronts, certificates=certificates, allocations=lines)


def overlapping_timesheet():
    """A second timesheet starts before the previous shift has ended for the same worker."""
    source = practice.case("R01", "revised")
    shifts, labor = [table(source, k) for k in ("shifts", "labor")]
    shifts.append(dict(id="S1B", start="2026-07-24T15:30:00+07:00", end="2026-07-24T16:30:00+07:00",
                       briefing_at="2026-07-24T15:30:00+07:00", topic="PB-02"))
    labor.append(dict(labor[1], id="H-P2-AUX", ref="CLOCK-P2-AUX", shift="S1B",
                      start=shifts[-1]["start"], end=shifts[-1]["end"]))
    return run_role("R01", shifts=shifts, labor=labor)


def machines(report, shifts):
    items = []
    for r in report["data"]["totals_by_machine_shift"]:
        if r["shift_id"] not in ("S1", "S2"):
            continue
        shift = one(shifts, shift_id=r["shift_id"])
        duration = (datetime.fromisoformat(shift["end_at"]) - datetime.fromisoformat(shift["start_at"]))
        delta = r["meter_end_h"] - r["meter_start_h"]
        check(r["window_ok"] and 0 <= delta <= duration.total_seconds()/3600, "SHIFT_MACHINE_WINDOW")
        items.append(dict(shift=r["shift_id"], machine=r["machine_id"], log=r["log_id"], meter_delta_h=delta,
                          issued_l=r["issued_l"], returned_l=r["returned_l"], held=r["held_records"]))
    return items


def run(output=None):
    codes = [f"R{i:02}" for i in range(1, 11)]
    packets = {code: practice.case(code, "revised") for code in codes}
    final = {code: invoke(source) for code, source in packets.items()}
    initial = {code: run_role(code, "invalid") for code in codes}
    held = [dict(role=code, subject=row["subject"], rule=row["rule"], outcome=row["outcome"],
                 detail=row["detail"], recipient=row["recipient"], evidence=row["evidence_rows"])
            for code in codes for row in initial[code]["rows"] if row["outcome"] not in ("pass", "info")]
    check({r["role"] for r in held} == set(codes), "SHIFT_EXCEPTIONS")
    source = packets["R02"]
    late = one(table(source, "inspections"), ref="BB-12-B")
    check(late["replaces"] == "BB-12-A" and late["received_at"] > one(table(source, "shifts"), id="S1")["end"],
          "SHIFT_LATE_RECORD")
    previous = [r for r in table(source, "inspections") if r["id"] != late["id"]]
    first_source = practice.case("R02", "revised")
    replace(first_source, "inspections", previous)
    first = invoke(first_source)
    before = run_role("R17", **allocations(first, first_source))
    records = allocations(final["R02"], source)
    accepted = run_role("R17", **records)
    planned = final["R02"]["summary"]
    check((before["summary"]["accepted_m2"], accepted["summary"]["accepted_m2"]) == (28, 29)
          and accepted["summary"]["waiting_m2"] == planned["new_quantity_total"] - planned["accepted_total"] == 4,
          "SHIFT_RECIPIENT")
    rechecks = final["R03"]["data"]["recheck_records"]
    tasks = []
    for front in accepted["data"]["fronts"]:
        key = front["id"]
        old = one(before["data"]["fronts"], id=key)
        source_line = one(final["R02"]["data"]["work"], work_id=key)
        ref = one(records["allocations"], front_id=key)
        cert = one(records["certificates"], id=ref["certificate_id"])
        check(front["accepted"] == source_line["accepted"] and front["reported"] == old["reported"],
              "SHIFT_FRONT")
        tasks.append(dict(work_id=key, front=front["zone"], issue=front["work_revision"],
                          new_m2=front["reported"], rework_m2=source_line["rework"],
                          documented_m2=source_line["documented"], prior_accepted_m2=old["accepted"],
                          accepted_m2=front["accepted"], pending_m2=front["waiting"], record=ref["record"],
                          qa_recheck=cert["record_no"] in rechecks))
    check([r["work_id"] for r in tasks if r["qa_recheck"]] == ["WK-B4-1", "WK-B4-2"], "SHIFT_QA")
    overlap = overlapping_timesheet()
    check(overlap["summary"]["known_person_hours"] == 2 and overlap["summary"]["labor_overlaps"] == 2,
          "SHIFT_OVERLAP")
    labor = final["R01"]["data"]["people"]
    check(one(labor, person_id="P2")["known_hours"] == 8 and initial["R01"]["summary"]["unexplained_minutes"] == 60,
          "SHIFT_LABOR")
    shifts = table(packets["R05"], "shifts")
    operating = machines(final["R05"], shifts)
    check(one(operating, machine="MX06", shift="S2")["issued_l"] == 40
          and one(final["R05"]["rows"], subject="P-BOUND")["shift_id"] == "S3", "SHIFT_BOUNDARY")
    briefing = final["R04"]["summary"]
    check(briefing["common"] == briefing["present"] == 15 and initial["R04"]["summary"]["common"] == 14,
          "SHIFT_ROSTER")
    report = dict(synthetic=True, issued=False, scope="B", recipient="R17", shifts=["S1", "S2"],
                  work=tasks, change=late["ref"], before=before["summary"], after=accepted["summary"],
                  recheck=rechecks, prior_exceptions=held, labor=labor, equipment=operating,
                  overlap=overlap["summary"], quantities=planned,
                  roles={k: dict(initial=initial[k]["summary"], corrected=final[k]["summary"],
                                 trace=final[k]["trace"], corrected_sha256=proof.digest(final[k])) for k in codes})
    if output is not None:
        publish(output, report, dict(
            work=("Sản lượng", "m² theo nhật ký và biên bản. Cột qa_recheck đánh dấu dòng cần QA/QC xem lại.", tasks),
            labor=("Giờ công", "Chỉ những khoảng có căn cứ của nhóm P2 và P9. Chưa đủ để suy tổng nhân lực.", labor),
            equipment=("Ca máy", "Đọc theo nhật trình, cấp và trả nhiên liệu. Tách phiếu đúng 04 giờ sang S3.", operating),
            pending=("Chứng từ cần kiểm", "Lần đầu, trước khi nhận chứng từ sửa. Tra lại từng mã trong report.json.",
                     [{k: v for k, v in r.items() if k != "evidence"} for r in held])))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    result = run(parser.parse_args().output)
    print(json.dumps({key: result[key] for key in ("before", "after", "recheck", "quantities")}, ensure_ascii=False))
