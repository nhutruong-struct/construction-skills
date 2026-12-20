"""Read-only CSI load allocation and run evidence checks. No solver or host access."""
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal, localcontext
from hashlib import sha256
import re

from servers.csi_tables import PROFILES, label, number, scaled
from servers.storage import check, encode, valid_id


_BASIS = ("product", "version", "project", "scope", "revision", "axis", "component", "sign",
          "step", "load_case", "combination", "unit")
_JOIN = ("model_id", "equipment_id", "level", "member_id", "element_id", "station",
         "axis", "component", "load_case")
_RECIPIENT = "Kỹ sư tính toán, chủ trì cơ điện và người kiểm độc lập"


def _has(row, fields):
    return all(label(row.get(k)) for k in fields)


def _shape(header, tables):
    check(isinstance(header, dict) and {"project", "scope", "as_of"} <= header.keys()
          and isinstance(header["as_of"], str) and date.fromisoformat(header["as_of"]).isoformat() == header["as_of"]
          and isinstance(tables, dict) and set(tables) == {"model", "equipment", "supports", "assignments", "runs"},
          "CSI_LOAD_PACKAGE")
    for values in tables.values():
        check(isinstance(values, list) and len(values) <= 2500, "CSI_LOAD_TABLE")
        ids = set()
        for row in values:
            check(isinstance(row, dict) and all(v is None or type(v) in (int, float, bool, str)
                                               for v in row.values()), "CSI_LOAD_ROW")
            valid_id(row.get("id"))
            check(row["id"] not in ids, "CSI_LOAD_ROW_ID")
            ids.add(row["id"])
    check(len(tables["model"]) == 1 and tables["equipment"], "CSI_LOAD_SCOPE")
    model = tables["model"][0]
    check(model.get("project") == header["project"] and model.get("scope") == header["scope"],
          "CSI_LOAD_SCOPE")
    return model


def _state(model, tables, as_of):
    if not (_has(model, [k for k in _BASIS if k != "sign"] + ["run_id", "confirmed_by", "exported_at"])
            and model["product"] in PROFILES and model["unit"] in ("kN", "N")
            and model["component"] in ("Fx", "Fy", "Fz") and type(model.get("sign")) is int
            and model["sign"] in (1, -1) and len(tables["runs"]) == 1):
        return "missing"
    run = tables["runs"][0]
    if (not _has(run, ("model_id", "confirmed_by", "assignments_sha256", "calculated_at"))
            or not re.fullmatch("[a-f0-9]{64}", run["assignments_sha256"])
            or run.get("status") != "completed" or type(run.get("sign")) is not int):
        return "missing"
    try:
        export = datetime.fromisoformat(model["exported_at"])
        calculated = datetime.fromisoformat(run["calculated_at"])
        if not (export.tzinfo and calculated.tzinfo and calculated <= export
                and export.date().isoformat() <= as_of):
            return "missing"
    except ValueError:
        return "missing"
    if run["model_id"] != model["id"] or any(run.get(k) != model[k] for k in _BASIS if k != "revision"):
        return "missing"
    digest = sha256(encode(sorted(tables["assignments"], key=lambda r: r["id"]))).hexdigest()
    if run["id"] != model["run_id"] or run.get("revision") != model["revision"] or run["assignments_sha256"] != digest:
        return "stale"
    return "current"


def _force(item):
    """The mechanical schedule declares a positive magnitude in the agreed direction."""
    if not _has(item, ("level", "source", "issue")):
        return None
    if item.get("quantity_kind") == "force":
        force = scaled(item.get("value"), item.get("unit"), "kN")
        if "kn_per_kg" in item:
            return None
    elif item.get("quantity_kind") == "mass" and item.get("unit") == "kg":
        mass, factor = number(item.get("value")), number(item.get("kn_per_kg"))
        if not (mass and factor and mass > 0 and factor > 0 and label(item.get("factor_source"))):
            return None
        force = mass * factor
    else:
        return None
    return force if force is not None and force > 0 else None


def _assignment(model, item, support, loads, positions):
    fields = (*_JOIN, *PROFILES[model["product"]][1])
    if (not _has(support, (*fields, "confirmed_by")) or len(loads) != 1
            or positions[_position(support)] != 1 or support["level"] != item["level"]
            or support.get("equipment_source") != item["source"] or support.get("equipment_issue") != item["issue"]
            or support["model_id"] != model["id"]
            or any(support[k] != model[k] for k in ("axis", "component", "load_case"))):
        return None
    load = loads[0]
    if any(load.get(k) != support[k] for k in fields) or load.get("unit") != model["unit"]:
        return None
    magnitude = scaled(load.get("value"), load["unit"], "kN")
    return None if magnitude is None else model["sign"] * magnitude


def _position(row):
    return tuple(row.get(k) for k in ("model_id", "member_id", "element_id", "station", "load_case", "component"))


def _float(n):
    return None if n is None else float(n)


def _review(header, tables):
    model = _shape(header, tables)
    state = _state(model, tables, header["as_of"])
    rows, matrix = [], []
    devices = {item["id"] for item in tables["equipment"]}
    supports, assignments, unlinked = defaultdict(list), defaultdict(list), defaultdict(list)
    for support in tables["supports"]:
        supports[support.get("equipment_id")].append(support)
    positions = Counter(_position(r) for r in tables["supports"])
    support_ids = {r["id"] for r in tables["supports"]}
    links = [["model", model["id"]], *[["runs", r["id"]] for r in tables["runs"]]]
    for key, items in supports.items():
        if key not in devices:
            for s in items:
                rows.append(dict(subject=s["id"], rule="orphan_support", outcome="unknown",
                                 detail="Gối chưa có mã thiết bị tương ứng.", recipient=_RECIPIENT,
                                 links=[["supports", s["id"]]]))
    for load in tables["assignments"]:
        assignments[load.get("support_id")].append(load)
        if load.get("support_id") not in support_ids:
            if load.get("equipment_id") in devices:
                unlinked[load["equipment_id"]].append(load["id"])
                continue
            rows.append(dict(subject=load["id"], rule="orphan_load", outcome="unknown",
                             detail="Dòng tải thiếu mã gối đã xác nhận.", recipient=_RECIPIENT,
                             links=[["assignments", load["id"]]]))
    for item in tables["equipment"]:
        key = item["id"]
        mounting = supports[key]
        expected = _force(item)
        shares = [number(s.get("share_pct")) for s in mounting]
        valid = (expected is not None and state != "missing" and bool(mounting)
                 and all(item.get(k) == model[k] for k in ("axis", "component", "load_case"))
                 and all(x is not None and 0 < x <= 100 for x in shares) and sum(shares) == 100)
        evidence = [*links, ["equipment", key]]
        differences, total = 0, Decimal()
        missing = not valid or bool(unlinked[key])
        evidence.extend(["assignments", row] for row in unlinked[key])
        for support, pct in zip(mounting, shares):
            source = assignments[support["id"]]
            evidence.append(["supports", support["id"]])
            evidence.extend(["assignments", row["id"]] for row in source)
            share = expected * pct / 100 if valid else None
            assigned = _assignment(model, item, support, source, positions) if valid else None
            delta = None if assigned is None else share - assigned
            if delta is None:
                missing = True
            else:
                total += assigned
                differences += delta != 0
            matrix.append(dict(equipment_id=key, level=item.get("level"), support_id=support["id"],
                               assignment_id=source[0]["id"] if len(source) == 1 else None,
                               expected_kn=_float(share), assigned_kn=_float(assigned), delta_kn=_float(delta),
                               share_pct=_float(pct), element_id=support.get("element_id"),
                               issue=item.get("issue"), load_case=support.get("load_case")))
        check(len(evidence) <= 500, "CSI_SPLIT_LOADS")
        outcome = "unknown" if missing else "fail" if differences else "pass"
        detail = {"unknown": "Kiểm lại phiếu tải, tỷ lệ, mã gối, vị trí, trục, dấu, đơn vị và lần tính.",
                  "fail": "Tải phân bổ theo phiếu khác bảng gán tại từng gối. Chưa dùng kết quả tính.",
                  "pass": "Đã khớp từng gối giữa phiếu thiết bị và bảng gán."}[outcome]
        rows.append(dict(subject=key, rule="equipment_load", outcome=outcome, detail=detail, links=evidence,
                         recipient=_RECIPIENT, level=item.get("level"), issue=item.get("issue"),
                         expected_kn=_float(expected), assigned_kn=None if missing else _float(total),
                         delta_kn=None if missing else _float(expected-total), changed_supports=differences))
    if state == "stale":
        refs = [*links, *[["assignments", load["id"]] for load in tables["assignments"]]]
        check(len(refs) <= 500, "CSI_SPLIT_LOADS")
        rows.append(dict(subject=model["id"], rule="stale_run", outcome="warning", links=refs,
                         recipient=_RECIPIENT,
                         detail="Bảng gán hoặc cấu hình đã đổi. Chờ biên nhận lần tính cùng nguồn."))
    outcomes = Counter(r["outcome"] for r in rows)
    summary = dict(matched=outcomes["pass"], differences=outcomes["fail"], unresolved=outcomes["unknown"],
                   stale=int(state == "stale"), results_ready=state == "current" and not (
                       outcomes["fail"] or outcomes["unknown"]))
    return dict(rows=rows, summary=summary, data=dict(
        supports=matrix, model_id=model["id"], revision=model.get("revision"), product=model.get("product"),
        version=model.get("version"), run_id=tables["runs"][0]["id"] if len(tables["runs"]) == 1 else None,
        run_state=state, axis=model.get("axis"), load_case=model.get("load_case"),
        combination=model.get("combination"), sign=model.get("sign"), unit=model.get("unit")))


def review(code, header, tables):
    check(code == "R27", "CSI_LOAD_PROFILE")
    with localcontext() as context:
        context.prec = 80
        return _review(header, tables)


def validate_export(config, source_sha256):
    """Strict run evidence on the equipment-aware branch of the flat table importer."""
    check(config.get("requires_load_check", True) is True and "load_evidence" in config,
          "CSI_MISSING_RUN_EVIDENCE")
    report = review("R27", dict(project=config.get("project"), scope=config["scope_id"],
                                as_of=config["exported_at"][:10]), config["load_evidence"])
    data = report["data"]
    check(report["summary"]["results_ready"], "CSI_RESULTS_NOT_CURRENT")
    check(all(config.get(k) == data[k] for k in ("product", "version", "model_id", "run_id"))
          and config["analysis_revision"] == data["revision"]
          and config["exported_at"] == config["load_evidence"]["model"][0]["exported_at"],
          "CSI_RUN_EVIDENCE_MISMATCH")
    check(config["load_evidence"]["runs"][0].get("output_sha256") == source_sha256, "CSI_RUN_TABLE_CHANGED")
