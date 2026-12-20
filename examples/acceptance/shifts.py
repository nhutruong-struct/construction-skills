"""Run three additional rehearsal checks per role in a disposable mock project."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from examples.acceptance.roles import AS_OF, public_roles
from servers import ledger, runtime
from servers.review_assets import fingerprint, parse
from servers.storage import Project, check

RESULT = Path(__file__).with_name("shift-results.json")


def _missing_evidence(role, row):
    fields, values = csv.reader(io.StringIO(row["pass"]["csv"]))
    values[fields.index("minh_chung")] = ""
    output = io.StringIO(newline="")
    csv.writer(output, lineterminator="\n").writerows((fields, values))
    counts, errors = ledger.audit(output.getvalue().encode("utf-8"), role, AS_OF)
    check(counts["incomplete"] == 1 and errors == [
        dict(line=2, flags=["incomplete"], check_fields=["minh_chung"])], "MISSING_EVIDENCE_NOT_CAUGHT")
    return errors[0]


def _note(role, row, refs):
    field, = row["hold"]["issues"][0]["check_fields"]
    return dict(role_id=role, expected_version=0, idempotency_key=role + "-shift",
                completed=["Đã rà một dòng đủ trường trong sổ mẫu."],
                pending=["Giữ CHO dòng 2 của sổ còn vướng. Cần bổ sung " + field + "."],
                next_action="Chuyển " + row["reviewer"] + " đối chiếu nguồn giả định và ngày hẹn.",
                sources=refs, decisions=["Chỉ thực hành. Không cấp quyền hoặc xác nhận nghiệp vụ."])


def _rehearse(ctx, role, row):
    check(ctx.mode == "mock_mode" and ctx.project == "shift-demo", "MOCK_REQUIRED")
    refs = []
    for key in ("pass", "hold"):
        data = row[key]["csv"].encode("utf-8")
        asset = ctx.put("csv", data, role + "-" + key)
        check(ctx.revision(asset) == sha256(data).hexdigest(), "BAD_LEDGER_REVISION")
        refs.append(dict(source="asset:" + asset, revision=ctx.revision(asset)))
    note = _note(role, row, refs)
    wrong = dict(note, sources=[refs[0], dict(refs[1], revision=refs[0]["revision"])])
    try:
        runtime.run(ctx, "project_checkpoint", wrong)
    except ValueError as exc:
        check(str(exc) == "SOURCE_UNAVAILABLE_OR_STALE", "UNEXPECTED_SHIFT_FAILURE")
    else:
        raise ValueError("STALE_REVISION_ACCEPTED")
    check(not runtime.run(ctx, "project_resume", dict(role_id=role))["found"], "STALE_NOTE_PERSISTED")
    receipt = runtime.run(ctx, "project_checkpoint", note)
    retry = runtime.run(ctx, "project_checkpoint", note)
    check(receipt["version"] == 1 and not receipt["replayed"] and dict(receipt, replayed=True) == retry,
          "UNEXPECTED_DUPLICATE_NOTE")
    return note


def exercise():
    roles = public_roles()
    checks = {}
    with TemporaryDirectory(prefix="cs-shifts-") as root:
        ctx = Project(root, "shift-demo", mode="mock_mode")
        notes = {role: _rehearse(ctx, role, row) for role, row in roles.items()}
        resumed = Project(root, "shift-demo", mode="mock_mode")
        isolated = Project(root, "other-demo", mode="mock_mode")
        for role, row in roles.items():
            check(not runtime.run(isolated, "project_resume", {"role_id": role})["found"],
                  "CROSS_PROJECT_NOTE")
            note = notes[role]
            state = runtime.run(resumed, "project_resume", dict(role_id=role))
            check(state["role_id"] == role and state["found"] and state["version"] == 1 and not state["history"]
                  and all(state["latest"][k] == note[k] for k in
                          ("completed", "pending", "next_action", "sources", "decisions"))
                  and state["source_checks"] == [dict(source, status="current") for source in note["sources"]],
                  "SHIFT_READBACK_MISMATCH")
            checks[role] = dict(missing_evidence=_missing_evidence(role, row), wrong_revision="rejected",
                                resumption=dict(version=1, retry="replayed", isolated=True, sources=state["source_checks"],
                                                pending=note["pending"], next_action=note["next_action"]))
    return dict(simulated=True, as_of=AS_OF.isoformat(), source_sha256=fingerprint(roles), roles=checks)


def public_shifts(roles):
    result = parse(RESULT.read_bytes())
    check(set(result) == {"simulated", "as_of", "source_sha256", "roles"} and type(result["roles"]) is dict
          and result["source_sha256"] == fingerprint(roles) and result["roles"].keys() == roles.keys()
          and result["simulated"] is True and result["as_of"] == AS_OF.isoformat(), "STALE_ROLE_REHEARSAL")
    for role, item in roles.items():
        data = result["roles"][role]
        check(type(data) is dict and set(data) == {"missing_evidence", "wrong_revision", "resumption"}
              and data["missing_evidence"] == _missing_evidence(role, item)
              and data["wrong_revision"] == "rejected", "ROLE_REHEARSAL_MISMATCH")
        refs = [dict(source=f"asset:{role}-{k}", revision=sha256(item[k]["csv"].encode()).hexdigest())
                for k in ("pass", "hold")]
        note = _note(role, item, refs)
        expected = dict(version=1, retry="replayed", isolated=True,
                        sources=[dict(r, status="current") for r in refs], pending=note["pending"],
                        next_action=note["next_action"])
        check(fingerprint(data["resumption"]) == fingerprint(expected), "WRONG_SHIFT_RESULT")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Refresh the public deterministic receipt")
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    report = exercise()
    if args.build:
        RESULT.write_bytes(json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8"))
    check(report == public_shifts(public_roles()), "ROLE_REHEARSAL_CHANGED")
    print(json.dumps(report if args.full else dict(simulated=True, roles=len(report["roles"]),
                     checks=3 * len(report["roles"]), source_sha256=report["source_sha256"]),
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
