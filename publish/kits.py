"""Collect verified inputs for the offline kits. No output or publishing side effects."""
from base64 import b64decode
import json
import re

BBS_SOURCES = {
    "BAN-GIAO-QS.md": "docs/bbs-handover.md",
    "KHO-THEP.md": "docs/bbs-stock.md",
    "HUONG-DAN.md": "docs/revit-bbs.md",
    "LICENSE": "LICENSE",
    "bbs-handover.csv": "templates/bbs-handover.csv",
    "bbs-observations.json": "examples/lots/bbs-observations.json",
    "bbs-review.csv": "examples/lots/samples/bbs-review.csv",
}
NAVIS_SOURCES = {"HUONG-DAN.md": "docs/navis-trial.md", "LICENSE": "LICENSE"}
NAVIS_CASES = ("match", "drift", "held")


def _read(root, name):
    path = root / name
    if path.resolve() != path or path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing release input or redirected path: {name}")
    return path.read_bytes()


def _bbs_files(root):
    from examples.lots.bbs_trial import public_bbs
    from examples.lots.bbs_stock import public_stock, workbooks

    files = {name: _read(root, path) for name, path in BBS_SOURCES.items()}
    guides = {
        "BAN-GIAO-QS.md": {"bbs-stock.md": "KHO-THEP.md", "../templates/bbs-handover.csv": "bbs-handover.csv",
                          "../examples/lots/samples/bbs-review.csv": "bbs-review.csv"},
        "HUONG-DAN.md": {"bbs-stock.md": "KHO-THEP.md", "bbs-handover.md": "BAN-GIAO-QS.md",
                         "../examples/lots/samples/bbs-review.csv": "bbs-review.csv"},
    }
    for name, links in guides.items():
        text = files[name].decode("utf-8-sig")
        text = re.sub(r"\[([^\]]+)\]\((\.\./[^)]+|bbs-(?:handover|stock)\.md)\)",
                      lambda match: (f"[{match[1]}]({links[match[2]]})"
                                     if match[2] in links else match[1]), text)
        files[name] = text.encode("utf-8")
    for revision, entry in public_bbs()["revisions"].items():
        prefix = f"bbs-{revision}"
        for field in ("input", "output"):
            data = json.dumps(entry["case"][field], indent=2, ensure_ascii=False, allow_nan=False)
            files[f"{prefix}-{field}.json"] = (data + "\n").encode("utf-8")
        files[f"{prefix}.csv"] = entry["csv"].encode("utf-8")
        files[f"{prefix}.xlsx"] = b64decode(entry["data"], validate=True)
    scenarios = public_stock()
    for rev, encoded in workbooks(scenarios).items():
        files[f"bbs-stock-{rev}.xlsx"] = b64decode(encoded, validate=True)
        for mode, item in scenarios[rev].items():
            base = f"bbs-stock-{rev}-{mode}"
            for field in ("input", "output"):
                files[f"{base}-{field}.json"] = json.dumps(
                    item["case"][field], ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
            files[f"{base}.csv"] = item["csv"].encode("utf-8")
    return files


def _navis_files(root):
    from examples.field.navis_trial import public_navis

    files = {name: _read(root, path) for name, path in NAVIS_SOURCES.items()}
    trial = public_navis()
    for key in NAVIS_CASES:
        for field in ("input", "output"):
            files[f"navis-{key}-{field}.json"] = json.dumps(
                trial["cases"][key][field], ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
    files["navis-match.bcfzip"] = b64decode(trial["data"], validate=True)
    files["navis-receipt.json"] = json.dumps(
        trial["receipt"], ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
    return files


def _json_bytes(data):
    return json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")


def _link_files(root):
    from examples.link.trial import public_link

    demo = public_link()
    files = {"HUONG-DAN.md": _read(root, "docs/link-4d5d.md"), "LICENSE": _read(root, "LICENSE"),
             "link-control.json": _json_bytes(demo["control"])}
    for name in demo["cases"]["base"]["input"]:
        files[f"{name}.json"] = _read(root, f"examples/link/{name}.json")
    for name, raw in demo["files"].items():
        files[name] = b64decode(raw, validate=True)
    for key, case in demo["cases"].items():
        for field in ("input", "output"):
            files[f"link-{key}-{field}.json"] = _json_bytes(case[field])
    return files


def _kit_guides(files):
    """Resolve local links inside a standalone flat kit. Identify other paths in the source ZIP."""
    guides = {"setup.md": "CAI-DAT.md", "dependencies.md": "THU-VIEN.md", "acceptance.md": "HUONG-DAN.md"}

    def fix(match):
        label, target = match.groups()
        if target.startswith(("https://", "http://", "#")):
            return match[0]
        path, _, anchor = target.partition("#")
        source = path[3:] if path.startswith("../") else "docs/" + path
        local = guides.get(path)
        if source.startswith(("examples/acceptance/", "examples/handover/")) or source == "LICENSE":
            local = source.split("/")[-1]
        if local in files and not anchor and (path != "acceptance.md" or "CAI-DAT.md" in files):
            return f"[{label}]({local})"
        return f"{label} (xem `{source}{'#' + anchor if anchor else ''}` trong ZIP nguồn)"

    for name, data in files.items():
        if name.endswith(".md"):
            text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", fix, data.decode("utf-8"))
            files[name] = text.encode("utf-8")
    return files


def _cde_files(root):
    from examples.cde.trial import public_cde

    files = {"HUONG-DAN.md": _read(root, "docs/cde-snapshot.md"), "LICENSE": _read(root, "LICENSE")}
    for key, case in public_cde()["cases"].items():
        for field in ("input", "output"):
            files[f"cde-{key}-{field}.json"] = _json_bytes(case[field])
    return _kit_guides(files)


def _handover_files(root):
    from examples.handover.trial import public_handover

    demo = public_handover()
    files = {"HUONG-DAN.md": _read(root, "docs/handover.md"), "LICENSE": _read(root, "LICENSE")}
    for name in ("model.json", "requirements.json", "request.json"):
        files[name] = _read(root, "examples/handover/" + name)
    for name, data in demo["files"].items():
        files[name] = b64decode(data, validate=True)
    for key, case in demo["cases"].items():
        for part in ("input", "output"):
            files[f"handover-{key}-{part}.json"] = _json_bytes(case[part])
    return _kit_guides(files)


def _acceptance_files(root):
    from examples.acceptance.bcf_trial import public_bcf
    from examples.acceptance.ifc import public_ifc
    from examples.acceptance.roles import public_roles
    from examples.acceptance.shifts import public_shifts

    roles = public_roles()
    bcf = public_bcf()
    files = {"HUONG-DAN.md": _read(root, "docs/acceptance.md"), "LICENSE": _read(root, "LICENSE"),
             "CAI-DAT.md": _read(root, "docs/setup.md"), "THU-VIEN.md": _read(root, "docs/dependencies.md"),
             "ifc-results.json": _json_bytes(public_ifc()), "viewpoints.bcf": b64decode(bcf["data"], validate=True),
             "shift-results.json": _json_bytes(public_shifts(roles)),
             "bcf3-receipt.json": _json_bytes(bcf["receipt"])}
    for name in ("dependencies.json", "wheels-win-py313.json"):
        files[name] = _read(root, "examples/acceptance/" + name)
    for name in ("geometry.ifc", "legacy.ifc", "infra.ifc", "walls.ifc", "walls.ids"):
        files[name] = _read(root, "examples/openbim/" + name)
    for role, row in roles.items():
        files[role + "-review.json"] = _json_bytes(row)
        for key in ("pass", "hold"):
            files[f"{role}-{key}.csv"] = row[key]["csv"].encode("utf-8")
    return _kit_guides(files)


KITS = {"bbs": _bbs_files, "navis": _navis_files, "link": _link_files, "cde": _cde_files,
        "handover": _handover_files, "acceptance": _acceptance_files}
