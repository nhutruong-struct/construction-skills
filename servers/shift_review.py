"""Field-shift drafts for quantity, transfers and follow-up records."""

from servers import shift_evidence, shift_output, shift_transfer
from servers.onboarding_schema import obj
from servers.package_common import KEY, validate


OUTPUT, TRANSFER, EVIDENCE = "site_output_reconcile", "site_transfer_reconcile", "site_evidence_review"


def contracts():
    inputs = obj(source_id=KEY)
    return {
        OUTPUT: ("qto", "Reconcile field shift output, rework, QA records and labor.", inputs),
        TRANSFER: ("coordination", "Match issued, returned and handed-over tools to shift receipts.", inputs),
        EVIDENCE: ("docs", "Review QA reinspection or HSE evidence across recorded review rounds.", inputs),
    }


_WORKERS = {OUTPUT: shift_output.review, TRANSFER: shift_transfer.review, EVIDENCE: shift_evidence.review}


def review(name, args, ctx):
    if name not in _WORKERS:
        raise ValueError("UNKNOWN_SHIFT_OPERATION")
    validate(args, contracts()[name][2], name)
    key = args["source_id"]
    try:
        doc = ctx.json(key)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise ValueError(f"SHIFT_ASSET_UNREADABLE: {key}") from error
    if not isinstance(doc, dict):
        raise ValueError(f"INVALID_SHIFT_ASSET: {key}")
    return _WORKERS[name](doc, key, ctx)
