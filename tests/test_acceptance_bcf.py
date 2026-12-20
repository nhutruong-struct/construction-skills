"""BCF 3.0 DEMO reception and independent checks of the generated package."""
from base64 import b64decode
from hashlib import sha256
from importlib.util import find_spec
from io import BytesIO
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile
import unittest
from unittest.mock import patch
from uuid import UUID
import warnings
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo

from examples.acceptance import bcf_trial as demo


ROOT = Path(__file__).resolve().parents[1]
CLI = [sys.executable, "-B", "-S", "-m", "examples.acceptance.bcf_trial"]
PACKAGE_HASH = "4ae640010d8c6d0d4a6840c5a90af7516758ea4e42fdead73738f6ea1457bf42"


def _pack(items):
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        for name, raw in items:
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, raw)
    return output.getvalue()


class BcfTrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.public = demo.public_bcf()
        cls.receipt = cls.public["receipt"]
        cls.payload = b64decode(cls.public["data"], validate=True)
        with ZipFile(BytesIO(cls.payload)) as archive:
            cls.files = {key: archive.read(key) for key in archive.namelist()}
        cls.folder = cls.receipt["topic_guid"] + "/"
        cls.markup = cls.folder + "markup.bcf"
        cls.plan, cls.perspective = [cls.folder + view["file"] for view in cls.receipt["viewpoints"]]

    def test_stable_public_package(self):
        self.assertEqual(set(self.public), {"data", "receipt"})
        self.assertEqual(self.public, demo.public_bcf())
        self.assertEqual(sha256(self.payload).hexdigest(), PACKAGE_HASH)
        self.assertEqual(self.receipt["sha256"], PACKAGE_HASH)
        self.assertTrue(self.receipt["synthetic"])
        self.assertFalse(self.receipt["xsd_checked"])
        self.assertEqual((self.receipt["version"], self.receipt["reader"]), ("3.0", "stdlib"))
        self.assertEqual(set(self.files), {"bcf.version", "extensions.xml", self.markup,
                                           self.plan, self.perspective})

    def test_topic_links_and_ifc_selection(self):
        raw = (ROOT / "examples/openbim/geometry.ifc").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), self.receipt["source_sha256"])
        root = ET.fromstring(self.files[self.markup])
        model = root.find("Header/Files/File")
        self.assertEqual(model.findtext("Filename"), "geometry.ifc")
        self.assertIn(f"IFCPROJECT('{model.get('IfcProject')}',", raw.decode())
        topic, = root.findall("Topic")
        self.assertEqual(topic.get("Guid"), self.receipt["topic_guid"])
        self.assertEqual(topic.get("TopicStatus"), "Open")
        seen = {topic.get("Guid")}
        for ref, row in zip(topic.findall("Viewpoints/ViewPoint"), self.receipt["viewpoints"], strict=True):
            name = ref.findtext("Viewpoint")
            view = ET.fromstring(self.files[self.folder + name])
            self.assertEqual(name, row["guid"] + ".bcfv")
            self.assertEqual(ref.get("Guid"), row["guid"])
            self.assertEqual(view.get("Guid"), row["guid"])
            seen.add(row["guid"])
            guids = [item.get("IfcGuid") for item in view.findall("Components/Selection/Component")]
            self.assertEqual(guids, row["ifc_guids"])
            self.assertEqual(len(set(guids)), 2)
            for index, guid in enumerate(guids):
                self.assertRegex(guid, r"^[0-3][0-9a-zA-Z_$]{21}$")
                self.assertIn(f"IFCWALL('{guid}',#5,'W{index}',", raw.decode())
        self.assertEqual(len(seen), 3)
        for guid in seen:
            self.assertEqual(str(UUID(guid)), guid)

    def test_both_cameras_face_the_intersection_in_metres(self):
        plan, perspective = self.receipt["viewpoints"]
        self.assertEqual((plan["camera"], plan["scale_m"]), ("OrthogonalCamera", 3))
        self.assertEqual((perspective["camera"], perspective["field_of_view_deg"]), ("PerspectiveCamera", 50))
        for row in (plan, perspective):
            direction, up = row["direction"], row["up"]
            self.assertAlmostEqual(math.hypot(*direction), 1)
            self.assertAlmostEqual(math.hypot(*up), 1)
            self.assertAlmostEqual(sum(a*b for a, b in zip(direction, up)), 0)
            offset = [target - x for target, x in zip((1, 0.1, 1.5), row["position_m"], strict=True)]
            for value, component in zip(offset, direction, strict=True):
                self.assertAlmostEqual(value, component * math.hypot(*offset))

    def test_source_drift_blocks_generation_and_reception(self):
        with patch.object(Path, "read_bytes", return_value=b"changed"):
            for check in (demo.public_bcf, lambda: demo.verify(self.payload)):
                with self.assertRaisesRegex(ValueError, "SOURCE_CHANGED"):
                    check()

    def test_receiver_rejects_untrusted_bytes_before_parsing(self):
        with patch.object(demo, "_read") as read, patch.object(demo, "_client") as client:
            for raw in (None, b"", b"X" * 65537, self.payload[:-1], self.payload + b"extra",
                        _pack(self.files.items()), _pack([("../markup.bcf", b"unsafe")])):
                with self.assertRaises(ValueError):
                    demo.verify(raw, check_client=True)
            read.assert_not_called()
            client.assert_not_called()

    def test_internal_check_rejects_duplicate_missing_or_unexpected_members(self):
        items = list(self.files.items())
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            for members in (items[:-1], [*items, items[0]], [*items[:-1], ("../other", b"extra")]):
                with self.assertRaisesRegex(ValueError, "ZIP_MEMBERS"):
                    demo._read(_pack(members))

    def test_generated_xml_is_checked_even_if_encoder_changes(self):
        plan, perspective = [row["guid"].encode() for row in self.receipt["viewpoints"]]
        first, second = [guid.encode() for guid in self.receipt["viewpoints"][0]["ifc_guids"]]
        for path, old, new, code in [
            ("bcf.version", b"3.0", b"2.1", "VERSION"),
            ("extensions.xml", b">Open<", b">Closed<", "EXTENSIONS"),
            ("extensions.xml", b"</Users>", b"<User>other@example.invalid</User></Users>", "EXTENSIONS"),
            (self.markup, b"<Markup>", b"<!DOCTYPE Markup><Markup>", "UNSUPPORTED_XML"),
            (self.markup, b"geometry.ifc", b"walls.ifc", "HEADER"),
            (self.markup, b'"Open"', b'"Closed"', "TOPIC"),
            (self.markup, perspective, plan, "VIEWPOINT_COUNT"),
            (self.markup, plan + b".bcfv", perspective + b".bcfv", "REFERENCE"),
            (self.plan, plan, perspective, "VIEWPOINT"),
            (self.plan, b"</Selection>", b"</Selection><Selection/>", "COMPONENTS"),
            (self.plan, second, first, "SELECTION"),
            (self.perspective, first, b"3dU2GYYavMIRDdzjhvD5L$", "SELECTION"),
            (self.plan, b"<X>1</X>", b"<X>NaN</X>", "CAMERA_GEOMETRY"),
            (self.plan, b"<Z>-1</Z>", b"<Z>0</Z>", "CAMERA_GEOMETRY"),
            (self.plan, b"<Z>6</Z>", b"<Z>7</Z>", "CAMERA_MISMATCH"),
            (self.plan, b"<Z>6</Z>", b"<Z>6</Z><Z>6</Z>", "AXES"),
            (self.perspective, b">-0.36<", b">0.36<", "CAMERA_GEOMETRY"),
            (self.perspective, b">50<", b">180<", "CAMERA_GEOMETRY"),
            (self.plan, b">3<", b">0<", "CAMERA_GEOMETRY"),
            (self.plan, b">1.5<", b">inf<", "CAMERA_GEOMETRY"),
        ]:
            with self.subTest(path=path, field=old):
                self.assertIn(old, self.files[path])
                altered = self.files[path].replace(old, new, 1)
                payload = _pack({**self.files, path: altered}.items())
                with self.assertRaisesRegex(ValueError, "BCF_DEMO_" + code):
                    demo._read(payload)

    def test_cli_receipt_with_and_without_local_copy_without_packages(self):
        self.assertEqual(json.loads(subprocess.check_output(CLI, cwd=ROOT)), self.receipt)
        with NamedTemporaryFile(prefix=".test-", suffix=".bcf", delete_on_close=False) as temporary:
            copy = Path(temporary.name)
            copy.write_bytes(self.payload)
            command = [*CLI, "--receive", str(copy)]
            self.assertEqual(json.loads(subprocess.check_output(command, cwd=ROOT)), self.receipt)
            self.assertEqual(copy.read_bytes(), self.payload)
            for raw in (b"X" * 65537, self.payload[:-1]):
                copy.write_bytes(raw)
                result = subprocess.run(command, cwd=ROOT, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(result.stdout)
                self.assertIn(b"BCF_DEMO_", result.stderr)

    def test_cli_client_required_when_requested(self):
        result = subprocess.run([*CLI, "--check-client"], cwd=ROOT, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"BCF_DEMO_CLIENT_UNAVAILABLE", result.stderr)
        self.assertFalse(result.stdout)

    @unittest.skipUnless(find_spec("bcf"), "requires bcf-client 0.9.0")
    def test_cli_loads_the_actual_download_in_bcf_client(self):
        with NamedTemporaryFile(prefix=".test-", suffix=".bcf", delete_on_close=False) as temporary:
            copy = Path(temporary.name)
            copy.write_bytes(self.payload)
            result = subprocess.check_output([sys.executable, "-B", "-m", "examples.acceptance.bcf_trial",
                                              "--receive", str(copy), "--check-client"], cwd=ROOT)
            self.assertEqual(json.loads(result), dict(self.receipt, reader="stdlib+bcf-client",
                                                      client_version="0.9.0"))
            self.assertEqual(copy.read_bytes(), self.payload)


if __name__ == "__main__":
    unittest.main()
