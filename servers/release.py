"""Build and verify the offline Construction Skills release."""
import argparse
import ast
from hashlib import sha256
from pathlib import Path
import re
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZIP_STORED, ZipFile, ZipInfo

from publish.kits import BBS_SOURCES, NAVIS_SOURCES, KITS, _read
from servers.hub import INFO


ROOT = Path(__file__).resolve().parents[1]
PROJECT = "construction-skills"
ALLOWLIST = "servers/release-files.txt"
SUMS = "SHA256SUMS.txt"
INDEX = "index.html"
PRIVATE_PARTS = {".agents", ".aws", ".codex", ".git", ".venv", "__pycache__",
                 "bin", "build", "data", "dist", "node_modules", "obj"}
PRIVATE_SUFFIXES = {".dll", ".dwg", ".exe", ".nwc", ".nwd", ".nwf",
                    ".pyc", ".rfa", ".rvt", ".sqlite3"}
PATH_PART = re.compile(r"[A-Za-z0-9_.-]+")
DEVICE_NAME = re.compile(r"(aux|con|nul|prn|com[1-9]|lpt[1-9])(?:\..*)?")


def _names():
    version = INFO["version"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError(f"Invalid Hub release version: {version!r}")
    return (f"{PROJECT}-v{version}.zip",
            *(f"construction-{name}-v{version}.zip" for name in KITS))


def _check_local_imports(root, files):
    """Catch omitted in-repo dependencies without executing code or adding files."""
    for name, content in files.items():
        if not name.endswith(".py"):
            continue
        for node in ast.walk(ast.parse(content, filename=name)):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
                modules = [node.module, *(node.module + "." + alias.name for alias in node.names)]
            else:
                continue
            for module in modules:
                if module.partition(".")[0] not in ("servers", "tests", "examples", "publish"):
                    continue
                key = module.replace(".", "/")
                for path in (key + ".py", key + "/__init__.py"):
                    if f"{PROJECT}/{path}" not in files and (root / path).is_file():
                        raise ValueError(f"Missing local dependency: {path} imported by {name}")


def _source_files(root):
    lines = _read(root, ALLOWLIST).decode("utf-8").splitlines()
    names = [line for line in lines if line and not line.startswith("#")]
    seen = set()
    for name in names:
        parts = name.casefold().split("/")
        if (any(not PATH_PART.fullmatch(part) or part in {".", ".."}
                or part.endswith(".") or part.startswith(".env")
                or part in PRIVATE_PARTS or DEVICE_NAME.fullmatch(part) for part in parts)
                or Path(name).suffix.casefold() in PRIVATE_SUFFIXES or "/".join(parts) in seen):
            raise ValueError(f"Invalid or duplicate source allowlist entry: {name}")
        seen.add("/".join(parts))
    required = {ALLOWLIST, INDEX, "servers/release.py", "servers/hub.py", *BBS_SOURCES.values(),
                *NAVIS_SOURCES.values(), "examples/field/navis_trial.py", "examples/link/trial.py",
                "docs/link-4d5d.md", "docs/cde-snapshot.md", "examples/cde/trial.py",
                "docs/acceptance.md", "docs/dependencies.md", "docs/setup.md", "docs/handover.md",
                "examples/handover/source.py", "examples/handover/trial.py", "examples/handover/workbook.py",
                "examples/acceptance/shifts.py", "examples/acceptance/roles.py", "tests/install_smoke.py",
                "examples/workbench/proof.py", "examples/workbench/professional-results.json",
                "docs/professional-acceptance.md", "tests/test_professional_acceptance.py"}
    if missing := required.difference(names):
        raise ValueError(f"Missing required allowlist entries: {', '.join(sorted(missing))}")
    files = {f"{PROJECT}/{name}": _read(root, name) for name in sorted(names)}
    _check_local_imports(root, files)
    return files


def _write_zip(path, files):
    # Stored members are byte-identical across compression library versions.
    with ZipFile(path, "x", compression=ZIP_STORED) as archive:
        for name, data in sorted(files.items()):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(info, data)


def _extract(path, expected, output):
    with ZipFile(path) as archive:
        if archive.namelist() != sorted(expected):
            raise ValueError(f"Unexpected ZIP members: {path.name}")
        for entry in archive.infolist():
            approved = expected[entry.filename]
            if entry.file_size != len(approved):
                raise ValueError(f"ZIP member differs from release input: {entry.filename}")
            data = archive.read(entry)
            if data != approved:
                raise ValueError(f"ZIP member differs from release input: {entry.filename}")
            destination = output / entry.filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)


def _sums(folder):
    names = sorted((*_names(), INDEX))
    return "".join(f"{sha256(_read(folder, name)).hexdigest()}  {name}\n"
                   for name in names).encode("ascii")


def _verify_extracted(extracted, index):
    from servers.guide import render

    page = _read(ROOT, INDEX)
    if page != render().encode("utf-8") or _read(index.parent, index.name) != page:
        raise ValueError("The released index.html differs from the offline guide render")
    for label, factory in KITS.items():
        folder, expected = extracted / label, factory(ROOT)
        if {path.name for path in folder.iterdir()} != expected.keys():
            raise ValueError(f"Unexpected files in the extracted {label} package")
        for name, data in expected.items():
            if _read(folder, name) != data:
                raise ValueError(f"{label} replay differs from the released file: {name}")


def verify(folder):
    folder = Path(folder).resolve()
    actual_sums, expected_sums = _read(folder, SUMS), _sums(folder)
    for line, expected in zip(actual_sums.splitlines(), expected_sums.splitlines()):
        if line != expected:
            raise ValueError(f"SHA-256 mismatch: {expected.decode('ascii').split('  ', 1)[1]}")
    if actual_sums != expected_sums:
        raise ValueError(f"Incomplete or invalid {SUMS}")

    source_zip, *kits = _names()
    with TemporaryDirectory(prefix="construction-skills-verify-") as workspace:
        root = Path(workspace).resolve()
        _extract(folder / source_zip, _source_files(ROOT), root)
        for archive, (label, factory) in zip(kits, KITS.items(), strict=True):
            _extract(folder / archive, factory(ROOT), root / label)
        # The extracted code has already been matched byte-for-byte to this checkout.
        code = ("from pathlib import Path; import sys; sys.path.insert(0, str(Path.cwd())); "
                "from servers.release import _verify_extracted; "
                "_verify_extracted(Path(sys.argv[1]), Path(sys.argv[2]))")
        subprocess.run([sys.executable, "-I", "-B", "-c", code,
                        str(root), str(folder / INDEX)],
                       cwd=root / PROJECT, check=True)


def build(folder):
    folder = Path(folder).absolute()
    if folder.exists() or folder.is_symlink():
        raise FileExistsError(f"Release output already exists: {folder}")
    source_zip, *kits = _names()
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".release-", dir=folder.parent) as workspace:
        staged = Path(workspace).resolve() / folder.name
        staged.mkdir()
        source = _source_files(ROOT)
        _write_zip(staged / source_zip, source)
        for archive, factory in zip(kits, KITS.values(), strict=True):
            _write_zip(staged / archive, factory(ROOT))
        (staged / INDEX).write_bytes(source[f"{PROJECT}/{INDEX}"])
        (staged / SUMS).write_bytes(_sums(staged))
        verify(staged)
        if folder.exists() or folder.is_symlink():
            raise FileExistsError(f"Release output already exists: {folder}")
        staged.rename(folder)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    default = ROOT / "dist" / f"v{INFO['version']}"
    commands.add_parser("build").add_argument("--output", type=Path, default=default)
    commands.add_parser("verify").add_argument("folder", type=Path, nargs="?", default=default)
    args = parser.parse_args()
    try:
        if args.command == "build":
            build(args.output)
            print(f"Built and verified: {args.output}")
        else:
            verify(args.folder)
            print(f"Verified: {args.folder}")
    except (OSError, ValueError, BadZipFile, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Release error: {error}\n")


if __name__ == "__main__":
    main()
