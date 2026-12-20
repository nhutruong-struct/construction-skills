"""Five offline regression cases for the 0.6.1 release. No bridge or filesystem writes."""
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace

from servers.runtime import run

BASE = Path(__file__).resolve().parent


def fixture(name):
    return json.loads((BASE / (name + ".json")).read_bytes())


def cases():
    clipped = fixture("revit-1740")
    clipped["details"]["boundingBox"]["max"]["x"] = 100
    yield "wall", "revit_check_wall", clipped

    yield "raw", "cad_check_rectangle", fixture("cad-2024-raw")

    boundary = fixture("cad-2024")
    boundary.update(source="DEMO-BOUNDARY", revision="CASE-01")
    for line in boundary["entities"]:
        for point in (line["start"], line["end"]):
            point["x"] = {-900: 3392.37, 3900: 8192.87}[point["x"]]
        if line["length"] == 4800:
            line["length"] = 4800.5
    yield "boundary", "cad_check_rectangle", boundary

    clash = fixture("navis-simulated")
    label = clash["labels"][0]
    label["result_id"] = label["result_id"].upper()
    yield "guid", "navis_check_saved_clashes", clash

    yield "route", "work_route", dict(statement="Kiểm tra tham số tường từ bản trích Revit",
                                      role_id="vn-bim-modeler", client_tools=[])


def accepted(key, output):
    if key == "wall":
        return (output["wall_ok"] is False and output["qs_ready"] is False
                and output["qs_wall"] is None and bool(output["issues"]))
    if key == "raw":
        return output["closed"] and output["line_count"] == 4 and output["area_mm2"] == 14_400_000
    if key == "boundary":
        return output["closed"] and output["width_mm"] == 4800.5 and output["height_mm"] == 3000
    if key == "guid":
        summary = output["summary"]
        return (summary["duplicates"] == 1 and summary["close_candidate"] == 0
                and [summary["create"], summary["update"]] == [1, 1])
    if key == "route":
        return (output["status"] == "ready" and output["provider"] == "Hub"
                and output["tools"] == ["revit_review_parameters", "read_report"]
                and not output["client_tools"])
    raise ValueError("UNRECOGNISED_CHECK")


def report():
    ctx = SimpleNamespace(mode="read_only")
    records = {}
    for key, tool, args in cases():
        try:
            output = run(ctx, tool, deepcopy(args))
        except ValueError as error:
            records[key] = dict(tool=tool, input=args, passed=False, error=str(error))
        else:
            records[key] = dict(tool=tool, input=args, passed=accepted(key, output), output=output)
    return records


if __name__ == "__main__":
    checks = report()
    for key, item in checks.items():
        print(key, item["tool"], "PASS" if item["passed"] else item.get("error", "FAIL"))
    if not all(item["passed"] for item in checks.values()):
        raise SystemExit(1)
