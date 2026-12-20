"""Replay the eight v0.26 discrepancies against the same synthetic records."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from examples.workbench import proof, trial
from servers.storage import check, encode

# Historical observations were reproduced from the sealed v0.26.0 source package.
CASES = (
    ("foreman", "WK-B4", "32 → 132 m²", "128 m²", "Tạm giữ sản lượng mới. Vẫn ghi nhận 8 giờ công.",
     "Hold new output. Retain 8 person-hours."),
    ("equipment-operator", "CV-18", "18 → 118", "118", "Chờ đối chiếu số chuyến. Giữ 5 giờ làm, 2 giờ chờ và 1 giờ bảo trì.",
     "Hold trip count. Keep 5 working, 2 waiting and 1 maintenance hour."),
    ("rebar-worker", "BO-11", "7 → 8", "0", "Chưa kết luận hết chênh lệch. Cần phiếu đếm lại.",
     "The discrepancy has not been cleared. Request a new count sheet."),
    ("site-qa-qc", "T01 · Q02", "LOT-1 ≠ LOT-9", "0", "Loại phiếu đo của LOT-9. Xét riêng căn cứ của LOT-1.",
     "Exclude the LOT-9 measurement. Assess evidence for LOT-1 separately."),
    ("construction-surveyor", "P7", "T99 · 2080-03-04", "pass", "Giữ chênh tọa độ. Chờ sổ đo để kiểm trạm và ngày.",
     "Keep the coordinate differences. Request the station and date log."),
    ("bim-manager", "P01 · R2", "SHA-256 bbb… ≠ ccc…", "pass", "Giữ P01 để đối chiếu nội dung tệp. Danh mục P02 vẫn khớp.",
     "Hold P01 for a content check. P02 still matches the register."),
    ("planning-engineer", "W31", "+100 m²", "100 / 900 m²", "Trong tuần làm 100 m². Thiếu số đầu kỳ nên chưa tính lũy kế và phần còn lại.",
     "100 m² this week. Missing opening balance. Cumulative and remaining quantities are unknown."),
    ("facility-manager", "WO-12", "2026-06-30", "WO-11", "Chuyển WO-11 và WO-12 sang ca sau. Tháng 7 vẫn có 9/11 phiếu đúng hạn.",
     "Carry WO-11 and WO-12 forward. July still has 9 of 11 orders on time."),
)


def alter(code, packet):
    assets, args = packet["assets"], packet["args"]
    if "source_id" in args:
        data = assets[args["source_id"]]
    if code in ("E01", "E02", "E03"):
        group, field, old, new = {"E01": ("work", "reported", 32, 132),
                                  "E02": ("output", "quantity", 18, 118),
                                  "E03": ("bundles", "counted", 7, 8)}[code]
        row = data[group][0]
        src = next(s for s in data["sources"] if s["source"] == row["source"])
        issued = assets[src["asset_id"]]
        check(sha256(encode(issued)).hexdigest() == src["digest"] and row[field] == old
              and {"table": group, "record": row} in issued["rows"], "INVALID_CONTROL_SOURCE")
        row[field] = new
    elif code == "E04":
        record = next(x for x in data["evidence"] if x["kind"] == "record" and x["inspection_id"] == "T01")
        other = dict(record, row_id="Q-A-LO9", document_id="TEST-LO9", kind="measurement",
                     material_lot="LOT-9", measurement={"value": 28, "unit": "MPa"}, locator="TN9")
        data["evidence"].append(other)
        src = next(s for s in data["sources"] if s["source"] == record["source"])
        issued = assets[src["asset_id"]]
        issued["rows"].append(dict(table="evidence", record=deepcopy(other)))
        src["digest"] = sha256(encode(issued)).hexdigest()
    elif code == "E05":
        assets[args["observed_id"]]["rows"][0].update(station="T99", date="2080-03-04")
    elif code == "E06":
        for table, letter in (("received", "b"), ("checks", "c")):
            item = assets[args["review_evidence_id"]][table][0]
            check(item["package_id"] == "P01", "INVALID_CONTROL_PACKAGE")
            item["sha256"] = letter * 64
    elif code == "E07":
        period = dict(period_start="2026-07-27", as_of="2026-07-31")
        for key in ("pc-plan", "pc-diary", "pc-qa", "pc-boq"):
            assets[key]["scope"].update(period)
            if key != "pc-boq":
                row = assets[key]["rows"][-1]
                row["Day"] = period["period_start"]
                assets[key]["rows"] = [row]
        assets["pc-schedule"]["data"]["scope"].update(period)
        assets["pc-schedule"]["summary"]["as_of"] = period["as_of"]
        assets["pc-diary"]["rows"][0].update(Ticket="T27", Gross=100)
        assets["pc-qa"]["rows"][0].update(Record="BB27", Accepted=90)
    elif code == "E08":
        data["orders"][-1].update(date="2026-06-20", due_on="2026-06-30")
    else:
        raise ValueError("UNKNOWN_EVIDENCE_CASE")


def verify(code, key, doc):
    summary = doc["summary"]
    if code in ("E01", "E02", "E03"):
        field = {"E01": "new_quantity_total", "E02": "trips", "E03": "difference"}[code]
        conflicts = doc["data"]["source_checks"]["conflicts"]
        check(summary[field] is None and any(c["row_id"] == key and c["differences"]
                                              for c in conflicts), code)
        if code == "E01":
            check(summary["known_person_hours"] == 8, code)
        if code == "E02":
            check([summary[k] for k in ("work_hours", "wait_hours", "maintenance_hours")] == [5, 2, 1], code)
    if code == "E04":
        check(summary["excluded_evidence"] == 1, code)
        current = next(r for r in doc["rows"] if r["subject"] == "T01" and r.get("case_revision") == "Q02")
        rejected = current["excluded_sources"]
        check(len(rejected) == 1 and rejected[0]["row_id"] == "Q-A-LO9"
              and all(lot in rejected[0]["reason"] for lot in ("LOT-1", "LOT-9"))
              and current["record_id"] == "BB-11", code)
    if code == "E05":
        p7 = next(r for r in doc["rows"] if r["subject"] == "P7")
        check(p7["coordinate_outcome"] == "pass" and not p7["handoff_ready"] and p7["outcome"] != "pass", code)
    if code == "E06":
        records = {r["subject"]: r for r in doc["rows"]}
        check(records["P01"]["outcome"] == "fail" and not records["P01"]["content_verified"]
              and records["P02"]["outcome"] == "pass", code)
    if code == "E07":
        check(summary["period_actual"] == 100 and summary["period_accepted"] == 90
              and summary["actual"] is None and summary["remaining"] is None, code)
    if code == "E08":
        check(summary["on_time"] == 9 and summary["due"] == 11 and summary["carryover_overdue"] == 1
              and sorted(r["work_id"] for r in doc["data"]["shift_handover"]) == ["WO-11", "WO-12"], code)


def cases():
    original = proof.specifications()
    for index, (role, key, change, prior, vi, en) in enumerate(CASES, 1):
        code = f"E{index:02d}"
        spec = original["vn-" + role]
        packet = trial.packet(spec["tool"], deepcopy(spec["base"][0]))
        alter(code, packet)
        yield dict(code=code, role="vn-" + role, key=key, change=change, prior=prior,
                   vi=vi, en=en, packet=packet)


def public_cases():
    records = []
    for item in cases():
        p = item["packet"]
        doc = trial.sample(p["tool"], dict(p, expect={}))
        verify(item["code"], item["key"], doc)
        records.append(dict(item, result=doc))
    return records


def run(out=None):
    if out is not None:
        out.mkdir(parents=True, exist_ok=False)
    evidence = {}
    for item in public_cases():
        code, packet = item["code"], item["packet"]
        result = proof.invoke(packet["tool"], packet, out / code if out else None)
        check(result == item["result"], "EVIDENCE_REPLAY_MISMATCH " + code)
        evidence[code] = dict(tool=packet["tool"], key=item["key"], sha256=proof.digest(result))
    return evidence


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, help="New directory for synthetic cases only")
    print(json.dumps(run(cli.parse_args().output), ensure_ascii=False, indent=2))
