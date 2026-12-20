"""Read-only MCP contract for evidence already extracted by navis_read."""
from servers import clash_bcf_review, verify_navis
from servers.onboarding_schema import obj, pick, string, tool


def evidence_page(legacy):
    count = dict(type="integer", minimum=1, maximum=400)
    current = obj(**legacy["properties"], truncated={"type": "boolean", "const": False},
                  report_count=count, stored_count=count)
    return {"anyOf": [legacy, current]}


def spec():
    base = clash_bcf_review.spec()
    fields = base["inputSchema"]["properties"]
    clash = fields["clashes"]["items"]["properties"]
    topics = base["outputSchema"]["properties"]["draft_topics"]
    guid = topics["items"]["properties"]["navis_ids"]["items"]
    report = obj(report_id=dict(string(28), pattern=r"^rep_[0-9a-f]{24}$"),
                 count=dict(type="integer", minimum=0, maximum=100))
    part = obj(subject=dict(string(14), pattern=r"^navisworks-[1-9][0-9]{0,2}$"),
               rule=pick("results"), outcome=pick("info"), detail=string(480))
    page = obj(rows=dict(type="array", items=part, minItems=1, maxItems=100),
               next_cursor={"anyOf": [string(1024), {"type": "null"}]})
    label = obj(result_id=guid, storey=clash["storey"], system=clash["system"])
    prior = fields["previous_issues"]["items"]["properties"]
    issue = obj(issue_id=prior["issue_id"], scope=prior["scope"], a=guid, b=guid,
                rechecked=prior["rechecked"])
    inputs = obj(
        report=report, pages=dict(type="array", items=evidence_page(page), minItems=1, maxItems=202),
        test_id=guid, last_run=string(40), source=fields["source"], revision=fields["revision"],
        scope=fields["scope"], distance_unit=pick("mm", "cm", "m", "in", "ft"),
        sign_convention=pick("negative_penetration", "positive_penetration"),
        labels=dict(type="array", items=label, minItems=0, maxItems=100),
        hard_tolerance_mm=fields["hard_tolerance_mm"], clearance_mm=fields["clearance_mm"],
        previous_issues=dict(type="array", items=issue, minItems=0, maxItems=100))
    return tool(
        "navis_check_saved_clashes",
        "Review saved Navisworks clashes from one navis_read results report (up to 100 hits). "
        "Supply the report, every ordered read_report page, verified test GUID and last_run, "
        "one storey/system label per result_id, verified raw distance unit and penetration sign. "
        "Do not infer these from document units. Returns BCF drafts with incomplete coverage. "
        "Never reruns a test, closes issues, writes files or contacts Navisworks.",
        inputs, base["outputSchema"])


def case(args):
    context = dict(args)
    report, pages = context.pop("report"), context.pop("pages")
    # Reject exact repeats before dict insertion. verify_navis checks GUID
    # equivalence for both this list and direct Python label maps.
    labels = {}
    for row in context["labels"]:
        key = row.get("result_id")
        if not isinstance(key, str):
            raise ValueError("INVALID_GUID")
        if key in labels:
            raise ValueError("DUPLICATE_RESULT_LABEL")
        labels[key] = dict(storey=row["storey"], system=row["system"])
    context["labels"] = labels
    return verify_navis.review(report, pages, context)


def run(args):
    return case(args)["output"]
