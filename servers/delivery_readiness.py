"""Five-source CDE delivery review, separate from the legacy three-source manifest check."""
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
import re

from servers import package_requirements, tables
from servers.commercial_sources import day
from servers.onboarding_schema import obj
from servers.package_common import DIGEST, KEY
from servers.site_design_data import finding, references, single, text, yes
from servers.storage import FORMATS, check, valid_id


NAME = "cde_check_delivery"
ROLES = ("owner", "reviewer", "approver")
IDENTITY = ("filename", "revision", "format", "unit")
ASSET_FIELDS = ("asset_id", "requirement_id", "requirements_revision", "target_revision", "criterion")
ROLE_LABELS = {"owner": "người lập", "reviewer": "người kiểm", "approver": "người duyệt"}


def contracts():
    return {NAME: ("coordination", "Check expected and team delivery plans against received files and review records.",
                   obj(manifest_id=KEY, bep_id=KEY, matrix_id=KEY, expected_id=KEY, review_evidence_id=KEY))}


def _rows(rows, key):
    check(isinstance(rows, list) and len(rows) <= 1000 and all(isinstance(r, dict) for r in rows),
          "DELIVERY_INVALID_ROWS")
    return [dict(row, _ref=f"{key}#{i}") for i, row in enumerate(rows, 2)]


def _table(ctx, key, fields):
    if ctx.kind(key) == "json":
        packet = ctx.json(key)
        check(isinstance(packet, dict) and set(packet) == {"rows"}, "DELIVERY_TABLE")
        rows = _rows(packet["rows"], key)
        for row in rows:
            check(set(row) == {*fields, "_ref"} and all(isinstance(row[k], str) and len(row[k]) <= 256
                  and row[k].isprintable() and row[k] == row[k].strip() for k in fields), "DELIVERY_COLUMNS")
        return rows
    return _rows(tables._table(ctx, key, fields, allowed=fields), key)


def _index(records, field):
    index = defaultdict(list)
    for r in records:
        value = r.get(field)
        index[value if text(value) else "?" + r["_ref"]].append(r)
    return index


def _file(r):
    return r["filename"].casefold() if text(r.get("filename")) else ""


def _differences(first, second):
    labels = {"filename": "tên", "revision": "bản", "format": "định dạng", "unit": "đơn vị"}
    return ", ".join(f"{labels[k]} {first.get(k)} → {second.get(k)}" for k in IDENTITY
                     if first.get(k) != second.get(k))


def _requirements(plan, ctx):
    ids = plan.get("bim_requirements")
    if ids is None:
        return {}
    check(isinstance(ids, dict) and set(ids) == {"requirements_id", "scope_id", "evidence_id"},
          "DELIVERY_REQUIREMENT_SOURCES")
    doc = package_requirements.review(ids, ctx)
    return {r["subject"]: r for r in doc["rows"] if r["rule"] == "BIM_REQUIREMENT"}


def _asset(plan, package, team, proof, requirements):
    requirement = package.get("requirement_id")
    source = requirements.get(requirement) if text(requirement) else None
    if not source or not text(package.get("asset_id")) or any(
            package.get(k) != team.get(k) for k in ASSET_FIELDS):
        return False
    requested = source["requirement"]
    return (source["state"] == "supported" and source["scope"] == plan["scope"]
            and source["milestone"] == plan["milestone"]
            and source["requirements_revision"] == package.get("requirements_revision")
            and all(requested[k] == package.get(k) for k in ("target_revision", "criterion"))
            and all(package.get(k) == proof.get(k) for k in ("requirement_id", "target_revision", "asset_id")))


def _matrix(rows):
    assignments = defaultdict(list)
    for row in rows:
        assignments[row["discipline"], row["loin"]].append(row)
    return {key: group[0] for key, group in assignments.items() if len(group) == 1
            and all(text(v) for v in (*key, group[0]["owner"]))}


def _evaluate(plan, expected, team, actual, proof, file, assignment, bep_errors, requirements, cutoff):
    errors, gaps = [], []
    if not expected:
        gaps.append("Thiếu hoặc trùng dòng kế hoạch tổng")
    if not team:
        gaps.append("Thiếu hoặc trùng kế hoạch nhóm")
    elif not yes(team.get("confirmed")) or not text(team.get("source")):
        gaps.append("Chưa xác nhận phạm vi hoặc phụ lục nhóm")
    if not actual or not file:
        gaps.append("Thiếu hoặc trùng tệp nhận và dòng kê")
    if not proof:
        gaps.append("Thiếu hoặc trùng biên bản kiểm")
    elif (not text(proof.get("record_id")) or not text(proof.get("locator"))
          or proof.get("outcome") != "pass"):
        gaps.append("Thiếu bằng chứng kiểm đạt")
    if any(not text(expected.get(k)) for k in (*IDENTITY, "discipline", "loin")):
        gaps.append("Thiếu mã tệp, định dạng, đơn vị, phiên bản hoặc phạm vi")
    elif expected["format"].startswith("IFC") and not _file(expected).endswith(".ifc"):
        errors.append("Định dạng IFC khác đuôi tệp dự kiến")
    if team and expected and any(expected.get(k) != team.get(k) for k in (*IDENTITY, "discipline", "loin", "due")):
        errors.append("Kế hoạch nhóm khác kế hoạch tổng")
    if actual and expected and any(expected.get(k) != actual.get(k) for k in IDENTITY):
        errors.append("Tệp nhận khác yêu cầu về " + _differences(expected, actual))
    if file and expected and any(expected.get(k) != file[k] for k in ("filename", "discipline", "loin", "revision")):
        errors.append("Dòng kê khác gói dự kiến")
    if actual and file and any(actual.get(k) != file[k] for k in ("revision", "filename")):
        errors.append("Bản nhận và dòng kê không khớp")
    if proof and actual and any(actual.get(k) != proof.get(k) for k in IDENTITY):
        errors.append("Biên bản kiểm khác tệp nhận về " + _differences(actual, proof))
    if bep_errors:
        errors.append("Vi phạm quy tắc tên, phiên bản, trạng thái hoặc phân công của BEP")
    missing_roles = [k for k in ROLES if not text(expected.get(k)) or not text(team.get(k))
                     or expected.get(k) != team.get(k)]
    if (not assignment or assignment["owner"] != expected.get("owner")
            or file and file["owner"] != expected.get("owner")):
        missing_roles.append("owner")
    if proof and proof.get("reviewer") != expected.get("reviewer"):
        missing_roles.append("reviewer")
    if missing_roles:
        gaps.append("Thiếu hoặc sai đầu mối " + ", ".join(ROLE_LABELS[k] for k in ROLES if k in missing_roles))
    due, received, checked = day(expected.get("due")), day(actual.get("received_on")), day(proof.get("checked_on"))
    late = bool(due and min(received or cutoff, cutoff) > due)
    if not due or not received or not checked or not received <= checked <= cutoff:
        gaps.append("Kiểm hạn, ngày nhận, ngày kiểm và ngày chốt")
    if late:
        gaps.append("Đã quá hạn theo kế hoạch")
    if any(k in row for row in (expected, team, proof) for k in ASSET_FIELDS):
        if not _asset(plan, expected, team, proof, requirements):
            gaps.append("Yêu cầu tài sản khác giữa kế hoạch tổng, kế hoạch nhóm hoặc minh chứng cùng mốc")
    return errors, gaps, bool(missing_roles), late


def _digest(value):
    return value if isinstance(value, str) and re.fullmatch(DIGEST["pattern"], value) else None


def _copy_digest(ctx, key, suffix):
    try:
        if ctx.kind(key) != suffix:
            return None, "mismatch", "Loại bản sao đã đăng ký khác hậu tố tệp giao nộp."
        return sha256(ctx.read(key)).hexdigest(), "checked", ""
    except ValueError as error:
        if str(error) not in {"ASSET_NOT_FOUND", "SAMPLE_ASSET_NOT_FOUND"}:
            raise
        return None, "missing", f"Xin bổ sung bản sao đã đăng ký {key}."


def _content(actual, proof, read_copy, catalogue_ids):
    values = dict(received_sha256=_digest(actual.get("sha256")), checked_sha256=_digest(proof.get("sha256")),
                  received_file_asset_id=None, checked_file_asset_id=None,
                  received_copy_sha256=None, checked_copy_sha256=None)
    if not any(k in item for item in (actual, proof) for k in ("sha256", "file_asset_id")):
        return "metadata_only", "Đã rà danh mục. Cần bản sao và dấu của hai bên để kiểm nội dung tệp.", values
    if not all(values[k] for k in ("received_sha256", "checked_sha256")):
        return "missing", "Cần SHA-256 hợp lệ ở cả dòng nhận và dòng biên bản kiểm.", values
    if values["received_sha256"] != values["checked_sha256"]:
        return "mismatch", "SHA-256 khai trên dòng nhận khác dấu của biên bản kiểm.", values
    filename = actual.get("filename")
    suffix = filename.rpartition(".")[2].lower() if isinstance(filename, str) and "." in filename else ""
    if suffix not in FORMATS:
        return "missing", "Loại tệp giao nộp chưa có trong kho bản sao được hỗ trợ.", values
    for role, row in (("received", actual), ("checked", proof)):
        key = row.get("file_asset_id")
        if key is None and role == "checked":
            continue
        try:
            valid_id(key)
        except ValueError:
            return "missing", "Cần mã bản sao đã đăng ký trong kho dự án.", values
        if key in catalogue_ids:
            return "mismatch", "Mã bản sao phải dẫn đến tệp giao nộp, tách khỏi tài liệu danh mục.", values
        values[f"{role}_file_asset_id"] = key
        observed, state, note = read_copy(key, suffix)
        values[f"{role}_copy_sha256"] = observed
        if state != "checked":
            return state, note, values
        if observed != values[f"{role}_sha256"]:
            return "mismatch", f"SHA-256 đọc từ bản sao {key} khác dấu đã khai.", values
    return "checked", "SHA-256 của bản sao đã đọc, dòng nhận và biên bản kiểm khớp nhau.", values


def review(name, args, ctx):
    check(name == NAME and set(args) == set(contracts()[NAME][2]["required"]), "DELIVERY_EXPECTED_FIVE_INPUTS")
    check(len(set(args.values())) == 5, "DELIVERY_DISTINCT_INPUTS")
    plan = ctx.json(args["expected_id"])
    review_doc = ctx.json(args["review_evidence_id"])
    check(isinstance(plan, dict) and isinstance(review_doc, dict)
          and all(text(plan.get(k)) for k in ("scope", "milestone", "revision", "source"))
          and day(plan.get("as_of")), "DELIVERY_PLAN_HEADER")
    check(all(plan[k] == review_doc.get(k) for k in ("scope", "milestone", "as_of"))
          and plan["revision"] == review_doc.get("plan_revision")
          and all(args[k] == review_doc.get(k) for k in ("expected_id", "manifest_id")),
          "DELIVERY_SCOPE_OR_REVISION")
    cutoff = day(plan["as_of"])
    matrix = _matrix(_table(ctx, args["matrix_id"], tables.ASSIGNMENT_FIELDS))
    files = _table(ctx, args["manifest_id"], tables.DELIVERY_FIELDS)
    base_violations, base_unassigned, notes = tables.delivery_review(ctx.json(args["bep_id"]),
                                                                    list(matrix.values()), files)
    bad_files = {r["subject"] for r in notes if r["rule"] == "bep"}
    by_filename = defaultdict(list)
    for file in files:
        by_filename[_file(file)].append(file)
    master, teams, received, checks = [
        _index(_rows(doc.get(field), args[source] + "/" + field), "package_id")
        for doc, field, source in ((plan, "packages", "expected_id"), (plan, "team_plan", "expected_id"),
                                   (review_doc, "received", "review_evidence_id"),
                                   (review_doc, "checks", "review_evidence_id"))]
    counts = [Counter(_file(r) for items in index.values() for r in items) for index in (master, received)]
    report_ids = Counter((r["record_id"], r["locator"]) for items in checks.values() for r in items
                         if text(r.get("record_id")) and text(r.get("locator")))
    requirements = _requirements(plan, ctx)
    rows, assets, used_names = [], [], set()
    late = unassigned = ready = extra = catalogue_ready = verified_content = handoff_ready = 0
    read_copy = lru_cache(maxsize=128)(lambda key, suffix: _copy_digest(ctx, key, suffix))
    catalogue_ids = set(args.values())
    for code in sorted(set(master) | set(teams) | set(received) | set(checks)):
        items = [index.get(code, []) for index in (master, teams, received, checks)]
        package, team, actual, proof = map(single, items)
        filename = _file(actual) or _file(package)
        group = by_filename.get(filename, []) if filename else []
        used_names.add(filename)
        file = single(group)
        key = package.get("discipline"), package.get("loin")
        assignment = matrix.get(key) if all(text(k) for k in key) else None
        errors, gaps, missing, delayed = _evaluate(
            plan, package, team, actual, proof, file, assignment, file.get("filename") in bad_files,
            requirements, cutoff)
        if (counts[0][_file(package)] > 1 or counts[1][_file(actual)] > 1
                or text(proof.get("record_id")) and text(proof.get("locator"))
                and report_ids[proof["record_id"], proof["locator"]] > 1):
            gaps.append("Trùng tên tệp hoặc dòng biên bản giữa các gói")
        if code not in master:
            extra += 1
        catalogue_outcome = "fail" if errors else "unknown" if gaps else "pass"
        content_state, content_detail, content_columns = _content(actual, proof, read_copy, catalogue_ids)
        if content_state == "mismatch":
            errors.append(content_detail)
        elif content_state == "missing":
            gaps.append(content_detail)
        eligible = not errors and not gaps
        content_verified = content_state == "checked"
        file_handoff_ready = eligible and content_verified
        ready += int(eligible)
        catalogue_ready += int(catalogue_outcome == "pass")
        verified_content += int(content_verified)
        handoff_ready += int(file_handoff_ready)
        late += int(delayed)
        unassigned += int(missing)
        sources = [r for batch in items for r in batch] + group
        if assignment:
            sources.append(assignment)
        detail = ". ".join(errors + gaps) if not eligible else "Đủ căn cứ trên bản trích, chuyển quản lý BIM kiểm"
        if text(package.get("discipline")):
            detail = package["discipline"] + " · " + detail
        rows.append(finding(code, "delivery_readiness", "fail" if errors else "unknown" if gaps else "pass",
                            detail, "Trưởng bộ môn và PM" if missing else "Quản lý BIM",
                            milestone=plan["milestone"], scope=plan["scope"], plan_revision=plan["revision"],
                            discipline=package.get("discipline"), loin=package.get("loin"),
                            expected_file=package.get("filename"), received_file=actual.get("filename"),
                            expected_format=package.get("format"), received_format=actual.get("format"),
                            expected_unit=package.get("unit"), received_unit=actual.get("unit"),
                            expected_revision=package.get("revision"), received_revision=actual.get("revision"),
                            checked_revision=proof.get("revision"), due=package.get("due"),
                            received_on=actual.get("received_on"), checked_on=proof.get("checked_on"),
                            record=proof.get("record_id"), locator=proof.get("locator"),
                            owner=package.get("owner"), reviewer=package.get("reviewer"),
                            approver=package.get("approver"), sources=references(sources),
                            late=delayed, unassigned=missing, ready=eligible,
                            catalog_outcome=catalogue_outcome, content_state=content_state,
                            content_detail=content_detail, content_verified=content_verified,
                            file_handoff_ready=file_handoff_ready, **content_columns))
        if "asset_id" in package or "requirement_id" in package:
            req = package.get("requirement_id")
            latest = requirements.get(req, {}) if text(req) else {}
            assets.append(dict(package_id=code, asset_id=package.get("asset_id"),
                               requirement_id=req, target_revision=package.get("target_revision"),
                               current_requirement=latest.get("requirement", {}).get("target_revision"),
                               ready=eligible, file_handoff_ready=file_handoff_ready,
                               review_record=proof.get("record_id"), reason=detail))
    for filename, group in by_filename.items():
        if not filename or filename not in used_names:
            extra += 1
            rows.append(finding(group[0]["filename"] or group[0]["_ref"], "delivery_unlinked", "unknown",
                                "Tệp kê chưa ghép với gói nhận", "Quản lý BIM",
                                sources=references(group), ready=False))
    if not master:
        rows.append(finding(plan["milestone"], "delivery_empty", "unknown",
                            "Chưa có danh mục gói dự kiến", "Quản lý BIM và PM", ready=False))
    return dict(rows=rows, summary=dict(expected=len(master), ready=ready, pending=len(master) - ready,
                                        extra=extra, violations=len(rows) - ready, unassigned=unassigned, late=late,
                                        bep_violations=base_violations, bep_unassigned=base_unassigned,
                                        catalog_ready=catalogue_ready, content_verified=verified_content,
                                        file_handoff_ready=handoff_ready),
                data=dict(asset_requirements=assets, milestone=plan["milestone"], plan_source=plan["source"],
                          pending_packages=[r["subject"] for r in rows if not r["ready"]], released=False))
