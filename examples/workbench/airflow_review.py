"""Synthetic R28 assignment and a real two-review replay in a fresh local Hub."""
from copy import deepcopy
from hashlib import sha256

from servers.storage import check, encode


CONNECTION = "mep_connection_reconcile"
AIRFLOW = "mep_airflow_reconcile"


def _terminals(changed):
    issue = "B" if changed else "A"
    flow = 100 if changed else 95
    for point, machine, level, system, sheet, rev, value in (
        ("D01", "EQ-01", "L1", "SA1", "M-101", issue, flow),
        ("D02", "EQ-01", "L1", "SA1", "M-101", issue, flow),
        ("D03", "EQ-02", "L2", "SA2", "M-201", "A", 50),
    ):
        yield dict(system=system, equipment=machine, point=point, level=level, branch="B-" + system,
                   mode="NORMAL", issue=rev, direction="supply", sheet=sheet, element="UID-" + point, flow=value)


def connection_case(stage="revised"):
    check(stage in ("base", "invalid", "revised"), "AIRFLOW_STAGE")
    changed = stage != "base"
    issue = "B" if changed else "A"
    registers = dict(schematic=[], schedule=[], model_extract=[], unit_rules=[
        dict(parameter="flow", source="QT-01", unit="L/s", confirmed=True, tolerance=0)])
    for t in _terminals(changed):
        common = {k: t[k] for k in ("system", "equipment", "point", "direction", "issue")}
        common.update(parameter="flow", location=t["level"])
        registers["schematic"].append(dict(common, sheet=t["sheet"], value=t["flow"], unit="L/s"))
        registers["schedule"].append(dict(common, value=t["flow"] * 36 // 10, unit="m³/h"))
        registers["model_extract"].append(dict(common, element_id=t["element"], value=t["flow"], unit="L/s"))
    args, assets = {}, {}
    for table, rows in registers.items():
        key = "r28-" + table + "-" + issue
        args[table + "_id"] = key
        assets[key] = dict(project="DEMO", scope="B", revision=issue, rows=rows)
    return dict(tool=CONNECTION, args=args, assets=assets, expect=dict(matched=3, open_items=0))


def _links(doc):
    return [dict(r, id=f"MC-{i}") for i, r in enumerate(doc["rows"], 1)]


def _tables(stage):
    from examples.workbench.trial import Samples
    from servers import design_coordination, reviews

    packet = connection_case(stage)
    summary = design_coordination.review(CONNECTION, packet["args"], reviews.Sources(Samples(packet["assets"])))
    tables = dict(design=[], readings=[], tolerances=[], connections=_links(summary))
    for item in _terminals(stage != "base"):
        point, level = item["point"], item["level"]
        changed = item["issue"] == "B"
        ref = "TOL-" + level
        tables["design"].append(dict(item, id=point, tolerance_id=ref, unit="L/s",
                                     date="2026-07-22" if changed else "2026-07-01"))
        if point in ("D01", "D03"):
            basis = {k: item[k] for k in ("system", "equipment", "level", "issue", "mode")}
            tables["tolerances"].append(dict(basis, id=ref, ref="TAB-" + level + "-" + item["issue"],
                                             date="2026-07-23" if changed else "2026-07-02",
                                             confirmed=True, limit=5, unit="L/s"))
        measured = {k: v for k, v in item.items() if k not in ("sheet", "element", "flow")}
        if point == "D01" and stage == "invalid":
            measured.pop("mode")
        as_hourly = point == "D02"
        ticket = "TAB-" + level + "-" + ("02" if changed else "01")
        tables["readings"].append(dict(measured, id="TEST-" + point, design_id=point, ticket=ticket, line=point[1:],
                                       instrument="MTR-" + level, date="2026-07-24" if changed else "2026-07-05",
                                       flow=item["flow"] * 36 // 10 if as_hourly else item["flow"],
                                       unit="m³/h" if as_hourly else "L/s"))
    return tables


def cases():
    return {"R28": dict(
        key="D01",
        fault="Phiếu TAB-L1-02 dòng 01 thiếu chế độ đo sau khi thay EQ-01 tầng L1. Nhánh SA1 chưa đủ số.",
        request="Xin QA/QC cơ điện đối chiếu bản gốc TAB-L1-02, bổ sung chế độ, máy đo và lần sửa tại D01.",
        change="Bản bổ sung xác nhận NORMAL cho D01 đúng thiết kế B. Cộng lại hai điểm 100 L/s của EQ-01.",
        base=(_tables("base"), {"summary.matched": 3, "summary.held": 0, "rows.0.outcome": "pass",
                                "data.branches.0.measured_lps": 190, "data.branches.1.measured_lps": 50}),
        invalid=(_tables("invalid"), {"summary.matched": 2, "summary.held": 1, "rows.0.outcome": "unknown",
                                      "data.branches.0.compared": 1, "data.branches.1.measured_lps": 50}),
        revised=(_tables("revised"), {"summary.matched": 3, "summary.held": 0, "rows.0.outcome": "pass",
                                      "data.branches.0.measured_lps": 200, "data.branches.1.measured_lps": 50}))}


def _replace(packet, table, rows):
    header = packet["assets"][packet["args"]["source_id"]]
    ref = header["sources"][table]
    asset = packet["assets"][ref["asset_id"]]
    asset["rows"] = rows
    ref["sha256"] = sha256(encode(asset)).hexdigest()


def _invoke(ctx, case):
    from examples.workbench import trial
    from servers import runtime

    packet = trial.packet(case["tool"], case)
    trial.import_packet(ctx, packet)
    receipt = runtime.run(ctx, case["tool"], case["args"])
    key = receipt["result_id"]
    doc = ctx.json(key)
    trace = doc["trace"]
    check(trace["tool"] == case["tool"] and trace["inputs_sha256"] == sha256(encode(case["args"])).hexdigest()
          and {r["id"]: r["sha256"] for r in trace["sources"]} ==
              {k: sha256(encode(v)).hexdigest() for k, v in case["assets"].items()}, "AIRFLOW_TRACE")
    return key, doc


def run(stage="revised", *, offset=False):
    """Pass the stored rows of mep_connection_reconcile to mep_airflow_reconcile."""
    from examples.workbench import extended, practice

    check(not offset or stage == "revised", "AIRFLOW_EXPECTED_REVISED")
    source = connection_case(stage)
    packet = practice.case("R28", stage)
    check(packet["tool"] == AIRFLOW, "AIRFLOW_PROFILE")
    ctx = extended.Scratch("read_only")
    try:
        connection_id, connection = _invoke(ctx, source)
        rows = _links(connection)
        for row in rows:
            row.update(result_id=connection_id, result_sha256=ctx.revision(connection_id))
        _replace(packet, "connections", rows)
        header = packet["assets"][packet["args"]["source_id"]]
        if offset:
            measurements = deepcopy(packet["assets"][header["sources"]["readings"]["asset_id"]]["rows"])
            measurements[0].update(flow=94, ticket="TAB-L1-03")
            measurements[1].update(flow=381.6, ticket="TAB-L1-03")
            _replace(packet, "readings", measurements)
        airflow_id, airflow = _invoke(ctx, packet)
        actual = ctx.json(header["sources"]["connections"]["asset_id"])["rows"]
        check(actual == rows and all(r["result_sha256"] == ctx.revision(r["result_id"]) for r in actual),
              "AIRFLOW_CONNECTION_SOURCE")
        return dict(connection_id=connection_id, airflow_id=airflow_id, connection=connection, airflow=airflow,
                    connection_rows=actual)
    finally:
        ctx.connection.close()
