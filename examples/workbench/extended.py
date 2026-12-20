"""Replay the original Hub contracts against an isolated, synthetic SQLite database."""
import argparse
from base64 import b64encode
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3

from examples.workbench import advisory, coordination, design, options, trial
from servers import professional, reviews, runtime
from servers.catalog import unique_pairs
from servers.review_export import draft_csv, draft_workbook
from servers.storage import MAX_FILE, Project, check, encode, valid_id


class Scratch(Project):
    """Use Project's storage and validation with no project file or native hosts."""

    def __init__(self, mode):
        self.connection = sqlite3.connect(":memory:")
        self.connection.row_factory = sqlite3.Row
        super().__init__(Path.cwd(), "demo-roles", mode=mode)

    @contextmanager
    def db(self, lock=False):
        with self.connection:
            if lock:
                self.connection.execute("BEGIN IMMEDIATE")
            yield self.connection


def cases():
    entries = options.cases()
    entries["design_structural_options"] = coordination.options_case()
    entries["design_structural_options"]["expect"] = dict(options=2)
    advisories = advisory.cases(project="demo-roles")
    entries.update({key: advisories[key] for key in sorted(PREVIEW)})
    entries["design_rank_layouts"] = design.layout_case()
    risk = entries["schedule_risk"]
    entries["schedule_cpm"] = dict(
        args=dict(schedule_id="net-w30", calendar_id="cal-w30", data_date="2026-07-27"),
        assets={k: risk["assets"][k] for k in ("net-w30", "cal-w30")},
        expect=dict(critical_count=3, finish="2026-07-30T16:00:00+07:00",
                    work_minutes=1920, float_C=480))
    risk["expect"]["trials"] = risk["args"]["trials"]
    entries["schedule_optimize"]["expect"].update(peak=10, finish_slot=5, cost_vnd=9300000)
    check(entries.keys() == professional.SUPPLEMENTS.keys(), "MISSING_SUPPLEMENT")
    return entries


REQUESTS = {"cde_propose_sync": "cde-preview", "design_structural_options": "structural-options", "revit_propose_links": "link-preview",
            "docs_propose_batch": "sheet-preview", "design_rank_layouts": "layout-options", "schedule_risk": "pc-risk", "schedule_optimize": "pc-options",
            "schedule_cpm": "vn-planning-engineer-cpm"}
PREVIEW = runtime.ADVISORY


def read(ctx, name, args, sources, result):
    """Resolve local receipt IDs before publishing examples. Never publish approval tokens."""
    rows = ctx.rows(result["report_id"])
    data = {}
    summary = {k: v for k, v in result.items() if not k.endswith("_id")}
    if name in PREVIEW:
        receipt = ctx.get("advisory", result["proposal_id"])
        check(receipt.pop("report_id") == result["report_id"], "ADVISORY_REPORT_MISMATCH")
        check(not receipt["executable"] and not receipt["sent"] and not receipt["write_allowed"],
              "ADVISORY_NOT_ISOLATED")
        data = {k: v for k, v in receipt.items() if k not in ("summary", "rows")}
    elif name == "design_structural_options":
        doc = ctx.json(result["options_id"])
        check(doc["assumptions_id"] == result["assumptions_id"], "ASSUMPTIONS_MISMATCH")
        data = dict(options=doc["options"], assumptions=ctx.json(result["assumptions_id"]))
        summary["options"] = len(data["options"])
    elif name == "design_rank_layouts":
        data = ctx.json(result["options_id"])
    elif name == "schedule_risk":
        summary.update(trials=args["trials"], seed=args["seed"])
    elif name == "schedule_cpm":
        floats = {row["subject"]: int(re.search(r"float_min=(-?\d+)", row["detail"])[1])
                  for row in rows if row["rule"] in {"critical", "dates"}}
        data = dict(float_minutes=floats,
                    critical_activities=[key for key, value in floats.items() if value == 0])
        if "C" in floats:
            summary["float_C"] = floats["C"]
        network = ctx.json(args["schedule_id"])
        if all(not r["lag_work_min"] or int(r["lag_work_min"]) == 0 for r in network["rows"]):
            # The longest path, not the sum of parallel activities or repeated target rows.
            duration = {r["activity_id"]: int(r["duration_work_min"]) for r in network["rows"]}
            predecessors = {k: set() for k in duration}
            for row in network["rows"]:
                if row["predecessor_id"]:
                    predecessors[row["activity_id"]].add(row["predecessor_id"])
            finish = {}
            for key in floats:  # schedule_cpm emits activities in topological order
                finish[key] = duration[key] + max((finish[k] for k in predecessors[key]), default=0)
            summary["work_minutes"] = max(finish.values())
    elif name == "schedule_optimize":
        data = ctx.json(result["scenario_id"])
        summary["search_status"] = data["status"]
        if data["solution"]:
            summary.update({k: data["solution"][k] for k in ("peak", "finish_slot", "cost_vnd", "finish")})
    trace = dict(tool=name, inputs_sha256=sha256(encode(args)).hexdigest(),
                 sources=[dict(id=k, kind=ctx.kind(k), sha256=ctx.revision(k)) for k in sorted(sources)])
    return dict(trace=trace, summary=summary, rows=rows, data=data)


def execute(req):
    check(type(req) is dict and set(req) == {"tool", "args", "assets"}, "INVALID_PACKET")
    name, assets = req["tool"], req["assets"]
    check(isinstance(name, str) and name in professional.SUPPLEMENTS, "UNKNOWN_SUPPLEMENT")
    check(type(assets) is dict and len(assets) <= 128, "INVALID_SUPPLEMENT_SOURCES")
    ctx = Scratch("plan_and_approve" if name in PREVIEW else "read_only")
    try:
        for key, obj in assets.items():
            valid_id(key)
            ctx.put("json", obj, key)
        result = runtime.run(ctx, name, req["args"])
        return read(ctx, name, req["args"], assets, result)
    finally:
        ctx.connection.close()


def sample(name, case):
    doc = execute(trial.packet(name, case))
    for key, value in case["expect"].items():
        check(doc["summary"][key] == value, f"SUPPLEMENT_MISMATCH {name} {key}")
    return doc


def public_cases():
    cards = []
    for name, case in cases().items():
        task = professional.get_task(name)
        doc = sample(name, case)
        path = trial.BOOKS / (name+".xlsx")
        check(not path.is_symlink(), "INVALID_SAMPLE_BOOK")
        cards.append(dict(name=name, role="", skill=task.skill, title=task.title, en=task.en,
                          roles=task.roles, first=task.first, ask=task.ask, extended=True,
                          packet=trial.packet(name, case), result=doc, highlights=list(case["expect"]),
                          output=reviews.public_result(doc),
                          csv=b64encode(draft_csv(doc["rows"])).decode("ascii"),
                          workbook=b64encode(path.read_bytes()).decode("ascii")))
    return cards


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    pick = cli.add_mutually_exclusive_group()
    pick.add_argument("--packet", type=Path)
    pick.add_argument("--build-books", action="store_true")
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    if args.packet:
        with args.packet.open("rb") as stream:
            raw = stream.read(MAX_FILE + 1)
        check(len(raw) <= MAX_FILE, "OVERSIZED_PACKET")
        doc = execute(json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_pairs))
        if args.output:
            args.output.mkdir(parents=True, exist_ok=False)
            files = {"result.json": encode(doc), "review.csv": draft_csv(doc["rows"]),
                     "review.xlsx": draft_workbook(doc)}
            for name, raw in files.items():
                if raw is not None:
                    with (args.output / name).open("xb") as stream:
                        stream.write(raw)
        print(json.dumps(doc["summary"], ensure_ascii=False))
        return
    check(args.output is None, "PACKET_REQUIRED_FOR_OUTPUT")
    results = {}
    for name, entry in cases().items():
        doc = sample(name, entry)
        if args.build_books:
            path = trial.BOOKS / f"{name}.xlsx"
            check(not path.is_symlink(), "INVALID_SAMPLE_BOOK")
            data = draft_workbook(doc)
            check(data is not None, "OPENPYXL_REQUIRED")
            if not path.exists() or path.read_bytes() != data:
                path.write_bytes(data)
        results[name] = doc["summary"]
    print(json.dumps(results, ensure_ascii=False))


if __name__ == "__main__":
    main()
