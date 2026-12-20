"""Read-only intake of two BBS inputs and a worked QS handover for the public trial."""
import argparse
import csv
from decimal import Decimal
from io import StringIO
import json
from pathlib import Path
from types import SimpleNamespace

from examples.lots import bbs_audit, bbs_crosscheck, bbs_csv, bbs_delta, bbs_trial
from servers.bbs_pair import review_pair
from servers.catalog import load
from servers.revit_bbs_review import NAME
from servers.runtime import run
from servers.storage import check

SAMPLE = bbs_trial.REPORTS / "bbs-review.csv"


def _signature(rows):
    # Match complete rows as a multiset. An ID or a coincident sum is insufficient.
    return sorted(json.dumps(row, sort_keys=True, allow_nan=False) for row in rows)


def compare(before, after):
    """Accept two revit_bbs_review input objects with explicit source and scope."""
    report = review_pair(before, after)
    report.update(status="review_required", write_allowed=False)
    if not report["comparable"]:
        return report
    outputs = []
    for item in (before, after):
        args = {k: v for k, v in item.items() if k not in ("source", "scope")}
        baseline = outputs[0]["rows"] if outputs else []
        revision = before["revision"] if baseline else None
        if args.get("baseline_revision") is not None or args.get("baseline", []) != []:
            check(args.get("baseline_revision") == revision and isinstance(args.get("baseline"), list)
                  and _signature(args["baseline"]) == _signature(baseline),
                  "BBS_STALE_BASELINE")
        args.update(baseline=baseline, baseline_revision=revision)
        out = run(SimpleNamespace(mode="read_only"), NAME, args)
        bbs_audit.verify(out)
        outputs.append(out)
    old, new = outputs
    report["delta"] = bbs_delta.compare(old, new)
    changes = {r["mark"]: r for r in new["changes"]}
    for row in report["rows"]:
        row.update(changes[row["mark"]])
    for key in ("delta_pieces", "delta_mm", "delta_kg"):
        check(sum(Decimal(r[key]) for r in report["rows"]) == Decimal(report["delta"][key]),
              "BBS_UNBALANCED_CHANGES")
    return report


def _register(report, template):
    """The reviewer and deadline are exercise data. No engineer response is implied."""
    stream = StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    fields, = csv.reader(StringIO(template))
    check(len(fields) == 26, "BBS_HANDOVER_COLUMNS")
    writer.writerow(fields)
    a, b = (report["checks"][rev]["rows"] for rev in ("A", "B"))
    for i, (mark, field, label, unit, question) in enumerate((
        ("D01", "quantity", "Số đai", "thanh", "Chi tiết mới có đủ các vị trí đai đã trích không?"),
        ("T01", "unit_mm", "Khai triển một thanh", "mm", "Chi tiết nối T01/T02 có khớp bản sửa không?"),
    ), 1):
        link = next(r for r in report["rows"] if r["mark"] == mark)
        old, new = link["before"][0], link["after"][0]
        left, right = (next(r[field] for r in rows if r["mark"] == mark) for rows in (a, b))
        delta = Decimal(right) - Decimal(left)
        check(delta == Decimal(link["delta_pieces" if unit == "thanh" else "delta_mm"]), "BBS_EXERCISE")
        values = [f"TH-{i:02}", old["source"], old["revision"], new["source"], new["revision"],
                  new["level"], new["host_mark"], old["host_id"], new["host_id"], mark, mark,
                  old["element_id"], new["element_id"], link["change"],
                  f"CS11-BBS · BBS · {mark} · {field}", label, unit, left, right, delta, question,
                  "Kỹ sư kết cấu (giả định)", "2026-12-22", "Chờ kỹ sư kiểm", "Chưa có phản hồi",
                  f"Đã đối chiếu bản trích A/B theo Mark. Chênh {link['delta_kg']} kg. Chưa kiểm bản vẽ."]
        writer.writerow([bbs_csv._cell("text", str(v)) for v in values])
    return stream.getvalue().encode("utf-8-sig")


def exercise(public, *, build=False):
    inputs, checks = [], {}
    for rev in ("A", "B"):
        case = public["revisions"][rev]["case"]
        read = public["evidence"]["files"][rev]["readback"]
        checks[rev] = bbs_crosscheck.verify(read["capture"], case)
        # Keep row numbers in the original readback order, even when IDs were reassigned.
        bars = {bar["mark"]: bar for bar in case["input"]["bars"]}
        inputs.append(dict(case["input"], bars=[bars[t["mark"]] for t in read["capture"]],
                           source=f"bbs-observations.json · files.{rev}.readback.capture",
                           scope="CS11-BBS · 339 · C01 · toàn bộ thép"))
    report = compare(*inputs)
    check(report["comparable"] and report["delta"] == public["delta"], "BBS_INTAKE")
    report["checks"] = checks
    data = _register(report, public["handover"])
    if build:
        SAMPLE.write_bytes(data)
    check(SAMPLE.read_bytes() == data, "STALE_BBS_HANDOVER")
    return dict(report=report, csv=data.decode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--pair", nargs=2, type=Path, metavar=("BEFORE", "AFTER"))
    options.add_argument("--build", action="store_true", help="Refresh only the public practice register")
    args = parser.parse_args()
    try:
        if args.pair:
            report = compare(*(load(path) for path in args.pair))
        else:
            report = exercise(bbs_trial.public_bbs(), build=args.build)["report"]
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if report["comparable"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
