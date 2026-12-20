"""Read back the offline Navisworks DEMO BCF 2.1 package in memory."""
from io import BytesIO
from stat import S_IFMT, S_IFREG
from struct import error as StructError
from uuid import NAMESPACE_URL, uuid5
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZIP_STORED, ZipFile

from servers.clash_bcf_review import run


_MAX_ARCHIVE_BYTES = 1024 * 1024
_MAX_MEMBER_BYTES = 16 * 1024


def _expected_topics(case):
    if not isinstance(case, dict) or case.get("tool") != "clash_bcf_review":
        raise ValueError("BCF_INVALID_REVIEW_CASE")
    report = run(case.get("input"))
    if (case.get("output") != report or report["origin"] != "navisworks"
            or report["scope_complete"]):
        raise ValueError("BCF_INVALID_REVIEW_CASE")
    prefix = f"urn:construction-skills:demo:{report['source']}:navisworks:{report['scope']}:"
    return {str(uuid5(NAMESPACE_URL, prefix + ":".join(draft["navis_ids"]))): draft
            for draft in report["draft_topics"]}


def _members(archive, paths):
    members = {}
    for entry in archive.infolist():
        name = entry.orig_filename
        if name != entry.filename or name not in paths or name in members:
            raise ValueError("BCF_UNEXPECTED_OR_DUPLICATE_MEMBER")
        if (entry.compress_type != ZIP_STORED or entry.flag_bits & ~0x800
                or S_IFMT(entry.external_attr >> 16) not in (0, S_IFREG)
                or entry.external_attr & 0x10):
            raise ValueError("BCF_UNSUPPORTED_MEMBER_TYPE")
        if not 0 < entry.file_size == entry.compress_size <= _MAX_MEMBER_BYTES:
            raise ValueError("BCF_INVALID_MEMBER_SIZE")
        members[name] = entry
    if members.keys() != paths:
        raise ValueError("BCF_MISSING_MEMBER")
    return members


def _xml(archive, entry):
    with archive.open(entry) as member:
        raw = member.read(_MAX_MEMBER_BYTES + 1)
    if len(raw) != entry.file_size:
        raise ValueError("BCF_INVALID_MEMBER_SIZE")
    xml = raw.decode("utf-8")
    if "\0" in xml or "<!DOCTYPE" in xml:
        raise ValueError("BCF_UNSUPPORTED_XML")
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True, insert_pis=True))
    try:
        return ET.fromstring(xml, parser=parser)
    except ET.ParseError as exc:
        raise ValueError("BCF_INVALID_XML") from exc


def _container(element, tag, attributes):
    return (element.tag == tag and element.attrib == attributes
            and not (element.text or "").strip()
            and all(not (child.tail or "").strip() for child in element))


def _leaf_fields(element):
    if any(child.attrib or len(child) for child in element):
        raise ValueError("BCF_UNSUPPORTED_XML")
    return [(child.tag, child.text) for child in element]


def _topic(markup, guid, draft):
    if not _container(markup, "Markup", {}) or len(markup) != 1:
        raise ValueError(f"BCF_INVALID_MARKUP: {guid}")
    topic = markup[0]
    if not _container(topic, "Topic", dict(Guid=guid, TopicType="Issue", TopicStatus="Open")):
        raise ValueError(f"BCF_INVALID_TOPIC: {guid}")

    expected_labels = ["DEMO", f"action={draft['action']}"]
    if draft["issue_id"] is not None:
        expected_labels.append(f"issue_id={draft['issue_id']}")
    expected_labels.extend(f"result_id={value}" for value in draft["result_ids"])
    expected_fields = [
        ("Title", draft["title"]), ("Priority", draft["priority"]),
        *(("Labels", label) for label in expected_labels),
        ("CreationDate", "2026-01-01T00:00:00Z"), ("CreationAuthor", "DEMO@example.invalid"),
        ("Description", draft["description"]),
    ]
    fields = _leaf_fields(topic)
    if fields != expected_fields:
        raise ValueError(f"BCF_TOPIC_FIELDS_MISMATCH: {guid}")
    labels = [value for tag, value in fields if tag == "Labels"]
    return dict(guid=topic.get("Guid"), title=topic.findtext("Title"),
                description=topic.findtext("Description"), type=topic.get("TopicType"),
                status=topic.get("TopicStatus"), priority=topic.findtext("Priority"),
                action=labels[1].removeprefix("action="), issue_id=draft["issue_id"],
                result_ids=[label.removeprefix("result_id=") for label in labels
                            if label.startswith("result_id=")], labels=labels)


def verify(payload: bytes, case: dict, *, check_client: bool = False) -> dict:
    """Match a DEMO BCF 2.1 to its review. Optionally repeat with bcf-client."""
    if not isinstance(payload, bytes) or not 0 < len(payload) <= _MAX_ARCHIVE_BYTES:
        raise ValueError("BCF_INVALID_ARCHIVE_SIZE")
    expected = _expected_topics(case)
    paths = {f"{guid}/markup.bcf": guid for guid in sorted(expected)}
    try:
        with ZipFile(BytesIO(payload)) as archive:
            members = _members(archive, {"bcf.version", *paths})
            version = _xml(archive, members["bcf.version"])
            if (not _container(version, "Version", {"VersionId": "2.1"})
                    or _leaf_fields(version) != [("DetailedVersion", "2.1")]):
                raise ValueError("BCF_VERSION_MISMATCH")
            topics = [_topic(_xml(archive, members[path]), guid, expected[guid])
                      for path, guid in paths.items()]
    except (BadZipFile, EOFError, OSError, RuntimeError, StructError, UnicodeError) as exc:
        raise ValueError("BCF_INVALID_ARCHIVE") from exc

    reader = "stdlib"
    if check_client:
        from examples.trades.export_bcf import verify as verify_client

        try:
            count = verify_client(payload, case)
        except ImportError as exc:
            raise ValueError("BCF_CLIENT_UNAVAILABLE") from exc
        except Exception as exc:
            raise ValueError("BCF_CLIENT_READ_FAILED") from exc
        if count != len(topics):
            raise ValueError("BCF_CLIENT_TOPIC_COUNT_MISMATCH")
        reader = "stdlib+bcf-client"
    return dict(version=version.get("VersionId"), reader=reader, topics=topics)
