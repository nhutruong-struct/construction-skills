"""Bind each QS wall line to at most one activity from a computed lookahead."""
from datetime import date
import re

from servers.onboarding_schema import obj, pick, string


_LIMIT = 64  # Both qs_wall_boq and planning_lookahead accept up to 64 rows.
_CODE = r"[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*"
_VARIANCE = 7320  # Two ends of the 3660-day planning horizon.


def _code_schema():
    return dict(string(48), pattern=f"^{_CODE}$")


def links_schema():
    code = _code_schema()
    return dict(type="array", minItems=0, maxItems=_LIMIT,
                items=obj(wall_id=code, activity_id=code, wbs_id=code))


def output_schema():
    code = _code_schema()
    day = dict(string(10), minLength=10, format="date")
    variance = dict(type="integer", minimum=-_VARIANCE, maximum=_VARIANCE)
    mapped = obj(wall_id=code, activity_id=code, wbs_id=code, forecast_finish=day,
                 finish_variance_days=variance, status=pick("mapped"))
    unmatched = obj(wall_id=code, activity_id=pick(""), wbs_id=pick(""), forecast_finish=pick(""),
                    finish_variance_days={"type": "null"}, status=pick("unmapped"))
    return obj(complete={"type": "boolean"},
               late_activities=dict(type="array", minItems=0, maxItems=_LIMIT,
                                    uniqueItems=True, items=code),
               lines=dict(type="array", minItems=1, maxItems=_LIMIT,
                          items={"anyOf": [mapped, unmatched]}))


def _code(value):
    if not isinstance(value, str) or len(value) > 48 or not re.fullmatch(_CODE, value):
        raise ValueError("BAD_SCHEDULE_CODE")
    return value


def _index(snapshot, field, key):
    rows = snapshot.get(field) if isinstance(snapshot, dict) else None
    if not isinstance(rows, list) or not 1 <= len(rows) <= _LIMIT:
        raise ValueError("BAD_SCHEDULE_SOURCE")
    index, seen = {}, set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("BAD_SCHEDULE_SOURCE")
        name = _code(row.get(key))
        # QS forbids differently cased wall duplicates. Activity IDs are case-sensitive.
        identity = name.lower() if key == "wall_id" else name
        if identity in seen:
            raise ValueError("DUPLICATE_WALL" if key == "wall_id" else "DUPLICATE_ACTIVITY")
        seen.add(identity)
        index[name] = row
    return index


def _forecast(row):
    finish, variance = row.get("forecast_finish"), row.get("finish_variance_days")
    try:
        if date.fromisoformat(finish).isoformat() != finish:
            raise ValueError
    except (ValueError, TypeError):
        raise ValueError("BAD_FORECAST_FINISH") from None
    if type(variance) is not int or not -_VARIANCE <= variance <= _VARIANCE:
        raise ValueError("BAD_FINISH_VARIANCE")
    return finish, variance


def evaluate(qs, planning, links):
    """Join computed outputs by exact IDs. Complete means coverage, not timeliness."""
    walls = _index(qs, "lines", "wall_id")
    activities = _index(planning, "activities", "activity_id")
    if not isinstance(links, list) or len(links) > _LIMIT:
        raise ValueError("BAD_SCHEDULE_LINKS")
    assignments = {}
    for link in links:
        if not isinstance(link, dict) or link.keys() != {"wall_id", "activity_id", "wbs_id"}:
            raise ValueError("BAD_SCHEDULE_LINK")
        wall = _code(link["wall_id"])
        activity = _code(link["activity_id"])
        if wall not in walls:
            raise ValueError("UNKNOWN_WALL")
        if wall in assignments:
            raise ValueError("DUPLICATE_WALL_LINK")
        if activity not in activities:
            raise ValueError("UNKNOWN_ACTIVITY")
        row = activities[activity]
        if _code(link["wbs_id"]) != _code(row.get("wbs_id")):
            raise ValueError("WBS_MISMATCH")
        assignments[wall] = row

    # A QS count describes one line. Preserve that line even without a BOQ code.
    lines, late = [], {}
    for wall in walls:
        if wall not in assignments:
            lines.append(dict(wall_id=wall, activity_id="", wbs_id="", forecast_finish="",
                              finish_variance_days=None, status="unmapped"))
            continue
        row = assignments[wall]
        finish, variance = _forecast(row)
        activity = row["activity_id"]
        lines.append(dict(wall_id=wall, activity_id=activity, wbs_id=row["wbs_id"],
                          forecast_finish=finish, finish_variance_days=variance, status="mapped"))
        if variance > 0:
            late[activity] = None
    return dict(complete=len(assignments) == len(walls), late_activities=list(late), lines=lines)
