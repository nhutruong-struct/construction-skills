"""Verify independent quantities, bounded scope and copied trade records."""

from copy import deepcopy
import unittest

from examples.workbench import trade_quantities as sample
from servers.storage import encode, valid_id
from servers.trade_quantities import review


HEADER = dict(project="DEMO", scope="B", as_of="2026-07-25", revision="A", mode="sample")


def _case(code, phase="base"):
    return deepcopy(sample.cases()[code][phase][0])


def _row(doc, subject):
    entry, = (row for row in doc["rows"] if row["subject"] == subject)
    return entry


class TradeQuantities(unittest.TestCase):
    def exercise(self, code, tables):
        original = deepcopy(tables)
        result = review(code, HEADER, tables)
        self.assertEqual(original, tables)
        encode(result)
        refs = {table: {row["id"] for row in records} for table, records in tables.items()}
        keys = set()
        for row in result["rows"]:
            valid_id(row["rule"])
            self.assertTrue(row["recipient"].strip())
            self.assertTrue(row["links"])
            for table, key in row["links"]:
                self.assertIn(key, refs[table])
            keys.add((row["subject"], row["rule"]))
        self.assertEqual(len(keys), len(result["rows"]))
        return result

    def test_nine_acceptance_cases(self):
        for code, spec in sample.cases().items():
            for phase in ("base", "invalid", "revised"):
                with self.subTest(code=code, phase=phase):
                    tables, expected = spec[phase]
                    doc = self.exercise(code, tables)
                    for path, value in expected.items():
                        actual = doc
                        for name in path.split("."):
                            actual = actual[int(name)] if isinstance(actual, list) else actual[name]
                        self.assertEqual(actual, value, path)
                    holds = [r["subject"] for r in doc["rows"] if r["outcome"] != "pass"]
                    self.assertEqual(holds, [spec["key"]] if phase == "invalid" else [])

    def test_night_shift_boundary_includes_the_next_shift_only(self):
        tables = _case("R05")
        doc = self.exercise("R05", tables)
        older, next_shift = doc["data"]["totals_by_machine_shift"][1:3]
        self.assertEqual((older["issued_l"], older["returned_l"], older["net_l"]), (40, 5, 35))
        self.assertEqual((next_shift["shift_id"], next_shift["issued_l"]), ("S3", 8))
        boundary = next(row for row in tables["fuel_tickets"] if row["id"] == "P-BOUND")
        boundary.update(machine_log_id="LOG-06-S2", shift_id="S2")
        doc = self.exercise("R05", tables)
        self.assertIsNone(_row(doc, "P-BOUND")["counted_l"])
        self.assertEqual(_row(doc, "P-40")["counted_l"], 40)
        self.assertFalse(doc["data"]["consumption_calculated"])

    def test_conflicting_duplicate_does_not_credit_either_value(self):
        tables = _case("R05")
        tables["fuel_tickets"][1]["quantity"] = 400
        doc = self.exercise("R05", tables)
        self.assertEqual((_row(doc, "P-40")["copies"], _row(doc, "P-40")["counted_l"]), (2, None))
        self.assertEqual(doc["summary"]["issued_l"], 40)
        self.assertEqual(_row(doc, "P-DAY")["counted_l"], 12)

    def test_overlapping_machine_log_blocks_only_that_machine(self):
        tables = _case("R05")
        tables["shifts"][2]["start_at"] = "2026-07-25T03:00:00+07:00"
        doc = self.exercise("R05", tables)
        self.assertEqual((_row(doc, "P-40")["outcome"], _row(doc, "P-BOUND")["outcome"]), ("unknown", "unknown"))
        self.assertEqual((_row(doc, "P-20")["counted_l"], _row(doc, "P-DAY")["counted_l"]), (20, 12))

    def test_fuel_wrong_unit_zone_or_offset_is_local(self):
        for patch in (dict(unit="m3"), dict(area="B5"), dict(occurred_at="2026-07-24T15:00:00Z"),
                      dict(log_revision="R02"), dict(quantity=True)):
            with self.subTest(patch=patch):
                tables = _case("R05")
                tables["fuel_tickets"][0].update(patch)
                tables["fuel_tickets"][1].update(patch)
                doc = self.exercise("R05", tables)
                self.assertEqual(_row(doc, "P-40")["outcome"], "unknown")
                self.assertEqual(_row(doc, "P-20")["counted_l"], 20)

    def test_missing_label_preserves_boxes_and_count_without_substituting_the_other_lot(self):
        tables = _case("R06", "invalid")
        tables["labels"].pop(0)
        doc = self.exercise("R06", tables)
        hold = _row(doc, "LOT50")
        self.assertEqual((hold["received_boxes"], hold["counted_ea"], hold["delta_ea"]), (3, 148, None))
        self.assertEqual((hold["book_ea"], hold["outcome"]), (None, "unknown"))
        self.assertEqual(_row(doc, "LOT40")["book_ea"], 40)

    def test_opened_box_and_return_use_verified_piece_counts(self):
        tables = _case("R06")
        opened = dict(tables["movements"][0], id="OPEN-01", ticket_no="OPEN-01", occurred_at="2026-07-24T09:00:00+07:00",
                      unit="ea", condition="opened", quantity=5, record="OPEN-01#2")
        returned = dict(opened, id="RETURN-01", ticket_no="RETURN-01", occurred_at="2026-07-24T10:00:00+07:00",
                        quantity=3, direction="return", record="RETURN-01#2")
        tables["movements"].extend([opened, returned, dict(returned, id="RETURN-01-copy")])
        tables["counts"][0]["quantity"] = 152
        doc = self.exercise("R06", tables)
        self.assertEqual((_row(doc, "LOT50")["book_ea"], _row(doc, "LOT50")["delta_ea"]), (152, 0))
        earlier = dict(returned, occurred_at="2026-07-24T07:01:00+07:00")
        tables["movements"][-2:] = [earlier, dict(earlier, id="RETURN-01-copy")]
        self.assertIsNone(_row(self.exercise("R06", tables), "LOT50")["book_ea"])

    def test_expired_label_or_wrong_location_keeps_the_independent_lot(self):
        for key, patch in (("labels", dict(effective_until="2026-07-24")), ("movements", dict(area="B5")),
                           ("movements", dict(condition="opened"))):
            with self.subTest(key=key, patch=patch):
                tables = _case("R06")
                tables[key][0].update(patch)
                doc = self.exercise("R06", tables)
                self.assertEqual(_row(doc, "LOT50")["outcome"], "unknown")
                self.assertEqual(_row(doc, "LOT40")["book_ea"], 40)

    def test_same_lot_in_two_areas_has_two_separate_position_rows(self):
        tables = _case("R06")
        tables["labels"].pop()
        for table in ("lots", "movements", "counts"):
            tables[table][1]["lot_id"] = "LOT50"
        tables["counts"][1]["quantity"] = 50
        doc = self.exercise("R06", tables)
        self.assertEqual([r["subject"] for r in doc["rows"]], ["LOT50@PACK-01", "LOT50@PACK-02"])
        self.assertEqual([r["book_ea"] for r in doc["rows"]], [150, 50])

    def test_repeated_masonry_copy_is_not_a_third_wall(self):
        tables = _case("R07")
        tables["work"].insert(0, dict(tables["work"][0], id="COPY-X18-A"))
        doc = self.exercise("R07", tables)
        self.assertEqual((_row(doc, "M18")["net_m2"], doc["summary"]["build_m2"]), (10, 18))

    def test_opening_correction_affects_only_the_authorized_face(self):
        tables = _case("R07")
        original = tables["openings"][0]
        extra = dict(original, id="OM18-B", opening_id="LO18-B", quantity=1,
                     applies_to=["A"], record="OC18B#2")
        tables["openings"].append(extra)
        doc = self.exercise("R07", tables)
        self.assertEqual([_row(doc, key)["net_m2"] for key in ("M18", "M18-A", "M18-B", "M19")], [10, 9, 10, 8])
        tables["openings"][1]["drawing_revision"] = "R02"
        doc = self.exercise("R07", tables)
        self.assertEqual([_row(doc, key)["net_m2"] for key in ("M18", "M18-A", "M18-B", "M19")], [10, None, 10, 8])

    def test_link_dates_revision_or_conflicting_quantity_does_not_merge_building(self):
        for table, patch in (("wall_links", dict(drawing_revision="R02")),
                             ("wall_links", dict(shift_id="S2")),
                             ("work", dict(gross_m2=13))):
            with self.subTest(patch=patch):
                tables = _case("R07")
                tables[table][0].update(patch)
                doc = self.exercise("R07", tables)
                self.assertIsNone(_row(doc, "M18")["net_m2"])
                self.assertEqual(doc["summary"]["plaster_m2"], 20)
                self.assertEqual(doc["summary"]["rework_plaster_m2"], 2)

    def test_wrong_masonry_face_unit_or_room_holds_only_that_face(self):
        for patch in (dict(room="P402"), dict(unit="m3"), dict(gross_m2=True)):
            with self.subTest(patch=patch):
                tables = _case("R07")
                tables["work"][2].update(patch)
                doc = self.exercise("R07", tables)
                self.assertIsNone(_row(doc, "M18-A")["net_m2"])
                self.assertEqual((_row(doc, "M18")["net_m2"], _row(doc, "M18-B")["net_m2"]), (10, 10))

    def test_duplicate_storage_id_and_wrong_table_structure_are_rejected(self):
        tables = _case("R06")
        tables["lots"].append(dict(tables["lots"][0]))
        with self.assertRaisesRegex(ValueError, "TRADE_QUANTITIES_DUPLICATE_ID"):
            review("R06", HEADER, tables)
        del tables["counts"]
        with self.assertRaisesRegex(ValueError, "TRADE_QUANTITIES_INPUT"):
            review("R06", HEADER, tables)


if __name__ == "__main__":
    unittest.main()
