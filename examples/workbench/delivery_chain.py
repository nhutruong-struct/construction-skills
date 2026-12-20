"""Replay the independent BIM, permit and operating registers for a changed IFC file."""
import argparse
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path

from examples.workbench import asset_requirements as assets
from examples.workbench import permit_operations, practice
from examples.workbench.replay import one, publish, run_role, table
from servers.storage import check


def coverage(block):
    rules = run_role("R34", **block["R34"])
    package = dict(block["R35"], rule_evidence=rules["data"]["asset_evidence"])
    result = run_role("R35", **package)
    expected = {r["asset_id"] for r in package["register"]}
    good = {r["asset_id"] for r in result["data"]["assets"]}
    check(len(expected) == result["summary"]["register_assets"] == 50 and
          len(good) == result["summary"]["valid_assets"] and
          expected - good == set(result["data"]["missing_assets"]), "REGISTER_INDEPENDENCE")
    return result


def verified(record, payload):
    row = one(record["data"]["files"], package="P01")
    check(row["verified"] is True and row["verification"] == "content" and
          row["checked_sha256"] == row["received_sha256"] == row["sha256"] == sha256(payload).hexdigest(),
          "FILE_REVIEW_REQUIRED")
    return row


def operations(approved, requirement, facility, body):
    """The pilot mapping is explicit for these two assets only. Other records are out of this check."""
    file = verified(approved,body)
    matched = []
    for code in ("EQ-01", "EQ-02"):
        evidence = one(approved["data"]["assets"], asset_id=code)
        declared = one(requirement["data"]["assets"], asset_id=code)
        incoming = one(facility["assets"], asset_id=code)
        check(evidence["sha256"] == file["sha256"] and
              evidence["level"] == declared["level"] == incoming["level"] and
              evidence["room"] == declared["room"] == incoming["room"] and
              declared["serial"] == incoming["serial"] and
              file["version"] == evidence["version"] == declared["file_revision"] == incoming["file_version"] and
              file["package"] == declared["package_id"] == incoming["package_id"] and
              file["revision"] == declared["package_revision"] == incoming["package_revision"] and
              (file["milestone"], declared["milestone"], declared["system_name"], incoming["system"]) ==
              ("M2","FM-PILOT","HVAC","VENT"), "ASSET_MAP_" + code)
        matched.append(dict(asset=code, serial=incoming["serial"], level=evidence["level"], room=evidence["room"],
                            version=file["version"], sha256=file["sha256"], mapping="MATCH-FM-01#" + code))
    return matched, run_role("R33",**facility)


def permit(file_link, *, received):
    """The permit department obtains its own response, independent of the BIM receipt."""
    source = permit_operations.permit()
    for key in ("requests","responses","sheets","receipts"):
        item = one(source[key],round_no=2)
        check(item["sheet"] == file_link["sheet"] and item["sheet_revision"] == file_link["sheet_revision"]
              and item["package_id"] == file_link["package"] and item["package_revision"] == file_link["revision"],
              "PERMIT_SHEET")
        item.update(file_version=file_link["version"])
    if not received:
        source["receipts"] = [r for r in source["receipts"] if r["round_no"] != 2]
    result = run_role("R32", **source)
    current = one(result["data"]["rounds"], round_no=2)
    check(current["receipt_id"] == ("BN-02" if received else None)
          and current["receipt_id"] != file_link["receipt_id"] and current["delta_m2"] == 0,
          "PERMIT_SEPARATE_RECEIPT")
    return dict(sheet=current["sheet"],revision=current["sheet_revision"],version=current["file_version"],
                area_m2=current["drawing_m2"],bim=file_link["receipt_id"],permit=current["receipt_id"],
                pending=result["summary"]["pending"])


def run(output=None):
    walls = run_role("R34", **assets.wall_scope())
    check([walls["summary"][k] for k in ("objects","applies","outside","undetermined","passed","failed")]
          == [12,7,4,1,5,2], "WALL_RULE_POPULATION")
    phases = assets.asset_change()
    coverage_a,coverage_b = (coverage(phases[k]) for k in ("before","after"))
    old, conflict, new = (run_role("R31",s) for s in ("base","invalid","revised"))
    raw = [b64decode(one(table(practice.case("R31",s),"files"), package="P01", version=v)["content_base64"], validate=True)
           for s,v in (("base","V02"),("revised","V03"))]
    former,current = verified(old,raw[0]),verified(new,raw[1])
    blocked = one(conflict["data"]["files"],package="P01")
    check(former["name"] == current["name"] and former["revision"] == current["revision"]
          and former["sha256"] != current["sha256"] and not blocked["verified"]
          and not any(r["package"]=="P01" for r in conflict["data"]["assets"]) and
          new["data"]["reopen"] == ["P04","P05"], "CONTENTS_CHANGED")
    previous,first = operations(old, coverage_a, permit_operations.facility(), raw[0])
    changed,second = operations(new, coverage_b, permit_operations.moved_equipment(), raw[1])
    _,third = operations(new, coverage_b, permit_operations.moved_equipment(closed=True), raw[1])
    check([row["asset"] for row in changed if row["room"] != one(previous,asset=row["asset"])["room"]]
          == ["EQ-01"], "MOVE_SCOPE")
    permits = [permit(new["data"]["sheet_links"][0],received=r) for r in (False,True)]
    handover = []
    for stage,doc in (("before",first),("move",second),("verified",third)):
        s=doc["summary"]
        check((s["due"],s["on_time"],s["on_time_pct"]) == (11,9,81.82),"FM_PERIOD")
        handover.append(dict(stage=stage,due=s["due"],on_time=s["on_time"],percent=s["on_time_pct"],
                             held=s["held_orders"],orders=[r["work_id"] for r in doc["data"]["shift_handover"]]))
    check([set(r["orders"]) for r in handover] == [{"WO-11","WO-12"},{"WO-11","WO-12"},{"WO-11"}],
          "FM_CARRYOVER")
    report = dict(synthetic=True,issued=False,files=[former,blocked,current],reopen=new["data"]["reopen"],
                  review_rules=walls["summary"],scope_changes=walls["data"]["changed_scope"],
                  coverage=[dict(d["summary"], missing=d["data"]["missing_assets"]) for d in (coverage_a,coverage_b)],
                  assets=previous+changed, permits=permits, handover=handover,
                  on_hold=one(second["data"]["shift_handover"],work_id="WO-12"))
    if output is not None:
        publish(output,report,dict(
            versions=("Phiên bản", "Cùng P01.ifc và R2, so từng dấu nội dung với biên nhận và phiếu kiểm.",report["files"]),
            scope=("Phạm vi", "Tách nhóm tường chưa phân loại khỏi nhóm không áp dụng.",[walls["summary"]]),
            coverage=("Độ đầy đủ", "Danh mục độc lập 50 thiết bị, ngưỡng 95% trong bài thử.",report["coverage"]),
            equipment=("Bàn giao", "MATCH-FM-01 liên kết hai thiết bị với hai phiên bản.",report["assets"]),
            permits=("Giấy phép", "KT-01 vòng hai cần biên nhận trên kênh riêng.",permits),
            work=("Chuyển ca", "Tháng 7 tính 11 phiếu. WO-12 từ tháng 6 vẫn phải chuyển ca.",handover)))
        for name, stream in zip(("V02","V03"),raw,strict=True):
            folder = Path(output) / name
            folder.mkdir()
            with (folder/"P01.ifc").open("xb") as dest:
                dest.write(stream)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path)
    result = run(parser.parse_args().output)
    print(json.dumps({k:result[k] for k in ("coverage","reopen","permits","handover")},ensure_ascii=False))
