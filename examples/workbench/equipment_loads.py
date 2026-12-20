"""Illustrative mechanical schedules and signed loads, not native CSI tables."""
from hashlib import sha256

from servers.storage import encode


def receipt(model, loads):
    # The sample run log refers to the exact set of load rows present at that run.
    digest = sha256(encode(sorted(loads, key=lambda r: r["id"]))).hexdigest()
    return dict(id="run-" + model["revision"], model_id=model["id"], status="completed",
                calculated_at="2026-07-" + model["revision"][1:] + "T08:00:00+07:00",
                confirmed_by="KS-02", assignments_sha256=digest,
                **{k: v for k, v in model.items() if k not in ("id", "run_id", "confirmed_by", "exported_at")})


def sources(stage="base", product="ETABS"):
    """The MEP revision changes first. Next the loads change, then the run receipt."""
    assert stage in ("base", "invalid", "pending", "revised")
    updated = stage in ("pending", "revised")
    revision = "K05" if updated else "K04"
    model = dict(id=product+"-B", product=product, version="demo-01", revision=revision,
                 run_id="run-"+revision, project="DEMO",
                 scope="B", exported_at="2026-07-"+revision[1:]+"T09:00:00+07:00", axis="Global",
                 component="Fz", sign=1, step="static", load_case="EQ-D", combination="U01",
                 unit="kN", confirmed_by="KS-01")
    equipment = [dict(id="EQ-01", level="L1", source="MEP-11", issue="M01" if stage == "base" else "M02",
                      quantity_kind="force", value=10 if stage == "base" else 13.2, unit="kN",
                      axis="Global", component="Fz", load_case="EQ-D"),
                 dict(id="EQ-02", level="L2", source="MEP-12", issue="M01",
                      quantity_kind="force", value=8, unit="kN", axis="Global", component="Fz", load_case="EQ-D")]
    supports, loads = [], []
    for key, floor, ratio, load in (("11", 1, 60, 7.92 if updated else 6),
                                    ("12", 1, 40, 5.28 if updated else 4), ("21", 2, 100, 8)):
        location = {"ETABS": dict(grid="B/"+key),
                    "SAFE": dict(grid="B/"+key, point="P"+key),
                    "SAP2000": dict(node_i="I"+key, node_j="J"+key),
                    "CSiBridge": dict(alignment="BR-01", span="N"+str(floor), stage="ST-01")}[product]
        common = dict(equipment_id=f"EQ-0{floor}", level=f"L{floor}", model_id=model["id"],
                      member_id="M"+key, element_id="E"+key, axis=model["axis"], component=model["component"],
                      load_case=model["load_case"], station="0+"+key+"0", **location)
        supports.append(dict(id="S"+key, confirmed_by="MEP-KC-01", share_pct=ratio,
                             equipment_source=equipment[floor-1]["source"],
                             equipment_issue=equipment[floor-1]["issue"], **common))
        loads.append(dict(id="L"+key, support_id="S"+key, value=load, unit="kN", **common))
    run = sources("base", product)["runs"][0] if stage == "pending" else receipt(model, loads)
    return dict(model=[model], equipment=equipment, supports=supports, assignments=loads, runs=[run])


def cases():
    return {"R27": dict(
        key="EQ-01",
        fault="Phiếu M02 của EQ-01 tại L1 đã lên 13,2 kN nhưng bảng gán K04 vẫn là 6 và 4 kN.",
        request="Chủ trì cơ điện và kỹ sư tính toán xác minh tỷ lệ tại S11, S12 và giao bảng gán cùng lần tính mới.",
        change="Gán 7,92 và 5,28 kN trong bản trích K05 với biên nhận đã cập nhật. Giữ nguyên EQ-02 tại L2.",
        base=(sources(), {"summary.matched": 2, "summary.differences": 0, "summary.results_ready": True,
                          "data.supports.0.expected_kn": 6, "data.supports.2.delta_kn": 0}),
        invalid=(sources("invalid"), {"summary.differences": 1, "summary.matched": 1,
                                      "summary.results_ready": False, "data.supports.0.delta_kn": 1.92,
                                      "data.supports.1.delta_kn": 1.28, "data.supports.2.delta_kn": 0}),
        revised=(sources("revised"), {"summary.matched": 2, "summary.differences": 0,
                                      "summary.results_ready": True, "data.supports.0.assigned_kn": 7.92,
                                      "data.supports.1.assigned_kn": 5.28, "data.supports.2.delta_kn": 0}))}
