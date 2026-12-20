"""Synthetic multi-product CSI checks through Hub, in one isolated in-memory project."""
from hashlib import sha256
import json

from examples.workbench import equipment_loads, extended
from servers import runtime
from servers.storage import check, encode


IMPORT = "csi_tables_import"
AUDIT = "csi_model_audit"
COMPARE = "csi_results_compare"
TRANSFER = "structural_revision_reconcile"
VALUES = {"ETABS": (435000, 440000), "SAFE": (450, 440), "SAP2000": (12000, 14000),
          "CSiBridge": (300000, 299000)}


def _location(product, i):
    if product == "SAP2000":
        return dict(node_i="I"+str(i), node_j="J"+str(i))
    if product == "CSiBridge":
        return dict(alignment="BR-01", span="N"+str(i), stage="ST-01")
    # A point reference already confirmed by the two teams, including elevation.
    return dict(level="B1", grid=f"A/{i}", point=f"P{i}")


def extract(product, revision, sender=None):
    """Build separate fixtures with the specific location fields required by each product."""
    loads = equipment_loads.sources("base" if revision == "K04" else "revised", product)
    model, run = loads["model"][0], loads["runs"][0]
    receiving = product == "SAFE"
    units = {"Fz": "kN" if receiving else "N", "thickness" if receiving else "width": "m"}
    table = "Transferred Loads" if receiving else "Joint Reactions"
    rows, members, required = [], [], []
    for i in range(1, 5):
        mark = f"C{i:02}"
        pair = dict(member_id=mark if receiving else "OBJ-"+mark, element_id=("R" if receiving else "J")+str(i))
        value = (300, 350, 400)[i-1] * (1 if receiving else 1000) if i < 4 else VALUES[product][revision == "K05"]
        members.append(dict(**pair, mark=mark, bim_id="BIM-"+mark, target_id=mark, target_element_id=f"R{i}",
                            confirmed=True, source=f"MAP-B#{i}"))
        required.append(dict(**pair, combination="U01", component="Fz"))
        rows.append(dict(table=table, scope_id="B", revision=revision, **pair, **_location(product, i),
                         station=f"0+{i}00" if product == "CSiBridge" else "base",
                         axis="Global", combination="U01", step="static", component="Fz", mode="single",
                         value=value, unit=units["Fz"], section="", material="", connection=""))
    dimension = "thickness" if receiving else "width"
    section = dict(member_id="OBJ-D3", element_id="E03", **_location(product, 5),
                   section="B350", material="M-01", connection="I-J")
    rows.append(dict(**section, table="Sections", scope_id="B", revision=revision,
                     station="", axis="", combination="", step="", component=dimension, mode="", value=0.35, unit="m"))
    run["output_sha256"] = sha256(encode(rows)).hexdigest()
    members.append(dict(member_id="OBJ-D3", element_id="E03", mark="D3", bim_id="BIM-D3", confirmed=True,
                        source="MAP-B#5"))
    config = dict(product=product, version=model["version"], scope_id="B", project="DEMO",
                  analysis_revision=revision, model_id=model["id"], run_id=run["id"], mass_source="MS01",
                  exported_at=model["exported_at"], filter="4 điểm giao tải và một tiết diện khu B",
                  tables={table: "reaction", "Sections": dimension}, columns={k: k for k in rows[0]},
                  requires_load_check=True, load_evidence=loads)
    if receiving:
        config["receiving_from"] = sender
    drawing = dict(**section, sheet="S-203", bim_id="BIM-D3", revision="K05" if product == "ETABS" else revision,
                   change="Lỗ mở mới trên D3" if product == "ETABS" else "", unit="mm", **{dimension: 350})
    return dict(rows=rows, mapping=config, units=units,
                drawings=dict(scope_id="B", rows=[drawing]), members=dict(scope_id="B", rows=members),
                basis=dict(scope_id="B", source="BASIS-demo", mass_source="MS01", required_results=required),
                policy=dict(scope_id="B", source="QT-demo#1", from_axis="Global", to_axis="Global",
                            axes_confirmed=True, signs={"Fz": 1}, combinations={"U01": "U01"},
                            units={"Fz": "kN"}, tolerance={"kN": 0}))


def import_args(ctx, sample):
    config = sample["mapping"]
    return dict(product=config["product"], version=config["version"], scope_id=config["scope_id"],
                analysis_revision=config["analysis_revision"], source_id=ctx.put("json", sample["rows"]),
                mapping_id=ctx.put("json", config), units_id=ctx.put("json", sample["units"]))


def _call(ctx, steps, product, tool, args):
    result = runtime.run(ctx, tool, args)
    doc = ctx.json(result["result_id"])
    trace = doc["trace"]
    sources = {r["id"]: r["sha256"] for r in trace["sources"]}
    check(trace["tool"] == tool and trace["inputs_sha256"] == sha256(encode(args)).hexdigest()
          and all(ctx.revision(k) == v for k, v in sources.items()), "CSI_CHAIN_TRACE")
    check(all(value in sources for key, value in args.items() if key.endswith("_id") and key != "scope_id"),
          "CSI_CHAIN_INPUT")
    check(len(ctx.rows(result["report_id"])) == len(doc["rows"]), "CSI_CHAIN_REPORT")
    steps.append(dict(product=product, tool=tool, args=args, result_id=result["result_id"],
                      report_id=result["report_id"], summary=doc["summary"]))
    return result["result_id"], doc


def _replay(ctx):
    steps, results, imports, profiles = [], {}, {}, {}
    for product, expected in (("ETABS", 5), ("SAFE", -10), ("SAP2000", 2), ("CSiBridge", -1)):
        profiles[product] = []
        for revision in ("K04", "K05"):
            sample = extract(product, revision, imports.get(("ETABS", revision)))
            key, doc = _call(ctx, steps, product, IMPORT, import_args(ctx, sample))
            check(doc["summary"] == dict(imported=5, tables=2, unresolved=0), "CSI_CHAIN_IMPORT")
            imports[product, revision] = key
            model, run = (doc["data"]["mapping"]["load_evidence"][table][0] for table in ("model", "runs"))
            profiles[product].append(dict(revision=revision, run_id=run["id"], status=run["status"],
                                          version=model["version"], axis=model["axis"], sign=model["sign"],
                                          combination=model["combination"], load_case=model["load_case"],
                                          unit=doc["data"]["units"]["Fz"], assignments_sha256=run["assignments_sha256"]))
            if revision == "K04":
                members = ctx.put("json", sample["members"])
                policy = ctx.put("json", sample["policy"])
                _, audit = _call(ctx, steps, product, AUDIT, dict(analysis_export_id=key, member_map_id=members,
                    drawing_register_id=ctx.put("json", sample["drawings"]), design_basis_id=ctx.put("json", sample["basis"])))
                check(audit["summary"]["sections_matched"] == 1 and
                      audit["summary"]["review_needed"] == int(product == "ETABS"), "CSI_CHAIN_AUDIT")
                if product == "ETABS":
                    transfer_map, transfer_policy = members, policy
        _, comparison = _call(ctx, steps, product, COMPARE, dict(
            before_id=imports[product, "K04"], after_id=imports[product, "K05"],
            member_map_id=members, comparison_id=policy))
        changed = [r for r in comparison["rows"] if r["outcome"] == "fail"]
        check(comparison["summary"] == dict(matched=3, differences=1, unresolved=0)
              and len(changed) == 1 and changed[0]["subject"] == "C04" and changed[0]["unit"] == "kN"
              and changed[0]["delta"] == expected, "CSI_CHAIN_DIFFERENCE")
        results[product] = dict(delta_kn=changed[0]["delta"], stale_drawings=audit["summary"]["stale"],
                                runs=profiles[product])
    _, transfer = _call(ctx, steps, "ETABS-SAFE", TRANSFER, dict(
        analysis_export_id=imports["ETABS", "K04"], receiving_table_id=imports["SAFE", "K04"],
        member_map_id=transfer_map, comparison_id=transfer_policy))
    c04 = next(r for r in transfer["rows"] if r["subject"] == "C04")
    check(transfer["summary"] == dict(matched=3, differences=1, unresolved=0)
          and (c04["normalized_source"], c04["normalized_target"], c04["delta"]) == (435, 450, 15),
          "CSI_CHAIN_TRANSFER")
    return dict(products=results, steps=steps, transfer=c04, summary=dict(
        products=len(results), imports=len(imports), calls=len(steps), transfer_delta_kn=c04["delta"],
        matched=transfer["summary"]["matched"], differences=transfer["summary"]["differences"]))


def run():
    ctx = extended.Scratch("read_only")
    try:
        return _replay(ctx)
    finally:
        ctx.connection.close()


if __name__ == "__main__":
    print(json.dumps(run()["summary"], ensure_ascii=False, indent=2))
