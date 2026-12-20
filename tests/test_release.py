"""Offline checks for release membership, reproducibility and integrity."""
from base64 import b64decode
from hashlib import sha256
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from servers import release


class ReleaseTests(unittest.TestCase):
    def test_never_leave_a_referenced_workbench_fixture_out_of_source(self):
        root = release.ROOT
        files = {release.PROJECT + "/tests/test_trade_shift_reviews.py":
                 b"from examples.workbench import qa_field"}
        for module in ("__init__.py", "qa_field.py"):
            path = "examples/workbench/" + module
            with self.subTest(missing=module):
                with self.assertRaisesRegex(ValueError, re.escape("Missing local dependency: " + path)):
                    release._check_local_imports(root, files)
            files[f"{release.PROJECT}/{path}"] = b""
        release._check_local_imports(root, files)

    def test_allowlist_rejects_private_and_ambiguous_paths(self):
        bad_entries = ("../index.html", "data/capture.json", "examples/test.rvt",
                       "servers/.ENV", "examples/COM1.txt", "LICENSE\nlicense")
        with TemporaryDirectory() as workspace:
            folder = Path(workspace).resolve()
            allowlist = folder / release.ALLOWLIST
            allowlist.parent.mkdir()
            for entry in bad_entries:
                with self.subTest(entry=entry):
                    allowlist.write_text(entry + "\n", encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "Invalid or duplicate"):
                        release._source_files(folder)

    def test_extract_requires_exact_members_and_content(self):
        with TemporaryDirectory() as workspace:
            folder = Path(workspace).resolve()
            archive = folder / "test.zip"
            output = folder / "out"
            release._write_zip(archive, {"index.html": b"page"})
            with self.assertRaisesRegex(ValueError, "Unexpected ZIP members"):
                release._extract(archive, {"other.html": b"page"}, output)
            with self.assertRaisesRegex(ValueError, "differs from release input"):
                release._extract(archive, {"index.html": b"swap"}, output)
            self.assertFalse(output.exists())

    def test_standalone_kit_links_stay_in_the_same_archive(self):
        for kit, factory in release.KITS.items():
            files = factory(release.ROOT)
            for name, data in files.items():
                if name.endswith(".md"):
                    for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", data.decode("utf-8")):
                        if not target.startswith(("https://", "http://", "#")):
                            with self.subTest(kit=kit, guide=name, path=target):
                                self.assertIn(target.split("#")[0], files)

    def test_release_can_be_reproduced_and_checked_from_extracted_source(self):
        from examples.field.navis_trial import public_navis

        with TemporaryDirectory() as workspace:
            first, second = (Path(workspace) / name for name in ("first", "second"))
            source, bbs, navis, link, cde, handover, acceptance = release._names()
            names = {source, bbs, navis, link, cde, handover, acceptance, release.INDEX, release.SUMS}
            release.build(first)
            release.build(second)
            self.assertEqual({path.name for path in first.iterdir()}, names)
            self.assertEqual({path.name for path in second.iterdir()}, names)
            for name in sorted(names):
                with self.subTest(name=name):
                    self.assertEqual((first / name).read_bytes(), (second / name).read_bytes())
            with ZipFile(first / source) as archive:
                for name in ("AGENTS.md", "HANDOFF.md", "COORDINATION.md", "ROADMAP.md"):
                    self.assertIn(f"construction-skills/{name}", archive.namelist())
            with ZipFile(first / bbs) as archive:
                self.assertEqual(len(archive.namelist()), 35)
                self.assertIn("KHO-THEP.md", archive.namelist())
                for rev in "AB":
                    self.assertIn(f"bbs-stock-{rev}.xlsx", archive.namelist())
                    for mode in ("stock", "empty", "missing"):
                        self.assertIn(f"bbs-stock-{rev}-{mode}.csv", archive.namelist())
                self.assertEqual(archive.read("bbs-review.csv"),
                                 (release.ROOT / release.BBS_SOURCES["bbs-review.csv"]).read_bytes())
            trial = public_navis()
            navis_hash = sha256((first / navis).read_bytes()).hexdigest()
            sums = (first / release.SUMS).read_text(encoding="ascii").splitlines()
            self.assertEqual(len(sums), len(names) - 1)
            self.assertIn(f"{navis_hash}  {navis}", sums)
            with ZipFile(first / handover) as archive:
                from examples.handover import trial as handover_trial
                from servers import fm_exchange
                self.assertEqual(len(archive.namelist()), 18)
                self.assertEqual(json.loads(archive.read("request.json")),
                                 dict(model_id="model", requirements_id="requirements", profile="fm"))
                for key in handover_trial.SCENARIOS:
                    result = handover_trial.evaluate(json.loads(archive.read(f"handover-{key}-input.json")))
                    self.assertEqual(json.loads(archive.read(f"handover-{key}-output.json")), result)
                    if key == "base":
                        package = result["fm"]["package"]
                        self.assertEqual(sha256(archive.read("equipment.ifc")).hexdigest(), package["source_sha256"])
                        self.assertTrue(fm_exchange.compare(package, archive.read("assets.csv"))["matched"])
                self.assertEqual(archive.read("review.xlsx"), (handover_trial.HERE / "review.xlsx").read_bytes())
            with ZipFile(first / acceptance) as archive:
                from examples.acceptance.roles import public_roles
                from examples.acceptance.shifts import public_shifts
                roles = public_roles()
                self.assertEqual(len(roles), 38)
                # 15 shared files and one receipt plus two logs for every public role.
                self.assertEqual(len(archive.namelist()), 15 + 3 * len(roles))
                self.assertEqual(json.loads(archive.read("shift-results.json")), public_shifts(roles))
                for key, item in roles.items():
                    self.assertEqual(json.loads(archive.read(f"{key}-review.json")), item)
                    for kind in ("pass", "hold"):
                        self.assertEqual(archive.read(f"{key}-{kind}.csv"), item[kind]["csv"].encode())
                receipt = json.loads(archive.read("bcf3-receipt.json"))
                self.assertEqual(receipt["sha256"], sha256(archive.read("viewpoints.bcf")).hexdigest())
                self.assertEqual(receipt["source_sha256"], sha256(archive.read("geometry.ifc")).hexdigest())
                self.assertEqual(len(json.loads(archive.read("ifc-results.json"))["cases"]), 11)
            with ZipFile(first / cde) as archive:
                from examples.cde.trial import EXPECTED, evaluate
                self.assertEqual(len(archive.namelist()), 18)
                for key, status in EXPECTED.items():
                    review = evaluate(json.loads(archive.read(f"cde-{key}-input.json")))
                    self.assertEqual(review["status"], status)
                    self.assertEqual(json.loads(archive.read(f"cde-{key}-output.json")), review)
            with ZipFile(first / link) as archive:
                self.assertEqual(len(archive.namelist()), 18)
                self.assertEqual(json.loads(archive.read("link-base-output.json"))["delta_vnd"], "5165000")
                for case in ("codes", "price", "reports"):
                    self.assertIsNone(json.loads(archive.read(f"link-{case}-output.json"))["delta_vnd"])
                for key in ("boq.xlsx", "wbs.csv", "review.xlsx"):
                    self.assertEqual(archive.read(key), (release.ROOT / "examples/link" / key).read_bytes())
            with ZipFile(first / navis) as archive:
                files = {"HUONG-DAN.md", "LICENSE", "navis-match.bcfzip", "navis-receipt.json"}
                json_members = {"navis-receipt.json": trial["receipt"]}
                for key in ("match", "drift", "held"):
                    for field in ("input", "output"):
                        json_members[f"navis-{key}-{field}.json"] = trial["cases"][key][field]
                self.assertEqual(len(archive.namelist()), 10)
                self.assertEqual(archive.namelist(), sorted(files | json_members.keys()))
                self.assertEqual(archive.read("HUONG-DAN.md"),
                                 (release.ROOT / "docs/navis-trial.md").read_bytes())
                self.assertEqual(archive.read("LICENSE"), (release.ROOT / "LICENSE").read_bytes())
                bcf = archive.read("navis-match.bcfzip")
                self.assertEqual(bcf, b64decode(trial["data"], validate=True))
                receipt = json.loads(archive.read("navis-receipt.json"))
                self.assertEqual(receipt["sha256"], sha256(bcf).hexdigest())
                for name, document in json_members.items():
                    with self.subTest(member=name):
                        expected = json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False)
                        self.assertEqual(archive.read(name), expected.encode("utf-8"))
            with self.assertRaises(FileExistsError):
                release.build(first)
            (second / navis).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch: construction-navis-"):
                release.verify(second)
            (first / release.INDEX).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch: index.html"):
                release.verify(first)
