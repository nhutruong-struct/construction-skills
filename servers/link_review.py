"""Reconcile two revisions of explicit model, schedule, BOQ and allocation extracts."""
from servers import link_allocation, link_cost, link_delta, link_schedule, review_assets
from servers.planning_lookahead import _code, _date, _fields
from servers.storage import check

NAME = "bim_link_4d5d"
SOURCES = ("model", "schedule", "boq", "mapping")
STAGES = ("before", "after")
_TRACE = ("source", "revision", "data_date")


def _bind(sources):
    _fields(sources, " ".join(SOURCES))
    for document in sources.values():
        _fields(document, "project scope before after")
        _code(document["project"])
        _code(document["scope"])
        for stage in STAGES:
            row = document[stage]
            check(isinstance(row, dict) and set(_TRACE) <= row.keys(), "MISSING_SOURCE_TRACE")
            _code(row["source"])
            _code(row["revision"])
            _date(row["data_date"])
        check(document["before"]["source"] == document["after"]["source"], "SOURCE_CHANGED")
        check(document["before"]["revision"] != document["after"]["revision"], "SAME_REVISION")
        check(document["before"]["data_date"] <= document["after"]["data_date"], "CUT_OFF_ORDER")
    for field in ("project", "scope"):
        check(len({doc[field] for doc in sources.values()}) == 1, "MIXED_" + field.upper())
    for stage in STAGES:
        _fields(sources["model"][stage], "source revision data_date measurements")
        mapping = sources["mapping"][stage]
        _fields(mapping, "source revision data_date model_source model_revision "
                "schedule_source schedule_revision boq_source boq_revision allocations")
        for name in ("model", "schedule", "boq"):
            target = sources[name][stage]
            check(mapping["data_date"] == target["data_date"], "MIXED_CUT_OFF")
            for key in ("source", "revision"):
                check(mapping[name + "_" + key] == target[key], "WRONG_" + name.upper() + "_BINDING")


def _review(model, schedule, boq, mapping):
    planning = link_schedule.evaluate(schedule)
    forecast = planning["forecast"]
    link_cost.validate(boq)
    links = link_allocation.evaluate(model["measurements"], mapping["allocations"], forecast["activities"],
                                     boq["items"], planning["blocked_activities"])
    costs = link_cost.evaluate(boq, links["lines"])
    issues = [*planning["issues"], *links["issues"], *costs["issues"]]
    covered = {line["activity_id"] for line in links["lines"]}
    for activity in sorted({row["activity_id"] for row in forecast["activities"]} - covered):
        issues.append(dict(code="UNLINKED_ACTIVITY", subject=activity,
                           message="Công việc trong phạm vi chưa có dòng phân bổ hợp lệ."))
    tasks = {row["activity_id"]: row for row in forecast["activities"]}
    lines = []
    for row in costs["lines"]:
        task = tasks[row["activity_id"]]
        lines.append(dict(row, forecast_start=task["forecast_start"], forecast_finish=task["forecast_finish"],
                          finish_variance_days=task["finish_variance_days"]))
    sources = {key: {field: doc[field] for field in _TRACE}
               for key, doc in zip(SOURCES, (model, schedule, boq, mapping))}
    return dict(sources=sources, calendar_id=schedule["calendar_id"], timezone=schedule["timezone"],
                prices={k: boq[k] for k in ("currency", "region", "price_source", "price_revision",
                                            "price_date", "valid_until")},
                forecast=forecast, lines=lines, items=costs["items"],
                unmatched=links["unmatched"], ambiguous=links["ambiguous"],
                subtotal_vnd=costs["subtotal_vnd"], total_vnd=None if issues else costs["total_vnd"],
                complete=not issues, issues=issues)


def evaluate(sources):
    """No live access. A matched report does not establish the provenance of a file."""
    _bind(sources)
    stages = {stage: _review(**{name: sources[name][stage] for name in SOURCES}) for stage in STAGES}
    changes = link_delta.compare(sources, stages["before"], stages["after"])
    issues = [dict(row, stage=stage) for stage in STAGES for row in stages[stage]["issues"]]
    issues.extend(dict(row, stage="pair") for row in changes["issues"])
    return dict(project=sources["model"]["project"], scope=sources["model"]["scope"],
                fingerprints={name: review_assets.fingerprint(sources[name]) for name in SOURCES},
                **stages, changes=changes, issues=issues, complete=not issues,
                unmatched=sum(len(s["unmatched"]) for s in stages.values()),
                ambiguous=sum(len(s["ambiguous"]) for s in stages.values()),
                delta_vnd=None if issues else changes["delta_vnd"])


def _evidence(review):
    ok = review["complete"]
    detail = ("Khớp hai bản và báo cáo Planning, QS. Chênh lệch " + review["delta_vnd"] + " VND."
              if ok else f"Có {len(review['issues'])} điểm cần rà. Chưa kết luận chênh lệch chi phí.")
    yield dict(subject=review["scope"], rule="LINK_SUMMARY", outcome="pass" if ok else "fail", detail=detail)
    for issue in review["issues"]:
        yield dict(subject=issue["stage"] + "/" + issue["subject"], rule=issue["code"],
                   outcome="fail", detail=issue["message"])
    for stage in STAGES:
        block = review[stage]
        for row in block["lines"]:
            amount = row["amount_vnd"] + " VND" if row["amount_vnd"] is not None else "chưa tính"
            yield dict(subject=stage + "/" + row["measure_id"], rule="LINK_ALLOCATION", outcome="info",
                       detail=f"{row['element_id']} · {row['activity_id']} · WBS {row['wbs_id']} · "
                              f"BOQ {row['item_code']} · {row['quantity']} {row['unit']} · {amount} · "
                              f"{row['forecast_start']} → {row['forecast_finish']}")


def run(ctx, args):
    keys = {name: args[name + "_id"] for name in SOURCES}
    check(len(set(keys.values())) == len(keys), "DISTINCT_SOURCE_IDS_REQUIRED")
    review = evaluate({name: review_assets.read(ctx, key) for name, key in keys.items()})
    report_id = ctx.report(_evidence(review))
    return dict(links_id=ctx.put("json", review), report_id=report_id,
                unmatched=review["unmatched"], ambiguous=review["ambiguous"], complete=review["complete"],
                issues=len(review["issues"]), delta_vnd=review["delta_vnd"])
