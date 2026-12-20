"""Tabulate engineer-supplied systems and evidence. No structural sizing, checks or ranking."""
from servers.site_design_data import groups, number, references, registers, single, text, yes
from servers.storage import check


def _labels(values):
    return (isinstance(values, list) and 0 < len(values) <= 100 and all(text(v) for v in values)
            and len(values) == len(set(values)))


def _span(row, expected):
    span = number(row.get("length"))
    if (not row or row["_rev"] != expected or not text(row.get("source"))
            or not text(row.get("axis_a")) or not text(row.get("axis_b"))
            or row["axis_a"] == row["axis_b"] or span is None or span <= 0 or row.get("unit") not in ("m", "mm")):
        return None
    return float(span if row["unit"] == "m" else span / 1000)


def _load(row, expected):
    return (row.get("_rev") == expected and number(row.get("value")) is not None
            and row.get("unit") in ("kN", "kN/m", "kN/m²") and text(row.get("source"))
            and text(row.get("direction")) and yes(row.get("confirmed")))


def structural_options(args, ctx):
    data = registers(args, ctx, ("grid", "basis", "loads"))
    check(0 < len(data["basis"]) <= 100, "COORDINATION_BASIS")
    systems = groups(data["basis"], "option_id")
    spans = groups(data["grid"], "span_id")
    loads = groups(data["loads"], "span_id", "load_case")
    options, notes = [], []
    cells = 0
    for (code,), records in systems.items():
        basis = single(records)
        missing, comparison = [], []
        if (not yes(basis.get("approved")) or not all(text(basis.get(k))
                for k in ("approved_by", "source", "system", "material", "grid_revision", "loads_revision"))
                or not all(_labels(basis.get(k)) for k in ("span_ids", "load_cases", "assumptions", "not_checked"))):
            missing.append("Thiếu căn cứ đã duyệt, giả thiết, phạm vi hoặc trùng mã phương án")
        else:
            cells += len(basis["span_ids"]) * len(basis["load_cases"])
            check(cells <= 10000, "COORDINATION_SPLIT_COMPARISON")
            for span in basis["span_ids"]:
                grid = spans.get((span,), [])
                row = single(grid)
                length = _span(row, basis["grid_revision"])
                if length is None:
                    missing.append(f"{span} · Kiểm lưới trục, nhịp, đơn vị hoặc lần sửa")
                entries = []
                for case in basis["load_cases"]:
                    candidates = loads.get((span, case), [])
                    value = single(candidates)
                    if not _load(value, basis["loads_revision"]):
                        missing.append(f"{span}/{case} · Thiếu hoặc trùng tải, sai đơn vị hay lần sửa")
                    else:
                        entries.append(dict(load_case=case, value=value["value"], unit=value["unit"],
                                            direction=value["direction"], source=value["source"], ref=value["_ref"]))
                comparison.append(dict(span_id=span, axis_a=row.get("axis_a"), axis_b=row.get("axis_b"),
                                       span_m=length, source=references(grid), loads=entries))
        options.append(dict(option_id=code, system=basis.get("system"), material=basis.get("material"),
                            source=references(records), comparison=comparison, missing=missing,
                            status="hold" if missing else "engineer_review"))
        detail = (missing[0] if missing else "Đã ghép nhịp và tải theo phạm vi được giao")
        notes.append(dict(subject=code, rule="structural_inputs", outcome="unknown" if missing else "info",
                          detail=detail + ". Chủ trì kết cấu chọn phương án để phân tích riêng."))
    trace = {k: dict(asset_id=v, sha256=ctx.inspect(v)["sha256"]) for k, v in args.items()}
    assumptions = dict(**data, documents=trace,
                       limits="Bảng nguồn nhịp và tải. Chưa tính nội lực, kiểm khả năng chịu lực hoặc chọn phương án.")
    assumptions_id = ctx.put("json", assumptions)
    return dict(options_id=ctx.put("json", dict(options=options, assumptions_id=assumptions_id)),
                assumptions_id=assumptions_id, report_id=ctx.report(notes))
