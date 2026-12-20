"""Replay the checked-in readback. This module never calls a desktop application."""
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

from examples.lots.generate import inputs
from examples.trades.generate import case_hash
from servers.catalog import load
from servers.revit_wall_lot_review import NAME
from servers.runtime import run
from servers.storage import check

HERE = Path(__file__).resolve().parent
REPORT = HERE / "samples/lot-revit.xlsx"
# Dimensions and expected assignments from the test plan, not from Revit quantities.
PLAN = ((1738, 5200, 3000, 138.5, "VACH.1385", "m2", "01.01", "VACH-01"),
        (1740, 4200, 3200, 200, "TUONG.200", "m3", "01.02", "XAY-02"))


def evidence():
    proof = load(HERE / "revit-observations.json")
    trial, post, op = proof["wall"], proof["after"], proof["operation"]
    ids = [r["elementId"] for r in trial["captured"]]
    check(proof["verified_target"] and len(set(ids)) == 2 and len(ids) == 2
          and [trial[k] for k in ("before", "during", "after")] == [0, 2, 0]
          and trial["rolledBack"] and trial["idsGone"] and not trial["modified"]
          and not trial["warnings"] and not trial["errors"]
          and op["execution"] == "completed" and not op["active_document_changed"]
          and op["model_fingerprint_unchanged"]
          and post["wallCount"] == 0 and post["unchanged"] and post["absent"]
          and post["requested"] == 2 and post["returned"] == 0 and post["widths_unchanged"]
          and sorted(post["absent_ids"]) == sorted(ids), "RECHECK_ROLLBACK_EVIDENCE")
    return proof


def arguments():
    return from_readback(evidence(), "08")


def from_readback(proof, trial_id):
    """Use the same planned hosts, dates and rates for both controlled trials."""
    walls = {r["typeId"]: r for r in proof["wall"]["captured"]}
    types = {r["typeId"]: r for r in proof["types"]}
    check(len(proof["types"]) == len(types) == len(walls) == 2, "UNEXPECTED_TEST_WALLS")
    # Only the price book, QA dossier, schedule and BOQ conventions are fixtures.
    lot = inputs("priced")
    lot.update(source="DEMO-REVIT-LOT", revision="R" + trial_id, links=[])
    qs = lot["qs"]
    qs.update(source=f"CS{trial_id}-RVT-2024", revision="TEST-01", walls=[])
    for record in lot["records"]:
        if record["discipline"] == "qs":
            record.update(source=qs["source"], revision=qs["revision"])
    snapshots, measurements, bindings = [], [], []
    for t, length, height, width, code, unit, wbs, activity in PLAN:
        obs = walls[t]
        key = str(obs["elementId"])
        expected = dict(element_id=obs["elementId"], type_id=t, level_id=proof["level_id"],
                        length_mm=length, height_mm=height, thickness_mm=width)
        details = {k: obs[k] for k in ("elementId", "category", "typeId", "levelId", "location", "boundingBox")}
        snap = dict(source=qs["source"], revision=qs["revision"], expected=expected,
                    details=details, thickness=types[t])
        measured = run(SimpleNamespace(mode="read_only"), "revit_check_wall", snap)
        check(measured["qs_ready"], "UNVERIFIED_TRIAL_GEOMETRY")
        qs["walls"].append(dict(measured["qs_wall"], boq=dict(item_code=code, unit=unit)))
        lot["links"].append(dict(wall_id=key, wbs_id=wbs, activity_id=activity))
        snapshots.append(snap)
        measurements.append(dict(wall_id=key, area_m2=str(obs["area_m2"]),
                                 volume_m3=str(obs["volume_m3"]), opening_count=obs["openings"]))
        bindings.append(dict(wall_id=key, schedule_code=obs["mark"], boq_code=obs["comments"]))
    return dict(lot=lot, snapshots=snapshots, measurements=measurements, bindings=bindings)


def trial_case():
    args = arguments()
    return dict(tool=NAME, input=args, output=run(SimpleNamespace(mode="read_only"), NAME, args))


def public_trial():
    case = trial_case()
    check(not REPORT.is_symlink() and 0 < REPORT.stat().st_size < 1_000_000, "UNSAFE_TRIAL_REPORT")
    data = REPORT.read_bytes()
    check(load(REPORT.with_suffix(".json")) == dict(case=case_hash(case), sha256=sha256(data).hexdigest()),
          "STALE_TRIAL_WORKBOOK")
    return dict(case=case, evidence=evidence(), filename=REPORT.name, data=b64encode(data).decode("ascii"))


if __name__ == "__main__":
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Rebuild the public trial workbook")
    options = parser.parse_args()
    if options.build:
        from examples.lots.workbook import build
        case = trial_case()
        raw = build(case["output"])
        REPORT.write_bytes(raw)
        digest = dict(case=case_hash(case), sha256=sha256(raw).hexdigest())
        REPORT.with_suffix(".json").write_bytes((json.dumps(digest, indent=2) + "\n").encode())
    out = public_trial()["case"]["output"]
    print(NAME, out["revit"]["checked_ids"], out["cost"]["total_vnd"], "VND", out["status"])
