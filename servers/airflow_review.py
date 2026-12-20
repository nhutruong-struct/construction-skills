"""R28 · Cross-check air-terminal readings with the documented design and connection extract."""
from collections import Counter, defaultdict
from datetime import date
from fractions import Fraction
from math import isfinite
import re

from servers.storage import check, valid_id


_OWNER = "Chủ trì thông gió và QA/QC cơ điện"
_BRANCH = ("system", "equipment", "level", "branch", "direction", "issue", "mode")
_POINT = ("system", "equipment", "point", "level")
_MEASUREMENT = _BRANCH + ("point",)
_MATCH = ("system", "equipment", "level", "issue", "mode")


def _text(value):
    return type(value) is str and 0 < len(value) <= 128 and value.isprintable() and value == value.strip()


def _key(row, fields):
    values = tuple(row.get(k) for k in fields)
    return values if all(map(_text, values)) else None


def _day(value):
    try:
        return _text(value) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _flow(value, unit):
    if (type(value) not in (float, int) or not 0 <= value <= 10**12 or not isfinite(value)
            or unit not in ("L/s", "m³/h")):
        return None
    # Compare decimal input exactly, including at the tolerance boundary.
    return Fraction(str(value)) * (1 if unit == "L/s" else Fraction(5, 18))


def _value(amount):
    if amount is None:
        return None
    return int(amount) if amount.denominator == 1 else float(amount)


def _agrees(design, connection, target):
    if (connection.get("rule") != "mep_connection" or connection.get("parameter") != "flow"
            or connection.get("outcome") != "pass" or connection.get("unit") != "L/s"
            or not _text(connection.get("rule_source")) or not isinstance(connection.get("sources"), str)):
        return False
    refs = connection["sources"].split(" | ")
    if (len(refs) != 3 or len({x.split("@")[0] for x in refs}) != 3
            or any(not re.fullmatch(r"[A-Za-z0-9_.-]+@[^#]+#[1-9]\d*", x) for x in refs)):
        return False
    if "result_id" in connection or "result_sha256" in connection:
        digest = connection.get("result_sha256")
        if not (_text(connection.get("result_id")) and _text(digest) and re.fullmatch("[0-9a-f]{64}", digest)):
            return False
    return (design["sheet"] == connection.get("sheet") and design["element"] == connection.get("element")
            and design["direction"] == connection.get("direction")
            and all(connection.get(k + "_issue") == design["issue"] for k in ("sheet", "schedule", "model"))
            and all(_flow(connection.get(k + "_value"), connection.get(k + "_unit")) == target
                    for k in ("schematic", "schedule", "model")))


def _reason(header, design, connections, readings, tolerance, counts, documents):
    if not (_key(design, _MEASUREMENT) and _key(design, ("sheet", "element", "tolerance_id"))
            and design["direction"] in ("supply", "return") and _day(design.get("date"))):
        return "Thiếu mã thiết kế, hướng gió, ngày, tờ hoặc phần tử đối chiếu."
    if counts[_key(design, _POINT + ("mode",))] != 1:
        return "Trùng đầu cuối trong cùng chế độ. Kiểm lại nhánh và lần sửa hiện hành."
    if len(connections) != 1:
        return "Thiếu hoặc trùng dòng đầu nối cùng hệ, máy, điểm và tầng."
    if len(readings) != 1:
        return "Cần một dòng đo hiện hành cho đầu cuối. Tách riêng lần đo lại."
    if tolerance is None:
        return "Thiếu dòng dung sai được chỉ định."
    test, connection = readings[0], connections[0]
    for row in (design, connection, test, tolerance):
        if any(row.get(k, header[k]) != header[k] for k in ("project", "scope")):
            return "Nguồn khác dự án hoặc phạm vi."
    basis = _flow(design.get("rated_flow", design.get("flow")), design.get("rated_unit", design.get("unit")))
    if (basis is None or ("rated_flow" in design) != ("rated_unit" in design)
            or not _agrees(design, connection, basis)):
        return "Đối chiếu lại kết quả đầu nối, thông số danh định, hướng, tờ, phần tử và lần sửa."
    if not _text(test.get("mode")) or test["mode"] != design["mode"]:
        return "Thiếu hoặc sai chế độ ghi trên phiếu đo."
    if _key(test, _MEASUREMENT) != _key(design, _MEASUREMENT):
        return "Khác hệ, thiết bị, tầng, nhánh, chiều gió, điểm hoặc phiên bản."
    document = _key(test, ("ticket", "line"))
    if not document or not _text(test.get("instrument")) or documents[document] != 1:
        return "Thiếu số phiếu, dòng, mã máy đo hoặc dòng phiếu bị dùng nhiều lần."
    if (tolerance.get("confirmed") is not True or not _text(tolerance.get("ref"))
            or _key(tolerance, _MATCH) != _key(design, _MATCH)):
        return "Thiếu căn cứ dung sai đã xác nhận đúng phạm vi, chế độ và phiên bản."
    if (not _day(test.get("date")) or not _day(tolerance.get("date"))
            or not max(tolerance["date"], design["date"]) <= test["date"] <= header["as_of"]):
        return "Kiểm ngày thiết kế, căn cứ dung sai, phiếu đo và ngày rà."
    if any(_flow(row.get(k), row.get("unit")) is None for row, k in
           ((design, "flow"), (test, "flow"), (tolerance, "limit"))):
        return "Cần số không âm và đơn vị L/s hoặc m³/h cho thiết kế, số đo và dung sai."
    return None


def _line(design, readings, tolerance, connections, reason):
    groups = [("design", [design]), ("readings", readings), ("connections", connections),
              ("tolerances", [tolerance] if tolerance else [])]
    links = [[name, r["id"]] for name, records in groups for r in records]
    check(len(links) <= 500, "SPLIT_AIRFLOW_EVIDENCE")
    fields = {k: design.get(k) for k in _MEASUREMENT + ("element", "sheet")}
    fields.update(design_value=design.get("flow"), design_unit=design.get("unit"), unit="L/s")
    if len(connections) == 1:
        source = connections[0]
        fields.update(connection_sources=source.get("sources"), connection_id=source.get("result_id"),
                      connection_sha256=source.get("result_sha256"))
    if len(readings) == 1:
        r = readings[0]
        fields.update(measured_value=r.get("flow"), measured_unit=r.get("unit"), recorded_mode=r.get("mode"),
                      ticket=r.get("ticket"), line=r.get("line"), instrument=r.get("instrument"), date=r.get("date"))
    row = dict(subject=design["id"], rule="terminal_flow", recipient=_OWNER, links=links, **fields)
    if reason:
        row.update(outcome="unknown", detail=reason, design_lps=None, measured_lps=None, delta_lps=None, limit_lps=None)
        return row, None
    planned = _flow(design["flow"], design["unit"])
    measured = _flow(r["flow"], r["unit"])
    limit = _flow(tolerance["limit"], tolerance["unit"])
    delta = measured - planned
    outcome = "pass" if abs(delta) <= limit else "fail"
    note = "Trong dung sai" if outcome == "pass" else "Vượt dung sai, cần kiểm lại"
    row.update(outcome=outcome, design_lps=_value(planned), measured_lps=_value(measured), delta_lps=_value(delta),
               limit_lps=_value(limit), basis=tolerance["ref"],
               detail=f'{note}. Đo trừ thiết kế {_value(delta):+} L/s, ngưỡng ±{_value(limit)} L/s theo {tolerance["ref"]}.')
    return row, (planned, measured)


def _total(key, items):
    verified = [amounts for _, amounts in items if amounts is not None]
    planned = sum(x for x, _ in verified)
    measured = sum(y for _, y in verified)
    outside = sum(row["outcome"] == "fail" for row, _ in items)
    missing = len(items) - len(verified)
    return dict(zip(_BRANCH, key), points=len(items), compared=len(verified), held=missing, outside=outside,
                design_ids=[r["subject"] for r, _ in items], unit="L/s",
                outcome="unknown" if missing else "fail" if outside else "pass",
                subtotal_design_lps=_value(planned) if verified else None,
                subtotal_measured_lps=_value(measured) if verified else None,
                design_lps=None if missing else _value(planned), measured_lps=None if missing else _value(measured),
                delta_lps=None if missing else _value(measured - planned))


def review(code, header, tables):
    check(code == "R28" and _day(header.get("as_of")), "AIRFLOW_PACKAGE")
    check(set(tables) == {"design", "readings", "tolerances", "connections"} and tables["design"],
          "AIRFLOW_TABLES")
    for records in tables.values():
        check(isinstance(records, list) and all(isinstance(row, dict) for row in records), "AIRFLOW_ROWS")
        for row in records:
            valid_id(row.get("id"))
        check(len({r["id"] for r in records}) == len(records), "AIRFLOW_DUPLICATE_ID")
    designs = {r["id"]: r for r in tables["design"]}
    tolerances = {r["id"]: r for r in tables["tolerances"]}
    counts = Counter(_key(d, _POINT + ("mode",)) for d in designs.values())
    documents = Counter(_key(r, ("ticket", "line")) for r in tables["readings"])
    measurements, connections, groups = defaultdict(list), defaultdict(list), defaultdict(list)
    extras = []
    for r in tables["readings"]:
        if _text(r.get("design_id")) and r["design_id"] in designs:
            measurements[r["design_id"]].append(r)
        else:
            extras.append(("readings", r))
    keys = {_key(d, _POINT) for d in designs.values()} - {None}
    for r in tables["connections"]:
        k = _key(r, ("system", "equipment", "subject", "location"))
        if k in keys:
            connections[k].append(r)
        else:
            extras.append(("connections", r))
    rows = []
    for key, design in designs.items():
        candidates = connections[_key(design, _POINT)]
        readings = measurements[key]
        tolerance = tolerances.get(design["tolerance_id"]) if _text(design.get("tolerance_id")) else None
        reason = _reason(header, design, candidates, readings, tolerance, counts, documents)
        row, amounts = _line(design, readings, tolerance, candidates, reason)
        rows.append(row)
        if group := _key(design, _BRANCH):
            groups[group].append((row, amounts))
    for table, row in extras:
        rows.append(dict(subject=row["id"], rule="unlinked_" + table, outcome="unknown",
                         detail="Chưa nối được dòng nguồn với đầu cuối thiết kế.", recipient=_OWNER,
                         links=[[table, row["id"]]]))
    branches = [_total(k, groups[k]) for k in sorted(groups)]
    checks = [{k: r[k] for k in ("subject", "rule", "detail", "recipient", "links")}
              for r in rows if r["outcome"] != "pass"]
    outcomes = Counter(row["outcome"] for row in rows if row["rule"] == "terminal_flow")
    summary = dict(terminals=len(designs), matched=outcomes["pass"], outside=outcomes["fail"],
                   held=outcomes["unknown"], unlinked=len(extras), recheck=len(checks), branches=len(branches))
    return dict(rows=rows, summary=summary, data=dict(branches=branches, rechecks=checks))
