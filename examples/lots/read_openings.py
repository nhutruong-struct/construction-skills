"""Read the four cuts from the trial's X/Z wall faces, entirely offline."""
from itertools import combinations

from servers.storage import check


def _id(value):
    check(type(value) is int and 0 < value < 2**63, "INVALID_TRIAL_ID")
    return value


def _mm(value):
    check(type(value) is int, "EXPECTED_WHOLE_MM")
    return value


def _xz(point):
    return _mm(point["x"]), _mm(point["z"])


def _dimensions(wall):
    axis, box = wall["location"], wall["boundingBox"]
    start, end = axis["start"], axis["end"]
    low, high = box["min"], box["max"]
    length, height = _mm(axis["length"]), _mm(high["z"])
    check(wall["category"] == "Walls" and axis["type"] == "curve"
          and axis["unit"] == box["unit"] == "mm"
          and 0 < length <= 1_000_000 and 0 < height <= 100_000
          and _xz(start) == _xz(low) == (0, 0) and _xz(end) == (length, 0)
          and _xz(high) == (length, height) and _mm(start["y"]) == _mm(end["y"])
          and low["y"] < start["y"] < high["y"], "UNSUPPORTED_TRIAL_AXIS")
    return length, height


def _loop(vertices):
    """Start at the bottom left and follow +X, retaining cyclic edge order."""
    check(isinstance(vertices, list) and len(vertices) in (4, 8)
          and all(p["line"] is True for p in vertices), "UNSUPPORTED_FACE_LOOP")
    points = [_xz(p) for p in vertices]
    first = points.index(min(points))
    points = points[first:] + points[:first]
    if points[1][0] == points[0][0]:
        points = points[:1] + points[:0:-1]
    return points


def _face(wall, items):
    length, height = _dimensions(wall)
    check(isinstance(wall["loops"], list), "MISSING_FACE_LOOPS")
    loops = sorted(_loop(loop) for loop in wall["loops"])
    doors = [i for i in items if i["kind"] == "door"]
    check(len(loops) == 1 + len(items) - len(doors), "FACE_LOOP_COUNT")
    outer, holes = loops[0], loops[1:]
    outline = [(0, 0)]
    cuts = {}
    if doors:
        # The door breaks the bottom edge. Read both jambs and the lintel
        # from the face, then verify the entire outline including the notch.
        door = doors[0]
        left, top = outer[2]
        right = outer[3][0]
        check(0 < left < right < length and 0 < top < height
              and _mm(door["base_mm"]) == 0 and 2 * _mm(door["center"]) == left + right,
              "DOOR_FACE_MISMATCH")
        outline.extend([(left, 0), (left, top), (right, top), (right, 0)])
        cuts[door["insert_id"]] = (left, 0, right, top)
    outline.extend([(length, 0), (length, height), (0, height)])
    check(outer == outline, "WALL_OUTLINE_MISMATCH")
    for item in items:
        if item["kind"] == "opening":
            corners = item["corners"]
            check(item["rectangular"] is True and isinstance(corners, list)
                  and len(corners) == 2, "INVALID_BOUNDARY_RECT")
            (x1, z1), (x2, z2) = map(_xz, corners)
            left, right = sorted((x1, x2))
            bottom, top = sorted((z1, z2))
            rect = [(left, bottom), (right, bottom), (right, top), (left, top)]
            check(0 < left < right < length and 0 < bottom < top < height
                  and rect in holes, "OPENING_FACE_MISMATCH")
            holes.remove(rect)
            cuts[item["insert_id"]] = (left, bottom, right, top)
    for (x, z, r, t), (x2, z2, r2, t2) in combinations(cuts.values(), 2):
        check(r < x2 or r2 < x or t < z2 or t2 < z, "CUTS_TOUCH_OR_OVERLAP")
    return cuts


def extract(proof):
    """Match FindInserts and BoundaryRect to the trial faces. QS y is Revit Z."""
    try:
        trial = proof["wall"]
        walls, inserts = trial["captured"], trial["inserts"]
        check(isinstance(walls, list) and len(walls) == 2
              and isinstance(inserts, list) and len(inserts) == 4
              and sorted(i["kind"] for i in inserts) == ["door"] + ["opening"] * 3,
              "UNEXPECTED_TRIAL_INSERTS")
        hosts = {_id(w["elementId"]) for w in walls}
        keys = {_id(i["insert_id"]) for i in inserts}
        check(len(hosts | keys) == 6 and all(_id(i["host_id"]) in hosts for i in inserts),
              "INVALID_TRIAL_HOSTS")
        rows = []
        for wall in walls:
            host = wall["elementId"]
            items = [i for i in inserts if i["host_id"] == host]
            ids = wall["insertIds"]
            check(isinstance(ids, list) and type(wall["openings"]) is int
                  and wall["openings"] == len(items)
                  and sorted(map(_id, ids)) == sorted(i["insert_id"] for i in items),
                  "FIND_INSERTS_MISMATCH")
            cuts = _face(wall, items)
            for item in items:
                key = item["insert_id"]
                left, bottom, right, top = cuts[key]
                rows.append(dict(host_id=str(host), insert_id=str(key), kind=item["kind"],
                                 width_mm=right - left, height_mm=top - bottom,
                                 x_mm=left, y_mm=bottom))
        return sorted(rows, key=lambda row: int(row["insert_id"]))
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError("INVALID_OPENING_EVIDENCE") from exc
