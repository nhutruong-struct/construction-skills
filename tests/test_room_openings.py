"""Door and fitted-furniture reviews using independent measured facts."""

from copy import deepcopy
import unittest

from examples.workbench.room_openings import cases, room_change
from servers.room_openings import review
from servers.storage import encode


HEADER = dict(project="DEMO", scope="B", revision="A", as_of="2026-07-31", mode="sample")


def _by_id(rows, key):
    result, = [row for row in rows if row["id"] == key]
    return result


class RoomOpenings(unittest.TestCase):
    def _run(self, code, tables):
        original = deepcopy(tables)
        doc = review(code, HEADER, tables)
        self.assertEqual(tables, original)
        encode(doc)
        table_ids = {name: {row["id"] for row in rows} for name, rows in tables.items()}
        for row in doc["rows"]:
            self.assertTrue(row["recipient"])
            for table, key in row["links"]:
                self.assertIn(key, table_ids[table])
        return doc

    def test_six_receipts_hold_only_target_and_undo_one_change(self):
        for code, spec in cases().items():
            for phase in ("base", "invalid", "revised"):
                with self.subTest(code=code, phase=phase):
                    tables, expected = spec[phase]
                    doc = self._run(code, tables)
                    for path, wanted in expected.items():
                        result = doc
                        for segment in path.split("."):
                            result = result[int(segment)] if isinstance(result, list) else result[segment]
                        self.assertEqual(result, wanted, path)
                    held = [r["subject"] for r in doc["rows"] if r["outcome"] != "pass"]
                    self.assertEqual(held, [spec["key"]] if phase == "invalid" else [])

    def test_shared_room_change_and_measured_issue_independent(self):
        data = room_change()
        for code, tables in data.items():
            with self.subTest(code=code):
                doc = self._run(code, tables)
                self.assertEqual(doc["data"]["sheets_to_review"], ["A-01"])
                current = doc["rows"][0]
                self.assertEqual((current["room"], current["level"], current["view_id"], current["epoch"]),
                                 ("P201", "L1", "AV-01", "E2"))
                self.assertIn(["room_aliases", "PT-P101"], current["links"])
                self.assertIn(["epochs", "SURVEY-E1"], current["links"])
                self.assertIn(["epochs", "SURVEY-E2"], current["links"])
                stable = doc["rows"][-1]
                self.assertEqual((stable["room"], stable["sheet"], stable["epoch"], stable["outcome"]),
                                 ("P102", "A-02", "E1", "pass"))
        doors = self._run("R24", data["R24"])["rows"]
        self.assertEqual([r["outcome"] for r in doors], ["fail", "fail", "pass"])
        self.assertEqual(doors[0]["swing_mismatches"], ["elevation"])
        self.assertEqual((doors[1]["previous_width_mm"], doors[1]["measured_width_mm"],
                          doors[1]["width_delta_mm"], doors[1]["measurement_change_mm"]),
                         (900, 850, -50, -50))
        first = self._run("R25", data["R25"])["rows"][0]
        self.assertEqual((first["required_width_mm"], first["measured_width_mm"], first["width_delta_mm"]),
                         (1206, 1192, -14))
        self.assertFalse(first["released"])

    def test_missing_or_unconfirmed_alias_does_not_relabel_independent_room(self):
        for change in ({"confirmed": False}, {"after_revision": "A03"}, {"level": "L2"},
                       {"verified_on": "2026-08-01"}):
            with self.subTest(change=change):
                data = cases()["R24"]["base"][0]
                data["room_aliases"][0].update(change)
                doc = self._run("R24", data)
                self.assertEqual([r["outcome"] for r in doc["rows"]], ["unknown", "unknown", "pass"])

    def test_missing_view_orientation_is_unknown_even_with_matching_sizes(self):
        data = cases()["R24"]["invalid"][0]
        _by_id(data["orientations"], "OR-ELEV-1")["view_id"] = "OTHER"
        doc = self._run("R24", data)
        row = doc["rows"][0]
        self.assertEqual(row["outcome"], "unknown")
        self.assertIsNone(row["compared_swings"]["elevation"])
        self.assertEqual(row["swing_mismatches"], [])

    def test_wrong_dimension_kind_is_not_measured_as_difference(self):
        data = cases()["R24"]["base"][0]
        data["plans"][0].update(width_mm=850, dimension_kind="rough")
        doc = self._run("R24", data)
        first = doc["rows"][0]
        self.assertEqual(first["outcome"], "unknown")
        self.assertNotIn("plan", first["dimensions"])
        self.assertEqual(doc["summary"]["matched"], 2)

    def test_affected_elevation_gets_its_own_sheet(self):
        data = cases()["R24"]["invalid"][0]
        data["door_register"][0]["elevation_sheet"] = "A-17"
        data["elevations"][0]["sheet"] = "A-17"
        _by_id(data["orientations"], "OR-ELEV-1")["sheet"] = "A-17"
        doc = self._run("R24", data)
        self.assertEqual(doc["data"]["sheets_to_review"], ["A-17"])

    def test_absent_cabinet_top_holds_only_that_cabinet(self):
        data = cases()["R25"]["invalid"][0]
        data["measurements"].remove(_by_id(data["measurements"], "T-1-E2-TOP"))
        doc = self._run("R25", data)
        first = doc["rows"][0]
        self.assertEqual([r["outcome"] for r in doc["rows"]], ["unknown", "pass"])
        self.assertIsNone(first["width_delta_mm"])
        self.assertEqual(first["measurements_mm"], {"BOTTOM": [1208, 2200, 650]})

    def test_bad_epoch_datum_or_units_cannot_be_used(self):
        for change in ({"datum": "M99"}, {"measured_on": "2026-07-21"}, {"unit": "cm"}, {"survey_revision": "M01"}):
            with self.subTest(change=change):
                data = cases()["R25"]["base"][0]
                _by_id(data["measurements"], "T-1-E2-TOP").update(change)
                doc = self._run("R25", data)
                self.assertEqual(doc["rows"][0]["outcome"], "unknown")
                self.assertEqual(doc["rows"][1]["outcome"], "pass")

    def test_rough_finish_is_deducted_once(self):
        data = cases()["R25"]["invalid"][0]
        top = _by_id(data["measurements"], "T-1-E2-TOP")
        first = self._run("R25", data)["rows"][0]
        self.assertEqual((first["measured_width_mm"], first["width_delta_mm"]), (1192, -14))
        top.update(finish_state="rough", width_mm=1200)
        first = self._run("R25", data)["rows"][0]
        self.assertEqual((first["measured_width_mm"], first["width_delta_mm"]), (1192, -14))

    def test_electrical_coordinate_outside_confirmed_box(self):
        data = cases()["R25"]["base"][0]
        data["electrical"][0]["x_mm"] = 160
        doc = self._run("R25", data)
        first = doc["rows"][0]
        self.assertEqual(first["outcome"], "fail")
        self.assertEqual(first["width_delta_mm"], 2)
        self.assertEqual(first["power_check"], dict(x_mm=160, z_mm=200, zone_mm=[50, 150, 100, 400], inside=False))
        self.assertEqual(doc["rows"][1]["outcome"], "pass")

    def test_wrong_historical_date_withholds_old_comparison_only(self):
        for code, spec in cases().items():
            with self.subTest(code=code):
                data = spec["base"][0]
                table = "door_register" if code == "R24" else "cabinets"
                data[table][0]["baseline_epoch"] = "E2"
                doc = self._run(code, data)
                self.assertEqual(doc["rows"][0]["outcome"], "pass")
                self.assertIsNone(doc["rows"][0]["previous_width_mm"])

    def test_duplicate_scope_does_not_select_by_input_order(self):
        data = cases()["R25"]["invalid"][0]
        original = _by_id(data["measurements"], "T-1-E2-TOP")
        data["measurements"].append(dict(original, id="COPY-TOP", width_mm=1250))
        self.assertEqual(self._run("R25", data)["rows"][0]["outcome"], "unknown")
        data["measurements"][-1]["id"] = original["id"]
        with self.assertRaisesRegex(ValueError, "ROOM_OPENINGS_DUPLICATE_ID"):
            self._run("R25", data)


if __name__ == "__main__":
    unittest.main()
