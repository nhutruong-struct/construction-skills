"""Check surveyed elevations and plan distances. No datum transformation or design inference."""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, localcontext
from math import isfinite

from servers.storage import check, valid_id


_TABLES = {"R23": {"epochs", "benchmarks", "heads", "observations", "foundation"},
           "R26": {"epochs", "rules", "routes", "vertices", "trees"}}
_HEAD = ("borehole", "tube_id", "epoch", "head_id", "head_issue")
_TIME = ("borehole", "tube_id", "observed_at")
_PLAN = ("epoch", "xy_system", "axis_order", "unit")
_VN = timezone(timedelta(hours=7))
_SCALE = {"m": Decimal(1), "mm": Decimal("0.001")}


def _text(value):
    return type(value) is str and 0 < len(value) <= 128 and value.strip() == value and value.isprintable()


def _same(a, b, *keys):
    return all(_text(a.get(k)) and a[k] == b.get(k) for k in keys)


def _key(row, fields):
    return tuple(row.get(k) for k in fields)


def _date(s):
    if _text(s):
        try:
            d = date.fromisoformat(s)
            if d.isoformat() == s:
                return d
        except ValueError:
            pass


def _day(s):
    if _text(s):
        try:
            dt = datetime.fromisoformat(s)
            if dt.tzinfo == _VN and dt.isoformat() == s:
                return dt.date()
        except ValueError:
            pass


def _epoch(row, header):
    day = _date(row.get("day"))
    return bool(day and day <= _date(header["as_of"]) and row.get("scope") == header["scope"]
                and row.get("confirmed") is True and _text(row.get("source")))


def _metres(row, key):
    value, unit = row.get(key), row.get("unit")
    if type(value) in (int, float) and abs(value) <= 10**9 and unit in _SCALE:
        n = Decimal(str(value))
        if n.as_tuple().exponent >= -6:
            return n*_SCALE[unit]


def _refs(name, rows):
    return [[name, r["id"]] for r in rows if r]


def _number(n):
    return None if n is None else float(n)


def _water(header, tables, epochs):
    benchmarks = {r["id"]: r for r in tables["benchmarks"]}
    heads = {r["id"]: r for r in tables["heads"]}
    by_mark = Counter(_key(r, ("benchmark", "epoch")) for r in benchmarks.values())
    by_head = Counter(_key(r, _HEAD) for r in heads.values())
    times = Counter(_key(r, _TIME) for r in tables["observations"])
    received = defaultdict(list)
    for row in tables["foundation"]:
        check(_text(row.get("observation_id")), "WATER_OBSERVATION_KEY")
        received[row["observation_id"]].append(row)
    rows, points, affected = [], [], set()
    series = defaultdict(list)
    target = "Chủ trì địa kỹ thuật và nhóm móng"
    for obs in sorted(tables["observations"], key=lambda r: r["id"]):
        key = obs["id"]
        epoch = epochs.get(obs.get("epoch"), {})
        head = heads.get(obs.get("head_ref"), {})
        mark = benchmarks.get(head.get("benchmark_id"), {})
        reports = received.pop(key, [])
        report = reports[0] if len(reports) == 1 else {}
        refs = [["observations", key], *_refs("epochs", [epoch]), *_refs("heads", [head]),
                *_refs("benchmarks", [mark]), *_refs("foundation", reports)]
        depth, offset, elevation = _metres(obs, "depth"), _metres(head, "offset"), _metres(mark, "elevation")
        value = _metres(report, "water_level")
        top = water = delta = None
        if (_epoch(epoch, header) and _day(obs.get("observed_at")) == _date(epoch["day"])
                and _same(obs, head, *_HEAD) and _same(head, mark, "epoch", "benchmark")
                and _text(mark.get("benchmark")) and _text(mark.get("revision"))
                and mark["revision"] == head.get("benchmark_revision")
                and by_mark[mark["benchmark"], mark["epoch"]] == 1 and by_head[_key(head, _HEAD)] == 1
                and all(_same(row, epoch, "height_system") and row.get("confirmed") is True
                        and _text(row.get("source")) for row in (mark, head, obs))
                and head.get("direction") == "up" and offset is not None and offset >= 0 and elevation is not None):
            top = elevation + offset
            if (times[_key(obs, _TIME)] == 1 and _text(obs.get("observation_issue"))
                    and depth is not None and depth >= 0 and obs.get("direction") == "down"):
                water = top-depth
                identity = (*_key(obs, ("borehole", "tube_id", "head_id", "head_issue", "height_system")),
                            mark["benchmark"], mark["revision"])
                series[identity].append(dict(observation_id=key, observed_at=obs["observed_at"], water_m=float(water)))
        matched_reference = (report.get("confirmed") is True
                             and _same(obs, report, *_HEAD, "observed_at", "observation_issue", "height_system")
                             and _text(report.get("calculation_id")) and _text(report.get("revision"))
                             and type(report.get("page")) is int and report["page"] > 0 and value is not None)
        if water is not None and matched_reference:
            delta = water-value
        if delta is None or delta != 0:
            affected.update(r["calculation_id"] for r in reports if _text(r.get("calculation_id")))
        result = dict(observation_id=key, epoch=obs.get("epoch"), borehole=obs.get("borehole"),
                      tube_id=obs.get("tube_id"), observed_at=obs.get("observed_at"), head_id=obs.get("head_id"),
                      head_issue=obs.get("head_issue"), benchmark=mark.get("benchmark"),
                      benchmark_revision=mark.get("revision"), height_system=obs.get("height_system"),
                      head_m=_number(top), water_m=_number(water), received_m=_number(value) if matched_reference else None,
                      delta_m=_number(delta), calculation_id=report.get("calculation_id"),
                      received_revision=report.get("revision"), page=report.get("page"))
        points.append(result)
        outcome = "unknown" if delta is None else "fail" if delta else "pass"
        detail = ("Kiểm đợt, mốc, đầu ống, chiều đo xuống, hệ cao độ và thời điểm đọc." if water is None else
                  "Chờ bảng nhận đúng hố, ống, thời điểm, hệ cao độ và lần sửa." if delta is None else
                  f"Cao độ quan trắc trừ bảng nhận bằng {delta.normalize():+f} m." if delta else
                  "Cao độ quan trắc khớp dòng nhận cùng thời điểm.")
        rows.append(dict(subject=key, rule="water_level", outcome=outcome, detail=detail, recipient=target,
                         links=refs, **result))
    for key, reports in received.items():
        rows.append(dict(subject=key, rule="missing_reading", outcome="unknown",
                         detail="Bảng nhận không có lần đọc tương ứng.", recipient=target,
                         links=_refs("foundation", reports)))
        affected.update(r["calculation_id"] for r in reports if _text(r.get("calculation_id")))
    tracks = [dict(borehole=k[0], tube_id=k[1], head_id=k[2], head_issue=k[3], height_system=k[4],
                   benchmark=k[5], benchmark_revision=k[6], points=sorted(v, key=lambda item: item["observed_at"]))
              for k, v in sorted(series.items())]
    counts = Counter(r["outcome"] for r in rows)
    return dict(rows=rows, summary=dict(observations=len(points), matched=counts["pass"],
                                      differences=counts["fail"], unresolved=counts["unknown"], series=len(tracks)),
                data=dict(observations=points, series=tracks, affected_calculations=sorted(affected)))


def _point(row):
    x, y = _metres(row, "x"), _metres(row, "y")
    if x is not None and y is not None and row.get("confirmed") is True:
        return x, y


def _segments(route, vertices):
    size = route.get("point_count")
    if not (route.get("status") == "confirmed" and route.get("confirmed") is True
            and _text(route.get("source")) and _text(route.get("revision"))
            and type(size) is int and size == len(vertices) and 2 <= size <= 495
            and all(type(v.get("sequence")) is int and _same(route, v, *_PLAN)
                    and route["revision"] == v.get("route_revision") and _point(v) for v in vertices)):
        return []
    ordered = sorted(vertices, key=lambda r: r["sequence"])
    if (ordered[0]["id"] != route.get("first_node") or ordered[-1]["id"] != route.get("last_node")
            or [v["sequence"] for v in ordered] != list(range(1, size+1))):
        return []
    result = []
    for a, b in zip(ordered, ordered[1:]):
        x, y = _point(a)
        u, v = _point(b)
        dx, dy = u-x, v-y
        length_sq = dx*dx + dy*dy
        if not length_sq:
            return []
        result.append((a["id"], b["id"], x, y, dx, dy, length_sq))
    return result


def _near(point, segments, radius, minimum):
    """Compare squared distances as numerator/denominator, avoiding rounded decisions."""
    best = None
    for a, b, x, y, dx, dy, length_sq in segments:
        px, py = point[0]-x, point[1]-y
        dot = px*dx + py*dy
        if dot <= 0:
            num, den, t, endpoint = px*px+py*py, Decimal(1), Decimal(0), a
        elif dot >= length_sq:
            num, den, t, endpoint = (px-dx)**2+(py-dy)**2, Decimal(1), Decimal(1), b
        else:
            num, den, t, endpoint = (px*dy-py*dx)**2, length_sq, dot/length_sq, None
        if best is None or num*best[1] < best[0]*den:
            best = num, den, a, b, x+t*dx, y+t*dy, endpoint
    num, den, a, b, nx, ny, end = best
    short = num < den*(minimum+radius)**2
    central = (num/den).sqrt()
    distance = max(Decimal(), central-radius)
    return dict(segment_id=f"{a}-{b}", first_node=a, last_node=b, endpoint=end, closest_x_m=float(nx),
                closest_y_m=float(ny), center_distance_m=float(central), distance_m=float(distance),
                minimum_m=float(minimum), shortfall_m=float(minimum-distance) if short else 0), short


def _trees(header, tables, epochs):
    routes = {r["id"]: r for r in tables["routes"]}
    rules = {r["id"]: r for r in tables["rules"]}
    by_route = defaultdict(list)
    for vertex in tables["vertices"]:
        by_route[vertex.get("route_id")].append(vertex)
    paths = {key: _segments(r, by_route[key]) for key, r in routes.items()}
    rows, measured = [], []
    for tree in sorted(tables["trees"], key=lambda r: r["id"]):
        key = tree["id"]
        epoch = epochs.get(tree.get("epoch"), {})
        route = routes.get(tree.get("route_id"), {})
        vertices = by_route[tree.get("route_id")]
        rule = rules.get(tree.get("rule_id"), {})
        minimum = _metres(rule, "minimum")
        radius = Decimal(0) if rule.get("origin") == "center" else _metres(tree, "radius")
        point = _point(tree)
        links = [["trees", key], *_refs("epochs", [epoch]), *_refs("routes", [route]),
                 *_refs("vertices", vertices), *_refs("rules", [rule])]
        result = dict(tree_id=key, epoch=tree.get("epoch"), xy_system=tree.get("xy_system"),
                      route_id=tree.get("route_id"), route_status=route.get("status"),
                      route_revision=tree.get("route_revision"), source=tree.get("source"),
                      segment_id=None, distance_m=None, shortfall_m=None)
        outcome = "unknown"
        if not (_epoch(epoch, header) and point and _text(tree.get("source")) and tree.get("axis_order") == "XY"
                and _same(tree, epoch, "xy_system", "axis_order") and _same(tree, route, *_PLAN)
                and tree.get("route_revision") == route.get("revision")):
            detail = "Kiểm điểm cây, hệ tọa độ, thứ tự trục, đơn vị, đợt đo và lần sửa tuyến."
        elif not paths.get(route.get("id")):
            detail = "Tuyến chưa được xác nhận hoặc thiếu đỉnh, thứ tự và hai đầu đoạn hợp lệ."
        elif not (rule.get("confirmed") is True and _text(rule.get("source")) and rule.get("metric") == "horizontal"
                  and rule.get("origin") in ("center", "boundary") and minimum and minimum > 0
                  and radius is not None and (rule["origin"] == "center" or radius > 0)):
            detail = "Cần phiếu đo ngang từ tâm hoặc biên tròn có bán kính và khoảng cách yêu cầu."
        else:
            geometry, short = _near(point, paths[route["id"]], radius, minimum)
            result.update(geometry, origin=rule["origin"], radius_m=float(radius))
            outcome = "fail" if short else "pass"
            detail = ("Khoảng cách ngang nhỏ hơn giá trị trong phiếu. Cần kiểm lại vị trí." if short else
                      "Khoảng cách ngang đạt giá trị trong phiếu đã cấp.")
        rows.append(dict(subject=key, rule="plan_distance", outcome=outcome, detail=detail, links=links,
                         recipient="Chủ trì cảnh quan và hạ tầng", **result))
        measured.append(result)
    counts = Counter(r["outcome"] for r in rows)
    return dict(rows=rows, summary=dict(trees=len(rows), matched=counts["pass"], short=counts["fail"],
                                      unresolved=counts["unknown"]), data=dict(clearances=measured))


def review(code, header, tables):
    check(code in _TABLES and isinstance(header, dict) and _text(header.get("scope"))
          and _date(header.get("as_of")) and isinstance(tables, dict)
          and tables.keys() == _TABLES[code], "GROUND_INPUT")
    for values in tables.values():
        check(isinstance(values, list) and len(values) <= 1000, "GROUND_SIZE")
        ids = set()
        for r in values:
            check(isinstance(r, dict) and all(v is None or type(v) in (str, int, bool)
                                             or type(v) is float and isfinite(v) for v in r.values()), "GROUND_FIELDS")
            valid_id(r.get("id"))
            check(r["id"] not in ids, "GROUND_DUPLICATE_ID")
            ids.add(r["id"])
    epochs = {r["id"]: r for r in tables["epochs"]}
    with localcontext() as context:
        context.prec = 128
        result = (_water if code == "R23" else _trees)(header, tables, epochs)
    check(result["rows"] and all(0 < len(r["links"]) <= 500 for r in result["rows"]), "GROUND_SCOPE")
    return result
