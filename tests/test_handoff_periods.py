"""Verify both ends of the synthetic R17/R01 → R18 amendments via the read-only runtime."""
from copy import deepcopy
from hashlib import sha256
import json
import unittest

from examples.workbench import handoff_periods as periods, replay


def _digest(obj):
    return sha256(json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True,
                             separators=(",", ":")).encode("utf-8")).hexdigest()


def _record(route):
    requests, reports = {}, {}

    def invoke(code, stage, **tables):
        requests[code, stage] = deepcopy(tables)
        doc = reports[code, stage] = replay.run_role(code, stage, **tables)
        return doc

    return route(invoke), requests, reports


class PeriodHandoffs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.alloc, cls.alloc_requests, cls.alloc_docs = _record(periods._allocation)
        cls.clock, cls.clock_requests, cls.clock_docs = _record(periods._clock)

    def test_reproducible_sources(self):
        self.assertEqual(periods.run(), {"L01": self.alloc, "L04": self.clock})
        for route, requests, reports, sender in (
                (self.alloc, self.alloc_requests, self.alloc_docs, "R17"),
                (self.clock, self.clock_requests, self.clock_docs, "R01")):
            self.assertEqual((route["sender"], route["recipient"]), (sender, "R18"))
            self.assertTrue(all(value is True for value in route["checks"].values()))
            self.assertEqual(len({r["id"] for r in route["sources"]}), 4)
            self.assertEqual([r["sha256"] for r in route["sources"]],
                             [_digest(requests[sender, "base"]), _digest(requests[sender, "revised"]),
                              _digest(reports["R18", "base"]), _digest(reports["R18", "revised"])])

    def test_certificate_and_two_anchored_corrections(self):
        self.assertEqual(self.alloc["changed"], {"M01_accepted_m2": [32, 33], "M02_accepted_m2": [26, 25]})
        self.assertEqual(self.alloc["unchanged"]["accepted_m2"], 50 + 10 + 3*4)
        self.assertEqual(self.alloc["unchanged"]["pending_m2"], 30 + 25 + 10 + 3*5 - 72)
        previous = self.alloc_requests["R18", "base"]["acceptance"]
        updated = self.alloc_requests["R18", "revised"]["acceptance"]
        self.assertEqual([row for row in updated if row["period"] == "OLD"],
                         [row for row in previous if row["period"] == "OLD"])
        self.assertEqual([(r["replaces"], r["confirmed_by"], r["Accepted"]) for r in updated if "replaces" in r],
                         [("BB-50-01-M01@PB-01", "PB-02#2", 29), ("BB-50-01-M02@PB-01", "PB-02#3", 21)])
        self.assertEqual([r["adjustment"] for r in self.alloc["detail"]["corrections"]], [1, -1])
        for stage in ("base", "revised", "invalid"):
            self.assertEqual(periods._line(self.alloc_docs["R18", stage], "M03")["accepted"], 10 + 4)

    def test_wrong_line_and_excess_allocation_do_not_release(self):
        rejected = self.alloc_docs["R17", "invalid"]
        self.assertEqual(rejected["summary"]["held_certificates"], 1)
        self.assertEqual(rejected["summary"]["accepted_m2"], 10)
        denied = self.alloc_docs["R18", "invalid"]
        self.assertIsNone(periods._line(denied, "M01")["accepted"])
        self.assertEqual(periods._line(denied, "M02")["accepted"], 25)

    def test_corrected_hours_do_not_accumulate(self):
        detail = self.clock["detail"]
        self.assertEqual(detail["replacement"]["replaces_sha256"], _digest(detail["previous"]))
        self.assertGreater(detail["replacement"]["received_at"], detail["cutoff"])
        self.assertEqual(self.clock["changed"], dict(B5_hours=[4, 3], B5_m2_per_hour=[12/4, 12/3],
                                                      B5_required_hours=[48/3, 48/4]))
        for stage, hours, revision in (("base", 4, "R04"), ("revised", 3, "R05")):
            tables = self.clock_requests["R18", stage]
            self.assertEqual(tables["periods"][1]["revision"], revision)
            self.assertEqual(tables["periods"][1]["as_of"], "2026-07-24")
            self.assertEqual([r["ActualHours"] for r in tables["hours"] if r["BOQ"] == "B5"], [hours])
            self.assertEqual(sum(r["ActualHours"] for r in tables["hours"]), 6 + hours + 2)
            self.assertEqual(periods._line(self.clock_docs["R18", stage], "B5")["accepted"], 38 + 10)

    def test_wrong_hour_unit_only_holds_time(self):
        denied = self.clock_docs["R18", "invalid"]
        b5 = periods._line(denied, "B5")
        self.assertIsNone(b5["required_hours"])
        self.assertTrue(b5["ready"])
        self.assertFalse(b5["hours_ready"])
        self.assertEqual(b5["period_actual"], 12)
        for key in ("B4", "B6"):
            self.assertEqual(periods._line(denied, key), periods._line(self.clock_docs["R18", "base"], key))

    def test_correction_needs_original_proof_and_authority(self):
        for field, forged in (("authority", ""), ("replaces_sha256", "0"*64), ("replaces", "CLOCK-H-P9-B6"),
                              ("received_at", "2026-07-24T17:59:00+07:00")):
            old, new = periods._clock_packets()
            replay.one(new["labor"], id="H-P2-B5")[field] = forged
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "^L04_CORRECTION_EVIDENCE$"):
                periods._clock_change(old, new)
        old, new = periods._clock_packets()
        replay.one(new["labor"], id="H-P9-B6")["end"] = "2026-07-24T17:00:00+07:00"
        with self.assertRaisesRegex(ValueError, "^L04_UNRELATED_CLOCK_CHANGE$"):
            periods._clock_change(old, new)

    def test_rehashed_wrong_request_not_accepted(self):
        def substitute(code, stage, **tables):
            if code == "R18" and stage == "revised":
                tables["hours"][0]["AssignmentUID"] = "ASG-ANOTHER"
            return replay.run_role(code, stage, **tables)

        for route in (periods._allocation, periods._clock):
            with self.subTest(route=route.__name__), self.assertRaisesRegex(ValueError, "^HANDOFF_PERIOD_SOURCE$"):
                route(substitute)

    def test_independent_balance_catches_changed_results(self):
        for route, code, key, field, value, expected in (
                (periods._allocation, "R17", "BB50", "verified_quantity", 49, "L01_FRONT_EVIDENCE"),
                (periods._allocation, "R18", "M01", "accepted", 32, "L01_RECIPIENT_BALANCE"),
                (periods._clock, "R01", "TO-B", "", 240, "L04_TEAM_MINUTES"),
                (periods._clock, "R18", "B5", "productivity", 3, "L04_RECEIVER_RECONCILIATION"),
                (periods._clock, "R18", "B4", "actual_hours", 5, "L04_NEIGHBOUR_CHANGED")):
            def inconsistent(role, stage, **tables):
                doc = replay.run_role(role, stage, **tables)
                if role == code and stage == "revised":
                    if role == "R01":
                        doc["data"]["crew_minutes"][key] = value
                    elif role == "R17":
                        replay.one(doc["rows"], subject=key, rule="shift_allocation")[field] = value
                    else:
                        periods._line(doc, key)[field] = value
                return doc

            with self.subTest(code=code, key=key), self.assertRaisesRegex(ValueError, "^"+expected+"$"):
                route(inconsistent)


if __name__ == "__main__":
    unittest.main()
