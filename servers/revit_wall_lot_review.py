"""Verify original Revit evidence against the declared lot before returning a draft."""
from servers import lot_reconcile, lot_revit, wall_lot_review
from servers.onboarding_schema import obj, string, tool
from servers.storage import check, encode


NAME = "revit_wall_lot_review"


def definition():
    lot = wall_lot_review.definition()
    ids = dict(string(19), pattern=r"^[1-9][0-9]*$")
    codes = obj(wall_id=ids, schedule_code=string(97), boq_code=string(51))
    bindings = dict(type="array", minItems=1, maxItems=64, items=codes)
    verified = obj(checked_ids=dict(type="array", items=ids, minItems=1, maxItems=64, uniqueItems=True),
                   measurements=lot_reconcile.measurements_schema(), bindings=bindings,
                   tolerance_m2={"type": "string", "const": "0.000001"},
                   tolerance_m3={"type": "string", "const": "0.000001"})
    result = obj(**lot["outputSchema"]["properties"], revit=verified)
    contract = tool(
        NAME,
        "Đối chiếu khối lượng, tiến độ và chi phí xây tường (4D/5D) từ dữ liệu trích xuất cùng một mô hình Revit và cùng phiên bản. "
        "Use straight solid wall snapshots, Revit Area/Volume readings and independently supplied "
        "schedule_code WBS|activity and boq_code item|unit. Require one wall per QS line, "
        "no openings, complete links. Supply original lot inputs. No Revit access, edits or approval.",
        obj(snapshots=lot_revit.snapshots_schema(), measurements=lot_reconcile.measurements_schema(),
            bindings=bindings, lot=lot["inputSchema"]), result)
    return dict(contract, domain="coordination", phase=1, effect="read", strict=True)


def _verify_bindings(ids, bindings, lot):
    """Use exact equality with the independent QS and schedule keys. No label inference."""
    index = {r["wall_id"]: r for r in bindings}
    check(len(index) == len(bindings) and set(index) == set(ids), "REVIT_LOT_BINDING_IDS")
    links = {r["wall_id"]: r for r in lot["links"]}
    check(len(links) == len(lot["links"]) and set(links) == set(ids), "REVIT_LOT_LINK_IDS")
    for wall in lot["qs"]["walls"]:
        key, boq = wall["wall_id"], wall["boq"]
        check(boq is not None, "REVIT_LOT_MISSING_BOQ")
        expected = links[key]["wbs_id"] + "|" + links[key]["activity_id"]
        check(index[key]["schedule_code"] == expected, "REVIT_LOT_SCHEDULE_MISMATCH")
        check(index[key]["boq_code"] == boq["item_code"] + "|" + boq["unit"], "REVIT_LOT_BOQ_MISMATCH")


def verify_lot_inputs(args):
    """Common host, dimension and coding checks. The caller verifies material quantities."""
    check(len(encode(args)) <= 256 * 1024, "LOT_INPUT_TOO_LARGE")
    lot = args["lot"]
    ids = lot_revit.verify(args["snapshots"], lot["qs"])
    _verify_bindings(ids, args["bindings"], lot)
    return dict(checked_ids=ids, measurements=args["measurements"], bindings=args["bindings"],
                tolerance_m2="0.000001", tolerance_m3="0.000001")


def run(args):
    verified = verify_lot_inputs(args)
    check(not any(w["openings"] for w in args["lot"]["qs"]["walls"]), "REVIT_LOT_OPENINGS_UNSUPPORTED")
    result = wall_lot_review.run(args["lot"])
    lot_reconcile.verify(args["measurements"], result["quantities"])
    return dict(result, revit=verified)
