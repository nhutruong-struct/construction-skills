"""Public read-only workflows for BIM rule packs, requirements and shop drawings."""

from servers import package_drawings, package_requirements, package_rules
from servers.onboarding_schema import obj
from servers.package_common import DAY, KEY, TEXT, array, nullable, validate


def contracts():
    return {
        "bim_rule_pack_review": (
            "coordination", "Review versioned BIM rules and compare object-level outcomes.",
            obj(rules_id=KEY, scope_id=KEY, current_report_ids=array(KEY, 24, distinct=True),
                previous_report_ids=array(KEY, 24, distinct=True), library_version=TEXT),
        ),
        "bim_requirements_trace": (
            "coordination", "Trace BIM requirements to scope-matched, versioned evidence.",
            obj(requirements_id=KEY, scope_id=KEY, evidence_id=KEY),
        ),
        "shopdrawing_package_review": (
            "docs", "Review shop drawing references, dimensions, RFIs and revision changes.",
            obj(scope=KEY, discipline=KEY, drawing_register_id=KEY, references_id=KEY,
                details_id=KEY, issue_log_id=KEY, evidence_ids=array(KEY, 24, distinct=True),
                previous_register_id=nullable(KEY), as_of=DAY),
        ),
    }


_WORKERS = {
    "bim_rule_pack_review": package_rules.review,
    "bim_requirements_trace": package_requirements.review,
    "shopdrawing_package_review": package_drawings.review,
}


def review(name, args, ctx):
    if name not in _WORKERS:
        raise ValueError("UNKNOWN_PACKAGE_OPERATION")
    validate(args, contracts()[name][2], name)
    return _WORKERS[name](args, ctx)
