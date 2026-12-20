"""Closed native schemas, shared between the static guide, MCP and operator CLI."""
from servers.onboarding_schema import obj, pick, string, tool
from servers.native_pipe import PROTOCOL_VERSION

ID = {"type": "integer", "minimum": 1, "maximum": 2147483647}
LIMIT = {"type": "integer", "minimum": 1, "maximum": 199}
XYZ = {"type": "number", "minimum": -1e9, "maximum": 1e9}
GUID = {"type": "string", "pattern": "^[a-fA-F0-9]{8}(-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}$"}
CATEGORY = {"type": "string", "pattern": "^OST_[A-Za-z0-9_]{1,100}$"}
PIN = {"document_id": {"type": "string", "pattern": "^(revit|autocad|navisworks)_[0-9]{1,10}_[a-f0-9]{32}$"},
       "revision": {"type": "string", "pattern": "^[a-f0-9]{64}$"}}
QUERIES = {
    "revit": {"view": {}, "selection": {}, "links": {}, "category": dict(category=CATEGORY, limit=LIMIT),
              "types": dict(category=CATEGORY, limit=LIMIT), "shared": dict(element_id=ID)},
    "autocad": {"drawing": {}, "layers": dict(limit=LIMIT), "entities": dict(layer=string(100), limit=LIMIT)},
    "navisworks": {"models": {}, "selection": {}, "tests": {}, "results": dict(test_id=GUID, limit=LIMIT)},
}
CHANGES = {
    "revit": {
        "wall": dict(level_id=ID, type_id=ID, x1_mm=XYZ, y1_mm=XYZ, x2_mm=XYZ, y2_mm=XYZ,
                     height_mm={"type": "number", "exclusiveMinimum": 0, "maximum": 1000000}),
        "parameter": dict(element_id=ID, guid=GUID, value=string(120)),
        "sheet": dict(number=string(50), title=string(100), titleblock_id=ID, view_id=ID, x_mm=XYZ, y_mm=XYZ),
        "export": dict(view_id=ID, format=pick("ifc", "pdf", "dwg")),
    },
    "autocad": {"layer": dict(name=string(100), color={"type": "integer", "minimum": 1, "maximum": 255}),
                "line": dict(layer=string(100), x1=XYZ, y1=XYZ, x2=XYZ, y2=XYZ)},
    "navisworks": {"rerun": dict(test_id=GUID)},
}
READ = {"revit_read": "revit", "cad_read": "autocad", "navis_read": "navisworks"}
ABOUT = {
    "revit": "Read the active Revit view, selected elements, category (e.g. OST_Walls), types, links or shared text parameters.",
    "autocad": "Read the active AutoCAD drawing, layer list or top-level entities by exact layer or * in drawing units.",
    "navisworks": "Read Navisworks Manage federation, selection, saved clash tests or saved results. A saved result is not a fresh run.",
}
ALIASES = {
    "revit_query": ("revit", "Read one registered JSON filter with an action such as category or selection."),
    "revit_propose_elements": ("revit", "Preview one basic straight wall from batch_id JSON with level, type and dimensions in mm."),
    "revit_propose_parameters": ("revit", "Preview one instance shared text update. family_map_id supplies element_id, bindings_id supplies guid and value."),
    "revit_propose_export": ("revit", "Preview one view export. views_id contains view_id, profile_id must specify the local default profile."),
    "docs_propose_sheets": ("revit", "Preview one new Revit sheet with one viewport. Only empty tag rules are supported."),
    "navis_propose_test": ("navisworks", "Preview rerunning one saved clash test by test_id GUID in Navisworks Manage."),
}
NAMES = {*READ, *ALIASES, "native_status", "native_propose", "native_receipt"}


def variants(actions):
    return {"anyOf": [obj(action=pick(name), **fields) for name, fields in actions.items()]}


def specs(hosts, writable, catalog):
    if not hosts:
        return {}
    entries = [tool("native_status", "Only for the Construction Skills add-in. Prefer an existing RevitBridge or "
                    "AutoCADBridge for direct work. For this add-in, obtain the active session "
                    "document_id and revision for reads and previews. A change requires a fresh status.",
                    obj(host=pick(*hosts)), obj(host=pick(*hosts), pid=ID, **PIN,
                                               protocol_version={"type": "integer", "const": PROTOCOL_VERSION}))]
    receipt = catalog["native_receipt"]
    entries.append(tool("native_receipt", receipt["description"], receipt["inputSchema"], receipt["outputSchema"]))
    for name, host in READ.items():
        if host in hosts:
            entries.append(tool(name, ABOUT[host]+" Call native_status first. Fetch rows with read_report.",
                                obj(**PIN, query=variants(QUERIES[host])),
                                obj(report_id=string(), count={"type": "integer", "minimum": 0, "maximum": 200})))
    if writable:
        entries.append(tool("native_propose", "Preview a single change in the pinned Autodesk document. "
                            "Use plan_actions with this same document_id as target_id and current revision. "
                            "Requires separate CLI approval and confirmation in the desktop application.",
                            obj(**PIN, change=variants({k: v for h in hosts for k, v in CHANGES[h].items()})),
                            obj(proposal_id=string(), report_id=string())))
    for name, (host, description) in ALIASES.items():
        if host in hosts and (writable or name == "revit_query"):
            spec = catalog[name]
            entries.append(tool(name, description, spec["inputSchema"], spec["outputSchema"]))
    return {t["name"]: t for t in entries}
