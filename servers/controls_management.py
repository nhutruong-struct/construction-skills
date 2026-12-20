"""Read-only handoffs for site management, RFI coordination and project forecasting."""
from decimal import localcontext

from servers.commercial_sources import Packet, REF, day, instant, label
from servers.controls_management_rfi import rfi
from servers.controls_management_site import site
from servers.controls_management_pm import forecast
from servers.onboarding_schema import obj, string
from servers.storage import check


class Register(Packet):
    """Use the same per-document reference, duplicate and quantity rules as the commercial packets."""
    def __init__(self, raw):
        check(isinstance(raw, dict) and raw.get("profile") == "management-v1", "MANAGEMENT_PROFILE")
        check(all(label(raw.get(k)) for k in REF), "MANAGEMENT_HEADER")
        self.cutoff = instant(raw.get("as_of"))
        check(self.cutoff and day(raw["date"]) and day(raw["date"]) <= self.cutoff.date(), "MANAGEMENT_DATE")
        self.raw, self.rows = raw, []
        self.data, self.blocked = {"source_rows": []}, set()


TOOLS = {
    "site_shift_review": (site, "coordination", "Reconcile shift conflicts, handovers, production and field blockers."),
    "rfi_revision_review": (rfi, "docs", "Match RFIs and submittals to transmittals, responses and minutes by issue."),
    "project_forecast_review": (forecast, "cost", "Compare budget, actuals, commitments, estimates and pending changes."),
}


def contracts():
    return {name: (domain, description, obj(source_id=string()))
            for name, (_, domain, description) in TOOLS.items()}


def review(name, args, ctx):
    with localcontext() as context:
        context.prec = 72
        return TOOLS[name][0](Register(ctx.json(args["source_id"])), ctx)
