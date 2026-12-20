"""Offline handover review. Only built-in sample data may enter the mock FM store."""
import argparse
from base64 import b64encode
from copy import deepcopy
import csv
from hashlib import sha256
import io
import json
from pathlib import Path

from servers import fm_exchange, handover_review, review_assets
from servers.storage import check

HERE = Path(__file__).resolve().parent
PROJECT = "demo-vn"
SCENARIOS = ("base", "keys", "missing", "drift", "expired")
PROFILES = ("cobie", "fm")


def _load(path):
    check(path.is_file() and not path.is_symlink(), "HANDOVER_LOCAL_FILE")
    with path.open("rb") as f:
        raw = f.read(2 * 1024**2 + 1)
    check(0 < len(raw) <= 2 * 1024**2, "HANDOVER_FILE_SIZE")
    return raw


def sample(key="base"):
    check(key in SCENARIOS, "HANDOVER_UNKNOWN_SCENARIO")
    model = review_assets.parse(_load(HERE / "model.json"))
    requirements = review_assets.parse(_load(HERE / "requirements.json"))
    check(sha256(_load(HERE / "equipment.ifc")).hexdigest() == model["source_sha256"],
          "HANDOVER_SOURCE_HASH")
    tables = model["tables"]
    fan, pump1, pump2 = tables["Component"]
    if key == "keys":
        pump2["fm_id"] = pump1["fm_id"]
        fan["space_name"] = "OTHER-ROOM"
        tables["System"][0]["component_names"] = ["F-99"]
    if key == "missing":
        pump1.update(serial="", verified=False, warranty_until=None)
        tables["Document"] = [row for row in tables["Document"]
                              if not (row["component_name"] == pump1["name"] and row["kind"] == "manual")]
    if key == "drift":
        model["revision"] = "R02"
        fan["unit"] = "L/s"
        pump2["capacity"] = "12"
    if key == "expired":
        pump1["warranty_until"] = "2026-05-01"
    return dict(model=model, requirements=requirements)


def evaluate(packet, project=PROJECT):
    check(type(packet) is dict and set(packet) == {"model", "requirements"}, "HANDOVER_PACKET")
    return {profile: handover_review.evaluate(**packet, profile=profile, project=project) for profile in PROFILES}


def cases():
    out = {}
    for key in SCENARIOS:
        packet = sample(key)
        result = evaluate(packet)
        for profile in PROFILES:
            item = result[profile]
            success = key in ("base", "expired")
            check(item["complete"] == success == (item["package"] is not None)
                  and bool(item["warnings"]) == (key == "expired"), "HANDOVER_SCENARIO_DRIFT")
        out[key] = dict(input=packet, output=result)
    return out


def _import_export(data):
    """A separate mock FM register with its own uniqueness constraints. No file or network."""
    import sqlite3
    from contextlib import closing

    fields = handover_review.FM_FIELDS
    source = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    check(next(source) == list(fields), "FM_STAGING_COLUMNS")
    with closing(sqlite3.connect(":memory:")) as con, con:
        columns = ", ".join(f'"{name}" TEXT NOT NULL' for name in fields)
        con.execute("CREATE TABLE assets (" + columns +
                    ", PRIMARY KEY(asset_id), UNIQUE(fm_id), UNIQUE(ifc_guid), UNIQUE(serial))")
        con.executemany("INSERT INTO assets VALUES (" + ",".join("?" for _ in fields) + ")", source)
        rows = con.execute("SELECT * FROM assets ORDER BY asset_id DESC").fetchall()
        check(con.execute("PRAGMA integrity_check").fetchone() == ("ok",), "FM_STAGING_INTEGRITY")
        out = io.StringIO(newline="")
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(rows)
        return out.getvalue().encode("utf-8")


def roundtrip():
    package = evaluate(sample())["fm"]["package"]
    data = fm_exchange.export(package)
    returned = _import_export(data)
    clean = fm_exchange.compare(package, returned)
    check(clean["matched"] and returned != data, "FM_IMPORT_READBACK")
    rows = list(csv.reader(io.StringIO(returned.decode("utf8"))))
    rows[1][rows[0].index("unit")] = "L/s"
    rows[-1] = deepcopy(rows[2])
    out = io.StringIO(newline="")
    csv.writer(out).writerows(rows)
    changed = fm_exchange.compare(package, out.getvalue().encode("utf8"))
    check({i["code"] for i in changed["issues"]} == {"FM_DUPLICATE", "FM_CHANGED", "FM_MISSING"},
          "FM_READBACK_NOT_DETECTED")
    return dict(simulated=True, store="sqlite-memory", clean=clean, changed=changed)


def public_handover():
    trials = cases()
    data = {"equipment.ifc": _load(HERE / "equipment.ifc"), "review.xlsx": _load(HERE / "review.xlsx"),
            "assets.csv": fm_exchange.export(trials["base"]["output"]["fm"]["package"])}
    return dict(cases=trials, files={name: b64encode(raw).decode("ascii") for name, raw in data.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--roundtrip", action="store_true", help="Test the three synthetic assets only")
    selection.add_argument("--input", type=Path, help="Local packet containing model and requirements")
    selection.add_argument("--case", choices=SCENARIOS)
    parser.add_argument("--project", default=PROJECT)
    parser.add_argument("--return-csv", type=Path, help="Compare a local FM export against the selected review")
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    if not args.input and args.project != PROJECT:
        parser.error("Built-in cases only use demo-vn")
    if args.roundtrip:
        if args.return_csv or args.full:
            parser.error("Roundtrip only accepts the built-in test")
        result = roundtrip()
    elif args.input or args.case or args.return_csv or args.full:
        packet = review_assets.parse(_load(args.input)) if args.input else sample(args.case or "base")
        result = evaluate(packet, args.project)
        if args.return_csv:
            check(result["fm"]["complete"], "HANDOVER_UNRESOLVED_ISSUES")
            result = fm_exchange.compare(result["fm"]["package"], _load(args.return_csv))
        elif not args.full:
            result = {profile: {k: v for k, v in item.items() if k != "package"} for profile, item in result.items()}
    else:
        result = {key: dict(assets=o["actual"], invalid=o["invalid"], warnings=len(o["warnings"]),
                           complete=o["complete"]) for key, case in cases().items() for o in [case["output"]["fm"]]}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
