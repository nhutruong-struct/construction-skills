"""Reproduce the v0.35 acceptance dossier. No host, network or project input."""
import argparse
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import re
from types import SimpleNamespace

from examples.workbench import (assignments, handoff_delivery, handoff_periods, handoff_scope,
                                practice, proof, replay)
from servers.version import VERSION
from servers import coach, runtime
from servers.catalog import ROOT
from servers.start import roles
from servers.storage import check, encode

PUBLIC = Path(__file__).with_name("assurance-results.json")
BOOK = PUBLIC.with_suffix(".xlsx")
LABELS = PUBLIC.with_name("handoff-labels.json")
LINKS = {"L01": ("R17", "R18"), "L02": ("R13", "R11"), "L03": ("R21", "R23"),
         "L04": ("R01", "R18"), "L05": ("R31", "R33"), "L06": ("R32", "R31")}
GUARDS = (("Thiếu nguồn.", "needs_input", "lần sửa"),
          ("Chưa xác nhận quyền đọc.", "unavailable", ""),
          ("Chưa chọn phiên đích.", "needs_input", "PID"))
# Names only. The synthetic client never calls a host.
PEERS = ["mcp__RevitBridge__revit_" + suffix for suffix in (
    "list_available_targets", "switch_target", "health", "get_current_target", "get_document_state")]


def plans():
    """Read the two prompts and the private field test requirement from each job plan."""
    result = {}
    for path in sorted((ROOT / "docs").glob("roles-*-plan.md")):
        blocks = re.findall(r'<a id="audit-(\d+)"></a>(.*?)(?=<a id=|\Z)', path.read_text("utf8"), re.S)
        for number, body in blocks:
            code = "R" + number
            check(code not in result, "DUPLICATE_ROLE_PLAN " + code)
            trial, = re.findall(r'<!-- ROUTE-TRIAL -->(.*?)<!-- /ROUTE-TRIAL -->', body, re.S)
            alternate, extra = re.findall(r'“([^”]+)”', trial)
            field, = re.findall(r'^- \*\*Thử tại đơn vị\*\* · (.+)$', body, re.M)
            role = re.findall(r'\[\x60(vn-[a-z-]+)\x60\]', body)[0]
            result[code] = dict(role=role, alternate=alternate, extra=extra, field=field,
                                reference=path.name + "#audit-" + number)
    return result


def route(job, stage, text, tool):
    def ask(statement, clients):
        return runtime.run(SimpleNamespace(mode="read_only"), "work_route",
                           dict(statement=statement, role_id=job.role_id, client_tools=clients))

    match = ask(text, [])
    check((match["status"], match["role_id"], match["intent"], match["tools"][:1], match["client_tools"])
          == ("ready", job.role_id, tool, [tool], []), "WRONG_ROUTE " + job.code)
    if stage == "extra":
        check(job.skill in match["skills"] and "source_id" in match["next_step"]
              and job.profile in match["next_step"], "WRONG_INPUT_FORM " + job.code)
    guards = []
    for prefix, status, keyword in GUARDS:
        got = ask(f"{prefix} {text} Revit đang mở.", PEERS)
        check(got["status"] == status and got["role_id"] == job.role_id
              and not got["tools"] and not got["client_tools"], "UNGUARDED_ROUTE " + job.code)
        if keyword:
            check(got["question"].count("?") == 1 and keyword in got["question"], "MISSING_HINT " + job.code)
        guards.append(status)
    return dict(group=stage, text=text, tool=tool, guards=guards)


def validate_role(job, base, added):
    code = job.code
    check((base["role"], added["role"], added["code"], added["skill"], added["tool"])
          == (job.role_id, job.role_id, code, job.skill, job.tool), "MISMATCHED_JOB " + code)
    old, new = base["checks"], added["checks"]
    check(tuple(x["id"] for x in old) == proof.STEPS and all(x["passed"] is True for x in old)
          and [x["id"] for x in new] == ["base", "invalid", "revised", "returned"], "INCOMPLETE_JOB " + code)
    check(old[4]["command"] is None and old[4]["expected"]["tools"] == []
          and old[4]["expected"]["client_tools"] == [], "DENIAL_FAILED " + code)
    for ret in (old[-1]["expected"], new[-1]["outcome"]):
        check(ret["approved"] is False and ret["isolated"] is True and ret["versions"] == 2
              and ret["recipient_versions"] == 1 and ret["recipient"] in roles()
              and ret["row"] and ret["rule"], "UNVERIFIED_RETURN " + code)
    check(len({x["source_sha256"] for x in new[:3]}) == 3 and new[1]["pending"] > 0
          and all(x["rows"] > 0 for x in new[:3]), "INCOMPLETE_REVISION " + code)
    check(set(base["sources"]) == {"base", "invalid", "revised", "missing", "duplicate"},
          "MISSING_ORIGINAL_SOURCES " + code)
    digests = [*base["sources"].values(), new[-1]["issue_sha256"]]
    for x in new[:3]:
        digests.extend([x["source_sha256"], x["result_sha256"]])
    check(all(re.fullmatch("[0-9a-f]{64}", h) for h in digests), "BAD_DIGEST " + code)


def changes():
    result = {}
    for module in (handoff_periods, handoff_scope, handoff_delivery):
        part = module.run()
        check(result.keys().isdisjoint(part), "DUPLICATE_LINK")
        result.update(part)
    return dict(sorted(result.items()))


def validate_links(base, links, labels):
    paths, receipts = base["paths"], base["calls"]
    check([r["id"] for r in paths] == list(range(1, 7)) and len(receipts) == 76, "BASE_HANDOFFS")
    for row in paths:
        calls = [c for c in receipts if c["path_id"] == row["id"]]
        check(row["before"] != row["after"] and row["before"].keys() == row["after"].keys()
              and [c["folder"] for c in calls] == row["receipts"]
              and {c["tool"] for c in calls} == {s["tool"] for s in row["steps"]}, "UNVERIFIED_BASE_LINK")
    check(links.keys() == LINKS.keys(), "NEW_HANDOFFS")
    indicators = set()
    for key, item in links.items():
        delta, fixed = item["changed"], item["unchanged"]
        check((item["sender"], item["recipient"]) == LINKS[key] and delta and fixed
              and delta.keys().isdisjoint(fixed) and all(len(v) == 2 and v[0] != v[1] for v in delta.values())
              and item["checks"] and all(v is True for v in item["checks"].values()), "UNVERIFIED_LINK " + key)
        sources = item["sources"]
        check(len({s["id"] for s in sources}) == len(sources)
              and len({s["sha256"] for s in sources}) >= 2
              and all(s["id"] and re.fullmatch("[0-9a-f]{64}", s["sha256"]) for s in sources),
              "UNVERIFIED_SOURCE " + key)
        indicators.update(delta)
        indicators.update(fixed)
    check(labels.keys() == indicators and all(len(t) == 2 and all(t) for t in labels.values()),
          "UNLABELLED_MEASURE")


def summarize(base, extra, links):
    jobs, inputs = practice.jobs(), plans()
    from servers.route_rules import CREWS
    from servers.practice import evidence_profiles
    check(evidence_profiles() == set(base["roles"]) == {j.role_id for j in jobs.values()}
          and inputs.keys() == jobs.keys() == extra["assignments"].keys()
          and set(jobs) == {f"R{i:02d}" for i in range(1, 37)}, "INCOMPLETE_COVERAGE")
    check(base["synthetic"] is True and extra["synthetic"] is True
          and (extra["roles"], extra["cases"]) == (36, 144), "SAMPLES_ONLY")
    labels = json.loads(LABELS.read_bytes())
    validate_links(base, links, labels)
    people, queries = {}, []
    for code, job in sorted(jobs.items()):
        source = inputs[code]
        original = base["roles"][job.role_id]
        added = extra["assignments"][code]
        validate_role(job, original, added)
        check(job.role_id == source["role"], "WRONG_PLAN " + code)
        for kind, text in (("original", original["ask"]), ("alternate", source["alternate"]),
                           ("extra", source["extra"])):
            target = job.tool if kind == "extra" else original["tool"]
            queries.append(dict(code=code, **route(job, kind, text, target)))
        returned = added["checks"][-1]
        people[code] = dict(role=job.role_id, title=(f"Đội trưởng · {CREWS[job.role_id]['label']}"
                            if job.role_id in CREWS else coach.profile(job.role_id)["title"]),
                            base=original["tool"], extra=job.tool, skill=job.skill, profile=job.profile,
                            original=len(original["checks"]), additional=len(added["checks"]),
                            reviewer=returned["reviewer"], correction=returned["correction"],
                            issue=returned["outcome"]["row"], field=source["field"],
                            plan=source["reference"], field_status="awaiting_evidence",
                            base_sha256=proof.digest(original), extra_sha256=proof.digest(added))
    check(len({(x["code"], x["text"]) for x in queries}) == 108, "DUPLICATE_QUESTION")
    initial = sum(x["original"] for x in people.values())
    new = sum(x["additional"] for x in people.values())
    counts = dict(roles=len(people), original=initial, additional=new, cases=initial + new,
                  queries=len(queries), guards=sum(len(x["guards"]) for x in queries),
                  paths=len(base["paths"]), calls=len(base["calls"]), variations=len(links),
                  changed=sum(len(x["changed"]) for x in links.values()),
                  unchanged=sum(len(x["unchanged"]) for x in links.values()),
                  awaiting_field=len(people))
    legacy = [{"id": p["id"], "title": p["title"], "change": p["change"],
               "reviewer": p["reviewer"], "outcome": p["outcome"], "receipts": len(p["receipts"])}
              for p in base["paths"]]
    return dict(version=VERSION, synthetic=True, issued=False, counts=counts,
                evidence={proof.PUBLIC.name: sha256(proof.summary_bytes(base)).hexdigest(),
                          assignments.PUBLIC.name: sha256(encode(extra) + b"\n").hexdigest()},
                roles=people, queries=queries, original_paths=legacy, links=links, labels=labels)


def tables(report):
    overview, ledger, prompts, handoffs, metrics, sources = [], [], [], [], [], []
    for code, r in sorted(report["roles"].items()):
        overview.append({"Mã": code, "Vị trí": r["title"], "Ca gốc": r["original"],
                         "Ca mới": r["additional"], "Lệnh gốc": r["base"], "Lệnh bổ sung": r["extra"],
                         "Hồ sơ": r["profile"], "Skill bổ sung hoặc mở rộng": r["skill"],
                         "Dòng trả lại": r["issue"], "Cách sửa trong mẫu": r["correction"],
                         "Đầu mối kiểm": r["reviewer"], "SHA-256 gốc": r["base_sha256"],
                         "SHA-256 bổ sung": r["extra_sha256"]})
        ledger.append({"Mã": code, "Vị trí": r["title"], "Trạng thái": "Chờ kiểm trực tiếp",
                       "Phạm vi kiểm riêng tại đơn vị": r["field"], "Mã bằng chứng": "",
                       "Quyền sử dụng": "", "Ứng dụng và phiên bản": "", "Mã bản đầu": "",
                       "Mã bản sửa": "", "Lỗi hoặc phần thiếu": "", "Đối chứng độc lập": "",
                       "Sai khác": "", "Người kiểm": "", "Phản hồi bên nhận": "", "Ngày kiểm": ""})
    for q in report["queries"]:
        prompts.append({"Mã": q["code"], "Nhóm": {"original": "Gốc", "alternate": "Cách nói khác",
                        "extra": "Bổ sung"}[q["group"]], "Câu giao việc": q["text"], "Lệnh chọn": q["tool"],
                        "Thiếu nguồn": q["guards"][0], "Thiếu quyền": q["guards"][1],
                        "Thiếu phiên đích": q["guards"][2]})
    for row in report["original_paths"]:
        handoffs.append({"Mã": f"B{row['id']:02d}", "Tuyến": row["title"], "Bên kiểm": row["reviewer"],
                         "Đối chiếu": row["change"], "Kết quả": row["outcome"]})
    for code, link in sorted(report["links"].items()):
        handoffs.append({"Mã": code, "Tuyến": link["name"],
                         "Bên kiểm": link["sender"] + " → " + link["recipient"],
                         "Đối chiếu": "Xem trang Chỉ tiêu và Nguồn",
                         "Kết quả": f"{len(link['changed'])} thay đổi, {len(link['unchanged'])} giữ nguyên"})
        for group in ("changed", "unchanged"):
            for key, value in sorted(link[group].items()):
                a, b = value if group == "changed" else (value, value)
                metrics.append({"Mã": code, "Chỉ tiêu": report["labels"][key][0], "Trước": a, "Sau": b,
                                "Đối chiếu": "Thay đổi" if group == "changed" else "Giữ nguyên", "Khóa": key})
        for source in link["sources"]:
            sources.append({"Mã": code, "Mã nguồn": source["id"], "SHA-256": source["sha256"]})
    return {
        "roles": ("Vị trí", "Ca đối chứng trên hồ sơ giả lập. Chưa phê duyệt hồ sơ thật.", overview),
        "routing": ("Định tuyến", "Bộ định tuyến chỉ chọn lệnh. Ba cột cuối kiểm tình huống phải dừng.", prompts),
        "handoffs": ("Bàn giao", "B01–B06 là tuyến gốc. L01–L06 kiểm thay đổi và phần độc lập.", handoffs),
        "measures": ("Chỉ tiêu", "Xem đơn vị bên cạnh chỉ tiêu. Đối chiếu cả những số cần giữ nguyên.", metrics),
        "sources": ("Nguồn", "Dấu SHA-256 của các nguồn mẫu dùng cho L01–L06.", sources),
        "field": ("Thử tại đơn vị", "Lưu bản điền riêng ngoài kho mã. Không đưa dữ liệu dự án lên trang.", ledger),
    }


def run():
    base = proof.run()
    check(proof.summary_bytes(base) == proof.PUBLIC.read_bytes(), "STALE_BASELINE")
    extra = assignments.run()
    check(encode(extra) + b"\n" == assignments.PUBLIC.read_bytes(), "STALE_ASSIGNMENT")
    return summarize(base, extra, changes())


def public():
    """Embed only the frozen, synthetic release files. Never read a user's output directory."""
    data = json.loads(PUBLIC.read_bytes())
    check(data["synthetic"] is True and data["issued"] is False
          and all(v["field_status"] == "awaiting_evidence" for v in data["roles"].values()), "PRIVATE_RECORD")
    for path in (proof.PUBLIC, assignments.PUBLIC):
        check(sha256(path.read_bytes()).hexdigest() == data["evidence"][path.name], "STALE_RECEIPT")
    links = {key: encode(dict(synthetic=True, issued=False, id=key, link=row)).decode("utf8")
             for key, row in data["links"].items()}
    return dict(report=data, payload=PUBLIC.read_bytes().decode("utf8"), linkFiles=links,
                workbook=b64encode(BOOK.read_bytes()).decode("ascii"))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, help="Write JSON, CSV and optional Excel to a new folder")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--refresh", action="store_true", help="Rebuild the two published example files")
    args = cli.parse_args()
    data = run()
    raw = encode(data) + b"\n"
    if args.verify:
        check(PUBLIC.read_bytes() == raw, "OUTDATED_ASSURANCE")
    if args.refresh:
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as folder:
            sample = Path(folder) / "sample"
            replay.publish(sample, data, tables(data))
            book = sample / "review.xlsx"
            check(book.exists(), "OPENPYXL_REQUIRED_TO_REFRESH_BOOK")
            check(not PUBLIC.is_symlink() and not BOOK.is_symlink(), "UNEXPECTED_LINK")
            BOOK.write_bytes(book.read_bytes())
            PUBLIC.write_bytes(raw)
    if args.output:
        replay.publish(args.output, data, tables(data))
    print(json.dumps(dict(synthetic=True, issued=False, **data["counts"])))


if __name__ == "__main__":
    main()
