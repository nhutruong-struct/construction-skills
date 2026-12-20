"""Acceptance packets for field positions 01 to 11, with hand-calculated checks."""

from copy import deepcopy
from hashlib import sha256

from examples.workbench import shifts, trade_shift
from servers.storage import encode


def _sample(source):
    return deepcopy({key: source[key] for key in ("args", "assets")})


def _doc(case):
    return case["assets"][case["args"]["source_id"]]


def _reissue(case, source, revision):
    """Update the cited revision. Source rows and digests are sealed after all edits."""
    data = _doc(case)
    manifest = next(item for item in data["sources"] if item["source"] == source)
    provenance = case["assets"][manifest["asset_id"]]
    provenance["revision"] = revision
    manifest["revision"] = revision
    for top in data.values():
        records = top if isinstance(top, list) else [top]
        for record in records:
            if isinstance(record, dict) and record.get("source") == source:
                record["revision"] = revision


def _attach_rows(case):
    doc = _doc(case)
    for manifest in doc["sources"]:
        asset = case["assets"][manifest["asset_id"]]
        rows = []
        for table, value in doc.items():
            if table == "sources":
                continue
            for record in value if isinstance(value, list) else [value]:
                if isinstance(record, dict) and record.get("source") == manifest["source"]:
                    rows.append(dict(table=table, record=deepcopy(record)))
        asset.update(work_day=doc["work_day"], shift=doc["shift"], scope=doc["scope"], rows=rows)
        manifest["digest"] = sha256(encode(asset)).hexdigest()


def _bind_sources(spec):
    for stage in ("base", "invalid", "revised"):
        _attach_rows(spec[stage][0])
    # Reimporting a line changes the working register, never the issued document.
    revised, duplicate = spec["revised"][0], spec["duplicate"][0]
    _doc(duplicate)["sources"] = deepcopy(_doc(revised)["sources"])
    for source in _doc(revised)["sources"]:
        key = source["asset_id"]
        duplicate["assets"][key] = deepcopy(revised["assets"][key])
    return spec


def _copy_row(case, table, idx, name):
    entries = _doc(case)[table]
    entries.append(dict(deepcopy(entries[idx]), row_id=name))


def _foreman(sample):
    base, invalid, revised = (_sample(sample) for _ in range(3))
    _doc(invalid)["work"][0]["area"] = "T04-C"
    _doc(revised)["work"][0]["reported"] = 36
    _reissue(revised, "CREW", "R02")
    duplicate = deepcopy(revised)
    _doc(duplicate)["work"].append(deepcopy(_doc(duplicate)["work"][0]))
    return dict(tool=sample["tool"], ask="Tổ báo 32 m² gồm 4 m² sửa lại. Chốt sản lượng mới để giao kỹ sư.",
                reviewer="Kỹ sư thi công", key="WK-B4", proof="Phiếu tổ ghi 32 m² gồm 4 m² sửa, nên 32 − 4 = 28 m² mới. Bản R02 báo 36, còn 32 m² mới.",
                missing="demo-crew-output-crew", request="Cho tôi bản phiếu sản lượng của tổ A tại T04-B có dòng WK-B4.",
                fault="Dòng WK-B4 ghi nhầm khu C. Giữ phần sản lượng chờ và trả lại tổ A đối chiếu vị trí.",
                change="Tổ A phát hành R02, nâng lượng báo từ 32 lên 36 m², giữ 4 m² làm lại.",
                base=(base, {"summary.new_quantity_total": 28, "summary.rework_total": 4, "rows.0.subject": "WK-B4"}),
                invalid=(invalid, {"summary.new_quantity_total": None, "summary.held_rows": 1, "rows.0.subject": "WK-B4"}),
                revised=(revised, {"summary.new_quantity_total": 32, "summary.rework_total": 4, "rows.0.revision": "R02"}),
                duplicate=(duplicate, {"summary.new_quantity_total": 32, "summary.rework_total": 4, "summary.work_rows": 1}))


def _engineer(sample):
    base, invalid, revised = (_sample(sample) for _ in range(3))
    _doc(invalid)["inspections"][0]["unit"] = "m"
    _doc(revised)["inspections"][0].update(documented=55, accepted=50)
    _reissue(revised, "QA", "R02")
    duplicate = deepcopy(revised)
    _copy_row(duplicate, "inspections", 0, "QA-11-REIMPORT")
    return dict(tool=sample["tool"], ask="Đội báo 65 m², biên bản có 50 m². Kế hoạch khu B 80 m², ca sau còn bao nhiêu?",
                reviewer="Chỉ huy trưởng và QA/QC", key="WK-B4", proof="80 − 65 = 15 m² chưa làm. 65 − 50 = 15 m² chờ biên bản. Nếu biên bản có 55 m² thì chờ 10 m².",
                missing="demo-site-output-qa", request="Cho tôi bản biên bản BB-11 thuộc dòng WK-B4 để đối chiếu lượng đã có hồ sơ.",
                fault="BB-11 ghi m thay vì m². Trả QA/QC đúng dòng biên bản và giữ riêng 15 m² chưa làm.",
                change="Biên bản R02 xác nhận 55 m² có hồ sơ và 50 m² đã nghiệm thu.",
                base=(base, {"summary.not_done_total": 15, "summary.awaiting_check_total": 15, "summary.accepted_total": 45}),
                invalid=(invalid, {"summary.not_done_total": 15, "summary.awaiting_check_total": None, "rows.0.subject": "WK-B4"}),
                revised=(revised, {"summary.not_done_total": 15, "summary.awaiting_check_total": 10, "summary.accepted_total": 50}),
                duplicate=(duplicate, {"summary.awaiting_check_total": 10, "summary.accepted_total": 50, "summary.duplicate_inspections": 1}))


def _quality(sample):
    base, invalid, revised = (_sample(sample) for _ in range(3))
    wrong = next(item for item in _doc(invalid)["evidence"] if item["row_id"] == "T01-itp")
    wrong["itp_item"] = "ITP-WALL-06"
    evidence = _doc(revised)["evidence"]
    exemplar = next(row for row in evidence if row["row_id"] == "T01-material")
    new = dict(exemplar, row_id="T02-material", inspection_id="T02", document_id="V-2", locator="T02/material", material_lot="LOT-2")
    evidence.append(new)
    _reissue(revised, "MATERIAL", "R02")
    duplicate = deepcopy(revised)
    _copy_row(duplicate, "evidence", -1, "T02-material-copy")
    return dict(tool=sample["tool"], ask="Rà hồ sơ kiểm tra lại T01 đến T03. T02 đã có phiếu vật tư và NCR-08 còn mở không?",
                reviewer="Trưởng QA/QC và tư vấn giám sát", key="T01", proof="Ba vị trí. Ban đầu chỉ T01 đủ, T02 thiếu phiếu LOT-2, T03 còn NCR-08. Bổ sung phiếu đúng lô cho T02 cho hai vị trí đủ.",
                missing="demo-site-qa-material", request="Cho tôi bản ghi phiếu vật tư theo lô của đợt kiểm tra tường T01–T03.",
                fault="T01 dẫn nhầm mục ITP-WALL-06. Trả người lập đúng vòng 2 để lấy mục ITP-WALL-05.",
                change="Bổ sung phiếu V-2 lần R02 cho lô LOT-2 của T02 tại vòng 2, giữ riêng NCR-08 của T03.",
                base=(base, {"summary.reviewed_cases": 1, "summary.pending": 2, "data.cases.0.record_id": "BB-11"}),
                invalid=(invalid, {"summary.reviewed_cases": 0, "summary.pending": 3, "data.cases.0.case_id": "T01", "data.cases.0.state": "CHO"}),
                revised=(revised, {"summary.reviewed_cases": 2, "summary.pending": 1, "data.cases.1.state": "DA_DOI_CHIEU", "data.cases.2.ncr_id": "NCR-08"}),
                duplicate=(duplicate, {"summary.reviewed_cases": 2, "summary.pending": 1, "data.cases.1.state": "DA_DOI_CHIEU"}))


def _hse_proof(target, observation):
    return dict(target, observation_id=observation, row_id=target["row_id"].replace("H01", observation), locator=observation)


def _hse(sample):
    base, invalid, revised = (_sample(sample) for _ in range(3))
    wrong = _doc(invalid)
    wrong["cases"][1]["status"] = "closed"
    closure = next(item for item in wrong["evidence"] if item["row_id"] == "H01-closure")
    wrong["evidence"].append(dict(_hse_proof(closure, "H02"), case_revision="H00"))
    updated = _doc(revised)
    updated["cases"][1]["status"] = "closed"
    verified = [_hse_proof(item, "H02") for item in updated["evidence"] if item["row_id"] in {"H01-reinspection", "H01-closure"}]
    updated["evidence"].extend(verified)
    _reissue(revised, "HSE", "R02")
    duplicate = deepcopy(revised)
    _copy_row(duplicate, "evidence", -1, "H02-closure-copy")
    return dict(tool=sample["tool"], ask="Rà ba ghi nhận HSE ca chiều. H02 có ảnh rồi, việc nào có xác nhận đóng?",
                reviewer="Phụ trách HSE", key="H02", proof="H01 đủ kiểm lại và đóng, H02 chỉ có ảnh, H03 thiếu người nhận. Bổ sung đủ hai xác nhận H02 tăng từ một lên hai việc đóng.",
                missing="demo-site-hse-hse", request="Cho tôi bản sổ và xác nhận của cán bộ HSE cho H02 cùng vòng kiểm.",
                fault="Đính xác nhận H00 vào H02 lần H01. Trả cán bộ HSE đối chiếu lại trước khi đóng trên sổ dự án.",
                change="Sổ R02 ghi H02 đã kiểm lại và đóng đúng vòng H01. H03 vẫn chờ phân công.",
                base=(base, {"summary.closed": 1, "summary.pending": 2, "summary.unassigned": 1}),
                invalid=(invalid, {"summary.closed": 1, "summary.pending": 2, "summary.excluded_evidence": 1, "data.cases.1.case_id": "H02"}),
                revised=(revised, {"summary.closed": 2, "summary.pending": 1, "data.cases.1.state": "DA_DOI_CHIEU"}),
                duplicate=(duplicate, {"summary.closed": 2, "summary.pending": 1, "summary.unassigned": 1}))


def _equipment(sample):
    base, invalid, revised = (_sample(sample) for _ in range(3))
    _doc(invalid)["intervals"][1]["start_at"] = "2026-07-25T00:55:00+07:00"
    tickets = _doc(revised)["output"]
    tickets.append(dict(tickets[0], row_id="CV-20", ticket_id="CV-20", quantity=2))
    _reissue(revised, "TICKET", "R02")
    duplicate = deepcopy(revised)
    _copy_row(duplicate, "output", -1, "CV-20-copy")
    return dict(tool=sample["tool"], ask="Đối chiếu nhật trình ca máy MX03 qua đêm. Tách giờ chạy, chờ, bảo trì và số chuyến.",
                reviewer="Điều phối cơ giới", key="I-1", proof="Ca 20h–04h có 8 giờ. 5 làm + 2 chờ + 1 bảo trì. Hai chuyến có phiếu bổ sung nâng 18 lên 20 chuyến.",
                missing="demo-equipment-shift-ticket", request="Cho tôi phiếu giao nhận chuyến của MX03 cùng ca đêm để xác nhận sản lượng.",
                fault="Khoảng chờ I-1 bắt đầu 00:55 và chồng 5 phút lên I-0. Chuyển hai dòng cho cơ giới sửa giờ.",
                change="Nhận phiếu CV-20 lần R02 bổ sung hai chuyến, giữ nguyên 8 giờ nhật trình.",
                base=(base, {"summary.shift_hours": 8, "summary.work_hours": 5, "summary.trips": 18, "summary.volume_m3": None}),
                invalid=(invalid, {"summary.shift_hours": 8, "summary.overlapping_intervals": 2, "summary.work_hours": None, "rows.1.subject": "I-1"}),
                revised=(revised, {"summary.shift_hours": 8, "summary.trips": 20, "summary.volume_m3": None}),
                duplicate=(duplicate, {"summary.trips": 20, "summary.duplicate_tickets": 1, "summary.volume_m3": None}))


def _formwork(sample):
    base, invalid, revised = (_sample(sample) for _ in range(3))
    incoming = _doc(invalid)["transfers"]
    incoming[1]["to_area"] = "A"
    incoming[2]["to_area"] = "A"
    _doc(revised)["sets"][0].update(on_site=5, pending_check=1)
    _reissue(revised, "SET", "R02")
    duplicate = deepcopy(revised)
    _copy_row(duplicate, "transfers", 0, "LC-7-out-copy")
    return dict(tool=sample["tool"], ask="Đối chiếu 40 tấm cốp pha F2 và phiếu chuyển LC-7. Cuối ca còn bao nhiêu tấm chờ kiểm?",
                reviewer="Đội trưởng cốp pha và thủ kho", key="LC-7", proof="40 = 24 tấm đang dùng + 10 chuyển + 4 lưu tại khu + 2 chờ. Kiểm thêm một tấm tại khu thì còn 1 chờ và 5 tại khu.",
                missing="demo-formwork-shift-transfer", request="Cho tôi phiếu LC-7 ở cả đầu giao khu A và đầu nhận khu C.",
                fault="Phiếu nhận LC-7 ghi khu A thay cho khu C. Giữ 10 tấm chuyển ở trạng thái chờ và trả kho đối chiếu.",
                change="Sổ bộ F2 lần R02 xác nhận thêm một tấm tại khu, số chuyển vẫn 10.",
                base=(base, {"summary.received_panels": 40, "summary.transferred_panels": 10, "summary.pending_check_panels": 2}),
                invalid=(invalid, {"summary.matched_transfers": 0, "summary.held_transfers": 1, "summary.transferred_panels": None, "rows.0.subject": "LC-7"}),
                revised=(revised, {"summary.on_site_panels": 5, "summary.pending_check_panels": 1, "summary.transferred_panels": 10}),
                duplicate=(duplicate, {"summary.on_site_panels": 5, "summary.pending_check_panels": 1, "summary.duplicate_tickets": 2, "summary.transferred_panels": 10}))


def _masonry(sample):
    base, invalid, revised = (_sample(sample) for _ in range(3))
    _doc(invalid)["openings"][0]["face"] = "EXTERIOR"
    _doc(revised)["openings"][0]["area_m2"] = 4
    _reissue(revised, "PLAN", "D03")
    for item in (*_doc(revised)["work"], *_doc(revised)["openings"]):
        item["drawing_revision"] = "D03"
    duplicate = deepcopy(revised)
    _copy_row(duplicate, "openings", 0, "OP-12-copy")
    return dict(tool=sample["tool"], ask="Tính diện tích trát mới M12 ở mặt hành lang sau khi trừ ô cửa. Ghi riêng 2 m² sửa M09.",
                reviewer="Đội trưởng xây trát", key="MA-12", proof="Theo quy tắc trừ toàn bộ, 24 − 3 = 21 m². Đo lại ô cửa 4 m² thì còn 20 m², phần sửa M09 vẫn 2 m².",
                missing="demo-masonry-shift-plan", request="Cho tôi bản đo ô D1 của tường M12 mặt hành lang, đúng lần sửa bản vẽ.",
                fault="Ô D1 bị ghi ở mặt ngoài. Trả lại người đo đối chiếu mặt M12, giữ nguyên 24 m² gộp.",
                change="Bản D03 sửa diện tích ô D1 từ 3 lên 4 m², giữ vị trí và quy tắc trừ.",
                base=(base, {"rows.0.new_m2": 21, "rows.0.gross_m2": 24, "summary.known_rework_m2": 2}),
                invalid=(invalid, {"rows.0.new_m2": None, "rows.0.gross_m2": 24, "rows.0.subject": "MA-12"}),
                revised=(revised, {"rows.0.new_m2": 20, "summary.known_rework_m2": 2, "rows.0.drawing_revision": "D03"}),
                duplicate=(duplicate, {"rows.0.new_m2": 20, "rows.0.deduction_m2": 4, "summary.work_rows": 2}))


def _mep(sample):
    base, invalid, revised = (_sample(sample) for _ in range(3))
    wrong = next(item for item in _doc(invalid)["evidence"] if item["row_id"] == "N3-test")
    wrong["route_id"] = "N2"
    entries = _doc(revised)["evidence"]
    test = next(item for item in entries if item["row_id"] == "N3-test")
    entries.append(dict(test, row_id="N3-BB", document_id="BB-N3", kind="acceptance", conclusion="accepted",
                        reviewed_at="2026-07-24T15:00:00+07:00"))
    _reissue(revised, "PROOF", "R02")
    duplicate = deepcopy(revised)
    _copy_row(duplicate, "evidence", -1, "N3-BB-copy")
    return dict(tool=sample["tool"], ask="Đối chiếu tuyến ống N3 và bốn điểm điện E3 với phiếu thử và biên bản nghiệm thu.",
                reviewer="Kỹ sư cơ điện và QA/QC", key="N3", proof="N3 đã lắp 12 m, có phiếu thử đúng. E3 có 4 điểm nhưng phiếu E2 nên chưa ghép. BB-N3 làm N3 đủ biên bản.",
                missing="demo-mep-shift-proof", request="Cho tôi phiếu thử và biên bản ghi đúng tuyến N3, phòng 302 và điểm đầu cuối.",
                fault="Phiếu thử N3 ghi thành tuyến N2. Trả đúng phiếu để kỹ sư cơ điện xác minh.",
                change="Bổ sung biên bản BB-N3 sau lúc thử, E3 vẫn giữ chờ vì phiếu E2.",
                base=(base, {"summary.tested_runs": 1, "summary.accepted_runs": 0, "data.runs.0.quantity": 12}),
                invalid=(invalid, {"summary.tested_runs": 0, "data.runs.0.test_documents": [], "data.runs.0.quantity": 12}),
                revised=(revised, {"summary.tested_runs": 1, "summary.accepted_runs": 1, "data.runs.0.acceptance_document": "BB-N3"}),
                duplicate=(duplicate, {"summary.accepted_runs": 1, "summary.pending_runs": 1, "data.runs.1.state": "CHO"}))


def _rebar(sample):
    base, invalid, revised = (_sample(sample) for _ in range(3))
    _doc(invalid)["bbs"][0]["bbs_revision"] = "B01"
    _doc(revised)["bundles"][0]["counted"] = 8
    _reissue(revised, "BUNDLE", "R02")
    duplicate = deepcopy(revised)
    _copy_row(duplicate, "movements", 0, "R12-receipt-copy")
    return dict(tool=sample["tool"], ask="Kiểm bó thép D5/R12. Sổ còn tám thanh nhưng ca vừa đếm được bảy.",
                reviewer="Đội trưởng thép và thủ kho", key="BO-11", proof="8 tồn đầu + 32 nhận − 30 lắp − 2 trả = 8 thanh. Thực đếm 7 cho lệch −1. Đếm lại 8 thì chênh 0.",
                missing="demo-rebar-shift-bbs", request="Cho tôi bảng thống kê BBS lần B02 có dầm D5 và ký hiệu R12 để kiểm bó BO-11.",
                fault="Dòng BBS của R12 trỏ bản B01 trong khi bó BO-11 ghi B02. Chuyển đội trưởng và kỹ sư kết cấu xác minh.",
                change="Phiếu đếm lại bó BO-11 lần R02 xác nhận đủ 8 thanh.",
                base=(base, {"summary.book": 8, "summary.count": 7, "summary.difference": -1, "summary.fabricated": 30}),
                invalid=(invalid, {"summary.book": None, "summary.count": 7, "rows.0.subject": "BO-11"}),
                revised=(revised, {"summary.book": 8, "summary.count": 8, "summary.difference": 0, "summary.fabricated": 30}),
                duplicate=(duplicate, {"summary.book": 8, "summary.count": 8, "summary.difference": 0}))


def _weld(sample):
    base, invalid, revised = (_sample(sample) for _ in range(3))
    _doc(invalid)["inspections"][0]["repair_no"] = 1
    entries = _doc(revised)["inspections"]
    entries.append(dict(entries[0], row_id="KT-6-01", weld_id="W22", report_id="KT-6"))
    _reissue(revised, "NDT", "R02")
    duplicate = deepcopy(revised)
    _copy_row(duplicate, "inspections", -1, "KT-6-copy")
    return dict(tool=sample["tool"], ask="Tách mối hàn mới, mối sửa và các mối còn chờ theo báo cáo KT-5.",
                reviewer="Kỹ sư hàn và QA/QC", key="W21", proof="Hai mối mới W21/W22 và một lượt sửa W18. KT-5 chỉ khớp W21. Có thêm KT-6 cho W22 thì hai mối có báo cáo, còn W18 chờ.",
                missing="demo-weld-shift-ndt", request="Cho tôi báo cáo KT-5 có mã mối W21 và lượt sửa số 0.",
                fault="Khai KT-5 cho W21 lượt sửa 1 trong khi nhật ký có lượt 0. Trả người kiểm đúng mã mối và lượt.",
                change="Bổ sung báo cáo KT-6 cho W22 lượt 0. Lượt sửa W18 vẫn chờ kiểm.",
                base=(base, {"summary.new_welds": 2, "summary.repairs": 1, "summary.inspected": 1, "summary.pending": 2}),
                invalid=(invalid, {"summary.inspected": 0, "summary.pending": 3, "summary.unmatched_inspection_groups": 1}),
                revised=(revised, {"summary.new_welds": 2, "summary.inspected": 2, "summary.pending": 1}),
                duplicate=(duplicate, {"summary.repairs": 1, "summary.inspected": 2, "summary.pending": 1}))


def _warehouse(sample):
    base, invalid, revised = (_sample(sample) for _ in range(3))
    _doc(invalid)["movements"][2]["unit"] = "ea"
    _doc(revised)["lots"][0]["counted"] = 140
    _reissue(revised, "CARD", "R03")
    duplicate = deepcopy(revised)
    _copy_row(duplicate, "movements", 0, "receipt-copy")
    return dict(tool=sample["tool"], ask="Chốt thẻ kho xi măng lô LO-06, so số sổ với kiểm kê và xác định tồn khả dụng.",
                reviewer="Kế toán vật tư và thủ kho", key="LO-06", proof="120 + 80 + 5 − 65 = 140 bao. Đếm 138 cho lệch −2. Đếm lại 140, không có hàng bị giữ hoặc đã dành nên có 140 bao khả dụng.",
                missing="demo-stock-shift-paper", request="Cho tôi phiếu nhập, hoàn và xuất của lô xi măng LO-06 tại kho A.",
                fault="Phiếu xuất LO-06 ghi cái thay cho bao. Giữ cả dòng tồn cần đối chiếu và trả kho kiểm chứng từ.",
                change="Thẻ kho lần R03 ghi biên bản kiểm đếm lại xác nhận đủ 140 bao.",
                base=(base, {"summary.book": 140, "summary.counted": 138, "summary.difference": -2, "summary.procurement_rows": 0}),
                invalid=(invalid, {"summary.book": None, "summary.procurement_rows": 0, "rows.0.subject": "LO-06"}),
                revised=(revised, {"summary.book": 140, "summary.difference": 0, "summary.procurement_rows": 1, "data.stock_check.0.available": 140}),
                duplicate=(duplicate, {"summary.book": 140, "summary.difference": 0, "summary.procurement_rows": 1, "data.stock_check.0.available": 140}))


def cases():
    """Return the 11 field-position acceptance specifications in handbook order."""
    samples = {**shifts.role_cases(), **trade_shift.role_cases()}
    constructors = (
        ("vn-foreman", _foreman), ("vn-site-engineer", _engineer), ("vn-site-qa-qc", _quality), ("vn-hse-engineer", _hse),
        ("vn-equipment-operator", _equipment), ("vn-formwork-worker", _formwork), ("vn-mason", _masonry), ("vn-mep-installer", _mep),
        ("vn-rebar-worker", _rebar), ("vn-welder", _weld), ("vn-site-storekeeper", _warehouse),
    )
    return {role: _bind_sources(build(samples[role])) for role, build in constructors}
