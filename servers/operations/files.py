"""Adapters for table, drawing and IFC workers. Optional imports stay lazy."""
from servers import extras, openbim, tables
from servers import table_intake

DRAFTS = {"cad_audit", "cad_propose_layers"}
ADVISORY = frozenset(("revit_propose_links", "docs_propose_batch", "cde_propose_sync"))


def definitions():
    return [table_intake.definition()]


def _drawing(ctx, name, args):
    from servers import drafting
    return drafting.run(name, args, ctx)


def _advisory(ctx, name, args):
    from servers import advisory
    return advisory.run(name, args, ctx)


def _schedule(ctx, name, args):
    from servers import schedule_analysis
    return schedule_analysis.run(name, args, ctx)


def _structural(ctx, name, args):
    from servers import design_coordination
    return design_coordination.structural_options(args, ctx)


def _layout(ctx, name, args):
    from servers import site_design
    return site_design.rank_layouts(args, ctx)


def handlers():
    def adapt(module):
        return lambda ctx, name, args: module.run(name, args, ctx)

    return {**{name: adapt(module) for module in (openbim, tables, extras)
               for name in module.TOOLS if name != "cde_check_delivery"},
            **dict.fromkeys(DRAFTS, _drawing), **dict.fromkeys(ADVISORY, _advisory),
            "schedule_risk": _schedule, "schedule_optimize": _schedule,
            "design_structural_options": _structural, "design_rank_layouts": _layout,
            table_intake.NAME: lambda ctx, name, args: table_intake.run(ctx, args)}
