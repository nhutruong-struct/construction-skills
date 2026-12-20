"""Match observed rectangular Revit cuts to the openings of a QS wall lot offline."""
import re

from jsonschema import Draft202012Validator

from servers import lot_reconcile, qs_wall_boq
from servers.onboarding_schema import obj, pick, string
from servers.storage import check


_LIMIT = 256
_ID = r"^[1-9][0-9]{0,18}$(?!\n)"
_KINDS = ("door", "opening")
_MM = {"width_mm": (1, 1_000_000), "height_mm": (1, 100_000),
       "x_mm": (0, 1_000_000), "y_mm": (0, 100_000)}
_FIELDS = {"host_id", "insert_id", "kind", *_MM}


def inserts_schema():
    """Use the actual cut and its lower-left corner along the host wall axis, in mm."""
    identifier = dict(string(19), pattern=_ID)
    dimensions = {key: dict(type="integer", minimum=low, maximum=high)
                  for key, (low, high) in _MM.items()}
    row = obj(host_id=identifier, insert_id=identifier, kind=pick(*_KINDS), **dimensions)
    return dict(type="array", items=row, minItems=1, maxItems=_LIMIT,
                description="Kích thước lỗ cắt thực và tọa độ góc dưới trái theo mm nguyên. "
                            "Đo x từ đầu trục tường theo chiều trục, y từ chân tường lên.")


def _opening_counts(measurements):
    check(Draft202012Validator(lot_reconcile.measurements_schema()).is_valid(measurements),
          "LOT_INVALID_MEASUREMENTS")
    counts = {}
    for row in measurements:
        host, count = row["wall_id"], row["opening_count"]
        check(host not in counts, "LOT_DUPLICATE_MEASUREMENT")
        # JSON Schema also considers 1.0 an integer.
        check(type(count) is int, "LOT_INVALID_OPENING_COUNT")
        counts[host] = count
    return counts


def _index_inserts(inserts, walls):
    check(isinstance(inserts, list) and 1 <= len(inserts) <= _LIMIT, "LOT_INVALID_INSERT_BATCH")
    index = {}
    for row in inserts:
        check(isinstance(row, dict) and row.keys() == _FIELDS, "LOT_INVALID_INSERT_ROW")
        for key in ("host_id", "insert_id"):
            check(isinstance(row[key], str) and re.fullmatch(_ID, row[key]), f"LOT_INVALID_{key.upper()}")
        insert_id = row["insert_id"]
        check(row["host_id"] in walls, "LOT_UNKNOWN_INSERT_HOST")
        check(insert_id not in walls, "LOT_INSERT_WALL_ID_COLLISION")
        check(insert_id not in index, "LOT_DUPLICATE_INSERT_ID")
        check(row["kind"] in _KINDS, "LOT_INVALID_INSERT_KIND")
        for key, (low, high) in _MM.items():
            check(type(row[key]) is int and low <= row[key] <= high, f"LOT_INVALID_INSERT_{key.upper()}")
        index[insert_id] = row
    return index


def verify(inserts, qs, measurements):
    """Match every physical cut, including openings excluded by the BOQ deduction rule."""
    # QS checks the full input, including bounds and overlap for positioned cuts.
    qs_wall_boq.run(qs)
    counts = _opening_counts(measurements)
    walls = {wall["wall_id"] for wall in qs["walls"]}
    check(all(re.fullmatch(_ID, host) for host in walls), "LOT_INVALID_QS_WALL_ID")
    check(walls <= counts.keys(), "LOT_MISSING_MEASUREMENT")
    check(counts.keys() <= walls, "LOT_EXTRA_MEASUREMENT")
    indexed = _index_inserts(inserts, walls)
    matched = set()
    for wall in qs["walls"]:
        host = wall["wall_id"]
        check(wall["count"] == 1, "LOT_REVIT_COUNT_MISMATCH")
        check(counts[host] == len(wall["openings"]), "LOT_OPENING_COUNT_MISMATCH")
        for opening in wall["openings"]:
            key, position = opening["opening_id"], opening["position"]
            check(re.fullmatch(_ID, key), "LOT_INVALID_OPENING_ID")
            check(position is not None, "LOT_OPENING_POSITION_REQUIRED")
            check(key not in matched, "LOT_DUPLICATE_OPENING_ID")
            check(key in indexed, "LOT_MISSING_INSERT")
            row = indexed[key]
            check(row["host_id"] == host, "LOT_INSERT_HOST_MISMATCH")
            for field in ("width_mm", "height_mm"):
                check(row[field] == opening[field], f"LOT_INSERT_{field.upper()}_MISMATCH")
            for field in ("x_mm", "y_mm"):
                check(row[field] == position[field], f"LOT_INSERT_{field.upper()}_MISMATCH")
            matched.add(key)
    check(matched == indexed.keys(), "LOT_EXTRA_INSERT")
