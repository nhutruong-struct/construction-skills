"""Replay independent Revit A and B readbacks. No Autodesk access or RVT files required."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

from examples.lots import bbs_audit, bbs_csv, bbs_delta, bbs_profile
from examples.trades.generate import case_hash
from servers.catalog import load
from servers.revit_bbs_review import NAME
from servers.runtime import run
from servers.storage import check

HERE = Path(__file__).resolve().parent
REPORTS = HERE / "samples"
MANIFEST = REPORTS / "bbs-manifest.json"
HOOKS = {"Standard - 90 deg.": 90, "Stirrup/Tie - 135 deg.": 135, None: 0}
ROLES = {"D01": "stirrup", "U01": "distribution", "M01": "main",
         "T01": "main", "T02": "main", "T03": "main", "T04": "main"}


def evidence():
    data = load(HERE / "bbs-observations.json")
    files = data["files"]
    check(data["active_unchanged"] and data["after"] ==
          dict(unchanged=True, others=0, rebars=0, columns=0), "BBS_ACTIVE_MODEL")
    check(set(files) == {"A", "B"} and files["A"]["sha256"] != files["B"]["sha256"], "BBS_FILE_PAIR")
    for revision, entry in files.items():
        read = entry["readback"]
        check(entry["matches_before_save"] and read["unchanged"] and read["opening"] == "BBS-" + revision
              and len(entry["sha256"]) == 64 and read["total"] == len(read["capture"]) == len(ROLES)
              and {bar["mark"] for bar in read["capture"]} == ROLES.keys(), "BBS_READBACK")
    return data


def _bar(t):
    check(t["material"] == "Rebar - ASTM A615M - Grade 420 - Billet Steel"
          and t["roundMethod"] == "Nearest" and t["roundUnit"].startswith("autodesk.unit.unit:millimeters-")
          and t["pos"] == t["q"], "BBS_UNSUPPORTED_FIXTURE")
    segments = [dict(kind=s["kind"], a=s["a"], b=s["b"], mid=s["mid"], length_mm=str(s["length"]))
                for s in t["segments"]]
    return dict(mark=t["mark"], element_id=str(t["id"]), host_id=str(t["host"]), host_mark=t["hostMark"],
                type_id=str(t["typeId"]), shape_id=str(t["shapeId"]), level=str(t["level"]), shape=t["shape"],
                grade="A615M-420", role=ROLES[t["mark"]], diameter_mm=str(t["diameter"]), quantity=t["q"],
                hook_ids=[str(i) if i > 0 else None for i in t["hooks"]],
                hook_angles_deg=[HOOKS[n] for n in t["hookNames"]], offsets_mm=t["offsets"],
                revit_total_mm=str(t["total_mm"]), rounding_mm=str(t["roundStep"]), segments=segments)


def cases():
    results, baseline = {}, []
    for rev, entry in sorted(evidence()["files"].items()):
        raw = sorted(entry["readback"]["capture"], key=lambda b: b["mark"])
        args = dict(document="CS11-BBS", revision=rev, baseline_revision="A" if baseline else None,
                    bars=[_bar(t) for t in raw], baseline=baseline, stock_mm=11700, kerf_mm=3,
                    # Fixture assumption only. Project limits must come from the designer.
                    laps=[dict(a="T01", b="T02", overlap_mm="400" if rev == "A" else "550",
                               max_center_distance_mm="51")])
        output = run(SimpleNamespace(mode="read_only"), NAME, args)
        check(all(str(t["curveSum"]) == row["length_mm"] for t, row in zip(raw, output["rows"], strict=True)),
              "BBS_POSITION_TOTAL")
        bbs_audit.verify(output)
        results[rev] = dict(tool=NAME, input=args, output=output)
        baseline = output["rows"]
    return results


def diagrams(case):
    return {row["mark"]: bbs_profile.project(row["segments"]) for row in case["input"]["bars"]}


def _stamp(case, raw):
    return dict(case=case_hash(case), sha256=sha256(raw).hexdigest())


def public_bbs():
    manifest, entries = load(MANIFEST), {}
    pair = cases()
    for rev, case in pair.items():
        path = REPORTS / f"bbs-{rev}.xlsx"
        check(not path.is_symlink() and 0 < path.stat().st_size < 1_000_000, "UNSAFE_BBS_REPORT")
        raw = path.read_bytes()
        check(manifest[path.name] == _stamp(case, raw), "STALE_BBS_REPORT")
        entries[rev] = dict(case=case, filename=path.name, drawings=diagrams(case),
                            data=b64encode(raw).decode("ascii"), csv=bbs_csv.build(case["output"]).decode("utf8"))
    return dict(evidence=evidence(), revisions=entries, delta=bbs_delta.compare(pair["A"]["output"], pair["B"]["output"]),
                handover=(HERE.parents[1] / "templates/bbs-handover.csv").read_text(encoding="utf-8-sig"))


def build_reports():
    from examples.lots.bbs_workbook import build
    manifest = {}
    for rev, case in cases().items():
        raw = build(case["output"], diagrams=diagrams(case))
        path = REPORTS / f"bbs-{rev}.xlsx"
        path.write_bytes(raw)
        manifest[path.name] = _stamp(case, raw)
    MANIFEST.write_bytes((json.dumps(manifest, indent=2) + "\n").encode())


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Rebuild both draft BBS workbooks")
    if parser.parse_args().build:
        build_reports()
    for rev, entry in public_bbs()["revisions"].items():
        out = entry["case"]["output"]
        print(NAME, rev, out["pieces"], "bars", out["total_mass_kg"], "kg", out["stock_count"], "stock", out["status"])
