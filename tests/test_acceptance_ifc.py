"""IFC worker checks on approved synthetic fixtures and standalone receipt checks."""
from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from examples.acceptance import ifc


class ReceiptTests(unittest.TestCase):
    def test_guide_without_site_packages(self):
        script = ("from examples.acceptance.ifc import public_ifc; "
                  "print(len(public_ifc()['cases']))")
        result = subprocess.check_output([sys.executable, "-B", "-S", "-c", script], cwd=ifc.ROOT)
        self.assertEqual(result.strip(), b"11")

    def test_receipt_scope(self):
        receipt = ifc.public_ifc()
        self.assertTrue(receipt["synthetic"])
        self.assertEqual([(s["schema"], s["elements"], s["roots"]) for s in receipt["schemas"]],
                         [("IFC2X3", 1, 11), ("IFC4", 12, 24), ("IFC4X3_ADD2", 1, 11)])
        for row in receipt["schemas"]:
            self.assertTrue(row["roundtrip"])
            self.assertEqual((row["length_unit"], row["validation_errors"]), ("METRE", 0))
        for path in receipt["sources"]:
            self.assertFalse(Path(path).is_absolute())
            self.assertNotIn("..", Path(path).parts)

    def test_w01_subjects_match_existing_skill_report(self):
        page = json.loads((ifc.ROOT / "examples/ids-page.json").read_bytes())
        expected = {r["detail"].split()[-1]: r["subject"] for r in page["output"]["rows"]}
        self.assertEqual(ifc.public_ifc()["w01"], expected)

    def test_drift_in_fixture_or_worker(self):
        read = Path.read_bytes
        for name, code in (("walls.ids", "IFC_FIXTURE_CHANGED"), ("openbim.py", "IFC_RECEIPT_MISMATCH")):
            with self.subTest(name=name), patch.object(
                Path, "read_bytes", lambda path: read(path) + (b" " if path.name == name else b"")
            ), self.assertRaisesRegex(ValueError, code):
                ifc.public_ifc()

    def test_altered_or_extra_public_fields_rejected(self):
        for field in ("cases", "sources", "local_path"):
            altered = ifc.public_ifc()
            altered[field] = "unexpected"
            with self.subTest(field=field), patch.object(ifc, "RESULT") as receipt:
                receipt.read_bytes.return_value = ifc._encoded(altered)
                with self.assertRaisesRegex(ValueError, "IFC_RECEIPT_MISMATCH"):
                    ifc.public_ifc()

    def test_scope_and_property_errors_are_separate(self):
        rows = {r["id"]: r for r in ifc.public_ifc()["cases"]}
        for key, values in {
            "w01": ("fail", 12, 2, 0, 2),
            "w01_pass": ("pass", 12, 0, 0, 0),
            "wrong_version": ("incomplete", 0, 0, 1, 1),
            "empty_required": ("fail", 0, 0, 0, 1),
            "empty_optional": ("pass", 0, 0, 0, 1),
            "prohibited_property": ("fail", 12, 10, 0, 10),
            "prohibited_scope": ("fail", 0, 0, 0, 12),
            "duplicate_guid": ("fail", None, None, None, 2),
            "invalid_xsd": ("rejected", None, None, None, None),
            "dtd": ("rejected", None, None, None, None),
            "unsupported_schema": ("unsupported", None, None, None, None),
        }.items():
            self.assertEqual(tuple(rows[key][k] for k in ("verdict", "checked", "failed", "skipped", "findings")),
                             values, key)


@unittest.skipUnless(all(find_spec(p) for p in ifc.ENGINES), "requires requirements-phase1.txt")
class EngineTests(unittest.TestCase):
    def test_replay_offline_and_cli_bytes(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError("DNS")) as dns, \
                patch("socket.socket.connect", side_effect=AssertionError("network")) as connect:
            observed = ifc.run()
        dns.assert_not_called()
        connect.assert_not_called()
        self.assertEqual(observed, ifc.public_ifc())
        raw = subprocess.check_output([sys.executable, "-B", "-m", "examples.acceptance.ifc"], cwd=ifc.ROOT)
        self.assertEqual(raw, ifc.RESULT.read_bytes())

    def test_reject_changed_local_xsd(self):
        with patch.object(ifc, "XSD", "0" * 64), self.assertRaisesRegex(ValueError, "IDS_XSD_HASH"):
            ifc.run()

    def test_wrong_guid_even_with_right_failure_count(self):
        files = ifc._inputs()
        swapped = files["walls.ifc"].replace(ifc.MISSING.encode(), b"0RnlfrytyTedv8Kx5PLsRY")
        with self.assertRaisesRegex(ValueError, "IDS_RESULT_MISMATCH"):
            ifc._ids(swapped, files["walls.ids"], ("fail", 12, 2, 0),
                     [(ifc.MISSING, "fail", "Pset_WallCommon.FireRating is absent"),
                      (ifc.EMPTY, "fail", "Pset_WallCommon.FireRating is empty")])

    def test_invalid_ids_must_be_rejected_for_the_expected_reason(self):
        files = ifc._inputs()
        with self.assertRaisesRegex(ValueError, "IFC_EXPECTED_REJECTION"):
            ifc._rejected(files["walls.ifc"], files["walls.ids"], "without DTD")
        with self.assertRaisesRegex(ValueError, "IFC_UNEXPECTED_REJECTION"):
            ifc._rejected(files["walls.ifc"], b"<!DOCTYPE ids>", "XMLSchemaValidationError")


if __name__ == "__main__":
    unittest.main()
