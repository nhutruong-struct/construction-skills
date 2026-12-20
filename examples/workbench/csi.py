"""Synthetic ETABS extracts, no project data or native CSI dependencies."""
from copy import deepcopy
from hashlib import sha256

from servers.csi_tables import import_data
from servers.storage import encode


class _Fixture:
    def __init__(self, assets):
        self.json = assets.__getitem__

    def read(self, key):
        return encode(self.json(key))

    def inspect(self, key):
        return {"sha256": sha256(self.read(key)).hexdigest()}

    def kind(self, key):
        return "json"


def import_args(revision):
    return dict(product="ETABS", version="demo-01", source_id="etabs-" + revision.lower(),
                mapping_id={"K04": "columns-01", "K05": "columns-02"}[revision],
                units_id="units-01", analysis_revision=revision, scope_id="block-b")


def _extract(revision, forces):
    args = import_args(revision)
    rows = [dict(table="Joint Reactions", scope_id="block-b", revision=revision,
                 member_id=f"OBJ-C{i:02}", element_id=f"J{i}", level="B1", grid=f"A/{i}",
                 station="base", axis="Global", combination="U01", step="static",
                 component="Fz", mode="single", value=force, unit="N",
                 section="", material="", connection="") for i, force in enumerate(forces, 1)]
    rows.append(dict(table="Frame Sections", scope_id="block-b", revision=revision,
                     member_id="OBJ-D3", element_id="E03", level="L2", grid="A/3-4",
                     station="", axis="", combination="", step="", component="width", mode="",
                     value="0.35", unit="m", section="B350", material="M-01", connection="I-J"))
    config = dict(product="ETABS", version="demo-01", scope_id="block-b", analysis_revision=revision,
                  model_id="B-demo", run_id="run-" + revision, filter="4 gối và một dầm khu B",
                  mass_source="MS01", exported_at=f"2026-07-{revision[1:]}T09:00:00+07:00",
                  tables={"Joint Reactions": "reaction", "Frame Sections": "width"},
                  columns={k: "UniqueName" if k == "member_id" else k for k in rows[0]})
    for row in rows:
        row["UniqueName"] = row.pop("member_id")
    assets = {args["source_id"]: rows, args["mapping_id"]: config, "units-01": {"Fz": "N", "width": "m"}}
    return assets


def cases():
    a = _extract("K04", [300000, 350000, 400000, 435000])
    b = _extract("K05", [300000, 350000, 400000, 440000])
    exports = {"csi-" + rev.lower(): {"data": import_data(import_args(rev), _Fixture(assets))}
               for rev, assets in (("K04", a), ("K05", b))}
    refs = []
    received = []
    for i in range(1, 6):
        mark = f"C{i:02}" if i <= 4 else "D3"
        refs.append(dict(member_id="OBJ-" + mark, element_id=f"J{i}" if i <= 4 else "E03", mark=mark,
                         bim_id=f"BIM-{mark}", target_id=mark, target_element_id=f"R{i}",
                         confirmed=True, source=f"MAP-01#{i}"))
        if i <= 4:
            received.append(dict(table="reaction", scope_id="block-b", revision="K04",
                                 member_id=mark, element_id=f"R{i}", unit="kN",
                                 level="B1", grid=f"A/{i}", station="base", axis="Global",
                                 combination="U01", step="static", component="Fz", mode="single",
                                 value=[300, 350, 400, 450][i - 1]))
    common = {**a, "csi-k04": exports["csi-k04"], "member-01": dict(scope_id="block-b", rows=refs)}
    basis = dict(scope_id="block-b", source="BASIS-demo", mass_source="MS01",
                 required_results=[dict(member_id=f"OBJ-C{i:02}", element_id=f"J{i}",
                                        combination="U01", component="Fz") for i in range(1, 5)])
    drawings = dict(scope_id="block-b", rows=[
        dict(member_id="OBJ-D3", element_id="E03", bim_id="BIM-D3", sheet="S-203",
             level="L2", grid="A/3-4", section="B350", material="M-01", connection="I-J",
             revision="K05", change="Lỗ mở mới trên dầm D3", width=350, unit="mm")])
    rules = {"compare-01": dict(scope_id="block-b", source="QT-demo#1", from_axis="Global",
                                to_axis="Global", axes_confirmed=True, signs={"Fz": 1},
                                combinations={"U01": "U01"}, units={"Fz": "kN"}, tolerance={"kN": 0})}
    return {
        "csi_tables_import": dict(args=import_args("K04"), assets=deepcopy(a),
                                  expect=dict(imported=5, tables=2, unresolved=0)),
        "csi_model_audit": dict(args=dict(analysis_export_id="csi-k04", member_map_id="member-01",
                                          drawing_register_id="drawings-01", design_basis_id="basis-01"),
                                assets=deepcopy({**common, "drawings-01": drawings, "basis-01": basis}),
                                expect=dict(stale=1, sections_matched=1, review_needed=1)),
        "csi_results_compare": dict(args=dict(before_id="csi-k04", after_id="csi-k05",
                                              member_map_id="member-01", comparison_id="compare-01"),
                                    assets=deepcopy({**common, **b, **exports, **rules}),
                                    expect=dict(matched=3, differences=1, unresolved=0)),
        "structural_revision_reconcile": dict(
            args=dict(analysis_export_id="csi-k04", receiving_table_id="received-01",
                      member_map_id="member-01", comparison_id="compare-01"),
            assets=deepcopy({**common, **rules, "received-01": received}),
            expect=dict(matched=3, differences=1, unresolved=0)),
    }
