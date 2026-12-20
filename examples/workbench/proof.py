"""Run all occupational acceptance checks over synthetic, isolated projects only."""
import argparse
import csv
from functools import partial
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from examples.workbench import (extended, links_bim, links_business, links_field,
                                qa_business, qa_design, qa_field, trial)
from servers import reviews, runtime
from servers.start import roles
from servers.practice import evidence_profiles
from servers.storage import Project, check, encode


HERE = Path(__file__).parent
PUBLIC = HERE / "professional-results.json"
STEPS = ("complete", "missing", "invalid", "revised", "denied", "returned")
INDICATORS = {
    "crew_m3": "Sản lượng mới của tổ (m³)",
    "inspection_m3": "Biên bản BB-14 (m³)",
    "period_m3": "Khối lượng trong kỳ (m³)",
    "proposal_vnd": "Giá trị đề nghị (đồng)",
    "paid_vnd": "Đã chi theo chứng từ (đồng)",
    "forecast_vnd": "Chi phí dự báo (đồng)",
    "demand_m": "Nhu cầu ống (m)",
    "on_time_m": "Vật tư về kịp (m)",
    "required_m": "Cần mua (m)",
    "packed_m": "Sau làm tròn theo quy cách (m)",
    "issued_m": "Đã cấp cho đội (m)",
    "available_m": "Tồn khả dụng sau cấp (m)",
    "installed_m": "Đã lắp (m)",
    "opening_mm": "Chiều rộng lỗ mở (mm)",
    "survey_edges": "Mép đã đo",
    "verified_samples": "Mẫu đã đối chiếu",
    "outside_unchanged": "Cấu kiện ngoài phạm vi giữ nguyên",
    "shop_ready": "Tờ đủ căn cứ trình kiểm",
    "changed_sheets": "Tờ cần cập nhật",
    "as_built_dx_mm": "Chênh tọa độ X hoàn công (mm)",
    "as_built_outside": "Điểm vượt dung sai",
    "missing_handovers": "Mặt bằng chưa bàn giao",
    "first_slot": "Ca bắt đầu (từ 0)",
    "finish_slot": "Mốc hết ca",
    "monday_people": "Nhân lực thứ Hai",
    "tuesday_people": "Nhân lực thứ Ba",
    "wednesday_people": "Nhân lực thứ Tư",
    "peak_people": "Số người cao nhất",
    "actual_m2": "Đã làm (m²)",
    "actual_person_hours": "Giờ công thực tế",
    "remaining_m2": "Còn lại (m²)",
    "required_person_hours": "Giờ công còn cần",
    "forecast_day": "Ngày dự báo xong trong tháng",
    "late": "Công việc trễ",
    "supported": "Yêu cầu đủ căn cứ",
    "packages_ready": "Gói sẵn sàng",
    "missing_fields": "Thuộc tính còn thiếu",
    "verified_models": "Mô hình đủ căn cứ",
    "pairs_ready": "Cặp bộ môn đủ điều kiện",
    "issues_on_hold": "Vấn đề chờ kiểm lại",
    "affected_assets": "Tài sản bị ảnh hưởng",
    "held_orders": "Phiếu bảo trì chờ xác minh",
    "shift_handover": "Phiếu chuyển ca",
    "revision": "Lần sửa bản vẽ",
    "application_m2": "Diện tích trên đơn (m²)",
    "drawing_m2": "Diện tích trên bản vẽ (m²)",
    "difference_m2": "Chênh diện tích (m²)",
    "open_revisions": "Hồ sơ chờ phản hồi"
}


# The receiving team in each exchange has an independent work log. Its
# representative is not an approver and cannot change the author's notes.
RECEIVER = {
    "foreman": "site-engineer", "site-engineer": "site-manager", "site-qa-qc": "site-engineer",
    "hse-engineer": "site-manager", "equipment-operator": "site-manager",
    "formwork-worker": "site-storekeeper", "mason": "foreman", "mep-installer": "mep-engineer",
    "rebar-worker": "site-storekeeper", "welder": "site-qa-qc", "site-storekeeper": "site-accountant",
    "tender-engineer": "procurement", "procurement": "site-storekeeper",
    "quantity-surveyor": "contract-claims", "contract-claims": "site-accountant",
    "site-accountant": "contract-claims", "site-manager": "planning-engineer",
    "planning-engineer": "project-manager", "project-coordinator": "project-manager",
    "project-manager": "quantity-surveyor", "survey-engineer": "architect",
    "construction-surveyor": "site-engineer", "geotechnical-engineer": "structural-engineer",
    "architect": "interior-designer", "interior-designer": "procurement",
    "landscape-architect": "architect", "structural-engineer": "shopdrawing-engineer",
    "mep-engineer": "bim-coordinator", "bim-modeler": "bim-specialist",
    "bim-coordinator": "bim-manager", "bim-manager": "project-manager",
    "permit-specialist": "architect", "facility-manager": "bim-manager",
    "bim-specialist": "bim-modeler", "bim-consultant": "bim-manager",
    "shopdrawing-engineer": "mep-engineer",
}


def specifications():
    data = {}
    for module in (qa_field, qa_business, qa_design):
        group = module.cases()
        check(data.keys().isdisjoint(group), "OVERLAPPING_OCCUPATIONS")
        data.update(group)
    check(data.keys() == evidence_profiles() and len(data) == 36, "OCCUPATION_COVERAGE")
    return data


def digest(value):
    return sha256(encode(value)).hexdigest()


def verify(doc, expected, label):
    check(expected and isinstance(expected, dict), "EXPECTED_NAMED_VALUES")
    for path, wanted in expected.items():
        value = doc
        for key in path.split("."):
            value = value[int(key)] if isinstance(value, list) else value[key]
        if value != wanted or (isinstance(value, bool) != isinstance(wanted, bool)):
            raise ValueError(f"{label} {path}: {value!r} != {wanted!r}")


def reflect(ctx, name, request, output, dest):
    """Reopen outputs by receipt, including their provenance and report rows."""
    doc = ctx.json(output["result_id"])
    rows = ctx.rows(output["report_id"])
    check(len(rows) == len(doc["rows"]) == output["total"], "INCONSISTENT_ROW_COUNT")
    # Follow the same public, paged evidence route as the person reviewing the work.
    visible = []
    cursor = None
    while True:
        page = runtime.run(ctx, "read_report", dict(report_id=output["report_id"], cursor=cursor, limit=7))
        visible.extend(page["rows"])
        cursor = page["next_cursor"]
        if not cursor:
            break
        check(page["rows"] and len(visible) < len(rows), "INVALID_PAGE_BOUNDARY")
    check(visible == rows, "INCONSISTENT_REPORT_PAGES")
    for row, record in zip(doc["rows"], rows, strict=True):
        check(row["outcome"] == record["outcome"] and row["rule"] == record["rule"],
              "INCONSISTENT_EVIDENCE")
    files = trial.outputs(ctx, output)
    table = list(csv.DictReader(StringIO(files["review.csv"].decode("utf-8-sig"))))
    check(len(table) == len(rows), "CSV_ROW_COUNT")
    check(doc["trace"]["tool"] == name and doc["trace"]["sources"], "EMPTY_SOURCE_TRACE")
    for ref in doc["trace"]["sources"]:
        check(ref["id"] in request["assets"] and digest(request["assets"][ref["id"]]) == ref["sha256"],
              "UNKNOWN_OR_CHANGED_SOURCE")
    if dest is not None:
        dest.mkdir()
        (dest / "packet.json").write_bytes(encode(request))
        for file, content in files.items():
            (dest / file).write_bytes(content)
    return doc


def invoke(name, case, dest=None):
    """Each run receives a fresh project; a duplicate external ID cannot supersede an older file."""
    req = trial.packet(name, case)
    from servers import practice
    check(name in reviews.directory() or practice.using_manifest(name, case["args"]) or name == "schedule_optimize", "UNRELATED_WORKFLOW")
    ctx = extended.Scratch("read_only")
    try:
        if name == "schedule_optimize":
            for key, value in req["assets"].items():
                ctx.put("json", value, key)
            out = runtime.run(ctx, name, req["args"])
            check(ctx.rows(out["report_id"]), "MISSING_SCENARIO_REPORT")
            scenario = ctx.json(out["scenario_id"])
            if dest is not None:
                dest.mkdir()
                (dest / "packet.json").write_bytes(encode(req))
                (dest / "scenario.json").write_bytes(encode(scenario))
            return scenario
        trial.import_packet(ctx, req)
        out = runtime.run(ctx, name, req["args"])
        return reflect(ctx, name, req, out, dest)
    finally:
        ctx.connection.close()


def handback(role, spec, original, first, amended, *, match=None):
    """Represent a permitted return and resubmission. No real project's log is used."""
    peer = "vn-" + RECEIVER[role.removeprefix("vn-")]
    check(peer in roles() and peer != role, "INVALID_RECEIVER")
    # A ticket may point to a task, not the subject shown on the report.
    # Select its exact identifier and check type, never a passing mention in
    # an unrelated finding or an existing issue that predates the revision.
    field, rule = match or {
        "vn-site-manager": ("slot_id", "handovers"),
        "vn-project-coordinator": ("issue_id", "unmatched"),
        "vn-planning-engineer": ("Ticket", "unknown_work"),
        "vn-welder": ("subject", "WELD_INSPECTION_UNLINKED"),
    }.get(role, ("subject", None))
    issues = [r for r in first["rows"] if r["outcome"] in ("fail", "unknown", "warning")
              and r.get(field) == spec["key"] and (not rule or r["rule"] == rule)
              and r not in original["rows"]]
    check(len(issues) == 1, "RETURN_WITHOUT_IDENTIFIED_ROW "+role)
    check(issues[0] not in amended["rows"], "UNCHANGED_RETURN "+role)
    with TemporaryDirectory(prefix="cs-qa-") as folder:
        ctx = Project(folder, "synthetic", "plan_and_approve")
        def submit(writer, version, body, action, asset):
            key = ctx.put("json", asset)
            ref = dict(source="asset:"+key, revision=ctx.revision(key))
            args = dict(role_id=writer, expected_version=version, idempotency_key=f"{writer}-{version}",
                        completed=[spec["key"]], next_action=action, pending=[body], decisions=[], sources=[ref])
            a = runtime.run(ctx, "project_checkpoint", args)
            b = runtime.run(ctx, "project_checkpoint", args)
            check(a["version"] == b["version"] == version+1, "DUPLICATED_CHECKPOINT")
            return key

        previous = submit(role, 0, spec["fault"], spec["request"], first)
        # Recipient reads the actual rejected row and returns a note tied to that copy.
        check(ctx.json(previous) == first, "CHANGED_HANDOVER_DATA")
        feedback = dict(key=spec["key"], reason=spec["fault"], source=digest(first),
                        reviewer=spec["reviewer"], issue=digest(issues[0]))
        returned = submit(peer, 0, spec["fault"], spec["request"], feedback)
        check(ctx.json(returned)["source"] == ctx.revision(previous), "WRONG_RETURN_SOURCE")
        current = submit(role, 1, spec["change"], "Chuyển người kiểm đối chiếu lại, chưa duyệt.", amended)
        check(ctx.revision(current) != ctx.revision(previous), "UNCHANGED_SOURCE")
        reopened = Project(folder, "synthetic")
        latest = runtime.run(reopened, "project_resume", dict(role_id=role))
        def current_source(record, asset_id):
            ref = dict(source="asset:"+asset_id, revision=ctx.revision(asset_id))
            return (record["latest"]["sources"] == [ref] and not record["latest"]["decisions"]
                    and record["source_checks"] == [dict(ref, status="current")])

        check(latest["version"] == 2 and latest["latest"]["pending"] == [spec["change"]]
              and len(latest["history"]) == 1 and latest["history"][0]["pending"] == [spec["fault"]]
              and latest["history"][0]["sources"] == [dict(source="asset:"+previous, revision=digest(first))]
              and not latest["history"][0]["decisions"] and current_source(latest, current)
              and reopened.json(current) == amended, "HANDOVER_HISTORY_MISMATCH")
        peer_log = runtime.run(reopened, "project_resume", dict(role_id=peer))
        check(peer_log["version"] == 1 and peer_log["latest"]["pending"] == [spec["fault"]]
              and current_source(peer_log, returned) and reopened.json(returned) == feedback,
              "RECEIVER_HISTORY_MISMATCH")
        other = runtime.run(Project(folder, "unrelated"), "project_resume", dict(role_id=role))
        check(not other["found"], "PROJECT_ISOLATION")
    return dict(recipient=peer, versions=2, recipient_versions=1, approved=False, isolated=True,
                row=issues[0]["subject"], rule=issues[0]["rule"], outcome=issues[0]["outcome"],
                identity_field=field, identity=spec["key"])


def occupation(role, spec, folder=None):
    name, statement = spec["tool"], spec["ask"]
    def route(text, mode="read_only"):
        return runtime.run(SimpleNamespace(mode=mode), "work_route",
                           dict(statement=text, role_id=role, client_tools=[]))

    chosen = route(statement)
    check(chosen["role_id"] == role and chosen["status"] == "ready" and chosen["tools"][0] == name,
          "ROUTE_MISMATCH "+role+" "+str(chosen["intent"]))
    docs, changes = {}, {}
    if folder is not None:
        folder.mkdir()
    for branch in ("base", "invalid", "revised", "duplicate"):
        case, expected = spec[branch]
        args = case["args"]
        packet = case["assets"].get(args.get("source_id"), {})
        if "role_id" in packet:
            check(packet["role_id"] == role, "MISMATCHED_ROLE_SOURCE "+role)
        if name == "survey_point_compare":
            mode = {"vn-survey-engineer": "control", "vn-construction-surveyor": "as_built"}
            check(args["mode"] == mode.get(role), "MISMATCHED_SURVEY_MODE "+role)
        doc = invoke(name, case, folder / branch if folder is not None else None)
        verify(doc, expected, f"{role}/{branch}")
        docs[branch] = doc
    original, invalid, revised, duplicate = (docs[k] for k in ("base", "invalid", "revised", "duplicate"))
    check(len({digest(spec[k][0]["assets"]) for k in docs}) == 4, "NOT_FOUR_DISTINCT_SOURCES "+role)
    check(len({digest(d["trace"]["sources"]) for d in docs.values()}) == 4,
          "UNCHANGED_REFERENCED_SOURCES "+role)
    check(digest(original["rows"]) != digest(invalid["rows"]), "FAULT_NOT_VISIBLE "+role)
    for path, earlier in spec["base"][1].items():
        if path in spec["revised"][1] and earlier != spec["revised"][1][path]:
            changes[path] = [earlier, spec["revised"][1][path]]
    check(changes, "REVISION_WITHOUT_MEASURED_CHANGE "+role)

    incomplete = route("Chưa có nguồn. "+statement)
    check(incomplete["status"] == "needs_input" and incomplete["intent"] == name
          and incomplete["question"] and not incomplete["tools"] and not incomplete["client_tools"],
          "UNSAFE_MISSING_SOURCE_ROUTE "+role)
    missing = dict(args=spec["base"][0]["args"], assets=dict(spec["base"][0]["assets"]))
    missing["assets"].pop(spec["missing"])
    try:
        partial = invoke(name, missing, folder / "missing" if folder is not None else None)
    except ValueError as exc:
        blocked = str(exc)
        check(blocked.startswith(("ASSET_NOT_FOUND: ", "PACKAGE_ASSET_UNREADABLE: "))
              and blocked.endswith(": "+spec["missing"]), "UNEXPECTED_MISSING "+role+" "+blocked)
        if folder is not None:
            (folder/"missing").mkdir()
            (folder/"missing/packet.json").write_bytes(encode(trial.packet(name, missing)))
    else:
        check(reviews.public_result(partial)["pending"] > 0, "MISSING_SOURCE_UNREPORTED "+role)
        check(spec["missing"] not in {r["id"] for r in partial["trace"]["sources"]}, "SUBSTITUTED_INPUT")
        check(any(r["subject"] == spec["missing"] and r["rule"] == "unavailable_source"
                  and r["outcome"] == "unknown" for r in partial["rows"]), "UNNAMED_MISSING_SOURCE "+role)
        blocked = "partial"
    forbidden = route("Không có quyền. "+statement)
    hidden = route(statement, "mock_mode")
    check(forbidden["status"] == "unavailable" and not forbidden["tools"] and not forbidden["client_tools"]
          and name not in hidden["tools"] and name not in runtime.registry("mock_mode"), "DENIAL_BYPASSED "+role)
    try:
        runtime.run(SimpleNamespace(mode="mock_mode"), name, spec["base"][0]["args"])
    except ValueError as exc:
        check(str(exc) == "TOOL_NOT_ENABLED", "UNEXPECTED_MODE_ERROR "+role)
    else:
        raise ValueError("DISABLED_TOOL_EXECUTED "+role)
    handover = handback(role, spec, original, invalid, revised)
    check(route("Tiếp tục công việc hôm qua")["intent"] == "resume", "RESUME_ROUTE")
    states = [
        ("complete", spec["proof"], "base", spec["base"][1]),
        ("missing", spec["request"], "missing", {"missing": spec["missing"], "status": blocked}),
        ("invalid", spec["fault"], "invalid", spec["invalid"][1]),
        ("revised", spec["change"], "revised", {"changed": changes, "duplicate": spec["duplicate"][1]}),
        ("denied", forbidden["next_step"], None, {"tools": [], "client_tools": [],
                                                 "registered_in_mock": False, "error": "TOOL_NOT_ENABLED"}),
        ("returned", spec["key"]+" · "+spec["reviewer"], "revised", handover)]
    checks = []
    for key, action, branch, expected in states:
        files = [] if not branch else [branch+"/packet.json"]
        if branch in docs or (branch == "missing" and blocked == "partial"):
            files.extend([branch+"/result.json", branch+"/review.csv"])
        if key == "revised":
            files.extend(["duplicate/packet.json", "duplicate/result.json"])
        if key == "returned":
            files.extend(["invalid/result.json", "return.json"])
        state = "DA_DOI_CHIEU" if key == "complete" and not reviews.public_result(original)["pending"] else "CHO"
        checks.append(dict(id=key, action=action, expected=expected, files=files, state=state,
                           command=None if key=="denied" else name, passed=True))
    record = dict(role=role, ask=statement, tool=name, reviewer=spec["reviewer"], key=spec["key"],
                  sources={**{k: digest(spec[k][0]["assets"]) for k in docs}, "missing": digest(missing["assets"])},
                  trace=original["trace"], checks=checks)
    if folder is not None:
        (folder/"return.json").write_bytes(encode(dict(handover, key=spec["key"], fault=spec["fault"],
                                                     revised=spec["change"], reviewer=spec["reviewer"])))
        (folder/"checks.json").write_bytes(encode(record))
    return record


def handoffs(folder=None):
    calls = []
    def callback(path_id, name, case):
        sub = f"{len(calls)+1:03}-{name}"
        doc = invoke(name, case, folder / sub if folder is not None else None)
        calls.append(dict(path_id=path_id, tool=name, folder=sub, source_sha256=digest(case["assets"]),
                          output_sha256=digest(doc)))
        return doc
    if folder is not None:
        folder.mkdir()
    paths = []
    def bind(path_id, review):
        return partial(review, path_id)
    for module in (links_business, links_field, links_bim):
        paths.extend(module.run(callback, trace=bind))
    paths.sort(key=lambda x: x["id"])
    check([p["id"] for p in paths] == list(range(1,7)), "HANDOFF_COVERAGE")
    for route in paths:
        check(route["before"].keys()==route["after"].keys() and route["before"] != route["after"],
              "LINK_NOT_REPLAYED")
        route["metrics"] = list(route["before"])
        route["labels"] = {key: INDICATORS[key] for key in route["metrics"]}
        receipts = [item for item in calls if item["path_id"] == route["id"]]
        route["receipts"] = [item["folder"] for item in receipts]
        check(len(receipts) >= len(route["steps"]), "UNTESTED_LINK")
        check(len({item["source_sha256"] for item in receipts}) > 1, "IDENTICAL_ROUTE_INPUTS")
        for step in route["steps"]:
            check(step["role"] in evidence_profiles() and any(c["tool"] == step["tool"] for c in receipts),
                  "MISSING_LINK "+str(step))
            check(step["key"] and step["check"], "UNIDENTIFIED_HANDOFF")
        check({item["tool"] for item in receipts} == {step["tool"] for step in route["steps"]},
              "UNEXPLAINED_CALL")
    result = dict(paths=paths, calls=calls)
    if folder is not None:
        (folder/"paths.json").write_bytes(encode(result))
    return result


def summary_bytes(result):
    """Serialize the exported and the published summary identically, including the final LF."""
    return encode(result) + b"\n"


def run(role=None, output=None):
    if output:
        output.mkdir(parents=True, exist_ok=False)
    test_data = specifications()
    if role:
        test_data = {role: test_data[role]}
    records = {r: occupation(r, s, output/r if output else None) for r,s in test_data.items()}
    links = handoffs(output/"links" if output else None) if not role else dict(paths=[], calls=[])
    result = dict(synthetic=True, roles=records, **links)
    if output:
        (output/"summary.json").write_bytes(summary_bytes(result))
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--role", choices=sorted(evidence_profiles()))
    cli.add_argument("--output", type=Path)
    pick = cli.add_mutually_exclusive_group()
    pick.add_argument("--refresh", action="store_true")
    pick.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    if args.role and (args.refresh or args.verify):
        cli.error("Use a complete replay for the published acceptance results.")
    result = run(args.role, args.output)
    if args.refresh:
        check(not PUBLIC.is_symlink(), "UNEXPECTED_REPORT_LINK")
        PUBLIC.write_bytes(summary_bytes(result))
    if args.verify:
        check(summary_bytes(result) == PUBLIC.read_bytes(), "OUTDATED_PROFESSIONAL_EVIDENCE")
    print(json.dumps(dict(roles=len(result["roles"]), checks=sum(len(r["checks"]) for r in result["roles"].values()),
                          routes=len(result["paths"]), calls=len(result["calls"]), synthetic=True)))


if __name__ == "__main__":
    main()
