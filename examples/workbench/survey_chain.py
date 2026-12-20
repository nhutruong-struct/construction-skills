"""Replay two surveys, their affected design inputs and a downstream shop-drawing review."""
import argparse
from decimal import Decimal
from html import escape
import json
from pathlib import Path

from examples.workbench import ground_references, packages, proof, room_openings, survey_epochs
from examples.workbench.replay import one, publish, run_role
from servers.storage import check


def shop_check(doors, furniture):
    """Review the receiving drawing using a separate register, target size and RFI log."""
    a = {"design-r02": dict(D02=900, D03=900, unit="mm", convention="opening")}
    basis = packages._source(a, "design-r02", "R02", "Chiều rộng ô cửa · mm")
    scope = dict(scope="B", discipline="ARC", package_revision="R02")
    sheets, chains, issues = [], [], []
    for n, revision, item in ((1,"R02","D02"),(2,"R01","D03")):
        sheet, view, key = f"A-0{n}", f"AV-0{n}", f"arch-0{n}"
        w = one(doors["rows"], subject=item, sheet=sheet, view_id=view, drawing_revision=revision)
        a[key] = dict(sheet=sheet, view=view, room=w["room"], revision=revision,
                      doors=[d for d in doors["rows"] if d["sheet"] == sheet],
                      cabinets=[r for r in furniture["rows"] if r["sheet"] == sheet])
        control = packages._source(a, key, revision, f"{sheet}/{view}")
        sheets.append(dict(id=sheet, number=sheet, title="Mặt bằng cửa " + w["room"], revision=revision,
                           owner="Nhóm triển khai", reviewer="Chủ trì kiến trúc", due="2026-08-03",
                           source=control, references=[dict(id="BASIS", revision="R02")],
                           chain_ids=[item], detail_ids=[], dimension_exempt_reason=None, required_checks=[],
                           layout=dict(title_block=True, scale=True, viewport=True, print=True)))
        chains.append(dict(id=item, object_id=item, sheet=sheet, sheet_revision=revision, unit="mm",
                           tolerance=1, total_tolerance=1, source=control,
                           segments=[dict(id="OPEN", expected=a["design-r02"][item], actual=w["measured_width_mm"])]))
        for row in a[key]["doors"] + a[key]["cabinets"]:
            check(row["room"] == w["room"] and row["drawing_revision"] == revision
                  and row["view_id"] == view and row["epoch"] == w["epoch"], "ROOM_VIEW_TRACE")
            if row["outcome"] != "pass" and row["subject"] != item:
                key_id = row["subject"]
                question = ("Xin kiểm lại chiều mở cửa trên mặt đứng." if key_id == "D01"
                            else "Xin xác nhận lại ô lắp tủ theo trích đo và hai khe lắp.")
                issues.append(dict(id="RFI-" + key_id, status="open", object_id=key_id, question=question,
                                   affected=[dict(sheet=sheet, revision=revision)], location=w["room"],
                                   owner="Chủ trì kiến trúc", due="2026-08-01", references=[control], resolution=None))
    a.update(register=dict(profile="shop-register-v1", **scope, sheets=sheets),
             bases=dict(profile="shop-references-v1", **scope, references=[
                 dict(id="BASIS", kind="design", status="allowed", basis_checked=True, source=basis)]),
             details=dict(profile="shop-details-v1", **scope, details=[]),
             questions=dict(profile="shop-issues-v1", **scope, issues=issues),
             checks=dict(profile="shop-checks-v1", **scope, dimensions=chains, checks=[]))
    args = dict(scope="B", discipline="ARC", drawing_register_id="register", references_id="bases",
                details_id="details", issue_log_id="questions", evidence_ids=["checks"],
                previous_register_id=None, as_of="2026-07-31")
    return proof.invoke("shopdrawing_package_review", dict(args=args, assets=a))


def water_transfer(benchmarks, incoming):
    """Only accept a confirmed mapping for this epoch, height datum and source revision."""
    src = one(benchmarks, benchmark="BM1", epoch="E2")
    target = one(incoming["benchmarks"], benchmark="BM1", epoch="E2")
    check(src["confirmed"] and target["confirmed"] and src["unit"] == target["unit"] == "m"
          and src["vertical"] == target["height_system"] == "LOCAL-H"
          and (src["revision"], target["revision"]) in (("A","R01"),("B","R02"))
          and src["height_m"] == target["elevation"], "DATUM_RECONCILIATION")
    return run_role("R23", **incoming)


def _scope(records):
    """Schematic links only. Fixed positions carry no survey coordinates or dimensions."""
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="498" viewBox="0 0 1080 498">',
             '<title>Phạm vi phải kiểm lại · sơ đồ liên kết hồ sơ</title>',
             '<rect width="1080" height="498" rx="18" fill="#102c38"/>',
             '<g fill="#fff" font-family="Segoe UI,Arial,sans-serif">',
             '<text x="38" y="52" font-size="27" font-weight="600">Phạm vi kiểm lại · E2</text>',
             '<text x="38" y="81" font-size="16" fill="#abcbd3">Dữ liệu giả định   /   Sơ đồ liên kết hồ sơ, không theo tỷ lệ</text>']
    for n, label in enumerate(("Nguồn thay đổi","Đối tượng","Hồ sơ cần kiểm","Người nhận")):
        parts.append(f'<text x="{38+n*260}" y="130" fill="#6ce0cc" font-size="16">{label}</text>')
    for i, row in enumerate(records):
        y = 152 + i*64
        for n, v in enumerate(row):
            x = 35 + n*260
            parts.append(f'<rect x="{x}" y="{y}" rx="8" width="226" height="48" fill="#204655"/>')
            parts.append(f'<text x="{x+12}" y="{y+30}" font-size="16">{escape(v)}</text>')
            if n < 3:
                parts.append(f'<path d="M{x+230} {y+24} h24 m-7 -5 l7 5 -7 5" stroke="#73dfca" fill="none" stroke-width="2"/>')
    return "".join(parts) + "</g></svg>"


def run(output=None):
    first = {code:run_role(code) for code in ("R21","R22","R23","R24","R25")}
    updated = survey_epochs.changed_benchmark()
    level, points = (run_role(code, **updated[code]) for code in ("R21","R22"))
    marks = level["data"]["benchmarks"]
    check(marks == points["data"]["benchmarks"], "SURVEY_BENCHMARK_REGISTER")
    observation = water_transfer(marks, ground_references.changed_benchmark())
    mark = one(marks, benchmark="BM1", epoch="E2")
    height_mm = int((Decimal(str(mark["height_m"])) - Decimal("100.000")) * 1000)
    check(height_mm == 10 and mark["change_mm"] == height_mm, "SURVEY_BENCHMARK")
    changed = []
    for code, doc, keys, field in (("R21",level,("L1","L2"),"closure_mm"),
                                   ("R22",points,("P7","007","7","P8"),"dz_mm"),
                                   ("R23",observation,("OBS-01","OBS-02","OBS-03","OBS-04"),"water_m")):
        for ref in keys:
            before = one(first[code]["rows"], subject=ref)
            after = one(doc["rows"], subject=ref)
            v1,v2 = before[field],after[field]
            delta = None
            if ref == "P8":
                check(v1 is v2 is None and after["outcome"] == "unknown", "POINT_NOT_OBSERVED")
            else:
                delta = float((Decimal(str(v2))-Decimal(str(v1))) * (1000 if field=="water_m" else 1))
                check(delta == (height_mm if ref in ("L1","P7","OBS-01","OBS-02") else 0), "SURVEY_CHANGE")
            changed.append(dict(role=code, ref=ref, field=field, before=v1, after=v2, difference_mm=delta,
                                outcome=after["outcome"], recipient=after["recipient"]))
    check(observation["data"]["affected_calculations"] == ["FND-01","FND-02"]
          and points["data"]["impact"]["dossiers"] == ["BB-P7"] and level["summary"]["outside"] == 1,
          "SURVEY_IMPACT")
    rooms = room_openings.room_change()
    check(rooms["R24"]["room_aliases"] == rooms["R25"]["room_aliases"], "ROOM_REGISTER")
    doors, cabinets = (run_role(k, **rooms[k]) for k in ("R24","R25"))
    shop = shop_check(doors,cabinets)
    revised = shop_check(first["R24"],first["R25"])
    check((shop["summary"]["open_rfis"],shop["summary"]["failed_segments"],shop["summary"]["held_sheets"])
          == (2,1,1) and revised["summary"]["ready_for_review"] == 2, "ARCH_REVIEW")
    room_rows = []
    for code,doc in (("R24",doors),("R25",cabinets)):
        for row in doc["rows"]:
            final = one(first[code]["rows"],subject=row["subject"])
            room_rows.append(dict(role=code, **{k:row[k] for k in ("subject","room","level","epoch","sheet","view_id",
                                  "drawing_revision","width_delta_mm","outcome")}, revised_mm=final["width_delta_mm"]))
    utilities = run_role("R26", "invalid")["data"]["clearances"]
    check(one(utilities, tree_id="T07")["shortfall_m"] == 0.15 and one(utilities,tree_id="T08")["endpoint"] == "C",
          "UTILITY_CLEARANCE")
    links = [("BM1 · E2 (+10 mm)","T01 · tuyến L1","HS-L1 · khép 12 mm","Chủ trì khảo sát"),
             ("BM1 · E2 (+10 mm)","T01 · P7","BB-P7 · MB-01","Trắc đạc hoàn công"),
             ("BM1 · E2 (+10 mm)","BH01 · 08h, 14h","FND-01, FND-02","Chủ trì địa kỹ thuật"),
             ("P101 → P201","D01, D02 · tủ T01","A-01 · AV-01, EV-01","Kiến trúc, nội thất"),
             ("UT-1 · U02","T07 · đoạn B-C","Thiếu 0,15 m","Chủ trì cảnh quan")]
    questions = [
        dict(source="HS-L1",recipient="Khảo sát",request="Xin kiểm sổ trạm T01 theo BM1 bản B trước khi giao nền."),
        dict(source="BB-P7",recipient="Trắc đạc",request="Xin xác nhận MB-01 và mốc E2 của P7, bổ sung lần đo P8."),
        dict(source="BH01",recipient="Địa kỹ thuật",request="Hai dòng FND-01 và FND-02 đã dùng đúng đầu ống theo BM1 mới chưa?"),
        dict(source="A-01",recipient="Kiến trúc",request="Xin kiểm chiều mở D01 trên EV-01 và chiều rộng D02 trên AV-01."),
        dict(source="A-01",recipient="Nội thất",request="Xin kiểm ô tủ T01 tại đỉnh sau hoàn thiện và hai khe lắp."),
        dict(source="UT-1",recipient="Cảnh quan",request="Xin xác nhận đoạn B-C ở U02 và điểm đo ngang của T07.")]
    report = dict(synthetic=True,issued=False,mark=mark,changes=changed,questions=questions,
                  impact=dict(level=level["data"]["impact"],points=points["data"]["impact"],
                              calculations=observation["data"]["affected_calculations"]),
                  rooms=room_rows,utilities=utilities,shop=shop["data"]["sheets"],
                  revised=revised["data"]["sheets"],
                  source_checks={d["trace"]["tool"]:d["trace"]["sources"]
                                 for d in (level,points,observation,doors,cabinets,shop)})
    if output is not None:
        publish(output,report,dict(
            survey=("Chênh hai bản", "Cột field ghi đơn vị ban đầu. Chênh cùng quy về mm. P8 thiếu số đo.",changed),
            rooms=("Cửa và tủ", "Trích đo P201 theo mã phòng cũ P101, P102 là đối chứng.",room_rows),
            trees=("Cây và tuyến", "Khoảng cách theo m, mặt bằng LOCAL-XY. Không suy chiều sâu.",utilities),
            drawing=("Tờ liên quan", "Rà từng đoạn và yêu cầu làm rõ trước khi nhận bản sửa.",report["shop"]),
            requests=("Cần xác minh", "Câu hỏi nháp cho người nhận, chưa gửi.",questions)))
        with (Path(output)/"scope.svg").open("x", encoding="utf8") as stream:
            stream.write(_scope(links))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    print(json.dumps(run(parser.parse_args().output)["impact"],ensure_ascii=False))
