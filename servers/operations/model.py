"""Handlers for model extracts, material takeoffs and handover."""
from servers import (bbs_stock_review, cde_review, handover_review, link_review, revit_bbs_review,
                     revit_concrete_review, revit_opening_lot_review, revit_wall_lot_review, wall_lot_review)

INLINE = (bbs_stock_review, revit_bbs_review, revit_concrete_review, revit_opening_lot_review,
          revit_wall_lot_review, wall_lot_review)
STORED = (handover_review, cde_review, link_review)


def definitions():
    return [module.definition() for module in (*INLINE, cde_review)]


def handlers():
    def inline(module):
        return lambda ctx, name, args: module.run(args)

    def stored(module):
        return lambda ctx, name, args: module.run(ctx, args)

    return {**{module.definition()["name"]: inline(module) for module in INLINE},
            **{module.NAME: stored(module) for module in STORED}}
