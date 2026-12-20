"""Replay only the checked-in snapshots. Never discover or connect to live applications."""
from base64 import b64encode
import json
from pathlib import Path
from types import SimpleNamespace

from servers.runtime import run

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "examples/field"
INPUTS = {
    "cad-2024": "cad_check_rectangle", "cad-2025": "cad_check_rectangle",
    "cad-2024-raw": "cad_check_rectangle", "cad-2025-raw": "cad_check_rectangle",
    "revit-1738": "revit_check_wall", "revit-1740": "revit_check_wall",
    "navis-simulated": "navis_check_saved_clashes",
}


def replay():
    """Use the same validation and dispatch as a read-only Hub session."""
    context = SimpleNamespace(mode="read_only")
    records = {}
    for key, tool in INPUTS.items():
        payload = json.loads((HERE / (key + ".json")).read_bytes())
        result = run(context, tool, payload)
        records[key] = dict(tool=tool, input=payload, output=result,
                            evidence="synthetic" if key == "navis-simulated" else "host_snapshot")
    walls = [records["revit-" + code]["output"]["qs_wall"] for code in ("1738", "1740")]
    if not all(walls):
        raise ValueError("INCOMPLETE_WALL_CHECK")
    # These two temporary test walls never had openings or assigned BOQ codes.
    params = dict(source="CS06-RVT-2024", revision="TEST-01", walls=walls,
                  deduction=dict(mode="above", threshold_m2="0.25"), previous_boq=None)
    records["walls-qs"] = dict(tool="qs_wall_boq", input=params,
                                output=run(context, "qs_wall_boq", params), evidence="derived")
    return records


def public_field():
    def encoded(path):
        if path.is_symlink() or not 0 < path.stat().st_size <= 1_000_000:
            raise ValueError("UNSAFE_TEST_ARTIFACT")
        return b64encode(path.read_bytes()).decode("ascii")
    return dict(records=replay(),
                captures={str(year): encoded(ROOT / f"templates/field-{year}.png") for year in (2024, 2025)},
                bcf=encoded(HERE / "navis-simulated.bcfzip"))


if __name__ == "__main__":
    for key, case in replay().items():
        print(key, case["tool"], case["evidence"], "OK")
