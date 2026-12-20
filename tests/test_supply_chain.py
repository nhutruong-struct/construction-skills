from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from examples.workbench import supply_chain as supply
from examples.workbench.replay import run_role


class ProcurementHandover(unittest.TestCase):
    def test_independent_recipient_and_amounts(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "commercial"
            x = supply.run(out)
            self.assertEqual(len(list(out.glob("*.csv"))), 6)
            self.assertEqual(x["timely"]["outside_this_plan"], 270 - 100 - 80)
            self.assertEqual([r["shortage"] for r in x["timely"]["rows"]], [0,40,0])
            self.assertEqual([r["shortage"] for r in x["delayed"]["rows"]], [0,70,0])
            self.assertEqual([r["balance"] for r in x["payments"]], [10,-30,0])
            self.assertEqual([r["paid_vnd"] for r in x["payments"]], [20_000_000]*3)
            self.assertEqual(x["forecast"]["forecast_only_vnd"], 2 * 2_000_000)
            self.assertEqual(x["forecast"]["paid_vnd"], 50_000_000)
            self.assertEqual(x["schedule"]["pending_m2"], 695-630)
            self.assertEqual(x["site"]["accepted_m2"], 5)
            self.assertEqual([r["elapsed_days"] for r in x["events"]], [None,3])
            self.assertEqual([r["proposal_vnd"] for r in x["applications"]], [415_000_000,413_000_000])
            self.assertEqual([r["received_vnd"] for r in x["applications"]], [200_000_000]*2)

    def test_wrong_store_order_or_rate_is_held_before_costing(self):
        with self.assertRaisesRegex(ValueError, "STORE_INVOICE_LINK"):
            supply.stock_and_invoice(mismatch=True)
        item = run_role("R12")["data"]["procurement"][0]
        for changes in [dict(revision="PL-01"), dict(unit="m2"), dict(spec="Ống DN100"),dict(quantity=120)]:
            with self.assertRaisesRegex(ValueError, "SUPPLY_"):
                supply.supply_plan(dict(item, **changes), "2026-07-18")
        event = run_role("R14")["data"]["forecast_changes"][0]
        for changes in (dict(zone="B1"),dict(unit_rate_vnd=2)):
            with self.assertRaisesRegex(ValueError,"FORECAST_"):
                supply.forecast(dict(event, **changes))

    def test_mismatched_separate_site_amount_is_not_reconciled(self):
        with self.assertRaisesRegex(ValueError, "PAYMENT_REVIEW"):
            supply.application(False, certified_m2=4)
