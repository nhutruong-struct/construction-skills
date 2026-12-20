"""Audit the sample and synthetic dist-info trees, independent of installed workers."""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from servers import dependency_audit as audit


class DependencyAuditTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        (self.root / audit.DEV).write_text("Demo_pkg==1.0\n", encoding="utf-8")
        (self.root / audit.PHASE).write_text("-r requirements-dev.txt\nWorker==2\n", encoding="utf-8")
        self.demo = self.dist("demo_pkg", "1.0", "License-Expression: MIT\nLicense-File: LICENSE")
        self.worker = self.dist("worker", "2", "Classifier: License :: Demo\n"
                                "Requires-Dist: child>=2\nRequires-Dist: child<4\n"
                                'Requires-Dist: unused; extra == "other"\n'
                                'Requires-Dist: old; python_version < "3"')

    def dist(self, name, version, fields):
        folder = self.root / f"{name}-{version}.dist-info"
        folder.mkdir()
        text = f"Name: {name}\nVersion: {version}\n{fields}\n\nPrivate package description"
        (folder / "METADATA").write_bytes(text.encode())
        (folder / "RECORD").write_bytes(b"some/path,hash,123\r\n")
        return folder

    def report(self, **kwargs):
        return audit.inventory(self.root, sites=[self.root], **kwargs)

    def test_closure_normalizes_names_evaluates_markers_and_handles_cycles(self):
        self.dist("child", "3", "Requires-Dist: Demo.pkg\nRequires-Dist: Worker")
        self.dist("unrelated", "2", "License: MIT")
        report = self.report()
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["summary"]["transitive_only"], 1)
        self.assertEqual(set(report["packages"]), {"demo-pkg", "worker", "child"})
        self.assertEqual(report["packages"]["worker"]["requires"], {"child": "<4,>=2"})
        self.assertEqual(report["packages"]["child"]["pin"], None)
        self.assertEqual(report, self.report())

    def test_dev_uses_only_dev_roots(self):
        (self.root / audit.PHASE).unlink()
        report = self.report(dev_only=True)
        self.assertEqual(list(report["packages"]), ["demo-pkg"])
        self.assertEqual(report["issues"], [])

    def test_records_raw_bytes_and_distinguishes_declared_and_observed_files(self):
        self.assertEqual(self.report()["summary"]["missing_declared"], ["demo-pkg"])
        (self.demo / "licenses").mkdir()
        (self.demo / "licenses/LICENSE").write_bytes(b"test\r\n")
        (self.worker / "COPYING").write_bytes(b"license")
        report = self.report()
        item = report["packages"]["demo-pkg"]
        self.assertEqual(item["record_sha256"], sha256(b"some/path,hash,123\r\n").hexdigest())
        self.assertEqual(item["metadata_sha256"], sha256((self.demo / "METADATA").read_bytes()).hexdigest())
        self.assertEqual(item["license"]["files_sha256"], {"licenses/LICENSE": sha256(b"test\r\n").hexdigest()})
        self.assertEqual(item["license"]["expression"], "MIT")
        self.assertEqual(report["summary"]["missing_declared"], [])
        self.assertEqual(report["summary"]["without_license_files"], [])
        self.assertEqual(report["packages"]["worker"]["license"]["classifiers"], ["License :: Demo"])
        (self.worker / "COPYING").write_bytes(b"change")
        self.assertNotEqual(report, self.report())

    def test_missing_and_mismatching_versions(self):
        self.assertEqual(self.report()["issues"], ["child: missing"])
        self.dist("child", "1", "License: MIT")
        (self.root / audit.DEV).write_text("demo-pkg==1.1", encoding="utf-8")
        self.assertCountEqual(self.report()["issues"],
                              ["demo-pkg: pin mismatch", "worker -> child: version mismatch"])

    def test_missing_record_metadata_and_ambiguous_distributions(self):
        (self.worker / "RECORD").unlink()
        (self.demo / "METADATA").unlink()
        self.dist("child", "2", "")
        self.dist("child", "3", "")
        self.assertCountEqual(self.report()["issues"], ["worker: missing RECORD",
                             "demo-pkg: missing METADATA", "child: ambiguous"])

    def test_rejects_invalid_and_duplicate_pins(self):
        for text in ("demo>=1", "demo-pkg==1.0\ndemo.PKG==2", "-r elsewhere", "demo==*"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                (self.root / audit.DEV).write_text(text, encoding="utf-8")
                self.report()

    def test_does_not_export_descriptions_paths_urls_or_full_license_text(self):
        self.dist("child", "3", "License: Copyright Private Author\n"
                  "Requires-Dist: external @ https://example.invalid/private")
        report = self.report()
        self.assertEqual(report["issues"], ["child: unsupported Requires-Dist"])
        self.assertTrue(report["packages"]["child"]["license"]["legacy_text_omitted"])
        for fragment in ("private", "example.invalid", "some/path", self.root.name.lower()):
            self.assertNotIn(fragment, json.dumps(report).lower())

    def test_cli_defaults_to_stdout_compares_and_never_overwrites(self):
        path = self.root / "audit.json"
        report = self.report(dev_only=True)
        with patch.object(audit, "inventory", return_value=report), redirect_stderr(StringIO()), \
                redirect_stdout(StringIO()) as output:
            self.assertEqual(audit.main([]), 0)
            self.assertEqual(json.loads(output.getvalue()), report)
            self.assertFalse(path.exists())
            self.assertEqual(audit.main(["--output", str(path)]), 0)
            self.assertEqual(path.read_bytes(), output.getvalue().encode("utf-8"))
            self.assertEqual(audit.main(["--compare", str(path)]), 0)
            report["environment"]["platform"] = "different"
            self.assertEqual(audit.main(["--compare", str(path)]), 1)
            with self.assertRaises(SystemExit):
                audit.main(["--output", str(path)])
            self.assertNotIn("different", path.read_text(encoding="utf-8"))
            report["issues"] = ["worker: missing"]
            self.assertEqual(audit.main([]), 1)

    def test_reference_inventory_covers_current_pins_and_their_closure(self):
        reference = audit.ROOT / "examples/acceptance/dependencies.json"
        report = json.loads(reference.read_text(encoding="utf-8"))
        self.assertEqual(report["issues"], [])
        pins = audit._pins(audit.ROOT, False)
        packages = report["packages"]
        self.assertEqual({k: v["pin"] for k, v in packages.items() if v["pin"]}, pins)
        reached, pending = set(), set(pins)
        while pending:
            key = pending.pop()
            reached.add(key)
            row = packages[key]
            if key in pins:
                self.assertEqual(row["version"], pins[key]["version"])
            for digest in (row["metadata_sha256"], row["record_sha256"], *row["license"]["files_sha256"].values()):
                self.assertRegex(digest, "^[a-f0-9]{64}$")
            pending.update(row["requires"].keys() - reached)
        self.assertEqual(reached, set(packages))
        self.assertEqual(report["summary"]["installed"], len(packages))
        self.assertEqual(report["summary"]["without_license_files"],
                         sorted(k for k, v in packages.items() if not v["license"]["files_sha256"]))
