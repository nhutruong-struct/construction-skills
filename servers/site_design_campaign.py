"""Bind the station and date of an as-built observation to its campaign register."""

from collections import defaultdict
from datetime import date, datetime, time
from json import JSONDecodeError

from servers.commercial_sources import day
from servers.site_design_data import text
from servers.storage import valid_id


def date_value(value):
    if isinstance(value, datetime) and value.time() == time():
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return value if isinstance(value, str) else None


def read_campaign(ctx, observed_id, observed):
    key = observed.get("campaign_id")
    if key is None:
        return {}, None, "missing", "Xin bổ sung sổ đợt đo đúng phạm vi và lần sửa."
    try:
        valid_id(key)
    except ValueError:
        return {}, None, "invalid", "Mã sổ đợt đo phải là mã tài liệu đã đăng ký."
    if key == observed_id:
        return {}, None, "invalid", "Sổ đợt đo cần có nguồn riêng với bảng thực đo."
    try:
        doc = ctx.json(key)
    except (JSONDecodeError, UnicodeDecodeError):
        return {}, None, "invalid", "Sổ đợt đo phải là JSON hợp lệ."
    except ValueError as error:
        if str(error) in {"ASSET_NOT_FOUND", "SAMPLE_ASSET_NOT_FOUND"}:
            return {}, None, "missing", f"Xin bổ sung sổ đợt đo {key}."
        if str(error) == "EXPECTED_JSON":
            return {}, None, "invalid", f"Sổ đợt đo {key} phải là JSON."
        raise
    if (not isinstance(doc, dict) or not text(doc.get("revision")) or not day(doc.get("as_of"))
            or not isinstance(doc.get("rows"), list) or len(doc["rows"]) > 2000):
        return {}, None, "invalid", "Kiểm lại ngày chốt, lần sửa hoặc các dòng sổ đợt đo."
    if (doc.get("scope") != observed["scope"] or doc.get("observed_id") != observed_id
            or doc.get("observed_revision") != observed["revision"]):
        return {}, None, "mismatch", "Sổ đợt đo khác phạm vi, mã nguồn hoặc lần sửa bảng thực đo."
    indexed = defaultdict(list)
    for index, row in enumerate(doc["rows"], 2):
        if isinstance(row, dict) and all(text(row.get(k)) for k in ("survey_id", "point_id")):
            indexed[row["survey_id"], row["point_id"]].append((row, f'{key}@{doc["revision"]}#{index}'))
    return indexed, day(doc["as_of"]), "available", ""


def campaign_evidence(campaign, measured, survey, point):
    indexed, cutoff, state, detail = campaign
    if state != "available":
        return state, detail, [], {}
    matches = indexed.get((survey, point), [])
    locators = [location for _, location in matches[:8]]
    if len(matches) > 1:
        return "ambiguous", "Có nhiều dòng sổ cho cùng điểm trong đợt đo.", locators, {}
    if not matches:
        return "missing", "Xin bổ sung dòng điểm đo trong sổ đợt đo.", [], {}
    record, _ = matches[0]
    recorded = {key: record.get(key) for key in ("station", "date")}
    if not all(text(measured.get(k)) and text(record.get(k)) for k in ("zone", "station")):
        return "missing", "Thiếu khu hoặc mã trạm trong bảng thực đo hoặc sổ đợt đo.", locators, recorded
    observed_on, recorded_on = day(date_value(measured.get("date"))), day(record.get("date"))
    if observed_on is None or recorded_on is None:
        return "missing", "Thiếu ngày đo hợp lệ trong bảng thực đo hoặc sổ đợt đo.", locators, recorded
    if observed_on > cutoff or recorded_on > cutoff:
        return "mismatch", "Ngày đo sau ngày chốt của sổ đợt đo.", locators, recorded
    if observed_on != recorded_on or any(measured[k] != record[k] for k in ("zone", "station")):
        return "mismatch", "Khu, mã trạm hoặc ngày đo khác dòng sổ đợt đo.", locators, recorded
    return "verified", "Trạm, ngày và khu khớp dòng sổ đợt đo.", locators, recorded
