"""Synthetic model revisions, topic inheritance and vector PDF print checks."""

from base64 import b64encode
from copy import deepcopy
from hashlib import sha256

from examples.workbench import coordination, packages
from servers.storage import encode


def _receipt(key, tool, job, worker):
    from examples.workbench.trial import Samples
    from servers.reviews import Sources

    sources = Sources(Samples(job["assets"]))
    result = worker(tool, job["args"], sources)
    result["trace"] = sources.trace(tool, job["args"])
    return dict(id=key, scope="B", result_id=key + "-result", sha256=sha256(encode(result)).hexdigest(), result=result)


def _sheet_register():
    from examples.workbench.print_sample import sheet_pdf

    changes = [dict(id="CHANGE-EQ01", equipment_id="EQ-01", level="L1", model_id="MEP", before_revision="R02",
                    after_revision="R03", old_guid="MEP-OLD-01", new_guid="MEP-NEW-01", old_mm=250, new_mm=300,
                    unit="mm", approved=True, record="PC-01#2")]
    objects = [
        dict(id=f"OBS-{phase}-{i}", phase=phase, equipment_id=f"EQ-{i:02}", level=f"L{i}", model_id="MEP",
             model_revision=revision, guid=guid, size_mm=mm, unit="mm")
        for phase, revision, guid, i, mm in (("before", "R02", "MEP-OLD-01", 1, 250),
                                             ("after", "R03", "MEP-NEW-01", 1, 300),
                                             ("before", "R02", "MEP-SAME-02", 2, 250),
                                             ("after", "R03", "MEP-SAME-02", 2, 250))
    ]
    sheets, relations, renames, exports = [], [], [], []
    for i in range(1, 11):
        sheet, view = f"S-{i:02}", f"V-{i:02}"
        affected = i <= 2
        level = "L1" if affected else "L2"
        old = sheet + "A" if affected else sheet
        revision = "R03" if affected else "R02"
        sheets.extend([dict(id=f"OLD-{sheet}", phase="before", sheet_id=sheet, sheet_number=old,
                            sheet_revision="R02", views=[view], level=level),
                       dict(id=f"NEW-{sheet}", phase="after", sheet_id=sheet, sheet_number=sheet,
                            sheet_revision=revision, views=[view], level=level)])
        if affected:
            renames.append(dict(id="REN-" + sheet, sheet_id=sheet, before_number=old, after_number=sheet,
                                before_revision="R02", after_revision=revision, confirmed=True, record=f"DM-01#{i+1}"))
        if i <= 3:
            ob = objects[1] if affected else objects[3]
            relations.append(dict(id="REL-" + sheet, **{k: ob[k] for k in
                                  ("equipment_id", "level", "model_id", "model_revision", "guid")},
                                  sheet_id=sheet, view_id=view, kind="view" if i != 2 else "schedule"))
        filename = f"{sheet}-{revision}.pdf"
        # Only changed sheets have a printable sample in this transmittal.
        stream = sheet_pdf(sheet_id=sheet, view_id=view) if affected else filename.encode()
        exports.append(dict(id="EXP-" + sheet, sheet_id=sheet, sheet_number=sheet, sheet_revision=revision,
                            filename=filename, page=1, pdf_sha256=sha256(stream).hexdigest(),
                            transmittal=f"PC-03#{i+1}"))
    base = dict(changes=changes, objects=objects, relations=relations, sheets=sheets, renames=renames, exports=exports)
    invalid, revised = deepcopy(base), deepcopy(base)
    invalid["exports"][0].update(sheet_number="S-01A", filename="S-01A-R02.pdf", sheet_revision="R02")
    revised["exports"][0]["transmittal"] = "PC-04#2"
    counts = {"summary.sheets": 10, "summary.changed_sheets": 2, "summary.unchanged_sheets": 8}
    return dict(key="S-01", fault="Danh mục đã đổi S-01A thành S-01 R03, phiếu chuyển vẫn dùng tên PDF cũ.",
                request="Xin điều phối tài liệu gửi bản trích PDF và phiếu chuyển cho đúng S-01 R03, khung V-01.",
                change="Phiếu PC-04 xác nhận đúng S-01 R03. Hai tờ đổi, tám tờ giữ nguyên.",
                base=(base, {**counts, "rows.0.outcome": "pass", "summary.held_sheets": 0}),
                invalid=(invalid, {**counts, "rows.0.outcome": "unknown", "summary.held_sheets": 1,
                                   "rows.2.outcome": "pass"}),
                revised=(revised, {**counts, "rows.0.outcome": "pass", "rows.0.pdf_filename": "S-01-R03.pdf",
                                   "summary.held_sheets": 0}))


def federation_job():
    """Actual preflight inputs for both model pairs used by the topic replay."""
    job = coordination.federation_case(offset=True)
    tables = {}
    for name, key in job["args"].items():
        job["assets"][key].update(scope="B", revision="R03")
        tables[name] = job["assets"][key]["rows"]
    for model in tables["manifest_id"]:
        model.update(revision="R03", expected_revision="R03")
    for point in tables["control_id"]:
        point["x"] = 110 + 10*int(point["point_id"][1:])
        if point["model_id"] != "REF":
            point["revision"] = "R03"
    first = tables["clash_matrix_id"][0]
    first.update(zone="L1", selection="EQ-01", revision_a="R03", revision_b="R03", clashes=8)
    tables["clash_matrix_id"].append(dict(first, test_id="T-02", zone="L2", selection="EQ-02", clashes=1))
    for prior in tables["previous_scope_id"]:
        independent = prior["issue_id"] == "BCF-07"
        prior.update(test_id="T-02" if independent else "T-01", zone="L2" if independent else "L1",
                     selection="EQ-02" if independent else "EQ-01")
    return job


def _topics():
    from servers.design_coordination import review

    receipt = _receipt("FED-01", "bim_federation_preflight", federation_job(), review)
    previous, current, aliases = [], [], []
    for i in range(1, 9):
        stable = i <= 4 or i == 7
        other = i == 7
        old_guid = f"M-OLD-{i:02}"
        guid = old_guid if stable else f"M-NEW-{i:02}"
        point = dict(test_id="T-02" if other else "T-01", zone="L2" if other else "L1",
                     selection="EQ-02" if other else "EQ-01", equipment_id="EQ-02" if other else "EQ-01",
                     xyz=[1000 + 100*i, 2000, 100], unit="mm", receipt_id=receipt["id"])
        previous.append(dict(point, id=f"OLD-{i:02}", topic_id=f"BCF-{i:02}", run="W30", model_a="STR",
                             revision_a="R02", guid_a=f"S-{i:02}", model_b="MEP", revision_b="R02", guid_b=old_guid,
                             tolerance_mm=5, tolerance_record="KS-01#2"))
        new = dict(point, xyz=list(point["xyz"]), id=f"NEW-{i:02}", topic_id=f"NEW-{i:02}", run="W31", model_a="STR", revision_a="R03",
                   guid_a=f"S-{i:02}", model_b="MEP", revision_b="R03", guid_b=guid)
        current.append(new)
        if not stable:
            now = [guid, f"{guid}-2"] if i == 8 else [guid]
            aliases.append(dict(id=f"MAP-{i:02}", model_id="MEP", before_revision="R02", after_revision="R03",
                                old_guid=old_guid, new_guids=now, zone=point["zone"], equipment_id=point["equipment_id"],
                                relation="split" if i == 8 else "one_to_one", confirmed=True, record=f"MAP-01#{i+1}"))
            if i == 8:
                current.append(dict(new, xyz=list(new["xyz"]), id="NEW-08b", topic_id="NEW-08b", guid_b=now[1]))
    base = dict(previous=previous, current=current, aliases=aliases, receipts=[receipt])
    invalid, revised = deepcopy(base), deepcopy(base)
    invalid["current"][0]["revision_b"] = "R02"
    one = revised["current"][0]
    for field in ("model", "revision", "guid"):
        one[field + "_a"], one[field + "_b"] = one[field + "_b"], one[field + "_a"]
    revised["current"].append(dict(one, xyz=list(one["xyz"]), id="NEW-01-reversed-copy"))
    expected = {"summary.previous_topics": 8, "summary.linked_topics": 7, "summary.stable_topics": 5,
                "summary.mapped_topics": 2, "summary.split_topics": 1, "rows.0.outcome": "pass"}
    return dict(key="BCF-01", fault="Kết quả W31 của BCF-01 ghi mô hình MEP R02 thay vì R03 đã qua tiền kiểm.",
                request="Xin điều phối BIM cung cấp lại dòng phép kiểm W31 cùng cặp STR/MEP R03, tầng L1.",
                change="Ghép lại đúng R03. Đảo thứ tự cặp và nhập lặp cùng vấn đề vẫn chỉ nối một lần.",
                base=(base, expected),
                invalid=(invalid, {**expected, "summary.linked_topics": 6, "summary.stable_topics": 4,
                                   "rows.0.outcome": "unknown", "rows.6.outcome": "pass"}),
                revised=(revised, {**expected, "rows.0.current_topic_id": "NEW-01", "rows.7.state": "split"}))


def shop_job():
    """Actual Shopdrawing review inputs for the three PDF sheets."""
    assets = {"pc-shop-design": {"basis": "Mặt bằng MEP mẫu"}}
    scope = dict(scope="B", discipline="MEP", package_revision="R03")
    refs, sheets = [], []
    refs.append(dict(id="BK", kind="design", status="allowed", basis_checked=True,
                     source=packages._source(assets, "pc-shop-design", "D01", "Bản nền MEP")))
    for i in range(1, 4):
        key = f"S-{i:02}"
        asset_id = f"pc-draft-{i:02}"
        assets[asset_id] = {"draft": key}
        sheets.append(dict(id=key, number=key, revision="R03", title=f"Tờ nháp {key}", owner="Nhóm Shopdrawing",
                           reviewer="Chủ trì MEP", due="2026-08-03",
                           source=packages._source(assets, asset_id, "R03", key),
                           references=[dict(id="BK", revision="D01")], detail_ids=[], chain_ids=[], required_checks=[],
                           dimension_exempt_reason="Đo đoạn tỷ lệ riêng ở bước bản in thử",
                           layout=dict(title_block=True, scale=True, viewport=True, print=True)))
    assets["pc-register"] = dict(profile="shop-register-v1", **scope, sheets=sheets)
    assets["pc-references"] = dict(profile="shop-references-v1", **scope, references=refs)
    assets["pc-details"] = dict(profile="shop-details-v1", **scope, details=[])
    assets["pc-rfis"] = dict(profile="shop-issues-v1", **scope, issues=[])
    assets["pc-material"] = dict(id="VT-01", spec="EQ-01", size_mm=300, revision="M02")
    assets["pc-answer"] = dict(id="RFI-01", issue="M02", location="B/4", reference="CHK-01")
    mat = packages._source(assets, "pc-material", "M02", "VT-01 · EQ-01")
    refs.append(dict(id="VT", kind="material", status="allowed", source=mat, basis_checked=True))
    for item in sheets[:2]:
        item["references"].append(dict(id="VT", revision="M02"))
    sheet = sheets[0]
    sheet.update(chain_ids=["Y"], dimension_exempt_reason=None, detail_ids=["CHK-01"])
    assets["pc-details"]["details"].append(dict(id="CHK-01", sheet="S-01", sheet_revision="R03",
        object_id="EQ-01", source=sheet["source"], required_sheets=[], state="pass"))
    affected = [dict(sheet="S-01", revision="R03")]
    assets["pc-rfis"]["issues"].append(dict(id="RFI-01", status="resolved", affected=affected,
        question="Quy cách thiết bị EQ-01 đã chuyển vào chi tiết CHK-01 chưa?", location="B/4",
        object_id="EQ-01", owner="Chủ trì MEP", due="2026-07-27", references=[mat],
        resolution=dict(source=packages._source(assets, "pc-answer", "M02", "RFI-01 · B/4"),
                        covered_sheets=deepcopy(affected), checked_by=sheet["reviewer"], retest=None)))
    assets["pc-dim"] = dict(profile="shop-checks-v1", **scope, checks=[], dimensions=[
        dict(id="Y", sheet=sheet["id"], sheet_revision="R03", object_id="EQ-01", unit="mm",
             tolerance=0.5, total_tolerance=0.5, source=sheet["source"],
             segments=[dict(id="Y1", expected=1800, actual=1800), dict(id="Y2", expected=1200, actual=1200)])])
    args = dict(scope="B", discipline="MEP", drawing_register_id="pc-register", references_id="pc-references",
                details_id="pc-details", issue_log_id="pc-rfis", evidence_ids=["pc-dim"], previous_register_id=None,
                as_of="2026-07-31")
    return dict(args=args, assets=assets)


def _print_record(i, length, record):
    from examples.workbench.print_sample import measure_segment, sheet_pdf

    sheet_id, view_id = f"S-{i:02}", f"V-{i:02}"
    payload = sheet_pdf(sheet_id=sheet_id, revision="R03", view_id=view_id, length_mm=length,
                        reference_id="CHK-01", scale=50)
    pdf = dict(id=f"PDF-{i:02}", sheet_id=sheet_id, sheet_revision="R03", filename=f"{sheet_id}-R03.pdf",
               page=1, width_mm=420, height_mm=297, sha256=sha256(payload).hexdigest(),
               content_b64=b64encode(payload).decode("ascii"))
    measured = dict(id=f"MEAS-{i:02}", sheet_id=sheet_id, sheet_revision="R03", view_id=view_id, page=1,
                    reference_id="CHK-01", pdf_id=pdf["id"], pdf_sha256=pdf["sha256"],
                    measured_mm=round(measure_segment(payload, sheet_id, view_id, "CHK-01"), 6),
                    unit="mm", method="vector", checked_by="Chủ trì MEP", record=record)
    return pdf, measured


def _prints():
    from servers.package_review import review

    proof = _receipt("SHOP-01", "shopdrawing_package_review", shop_job(), review)
    sheets, views, pdfs, measurements = [], [], [], []
    for i in range(1, 4):
        sheet_id = f"S-{i:02}"
        pdf, measurement = _print_record(i, 60, f"DO-{i:02}-A")
        sheets.append(dict(id=f"SH-{i:02}", sheet_id=sheet_id, sheet_number=sheet_id, sheet_revision="R03",
                           package_revision="R03", level="L1" if i <= 2 else "L2",
                           equipment_id="EQ-01" if i <= 2 else "EQ-02", paper_width_mm=420, paper_height_mm=297,
                           requires=["S-01"] if i == 2 else [], receipt_id=proof["id"]))
        views.append(dict(id=f"VIEW-{i:02}", sheet_id=sheet_id, sheet_revision="R03", view_id=f"V-{i:02}", page=1,
                          reference_id="CHK-01", scale=50, model_length_mm=3000, unit="mm", tolerance_mm=0.5))
        pdfs.append(pdf)
        measurements.append(measurement)
    base = dict(sheets=sheets, views=views, pdfs=pdfs, measurements=measurements, receipts=[proof])
    invalid, revised = deepcopy(base), deepcopy(base)
    invalid["pdfs"][0], invalid["measurements"][0] = _print_record(1, 57, "DO-01-B")
    revised["pdfs"][0], revised["measurements"][0] = _print_record(1, 60, "DO-01-C")
    good = {"summary.ready_sheets": 3, "rows.0.outcome": "pass", "rows.0.checks.0.expected_mm": 60,
            "rows.0.checks.0.measured_mm": 60}
    return dict(key="S-01", fault="Đoạn 3.000 mm ở 1:50 đo được 57 thay vì 60 mm trên bản in S-01.",
                request="Xin chủ trì MEP bản PDF S-01 R03 và phiếu đo lại đoạn CHK-01 trên khung V-01.",
                change="Phiếu DO-01-C xác nhận bản thử đo 60 mm. S-02 hết chờ phụ thuộc, S-03 giữ nguyên.",
                base=(base, good),
                invalid=(invalid, {"summary.ready_sheets": 1, "summary.held_sheets": 2, "rows.0.outcome": "unknown",
                                   "rows.0.checks.0.delta_mm": -3, "rows.1.holding_sheets.0": "S-01",
                                   "rows.2.outcome": "pass"}),
                revised=(revised, good))


def cases():
    return {"R29": _sheet_register(), "R30": _topics(), "R36": _prints()}
