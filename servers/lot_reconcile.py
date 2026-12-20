"""Compare supplied Revit measurements with net quantities for solid straight walls."""
from decimal import Context, Decimal, localcontext
import re

from servers.onboarding_schema import obj, string
from servers.storage import check


_LIMIT = 64
_TOLERANCE = Decimal("0.000001")
# Keep the lot's 48-character IDs and 12+12 digit quantity bounds. A bare
# '$' in a JSON Schema pattern can also match before a final newline.
_WALL_ID = r"^[1-9][0-9]{0,47}$(?!\n)"
_POSITIVE = r"^(?=[0.]*[1-9])[0-9]{1,12}(?:\.[0-9]{1,12})?$(?!\n)"


def measurements_schema():
    """Opening counts are reported as observed. Only zero can pass verification."""
    row = obj(wall_id=dict(string(48), pattern=_WALL_ID),
              area_m2=dict(string(25), pattern=_POSITIVE),
              volume_m3=dict(string(25), pattern=_POSITIVE),
              opening_count=dict(type="integer", minimum=0))
    return dict(type="array", items=row, minItems=1, maxItems=_LIMIT)


def _decimal(row, field):
    value = row[field]
    check(isinstance(value, str) and len(value) <= 25 and re.fullmatch(_POSITIVE, value),
          f"LOT_INVALID_{field.upper()}")
    return Decimal(value)


def _index(rows, kind, area, volume, count):
    check(isinstance(rows, list) and 1 <= len(rows) <= _LIMIT, f"LOT_INVALID_{kind}_BATCH")
    fields = {"wall_id", area, volume, count}
    result = {}
    for row in rows:
        check(isinstance(row, dict) and row.keys() == fields, f"LOT_INVALID_{kind}_ROW")
        wall = row["wall_id"]
        check(isinstance(wall, str) and re.fullmatch(_WALL_ID, wall), f"LOT_INVALID_{kind}_WALL_ID")
        check(wall not in result, f"LOT_DUPLICATE_{kind}")
        check(type(row[count]) is int and row[count] >= 0, f"LOT_INVALID_{count.upper()}")
        check(row[count] == 0, f"LOT_NONZERO_{count.upper()}")
        result[wall] = (_decimal(row, area), _decimal(row, volume))
    return result


def verify(measurements, quantities):
    """Require one measurement per lot wall, with absolute tolerances in m² and m³."""
    measured = _index(measurements, "MEASUREMENT", "area_m2", "volume_m3", "opening_count")
    lot = _index(quantities, "QUANTITY", "net_m2", "net_m3", "unlocated_count")
    check(lot.keys() <= measured.keys(), "LOT_MISSING_MEASUREMENT")
    check(measured.keys() <= lot.keys(), "LOT_EXTRA_MEASUREMENT")

    # Subtract exactly even if the caller has lowered the decimal precision.
    with localcontext(Context(prec=24)):
        for wall, (net_m2, net_m3) in lot.items():
            area, volume = measured[wall]
            check(abs(area - net_m2) <= _TOLERANCE, "LOT_AREA_MISMATCH")
            check(abs(volume - net_m3) <= _TOLERANCE, "LOT_VOLUME_MISMATCH")
