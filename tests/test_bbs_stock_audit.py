"""Independent ledger and cut checks on synthetic bars and recorded BBS outputs."""
from copy import deepcopy
import unittest

from servers.bbs_stock_audit import verify


def sample():
    size = dict(grade="G-1", diameter_mm="15.9")
    rows = [dict(size, mark="A", quantity=2, unit_mm="999.1", cut_mm=1000),
            dict(size, mark="B", quantity=1, unit_mm="500", cut_mm=500)]
    lot = dict(size, lot_id="L2", status="available", length_mm=1520, quantity=1)
    inventory = [lot, dict(lot, lot_id="L1", status="reserved", quantity=2)]
    patterns = [dict(size, origin="inventory", lot_id="L2", length_mm=1520,
                     marks=["B", "A"], cuts_mm=[500, 1000], loss_mm=6, offcut_mm=14),
                dict(size, origin="new", lot_id="", length_mm=11700,
                     marks=["A"], cuts_mm=[1000], loss_mm=3, offcut_mm=10697)]
    return dict(rows=rows, inventory=inventory, stock_mm=11700, kerf_mm=3, patterns=patterns)


class StockAudit(unittest.TestCase):
    def reject(self, data, code=""):
        with self.assertRaisesRegex(ValueError, "^BBS_STOCK_" + code):
            verify(**data)

    def test_mixed_sources_and_unmodified_snapshot(self):
        data = sample()
        original = deepcopy(data)
        result = verify(**data)
        self.assertEqual(data, original)
        first, second = original["inventory"]
        self.assertEqual(result, dict(inventory_count=1, new_count=1, pieces=3, input_mm=13220,
                                      cut_mm=2500, loss_mm=9, offcut_mm=10711,
                                      lots=[dict(first, used=1, remaining=0),
                                            dict(second, used=0, remaining=2)]))
        result["lots"][0]["quantity"] = 0
        self.assertEqual(data, original)

    def test_two_recorded_revisions_without_inventory(self):
        from examples.lots.bbs_trial import cases
        for revision, case in cases().items():
            output = case["output"]
            patterns = [dict(p, origin="new", lot_id="", length_mm=11700) for p in output["patterns"]]
            result = verify(output["rows"], [], 11700, 3, patterns)
            with self.subTest(revision=revision):
                self.assertEqual(result["lots"], [])
                self.assertEqual((result["inventory_count"], result["new_count"]), (0, 5))
                self.assertEqual(result["pieces"], {"A": 11, "B": 13}[revision])
                self.assertEqual(result["offcut_mm"], output["offcut_mm"])
                self.assertEqual(result["input_mm"], 58500)

    def test_limit_exact_fit_zero_kerf_and_partial_lot(self):
        data = sample()
        lot = dict(data["inventory"][0], length_mm=1000, quantity=256)
        bar = dict(data["patterns"][1], origin="inventory", lot_id="L2",
                   length_mm=1000, loss_mm=0, offcut_mm=0)
        for quantity in (1, 255, 256):
            result = verify([dict(data["rows"][0], quantity=quantity)], [lot], 11700, 0, [bar] * quantity)
            self.assertEqual(result["input_mm"], 1000 * quantity)
            self.assertEqual(result["lots"], [dict(lot, used=quantity, remaining=256 - quantity)])

    def test_protected_or_unknown_status(self):
        for status in ("blocked", "reserved", "available ", None, []):
            data = sample()
            data["inventory"][0]["status"] = status
            self.reject(data, "UNAVAILABLE" if status in ("blocked", "reserved") else "LOT_STATUS")

    def test_ledger_limits_include_unused_lots(self):
        lot = sample()["inventory"][0]
        for count, quantity in ((65, 1), (2, 256), (1, 0), (1, True)):
            inventory = [dict(lot, lot_id=f"L{i+2}", quantity=quantity) for i in range(count)]
            self.reject(dict(sample(), inventory=inventory))
        for changed in (dict(lot_id="l2"), dict(status="bad"), dict(used=0),
                        dict(length_mm=0), dict(lot_id="=X"), dict(grade=" G"), dict(quantity=1.0)):
            data = sample()
            data["inventory"][1].update(changed)
            self.reject(data)

    def test_overdraw_same_lot_with_balanced_lengths(self):
        data = sample()
        data["patterns"][1].update(origin="inventory", lot_id="L2", length_mm=1520, offcut_mm=517)
        self.reject(data, "OVERDRAW")

    def test_lot_binding_and_provenance(self):
        for index, changes in ((0, dict(lot_id="l2")), (0, dict(lot_id="L9")), (0, dict(lot_id=[])),
                               (0, dict(origin="reuse")), (0, dict(grade="G-2")),
                               (0, dict(diameter_mm="16")), (0, dict(length_mm=1521, offcut_mm=15)),
                               (1, dict(lot_id="L2")), (1, dict(length_mm=11701, offcut_mm=10698))):
            data = sample()
            data["patterns"][index].update(changes)
            self.reject(data)

    def test_mark_grade_and_size(self):
        for field, value in (("grade", "g-1"), ("diameter_mm", "16")):
            data = sample()
            data["patterns"][1][field] = value
            self.reject(data, "MARK_MATERIAL")

    def test_reject_noncanonical_diameter_even_when_all_agree(self):
        for diameter in (15.9, "15.90", "015.9", "1e1", "NaN", "0", "1001", "1.0000001", None):
            data = sample()
            for field in ("rows", "patterns", "inventory"):
                for item in data[field]:
                    item["diameter_mm"] = diameter
            self.reject(data, "DIAMETER")

    def test_duplicate_missing_extra_and_switched_mark(self):
        for change, code in ((dict(mark="a"), "DUPLICATE_MARK"), (dict(quantity=3), "MISSING_PIECE"),
                             (dict(quantity=1), "EXTRA_PIECE"), (dict(unit_mm="1000.01"), "UNIT_CUT")):
            data = sample()
            data["rows"][0 if "mark" not in change else 1].update(change)
            self.reject(data, code)
        for marks in (["A", "B"], ["b", "A"], ["B"], [[], "A"], [], "BA"):
            data = sample()
            data["patterns"][0]["marks"] = marks
            self.reject(data)

    def test_same_length_wrong_mark(self):
        data = sample()
        data["rows"][0]["quantity"] = 1
        data["rows"].append(dict(data["rows"][0], mark="C"))
        self.reject(data, "EXTRA_PIECE")

    def test_balancing_errors_between_bars_and_kerf(self):
        data = sample()
        data["patterns"][0]["offcut_mm"] += 1
        data["patterns"][1]["offcut_mm"] -= 1
        self.reject(data, "BAR_BALANCE")
        data = sample()
        data["patterns"][0].update(loss_mm=3, offcut_mm=17)
        data["patterns"][1].update(loss_mm=6, offcut_mm=10694)
        self.reject(data, "LOSS")

    def test_negative_remainder_even_when_equation_holds(self):
        data = sample()
        data["inventory"][0]["length_mm"] = 1505
        data["patterns"][0].update(length_mm=1505, offcut_mm=-1)
        self.reject(data, "BAR_BALANCE")

    def test_types_bounds_and_missing_fields(self):
        for field, values in (("stock_mm", [True, 0, 11700.0, 100001]), ("kerf_mm", [False, -1, 3.0, 1001]),
                              ("rows", [[], None, [{}]]), ("patterns", [[], [{}], ""]),
                              ("inventory", [None, [None]])):
            for value in values:
                with self.subTest(field=field, value=value):
                    self.reject(dict(sample(), **{field: value}))
        for section, changes in (("rows", [dict(cut_mm=1000.0), dict(quantity=256), dict(mark=None)]),
                                 ("patterns", [dict(loss_mm=6.0), dict(cuts_mm=[500.0, 1000]),
                                               dict(offcut_mm=14.0), dict(length_mm=1520.0),
                                               dict(extra=1), dict(cuts_mm=None)])):
            for change in changes:
                data = sample()
                data[section][0].update(change)
                self.reject(data)
