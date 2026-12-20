"""Synthetic IFC4 STEP excerpts. No file path, CDE credentials or live project access."""
from base64 import b64encode
from hashlib import sha256


def _ifc(name, spaces):
    """Tiny ASCII STEP subset for the demo, with explicit space and storey relationships."""
    lines = [
        "ISO-10303-21;", "HEADER;", "FILE_DESCRIPTION(('Synthetic field exchange'),'2;1');",
        f"FILE_NAME('{name}','2026-07-10T08:00:00',('DEMO'),('DEMO'),'DEMO','DEMO','');",
        "FILE_SCHEMA(('IFC4'));", "ENDSEC;", "DATA;",
    ]
    for i, (machine, level, room) in enumerate(spaces, 1):
        n = 10*i
        lines.extend((
            f"#{n+1}=IFCBUILDINGSTOREY('{n+1:022}',$,'{level}',$,$,$,$,$,.ELEMENT.,$);",
            f"#{n+2}=IFCSPACE('{n+2:022}',$,'{room}',$,$,$,$,$,.ELEMENT.,.INTERNAL.,$);",
            f"#{n+3}=IFCBUILDINGELEMENTPROXY('{n+3:022}',$,'{machine}',$,$,$,$,$,.NOTDEFINED.);",
            f"#{n+4}=IFCRELAGGREGATES('{n+4:022}',$,$,$,#{n+1},(#{n+2}));",
            f"#{n+5}=IFCRELCONTAINEDINSPATIALSTRUCTURE('{n+5:022}',$,$,$,(#{n+3}),#{n+2});",
        ))
    return ("\n".join([*lines, "ENDSEC;", "END-ISO-10303-21;"]) + "\n").encode("ascii")


def _version(t, index, version, *, reviewed=True):
    code, name = f"P{index:02}", f"P{index:02}.ifc"
    key = code + "-" + version
    revised = version == "V03"
    spaces = [("EQ-01", "L1", "P201" if revised else "P101"), ("EQ-02", "L2", "P102")] if index == 1 else [
        (f"AG-{index:02}", "L3", f"P30{index}")]
    content = _ifc(name, spaces)
    identity = dict(package=code, milestone="M2", file_id=f"IFC-{index:02}", name=name, revision="R2", version=version,
                    sha256=sha256(content).hexdigest())
    file = dict(identity, id="F-" + key, authorized=True, content_base64=b64encode(content).decode("ascii"))
    receipt = dict(identity, id="RC-" + key, date="2026-07-20" if revised else "2026-07-10",
                   receiver="DOC-01", confirmed=True)
    t["files"].append(file)
    t["receipts"].append(receipt)
    if reviewed:
        t["reviews"].append(dict(identity, id="QC-" + key, receipt_id=receipt["id"],
                                  date="2026-07-21" if revised else "2026-07-11", reviewer=f"CHECK-{index:02}",
                                  outcome="pass", replaces="QC-P01-V02" if revised else None,
                                  authority="DC-P01-03" if revised else None))
    return dict(identity, receipt_id=receipt["id"], review_id="QC-" + key)


def _tables(changed, reviewed):
    t = dict(packages=[], team_plans=[], files=[], receipts=[], reviews=[], dependencies=[], sheet_links=[])
    old = {}
    for i in (1, 2, 3):
        code = f"P{i:02}"
        old[code] = _version(t, i, "V02")
        amended = i == 1 and changed
        current = _version(t, i, "V03", reviewed=reviewed) if amended else old[code]
        expected = {k: current[k] for k in ("package", "milestone", "file_id", "name", "revision", "version")}
        expected.update(owner=f"TEAM-{i:02}", reviewer=f"CHECK-{i:02}", approver="BIM-MANAGER")
        t["packages"].append(dict(expected, id=code, ref="MIDP-" + code, due="2026-07-25",
                                  previous_version="V02" if amended else None))
        if i != 3:
            t["team_plans"].append(dict(expected, id="TEAM-" + code, ref="TIDP-" + code, confirmed=True))
        if i == 1:
            t["sheet_links"].append(dict(expected, id="KT-P01", sheet="KT-01", sheet_revision="R04",
                                         ref="MAP-KT01-" + current["version"], sha256=current["sha256"],
                                         confirmed=True, receipt_id=current["receipt_id"]))
    # Downstream receipts are version-specific references, not extra master delivery plan packages.
    link1 = dict(package="P04", version="V01", file_id="EXPORT-04", review_id="QC-P04-01",
                 sha256=sha256(b"DEMO EXPORT 04 V01").hexdigest())
    link2 = dict(package="P05", version="V02", file_id="EXPORT-05", review_id="QC-P05-02",
                 sha256=sha256(b"DEMO EXPORT 05 V02").hexdigest())
    other = dict(package="P06", version="V01", file_id="EXPORT-06", review_id="QC-P06-01",
                 sha256=sha256(b"DEMO EXPORT 06 V01").hexdigest())
    for index, (src, dst) in enumerate(((old["P01"], link1), (link1, link2), (old["P02"], other)), 1):
        origin = {k: src[k] for k in ("package", "version", "file_id", "review_id", "sha256")}
        t["dependencies"].append(dict(id=f"DEP{index}", ref=f"FORWARD-{index}", milestone="M2",
                                      source=origin, target=dst, confirmed=True))
    return t


def changed_file(*, reviewed=True):
    """Return V03 with its own receiver receipt and optionally its replacement review."""
    return _tables(True, reviewed)


def cases():
    return {"R31": dict(
        key="P01",
        fault="P01.ifc vẫn ghi R2 nhưng bên nhận có V03 với dấu SHA-256 khác bản V02 đã kiểm.",
        request="Xin quản lý BIM và kiểm soát tài liệu cung cấp biên bản kiểm đúng V03 cùng biên nhận RC-P01-V03.",
        change="QC-P01-V03 dẫn biên nhận V03 và thay QC-P01-V02. Mở lại P04 và P05 theo chuỗi chuyển tiếp.",
        base=(_tables(False, True), {"summary.ready": 2, "summary.violations": 1, "summary.unassigned": 1,
                                     "summary.reopened": 0, "data.assets.0.room": "P101"}),
        invalid=(changed_file(reviewed=False), {"summary.ready": 1, "summary.violations": 2,
                                                "rows.0.outcome": "unknown", "rows.1.outcome": "pass"}),
        revised=(changed_file(), {"summary.ready": 2, "summary.violations": 1, "summary.reopened": 2,
                                  "data.reopen.0": "P04", "data.reopen.1": "P05", "data.assets.0.room": "P201"}))}
