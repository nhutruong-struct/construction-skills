"""Build and independently re-extract the approved synthetic IFC4 equipment fixture."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid5, NAMESPACE_URL

from servers.handover_review import COLUMNS
from servers.storage import check

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "equipment.ifc"
MODEL = HERE / "model.json"


def build():
    import ifcopenshell as ifc

    file = ifc.file(schema="IFC4")
    header = file.header.file_name
    header.name = SOURCE.name
    header.time_stamp = "2026-05-06T00:00:00"
    header.author, header.organization = ("Demo",), ("Construction Skills",)
    header.preprocessor_version = header.originating_system = "Construction Skills"
    file.header.file_description.description = ("Synthetic handover exercise without geometry",)
    create = file.create_entity

    def guid(key):
        return ifc.guid.compress(uuid5(NAMESPACE_URL, "urn:demo-vn:CS-FM-1:" + key).hex)

    def root(cls, code, **data):
        return create("Ifc" + cls, GlobalId=guid(cls + ":" + code), Name=code, **data)

    def props(parent, values):
        entries = [create("IfcPropertySingleValue", Name=k,
                          NominalValue=create("IfcBoolean" if type(v) is bool else "IfcLabel", v))
                   for k, v in values.items()]
        pset = create("IfcPropertySet", GlobalId=guid(parent.Name + "-pset"), Name="CS_FM_1",
                      HasProperties=entries)
        if parent.is_a("IfcTypeObject"):
            parent.HasPropertySets = [pset]
        else:
            root("RelDefinesByProperties", parent.Name, RelatedObjects=[parent], RelatingPropertyDefinition=pset)

    unit = create("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE")
    project = root("Project", "demo-vn", UnitsInContext=create("IfcUnitAssignment", Units=[unit]))
    props(project, dict(source_id="MEP-DEMO", revision="R03", observed_on="2026-05-06"))
    building = root("Building", "CS-HN", Description="Nhà kỹ thuật giả định", CompositionType="ELEMENT")
    level = root("BuildingStorey", "L01", CompositionType="ELEMENT", Elevation=0.)
    rooms = {key: root("Space", key, CompositionType="ELEMENT") for key in ("PUMP-ROOM", "AHU-ROOM")}
    for parent, children in ((project, [building]), (building, [level]), (level, list(rooms.values()))):
        root("RelAggregates", parent.Name, RelatingObject=parent, RelatedObjects=children)

    for label, cls, predefined, space, system, category, unit_code, components in (
        ("P-CIR", "Pump", "CIRCULATOR", "PUMP-ROOM", "SYS-W", "PUMP", "L/s",
         (("P-01", "001", "12.5", "2026-03-01"), ("P-02", "002", "12.5", "2026-03-02"))),
        ("F-AX", "Fan", "TUBEAXIAL", "AHU-ROOM", "SYS-A", "FAN", "m3/h",
         (("F-01", "003", "2400", "2026-03-12"),)),
    ):
        kind = root(cls + "Type", label, PredefinedType=predefined)
        props(kind, dict(category=category, manufacturer="Thiết bị mẫu", model_number="CS-" + label))
        group = root("DistributionSystem", system)
        devices = []
        for name, suffix, capacity, installed in components:
            item = root(cls, name, Tag="AS-" + suffix, PredefinedType=predefined)
            devices.append(item)
            props(item, dict(fm_id="FM-" + suffix, serial="SN-" + suffix, installed_on=installed,
                             warranty_until="2028" + installed[4:], capacity=capacity, unit=unit_code, verified=True))
            for purpose, prefix in (("manual", "OM"), ("warranty", "BH")):
                ref = prefix + "-" + suffix
                document = create("IfcDocumentInformation", Identification=ref, Name=ref + "-DOC",
                                  Purpose=purpose, Revision="A01")
                root("RelAssociatesDocument", ref, RelatedObjects=[item], RelatingDocument=document)
        root("RelDefinesByType", label, RelatedObjects=devices, RelatingType=kind)
        root("RelAssignsToGroup", system, RelatedObjects=devices, RelatingGroup=group)
        root("RelContainedInSpatialStructure", space, RelatedElements=devices, RelatingStructure=rooms[space])
    return file.to_string().replace("\r\n", "\n").encode("utf-8")


def extract(raw):
    """For this specific sample only. Never assume supply of location, unit or warranty data."""
    from ifcopenshell.validate import json_logger, validate
    from ifcopenshell.util.element import get_pset
    from servers.openbim import _model

    file = _model(raw)
    log = json_logger()
    validate(file, log)
    check(not log.statements, "EQUIPMENT_SCHEMA")
    roots = file.by_type("IfcRoot")
    check(len({obj.GlobalId for obj in roots}) == len(roots), "EQUIPMENT_IDENTITY")

    def props(item):
        data = get_pset(item, "CS_FM_1", should_inherit=False)
        check(data, "EQUIPMENT_MISSING_PROPERTIES")
        return {k: v for k, v in data.items() if k != "id"}

    def parent(item):
        relation, = item.Decomposes
        return relation.RelatingObject.Name

    project, = file.by_type("IfcProject")
    building, = file.by_type("IfcBuilding")
    check(parent(building) == project.Name, "EQUIPMENT_BUILDING")
    tables = {k: [] for k in COLUMNS}
    tables["Facility"].append(dict(name=building.Name, description=building.Description))
    for item in file.by_type("IfcBuildingStorey"):
        tables["Level"].append(dict(name=item.Name, facility_name=parent(item)))
    for item in file.by_type("IfcSpace"):
        tables["Space"].append(dict(name=item.Name, level_name=parent(item)))
    for item in file.by_type("IfcTypeObject"):
        tables["Type"].append(dict(name=item.Name, **props(item)))
    for item in file.by_type("IfcElement"):
        assignment, = item.IsTypedBy
        container, = item.ContainedInStructure
        tables["Component"].append(dict(name=item.Name, type_name=assignment.RelatingType.Name,
                                        space_name=container.RelatingStructure.Name,
                                        asset_id=item.Tag, ifc_guid=item.GlobalId, **props(item)))
    for system in file.by_type("IfcDistributionSystem"):
        rel, = system.IsGroupedBy
        tables["System"].append(dict(name=system.Name, component_names=sorted(e.Name for e in rel.RelatedObjects)))
    for rel in file.by_type("IfcRelAssociatesDocument"):
        doc = rel.RelatingDocument
        device, = rel.RelatedObjects
        tables["Document"].append(dict(name=doc.Name, component_name=device.Name, kind=doc.Purpose,
                                       reference=doc.Identification, revision=doc.Revision))
    for table, rows in tables.items():
        check(all(row.keys() == set(COLUMNS[table]) for row in rows), "EQUIPMENT_COLUMNS")
        rows.sort(key=lambda r: r["name"])
        tables[table] = [{k: row[k] for k in COLUMNS[table]} for row in rows]
    return dict(project_id=project.Name, **props(project), source_sha256=sha256(raw).hexdigest(), tables=tables)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Refresh the two tracked, synthetic fixtures")
    options = parser.parse_args()
    raw = build() if options.build else SOURCE.read_bytes()
    result = extract(raw)
    if options.build:
        SOURCE.write_bytes(raw)
        MODEL.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    check(result == json.loads(MODEL.read_bytes()), "EQUIPMENT_EXTRACT_DRIFT")
    print(json.dumps(dict(sha256=result["source_sha256"], rows={k: len(v) for k, v in result["tables"].items()})))


if __name__ == "__main__":
    main()
