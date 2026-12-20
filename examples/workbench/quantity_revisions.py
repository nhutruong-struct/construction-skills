"""Fictional BOQ revisions and exact GUID grouping across quantity snapshots."""

from copy import deepcopy


def _tender():
    pipe = dict(boq_code="PIPE-A", package="XL-03", area="T08", item_code="DN100",
                spec="Ống thép DN100 SCH40", unit="m")
    other = dict(boq_code="VALVE-B", package="XL-03", area="T08", item_code="VALVE",
                 spec="Van cô lập", unit="ea")
    common = dict(pipe, unit_price_vnd=380000, confirmed=True)
    first = dict(common, id="ADD-01", revision="PL-01", replaces="BOQ-00", issued_on="2026-07-26",
                 quantity=265, record="PL-01#2")
    second = dict(common, id="ADD-02", revision="PL-02", replaces="PL-01", issued_on="2026-07-28",
                  quantity=270, record="PL-02#2")
    base = dict(
        boq=[dict(pipe, id="BASE-PIPE", revision="BOQ-00", issued_on="2026-07-24", quantity=240,
                  unit_price_vnd=380000, record="BOQ-00#2"),
             dict(other, id="BASE-VALVE", revision="BOQ-00", issued_on="2026-07-24", quantity=4,
                  unit_price_vnd=800000, record="BOQ-00#3")],
        addenda=[first, second], decisions=[],
        offers=[dict(pipe, id="CH-01", revision="PL-01", quantity=265, unit_price_vnd=380000,
                     supplier="NCC-01", record="CH-01#2", submitted_on="2026-07-26"),
                dict(pipe, id="CH-02", revision="PL-02", quantity=270, unit_price_vnd=380000,
                     supplier="NCC-01", record="CH-02#2", submitted_on="2026-07-29")],
    )
    competing = dict(second, id="ADD-02-ALT", revision="PL-02-ALT", quantity=268, record="PL-02-ALT#2")
    invalid = deepcopy(base)
    invalid["addenda"].append(competing)
    revised = deepcopy(invalid)
    revised["decisions"].append(dict(id="QD-01", **{k: pipe[k] for k in ("boq_code", "package", "area")},
                                     replaced_revision="PL-01", candidates=["PL-02", "PL-02-ALT"],
                                     selected_revision="PL-02", decided_on="2026-07-30",
                                     decided_by="Trưởng phòng đấu thầu", record="QD-01#2", confirmed=True))
    good = {"summary.verified_lines": 2, "rows.0.outcome": "pass", "rows.0.quantity": 270,
            "rows.0.from_base_vnd": 11400000, "rows.0.last_step_vnd": 1900000,
            "data.chains.PIPE-A.0.quantity": 240, "data.chains.PIPE-A.1.quantity": 265,
            "data.chains.PIPE-A.2.amount_vnd": 102600000, "data.procurement.0.quantity": 270}
    return dict(key="PIPE-A", fault="PL-02 và PL-02-ALT đều thay PL-01, chưa có quyết định ưu tiên.",
                request="Xin trưởng phòng đấu thầu xác nhận phụ lục thay PL-01 cho PIPE-A và nền BOQ gốc.",
                change="QD-01 xác nhận PL-02 là bản được chọn. PIPE-A từ 240 lên 265 rồi 270 m.",
                base=(base, good),
                invalid=(invalid, {"summary.verified_lines": 1, "summary.held_lines": 1, "rows.0.outcome": "unknown",
                                   "rows.0.quantity": None, "rows.1.outcome": "pass", "data.chains.PIPE-A.1.quantity": 265}),
                revised=(revised, {**good, "rows.0.selected_decisions.0": "QD-01"}))


def guid(n):
    return f"{n:022d}"


def _quantities():
    common = dict(model_id="IFC-DEMO", package="GOI-A", wbs="1.1", cost_code="KC", boq_code="CONC-A",
                  area="B4", unit="m3", measure="NetVolume")
    prior = [dict(common, id="Q-OLD", guid=guid(1), model_revision="R02", quantity=12, record="IFC-R02#12")]
    after = [dict(common, id=key, guid=guid(g), model_revision="R03", quantity=qty, record=f"IFC-R03#{g}")
             for key, g, qty in (("Q-NEW-A", 2, 5), ("Q-NEW-B", 3, 7), ("Q-NEW-C", 4, 2))]
    groups = [dict(common, id=ref, group_code=code, kind=kind, before_revision="R02", after_revision="R03",
                   before_ids=before, after_ids=new, prior_cutoff="2026-07-24", prior_complete=True,
                   unit_rate_vnd=2000000, rate_record="BOQ-CONC#2")
              for ref, code, kind, before, new in (("GR-SPLIT", "SPLIT-12", "split", ["Q-OLD"], ["Q-NEW-A", "Q-NEW-B"]),
                                                  ("GR-ADD", "ADD-02", "addition", [], ["Q-NEW-C"]))]
    mappings = [dict(common, id=f"MAP-{g['id']}", group_id=g["id"], before_revision="R02", after_revision="R03",
                     before_ids=list(g["before_ids"]), after_ids=list(g["after_ids"]), accepted_by="Chủ trì thiết kế",
                     record=f"MX-{g['id']}#2", confirmed=True) for g in groups]
    cert = {k: v for k, v in common.items() if k not in ("model_id", "measure")}
    certificates = [dict(cert, id="BB-K5", group_id="GR-SPLIT", before_revision="R02", record="BB-K5",
                         line_no="01", quantity=12, certified_on="2026-07-24", confirmed=True)]
    base = dict(before=prior, after=after, groups=groups, mappings=mappings, certificates=certificates)
    invalid, revised = deepcopy(base), deepcopy(base)
    invalid["mappings"].pop(0)
    revised["mappings"][0]["record"] = "MX-GR-SPLIT-B#2"
    good = {"summary.verified_groups": 2, "summary.verified_design_delta_m3": 2, "rows.0.verified_delta": 2,
            "rows.1.outcome": "pass", "rows.1.before_quantity": 12, "rows.1.after_quantity": 12,
            "rows.1.verified_delta": 0, "rows.1.prior_accepted_quantity": 12,
            "rows.1.current_accepted_quantity": None, "data.forecast_changes.0.delta_vnd": 4000000}
    return dict(key="SPLIT-12", fault="Hai GUID mới ghi 5 và 7 m³ nhưng chưa có xác nhận cùng thuộc nhóm 12 m³.",
                request="Xin chủ trì thiết kế bản xác nhận ánh xạ 12 m³ R02 vào đúng hai GUID R03.",
                change="Bảng MX-GR-SPLIT-B giữ 12 = 5 + 7. Nhóm độc lập tăng 2 m³, dự tính 4 triệu đồng.",
                base=(base, good),
                invalid=(invalid, {**good, "summary.verified_groups": 1, "rows.1.outcome": "unknown",
                                   "rows.1.verified_delta": None}),
                revised=(revised, good))


def cases():
    return {"R12": _tender(), "R14": _quantities()}
