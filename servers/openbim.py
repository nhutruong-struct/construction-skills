"""Small local IFC-SPF and IDS workers. The hub owns storage and all approvals."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import re
import uuid
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

from servers.storage import MAX_FILE, ModelEvidence, encode


TOOLS = {"ifc_index", "ifc_validate_ids", "bim_check_classification",
         "bim_detect_clashes", "qto_diff", "bcf_propose_topics"}
SCHEMAS = {"IFC2X3", "IFC4", "IFC4X3_ADD2"}
GUID = re.compile(r"[0-3][a-zA-Z0-9_$]{21}")


def _row(subject, rule, detail, outcome="fail"):
    return {"subject": str(subject)[:512], "rule": rule, "outcome": outcome,
            "detail": str(detail)[:512]}


def _model(data):
    import ifcopenshell

    if len(data) > 32 * 1024 * 1024:
        raise ValueError("Use a smaller IFC-SPF model (32 MiB maximum)")
    text = data.decode("utf-8-sig").strip()
    if not text.startswith("ISO-10303-21;") or not text.endswith("END-ISO-10303-21;"):
        raise ValueError("Expected a complete IFC-SPF file")
    schema = re.search(r"\bFILE_SCHEMA\s*\(\s*\(\s*'([^']+)'\s*\)\s*\)", text, re.I)
    if not schema or schema[1].upper() not in SCHEMAS:
        raise ValueError("Unsupported IFC-SPF schema identifier")
    model = ifcopenshell.file.from_string(text)
    if model.schema_identifier != schema[1].upper() or len(model.by_type("IfcProject")) != 1:
        raise ValueError("Expected one project in IFC2X3, IFC4 or IFC4X3_ADD2")
    return model


def _subject(item):
    return getattr(item, "GlobalId", None) or f"#{item.id()}"


class _Artifact:
    """Encode a complete index or delta incrementally. Never publish a partial array."""
    def __init__(self, field, **metadata):
        self.stream = io.BytesIO()
        self.stream.write(b"{" + encode(field) + b":[")
        self.tail = b"]," + encode(metadata)[1:]
        self.count = 0

    def append(self, item):
        self.count += 1
        if self.stream is None:
            return
        if self.count > 1:
            self.stream.write(b",")
        data = encode(item)
        if self.stream.tell() + len(data) + len(self.tail) > MAX_FILE:
            self.stream.close()
            self.stream = None
            return
        self.stream.write(data)

    def finish(self):
        if self.stream is None or self.stream.tell() + len(self.tail) > MAX_FILE:
            return None
        self.stream.write(self.tail)
        return self.stream.getvalue()


def _report(ctx, rows, artifact=None, *, ids=False):
    """Keep the complete response unchanged. Mark any evidence or artifact omission."""
    evidence = ModelEvidence(rows)
    if hasattr(ctx, "model_report"):
        report, asset = ctx.model_report(evidence, artifact.finish if artifact else None)
    else:
        report = ctx.report(evidence)
        data = artifact.finish() if artifact else None
        asset = ctx.put("json", json.loads(data)) if data else None
    result = dict(report_id=report)
    if evidence.stored < evidence.total or artifact is not None and asset is None:
        hint = ("Chia bộ IDS theo nhóm yêu cầu hoặc xuất lại IFC theo tầng hay bộ môn."
                if ids else "Xuất lại IFC theo tầng hoặc bộ môn, giữ cùng phạm vi giữa các lần sửa.")
        result.update(truncated=True, report_count=evidence.total, stored_count=evidence.stored,
                      scope_hint=hint + " Giữ quan hệ và GlobalId, chạy lại từng phần. Không cắt tệp theo dòng.")
    return result, asset


def _index(args, ctx):
    from ifcopenshell.util.element import get_container

    raw = ctx.read(args["model_id"])
    model = _model(raw)
    project, = model.by_type("IfcProject")
    units = {}
    for unit in getattr(project.UnitsInContext, "Units", []):
        if unit.is_a("IfcNamedUnit"):
            prefix = getattr(unit, "Prefix", None) or ""
            units[unit.UnitType] = prefix + (getattr(unit, "Name", None) or unit.is_a())
    index = _Artifact("elements", schema=model.schema_identifier, model_id=args["model_id"],
                      sha256=sha256(raw).hexdigest(), project=project.GlobalId, units=units)
    counts = Counter(i.GlobalId for i in model.by_type("IfcRoot"))

    def findings():
        if "LENGTHUNIT" not in units:
            yield _row(_subject(project), "unit", "Missing length unit", "unknown")
        for element in model.by_type("IfcElement"):
            guid = element.GlobalId
            container = get_container(element)
            if not GUID.fullmatch(guid or "") or counts[guid] != 1:
                yield _row(f"#{element.id()}", "identity", "Invalid or duplicate GlobalId")
            if not container:
                yield _row(_subject(element), "containment", "Missing spatial container", "warning")
            index.append({"guid": guid, "step": element.id(), "class": element.is_a(),
                          "name": element.Name, "container": _subject(container) if container else None})

    result, asset = _report(ctx, findings(), index)
    return {**result, "index_id": asset, "schema": model.schema_identifier, "elements": index.count}


def _failed_detail(facet, failure):
    from ifcopenshell.util.element import get_pset

    pset, field = getattr(facet, "propertySet", None), getattr(facet, "baseName", None)
    if isinstance(pset, str) and isinstance(field, str):
        value = get_pset(failure["element"], pset, field)
        if value is None or value == "":
            return f"{pset}.{field} is " + ("absent" if value is None else "empty")
        return f"{pset}.{field} — {failure['reason']}"
    return f"{type(facet).__name__} — {failure['reason']}"


def _ids(args, ctx):
    from ifctester import ids
    from xmlschema import XMLSchema

    xml = ctx.read(args["ids_id"])
    if len(xml) > 2 * 1024 * 1024 or b"<!DOCTYPE" in xml.upper() or b"\x00" in xml:
        raise ValueError("Expected UTF-8 IDS up to 2 MiB without DTD")
    # Never load a schema location supplied by an IDS file.
    xsd = XMLSchema(Path(ids.__file__).with_name("ids.xsd"), allow="local", defuse="always")
    data = xsd.decode(xml, validation="strict", strip_namespaces=True,
                      namespaces={"": "http://standards.buildingsmart.org/IDS"})
    rules = ids.Ids().parse(data)
    model = _model(ctx.read(args["model_id"]))
    rules.validate(model, should_filter_version=True)
    checked = failed = skipped = 0
    failures = False
    specs = data["specifications"]["specification"]

    def findings():
        nonlocal checked, failed, skipped, failures
        for i, (raw, spec) in enumerate(zip(specs, rules.specifications, strict=True), 1):
            identifier = raw.get("@identifier") or ""
            rule = identifier if re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", identifier) else f"IDS_{i}"
            if not spec.is_ifc_version:
                skipped += 1
                yield _row(spec.name, rule, f"Excluded schema {model.schema_identifier}", "unknown")
                continue
            failures |= spec.status is False
            if not spec.applicable_entities:
                outcome = "fail" if spec.minOccurs else "info"
                yield _row(spec.name, rule, "Empty applicability set", outcome)
            if spec.maxOccurs == 0:
                yield from (_row(_subject(e), rule, "Prohibited applicability") for e in spec.applicable_entities)
                continue
            checked += len(spec.requirements) * len(spec.applicable_entities)
            for facet in spec.requirements:
                for failure in facet.failures:
                    failed += 1
                    # Avoid repeating expensive property lookups beyond the retained prefix.
                    yield lambda f=failure, r=rule, req=facet: _row(_subject(f["element"]), r, _failed_detail(req, f))

    result, _ = _report(ctx, findings(), ids=True)
    return {**result, "checked": checked, "failed": failed, "skipped": skipped,
            "verdict": "fail" if failures else "incomplete" if skipped else "pass"}


def _classification(args, ctx):
    from ifcopenshell.util.classification import get_classification, get_references

    model = _model(ctx.read(args["model_id"]))
    table = ctx.json(args["dictionary_id"])
    system = args["system"]
    if (table["system"] != system or not isinstance(table["edition"], str)
            or not table["edition"] or not isinstance(table["codes"], list)
            or not table["codes"] or not isinstance(table.get("deprecated", []), list)):
        raise ValueError("A matching classification system, edition and code list are required")
    codes, retired = set(table["codes"]), set(table.get("deprecated", []))
    if not all(isinstance(s, str) and s.strip() for s in codes | retired):
        raise ValueError("Invalid dictionary code")
    missing = invalid = 0

    def findings():
        nonlocal missing, invalid
        for item in model.by_type("IfcElement"):
            refs = []
            for ref in get_references(item):
                if not ref.is_a("IfcClassificationReference"):
                    continue
                source = get_classification(ref)
                if source and source.Name == system:
                    code = ref.ItemReference if model.schema == "IFC2X3" else ref.Identification
                    refs.append((source.Edition, code))
            if not refs:
                missing += 1
                yield _row(_subject(item), "classification_missing", f"No {system} reference")
                continue
            issues = []
            for edition, code in sorted(refs, key=str):
                if edition != table["edition"]:
                    issues.append(f"{code} edition {edition} differs from {table['edition']}")
                elif code in retired:
                    issues.append(f"{code} deprecated")
                elif code not in codes:
                    issues.append(f"{code} unknown")
            if issues:
                invalid += 1
                yield _row(_subject(item), "classification_invalid", ", ".join(issues))

    result, _ = _report(ctx, findings())
    return {**result, "missing": missing, "invalid": invalid}


def _bcf(args, ctx):
    if args["bcf_id"] is not None or args["action"] != "create":
        raise ValueError("Only a new BCF 3.0 file is supported")
    report = args["findings_id"]
    try:
        evidence = ctx.rows(report)
    except ValueError as exc:
        if str(exc) != "REPORT_NOT_FOUND":
            raise
        report = ctx.json(report)["report_id"]
        evidence = ctx.rows(report)
    findings = [r for r in evidence if r["outcome"] == "fail"]
    if not 1 <= len(findings) <= 1000:
        raise ValueError("Select a report with 1–1000 failed findings")
    stream = io.BytesIO()
    created = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = []
    with ZipFile(stream, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("bcf.version", '<Version VersionId="3.0"/>')
        archive.writestr("extensions.xml", (
            "<Extensions><TopicTypes><TopicType>Issue</TopicType></TopicTypes>"
            "<TopicStatuses><TopicStatus>Open</TopicStatus></TopicStatuses></Extensions>"))
        for row in findings:
            guid = str(uuid.uuid4())
            markup = ET.Element("Markup")
            topic = ET.SubElement(markup, "Topic", Guid=guid, TopicType="Issue", TopicStatus="Open")
            ET.SubElement(topic, "Title").text = f"{row['rule']} | {row['subject']}"
            ET.SubElement(topic, "CreationDate").text = created
            ET.SubElement(topic, "CreationAuthor").text = "construction-skills"
            ET.SubElement(topic, "Description").text = (
                f"{row['subject']} — {row['detail']} (report {args['findings_id']})")
            payload = ET.tostring(markup, encoding="utf-8", xml_declaration=True)
            ET.fromstring(payload)
            archive.writestr(f"{guid}/markup.bcf", payload)
            rows.append(_row(row["subject"], row["rule"], f"BCF topic {guid}", "info"))
    return {"proposal_id": ctx.propose("bcf", stream.getvalue()), "topics": len(rows),
            "report_id": ctx.report(rows)}


def _number(value):
    if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
        raise ValueError("Expected a non-negative finite number")
    return value


def _clashes(args, ctx):
    import ifcopenshell.geom as geom
    from ifcopenshell.util.element import get_container

    federation = ctx.json(args["federation_id"])
    set_a, set_b = (ctx.json(args[key]) for key in ("set_a_id", "set_b_id"))
    if federation.get("coordinates_confirmed") is not True:
        raise ValueError("Confirm common world coordinates before federation")
    if not isinstance(federation["models"], list) or not 1 <= len(federation["models"]) <= 4:
        raise ValueError("Use 1–4 aligned model snapshots")
    kind = args["kind"]
    if kind == "soft" and set_a.get("service_envelopes") is not True:
        raise ValueError("Soft clashes require explicit service envelope solids in set A")
    if kind not in ("hard", "clearance", "soft"):
        raise ValueError("Unsupported clash type")
    tolerance, threshold = _number(args["tolerance_mm"]), _number(args["threshold_mm"])
    if kind == "clearance" and (not threshold or tolerance):
        raise ValueError("Use positive threshold and zero tolerance for clearance")
    if kind != "clearance" and threshold:
        raise ValueError("Use zero threshold and penetration tolerance for solid clashes")
    for group in (set_a, set_b):
        if (not isinstance(group["guids"], list) or not 1 <= len(group["guids"]) <= 100
                or not all(GUID.fullmatch(g) for g in group["guids"])):
            raise ValueError("Use 1–100 IFC GlobalIds per set")
    left, right = set(set_a["guids"]), set(set_b["guids"])
    if left & right:
        raise ValueError("Select disjoint sets")
    targets = left | right
    # Keep IFC owners alive while SWIG wrappers in the BVH refer to their entities.
    models, entities, found = [], {}, set()
    tree = geom.tree()
    settings = geom.settings()
    settings.set("use-world-coords", True)
    for snapshot in federation["models"]:
        raw = ctx.read(snapshot["model_id"])
        if sha256(raw).hexdigest() != snapshot["sha256"]:
            raise ValueError("Federation digest mismatch")
        model = _model(raw)
        models.append(model)
        project = model.by_type("IfcProject")[0]
        if not any(getattr(u, "UnitType", None) == "LENGTHUNIT"
                   for u in getattr(project.UnitsInContext, "Units", [])):
            raise ValueError("Missing model length unit")
        selected = []
        for element in model.by_type("IfcElement"):
            guid = element.GlobalId
            if guid in targets:
                if guid in entities:
                    raise ValueError("Ambiguous GlobalId across selected models")
                selected.append(element)
                entities[guid] = element
        if selected:
            iterator = geom.iterator(settings, model, 1, include=selected)
            if iterator.initialize():
                while True:
                    shape = iterator.get()
                    if shape.geometry.faces:
                        tree.add_element(shape)
                        found.add(shape.guid)
                    if not iterator.next():
                        break
    unresolved = sorted(targets - found)
    rows = [_row(guid, "geometry", "Missing element or mesh", "unknown") for guid in unresolved]
    a, b = ([entities[g] for g in sorted(group & found)] for group in (left, right))
    matches = []
    if a and b:
        if kind == "clearance":
            matches = tree.clash_clearance_many(a, b, clearance=threshold / 1000, check_all=True)
        else:
            matches = tree.clash_intersection_many(a, b, tolerance=tolerance / 1000, check_all=True)
    pairs = []
    for clash in matches:
        ga, gb = clash.a.get_argument(0), clash.b.get_argument(0)
        if ga not in left:
            ga, gb = gb, ga
        if kind != "clearance" and clash.clash_type == 2:
            unresolved.append(f"{ga}/{gb}")
            rows.append(_row(unresolved[-1], kind, "Surface contact only", "unknown"))
            continue
        locations, systems = set(), set()
        for entity in (entities[ga], entities[gb]):
            parent = get_container(entity, ifc_class="IfcBuildingStorey")
            if parent:
                locations.add(parent.Name or _subject(parent))
            for rel in entity.HasAssignments:
                if rel.is_a("IfcRelAssignsToGroup") and rel.RelatingGroup.is_a("IfcSystem"):
                    systems.add(rel.RelatingGroup.Name or _subject(rel.RelatingGroup))
        mm = round(clash.distance * 1000, 6)
        pairs.append({"a": ga, "b": gb, "kind": kind, "distance_mm": mm,
                      "point_m": list(clash.p1), "storey": "/".join(sorted(locations)) or "unknown",
                      "system": "/".join(sorted(systems)) or "unknown"})
    pairs.sort(key=lambda pair: (pair["a"], pair["b"]))
    rows.extend(_row(f"{p['a']}/{p['b']}", kind, f"{kind} {p['distance_mm']} mm") for p in pairs)
    report = ctx.report(rows)
    key = ctx.put("json", {"pairs": pairs, "unresolved": unresolved, "report_id": report})
    return {"pairs_id": key, "hits": len(pairs), "unresolved": len(unresolved), "report_id": report}


def _measure(element, measures):
    from ifcopenshell.util.unit import get_property_unit

    # Only occurrence-level, explicit IFC quantities in unprefixed SI units.
    units = {"m": ("IfcQuantityLength", "METRE"), "m2": ("IfcQuantityArea", "SQUARE_METRE"),
             "m3": ("IfcQuantityVolume", "CUBIC_METRE")}
    values = {}
    for rel in element.IsDefinedBy:
        if not rel.is_a("IfcRelDefinesByProperties"):
            continue
        qto = rel.RelatingPropertyDefinition
        if not qto.is_a("IfcElementQuantity"):
            continue
        for q in qto.Quantities:
            if q.Name not in measures:
                continue
            expected = units[measures[q.Name]]
            unit = get_property_unit(q, element.file)
            if (q.Name in values or not q.is_a(expected[0]) or not unit or not unit.is_a("IfcSIUnit")
                    or unit.Prefix or unit.Name != expected[1]):
                return None
            values[q.Name] = _number(q[3])
    return values if values.keys() == measures.keys() else None


def _diff(args, ctx):
    measures = ctx.json(args["measurement_id"])["measures"]
    limits = ctx.json(args["tolerance_id"])["absolute"]
    if (not isinstance(measures, dict) or not measures or not isinstance(limits, dict)
            or limits.keys() != measures.keys() or set(measures.values()) - {"m", "m2", "m3"}):
        raise ValueError("Match each IFC quantity name with a supported SI unit and absolute tolerance")
    limits = {k: Decimal(str(_number(v))) for k, v in limits.items()}
    snapshots, projects = [], []
    for key in ("before_id", "after_id"):
        model = _model(ctx.read(args[key]))
        projects.append(model.by_type("IfcProject")[0].GlobalId)
        by_guid = defaultdict(list)
        for item in model.by_type("IfcElement"):
            by_guid[_subject(item)].append((item.is_a(), _measure(item, measures)))
        snapshots.append(by_guid)
    if not projects[0] or projects[0] != projects[1]:
        raise ValueError("Two revisions of the same IFC project are required")
    old, new = snapshots
    changes = _Artifact("changes", units=measures)
    counts = dict(added=0, removed=0, changed=0, ambiguous=0)

    def findings():
        for guid in sorted(old.keys() | new.keys()):
            x, y = old.get(guid, []), new.get(guid, [])
            before, after = (entries[0][1] if len(entries) == 1 else None for entries in (x, y))
            if (not GUID.fullmatch(guid) or (x and before is None) or (y and after is None)
                    or (x and y and x[0][0] != y[0][0])):
                state = "ambiguous"
            elif not x or not y:
                state = "added" if y else "removed"
            elif any(abs(Decimal(str(before[k])) - Decimal(str(after[k]))) > limit
                     for k, limit in limits.items()):
                state = "changed"
            else:
                continue
            counts[state] += 1
            changes.append({"guid": guid, "state": state, "before": before, "after": after})
            yield _row(guid, "qto_diff", f"{state} {before} → {after}",
                       "unknown" if state == "ambiguous" else "info")

    result, asset = _report(ctx, findings(), changes)
    return {**counts, **result, "delta_id": asset}


def run(name, args, ctx):
    handlers = {"ifc_index": _index, "ifc_validate_ids": _ids,
                "bim_check_classification": _classification, "bim_detect_clashes": _clashes,
                "qto_diff": _diff, "bcf_propose_topics": _bcf}
    if name not in handlers:
        raise ValueError("Unsupported OpenBIM operation")
    try:
        return handlers[name](args, ctx)
    except (ImportError, MemoryError):
        raise
    except ValueError as exc:
        if type(exc) is ValueError:
            raise
        raise ValueError(f"{name}: invalid data ({type(exc).__name__})") from exc
    except Exception as exc:
        # Libraries may include raw file content or local paths in exception text.
        raise ValueError(f"{name}: invalid input or unsupported data ({type(exc).__name__})") from exc
