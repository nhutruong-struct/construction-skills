"""Public practice lots only. No Autodesk, project store or user-selected files."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

from examples.field.replay import replay
from examples.trades.generate import case_hash
from servers.catalog import ROOT, load
from servers.runtime import run


HERE = Path(__file__).resolve().parent
SAMPLES = HERE / "samples"
EXAMPLE = ROOT / "skills/wall-lot-review/examples/case.json"
TOOL = "wall_lot_review"
SCENARIOS = ("missing", "priced", "review")


def inputs(scenario):
    """Independent alternatives, not a correction of real evidence or baseline dates."""
    if scenario not in SCENARIOS:
        raise ValueError("UNKNOWN_LOT_SCENARIO")
    full = scenario == "review"
    partial = scenario == "missing"
    qs = replay()["walls-qs"]["input"]
    qs.update(source="DEMO-WALL", revision="M01")
    ids = [wall["wall_id"] for wall in qs["walls"]]
    qs["walls"][0]["boq"] = dict(item_code="VACH.1385", unit="m2")
    qs["walls"][1]["boq"] = dict(item_code="TUONG.200", unit="m3")
    prices = dict(source="DEMO-GIA", revision="G01" if partial else "G02", currency="VND",
                  items=[dict(item_code="VACH.1385", unit="m2", unit_price_vnd="250000")])
    if not partial:
        prices["items"].append(dict(item_code="TUONG.200", unit="m3", unit_price_vnd="1500000"))
    scope = "L1-W01"
    qa = load(ROOT / "skills/qa-inspection-dossier/examples/case.json")["input"]
    qa.update(scope=scope, source="DEMO-ITP", revision="Q02" if full else "Q01")
    qa["request"].update(scope=scope, source=qa["source"], revision=qa["revision"])
    for row in qa["attachments"] + qa["ncrs"]:
        row["scope"] = scope
    if full:
        qa["attachments"].append(dict(id="XN-04", revision="B", scope=scope))
        qa["holds"][0].update(status="released", evidence="XN-04")
        qa["ncrs"][0].update(status="closed", evidence="XN-04")
    plan = load(ROOT / "skills/planning-lookahead/examples/case.json")["input"]
    plan.update(source="DEMO-TD", revision="P02" if full else "P01", activities=plan["activities"][:2])
    first, second = plan["activities"]
    first["activity_id"] = "VACH-01"
    second["activity_id"] = "XAY-02"
    second["predecessors"][0]["activity_id"] = first["activity_id"]
    if full:
        second.update(status="completed", remaining_days=0, actual_finish=plan["data_date"])
    links = [dict(wall_id=wall, activity_id=activity["activity_id"], wbs_id=activity["wbs_id"])
             for wall, activity in zip(ids, plan["activities"], strict=True)]
    if partial:
        links.pop()
    parts = dict(qs=qs, planning=plan, qa=qa, prices=prices)
    records = [dict(discipline=name, source=data["source"], revision=data["revision"],
                    scope=scope, data_date=plan["data_date"]) for name, data in parts.items()]
    return dict(source="DEMO-LOT", revision="R0" + str(SCENARIOS.index(scenario) + 1),
                scope=scope, data_date=plan["data_date"], records=records, links=links, **parts)


def case_for(scenario):
    args = inputs(scenario)
    output = run(SimpleNamespace(mode="read_only"), TOOL, args)
    return dict(tool=TOOL, input=args, output=output)


def public_lots():
    manifest = load(SAMPLES / "manifest.json")
    results = {}
    for key in SCENARIOS:
        case = case_for(key)
        if key == "priced" and case != load(EXAMPLE):
            raise ValueError("STALE_LOT_EXAMPLE")
        path = SAMPLES / f"lot-{key}.xlsx"
        if path.is_symlink() or not 0 < path.stat().st_size < 1_000_000:
            raise ValueError("UNSAFE_SAMPLE")
        raw = path.read_bytes()
        if manifest[path.name] != dict(case=case_hash(case), sha256=sha256(raw).hexdigest()):
            raise ValueError("STALE_LOT_WORKBOOK")
        results[key] = dict(case=case, filename=path.name, data=b64encode(raw).decode("ascii"))
    return results


def main():
    from examples.lots.workbook import build
    SAMPLES.mkdir(exist_ok=True)
    manifest = {}
    for key in SCENARIOS:
        case = case_for(key)
        if key == "priced" and case != load(EXAMPLE):
            raise ValueError("STALE_LOT_EXAMPLE")
        raw = build(case["output"])
        name = f"lot-{key}.xlsx"
        manifest[name] = dict(case=case_hash(case), sha256=sha256(raw).hexdigest())
        (SAMPLES / name).write_bytes(raw)
        print(name, len(raw))
    (SAMPLES / "manifest.json").write_bytes((json.dumps(manifest, indent=2) + "\n").encode())


if __name__ == "__main__":
    main()
