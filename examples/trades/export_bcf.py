"""Build a reproducible BCF 2.1 example from the synthetic clash review fixture."""
from datetime import datetime, timezone
from io import BytesIO
from uuid import NAMESPACE_URL, uuid5
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo

from servers.clash_bcf_review import run

_CREATED = datetime(2026, 1, 1, tzinfo=timezone.utc)
_AUTHOR = "DEMO@example.invalid"
_VERSION = b'<Version VersionId="2.1"><DetailedVersion>2.1</DetailedVersion></Version>'


def _topics(case):
    if case["tool"] != "clash_bcf_review" or case["output"] != run(case["input"]):
        raise ValueError("Expected the current clash_bcf_review result")
    report = case["output"]
    # The review emits one draft per sorted pair. A revision change alone keeps its ID.
    prefix = f"urn:construction-skills:demo:{report['source']}:{report['origin']}:{report['scope']}:"
    field = "navis_ids" if report["origin"] == "navisworks" else "ifc_guids"
    return {str(uuid5(NAMESPACE_URL, prefix + ":".join(row[field]))): row
            for row in report["draft_topics"]}


def _labels(row):
    labels = ["DEMO", f"action={row['action']}"]
    if row["issue_id"] is not None:
        labels.append(f"issue_id={row['issue_id']}")
    return labels + [f"result_id={value}" for value in row["result_ids"]]


def _entry(path):
    # Use ZIP_STORED so zlib differences cannot alter the published bytes.
    entry = ZipInfo(path, date_time=_CREATED.timetuple()[:6])
    entry.create_system = 3
    entry.external_attr = 0o100644 << 16
    return entry


def _markup(guid, row):
    root = ET.Element("Markup")
    topic = ET.SubElement(root, "Topic", Guid=guid, TopicType="Issue", TopicStatus="Open")
    ET.SubElement(topic, "Title").text = row["title"]
    ET.SubElement(topic, "Priority").text = row["priority"]
    for label in _labels(row):
        ET.SubElement(topic, "Labels").text = label
    ET.SubElement(topic, "CreationDate").text = _CREATED.strftime("%Y-%m-%dT%H:%M:%SZ")
    ET.SubElement(topic, "CreationAuthor").text = _AUTHOR
    ET.SubElement(topic, "Description").text = row["description"]
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def build(case: dict) -> bytes:
    """Export only drafts. Preserve typed source IDs in text, never invent IFC viewpoints."""
    topics = _topics(case)
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        archive.writestr(_entry("bcf.version"), _VERSION)
        for guid, row in sorted(topics.items()):
            archive.writestr(_entry(f"{guid}/markup.bcf"), _markup(guid, row))
    return data.getvalue()


def verify(payload: bytes, case: dict) -> int:
    """Reopen this example with bcf-client and return the number of matched drafts."""
    from bcf.bcfxml import load

    expected = _topics(case)
    with load(BytesIO(payload)) as bcf:
        if bcf.version.version_id != "2.1" or set(bcf.topics) != set(expected):
            raise ValueError("BCF version or topic set mismatch")
        for guid, row in expected.items():
            markup = bcf.topics[guid].markup
            topic = markup.topic
            if (topic.guid != guid or topic.title != row["title"]
                    or topic.description != row["description"] or topic.priority != row["priority"]
                    or topic.labels != _labels(row) or topic.creation_author != _AUTHOR
                    or topic.topic_status != "Open" or topic.topic_type != "Issue" or markup.viewpoints):
                raise ValueError(f"BCF topic mismatch for {guid}")
    return len(expected)
