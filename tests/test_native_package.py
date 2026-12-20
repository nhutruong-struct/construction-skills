"""Reject unverified synthetic inputs. Do not install, package or load a desktop add-in."""
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from native import package
from servers import native_pipe


class NativeVersions(unittest.TestCase):
    def test_version_in_projects_bundles_and_package(self):
        base = package.ROOT / "native"
        for name in ("Revit", "AutoCAD", "Navisworks"):
            path = base / name / f"ConstructionSkills.{name}.csproj"
            project = ElementTree.parse(path)
            self.assertEqual([v.text for v in project.findall(".//Version")], [package.VERSION], name)
        for folder in ("AutoCAD/2024", "AutoCAD/2025", "Navisworks"):
            manifest = ElementTree.parse(base / folder / "PackageContents.xml")
            self.assertEqual(manifest.getroot().get("AppVersion"), package.VERSION, folder)

    def test_protocol_matches_host_and_hub(self):
        bridge = (package.ROOT / "native/Shared/Bridge.cs").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"const int ProtocolVersion\s*=\s*([0-9]+);", bridge),
                         [str(native_pipe.PROTOCOL_VERSION)])
        self.assertEqual(re.findall(r"Giao thức (\d+)\b", package.README), [str(native_pipe.PROTOCOL_VERSION)])

    def test_protocol_matches_operator_guides(self):
        expected = str(native_pipe.PROTOCOL_VERSION)
        for name in ("docs/native-bridges.md", "docs/phase2.md", "HANDOFF.md"):
            with self.subTest(name=name):
                doc = (package.ROOT / name).read_text(encoding="utf-8")
                self.assertEqual(set(re.findall(r"\bgiao thức (\d+)\b", doc, re.I)), {expected})
                if name.startswith("docs/"):
                    self.assertEqual(re.findall(r"`protocol_version` bằng (\d+)\b", doc), [expected])

    def test_numeric_file_version_requires_each_component_including_revision(self):
        path = Path("ConstructionSkills.Smoke.dll")
        expected = (*map(int, package.VERSION.split(".")), 0)
        package.verify_version(path, expected)
        for index, value in enumerate(expected):
            wrong = (*expected[:index], value + 1, *expected[index + 1:])
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "Wrong DLL version"):
                package.verify_version(path, wrong)


class NativePackage(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(package, "ROOT", self.root))
        project = self.root / "native/Revit"
        self.source = self.root / "native/Shared/Bridge.cs"
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(b"fixture")
        self.dll = project / "bin/Release/net48/ConstructionSkills.Revit.dll"
        self.dll.parent.mkdir(parents=True)
        (project / "ConstructionSkills.Revit.csproj").write_bytes(b"<Project/>")
        self.data = b"MZ ConstructionSkills.Revit .NETFramework,Version=v4.8"
        self.dll.write_bytes(self.data)

    def read(self):
        return package.read(self.dll.relative_to(self.root))

    def test_name_and_magic_are_insufficient(self):
        self.dll.write_bytes(b"MZ ConstructionSkills.Revit")
        with self.assertRaisesRegex(ValueError, "Unexpected DLL"):
            self.read()

    @unittest.skipUnless(os.name == "nt", "Requires Windows version resources")
    def test_missing_pe_version_resource_rejected(self):
        with self.assertRaisesRegex(ValueError, "version resource"):
            self.read()

    @unittest.skipUnless(os.name == "nt" and shutil.which("powershell.exe"), "Requires Windows PowerShell")
    def test_dwg_installer_checks_external_hash_including_dependencies_before_version(self):
        script = Path(__file__).resolve().parents[1] / "native/AutoCAD/Add-DwgBridge2025.ps1"
        name = "Bimwright.Dwg.Plugin.Acad25"
        files = ["dwg-mcp.exe", name+".dll", name+".deps.json", name+".runtimeconfig.json",
                 "Bimwright.Dwg.Scripting.dll", "Microsoft.CodeAnalysis.dll", "Microsoft.CodeAnalysis.CSharp.dll",
                 "Microsoft.CodeAnalysis.Scripting.dll", "Microsoft.CodeAnalysis.CSharp.Scripting.dll",
                 "Newtonsoft.Json.dll", "Fonts/OpenSans-CondensedLight.ttf"]
        inventory = ""
        for filename in files:
            path = self.root / filename
            path.parent.mkdir(exist_ok=True)
            data = filename.encode()
            path.write_bytes(data)
            inventory += sha256(data).hexdigest() + "  " + filename + "\n"
        digest = sha256(inventory.encode()).hexdigest()
        env = dict(os.environ, APPDATA=str(self.root))
        # Let Windows PowerShell choose its own modules when the parent uses pwsh.
        env.pop("PSMODULEPATH", None)

        def rejection():
            proc = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(script),
                                   "-WhatIf", "-Payload", str(self.root), "-Gateway", str(self.root / files[0]),
                                   "-ExpectedSHA256", digest], cwd=self.root, capture_output=True, timeout=20, env=env)
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse((self.root / "Autodesk").exists())
            return proc.stderr

        self.assertIn(b"Expected matching dwg-mcp", rejection())
        (self.root / files[-1]).write_bytes(b"modified dependency")
        self.assertIn(b"Package SHA256 mismatch", rejection())
