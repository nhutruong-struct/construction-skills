"""Recompute the two temporary Revit configurations. This module never connects to Revit."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

from examples.trades.generate import case_hash
from servers.catalog import load
from servers.revit_concrete_review import KINDS, NAME
from servers.runtime import run
from servers.storage import check

HERE = Path(__file__).resolve().parent
REPORTS = HERE / "samples"
MANIFEST = REPORTS / "concrete-manifest.json"
# Independent review schedule and illustrative rates. All activities assumed unfinished.
PLAN = {"M": ("01.01", "BT.M", "2026-12-16"), "C": ("01.02", "BT.C", "2026-12-18"),
        "D": ("01.03", "BT.D", "2026-12-19"), "S": ("01.04", "BT.S", "2026-12-20")}


def evidence():
    data = load(HERE / "concrete-observations.json")
    trial, checkup = data["trial"], data["check"]
    check(not trial["error"] and not trial["steelError"] and trial["rolledBack"] and trial["idsGone"]
          and not trial["warnings"] and not trial["errors"] and not trial["modified"]
          and checkup["absent"] and checkup["unchanged"] and not checkup["modified"]
          and checkup["requested"] == len(set(trial["ids"])) == 16 and checkup["returned"] == 0
          and trial["before"] == trial["after"] == checkup["counts"] == [0] * 5, "RC_ROLLBACK")
    a, b = trial["states"]
    check([a["width"], b["width"]] == [3000, 3600] and a["counts"] == b["counts"] == [2, 1, 2, 1, 4]
          and len(trial["bars"]) == 4 and all(t["n"] == 1 for t in trial["bars"]), "RC_TRIAL_COUNTS")
    for state in (a, b):
        rows = state["rows"]
        check(len(rows) == 6 and {r["mark"] for r in rows} == {"M01", "M02", "C01", "C02", "D01", "S01"}
              and all(r["material"] == ["Concrete, Cast-in-Place gray"]
                      and r["level"] in {x["id"] for x in data["levels"]}
                      and r["id"] in trial["ids"] and r["type"] in trial["ids"] for r in rows)
              and all(t["id"] in trial["ids"] for t in trial["bars"]), "RC_TRIAL_SOURCE")
    check({r["mark"]: r for r in a["rows"] if r["mark"] != "S01"} ==
          {r["mark"]: r for r in b["rows"] if r["mark"] != "S01"}, "RC_UNEXPECTED_CHANGE")
    return data


def cases():
    trial = evidence()["trial"]
    previous = None
    result = {}
    for rev, state in zip(("A", "B"), trial["states"], strict=True):
        members, plan = [], []
        for r in state["rows"]:
            mark = r["mark"]
            members.append(dict(element_id=str(r["id"]), type_id=str(r["type"]), level=str(r["level"]),
                                mark=mark, kind=KINDS[str(r["category"])], category=str(r["category"]),
                                faces=r["faces"], volume_m3=str(r["volume"]), solid_m3=str(r["v"]),
                                concrete_m3=str(r["concrete_m3"])))
            wbs, boq, finish = PLAN[mark[0]]
            plan.append(dict(mark=mark, wbs=wbs, boq=boq, finish=finish,
                             concrete_rate=1500000, formwork_rate=250000))
        bars = [dict(element_id=str(t["id"]), host_id=str(t["host"]), diameter_mm=str(t["d"]),
                     length_mm=str(t["len"]), start_mm=t["a"], end_mm=t["b"]) for t in trial["bars"]]
        args = dict(document="CS10-RC", revision=rev, as_of="2026-12-18", members=members, plan=plan,
                    bars=bars, baseline_revision="A" if previous else None, baseline=previous or [])
        output = run(SimpleNamespace(mode="read_only"), NAME, args)
        result[rev] = dict(tool=NAME, input=args, output=output)
        previous = [{k: row[k] for k in ("mark", "concrete_m3", "formwork_m2")} for row in output["rows"]]
    return result


def _stamp(case, raw):
    return dict(case=case_hash(case), sha256=sha256(raw).hexdigest())


def public_concrete():
    manifest, entries = load(MANIFEST), {}
    for rev, case in cases().items():
        path = REPORTS / f"rc-{rev}.xlsx"
        check(not path.is_symlink() and 0 < path.stat().st_size < 1_000_000, "UNSAFE_RC_REPORT")
        raw = path.read_bytes()
        check(manifest[path.name] == _stamp(case, raw), "STALE_RC_REPORT")
        entries[rev] = dict(case=case, filename=path.name, data=b64encode(raw).decode("ascii"))
    return dict(evidence=evidence(), revisions=entries)


def build_reports():
    from examples.lots.concrete_workbook import build
    manifest = {}
    for rev, case in cases().items():
        raw = build(case["output"])
        path = REPORTS / f"rc-{rev}.xlsx"
        path.write_bytes(raw)
        manifest[path.name] = _stamp(case, raw)
    MANIFEST.write_bytes((json.dumps(manifest, indent=2) + "\n").encode())


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Rebuild both example spreadsheets")
    if parser.parse_args().build:
        build_reports()
    for rev, entry in public_concrete()["revisions"].items():
        out = entry["case"]["output"]
        print(NAME, rev, out["concrete_m3"], "m3", out["formwork_m2"], "m2",
              out["total_mass_kg"], "kg", out["total_vnd"], "VND", out["status"])
