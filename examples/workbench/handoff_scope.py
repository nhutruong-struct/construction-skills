"""Replay a delayed shipment and a changed survey benchmark through the Hub."""

from copy import deepcopy
from decimal import Decimal

from examples.workbench import ground_references, proof, supply_dates, survey_epochs
from examples.workbench.replay import invoke, one
from servers.storage import check


_ROLES = {
    "R11": ("vn-site-storekeeper", "stock_movement_review"),
    "R13": ("vn-procurement", "procurement_delivery_review"),
    "R21": ("vn-survey-engineer", "survey_point_compare"),
    "R22": ("vn-construction-surveyor", "survey_point_compare"),
    "R23": ("vn-geotechnical-engineer", "geo_water_level_review"),
}
_SKU = dict(po="PO-01", line="L01", item_code="PIPE-A", spec="DN100", unit="m", warehouse="K1")
_INDEPENDENT_SKU = dict(po="PO-09", line="L09", item_code="PIPE-X", spec="DN50", unit="m", warehouse="K2")
_NEED = "2026-07-20"
_READ = "2026-07-24"


def _review(code, tag, tables, *, as_of="2026-07-31"):
    role, tool = _ROLES[code]
    prefix = tag + "-" + code.lower()
    manifest = prefix + "-manifest"
    header = dict(profile=f"review-{code.lower()}-v1", role_id=role, project="DEMO", scope="B", revision="A",
                  as_of=as_of, mode="sample", sources={})
    assets = {manifest: header}
    for name, rows in sorted(tables.items()):
        asset = f"{prefix}-{name}"
        payload = dict(project=header["project"], scope=header["scope"], revision="A", table=name, rows=rows)
        assets[asset] = payload
        header["sources"][name] = dict(asset_id=asset, revision="A", sha256=proof.digest(payload), authorized=True)
    doc = invoke(dict(tool=tool, args=dict(source_id=manifest), assets=assets))
    refs = doc["trace"]["sources"]
    check(len(refs) == len(assets) and all(r["id"] in assets and r["sha256"] == proof.digest(assets[r["id"]]) for r in refs),
          "HANDOFF_SCOPE_TRACE")
    return doc


def _source(doc, table):
    entries = [r for r in doc["trace"]["sources"] if r["id"].endswith("-" + table)]
    entry = one(entries, kind="json")
    return dict(id=entry["id"], sha256=entry["sha256"])


def _fields(row, result, keys):
    return all(row[k] == result[k] for k in keys)


def _order(sku, qty):
    ref = sku["po"] + "-" + sku["line"]
    return dict(sku, id=ref, ref=ref, date="2026-07-01", quantity=qty, require_weighing=False, confirmed=True)


def _stock_ledger(late, *, wrong_lot=False):
    # Seller promises and these signed register entries are separate evidence in the exercise.
    entries = (
        (_SKU, "D1", "LOT-D1", "2026-07-14", "2026-07-14", 50, 0, 0, "01"),
        (_SKU, "D2", "LOT-D2", "2026-07-21" if late else "2026-07-18",
         "2026-07-22" if late else "2026-07-19", 30, 2, 1, "02"),
        (_INDEPENDENT_SKU, "DX", "LOT-X", "2026-07-10", "2026-07-10", 10, 0, 0, "09"),
    )
    ledger = dict(orders=[_order(_SKU, 80), _order(_INDEPENDENT_SKU, 10)], deliveries=[], receipts=[],
                  returns=[], weighing=[])
    for sku, batch, lot, gate_date, receipt_date, qty, held, reserved, seq in entries:
        gate = "G-" + seq
        receipt = "GR-" + seq
        links = dict(sku, batch=batch, lot_id=lot, gate=gate, confirmed=True)
        ledger["deliveries"].append(dict(links, id=batch, ref=gate, date=gate_date, quantity=qty, compensates=None))
        ledger["receipts"].append(dict(links, id=receipt, ref=receipt + "/01", receipt=receipt, receipt_line="01",
                                       delivery_id=batch, date=receipt_date, quantity=qty, held=held, reserved=reserved))
    if wrong_lot:
        one(ledger["receipts"], id="GR-02")["lot_id"] = "UNRELATED"
    return ledger


def _at_day(ledger, day):
    return {k: [row for row in rows if row["date"] <= day] for k, rows in ledger.items()}


def _delivery_phase(late, *, wrong_lot=False):
    tag = "l02-after" if late else "l02-before"
    plan = supply_dates.cases()["R13"]["revised"][0]
    promise = one(plan["deliveries"], id="D2")
    if late:
        promise.update(date="2026-07-21", ref="GH-D2-C")
    schedule = _review("R13", tag, plan)
    pool = one(schedule["data"]["sources"], origin="deliveries", source_id="D2")
    need = one(schedule["data"]["allocations"], front="B5")
    basic = one(schedule["data"]["allocations"], front="B4")
    other = one(schedule["data"]["allocations"], front="C1")
    keys = (*_SKU, "batch", "lot_id")
    check(_fields(promise, pool, keys) and pool["date"] == promise["date"] and _fields(need, promise, _SKU),
          "HANDOFF_SCOPE_ORDER")
    # 60 m from stock plus 50 m D1 serves 100 m at B4, leaving 10 m for B5.
    planned_by_need = 10 + (30 if promise["date"] <= _NEED else 0)
    check((basic["covered"], other["covered"], need["quantity"], need["need_date"], need["covered"], need["shortage"])
          == (100, 10, 80, _NEED, planned_by_need, 80-planned_by_need), "HANDOFF_SCOPE_PLAN_CONTROL")
    check(sum(a["quantity"] for a in need["used"]) == planned_by_need
          and all(s["date"] <= _NEED for s in need["used"]), "HANDOFF_SCOPE_PLAN_DATES")

    ledger = _stock_ledger(late, wrong_lot=wrong_lot)
    reached = _review("R11", tag + "-deadline", _at_day(ledger, _NEED), as_of=_NEED)
    received = _review("R11", tag + "-snapshot", _at_day(ledger, _READ), as_of=_READ)
    check(all(one(d["data"]["receipts"], receipt="GR-09")["available"] == 10 for d in (reached, received)),
          "HANDOFF_SCOPE_OTHER_ORDER")
    actual = [row for row in received["data"]["receipts"] if row["receipt"] == "GR-02"]
    check(len(actual) == 1 and _fields(actual[0], pool, keys), "HANDOFF_SCOPE_RECEIPT")
    receipt = actual[0]
    gate = one(received["data"]["batches"], batch="D2", po="PO-01", line="L01")
    book = one(ledger["receipts"], id="GR-02")
    check(gate["verified"] and _fields(gate, receipt, (*keys, "gate")) and gate["date"] == promise["date"]
          and gate["date"] < receipt["date"] == book["date"] and receipt["receipt_line"] == "01"
          and _fields(receipt, book, ("quantity", "held", "reserved")), "HANDOFF_SCOPE_DATE_OR_RECEIPT")
    actual_available = book["quantity"]-book["held"]-book["reserved"]
    check(receipt["quantity"] == 30 and receipt["available"] == actual_available == 27, "HANDOFF_SCOPE_NET_RECEIPT")
    by_need = [row for row in reached["data"]["receipts"] if row["receipt"] == "GR-02"]
    expected_by_need = actual_available if book["date"] <= _NEED else 0
    got = sum(row["available"] for row in by_need)
    check(got == expected_by_need and all(_fields(row, receipt, (*keys, "receipt_line", "date")) for row in by_need),
          "HANDOFF_SCOPE_CUTOFF")
    batch_receipt = one(reached["data"]["receipts"], receipt="GR-01")
    check(batch_receipt["available"] == 50 and batch_receipt["date"] == "2026-07-14", "HANDOFF_SCOPE_D1")
    return dict(arrival=pool["date"], receipt_date=receipt["date"], planned_shortage=need["shortage"],
                receipt_by_need=30 if by_need else 0, available_by_need=got, actual_shortage=80-10-got,
                receipt_total=receipt["quantity"], available_total=receipt["available"],
                sources=[_source(schedule, "deliveries"), _source(reached, "receipts"), _source(received, "receipts")])


def _delivery_route():
    before, after = _delivery_phase(False), _delivery_phase(True)
    check((before["actual_shortage"], after["actual_shortage"]) == (43, 70), "HANDOFF_SCOPE_STORE_CONTROL")
    return dict(sender="R13", recipient="R11", name="Lùi một đợt giao ống", en="One pipe shipment moves past its need date",
                changed={"D2_arrival": [before["arrival"], after["arrival"]],
                         "GR02_received_on": [before["receipt_date"], after["receipt_date"]],
                         "D2_received_at_need_m": [before["receipt_by_need"], after["receipt_by_need"]],
                         "D2_available_at_need_m": [before["available_by_need"], after["available_by_need"]],
                         "B5_planned_shortage_m": [before["planned_shortage"], after["planned_shortage"]],
                         "B5_shortage_with_receipts_m": [before["actual_shortage"], after["actual_shortage"]]},
                unchanged=dict(B4_covered_m=100, C1_covered_m=10, D1_available_m=50, D2_received_at_24jul_m=30,
                               D2_available_at_24jul_m=27),
                checks=dict(order_and_lot=True, gate_separate_from_receipt=True, need_date_respected=True,
                            verified_warehouse_balance=True, independent_order=True),
                sources=before["sources"] + after["sources"],
                detail="Kế hoạch và thủ kho đối chiếu riêng lịch GH-D2-C, phiếu cổng G-02 và phiếu GR-02/01."
                       " Hai mũi giữ hạn B4 15/07, B5 20/07.")


def _manual_level(marker, reading, design):
    m = Decimal(str(marker["height_m"]))
    z = m + Decimal(str(reading["height_difference"]))
    return z, (z-Decimal(str(design["z"]))) * 1000


def _survey_inputs(changed):
    if changed:
        return survey_epochs.changed_benchmark()
    return {name: spec["revised"][0] for name, spec in survey_epochs.cases().items()}


def _survey_results(tag, changed):
    records = _survey_inputs(changed)
    route_doc = _review("R21", tag, records["R21"])
    points_doc = _review("R22", tag, records["R22"])
    mark = one(route_doc["data"]["benchmarks"], id="BM1-E2")
    mark_for_points = one(points_doc["data"]["benchmarks"], id="BM1-E2")
    check(mark == mark_for_points and mark["revision"] == ("B" if changed else "A"), "HANDOFF_SCOPE_SURVEY_BENCHMARK")
    reading_total = sum(Decimal(str(r["back"]))-Decimal(str(r["fore"]))
                        for r in records["R21"]["readings"] if r["subject"] == "L1" and r["epoch"] == "E2")
    end = one(route_doc["data"]["benchmarks"], id="BM2-E2")
    target = Decimal(str(end["height_m"])) - Decimal(str(mark["height_m"]))
    route = one(route_doc["rows"], subject="L1", epoch="E2")
    check(Decimal(str(route["expected_m"])) == target and Decimal(str(route["measured_m"])) == reading_total == Decimal("1.002")
          and route["closure_mm"] == (reading_total-target)*1000 == (12 if changed else 2)
          and route["outcome"] == ("fail" if changed else "pass") and route["limit_mm"] == 4,
          "HANDOFF_SCOPE_CLOSURE")
    check(one(route_doc["rows"], subject="L2", epoch="E1")["closure_mm"] == 3, "HANDOFF_SCOPE_OLD_ROUTE")
    row = one(points_doc["rows"], subject="P7", epoch="E2")
    design = one(records["R22"]["design"], id="P7")
    raw = one(records["R22"]["observations"], subject="P7", epoch="E2")
    height, delta = _manual_level(mark, raw, design)
    check(Decimal(str(row["z_m"])) == height and row["dz_mm"] == delta == (11 if changed else 1)
          and (row["dx_mm"], row["dy_mm"], row["previous"]["dz_mm"]) == (3, -2, 2), "HANDOFF_SCOPE_P7")
    same = one(points_doc["rows"], subject="007", epoch="E2")
    check(same["dz_mm"] == 1 and same["benchmark"] == "BM2"
          and one(points_doc["rows"], subject="7", epoch="E2")["ref"] != same["ref"], "HANDOFF_SCOPE_OTHER_POINT")
    impact = points_doc["data"]["impact"]
    check(impact["points"] == (["P7"] if changed else []) and impact["dossiers"] == (["BB-P7"] if changed else []),
          "HANDOFF_SCOPE_IMPACT")
    return route_doc, points_doc, mark, dict(closure=route["closure_mm"], dz=row["dz_mm"], impact=impact["dossiers"])


def _water_inputs(survey, mark, changed, *, wrong_revision=False):
    tables = ground_references.water()
    # The survey uses an A/B issue, while the geological register uses R01/R02.
    # Match each reference ID and epoch before using the reviewed height.
    for source_id, destination_id in (("BM1-E1", "B1-E1"), ("BM1-E2", "B1-E2"), ("BM2-E2", "B2-E2")):
        sender = one(survey["data"]["benchmarks"], id=source_id)
        destination = one(tables["benchmarks"], id=destination_id)
        epoch = one(tables["epochs"], id=destination["epoch"])
        check(_fields(sender, destination, ("benchmark", "epoch", "unit")) and sender["date"] == epoch["day"]
              and sender["vertical"] == destination["height_system"] == epoch["height_system"], "HANDOFF_SCOPE_DATUM_IDENTITY")
        rev = {"A": "R01", "B": "R02"}[sender["revision"]]
        check(rev == ("R02" if changed and source_id == mark["id"] else "R01"), "HANDOFF_SCOPE_DATUM_REVISION")
        destination.update(elevation=sender["height_m"], revision=rev, source="BIND-MC-1/" + sender["ref"])
        heads = [r for r in tables["heads"] if r["benchmark_id"] == destination_id]
        check(len(heads) == 1 and heads[0]["benchmark_revision"] == "R01", "HANDOFF_SCOPE_DATUM_RECEIVER")
        heads[0].update(benchmark_revision="R01" if wrong_revision and source_id == mark["id"] else rev)
    # Independently recorded depth at the stable BH02 reads 2.200 m below a 101.200 m head.
    one(tables["observations"], id="OBS-04")["depth"] = 2.2
    return tables


def _water_phase(changed, *, wrong_revision=False):
    tag = "l03-after" if changed else "l03-before"
    survey, points, mark, values = _survey_results(tag, changed)
    tables = _water_inputs(survey, mark, changed, wrong_revision=wrong_revision)
    review = _review("R23", tag, tables)
    expected = [Decimal("98.810"), Decimal("98.710")] if changed else [Decimal("98.800"), Decimal("98.700")]
    for i, (key, hour) in enumerate((("OBS-01", "08"), ("OBS-02", "14"))):
        record = one(tables["observations"], id=key)
        row = one(review["rows"], subject=key, epoch="E2", borehole="BH01", tube_id="P01")
        exact = Decimal(str(mark["height_m"])) + Decimal("0.200") - Decimal(str(record["depth"]))
        check(row["water_m"] is not None and exact == Decimal(str(row["water_m"])) == expected[i]
              and row["observed_at"] == f"2026-07-20T{hour}:00:00+07:00", "HANDOFF_SCOPE_WATER_RECALCULATED")
        check(Decimal(str(row["delta_m"])) == (Decimal("0.010") if changed else 0)
              and row["outcome"] == ("fail" if changed else "pass"), "HANDOFF_SCOPE_STALE_FOUNDATION")
    independent = [("OBS-03", "E1", "BH01", 98.6), ("OBS-04", "E2", "BH02", 99)]
    for key, epoch, borehole, height in independent:
        test = one(review["rows"], subject=key, epoch=epoch, borehole=borehole)
        check(test["water_m"] == height and test["delta_m"] == 0 and test["outcome"] == "pass", "HANDOFF_SCOPE_STABLE_WATER")
    exposed = review["data"]["affected_calculations"]
    check(exposed == (["FND-01", "FND-02"] if changed else []), "HANDOFF_SCOPE_WRONG_CALCULATIONS")
    refs = [_source(survey, "benchmarks"), _source(points, "observations"), _source(review, "benchmarks"),
            _source(review, "observations")]
    if changed:
        repaired = deepcopy(tables)
        # The recipient issues independent revised levels, keeping both readings and the other two rows.
        for key, height in zip(("F1", "F2"), (98.81, 98.71), strict=True):
            one(repaired["foundation"], id=key).update(revision="M02", water_level=height)
        accepted = _review("R23", tag + "-foundation", repaired)
        check(accepted["summary"]["matched"] == 4 and not accepted["data"]["affected_calculations"]
              and all(one(accepted["rows"], subject=key)["water_m"] == v for key, v in
                      (("OBS-01", 98.81), ("OBS-02", 98.71), ("OBS-03", 98.6), ("OBS-04", 99))),
              "HANDOFF_SCOPE_FOUNDATION_RECEIPT")
        refs.append(_source(accepted, "foundation"))
    return dict(values, benchmark=mark["height_m"], water=[float(v) for v in expected], affected=exposed, sources=refs)


def _water_route():
    a, b = _water_phase(False), _water_phase(True)
    return dict(sender="R21", recipient="R23", name="Đổi mốc cao độ trong hai đợt đo",
                en="A revised benchmark changes the second survey epoch",
                changed={"BM1_E2_height_m": [a["benchmark"], b["benchmark"]], "L1_closure_mm": [a["closure"], b["closure"]],
                         "P7_E2_dz_mm": [a["dz"], b["dz"]], "BH01_E2_08_water_m": [a["water"][0], b["water"][0]],
                         "BH01_E2_14_water_m": [a["water"][1], b["water"][1]],
                         "affected_foundation_calculations": [len(a["affected"]), len(b["affected"])]},
                unchanged=dict(P7_E1_dz_mm=2, P7_E2_dx_mm=3, P7_E2_dy_mm=-2, L2_E1_closure_mm=3,
                               point_007_E2_dz_mm=1, BH01_E1_water_m=98.6, BH02_E2_water_m=99),
                checks=dict(two_epochs_retained=True, independent_observations=True, receiver_recalculated=True,
                            foundation_revision_confirmed=True, survey_dossier_scope=True),
                sources=a["sources"] + b["sources"],
                detail="R22 cùng kiểm BM1-E2 và BB-P7. R23 ghép riêng FND-01, FND-02 với BH01 theo giờ đọc."
                       " Nhóm móng đã đối chiếu lại hai dòng trên bản M02 của bài thử.")


def run():
    return {"L02": _delivery_route(), "L03": _water_route()}
