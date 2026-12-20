"""Verify E05 and E06 through the normal Hub entry points in a local memory store."""

from copy import deepcopy
from datetime import date
from hashlib import sha256
from importlib.util import find_spec
from io import BytesIO
import unittest

from examples.workbench.design import as_built_case
from examples.workbench.delivery import delivery_case
from examples.workbench.extended import Scratch
from servers import runtime


SURVEY = "survey_point_compare"
DELIVERY = "cde_check_delivery"
DAY = "2026-07-24"
P01_COPY = b"ISO-10303-21;\n/* synthetic P01 byte stream */\nEND-ISO-10303-21;\n"
P02_COPY = b"ISO-10303-21;\n/* synthetic P02 byte stream */\nEND-ISO-10303-21;\n"


def _built():
    job = as_built_case()
    observed_id = job["args"]["observed_id"]
    observed = job["assets"][observed_id]
    control = job["assets"][job["args"]["control_id"]]["rows"]
    observed["rows"].append(dict(control[1], x=1004))
    for position, station in enumerate(("T07", "T08")):
        observed["rows"][position].update(station=station, date=DAY)
    observed["campaign_id"] = "hc-campaign"
    keys = ("survey_id", "point_id", "zone", "station", "date")
    job["assets"]["hc-campaign"] = dict(scope=observed["scope"], revision="S01", as_of=DAY,
                                       observed_id=observed_id, observed_revision=observed["revision"],
                                       rows=[{key: row[key] for key in keys} for row in observed["rows"]])
    return job


def _delivery():
    job = delivery_case()
    sources = job["assets"]["dl-evidence"]
    copies = {"arc-copy": P01_COPY, "str-copy": P02_COPY}
    for package, key in (("P01", "arc-copy"), ("P02", "str-copy")):
        digest = sha256(copies[key]).hexdigest()
        _row(sources["received"], package, field="package_id").update(sha256=digest, file_asset_id=key)
        _row(sources["checks"], package, field="package_id").update(sha256=digest)
    return job, copies


def _row(rows, key, *, field="subject"):
    result, = (row for row in rows if row[field] == key)
    return result


class EvidenceDesign(unittest.TestCase):
    def setUp(self):
        self.project = Scratch("read_only")
        self.addCleanup(self.project.connection.close)

    def run_job(self, tool, job, copies=None):
        for key, data in job["assets"].items():
            self.project.put("json", data, key)
        for key, raw in (copies or {}).items():
            self.project.put("ifc", raw, key)
        receipt = runtime.run(self.project, tool, job["args"])
        result = self.project.json(receipt["result_id"])
        self.assertEqual(len(self.project.rows(receipt["report_id"])), len(result["rows"]))
        self.assertEqual(self.project.kind(receipt["csv_id"]), "csv")
        return result

    def test_e05_matching_register_confirms_each_point(self):
        job = _built()
        result = self.run_job(SURVEY, job)
        p7 = _row(result["rows"], "P7")
        self.assertEqual((p7["dx_mm"], p7["dy_mm"], p7["dz_mm"]), (3, -2, 1))
        self.assertEqual((p7["outcome"], p7["coordinate_outcome"], p7["campaign_state"]), ("pass", "pass", "verified"))
        self.assertEqual((p7["campaign_source"], p7["campaign_station"], p7["campaign_date"]),
                         ("hc-campaign@S01#2", "T07", DAY))
        self.assertIn("hc-campaign", {source["id"] for source in result["trace"]["sources"]})
        self.assertEqual(result["summary"]["handoff_ready_points"], 2)

    def test_e05_wrong_station_and_future_date_retain_deltas_and_p8(self):
        job = _built()
        job["assets"][job["args"]["observed_id"]]["rows"][0].update(station="T99", date="2080-03-04")
        result = self.run_job(SURVEY, job)
        p7 = _row(result["rows"], "P7")
        p8 = _row(result["rows"], "P8")
        self.assertEqual((p7["outcome"], p7["coordinate_outcome"], p7["campaign_state"]), ("unknown", "pass", "mismatch"))
        self.assertEqual((p7["dx_mm"], p7["dy_mm"], p7["dz_mm"]), (3, -2, 1))
        self.assertEqual((p7["observed_station"], p7["campaign_station"]), ("T99", "T07"))
        self.assertIn("sau ngày chốt", p7["campaign_detail"])
        self.assertEqual((p8["outcome"], p8["dx_mm"], p8["handoff_ready"]), ("pass", 4, True))
        self.assertEqual((result["summary"]["coordinate_matched"], result["summary"]["handoff_ready_points"]), (2, 1))

    def test_e05_supported_correction_uses_a_new_observation_and_preserves_the_old(self):
        job = _built()
        old_id = job["args"]["observed_id"]
        job["assets"][old_id]["rows"][0].update(station="T99")
        before = self.run_job(SURVEY, job)
        self.assertEqual(_row(before["rows"], "P7")["campaign_state"], "mismatch")
        old_source = self.project.inspect(old_id)["sha256"]

        corrected = deepcopy(job)
        corrected["args"]["observed_id"] = "sd-hc-observed-r3"
        observed = deepcopy(corrected["assets"][old_id])
        observed.update(revision="R3", campaign_id="hc-campaign-s02")
        observed["rows"][0].update(station="T07")
        corrected["assets"]["sd-hc-observed-r3"] = observed
        register = deepcopy(corrected["assets"]["hc-campaign"])
        register.update(revision="S02", observed_id="sd-hc-observed-r3", observed_revision="R3")
        corrected["assets"]["hc-campaign-s02"] = register

        after = self.run_job(SURVEY, corrected)
        row = _row(after["rows"], "P7")
        self.assertEqual((row["campaign_source"], row["observation"], row["handoff_ready"]),
                         ("hc-campaign-s02@S02#2", "sd-hc-observed-r3@R3#2", True))
        self.assertEqual(self.project.inspect(old_id)["sha256"], old_source)
        self.assertEqual(self.project.json(old_id)["rows"][0]["station"], "T99")

    def test_e05_missing_campaign_preserves_legacy_coordinate_pass_without_handoff(self):
        job = as_built_case()
        result = self.run_job(SURVEY, job)
        p7 = _row(result["rows"], "P7")
        self.assertEqual((p7["outcome"], p7["campaign_state"], p7["handoff_ready"]), ("pass", "missing", False))
        job["assets"]["new-observation"] = deepcopy(job["assets"][job["args"]["observed_id"]])
        job["args"]["observed_id"] = "new-observation"
        job["assets"]["new-observation"]["rows"][0].update(station="T99", date="2080-03-04")
        p7 = _row(self.run_job(SURVEY, job)["rows"], "P7")
        self.assertEqual((p7["outcome"], p7["dx_mm"], p7["campaign_state"]), ("unknown", 3, "missing"))

    def test_e05_ambiguous_register_row_is_local(self):
        job = _built()
        rows = job["assets"]["hc-campaign"]["rows"]
        rows.append(dict(rows[0], station="T99"))
        result = self.run_job(SURVEY, job)
        p7 = _row(result["rows"], "P7")
        self.assertEqual((p7["outcome"], p7["campaign_state"], p7["campaign_source"]),
                         ("unknown", "ambiguous", "hc-campaign@S01#2 | hc-campaign@S01#4"))
        self.assertTrue(_row(result["rows"], "P8")["handoff_ready"])

    @unittest.skipUnless(find_spec("openpyxl"), "optional XLSX reader")
    def test_e05_reads_date_cells_from_an_observed_workbook(self):
        from openpyxl import Workbook

        job = _built()
        observed = job["assets"][job["args"]["observed_id"]]
        rows = observed.pop("rows")
        observed["table_id"] = "hc-xlsx"
        book = Workbook()
        names = list(rows[0])
        book.active.append(names)
        for row in rows:
            book.active.append([date.fromisoformat(row[key]) if key == "date" else row[key] for key in names])
        buffer = BytesIO()
        book.save(buffer)
        book.close()
        self.project.put("xlsx", buffer.getvalue(), "hc-xlsx")
        p7 = _row(self.run_job(SURVEY, job)["rows"], "P7")
        self.assertEqual((p7["campaign_state"], p7["observed_date"], p7["handoff_ready"]), ("verified", DAY, True))

    def test_e06_equal_hashes_verify_the_bytes_at_registered_ids(self):
        job, copies = _delivery()
        result = self.run_job(DELIVERY, job, copies)
        p01 = _row(result["rows"], "P01")
        self.assertEqual((p01["outcome"], p01["catalog_outcome"], p01["content_state"]), ("pass", "pass", "checked"))
        self.assertEqual(p01["received_copy_sha256"], sha256(P01_COPY).hexdigest())
        self.assertTrue(p01["file_handoff_ready"])
        recorded = {s["id"]: s["kind"] for s in result["trace"]["sources"]}
        self.assertEqual((recorded["arc-copy"], recorded["str-copy"]), ("ifc", "ifc"))
        self.assertEqual(result["summary"]["file_handoff_ready"], 2)

    def test_e06_different_report_hash_holds_only_p01_even_with_same_catalogue(self):
        job, copies = _delivery()
        check = _row(job["assets"]["dl-evidence"]["checks"], "P01", field="package_id")
        check["sha256"] = sha256(P02_COPY).hexdigest()
        result = self.run_job(DELIVERY, job, copies)
        p01 = _row(result["rows"], "P01")
        self.assertEqual((p01["outcome"], p01["catalog_outcome"], p01["content_state"]), ("fail", "pass", "mismatch"))
        self.assertFalse(p01["file_handoff_ready"])
        self.assertTrue(_row(result["rows"], "P02")["file_handoff_ready"])
        self.assertNotIn("arc-copy", {source["id"] for source in result["trace"]["sources"]})

    def test_e06_both_claimed_hashes_cannot_override_different_bytes(self):
        job, copies = _delivery()
        copies["arc-copy"] = P02_COPY
        result = self.run_job(DELIVERY, job, copies)
        p01 = _row(result["rows"], "P01")
        self.assertEqual(p01["content_state"], "mismatch")
        self.assertEqual(p01["received_copy_sha256"], sha256(P02_COPY).hexdigest())
        self.assertEqual(p01["received_sha256"], p01["checked_sha256"])
        self.assertTrue(_row(result["rows"], "P02")["file_handoff_ready"])

    def test_e06_correction_records_new_inspection_and_reads_both_copies(self):
        job, copies = _delivery()
        check = _row(job["assets"]["dl-evidence"]["checks"], "P01", field="package_id")
        check["sha256"] = sha256(P02_COPY).hexdigest()
        before = self.run_job(DELIVERY, job, copies)
        self.assertEqual(_row(before["rows"], "P01")["content_state"], "mismatch")
        corrected = deepcopy(job)
        corrected["args"]["review_evidence_id"] = "dl-evidence-corrected"
        revision = deepcopy(corrected["assets"]["dl-evidence"])
        corrected["assets"]["dl-evidence-corrected"] = revision
        checked = _row(revision["checks"], "P01", field="package_id")
        checked.update(record_id="BB-P01B", sha256=sha256(P01_COPY).hexdigest(), file_asset_id="arc-reviewed-copy")
        after = self.run_job(DELIVERY, corrected, {**copies, "arc-reviewed-copy": P01_COPY})
        p01 = _row(after["rows"], "P01")
        self.assertEqual((p01["record"], p01["content_state"], p01["file_handoff_ready"]), ("BB-P01B", "checked", True))
        self.assertEqual(p01["checked_copy_sha256"], p01["received_copy_sha256"])
        evidence = self.project.json("dl-evidence")["checks"]
        self.assertEqual(_row(evidence, "P01", field="package_id")["sha256"], sha256(P02_COPY).hexdigest())

    def test_e06_without_copy_catalogue_result_is_retained_separately(self):
        job, copies = _delivery()
        result = self.run_job(DELIVERY, job, {"str-copy": copies["str-copy"]})
        p01 = _row(result["rows"], "P01")
        self.assertEqual((p01["outcome"], p01["catalog_outcome"], p01["content_state"]), ("unknown", "pass", "missing"))
        self.assertEqual(p01["received_file_asset_id"], "arc-copy")
        self.assertTrue(_row(result["rows"], "P02")["file_handoff_ready"])

    def test_e06_file_asset_id_cannot_be_a_filesystem_path(self):
        job, copies = _delivery()
        _row(job["assets"]["dl-evidence"]["received"], "P01", field="package_id")["file_asset_id"] = "../walls.ifc"
        result = self.run_job(DELIVERY, job, copies)
        p01 = _row(result["rows"], "P01")
        self.assertEqual((p01["catalog_outcome"], p01["content_state"], p01["file_handoff_ready"]),
                         ("pass", "missing", False))
        self.assertNotIn("arc-copy", {source["id"] for source in result["trace"]["sources"]})
        self.assertTrue(_row(result["rows"], "P02")["file_handoff_ready"])

    def test_e06_legacy_catalogue_pass_does_not_certify_content(self):
        result = self.run_job(DELIVERY, delivery_case())
        p01 = _row(result["rows"], "P01")
        self.assertEqual((p01["outcome"], p01["content_state"], p01["file_handoff_ready"]),
                         ("pass", "metadata_only", False))


if __name__ == "__main__":
    unittest.main()
