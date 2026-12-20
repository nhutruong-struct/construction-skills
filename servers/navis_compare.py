"""Compare decoded saved results with an independent Clash Detective checklist."""
from fractions import Fraction

from servers.navis_capture import RESULT_STATUSES, validate_last_run
from servers.verify_navis import _distance, _guid, _MM, _record, _SIGN


def _pair(row):
    a, b = _guid(row["item_a"]), _guid(row["item_b"])
    if a == b:
        raise ValueError("SELF_PAIR")
    return tuple(sorted((a, b)))


def _validate_reference(ref):
    _record(ref, "test_id last_run model_ids results")
    _guid(ref["test_id"])
    validate_last_run(ref["last_run"])
    if not isinstance(ref["model_ids"], list) or not 1 <= len(ref["model_ids"]) <= 200:
        raise ValueError("INVALID_MODEL_IDS")
    for model_id in ref["model_ids"]:
        _guid(model_id)
    if not isinstance(ref["results"], list) or len(ref["results"]) > 199:
        raise ValueError("INVALID_REFERENCE_RESULTS")
    for row in ref["results"]:
        _record(row, "result_id item_a item_b status signed_distance_mm")
        _guid(row["result_id"])
        _pair(row)
        if row["status"] not in RESULT_STATUSES:
            raise ValueError("INVALID_RESULT_STATUS")
        _distance(row["signed_distance_mm"], 1)


def _index(rows, field, source, report):
    indexed = {}
    for row in rows:
        key = _guid(row[field])
        if key in indexed:
            report("DUPLICATE_" + field.removesuffix("_id").upper(), f"{source} có mã {field} trùng {key}.",
                   row[field] if field == "result_id" else None)
        else:
            indexed[key] = row
    return indexed


def compare(decoded: dict, reference: dict, distance_unit: str, sign_convention: str) -> dict:
    """Check validated Plugin.cs rows. A match alone never authorizes a BCF action."""
    _validate_reference(reference)
    if (not isinstance(distance_unit, str) or distance_unit not in _MM
            or not isinstance(sign_convention, str) or sign_convention not in _SIGN):
        raise ValueError("UNVERIFIED_DISTANCE_CONVENTION")
    factor = _MM[distance_unit] * _SIGN[sign_convention]
    header, *hits = decoded["results"]
    issues, holds, rows = [], [], []

    def report(code, message, result_id=None):
        issues.append(dict(code=code, result_id=result_id, message=message))

    def hold(code, message, result_id=None):
        holds.append(dict(code=code, result_id=result_id, message=message))

    models = _index(decoded["models"], "model_id", "Bản trích", report)
    expected_models = _index([dict(model_id=x) for x in reference["model_ids"]],
                             "model_id", "Bảng kiểm", report)
    for key in sorted(expected_models.keys() - models.keys()):
        report("MISSING_MODEL", f"Bản trích thiếu mô hình {key}.")
    for key in sorted(models.keys() - expected_models.keys()):
        report("EXTRA_MODEL", f"Bản trích có thêm mô hình {key}.")

    tests = _index(decoded["tests"], "test_id", "Danh sách phép kiểm", report)
    key = _guid(header["test_id"])
    if key != _guid(reference["test_id"]):
        report("TEST_MISMATCH", "Mã phép kiểm trong bản trích khác bảng kiểm.")
    if key not in tests:
        report("MISSING_TEST", "Thiếu phép kiểm đã trích trong danh sách phép kiểm.")
    elif any(tests[key][field] != header[field] for field in ("status", "type")):
        report("TEST_METADATA_MISMATCH", "Loại hoặc trạng thái phép kiểm khác bản trích.")
    if (header["last_run"] != reference["last_run"]
            or key in tests and tests[key]["last_run"] != header["last_run"]):
        report("LAST_RUN_MISMATCH", "Thời điểm chạy phép kiểm không khớp nguyên văn.")
    if header["status"] != "Complete":
        hold("INCOMPLETE_TEST", "Phép kiểm chưa có trạng thái Complete.")
    if header["type"] not in ("Hard", "HardConservative", "Clearance"):
        hold("UNSUPPORTED_TEST", "Loại phép kiểm chưa được hỗ trợ để lập nháp BCF.")
    if len(hits) > 100:
        hold("REVIEW_LIMIT", "Lô có hơn 100 kết quả. Dừng rà BCF và giữ đủ các dòng.")

    if header["returned"] != len(hits) or len(hits) != len(reference["results"]):
        report("RESULT_COUNT_MISMATCH", f"Số kết quả riêng lẻ không khớp. Bản trích có {len(hits)} dòng, "
               f"tóm tắt ghi {header['returned']}, bảng kiểm có {len(reference['results'])} dòng.")
    saved = _index(hits, "result_id", "Bản trích", report)
    expected = _index(reference["results"], "result_id", "Bảng kiểm", report)
    for key in sorted(expected.keys() - saved.keys()):
        report("MISSING_RESULT", "Bản trích thiếu kết quả này.", expected[key]["result_id"])
    for hit in hits:
        rid, status = hit["result_id"], hit["status"]
        mm = _distance(hit["distance_raw"], factor)
        rows.append(dict(result_id=rid, item_a=hit["item_a"], item_b=hit["item_b"],
                         status=status, signed_distance_mm=mm))
        if status in ("Approved", "Resolved"):
            hold(status.upper(), f"Kết quả {status}. Đối chiếu sổ vấn đề trước khi lập nháp.", rid)
        elif status not in ("New", "Active", "Reviewed"):
            hold("OTHER_STATUS", "Cần xác minh trạng thái kết quả trước khi lập nháp.", rid)
        other = expected.get(_guid(rid))
        if other is None:
            report("EXTRA_RESULT", "Bản trích có kết quả ngoài bảng kiểm.", rid)
            continue
        if _pair(hit) != _pair(other):
            report("PAIR_MISMATCH", "Cặp InstanceGuid khác bảng kiểm.", rid)
        if status != other["status"]:
            report("STATUS_MISMATCH", f"Bản trích ghi {status}, bảng kiểm ghi {other['status']}.", rid)
        # Compare the two recorded decimal values before float conversion or display rounding.
        delta = Fraction(str(hit["distance_raw"])) * factor - Fraction(str(other["signed_distance_mm"]))
        if abs(delta) > Fraction(1, 1000):
            report("DISTANCE_MISMATCH", f"Khoảng cách có dấu lệch quá 0,001 mm. Bản trích ghi {mm} mm, "
                   f"bảng kiểm ghi {other['signed_distance_mm']} mm.", rid)
    return dict(matched=not issues, reviewable=not issues and not holds,
                issues=issues + holds, rows=rows)
