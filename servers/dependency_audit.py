"""Offline inventory of the Python distributions used by the test environment."""
import argparse
from email.parser import BytesParser
from hashlib import sha256
import json
from pathlib import Path
import platform
import re
import sys
import sysconfig


ROOT = Path(__file__).resolve().parents[1]
DEV = "requirements-dev.txt"
PHASE = "requirements-phase1.txt"


def _name(value):
    return re.sub(r"[-_.]+", "-", value).lower()


def _pins(root, dev_only):
    pins = {}
    for filename in ([DEV] if dev_only else [DEV, PHASE]):
        included = False
        lines = (root / filename).read_text(encoding="utf-8-sig").splitlines()
        for i, line in enumerate(lines, 1):
            line = line.partition("#")[0].strip()
            if not line:
                continue
            if filename == PHASE and line == f"-r {DEV}" and not included:
                included = True
                continue
            match = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9_.-]*)==([0-9][A-Za-z0-9_.+!-]*)", line)
            if not match or _name(match[1]) in pins:
                raise ValueError(f"{filename}, dòng {i} cần một tên duy nhất và phiên bản cố định.")
            pins[_name(match[1])] = {"source": filename, "version": match[2]}
        if filename == PHASE and not included:
            raise ValueError(f"{PHASE} thiếu -r {DEV}.")
    if not pins:
        raise ValueError("Không có phiên bản đã khóa.")
    return pins


def _digest(path):
    return sha256(path.read_bytes()).hexdigest()


def _license(folder, headers):
    # Preserve evidence, without exporting the free-form License body or author data.
    expression = headers.get("License-Expression")
    legacy = headers.get("License", "")
    label = legacy if re.fullmatch(r"[A-Za-z0-9_.+-]{1,80}", legacy) else None
    classifiers = sorted(c for c in headers.get_all("Classifier", []) if c.startswith("License ::"))
    declared = sorted(headers.get_all("License-File", []))
    if (expression and not re.fullmatch(r"[A-Za-z0-9 .()+_-]+", expression)
            or any(not re.fullmatch(r"[A-Za-z0-9 .:()+,_-]+", c) for c in classifiers)
            or any(not re.fullmatch(r"(?:[A-Za-z0-9_-][A-Za-z0-9_+.-]*/)*[A-Za-z0-9_+.-]+", p)
                   for p in declared)):
        raise ValueError("Cần rà thủ công các trường giấy phép không chuẩn.")
    files = {}
    for file in folder.rglob("*"):
        relative = file.relative_to(folder).as_posix()
        if not (relative.startswith("licenses/") or relative in declared
                or re.search("LICEN[CS]E|COPYING|NOTICE", file.name, re.I)):
            continue
        if file.is_file() and file.resolve().is_relative_to(folder.resolve()):
            files[relative] = _digest(file)
    missing = [p for p in declared if p not in files and "licenses/" + p not in files]
    return {"expression": expression, "legacy_label": label,
            "legacy_text_omitted": bool(legacy and not label), "classifiers": classifiers,
            "declared": declared, "files_sha256": files, "missing_declared": missing}


def inventory(root=ROOT, *, dev_only=False, sites=None):
    """Walk active Requires-Dist edges, never importing a worker or fetching a package."""
    try:
        from packaging.requirements import Requirement
    except ImportError:
        try:
            from pip._vendor.packaging.requirements import Requirement
        except ImportError:
            raise ValueError("Cần packaging hoặc phiên bản pip có sẵn packaging.") from None

    pins = _pins(root, dev_only)
    if sites is None:
        sites = {Path(sysconfig.get_path(key)).resolve() for key in ("purelib", "platlib")}
    installed = {}
    for site in sites:
        for folder in site.glob("*.dist-info"):
            name = _name(folder.name.removesuffix(".dist-info").rsplit("-", 1)[0])
            installed.setdefault(name, []).append(folder)

    packages, issues, edges = {}, [], []
    queue = set(pins)
    visited = set()
    while queue:
        name = queue.pop()
        visited.add(name)
        candidates = installed.get(name, [])
        if len(candidates) != 1:
            issues.append(f"{name}: " + ("ambiguous" if candidates else "missing"))
            continue
        folder = candidates[0]
        metadata = folder / "METADATA"
        record = folder / "RECORD"
        if not metadata.is_file():
            issues.append(f"{name}: missing METADATA")
            continue
        data = metadata.read_bytes()
        headers = BytesParser().parsebytes(data, headersonly=True)
        version = headers.get("Version", "")
        if _name(headers.get("Name", "")) != name or not re.fullmatch(r"[0-9][A-Za-z0-9_.+!-]*", version):
            issues.append(f"{name}: invalid METADATA")
            continue
        if name in pins and version != pins[name]["version"]:
            issues.append(f"{name}: pin mismatch")
        if not record.is_file():
            issues.append(f"{name}: missing RECORD")
        requires = {}
        for raw in headers.get_all("Requires-Dist", []):
            try:
                req = Requirement(raw)
                if req.marker and not req.marker.evaluate({"extra": ""}):
                    continue
                if req.url or req.extras:
                    raise ValueError
            except ValueError:
                issues.append(f"{name}: unsupported Requires-Dist")
                continue
            child = _name(req.name)
            if child not in visited:
                queue.add(child)
            requires[child] = requires[child] & req.specifier if child in requires else req.specifier
            edges.append((name, child, req.specifier))
        packages[name] = {
            "version": version, "pin": pins.get(name),
            "requires": {key: str(value) for key, value in requires.items()},
            "metadata_sha256": sha256(data).hexdigest(),
            "record_sha256": _digest(record) if record.is_file() else None,
            "license": _license(folder, headers),
        }
    for parent, child, spec in edges:
        if child in packages and not spec.contains(packages[child]["version"], prereleases=True):
            issues.append(f"{parent} -> {child}: version mismatch")
    no_files = sorted(k for k, v in packages.items() if not v["license"]["files_sha256"])
    missing = sorted(k for k, v in packages.items() if v["license"]["missing_declared"])
    return {
        "schema": "construction-skills.python-inventory.v1",
        "scope": DEV if dev_only else PHASE,
        "environment": {"python": platform.python_version(), "platform": sysconfig.get_platform()},
        "summary": {"pinned": len(pins), "installed": len(packages),
                    "transitive_only": len(packages.keys() - pins.keys()),
                    "without_license_files": no_files, "missing_declared": missing},
        "issues": sorted(issues), "packages": packages,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=(
        "Kiểm kê Python cục bộ theo requirements-phase1 và dev. Mặc định in JSON, không ghi tệp."))
    parser.add_argument("--dev-only", action="store_true", help="Chỉ rà requirements-dev.txt.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path, metavar="FILE", help="Tạo tệp JSON mới, không ghi đè.")
    mode.add_argument("--compare", type=Path, metavar="FILE", help="So toàn bộ với biên bản JSON đã có.")
    args = parser.parse_args(argv)
    try:
        report = inventory(dev_only=args.dev_only)
        data = json.dumps(report, indent=2, sort_keys=True) + "\n"
        if args.compare:
            previous = json.loads(args.compare.read_text(encoding="utf-8"))
            if previous != report:
                print("Biên bản khác môi trường hiện tại.", file=sys.stderr)
                if isinstance(previous, dict) and isinstance(previous.get("packages"), dict):
                    before = previous["packages"]
                    current = report["packages"]
                    changed = sorted(k for k in current if current[k] != before.get(k))
                    print(json.dumps({"new_or_changed": changed,
                                      "removed_count": len(before.keys() - current.keys())}))
                return 1
        elif args.output:
            with args.output.open("xb") as stream:
                stream.write(data.encode("utf-8"))
        else:
            print(data, end="")
    except FileExistsError:
        parser.error("Tệp đích đã tồn tại.")
    except OSError:
        parser.error("Không đọc hoặc tạo được tệp kiểm kê.")
    except ValueError as exc:
        parser.error(str(exc))
    return int(bool(report["issues"]))


if __name__ == "__main__":
    sys.exit(main())
