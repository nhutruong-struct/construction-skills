"""Recompute three example payment rules against one archived Revit geometry readback."""
from base64 import b64encode
from hashlib import sha256
from types import SimpleNamespace

from examples.lots.read_openings import extract
from examples.lots.revit_trial import HERE, from_readback
from examples.trades.generate import case_hash
from servers.catalog import load
from servers.revit_opening_lot_review import NAME
from servers.runtime import run
from servers.storage import check


MODES = ("above", "at_least", "all")
REPORTS = HERE / "samples"
MANIFEST = REPORTS / "opening-manifest.json"


def evidence():
    proof = load(HERE / "opening-observations.json")
    trial, post, op = proof["wall"], proof["after"], proof["operation"]
    ids = [w["elementId"] for w in trial["captured"]] + [i["insert_id"] for i in trial["inserts"]]
    check(proof["verified_target"] and len(ids) == len(set(ids)) == 6
          and [trial[k] for k in ("before", "during", "after")] == [0, 2, 0]
          and [trial[k] for k in ("doorBefore", "doorDuring", "doorAfter")] == [0, 1, 0]
          and [trial[k] for k in ("cutBefore", "cutDuring", "cutAfter")] == [0, 3, 0]
          and trial["rolledBack"] and trial["idsGone"] and not trial["modified"]
          and not trial["warnings"] and not trial["errors"]
          and trial["activeBefore"] == trial["activeAfter"] == post["symbolActive"]
          and op["execution"] == "completed" and not op["active_document_changed"]
          and op["model_fingerprint_unchanged"]
          and post["wallCount"] == post["openingCount"] == post["doorCount"] == 0
          and post["unchanged"] and post["absent"] and post["widths_unchanged"]
          and post["requested"] == 6 and post["returned"] == 0
          and sorted(post["absent_ids"]) == sorted(ids), "RECHECK_OPENING_ROLLBACK")
    return proof


def arguments(mode="above"):
    check(mode in MODES, "UNSUPPORTED_DEMO_RULE")
    proof = evidence()
    args = from_readback(proof, "09")
    args["inserts"] = extract(proof)
    kinds = {i["insert_id"]: i["kind"] for i in proof["wall"]["inserts"]}
    args["hosts"] = [
        dict(wall_id=str(w["elementId"]),
             door_ids=[str(k) for k in w["insertIds"] if kinds[k] == "door"],
             opening_ids=[str(k) for k in w["insertIds"] if kinds[k] == "opening"])
        for w in proof["wall"]["captured"]
    ]
    qs = args["lot"]["qs"]
    qs["deduction"] = dict(mode=mode, threshold_m2=None if mode == "all" else "0.25")
    # The nominal test plan is independent of the observed cut loops.
    # Only the assigned IDs come from Revit. No opening dimensions are inferred from a leaf.
    walls = qs["walls"]
    cut_plan = ((0, "door", 1168, 0, 864, 2134), (0, "opening", 3600, 1200, 500, 500),
                (1, "opening", 600, 900, 1200, 1000), (1, "opening", 2900, 1400, 400, 400))
    for row, (index, kind, x, y, width, height) in zip(args["inserts"], cut_plan, strict=True):
        check(row["kind"] == kind, "TRIAL_INSERT_KIND")
        walls[index]["openings"].append(
            dict(opening_id=row["insert_id"], width_mm=width, height_mm=height, position=dict(x_mm=x, y_mm=y)))
    return args


def trial_case(mode="above"):
    args = arguments(mode)
    return dict(tool=NAME, input=args, output=run(SimpleNamespace(mode="read_only"), NAME, args))


def _name(mode):
    return "lot-openings-" + mode + ".xlsx"


def public_trials():
    manifest = load(MANIFEST)
    entries = {}
    for mode in MODES:
        case = trial_case(mode)
        path = REPORTS / _name(mode)
        check(not path.is_symlink() and 0 < path.stat().st_size < 1_000_000, "UNSAFE_OPENING_REPORT")
        raw = path.read_bytes()
        check(manifest[path.name] == dict(case=case_hash(case), sha256=sha256(raw).hexdigest()),
              "STALE_OPENING_REPORT")
        entries[mode] = dict(case=case, filename=path.name, data=b64encode(raw).decode("ascii"))
    return dict(evidence=evidence(), rules=entries)


if __name__ == "__main__":
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Rebuild the three example spreadsheets")
    if parser.parse_args().build:
        from examples.lots.opening_workbook import build
        manifest = {}
        for mode in MODES:
            case = trial_case(mode)
            raw = build(case["output"])
            name = _name(mode)
            manifest[name] = dict(case=case_hash(case), sha256=sha256(raw).hexdigest())
            (REPORTS / name).write_bytes(raw)
        MANIFEST.write_bytes((json.dumps(manifest, indent=2) + "\n").encode())
    for key, item in public_trials()["rules"].items():
        output = item["case"]["output"]
        print(NAME, key, output["cost"]["total_vnd"], "VND", output["status"])
