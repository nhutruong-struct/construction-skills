"""Synthetic local surveys. E1 and E2 keep separate, confirmed height references."""
from copy import deepcopy


def epochs():
    return [dict(id=key, day=day, scope="B", height_system="LOCAL-H", xy_system="LOCAL-XY",
                 axis_order="XY", confirmed=True, source="SO-"+key)
            for key, day in (("E1", "2026-07-10"), ("E2", "2026-07-20"))]


def water():
    tables = dict(epochs=epochs(), benchmarks=[], heads=[], observations=[], foundation=[])
    vertical = dict(unit="m", height_system="LOCAL-H", confirmed=True)
    for key, epoch, mark, height, n in (("B1-E2", "E2", "BM1", 100, 1),
                                       ("B1-E1", "E1", "BM1", 100, 1),
                                       ("B2-E2", "E2", "BM2", 99.8, 2)):
        tables["benchmarks"].append(dict(id=key, benchmark=mark, epoch=epoch, revision="R01",
                                         source="REF-"+key, elevation=height, **vertical))
        tables["heads"].append(dict(id=f"H{n}-{epoch}", borehole=f"BH0{n}", tube_id=f"P0{n}",
                                    epoch=epoch, benchmark_id=key, benchmark=mark, benchmark_revision="R01",
                                    offset=0.2, direction="up", head_id=f"H{n}", head_issue="A",
                                    source=f"TOP-{n}-{epoch}", **vertical))
    for index, n, epoch, hour, depth, level in ((1, 1, "E2", "08", 1.4, 98.8), (2, 1, "E2", "14", 1.5, 98.7),
                                                (3, 1, "E1", "08", 1.6, 98.6), (4, 2, "E2", "08", 1.0, 99)):
        date = "2026-07-10" if epoch == "E1" else "2026-07-20"
        common = dict(borehole=f"BH0{n}", tube_id=f"P0{n}", epoch=epoch, head_id=f"H{n}", head_issue="A",
                      observed_at=f"{date}T{hour}:00:00+07:00", observation_issue="A", **vertical)
        tables["observations"].append(dict(id=f"OBS-0{index}", head_ref=f"H{n}-{epoch}", depth=depth,
                                          direction="down", source=f"WT-{index}", **common))
        tables["foundation"].append(dict(id=f"F{index}", observation_id=f"OBS-0{index}", water_level=level,
                                        calculation_id=f"FND-0{index}", revision="M01", page=index, **common))
    return tables


def changed_benchmark():
    tables = water()
    tables["benchmarks"][0].update(elevation=100.010, revision="R02", source="REF-B1-E2-DC")
    tables["heads"][0].update(benchmark_revision="R02", source="TOP-1-E2-DC")
    return tables


def landscape():
    horizontal = dict(epoch="E2", xy_system="LOCAL-XY", axis_order="XY", unit="m", confirmed=True)
    route = dict(route_id="UT-1", route_revision="U02")
    return dict(
        epochs=epochs(),
        rules=[dict(id="CLR-01", source="SPEC-01#7", metric="horizontal", origin="center",
                    minimum=1.0, unit="m", confirmed=True)],
        routes=[dict(id="UT-1", revision="U02", source="UT-SURVEY-2", status="confirmed",
                     first_node="A", last_node="C", point_count=3, **horizontal)],
        vertices=[dict(id=key, sequence=n, x=x, y=y, **route, **horizontal)
                  for n, (key, x, y) in enumerate((("A", -2, 2), ("B", 0, 0), ("C", 10, 0)), start=1)],
        trees=[dict(id="T07", x=5, y=1.05, rule_id="CLR-01", source="T07-1", **route, **horizontal),
               dict(id="T08", x=11.2, y=0, rule_id="CLR-01", source="T08-1", **route, **horizontal)])


def cases():
    reference = water()
    invalid = deepcopy(reference)
    invalid["foundation"][0].update(revision="M02", water_level=98.4)
    revised = deepcopy(reference)
    revised["foundation"][0].update(revision="M03")
    measured = landscape()
    suspect = deepcopy(measured)
    suspect["trees"][0].update(y=0.85, source="T07-2")
    corrected = deepcopy(measured)
    corrected["trees"][0].update(y=1.1, source="T07-3")
    return {
        "R23": dict(key="OBS-01", fault="Bảng FND-01 tại M02 dùng 98,400 m cho lần đọc BH01 lúc 08 giờ.",
                    request="Chủ trì địa kỹ thuật và nhóm móng đối chiếu cao độ đầu ống và lần đọc OBS-01.",
                    change="Nhóm móng cấp M03 dẫn đúng OBS-01, giữ riêng lần đọc 14 giờ.",
                    base=(reference, {"summary.matched": 4, "data.observations.0.head_m": 100.2,
                                      "data.observations.0.water_m": 98.8}),
                    invalid=(invalid, {"summary.differences": 1, "data.observations.0.delta_m": 0.4,
                                       "data.observations.1.water_m": 98.7}),
                    revised=(revised, {"summary.matched": 4, "data.observations.0.delta_m": 0,
                                       "data.observations.0.received_revision": "M03"})),
        "R26": dict(key="T07", fault="T07 cách đoạn B–C 0,85 m theo trích đo T07-2, thiếu 0,15 m so với phiếu.",
                    request="Chủ trì cảnh quan và hạ tầng kiểm lại tâm cây T07, đoạn B–C và phiếu đo ngang.",
                    change="Đối chiếu trích đo đính chính T07-3 đã xác nhận, giữ nguyên T08 và hai đoạn tuyến.",
                    base=(measured, {"summary.matched": 2, "data.clearances.1.distance_m": 1.2}),
                    invalid=(suspect, {"summary.short": 1, "data.clearances.0.distance_m": 0.85,
                                       "data.clearances.0.shortfall_m": 0.15}),
                    revised=(corrected, {"summary.matched": 2, "data.clearances.0.distance_m": 1.1,
                                         "data.clearances.1.distance_m": 1.2})),
    }
