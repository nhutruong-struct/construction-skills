"""Read-only reviews of equipment, specialist crews and materials by shift."""

from servers import shift_review, trade_equipment, trade_masonry, trade_mep, trade_stock, trade_transfer, trade_weld
from servers.onboarding_schema import obj
from servers.package_common import KEY, validate


EQUIPMENT, WELD, STOCK = "equipment_shift_review", "weld_history_review", "stock_movement_review"


def contracts():
    return {**shift_review.contracts(),
            EQUIPMENT: ("docs", "Reconcile a machine shift, hour meter, intervals and delivery tickets.", obj(source_id=KEY)),
            WELD: ("docs", "Trace original weld IDs, repairs and inspection reports by inspection round.", obj(source_id=KEY)),
            STOCK: ("coordination", "Reconcile lot inventory, two-sided transfers, counts and usable stock.", obj(source_id=KEY))}


_WORKERS = {EQUIPMENT: trade_equipment.review, WELD: trade_weld.review, STOCK: trade_stock.review}
_EXTENSIONS = {
    (shift_review.OUTPUT, "masonry-shift-output-v1"): trade_masonry.review,
    (shift_review.EVIDENCE, "mep-installation-handover-v1"): trade_mep.review,
    **{(shift_review.TRANSFER, name): trade_transfer.review for name in trade_transfer.PROFILES},
}


def review(name, args, ctx):
    spec = contracts().get(name)
    if spec is None:
        raise ValueError("UNKNOWN_TRADE_SHIFT_OPERATION")
    validate(args, spec[2], name)
    source_id = args["source_id"]
    try:
        doc = ctx.json(source_id)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise ValueError(f"TRADE_SHIFT_SOURCE_UNREADABLE: {source_id}") from error
    if (name == shift_review.EVIDENCE and isinstance(doc, dict) and doc.get("role_id") == "vn-hse-engineer"
            and doc.get("emergency_active") is True):
        return shift_review.review(name, args, ctx)
    if not isinstance(doc, dict) or not isinstance(doc.get("profile"), str):
        raise ValueError("INVALID_TRADE_SHIFT_PROFILE")
    worker = _WORKERS.get(name) or _EXTENSIONS.get((name, doc["profile"]))
    return worker(doc, source_id, ctx) if worker else shift_review.review(name, args, ctx)
