"""Exercise offline readback and loss of fields from the synthetic Navisworks BCF."""
from copy import deepcopy
from importlib.util import find_spec
from io import BytesIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from uuid import UUID
import warnings
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from examples.field.navis_receiver import verify
from examples.trades.export_bcf import build
from servers.clash_bcf_review import run
from servers.verify_navis import review


_FIELDS = Path(__file__).resolve().parents[1] / "examples/field"
_UPDATE = "3b5ac330-f02d-56dc-a527-3fa949e2fa24/markup.bcf"
_CREATE = "769dc66f-b8a1-56e4-82f2-e97f96449393/markup.bcf"


def _packed(items, *, compression=ZIP_STORED):
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=compression) as archive:
        for member, data in items:
            archive.writestr(member, data)
    return buffer.getvalue()


class NavisReceiverTests(unittest.TestCase):
    def setUp(self):
        fixture = json.loads((_FIELDS / "navis-simulated.json").read_bytes())
        report, pages = fixture.pop("report"), fixture.pop("pages")
        fixture["labels"] = {row["result_id"]: dict(storey=row["storey"], system=row["system"])
                             for row in fixture["labels"]}
        self.case = review(report, pages, fixture)
        self.payload = build(self.case)
        with ZipFile(BytesIO(self.payload)) as archive:
            self.members = {name: archive.read(name) for name in archive.namelist()}

    def _rewrite(self, edit, path=_UPDATE):
        members = self.members.copy()
        markup = ET.fromstring(members[path])
        edit(markup, markup.find("Topic"))
        members[path] = ET.tostring(markup, encoding="utf-8")
        return _packed(members.items())

    def test_readback_matches_sample_and_draft_evidence(self):
        self.assertEqual(self.payload, (_FIELDS / "navis-simulated.bcfzip").read_bytes())
        before = deepcopy(self.case)
        result = verify(self.payload, self.case)
        self.assertEqual(self.case, before)
        self.assertEqual((result["version"], result["reader"]), ("2.1", "stdlib"))
        self.assertEqual([topic["guid"] for topic in result["topics"]],
                         [_UPDATE.split("/")[0], _CREATE.split("/")[0]])
        drafts = self.case["output"]["draft_topics"]
        for topic, draft in zip(result["topics"], drafts, strict=True):
            for field in ("title", "description", "priority", "action", "issue_id", "result_ids"):
                self.assertEqual(topic[field], draft[field])
            self.assertEqual((topic["type"], topic["status"]), ("Issue", "Open"))
        self.assertEqual([topic["action"] for topic in result["topics"]], ["update", "create"])
        self.assertEqual([len(topic["result_ids"]) for topic in result["topics"]], [2, 1])
        reordered = _packed(reversed(list(self.members.items())))
        self.assertEqual(verify(reordered, self.case), result)

    def test_readback_keeps_result_id_spelling(self):
        first = self.case["input"]["clashes"][0]
        first["result_id"] = first["result_id"].upper()
        self.case["output"] = run(self.case["input"])
        topics = verify(build(self.case), self.case)["topics"]
        self.assertIn(first["result_id"], topics[0]["result_ids"])

    def test_readback_of_review_without_drafts(self):
        self.case["input"]["clashes"] = []
        self.case["output"] = run(self.case["input"])
        result = verify(build(self.case), self.case)
        self.assertEqual(result, dict(version="2.1", reader="stdlib", topics=[]))

    def test_readback_at_review_batch_limit(self):
        sample = self.case["input"]["clashes"][0]
        hits = [dict(sample, result_id=str(UUID(int=100 + i)), b=str(UUID(int=300 + i)))
                for i in range(100)]
        for clashes, count in [(hits, 100), ([dict(hit, b=sample["b"]) for hit in hits], 1)]:
            with self.subTest(topics=count):
                case = dict(self.case, input=dict(self.case["input"], clashes=clashes))
                case["output"] = run(case["input"])
                topics = verify(build(case), case)["topics"]
                self.assertEqual(len(topics), count)
                self.assertEqual(sum(len(topic["result_ids"]) for topic in topics), 100)

    def test_rejects_wrong_revision_and_tampered_review(self):
        case = deepcopy(self.case)
        case["input"]["revision"] = "R99"
        case["output"] = run(case["input"])
        with self.assertRaisesRegex(ValueError, "BCF_TOPIC_FIELDS_MISMATCH"):
            verify(self.payload, case)
        self.case["output"]["draft_topics"][0]["result_ids"].pop()
        with self.assertRaisesRegex(ValueError, "BCF_INVALID_REVIEW_CASE"):
            verify(self.payload, self.case)

    def test_rejects_missing_and_replaced_members(self):
        for name in self.members:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "BCF_MISSING_MEMBER"):
                verify(_packed((k, v) for k, v in self.members.items() if k != name), self.case)
        for name in ("../markup.bcf", _UPDATE.upper(), _UPDATE + "/", "project.bcfp",
                     _CREATE.replace("markup.bcf", "snapshot.png")):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "BCF_UNEXPECTED"):
                verify(_packed([*self.members.items(), (name, b"unexpected")]), self.case)
        windows_path = self.payload.replace(_UPDATE.encode(), _UPDATE.replace("/", "\\").encode())
        with self.assertRaisesRegex(ValueError, "BCF_UNEXPECTED"):
            verify(windows_path, self.case)

    def test_rejects_duplicate_member(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            payload = _packed([*self.members.items(), (_UPDATE, self.members[_UPDATE])])
        with self.assertRaisesRegex(ValueError, "BCF_UNEXPECTED_OR_DUPLICATE_MEMBER"):
            verify(payload, self.case)

    def test_rejects_compressed_and_nonregular_members(self):
        symlink = ZipInfo(_UPDATE)
        symlink.create_system = 3
        symlink.external_attr = 0o120777 << 16
        members = [(symlink if path == _UPDATE else path, raw) for path, raw in self.members.items()]
        for payload in (_packed(self.members.items(), compression=ZIP_DEFLATED), _packed(members)):
            with self.assertRaisesRegex(ValueError, "BCF_UNSUPPORTED_MEMBER_TYPE"):
                verify(payload, self.case)

    def test_rejects_invalid_sizes_and_corrupt_zip(self):
        for raw in (b"", b" " * (17 * 1024)):
            members = dict(self.members, **{_UPDATE: raw})
            with self.assertRaisesRegex(ValueError, "BCF_INVALID_MEMBER_SIZE"):
                verify(_packed(members.items()), self.case)
        for payload in (b"", b" " * (1024 * 1024 + 1)):
            with self.assertRaisesRegex(ValueError, "BCF_INVALID_ARCHIVE_SIZE"):
                verify(payload, self.case)
        corrupt = self.payload.replace(b"VersionId", b"XersionId", 1)
        for payload in (b"not a zip", self.payload[:-4], corrupt):
            with self.assertRaisesRegex(ValueError, "BCF_INVALID_ARCHIVE"):
                verify(payload, self.case)

    def test_rejects_wrong_version_and_invalid_xml(self):
        bad_versions = [
            (b'<Version VersionId="3.0"><DetailedVersion>2.1</DetailedVersion></Version>', "VERSION_MISMATCH"),
            (b'<Version VersionId="2.1"><DetailedVersion>3.0</DetailedVersion></Version>', "VERSION_MISMATCH"),
            (b'<Version VersionId="2.1"/>', "VERSION_MISMATCH"),
            (b"<Version>", "INVALID_XML"),
            (b'<!DOCTYPE Version><Version VersionId="2.1"/>', "UNSUPPORTED_XML"),
            ('<!DOCTYPE Version><Version VersionId="2.1"/>'.encode("utf-16le"), "UNSUPPORTED_XML"),
        ]
        for raw, code in bad_versions:
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, f"BCF_{code}"):
                verify(_packed(dict(self.members, **{"bcf.version": raw}).items()), self.case)

    def test_rejects_changed_topic_guid_status_and_type(self):
        for name, value in [("Guid", _CREATE.split("/")[0]), ("TopicStatus", "Closed"),
                            ("TopicType", "Task")]:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "BCF_INVALID_TOPIC"):
                verify(self._rewrite(lambda root, topic: topic.set(name, value)), self.case)

    def test_rejects_missing_changed_and_duplicate_evidence_fields(self):
        def drop_result(root, topic):
            topic.remove(topic.findall("Labels")[-1])

        def duplicate_result(root, topic):
            index = list(topic).index(topic.findall("Labels")[-1])
            topic.insert(index, deepcopy(topic[index]))

        def change_label(index, text):
            def edit(root, topic):
                topic.findall("Labels")[index].text = text

            return edit

        for edit in (drop_result, duplicate_result, change_label(0, "PROD"),
                     change_label(1, "action=create"), change_label(2, "issue_id=I-2"),
                     change_label(3, "result_id=00000000-0000-0000-0000-00000000001D")):
            with self.subTest(edit=edit), self.assertRaisesRegex(ValueError, "BCF_TOPIC_FIELDS_MISMATCH"):
                verify(self._rewrite(edit), self.case)

    def test_rejects_changed_draft_fields_and_extra_markup(self):
        def change_text(tag):
            def edit(root, topic):
                topic.find(tag).text = "Changed"

            return edit

        for tag in ("Title", "Priority", "CreationDate", "CreationAuthor", "Description"):
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, "BCF_TOPIC_FIELDS_MISMATCH"):
                verify(self._rewrite(change_text(tag)), self.case)
        for tag in ("Header", "Viewpoints", "Topic"):
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, "BCF_INVALID_MARKUP"):
                verify(self._rewrite(lambda root, topic: ET.SubElement(root, tag)), self.case)

    def test_client_validation_is_opt_in(self):
        with patch("examples.trades.export_bcf.verify", side_effect=ImportError) as client:
            self.assertEqual(verify(self.payload, self.case)["reader"], "stdlib")
            client.assert_not_called()
            with self.assertRaisesRegex(ValueError, "BCF_CLIENT_UNAVAILABLE"):
                verify(self.payload, self.case, check_client=True)
            client.assert_called_once_with(self.payload, self.case)
        with patch("examples.trades.export_bcf.verify", return_value=1):
            with self.assertRaisesRegex(ValueError, "BCF_CLIENT_TOPIC_COUNT_MISMATCH"):
                verify(self.payload, self.case, check_client=True)

    @unittest.skipUnless(find_spec("bcf"), "bcf-client is optional")
    def test_bcf_client_readback(self):
        result = verify(self.payload, self.case, check_client=True)
        self.assertEqual(result, dict(verify(self.payload, self.case), reader="stdlib+bcf-client"))
