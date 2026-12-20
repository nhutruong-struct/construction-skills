"""Follow EQ-01 from linked exports to local print proofs. No running design application."""
import argparse
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path

from examples.workbench import advisory, airflow_review, csi_chain, extended, practice, proof, trial
from examples.workbench import print_coordination as pc
from examples.workbench.print_sample import measure_segment
from examples.workbench.replay import invoke, one, publish, run_role, table
from servers import runtime
from servers.review_assets import fingerprint
from servers.storage import check, encode


def _batch(drawings, review):
    """Feed the reviewed sheet numbers into the Hub proposal with a fresh preflight."""
    case = advisory.batch_case("demo-roles")
    a = case["assets"]
    catalog, selected, manifest = [], [], []
    for item in review["data"]["sheets"]:
        key, revision = item["sheet_id"], item["revision"]
        original = one(drawings["assets"]["pc-register"]["sheets"], id=key, revision=revision)
        check(item["state"] == "ready_for_review" and original["number"] == item["number"], "CHECK_SHEET_" + key)
        title = original["title"]
        info = dict(sheet_id=key, sheet_no=item["number"], revision=revision)
        catalog.append(dict(info, title=title, current=True, valid_until="2026-07-31"))
        selected.append(dict(info, filename=f"{item['number']}-{revision}.pdf"))
        manifest.append(dict(sheet_no=item["number"], title=title, revision=revision, title_block="TB-A3",
                             viewport_inside="yes", missing_tags="0"))
    a["adv-sheets"].update(sheets=catalog)
    a["adv-set"].update(sheets=selected)
    a["adv-manifest"].update(rows=manifest)
    a["adv-checklist"].update(title_blocks=["TB-A3"])
    for key in ("adv-dest", "adv-set", "adv-sheets", "adv-preflight"):
        a[key].update(as_of=review["data"]["as_of"])
    for key, asset in (("document", "adv-sheets"), ("set", "adv-set"), ("destination", "adv-dest"),
                       ("manifest", "adv-manifest"), ("checklist", "adv-checklist")):
        a["adv-preflight"]["fingerprints"][key] = fingerprint(a[asset])
    draft = extended.execute(trial.packet("docs_propose_batch", case))["data"]
    check(not any(draft[k] for k in ("sent", "executable", "write_allowed")), "DRAFT_ONLY")
    return draft["draft"]["files"]


def _cad_and_package():
    sample = Path(__file__).resolve().parents[2] / "skills/cad-shopdrawing/examples/case.json"
    data = json.loads(sample.read_bytes())["input"]
    data.update(source="S-01", details=data["details"][:1])
    data["paper"].update(scale=50)
    data["details"][0].update(code="CHK-01")
    ctx = extended.Scratch("read_only")
    try:
        plan = runtime.run(ctx, "cad_shopdrawing", data)
    finally:
        ctx.connection.close()
    shape = one(plan["details"], code="CHK-01")
    model = one(shape["lines"], id="A6")["length_mm"]
    segments = [one(shape["lines"], id=key)["length_mm"] for key in ("A2", "A4")]
    check(sum(segments) == model == 3000, "CAD_CHAIN")
    job = pc.shop_job()
    for item, length in zip(job["assets"]["pc-dim"]["dimensions"][0]["segments"], segments, strict=True):
        item["actual"] = int(length)
    review = proof.invoke("shopdrawing_package_review", job)
    check(review["summary"]["passed_segments"] == 2 and review["summary"]["open_rfis"] == 0, "SHOP_CHAIN")
    return plan, review, _batch(job, review)


def _receipt(case, actual):
    received, = table(case, "receipts")
    check(received["sha256"] == proof.digest(actual) and received["result"] == actual, "STALE_RECEIPT")
    return invoke(case)


def audit_mappings(sheets, proofs, links):
    """Cross-discipline mapping is explicit. Never infer a match by sheet order or proximity."""
    pending = []
    for sheet in sheets:
        if not sheet["changed"]:
            continue
        key = sheet["subject"]
        paper = one(proofs, subject=key)
        for view in sheet["views"]:
            matches = [r for r in links if r.get("sheet_id") == key and r.get("view_id") == view
                       and r.get("equipment_id") == paper["equipment_id"] in sheet["affected_equipment"]
                       and r.get("level") == paper["level"] == sheet["level"]
                       and r.get("model_revision") == paper["revision"] == sheet["revision"]
                       and r.get("guid") == "MEP-NEW-01" and r.get("model_id") == "MEP"]
            code = f"{paper['equipment_id']}/{key}/{view}"
            if len(matches) != 1 or not any(c["view_id"] == view for c in paper["checks"]):
                pending.append(dict(code=code, reason="view_mapping", recipient="R29"))
            if paper["pdf_sha256"] != sheet["pdf_sha256"]:
                pending.append(dict(code=code, reason="pdf_changed", recipient="R36"))
    return pending


def _prints(stage, package, batch, catalog, links):
    case = practice.case("R36", stage)
    paper = _receipt(case, package)
    pending = audit_mappings(catalog, paper["rows"], links)
    files, measurements = {}, []
    for exp in batch:
        key = exp["sheet_id"]
        pdf = one(table(case, "pdfs"), sheet_id=key, sheet_revision=exp["revision"], filename=exp["filename"])
        payload = b64decode(pdf["content_b64"], validate=True)
        line = one(paper["rows"], subject=key)
        test, = line["checks"]
        size = measure_segment(payload, key, test["view_id"], test["reference_id"])
        check(sha256(payload).hexdigest() == line["pdf_sha256"]
              and abs(size - test["measured_mm"]) < 0.00001, "PDF_REPLAY")
        files[exp["filename"]] = payload
        measurements.append(dict(test, sheet=key, filename=exp["filename"], note=line["detail"],
                                 sha256=line["pdf_sha256"], holding=line["holding_sheets"],
                                 recipient=line["recipient"]))
    return dict(measured_mm=one(measurements, sheet="S-01")["measured_mm"], pending=pending,
                measurements=measurements,
                held=[r["subject"] for r in paper["rows"] if r["outcome"] != "pass"],
                independent=one(paper["rows"], subject="S-03")["pdf_sha256"]), files


def _tables(report, csi, sheets, topics):
    """Prepare a review workbook from the same records and measurements as the JSON report."""
    runs = []
    for product, item in sorted(csi["products"].items()):
        for index, run in enumerate(item["runs"]):
            runs.append({"Ứng dụng": product, "Phiên bản mẫu": run["version"],
                         "Lần sửa": run["revision"], "Lần tính": run["run_id"], "Trạng thái": run["status"],
                         "Hệ trục": run["axis"], "Dấu": run["sign"], "Trường hợp tải": run["load_case"],
                         "Tổ hợp": run["combination"], "Đơn vị nguồn": run["unit"],
                         "Chênh C04 so với bản đầu (kN)": item["delta_kn"] if index else None,
                         "SHA-256 bảng gán tải": run["assignments_sha256"]})
    transfer = csi["transfer"]
    reaction = [{"Cấu kiện": transfer["source_member"], "Điểm": transfer["element"],
                 "Thành phần": transfer["component"], "Tổ hợp": transfer["combination"],
                 "ETABS (kN)": transfer["normalized_source"], "SAFE (kN)": transfer["normalized_target"],
                 "Chênh (kN)": transfer["delta"], "Căn cứ": transfer["basis"],
                 "Bảng ghép": transfer["mapping_source"], "Nguồn": transfer["source"],
                 "Bên nhận": transfer["destination"]}]
    loads = [{"Thời điểm": label, "Phiếu": row["issue"], "Yêu cầu (kN)": row["expected_kn"],
              "Đã gán (kN)": row["assigned_kn"], "Còn thiếu (kN)": round(row["expected_kn"] - row["assigned_kn"], 6)}
             for label, row in zip(("Trước thay đổi", "Chờ cập nhật", "Đã cập nhật"), report["loads"], strict=True)]
    air = [{"Điểm đo": p["point"], "Mã đối tượng": p["element"], "Thiết kế A (L/s)": p["before_lps"],
            "Thiết kế B (L/s)": p["after_lps"], "Đo (L/s)": p["measured_lps"], "Chênh (L/s)": p["delta_lps"]}
           for p in report["points"]]
    catalog = [{"Tờ": r["subject"], "Lần sửa": r["revision"], "Tầng": r["level"],
                "Tờ trước": r["old_sheet"], "Khung nhìn": ", ".join(r["views"]),
                "Thiết bị ảnh hưởng": ", ".join(r["affected_equipment"]),
                "Thay đổi": "Có" if r["changed"] else "Không", "Người nhận": r["recipient"]}
               for r in sheets]
    links = [{"Chủ đề": r["subject"], "Chủ đề hiện tại": r["current_topic_id"], "Thiết bị": r["equipment_id"],
              "Khu vực": r["zone"], "Trạng thái": r["state"], "Kết quả": r["detail"], "Người nhận": r["recipient"]}
             for r in topics["rows"]]
    prints = []
    for stage in ("first", "corrected"):
        for r in report[stage]["measurements"]:
            prints.append({"Tờ": r["sheet"], "Bản thử": "Ban đầu" if stage == "first" else "Sau sửa",
                           "Tệp": stage + "/" + r["filename"], "Trang": r["page"], "Khung nhìn": r["view_id"],
                           "Đoạn": r["reference_id"], "Tỷ lệ": "1:" + str(r["scale"]),
                           "Đối chứng (mm)": r["expected_mm"], "Đo (mm)": r["measured_mm"],
                           "Chênh (mm)": r["delta_mm"], "Dung sai (mm)": r["tolerance_mm"],
                           "Chờ tờ": ", ".join(r["holding"]), "Nhận xét": r["note"],
                           "Người nhận": r["recipient"], "SHA-256": r["sha256"]})
    return dict(
        print_checks=("In thử", "R36 · So cùng tờ, khung và đoạn đánh dấu trên hai PDF. Chưa in giấy.", prints),
        sheets=("Tờ và khung nhìn", "R29 · Kiểm cả các tờ ngoài phạm vi thay đổi.", catalog),
        topics=("Phối hợp", "R30 · Đối chiếu từng cặp đối tượng với chủ đề BCF cũ.", links),
        airflow=("Lưu lượng", "R28 · Đối chiếu từng cửa gió theo thiết kế B, không bù trừ giữa các cửa.", air),
        loads=("Tải thiết bị", "R27 · EQ-01, tầng L1. Phần thiếu theo từng gối nằm trong report.json.", loads),
        csi_runs=("Bản trích CSI", "R27 · Bốn cặp bản trích độc lập. Mỗi cặp gồm hai lần tính.", runs),
        transfer=("Chuyển phản lực", "R27 · Đã đổi dấu và đơn vị. Chênh phản lực độc lập với tải EQ-01.", reaction),
    )


def run(output=None):
    if output is not None and Path(output).exists():
        raise FileExistsError(output)
    csi = csi_chain.run()
    before, held, after = (run_role("R27", stage) for stage in ("base", "invalid", "revised"))
    check(not held["summary"]["results_ready"] and after["summary"]["results_ready"], "LOAD_HOLD")
    loads = [one(x["rows"], subject="EQ-01", level="L1") for x in (before, held, after)]
    reaction = {p["assignment_id"]: p["delta_kn"] for p in held["data"]["supports"] if p["equipment_id"] == "EQ-01"}
    check(reaction == {"L11": 1.92, "L12": 1.28}, "LOAD_TRACE")
    air_a = airflow_review.run("base")["airflow"]["rows"]
    air_b = airflow_review.run("revised", offset=True)["airflow"]["rows"]
    differences = []
    for item in air_a:
        curr = one(air_b, equipment=item["equipment"], element=item["element"], level=item["level"])
        if item["equipment"] == "EQ-01":
            check(item["issue"] == "A" and curr["issue"] == "B" and curr["sheet"] == "M-101", "MEP_BASIS")
            differences.append(dict(point=item["point"], element=item["element"], before_lps=item["design_lps"],
                                    after_lps=curr["design_lps"], measured_lps=curr["measured_lps"],
                                    delta_lps=curr["delta_lps"]))
        else:
            check(item["design_lps"] == curr["design_lps"] == 50 and curr["outcome"] == "pass", "MEP_OTHER")
    check([d["delta_lps"] for d in differences] == [-6, 6], "TERMINAL_DIFFERENCES")
    sheets = practice.case("R29", "revised")
    catalog = invoke(sheets)["rows"]
    links = table(sheets, "relations")
    change, = table(sheets, "changes")
    check((change["equipment_id"], change["level"], change["old_mm"], change["new_mm"]) ==
          ("EQ-01", "L1", 250, 300), "MODEL_CHANGE")
    fed = proof.invoke("bim_federation_preflight", pc.federation_job())
    topics = _receipt(practice.case("R30", "revised"), fed)
    mapped = one(topics["rows"], subject="BCF-05", equipment_id="EQ-01", zone="L1")
    check(mapped["outcome"] == "pass" and ["MEP", "R03", "M-NEW-05"] in mapped["current_pair"], "TOPIC_GUID")
    cad, shop, batch = _cad_and_package()
    wrong, first = _prints("invalid", shop, batch, catalog, links)
    right, corrected = _prints("revised", shop, batch, catalog, links)
    check(wrong["held"] == ["S-01", "S-02"] and not right["held"] and not right["pending"]
          and wrong["independent"] == right["independent"], "DEPENDENT_SHEETS")
    incomplete = [r for r in links if r["sheet_id"] != "S-02"]
    missing, _ = _prints("revised", shop, batch, catalog, incomplete)
    check(missing["pending"] == [dict(code="EQ-01/S-02/V-02", reason="view_mapping", recipient="R29")],
          "MISSING_MAPPING")
    check(all(one(d["rows"], subject="EQ-02", level="L2")["assigned_kn"] == 8 for d in (before, held, after))
          and one(topics["rows"], subject="BCF-07", equipment_id="EQ-02")["state"] == "stable", "INDEPENDENT_EQ")
    report = dict(project="DEMO", scope="B", synthetic=True, issued=False, csi=csi["summary"],
        reference=dict(change=change["id"], load="MEP-11/M02", mep="M-101/B", model=change["new_guid"],
                       bcf_element="M-NEW-05", topic=mapped["subject"], print_package="R03"),
        loads=[dict(issue=r["issue"], expected_kn=r["expected_kn"], assigned_kn=r["assigned_kn"]) for r in loads],
        supports_kn=reaction, points=differences,
        sheets={r["subject"]: r["views"] for r in catalog if r["changed"]},
        unchanged=[r["subject"] for r in catalog if not r["changed"]],
        topics=topics["summary"], split=[r["subject"] for r in topics["rows"] if r["state"] == "split"],
        proposal=batch, first=wrong, corrected=right, missing=missing["pending"],
        independent=dict(equipment="EQ-02", level="L2", assigned_kn=8, design_lps=50, topic="BCF-07"))
    if output is not None:
        folder = Path(output)
        publish(folder, report, _tables(report, csi, catalog, topics))
        for label, files in (("first", first), ("corrected", corrected)):
            (folder / label).mkdir()
            for key, body in files.items():
                (folder / label / key).write_bytes(body)
        for name, doc in (("cad", cad), ("shop", shop), ("csi", csi), ("topics", topics)):
            (folder / (name + ".json")).write_bytes(encode(doc))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    print(json.dumps(run(parser.parse_args().output), indent=2, ensure_ascii=False))
