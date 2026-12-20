"""Run the ten table workers on synthetic files in a temporary local project."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from servers.storage import Project
from servers.tables import run


def example(project):
    here = Path(__file__).resolve().parent
    templates = here.parents[1] / "templates"
    for key in ("schedule", "boq", "rates"):
        project.put("csv", (templates / f"{key}.csv").read_bytes(), key)
    for key in ("columns", "calendar", "measurement", "scope", "norms", "policy",
                "cost-columns", "checklist", "bep"):
        project.put("json", (here / f"{key}.json").read_bytes(), key)
    for key in ("mapping", "sheets", "delivery", "matrix"):
        project.put("csv", (here / f"{key}.csv").read_bytes(), key)

    def call(name, **args):
        result = run(name, args, project)
        print(name, json.dumps({k: v for k, v in result.items() if not k.endswith("_id")}))
        for row in project.rows(result["report_id"]):
            if row["outcome"] not in ("pass", "info") or row["rule"] == "critical":
                print(" ", row["subject"], row["rule"], row["detail"])
        return result

    schedule = call("schedule_import", source_id="schedule", format="csv", mapping_id="columns")
    call("schedule_cpm", schedule_id=schedule["schedule_id"], calendar_id="calendar", data_date="2026-07-27")
    takeoff = call("qto_extract", snapshot_id="boq", measurement_id="measurement", scope_id="scope")
    boq = call("qto_map_boq", takeoff_id=takeoff["takeoff_id"], mapping_id="mapping")
    estimate = call("cost_estimate", boq_id=boq["boq_id"], rates_id="rates", norms_id="norms",
                    policy_id="policy", currency="VND", as_of="2026-07-28")
    call("cost_sensitivity", estimate_id=estimate["estimate_id"], material_id="R01", delta_pct=10)
    report = call("cost_report", estimate_id=estimate["estimate_id"], format="csv", template_id="cost-columns")
    print(project.read(report["artifact_id"]).decode("utf-8-sig").strip())
    call("docs_build_register", manifest_id="sheets", template_id="columns")
    call("docs_preflight", manifest_id="sheets", checklist_id="checklist")
    call("cde_check_delivery", manifest_id="delivery", bep_id="bep", matrix_id="matrix")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        example(Project(tmp))
