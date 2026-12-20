"""Match a lot's gross QS wall dimensions to supplied Revit snapshots offline."""
from servers import qs_wall_boq, revit_check_tool
from servers.storage import check


_LIMIT = 64


def snapshots_schema():
    return dict(type="array", minItems=1, maxItems=_LIMIT,
                items=revit_check_tool.spec()["inputSchema"])


def verify(snapshots, qs):
    """Return exact wall IDs in QS input order. Openings and BOQ codes belong to QS."""
    check(isinstance(snapshots, list) and 1 <= len(snapshots) <= _LIMIT, "LOT_REVIT_INVALID_BATCH")
    # Reuse QS input checks, including unique string IDs and strict integer counts.
    qs_wall_boq.run(qs)
    measured, widths = {}, {}
    for snapshot in snapshots:
        result = revit_check_tool.run(snapshot)
        check(result["source"] == qs["source"], "LOT_REVIT_SOURCE_MISMATCH")
        check(result["revision"] == qs["revision"], "LOT_REVIT_REVISION_MISMATCH")
        expected = snapshot["expected"]
        check(expected["element_id"] == snapshot["details"]["elementId"], "LOT_REVIT_ID_MISMATCH")
        check(expected["thickness_mm"] is not None, "LOT_REVIT_EXPECTED_THICKNESS_REQUIRED")
        check(result["qs_ready"], "LOT_REVIT_NOT_QS_READY")
        row = result["qs_wall"]
        type_id, width = expected["type_id"], row["thickness_mm"]
        check(widths.setdefault(type_id, width) == width, "LOT_REVIT_TYPE_WIDTH_CONFLICT")
        # A rectangular solid projects its width along the axis normal.
        # Endpoints, dimensions and box limits are each rounded to 0.001 mm.
        axis = snapshot["details"]["location"]
        box = snapshot["details"]["boundingBox"]
        delta = {k: abs(axis["end"][k] - axis["start"][k]) for k in "xy"}
        for key, other in (("x", "y"), ("y", "x")):
            minimum = delta[key] + width * delta[other] / row["length_mm"]
            check(box["max"][key] - box["min"][key] + 0.005 >= minimum,
                  "LOT_REVIT_BOX_TOO_SMALL")
        wall_id = row["wall_id"]
        check(wall_id == str(expected["element_id"]), "LOT_REVIT_ID_MISMATCH")
        check(wall_id not in measured, "LOT_REVIT_DUPLICATE_ID")
        measured[wall_id] = row

    ids = []
    for wall in qs["walls"]:
        wall_id = wall["wall_id"]
        row = measured.pop(wall_id, None)
        check(row is not None, "LOT_REVIT_MISSING_WALL")
        check(wall["count"] == 1, "LOT_REVIT_COUNT_MISMATCH")
        for field in ("length_mm", "height_mm", "thickness_mm"):
            check(wall[field] == row[field], f"LOT_REVIT_{field.upper()}_MISMATCH")
        ids.append(wall_id)
    check(not measured, "LOT_REVIT_EXTRA_WALL")
    return ids
