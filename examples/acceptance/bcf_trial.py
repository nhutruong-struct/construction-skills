"""Build and receive only the synthetic geometry.ifc BCF 3.0 sample, offline."""
import argparse
from base64 import b64encode
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_STORED


SOURCE = "examples/openbim/geometry.ifc"
SOURCE_SHA256 = "3de986d9bddab5b39cb1f4f3d3e79c2f242ecc12f06a454b2701c3257a8ee726"
PROJECT = "2EGpGmKgzHsxI$F2fOzC_s"
WALLS = ("3zh20KCK1PjhJoTQp8WFQs", "34CYTanr9Piv9Vxl_CGgKw")
TITLE = "DEMO · Kiểm tra giao nhau giữa tường W0 và W1"
AUTHOR = "DEMO@example.invalid"
CREATED = "2026-01-01T00:00:00Z"
TOPIC = uuid5(NAMESPACE_URL, "urn:construction-skills:demo:geometry:intersection:" + ":".join(WALLS))
# Both cameras target the middle of the W0/W1 overlap (1, 0.1, 1.5) in metres.
CAMERAS = {
    "OrthogonalCamera": ((1, 0.1, 6), (0, 0, -1), (0, 1, 0), "ViewToWorldScale", 3),
    "PerspectiveCamera": ((4, -3.9, 5.25), (-0.48, 0.64, -0.6), (-0.36, 0.48, 0.8), "FieldOfView", 50),
}
VECTORS = ("CameraViewPoint", "CameraDirection", "CameraUpVector")
MAX_BYTES = 64 * 1024


def _check(condition, code):
    if not condition:
        raise ValueError("BCF_DEMO_" + code)


def _tags(element):
    return [child.tag for child in element]


def _source():
    raw = (Path(__file__).resolve().parents[2] / SOURCE).read_bytes()
    _check(sha256(raw).hexdigest() == SOURCE_SHA256, "SOURCE_CHANGED")
    # This is a pinned IFC-SPF fixture, not a general-purpose STEP reader.
    model = raw.decode("utf-8")
    _check(model.count(f"IFCPROJECT('{PROJECT}',") == 1, "PROJECT")
    for index, guid in enumerate(WALLS):
        _check(model.count(f"'{guid}'") == 1 and f"IFCWALL('{guid}',#5,'W{index}'," in model, "WALL")


def _build():
    extensions = ET.Element("Extensions")
    for group, tag, value in (("TopicTypes", "TopicType", "Issue"),
                              ("TopicStatuses", "TopicStatus", "Open"), ("Users", "User", AUTHOR)):
        ET.SubElement(ET.SubElement(extensions, group), tag).text = value
    markup = ET.Element("Markup")
    files = ET.SubElement(ET.SubElement(markup, "Header"), "Files")
    source = ET.SubElement(files, "File", IfcProject=PROJECT, IsExternal="true")
    ET.SubElement(source, "Filename").text = "geometry.ifc"
    topic = ET.SubElement(markup, "Topic", Guid=str(TOPIC), TopicType="Issue", TopicStatus="Open")
    ET.SubElement(topic, "Title").text = TITLE
    ET.SubElement(topic, "CreationDate").text = CREATED
    ET.SubElement(topic, "CreationAuthor").text = AUTHOR
    refs = ET.SubElement(topic, "Viewpoints")
    documents = {"bcf.version": ET.Element("Version", VersionId="3.0"), "extensions.xml": extensions,
                 f"{TOPIC}/markup.bcf": markup}
    for kind, (eye, direction, up, parameter, value) in CAMERAS.items():
        guid = str(uuid5(TOPIC, kind))
        ref = ET.SubElement(refs, "ViewPoint", Guid=guid)
        ET.SubElement(ref, "Viewpoint").text = guid + ".bcfv"
        view = ET.Element("VisualizationInfo", Guid=guid)
        components = ET.SubElement(view, "Components")
        selection = ET.SubElement(components, "Selection")
        for wall in WALLS:
            ET.SubElement(selection, "Component", IfcGuid=wall)
        ET.SubElement(components, "Visibility", DefaultVisibility="true")
        camera = ET.SubElement(view, kind)
        for tag, vector in zip(VECTORS, (eye, direction, up), strict=True):
            node = ET.SubElement(camera, tag)
            for axis, number in zip("XYZ", vector, strict=True):
                ET.SubElement(node, axis).text = str(number)
        ET.SubElement(camera, parameter).text = str(value)
        ET.SubElement(camera, "AspectRatio").text = "1.5"
        documents[f"{TOPIC}/{guid}.bcfv"] = view

    output = BytesIO()
    with ZipFile(output, "w") as archive:
        for path, document in documents.items():
            entry = ZipInfo(path, date_time=(2026, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, ET.tostring(document, encoding="utf-8", xml_declaration=True))
    return output.getvalue()


def _viewpoint(ref, kind, documents):
    guid = str(uuid5(TOPIC, kind))
    filename = guid + ".bcfv"
    _check(ref.tag == "ViewPoint" and ref.attrib == {"Guid": guid}
           and len(ref) == 1 and ref.findtext("Viewpoint") == filename, "REFERENCE")
    view = documents[f"{TOPIC}/{filename}"]
    _check(view.tag == "VisualizationInfo" and view.attrib == {"Guid": guid}
           and _tags(view) == ["Components", kind], "VIEWPOINT")
    components, camera = view
    _check(_tags(components) == ["Selection", "Visibility"]
           and components[1].attrib == {"DefaultVisibility": "true"} and not len(components[1])
           and _tags(components[0]) == ["Component", "Component"], "COMPONENTS")
    selected = [node.get("IfcGuid") for node in components[0]]
    _check(selected == list(WALLS) and len(set(selected)) == 2
           and all(len(node.attrib) == 1 and not len(node) for node in components[0]), "SELECTION")
    eye, direction, up, parameter, value = CAMERAS[kind]
    _check(_tags(camera) == [*VECTORS, parameter, "AspectRatio"], "CAMERA")
    vectors = []
    for vector in camera[:3]:
        _check(_tags(vector) == list("XYZ"), "AXES")
        vectors.append([float(child.text) for child in vector])
    position, forward, vertical = vectors
    size, aspect = float(camera[3].text), float(camera[4].text)
    _check(all(math.isfinite(x) for x in (*position, *forward, *vertical, size, aspect))
           and math.isclose(math.hypot(*forward), 1) and math.isclose(math.hypot(*vertical), 1)
           and abs(sum(a * b for a, b in zip(forward, vertical))) < 1e-9
           and aspect > 0 and size > 0 and (parameter != "FieldOfView" or size < 180), "CAMERA_GEOMETRY")
    _check(vectors == [list(eye), list(direction), list(up)] and size == value and aspect == 1.5,
           "CAMERA_MISMATCH")
    field = "scale_m" if parameter == "ViewToWorldScale" else "field_of_view_deg"
    return dict(guid=guid, file=filename, camera=kind, ifc_guids=selected, position_m=position,
                direction=forward, up=vertical, aspect_ratio=aspect, **{field: size})


def _read(payload):
    paths = {"bcf.version", "extensions.xml", f"{TOPIC}/markup.bcf",
             *(f"{TOPIC}/{uuid5(TOPIC, kind)}.bcfv" for kind in CAMERAS)}
    with ZipFile(BytesIO(payload)) as archive:
        entries = archive.infolist()
        _check(len(entries) == len(paths) == 5 and {e.orig_filename for e in entries} == paths,
               "ZIP_MEMBERS")
        _check(all(e.compress_type == ZIP_STORED and e.flag_bits == 0
                   and e.external_attr == 0o100644 << 16 and 0 < e.file_size == e.compress_size <= 16384
                   for e in entries), "ZIP_TYPE")
        documents = {}
        for entry in entries:
            xml = archive.read(entry).decode("utf-8")
            _check("<!" not in xml and "\0" not in xml, "UNSUPPORTED_XML")
            documents[entry.filename] = ET.fromstring(xml)
    version = documents["bcf.version"]
    _check(version.tag == "Version" and version.attrib == {"VersionId": "3.0"} and not len(version), "VERSION")
    extensions = documents["extensions.xml"]
    _check(extensions.tag == "Extensions" and _tags(extensions) == ["TopicTypes", "TopicStatuses", "Users"]
           and all(len(group) == 1 for group in extensions)
           and extensions.findtext("TopicTypes/TopicType") == "Issue"
           and extensions.findtext("TopicStatuses/TopicStatus") == "Open"
           and extensions.findtext("Users/User") == AUTHOR, "EXTENSIONS")
    markup = documents[f"{TOPIC}/markup.bcf"]
    _check(markup.tag == "Markup" and _tags(markup) == ["Header", "Topic"], "MARKUP")
    source = markup.find("Header/Files/File")
    _check(_tags(markup[0]) == ["Files"] and _tags(markup[0][0]) == ["File"]
           and _tags(source) == ["Filename"] and source.attrib == {"IfcProject": PROJECT, "IsExternal": "true"}
           and source.findtext("Filename") == "geometry.ifc", "HEADER")
    topic = markup[1]
    _check(topic.attrib == dict(Guid=str(TOPIC), TopicType="Issue", TopicStatus="Open")
           and _tags(topic) == ["Title", "CreationDate", "CreationAuthor", "Viewpoints"]
           and [child.text for child in topic[:3]] == [TITLE, CREATED, AUTHOR], "TOPIC")
    refs = topic.find("Viewpoints")
    _check(len(refs) == 2 and len({ref.get("Guid") for ref in refs}) == 2, "VIEWPOINT_COUNT")
    views = [_viewpoint(ref, kind, documents) for ref, kind in zip(refs, CAMERAS, strict=True)]
    return dict(synthetic=True, version=version.get("VersionId"), sha256=sha256(payload).hexdigest(),
                source=SOURCE, source_sha256=SOURCE_SHA256, topic_guid=topic.get("Guid"),
                status=topic.get("TopicStatus"), title=topic.findtext("Title"), viewpoints=views,
                reader="stdlib", xsd_checked=False)


def _client(payload, receipt):
    from importlib.metadata import version
    from bcf.bcfxml import load

    client_version = version("bcf-client")
    _check(client_version == "0.9.0", "CLIENT_VERSION")
    with load(BytesIO(payload)) as bcf:
        _check(bcf.version.version_id == "3.0" and list(bcf.topics) == [str(TOPIC)], "CLIENT_TOPIC")
        handler = bcf.topics[str(TOPIC)]
        topic = handler.topic
        model, = handler.markup.header.files.file
        _check(model.ifc_project == PROJECT and model.filename == "geometry.ifc" and model.is_external
               and topic.guid == str(TOPIC) and topic.title == TITLE and topic.creation_author == AUTHOR
               and [topic.topic_type] == bcf.extensions.topic_types.topic_type == ["Issue"]
               and [topic.topic_status] == bcf.extensions.topic_statuses.topic_status == ["Open"],
               "CLIENT_MARKUP")
        refs = topic.viewpoints.view_point
        _check(len(refs) == len(handler.viewpoints) == 2, "CLIENT_VIEWPOINTS")
        for ref, row in zip(refs, receipt["viewpoints"], strict=True):
            info = handler.viewpoints[ref.viewpoint].visualization_info
            _check(ref.guid == info.guid == row["guid"] and ref.viewpoint == row["file"]
                   and [c.ifc_guid for c in info.components.selection.component] == row["ifc_guids"],
                   "CLIENT_SELECTION")
            ortho = row["camera"] == "OrthogonalCamera"
            camera = info.orthogonal_camera if ortho else info.perspective_camera
            _check(camera is not None and camera.aspect_ratio == row["aspect_ratio"]
                   and (camera.view_to_world_scale == row["scale_m"] if ortho
                        else camera.field_of_view == row["field_of_view_deg"]), "CLIENT_CAMERA")
            for key, vector in (("position_m", camera.camera_view_point), ("direction", camera.camera_direction),
                                ("up", camera.camera_up_vector)):
                _check([vector.x, vector.y, vector.z] == row[key], "CLIENT_VECTOR")
    receipt.update(reader="stdlib+bcf-client", client_version=client_version)


def verify(payload: bytes, *, check_client: bool = False) -> dict:
    """Only the published bytes are eligible for parsing. Never expand arbitrary input."""
    _check(isinstance(payload, bytes) and 0 < len(payload) <= MAX_BYTES, "SIZE")
    _source()
    _check(payload == _build(), "NOT_PUBLISHED_COPY")
    receipt = _read(payload)
    if check_client:
        try:
            _client(payload, receipt)
        except ImportError as exc:
            raise ValueError("BCF_DEMO_CLIENT_UNAVAILABLE") from exc
    return receipt


def public_bcf():
    payload = _build()
    return dict(data=b64encode(payload).decode("ascii"), receipt=verify(payload))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receive", type=Path, help="Verify a local byte-for-byte copy of the published DEMO")
    parser.add_argument("--check-client", action="store_true", help="Reopen with bcf-client 0.9.0")
    args = parser.parse_args()
    try:
        if args.receive:
            path = args.receive
            _check(not path.anchor.startswith(("//", "\\\\")) and path.is_file()
                   and not path.is_symlink() and path.stat().st_size <= MAX_BYTES, "FILE")
            with path.open("rb") as stream:
                payload = stream.read(MAX_BYTES + 1)
        else:
            payload = _build()
        receipt = verify(payload, check_client=args.check_client)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(receipt, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
