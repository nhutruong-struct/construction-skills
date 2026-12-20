"""Fictional master delivery plan, task-team plan, manifest and review log."""
from copy import deepcopy


def _case(count, linked):
    args = dict(manifest_id="dl-manifest", bep_id="dl-bep", matrix_id="dl-matrix",
                expected_id="dl-expected", review_evidence_id="dl-evidence")
    scope = dict(scope="PILOT-B", milestone="M2", as_of="2026-07-24")
    plan = dict(scope, source="MIDP-demo", revision="MIDP-02", packages=[], team_plan=[])
    evidence = dict(scope, plan_revision="MIDP-02", expected_id=args["expected_id"],
                    manifest_id=args["manifest_id"], received=[], checks=[])
    manifest, matrix = [], []
    assets = {"dl-bep": dict(prefix="DEMO", revisions=["R02" if linked else "R2"], states={"Shared": ["S1"]}),
              "dl-manifest": dict(rows=manifest), "dl-matrix": dict(rows=matrix),
              "dl-expected": plan, "dl-evidence": evidence}
    if linked:
        from examples.workbench import packages
        requirements = packages.cases()["bim_requirements_trace"]
        plan["bim_requirements"] = requirements["args"]
        assets.update(requirements["assets"])
    for i, discipline in enumerate(("ARC", "STR", "MEP", "ELE", "PIP")[:count], 1):
        code, file_id = f"P{i:02}", f"DEMO-{discipline}-{i:03}"
        missing = count == 3 and not linked and i == 3
        contacts = dict(discipline=discipline, loin="Stage1", owner="TEAM-" + discipline)
        expected = dict(package_id=code, filename=file_id + ".ifc", revision="R02" if linked else "R2",
                        format="IFC4", unit="mm")
        roles = dict(contacts, reviewer="CHECK-" + discipline, approver="" if missing else "BIM-manager")
        package = dict(expected, **roles, due="2026-07-25")
        if linked and i == 3:
            package.update(asset_id="AS-001", requirement_id="EIR-04", target_revision="R02",
                           requirements_revision="E02", criterion="Có dòng đối chiếu riêng cho EIR-04")
        plan["packages"].append(package)
        if missing:
            continue
        plan["team_plan"].append(dict(package, source="TIDP-" + discipline, confirmed=True))
        matrix.append(contacts)
        received = dict(expected)
        if i == 4:
            received.update(filename=file_id + ".rvt", format="RVT")
        evidence["received"].append(dict(received, received_on="2026-07-22"))
        record = dict(received, record_id="BB-" + code, reviewer=roles["reviewer"], locator="Dòng 1",
                      checked_on="2026-07-23", outcome="pass")
        if i == 5:
            record["revision"] = "R1"
        if linked and i == 3:
            record.update(asset_id="AS-001", requirement_id="EIR-04", target_revision="R02")
        evidence["checks"].append(record)
        manifest.append(dict(contacts, filename=received["filename"], revision=received["revision"],
                             state="Shared", suitability="S1"))
    pending = 0 if linked else 1 if count == 3 else 2
    return dict(args=args, assets=deepcopy(assets), expect=dict(expected=count, pending=pending, ready=count - pending,
                violations=pending, unassigned=int(count == 3 and not linked), bep_violations=0, extra=0))


def delivery_case(linked=False):
    return _case(3, linked)


def ifc_case():
    return _case(5, False)


def cases():
    return {"cde_check_delivery": delivery_case()}
