"""Offline proposal examples. Every ID is local and every authority record is synthetic."""
from copy import deepcopy

from servers.review_assets import fingerprint


def links_case(project="demo"):
    args = dict(document_id="adv-target", revision="B", links_id="adv-links", control_points_id="adv-points")
    target = dict(project_id=project, document_id="adv-target", revision="B")
    frame = dict(axes="XYZ", datum="D1", crs="Local")

    def point(code, x, y, z, unit):
        return dict(point_id=code, x=x, y=y, z=z, unit=unit, independent=True)

    doc = dict(target, **frame, complete=True, links=[dict(link_id="MEP", revision="A")], points=[
        point("M01", 10, 20, 1, "m"), point("M02", 10, 21, 1, "m"), point("M03", 9, 20, 1, "m")])
    link = dict(frame, link_id="MEP", current_revision="A", reload_revision="B", source="KS-01",
                fit_points=["F01", "F02"], confirmed=True, rotation_deg=90, dx_mm=10000, dy_mm=20000, dz_mm=1000)
    observed = dict(frame, link_id="MEP", revision="B", points=[
        point("M01", 0, 0, 0, "mm"), point("M02", 1000, 0, 0, "mm"), point("M03", 4, 997, 0, "mm")])
    return dict(args=args, assets={"adv-target": doc, "adv-links": dict(target, links=[link]),
                                   "adv-points": dict(target, complete=True, source="KS-02", limit_mm=5,
                                                      confirmed=True, links=[observed])},
                expect=dict(max_error_mm=5))


def batch_case(project="demo"):
    args = dict(document_id="adv-sheets", revision="B", set_id="adv-set", format="pdf",
                destination_id="adv-dest", preflight_id="adv-preflight")
    common = dict(project_id=project, as_of="2026-07-01")
    source, selected, manifest = [], [], []
    for i, title in enumerate(["Mặt bằng", "Mặt cắt"], 1):
        sheet = dict(sheet_id=f"UID-{i}", sheet_no=f"A-0{i}", revision="R2")
        source.append(dict(sheet, title=title, current=True, valid_until="2026-07-31"))
        selected.append(dict(sheet, filename=f"A-0{i}-R2.pdf"))
        manifest.append(dict(sheet_no=sheet["sheet_no"], revision="R2", title=title, title_block="TB-A1",
                             viewport_inside="yes", missing_tags="0"))
    bindings = {k: args[k] for k in ("revision", "document_id", "format", "destination_id")}
    assets = {"adv-sheets": dict(common, revision="B", sheets=source),
              "adv-set": dict(common, **bindings, sheets=selected),
              "adv-dest": dict(common, formats=["pdf", "png", "dwg"], existing=["A-01-R1.pdf"],
                               complete=True, can_export=True),
              "adv-manifest": dict(rows=manifest), "adv-checklist": dict(title_blocks=["TB-A1"])}
    names = {"document": "adv-sheets", "set": "adv-set", "destination": "adv-dest",
             "manifest": "adv-manifest", "checklist": "adv-checklist"}
    assets["adv-preflight"] = dict(common, **bindings, set_id="adv-set", manifest_id="adv-manifest",
                                   checklist_id="adv-checklist", reviewed_by="BIM-demo",
                                   counts=dict(blockers=0, warnings=0, skipped=0),
                                   fingerprints={k: fingerprint(assets[v]) for k, v in names.items()})
    return dict(args=args, assets=assets, expect=dict(files=2))


def cde_case(project="demo", action="share"):
    args = dict(connector_id="adv-capture", payload_id="adv-packet", action=action, remote_revision="e11")
    principal = dict(project_id=project, principal_id="demo-manager", endpoint_id="demo-sandbox")
    permissions = ["read", action]
    pin = dict(principal, snapshot_id="SN01", environment="sandbox", observed_at="2026-07-01T08:00:00Z",
               permissions=permissions)
    doc = dict(sheet="A-01", revision="R2")
    states = dict(share=("WIP", "Shared"), publish=("Shared", "Published"),
                  archive=("Published", "Archived"), sync_bcf=("Shared", "Shared"))
    initial, target = states[action]
    suit = dict(WIP="S0", Shared="S1", Published="S2", Archived="S3")
    row = dict(container_id="CT01", revision="R2", filename="DEMO-ARC-01.json", etag="e11", state=initial,
               suitability=suit[initial], sha256=fingerprint(doc), permissions=list(permissions))

    def pages(kind, records):
        return [dict(resource=kind, snapshot_id="SN01", total=len(records), rows=records, next_cursor=None)]

    capture = dict(pin=pin, containers=pages("containers", [row]), topics=pages("topics", []),
                   receipts=pages("receipts", []))
    scope = dict(principal, action=action, container_id="CT01", revision="R2", base_etag="e11")
    payload = dict(scope, operation_id="OP01", document_sha256=fingerprint(doc), payload_sha256=fingerprint(doc),
                   topic_guid=None, target_suitability=suit[target], attempt="none")
    assignment = dict(discipline="ARC", loin="L1", owner="ARC-demo")
    packet = dict(intent_id="adv-intent", document_id="adv-document", manifest_id="adv-delivery",
                  matrix_id="adv-matrix", bep_id="adv-bep", topic_id=None, release_id="adv-authority")
    assets = {
        "adv-capture": capture, "adv-document": doc, "adv-intent": payload, "adv-packet": packet,
        "adv-matrix": dict(rows=[assignment]),
        "adv-delivery": dict(rows=[dict(assignment, filename=row["filename"], revision="R2", state=target,
                                        suitability=suit[target])]),
        "adv-bep": dict(prefix="DEMO", states={s: [v] for s, v in suit.items()}, revisions=["R2"])}
    if action == "sync_bcf":
        guid = "5d34ec57-c679-401b-a0a1-83ee362ed77a"
        topic = dict(project_id=project, container_id="CT01", revision="R2", document_sha256=fingerprint(doc),
                     topic_guid=guid, title="Đối chiếu ô mở", description="Ca thử cục bộ", type="Issue",
                     priority="normal", status="Open", action="create")
        assets["adv-topic"] = topic
        packet.update(topic_id="adv-topic")
        payload.update(topic_guid=guid, payload_sha256=fingerprint(topic))
    authority = dict(scope, confirmed=True, snapshot_id="SN01", intent_sha256=fingerprint(payload),
                     capture_sha256=fingerprint(capture))
    assets["adv-authority"] = dict(authority, source="adv-authority-source")
    assets["adv-authority-source"] = dict(authority, record_ref="AUTH-DEMO")
    return dict(args=args, assets=deepcopy(assets), expect=dict(conflicts=0))


def cases(project="demo"):
    return {"revit_propose_links": links_case(project), "docs_propose_batch": batch_case(project),
            "cde_propose_sync": cde_case(project)}
