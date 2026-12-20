"""Reconcile physical wall measurements and report BOQ deductions offline."""
from decimal import Context, Decimal, localcontext

from jsonschema import Draft202012Validator

from servers import lot_reconcile, qs_wall_boq
from servers.onboarding_schema import obj, string
from servers.storage import check


_TOLERANCE = Decimal("0.000001")


def output_schema():
    batch = lot_reconcile.measurements_schema()
    wall_id = batch["items"]["properties"]["wall_id"]
    line = qs_wall_boq.spec()["outputSchema"]["properties"]["lines"]["items"]["properties"]
    quantity = dict(string(25), pattern=r"^(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{0,11}[1-9])?$(?!\n)")
    row = obj(wall_id=wall_id, gross_m2=quantity, gross_m3=quantity,
              openings_m2=quantity, deducted_m2=quantity,
              physical_m2=quantity, physical_m3=quantity, boq_m2=quantity, boq_m3=quantity,
              difference_m2=quantity, difference_m3=quantity,
              deducted_ids=dict(line["deducted_ids"], uniqueItems=True))
    return dict(batch, items=row)


def _index(measurements):
    schema = Draft202012Validator(lot_reconcile.measurements_schema())
    check(schema.is_valid(measurements), "LOT_INVALID_MEASUREMENTS")
    index = {}
    for row in measurements:
        # JSON Schema also accepts integral floats for "integer".
        check(type(row["opening_count"]) is int, "LOT_INVALID_OPENING_COUNT")
        wall_id = row["wall_id"]
        check(wall_id not in index, "LOT_DUPLICATE_MEASUREMENT")
        index[wall_id] = row
    return index


def _difference(boq, physical):
    return format((Decimal(boq) - Decimal(physical)).normalize(), "f")


def evaluate(qs, measurements):
    """Return one line per QS wall, comparing measurements only to the all-openings net."""
    boq = qs_wall_boq.run(qs)["lines"]
    physical = qs_wall_boq.run(dict(qs, deduction=dict(mode="all", threshold_m2=None)))["lines"]
    measured = _index(measurements)
    result = []
    # Measurement strings have at most 12 integer and 12 fractional digits.
    with localcontext(Context(prec=24)):
        for wall, line, net in zip(qs["walls"], boq, physical, strict=True):
            wall_id = wall["wall_id"]
            check(wall["count"] == 1, "LOT_WALL_COUNT_MISMATCH")
            check(not line["unlocated_ids"], "LOT_OPENING_POSITION_REQUIRED")
            row = measured.pop(wall_id, None)
            check(row is not None, "LOT_MISSING_MEASUREMENT")
            check(row["opening_count"] == len(wall["openings"]), "LOT_OPENING_COUNT_MISMATCH")
            check(abs(Decimal(row["area_m2"]) - Decimal(net["net_m2"])) <= _TOLERANCE,
                  "LOT_AREA_MISMATCH")
            check(abs(Decimal(row["volume_m3"]) - Decimal(net["net_m3"])) <= _TOLERANCE,
                  "LOT_VOLUME_MISMATCH")
            result.append(dict(
                wall_id=wall_id, gross_m2=line["gross_m2"], gross_m3=line["gross_m3"],
                openings_m2=line["openings_m2"], deducted_m2=line["deducted_m2"],
                physical_m2=net["net_m2"], physical_m3=net["net_m3"],
                boq_m2=line["net_m2"], boq_m3=line["net_m3"],
                difference_m2=_difference(line["net_m2"], net["net_m2"]),
                difference_m3=_difference(line["net_m3"], net["net_m3"]),
                deducted_ids=line["deducted_ids"]))
    check(not measured, "LOT_EXTRA_MEASUREMENT")
    return result
