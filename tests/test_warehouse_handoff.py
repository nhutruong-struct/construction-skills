"""0.21 integration test for prior warehouse results and procurement."""

import unittest

from examples.workbench import commercial, trade_shift
from examples.workbench.trial import Samples
from servers import commercial_review, reviews, trade_shift_review


class WarehouseHandoff(unittest.TestCase):
    def test_stock_rows_flow_unchanged_into_procurement(self):
        source = trade_shift.stock_handoff_case()
        ctx = reviews.Sources(Samples(source["assets"]))
        stock = trade_shift_review.review("stock_movement_review", source["args"], ctx)["data"]["stock_check"]
        target = commercial.cases()["procurement_delivery_review"]
        target["assets"][target["args"]["source_id"]]["stock"] = stock
        ctx = reviews.Sources(Samples(target["assets"]))
        out = commercial_review.review("procurement_delivery_review", target["args"], ctx)
        self.assertEqual(out["data"]["stock_check"], stock)
        self.assertEqual((out["summary"]["required"], out["summary"]["lowest_vnd"]), (600, 25_800_000))


if __name__ == "__main__":
    unittest.main()
