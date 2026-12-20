"""Create a new, synthetic project for the PowerShell examples in docs/*plan.md."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from examples.workbench import extended, trial
from servers import runtime
from servers.storage import Project, check, encode, valid_id


PROJECT = "demo-roles"
NAMES = {
    "design_door_reconcile": "more-r24",
    "geo_water_level_review": "more-r23",
    "material_invoice_reconcile": "more-r16",
    "contract_event_trace": "more-r15",
    "hse_roster_reconcile": "more-r04",
    "qa_test_trace": "more-r03",
    "shopdrawing_print_check": "more-r36",
    "mep_airflow_reconcile": "more-r28",
    "project_controls_reconcile_periods": "more-r18",
    "permit_dossier_review": "vn-permit-specialist",
    "fm_workorder_review": "vn-facility-manager",
    "mep_connection_reconcile": "vn-mep-engineer",
    "revit_change_reconcile": "vn-bim-modeler",
    "bim_federation_preflight": "vn-bim-coordinator",
    "cde_check_delivery": "vn-bim-manager",
    "survey_point_compare": "vn-survey-engineer",
    "geo_sample_trace": "vn-geotechnical-engineer",
    "design_room_reconcile": "vn-architect",
    "design_finish_reconcile": "vn-interior-designer",
    "landscape_interface_review": "vn-landscape-architect",
    "site_shift_review": "vn-site-manager",
    "rfi_revision_review": "vn-project-coordinator",
    "project_forecast_review": "vn-project-manager",
    "tender_addendum_review": "vn-tender-engineer",
    "procurement_delivery_review": "vn-procurement",
    "qs_period_review": "vn-quantity-surveyor",
    "contract_period_review": "vn-contract-claims",
    "site_advance_review": "vn-site-accountant",
    "bim_rule_pack_review": "vn-bim-specialist",
    "bim_requirements_trace": "vn-bim-consultant",
    "shopdrawing_package_review": "vn-shopdrawing-engineer",
    "csi_tables_import": "csi-import",
    "csi_model_audit": "csi-audit",
    "csi_results_compare": "csi-compare",
    "structural_revision_reconcile": "vn-structural-engineer",
    "standard_lookup": "std-search",
    "standard_clause_trace": "std-trace",
    "project_schedule_import": "pc-import",
    "progress_quantity_track": "pc-progress",
    "labor_capacity_review": "pc-labor",
    "schedule_update_review": "pc-forecast",
    "project_controls_report": "pc-report",
    "site_output_reconcile": "vn-site-engineer",
    "site_transfer_reconcile": "vn-foreman-tools",
    "site_evidence_review": "vn-site-qa-qc",
    "equipment_shift_review": "vn-equipment-operator",
    "weld_history_review": "vn-welder",
    "stock_movement_review": "vn-site-storekeeper",
}


def entries():
    for name, case in trial.cases().items():
        yield NAMES[name], name, case
    for role, name, case in trial.variants():
        yield role + ("-transfer" if role == "vn-site-storekeeper" else ""), name, case
    for name, case in extended.cases().items():
        yield extended.REQUESTS[name], name, case


def web_commands():
    """Render examples only for bundled requests. No user or project data is interpolated."""
    commands = {}
    for alias, name, _ in entries():
        valid_id(alias)
        valid_id(name)
        mode = "plan_and_approve" if name in extended.PREVIEW else "read_only"
        steps = [
            r"$py = '.\.venv\Scripts\python.exe'",
            f"$hub = @('--root','.qa/roles-demo','--project','{PROJECT}','--mode','{mode}')",
            f"$r = & $py -B -X utf8 -m servers.local @hub call {name} "
            f"'@.qa/roles-demo/requests/{alias}.json' | ConvertFrom-Json",
            "if ($LASTEXITCODE -ne 0 -or !$r.report_id) { throw 'NO_REPORT' }",
            "$r",
            "$q = @{report_id=$r.report_id; cursor=$null; limit=25} | ConvertTo-Json -Compress",
            "& $py -B -X utf8 -m servers.local @hub call read_report $q",
        ]
        if name in extended.PREVIEW:
            steps.append("& $py -B -X utf8 -m servers.local @hub show-preview $r.proposal_id")
        commands[alias] = dict(name=name, mode=mode, primary=alias == NAMES.get(name, extended.REQUESTS.get(name)),
                               command="\n".join(steps))
    return commands


def prepare(folder):
    """Never import into an existing project or silently replace a previous exercise."""
    folder = Path(folder)
    demos = list(entries())
    names, sources = set(), {}
    for alias, name, case in demos:
        valid_id(alias)
        check(alias not in names, "DUPLICATE_REQUEST_NAME")
        names.add(alias)
        for key, obj in case["assets"].items():
            valid_id(key)
            raw = encode(obj)
            check(sources.setdefault(key, raw) == raw, "MISMATCHED_EXAMPLE_SOURCE " + key)
    folder.mkdir(parents=True, exist_ok=False)
    ctx = Project(folder, PROJECT)
    for sub in ("requests", "assets"):
        (folder / sub).mkdir()
    manifest = dict(project=PROJECT, synthetic=True, commands={}, assets={})
    for alias, name, case in demos:
        validate_as = Project(folder, PROJECT, mode="plan_and_approve") if name in extended.PREVIEW else ctx
        runtime.validate(validate_as, name, case["args"])
        data = json.dumps(case["args"], ensure_ascii=False, indent=2) + "\n"
        (folder / "requests" / f"{alias}.json").write_bytes(data.encode())
        manifest["commands"][alias] = dict(tool=name, assets=list(case["assets"]))
    for key, raw in sources.items():
        ctx.put("json", raw, key)
        (folder / "assets" / f"{key}.json").write_bytes(raw)
        manifest["assets"][key] = sha256(raw).hexdigest()
    schedule_inputs(ctx, folder, manifest)
    index_inputs(ctx, folder, manifest)
    (folder / "manifest.json").write_bytes(encode(manifest))
    return manifest


def index_inputs(ctx, folder, manifest):
    """The small bundled IFC is a separate exercise, never an unverified discipline model."""
    from servers.catalog import ROOT, Schema, read_tools

    model = "demo-coordinator-walls"
    raw = (ROOT / "examples/openbim/walls.ifc").read_bytes()
    ctx.put("ifc", raw, model)
    (folder / "assets" / f"{model}.ifc").write_bytes(raw)
    manifest["assets"][model] = sha256(raw).hexdigest()
    alias = "vn-bim-coordinator-index"
    args = dict(model_id=model)
    Schema(read_tools()["ifc_index"]["inputSchema"]).validate(args)
    (folder / "requests" / f"{alias}.json").write_bytes(encode(args))
    manifest["commands"][alias] = dict(tool="ifc_index", assets=[model])


def schedule_inputs(ctx, folder, manifest):
    from servers.tables import ACTIVITY
    from servers.catalog import ROOT
    import csv
    from io import StringIO

    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=ACTIVITY)
    writer.writeheader()
    writer.writerows(ctx.json("net-w30")["rows"])
    for key, kind, raw in (("cpm-input", "csv", stream.getvalue().encode("utf-8-sig")),
                           ("cpm-map", "json", encode({"columns": {}}))):
        ctx.put(kind, raw, key)
        (folder / "assets" / f"{key}.{kind}").write_bytes(raw)
        manifest["assets"][key] = sha256(raw).hexdigest()
    lookahead = json.loads((ROOT / "skills/planning-lookahead/examples/case.json").read_bytes())
    for suffix, name, args in [
        ("-import", "schedule_import", dict(source_id="cpm-input", format="csv", mapping_id="cpm-map")),
        ("", "planning_lookahead", lookahead["input"]),
    ]:
        runtime.validate(ctx, name, args)
        alias = "vn-planning-engineer" + suffix
        (folder / "requests" / f"{alias}.json").write_bytes(encode(args))
        manifest["commands"][alias] = dict(tool=name, assets=["cpm-input", "cpm-map"] if suffix else [])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(".qa/roles-demo"),
                        help="New directory for an isolated demo, requests and assets")
    opts = parser.parse_args()
    try:
        info = prepare(opts.output)
    except FileExistsError:
        parser.error("Select a new --output directory. Existing projects are never replaced.")
    print(json.dumps({"folder": str(opts.output), "project": PROJECT, "synthetic": True,
                      "requests": len(info["commands"]), "sources": len(info["assets"])},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
