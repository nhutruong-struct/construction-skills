"""Validate the installer inputs with local test bytes only. Never invoke pip here."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tests import install_smoke as smoke


class InstallInputs(unittest.TestCase):
    def test_exact_platform_wheel_inventory(self):
        items = smoke.lock()
        self.assertEqual(len(items), 39)
        self.assertEqual(len({row["sha256"] for row in items.values()}), 39)
        self.assertTrue(all("win_amd64" in row["filename"] or "-any.whl" in row["filename"]
                            for row in items.values()))
        for key, row in items.items():
            distribution, version, _ = row["filename"].split("-", 2)
            self.assertEqual(distribution.replace("_", "-").lower(), key)
            self.assertEqual(version, row["version"])

    def test_reject_stale_wrong_scope_and_untrusted_paths(self):
        source = smoke.INVENTORY
        root = Path(self.enterContext(TemporaryDirectory()))
        name = "wheels-win-py313.json"
        (root / "dependencies.json").write_bytes((source / "dependencies.json").read_bytes())
        for edit, error in (("python", "INVALID_WHEEL_LOCK"), ("removed", "WHEEL_SCOPE"),
                            ("duplicate", "WHEEL_VERSION"), ("version", "WHEEL_ENTRY"),
                            ("path", "WHEEL_ENTRY"), ("hash", "WHEEL_ENTRY")):
            contents = json.loads((source / name).read_bytes())
            packages = contents["packages"]
            entry = packages["attrs"]
            if edit == "python":
                contents["python"] = "3.14"
            elif edit == "removed":
                del packages["attrs"]
            elif edit == "duplicate":
                entry["filename"] = packages["pyyaml"]["filename"].upper().replace(".WHL", ".whl")
            elif edit == "version":
                entry["version"] = "0.0.1"
            elif edit == "path":
                entry["filename"] = "../other.whl"
            else:
                entry["sha256"] = "x" * 64
            (root / name).write_bytes(json.dumps(contents).encode())
            with self.subTest(edit=edit), patch.object(smoke, "INVENTORY", root), self.assertRaisesRegex(ValueError, error):
                smoke.lock()

    def test_stage_only_listed_exact_bytes_and_never_replace(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        folder, dest = root / "test", root / "staged"
        dest.mkdir()
        raw = b"synthetic test fixture"
        filename = "example-1.0-py3-none-any.whl"
        items = {"example": dict(filename=filename, sha256=sha256(raw).hexdigest())}
        with self.assertRaisesRegex(ValueError, "EXPECTED_LOCAL_WHEELHOUSE"):
            smoke.stage(folder, dest, items)
        folder.mkdir()
        (folder / "unlisted.whl").write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "MISSING_WHEEL"):
            smoke.stage(folder, dest, items)
        (folder / filename).write_bytes(raw + b"changed")
        with self.assertRaisesRegex(ValueError, "WHEEL_MISMATCH"):
            smoke.stage(folder, dest, items)
        self.assertFalse(list(dest.iterdir()))
        (folder / filename).write_bytes(raw)
        smoke.stage(folder, dest, items)
        self.assertEqual(list(dest.iterdir()), [dest / filename])
        self.assertEqual((dest / filename).read_bytes(), raw)
        with self.assertRaises(FileExistsError):
            smoke.stage(folder, dest, items)
