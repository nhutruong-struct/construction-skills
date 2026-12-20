"""Join a verified Revit wall lot to observed door cuts and rectangular openings."""
from servers import lot_inserts, lot_net, revit_wall_lot_review, wall_lot_review
from servers.onboarding_schema import obj, string, tool
from servers.storage import check

NAME = "revit_opening_lot_review"


def definition():
    base = revit_wall_lot_review.definition()
    inserts = lot_inserts.inserts_schema()
    zid = dict(string(19), pattern="^[1-9][0-9]{0,18}$")
    ids = dict(type="array", maxItems=256, items=zid, uniqueItems=True)
    hosts = dict(type="array", minItems=1, maxItems=64,
                 items=obj(wall_id=zid, door_ids=ids, opening_ids=ids))
    props = base["inputSchema"]["properties"]
    outputs = base["outputSchema"]["properties"]
    contract = tool(
        NAME,
        "Đối chiếu 4D/5D cho tường Revit có cửa đi hoặc lỗ mở hình chữ nhật xuyên tường. "
        "Use a horizontal axis at the wall base, actual rectangular cut extents in wall coordinates, "
        "independent door/opening IDs per host, original Revit Area "
        "and Volume, WBS/BOQ and the project deduction rule. Compare physical net independently of "
        "priced quantities. Do not use nominal leaf sizes. No model access or approval.",
        obj(**props, inserts=inserts, hosts=hosts),
        obj(**outputs, inserts=inserts, reconciliation=lot_net.output_schema(),
            deduction=props["lot"]["properties"]["qs"]["properties"]["deduction"]))
    return dict(contract, phase=1, domain="coordination", effect="read", strict=True)


def _check_hosts(args, ids):
    """Match the host query to the independent cut schedule. IDs share one document namespace."""
    walls = set(ids)
    types, levels = set(), set()
    for snapshot in args["snapshots"]:
        details = snapshot["details"]
        types.add(str(details["typeId"]))
        levels.add(str(details["levelId"]))
        base = details["boundingBox"]["min"]["z"]
        check(all(abs(details["location"][key]["z"] - base) <= 0.001 for key in ("start", "end")),
              "LOT_UNSUPPORTED_AXIS_OFFSET")
    check(not (types & levels or walls & (types | levels)), "LOT_REVIT_ID_COLLISION")
    owners = {}
    queries = args["hosts"]
    check(len(queries) == len(ids) and {row["wall_id"] for row in queries} == walls, "LOT_HOST_IDS")
    for host in queries:
        for kind in ("door", "opening"):
            for key in host[kind + "_ids"]:
                check(key.isascii() and key.isdigit() and 0 < int(key) < 2**63 and
                      key not in owners and key not in walls | types | levels, "LOT_INVALID_OBSERVED_INSERT")
                owners[key] = (host["wall_id"], kind)
    expected = {cut["insert_id"]: (cut["host_id"], cut["kind"]) for cut in args["inserts"]}
    check(owners == expected, "LOT_HOST_READBACK_MISMATCH")


def run(args):
    verified = revit_wall_lot_review.verify_lot_inputs(args)
    qs = args["lot"]["qs"]
    lot_inserts.verify(args["inserts"], qs, args["measurements"])
    _check_hosts(args, verified["checked_ids"])
    rows = lot_net.evaluate(qs, args["measurements"])
    result = wall_lot_review.run(args["lot"])
    # The cost engine must always price the contract quantities, never the physical cut sum.
    for net, quantity in zip(rows, result["quantities"], strict=True):
        check(net["wall_id"] == quantity["wall_id"] and net["boq_m2"] == quantity["net_m2"]
              and net["boq_m3"] == quantity["net_m3"], "LOT_PRICED_QUANTITY_MISMATCH")
    return dict(result, revit=verified, inserts=args["inserts"],
                deduction=qs["deduction"], reconciliation=rows)
