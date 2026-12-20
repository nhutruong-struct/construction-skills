"""R31 · Prove the hashes are evidence from bytes, and downstream links are version-scoped."""
from base64 import b64decode, b64encode
from copy import deepcopy
from hashlib import sha256
import unittest

from examples.workbench import delivery_versions as demo
from servers import delivery_versions as server


def review(tables, mode="sample"):
    header = dict(project="DEMO", scope="B", as_of="2026-07-31", mode=mode)
    return server.review("R31", header, tables)


def version(t, table):
    return next(r for r in t[table] if r["package"] == "P01" and r["version"] == "V03")


class DeliveryVersions(unittest.TestCase):
    def test_cases_and_real_digests(self):
        sample = demo.cases()["R31"]
        for stage in ("base", "invalid", "revised"):
            tables, expected = sample[stage]
            original = deepcopy(tables)
            doc = review(tables)
            self.assertEqual(tables, original)
            for path, target in expected.items():
                item = doc
                for key in path.split("."):
                    item = item[int(key) if key.isdecimal() else key]
                self.assertEqual(item, target, (stage, path))
            for key in ("violations", "unassigned"):
                self.assertIs(type(doc["summary"][key]), int)
            self.assertEqual(doc["rows"][1]["outcome"], "pass")
            self.assertEqual(doc["rows"][2]["outcome"], "unknown")
            self.assertTrue(all(r["recipient"] and r["links"] for r in doc["rows"]))
            for row in tables["files"]:
                raw = b64decode(row["content_base64"], validate=True)
                self.assertIn(b"FILE_SCHEMA(('IFC4'))", raw)
                self.assertEqual(row["sha256"], sha256(raw).hexdigest())
                self.assertNotIn(row["content_base64"], str(doc))

    def test_identical_name_and_revision_different_bytes(self):
        t = demo.changed_file(reviewed=False)
        doc = review(t)
        old, new = t["files"][:2]
        self.assertEqual((old["name"], old["revision"]), (new["name"], new["revision"]))
        self.assertNotEqual(old["sha256"], new["sha256"])
        held = doc["data"]["files"][0]
        self.assertEqual(held["previous_sha256"], old["sha256"])
        self.assertEqual(held["received_sha256"], new["sha256"])
        self.assertFalse(held["verified"])
        self.assertFalse(doc["data"]["sheet_links"])
        self.assertFalse(doc["data"]["reopen"])
        self.assertNotIn("EQ-01", {a["asset_id"] for a in doc["data"]["assets"]})
        t = demo.changed_file()
        version(t, "files")["content_base64"] = old["content_base64"]
        doc = review(t)
        self.assertFalse(doc["data"]["files"][0]["verified"])
        self.assertEqual(doc["data"]["files"][0]["sha256"], old["sha256"])

    def test_no_metadata_fallback_and_no_etag_substitution(self):
        for field, value in (("authorized", 1), ("authorized", False), ("content_base64", ""),
                             ("content_base64", "not-base64"), ("path", "sample.ifc")):
            t = demo.changed_file()
            version(t, "files")[field] = value
            d = review(t)
            self.assertEqual(d["data"]["files"][0]["verification"], "metadata_only")
            self.assertIn("danh mục", d["rows"][0]["detail"])
            self.assertEqual(d["rows"][1]["outcome"], "pass")
        t = demo.changed_file()
        t.pop("files")
        self.assertEqual(review(t)["summary"]["metadata_only"], 3)
        for name in ("files", "receipts", "reviews"):
            t = demo.changed_file()
            row = version(t, name)
            row["etag"] = row.pop("sha256")
            self.assertFalse(review(t)["data"]["files"][0]["verified"])

    def test_wrong_source_scope_date_or_reviewer(self):
        for name, field, value in (
                ("team_plans", "confirmed", False), ("team_plans", "owner", "X"), ("files", "project", "OTHER"),
                ("receipts", "name", "P02.ifc"), ("receipts", "file_id", "IFC-02"),
                ("receipts", "date", "2026-07-22"), ("reviews", "date", "2026-08-01"),
                ("reviews", "reviewer", "CHECK-02"), ("reviews", "milestone", "M1"),
                ("reviews", "receipt_id", "RC-P01-V02"), ("reviews", "replaces", "QC-P02-V02"),
                ("reviews", "outcome", "pending"), ("reviews", "authority", None)):
            with self.subTest(name=name, field=field):
                t = demo.changed_file()
                version(t, name)[field] = value
                doc = review(t)
                self.assertEqual(doc["rows"][0]["outcome"], "unknown")
                self.assertFalse(doc["data"]["reopen"])
                self.assertFalse(doc["data"]["sheet_links"])

    def test_downstream_replay_and_stale_node(self):
        t = demo.changed_file()
        d = review(t)["data"]
        self.assertEqual(d["reopen"], ["P04", "P05"])
        self.assertEqual({r["to_package"] for r in d["forwarded"] if not r["reopen"]}, {"P06"})
        t["dependencies"].reverse()
        self.assertEqual(review(t)["data"]["reopen"], ["P04", "P05"])
        for key in ("version", "file_id", "review_id", "sha256"):
            copy = deepcopy(t)
            copy["dependencies"][1]["source"][key] = "1"*64
            self.assertEqual(review(copy)["data"]["reopen"], ["P04"])
        t["dependencies"][-1]["source"]["sha256"] = "0"*64
        self.assertFalse(review(t)["data"]["reopen"])

    def test_asset_mapping_origin_and_separate_sheet_evidence(self):
        t = demo.changed_file()
        d = review(t)["data"]
        x, = d["asset_changes"]
        self.assertEqual((x["asset_id"], x["from_room"], x["to_room"]), ("EQ-01", "P101", "P201"))
        eq2, = [r for r in d["assets"] if r["asset_id"] == "EQ-02"]
        self.assertEqual((eq2["level"], eq2["room"]), ("L2", "P102"))
        link, = d["sheet_links"]
        self.assertEqual((link["sheet"], link["sheet_revision"]), ("KT-01", "R04"))
        self.assertEqual(link["receipt_id"], version(t, "receipts")["id"])
        self.assertEqual(link["sha256"], eq2["sha256"])
        t["sheet_links"][0]["receipt_id"] = "PERMIT-RECEIPT"
        bad = review(t)
        self.assertFalse(bad["data"]["sheet_links"])
        self.assertEqual(bad["summary"]["ready"], 2)

    def test_missing_spatial_relationship_and_wrong_mode(self):
        t = demo.changed_file()
        row = version(t, "files")
        raw = b64decode(row["content_base64"]).replace(b"(#13),#12", b"(#13),#22")
        row["content_base64"] = b64encode(raw).decode("ascii")
        for table in ("files", "receipts", "reviews", "sheet_links"):
            version(t, table)["sha256"] = sha256(raw).hexdigest()
        self.assertFalse(review(t)["data"]["files"][0]["verified"])
        # A project package only checks the supplied file evidence, not general IFC semantics.
        doc = review(t, mode="project")
        self.assertTrue(doc["data"]["files"][0]["verified"])
        self.assertFalse(doc["data"]["assets"])
        self.assertIsNone(doc["data"]["asset_changes"])
        self.assertIsNone(doc["summary"]["moved_assets"])
        self.assertEqual(doc["data"]["files"][0]["asset_location_check"], "not_checked")
        self.assertIn("Chưa xác minh tầng", doc["rows"][0]["detail"])

    def test_duplicate_version_and_duplicate_record_id(self):
        t = demo.changed_file()
        t["reviews"].append(dict(version(t, "reviews"), id="OTHER"))
        self.assertFalse(review(t)["data"]["files"][0]["verified"])
        t["reviews"].append(dict(version(t, "reviews")))
        with self.assertRaisesRegex(ValueError, "DELIVERY_VERSION_DUPLICATE_ID"):
            review(t)
