"""Fictional levelling and as-built extracts. Coordinates are not tied to any actual site."""
from copy import deepcopy


DATES = {"E1": "2026-07-10", "E2": "2026-07-20"}
SYSTEMS = dict(horizontal="LOCAL-XY", vertical="LOCAL-H")


def _time(epoch, clock):
    return DATES[epoch] + "T" + clock + ":00+07:00"


def _common():
    t = dict(epochs=[], benchmarks=[], stations=[], logs=[], dossiers=[])
    for e, day in DATES.items():
        timed = dict(SYSTEMS, date=day)
        t["epochs"].append(dict(timed, id=e, ref="C-" + e, confirmed=True,
                                start=_time(e, "07:00"), end=_time(e, "16:00")))
        for i in (1, 2):
            bm, station = "BM" + str(i), f"T0{i}"
            ident = bm + "-" + e
            t["benchmarks"].append(dict(timed, id=ident, epoch=e, benchmark=bm, unit="m", revision="A",
                                        height_m=99+i, confirmed=True, ref="MC-" + ident,
                                        previous_id=bm + "-E1" if e == "E2" else None))
            location = dict(timed, station=station, epoch=e, benchmark=bm, benchmark_id=ident,
                            benchmark_revision="A", zone=f"B{i+3}", instrument="INST-" + str(i), confirmed=True)
            sid = station + "-" + e
            t["stations"].append(dict(location, id=sid, ref="ST-" + sid))
            t["logs"].append(dict(location, id="LOG-" + sid, ref="NK-" + sid,
                                  start=_time(e, "07:30"), end=_time(e, "15:30"), entries=[]))
    return t


def _observe(t, table, sid, key, subject, clock, **values):
    s, = [r for r in t["stations"] if r["id"] == sid]
    log, = [r for r in t["logs"] if r["station"] == s["station"] and r["epoch"] == s["epoch"]]
    fields = {k: v for k, v in s.items() if k not in ("id", "ref", "confirmed")}
    stamp = _time(s["epoch"], clock)
    entry = dict(row_id=key, subject=subject, ref="SRC-" + key, at=stamp)
    log["entries"].append(entry)
    t[table].append(dict(fields, id=key, ref=entry["ref"], log_id=log["id"], subject=subject, at=stamp,
                         unit="m", revision="A", **values))


def _route_tables():
    t = dict(_common(), routes=[], readings=[])
    for route, e in (("L1", "E2"), ("L2", "E1")):
        t["routes"].append(dict(SYSTEMS, id=route, epoch=e, date=DATES[e], ref="TL-" + route,
                                start_benchmark="BM1", end_benchmark="BM2", stations=["T01", "T02"],
                                tolerance=4, tolerance_unit="mm", tolerance_ref="DS-04", confirmed=True,
                                check_point="TP-" + route, fit_points=["FIT1", "FIT2"]))
        _observe(t, "readings", "T01-" + e, route + "-01", route, "08:00",
                 order=1, start_point="BM1", end_point="TP-" + route, back=1.6, fore=1.1)
        _observe(t, "readings", "T02-" + e, route + "-02", route, "09:00",
                 order=2, start_point="TP-" + route, end_point="BM2", back=1.503, fore=1)
        t["dossiers"].append(dict(id="HS-" + route, ref="HS-" + route + "/1", epoch=e, subject=route,
                                  document="HS-" + route, revision="A"))
    return t


def _levelling():
    base = _route_tables()
    invalid = deepcopy(base)
    invalid["readings"][1]["back"] = 1.506
    revised = deepcopy(invalid)
    revised["readings"][1].update(back=1.502, revision="B", replaces="A", authorization="DS-L1-02")
    return dict(
        key="L1", fault="Tuyến L1 chênh cao đo 1,006 m so với chênh mốc 1,000 m. Sai số +6 mm vượt ngưỡng mẫu 4 mm.",
        request="Xin chủ nhiệm khảo sát đối chiếu dòng mia L1-02, sổ trạm T02 và xác nhận lần đo lại.",
        change="Dòng đo lại B theo DS-L1-02 cho chênh cao 1,002 m và sai số +2 mm. Giữ L2 ở +3 mm.",
        base=(base, {"summary.within": 2, "rows.0.closure_mm": 3, "rows.1.closure_mm": 3}),
        invalid=(invalid, {"summary.outside": 1, "rows.0.measured_m": 1.006, "rows.0.expected_m": 1,
                           "rows.0.closure_mm": 6, "rows.1.closure_mm": 3}),
        revised=(revised, {"summary.within": 2, "rows.0.closure_mm": 2, "rows.1.closure_mm": 3}))


def _points():
    t = dict(_common(), design=[], observations=[])
    for i, (point, station, x, y, z) in enumerate((("P7", "T01", 10, 20, 102), ("007", "T02", 30, 40, 103),
                                                   ("7", "T02", 50, 60, 104), ("P8", "T02", 70, 80, 105))):
        t["design"].append(dict(SYSTEMS, id=point, ref="BV-" + point, revision="A", drawing="MB-01",
                                epoch="E2", previous_epoch="E1", zone="B4" if station == "T01" else "B5",
                                unit="m", axes="XYZ", x=x, y=y, z=z, confirmed=True))
        t["dossiers"].append(dict(id="BB-" + point, ref="BB-" + point + "/1", document="BB-" + point,
                                  subject=point, epoch="E2", revision="A"))
        if point == "P8":
            continue
        for epoch in ("E1", "E2"):
            dz = z - (100 if station == "T01" else 101)
            _observe(t, "observations", station+"-"+epoch, "O-"+point+"-"+epoch, point, f"1{i}:00",
                     drawing="MB-01", design_revision="A", axes="XYZ",
                     x=x + (0.003 if point == "P7" else 0.001), y=y - 0.002,
                     height_difference=dz + (0.001 if epoch == "E2" else 0.002))
    return t


def _as_built():
    base = _points()
    invalid = deepcopy(base)
    invalid["observations"][1]["station"] = "T99"
    revised = deepcopy(base)
    revised["observations"][1].update(revision="B", replaces="A", authorization="XNT-P7")
    return dict(
        key="P7", fault="P7 ghi T99 ngoài danh mục trạm của E2. Tạm giữ số đo hiện tại.",
        request="Xin tổ trưởng trắc đạc xác nhận trạm và giờ tại nhật ký thiết bị cho P7 đợt E2.",
        change="XNT-P7 xác nhận bản B tại T01. So lại ba trục của P7 và giữ P8 trong danh sách thiếu số đo.",
        base=(base, {"summary.compared": 3, "rows.0.dx_mm": 3, "rows.0.dy_mm": -2, "rows.0.dz_mm": 1}),
        invalid=(invalid, {"summary.compared": 2, "rows.0.outcome": "unknown", "rows.3.outcome": "unknown"}),
        revised=(revised, {"summary.compared": 3, "rows.0.dx_mm": 3, "rows.0.dy_mm": -2,
                           "rows.0.dz_mm": 1, "rows.3.outcome": "unknown"}))


def cases():
    return {"R21": _levelling(), "R22": _as_built()}


def changed_benchmark():
    """One confirmed benchmark change, with matching links, preserving raw observations."""
    changed = {}
    for code, spec in cases().items():
        t = spec["revised"][0]
        mark, = [r for r in t["benchmarks"] if r["id"] == "BM1-E2"]
        mark.update(revision="B", height_m=100.01, ref="MC-BM1-E2-B",
                    change_ref="DC-BM1", confirmed_at=_time("E2", "06:30"))
        for table in ("stations", "logs", "readings", "observations"):
            for row in t.get(table, []):
                if row["benchmark_id"] == mark["id"]:
                    row.update(benchmark_revision="B", change_ref=mark["change_ref"])
        changed[code] = t
    return changed
