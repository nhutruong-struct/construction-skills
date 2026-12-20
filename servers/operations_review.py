"""Local evidence checks for a user-verified procedure and for maintenance records."""
from decimal import localcontext

from servers.commercial_sources import Packet, REF, day, instant, label
from servers.onboarding_schema import obj, string
from servers.operations_fm import maintenance
from servers.operations_permit import permit
from servers.storage import check


class _Register(Packet):
    def __init__(self, raw, profile, recipient):
        check(isinstance(raw, dict) and raw.get("profile") == profile
              and all(label(raw.get(k)) for k in REF), "OPERATIONS_INVALID_SOURCE")
        self.cutoff = instant(raw.get("as_of"))
        check(self.cutoff and day(raw["date"]) and day(raw["date"]) <= self.cutoff.date(),
              "OPERATIONS_INVALID_DATE")
        self.raw, self.recipient = raw, recipient
        self.rows, self.blocked = [], set()
        self.data = dict(source_rows=[], draft_only=True)

    def note(self, source, rule, outcome, detail, **fields):
        fields.setdefault("recipient", self.recipient)
        super().note(source, rule, outcome, detail, **fields)


_TOOLS = {
    "permit_dossier_review": ("docs", "Compare dossier indicators and supplement requests against supplied evidence.",
                              "permit-v1", "Phụ trách hồ sơ và pháp chế", permit),
    "fm_workorder_review": ("coordination", "Review maintenance due dates, meter thresholds and completion evidence.",
                            "workorders-v1", "Trưởng kỹ thuật", maintenance),
}


def contracts():
    return {name: (domain, description, obj(source_id=string()))
            for name, (domain, description, _, _, _) in _TOOLS.items()}


def review(name, args, ctx):
    check(name in _TOOLS, "OPERATIONS_UNKNOWN_TOOL")
    _, _, profile, recipient, worker = _TOOLS[name]
    register = _Register(ctx.json(args["source_id"]), profile, recipient)
    with localcontext() as precision:
        precision.prec = 64
        return worker(register, ctx)
