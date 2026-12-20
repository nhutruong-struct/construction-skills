"""Run and export the four independent acceptance steps for each registered assignment."""
import argparse
from base64 import b64encode
import json
from pathlib import Path

from examples.workbench import practice, proof, trial
from servers.review_export import draft_csv, draft_workbook
from servers.storage import check, encode

PUBLIC = Path(__file__).with_name("assignment-results.json")
BOOKS = Path(__file__).with_name("assignment-books")


def one(job, spec, root=None, refresh=False):
    code, role = job.code, job.role_id
    folder = root / code if root else None
    if folder:
        folder.mkdir()
    records, docs = [], []
    for stage in practice.STATES:
        case = practice.case(code, stage)
        packet = trial.packet(job.tool, case)
        demo = trial.sample(job.tool, case)
        doc = proof.invoke(job.tool, case, folder / stage if folder else None)
        check(doc == demo, "DIFFERENT_PACKET_RESULT " + code)
        expected = spec[stage][1]
        proof.verify(doc, expected, code + "/" + stage)
        trace = doc["trace"]["sources"]
        check({x["id"] for x in trace} == set(case["assets"]), "UNUSED_EXERCISE_ASSET")
        records.append(dict(id=stage, expected=expected, source_sha256=proof.digest(packet),
                            result_sha256=proof.digest(doc), rows=len(doc["rows"]),
                            pending=proof.reviews.public_result(doc)["pending"]))
        docs.append(doc)
        if refresh:
            # Only fixtures from the registered synthetic exercises reach this branch.
            book = draft_workbook(doc)
            check(book is not None, "OPENPYXL_REQUIRED_TO_REFRESH_BOOKS")
            BOOKS.mkdir(exist_ok=True)
            target = BOOKS / (code + "-" + stage + ".xlsx")
            check(not BOOKS.is_symlink() and not BOOKS.is_junction() and not target.is_symlink(), "INVALID_BOOK_LINK")
            if not target.is_file() or target.read_bytes() != book:
                target.write_bytes(book)
    original, first, amended = docs
    rejected = [r for r in first["rows"] if r["subject"] == spec["key"]
                and r["outcome"] in ("fail", "warning", "unknown")]
    check(len(rejected) == 1 and rejected[0]["evidence_rows"], "NO_UNIQUE_RETURN_ROW " + code)
    for candidate in (original, amended):
        check(not any(r["subject"] == spec["key"] and r["outcome"] in ("fail", "warning", "unknown")
                      for r in candidate["rows"]), "RETURN_NOT_RESOLVED " + code)
    reviewer = rejected[0]["recipient"]
    outcome = proof.handback(role, dict(spec, reviewer=reviewer), original, first, amended,
                             match=("subject", rejected[0]["rule"]))
    records.append(dict(id="returned", outcome=outcome, issue_sha256=proof.digest(rejected[0]),
                        reviewer=reviewer, return_reason=spec["fault"], correction=spec["change"]))
    result = dict(code=code, role=role, tool=job.tool, skill=job.skill, checks=records)
    if folder:
        (folder / "return.json").write_bytes(encode(records[-1]))
        (folder / "summary.json").write_bytes(encode(result))
    return result


def run(code=None, output=None, refresh=False):
    if output is not None:
        output.mkdir(parents=True, exist_ok=False)
    examples = practice.exercises()
    jobs = practice.jobs()
    names = [code] if code else sorted(jobs)
    results = {key: one(jobs[key], examples[key], output, refresh) for key in names}
    receipt = dict(synthetic=True, roles=len(results), cases=sum(len(r["checks"]) for r in results.values()),
                   assignments=results)
    if output:
        (output / "summary.json").write_bytes(encode(receipt) + b"\n")
    return receipt


def public():
    """Use published receipts and bundled workbook bytes. Rendering needs neither Excel nor a project."""
    results = json.loads(PUBLIC.read_bytes())
    labels = json.loads((PUBLIC.parent / "assignment-labels.json").read_bytes())
    jobs = practice.jobs()
    check(set(labels) == set(jobs), "MISSING_ASSIGNMENT_TRANSLATIONS")
    check(results["assignments"].keys() == jobs.keys(), "OUTDATED_ASSIGNMENT_LIST")
    entries = []
    for code, entry in sorted(results["assignments"].items()):
        job = jobs[code]
        stages = []
        for item in entry["checks"][:3]:
            stage = item["id"]
            source = practice.case(code, stage)
            packet = trial.packet(job.tool, source)
            doc = trial.sample(job.tool, source)
            check(proof.digest(doc) == item["result_sha256"] and proof.digest(packet) == item["source_sha256"],
                  "OUTDATED_ASSIGNMENT_RESULT " + code)
            book = (BOOKS / (code + "-" + stage + ".xlsx")).read_bytes()
            stages.append(dict(id=stage, expected=item["expected"], result=doc, packet=packet,
                               csv=b64encode(draft_csv(doc["rows"])).decode("ascii"),
                               workbook=b64encode(book).decode("ascii")))
        entries.append(dict(code=code, role=job.role_id, tool=job.tool, skill=job.skill, title=job.title,
                            en=job.en, first=job.first, copy=labels[code], profile=job.profile, stages=stages,
                            handback=entry["checks"][3]))
    return entries


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--role", choices=sorted(practice.jobs()), help="Review number, e.g. R18")
    cli.add_argument("--output", type=Path, help="Create a new directory for synthetic evidence")
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--refresh", action="store_true", help="Rebuild all published sample evidence")
    group.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    if args.role and (args.refresh or args.verify):
        cli.error("A published run must cover all roles.")
    result = run(args.role, args.output, args.refresh)
    raw = encode(result) + b"\n"
    if args.refresh:
        check(not PUBLIC.is_symlink(), "INVALID_RECEIPT_PATH")
        PUBLIC.write_bytes(raw)
    if args.verify:
        check(PUBLIC.read_bytes() == raw, "OUTDATED_ASSIGNMENT_RECEIPT")
    print(json.dumps({k: result[k] for k in ("roles", "cases", "synthetic")}))


if __name__ == "__main__":
    main()
