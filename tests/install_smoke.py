"""Exercise documented installs in a fresh, disposable Python 3.13 environment, offline."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import venv

from servers import dependency_audit
from servers.review_assets import parse
from servers.storage import check

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "examples/acceptance"


def lock():
    manifest = parse((INVENTORY / "wheels-win-py313.json").read_bytes())
    report = parse((INVENTORY / "dependencies.json").read_bytes())
    check(manifest["schema"] == "cs-wheelhouse-1" and manifest["platform"] == "win-amd64"
          and manifest["python"] == "3.13", "INVALID_WHEEL_LOCK")
    items = manifest["packages"]
    check(items.keys() == report["packages"].keys() and not report["issues"], "WHEEL_SCOPE")
    pins = dependency_audit._pins(ROOT, False)
    for key, entry in items.items():
        check(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.whl", entry["filename"])
              and ".." not in entry["filename"] and re.fullmatch(r"[a-f0-9]{64}", entry["sha256"])
              and entry["version"] == report["packages"][key]["version"], "WHEEL_ENTRY")
    check(len(set(r["filename"].casefold() for r in items.values())) == len(items)
          and all(k in items and items[k]["version"] == v["version"] for k, v in pins.items()),
          "WHEEL_VERSION")
    return items


def stage(wheelhouse, dest, items):
    """Stage only the approved bytes, then install with the package index turned off."""
    check(wheelhouse.is_dir() and not wheelhouse.is_symlink() and not wheelhouse.is_junction(),
          "EXPECTED_LOCAL_WHEELHOUSE")
    for item in items.values():
        path = wheelhouse / item["filename"]
        check(path.is_file() and not path.is_symlink() and path.stat().st_size <= 128 * 1024**2,
              "MISSING_WHEEL " + item["filename"])
        data = path.read_bytes()
        check(sha256(data).hexdigest() == item["sha256"], "WHEEL_MISMATCH " + item["filename"])
        with (dest / item["filename"]).open("xb") as stream:
            stream.write(data)


def exercise(folder):
    check(sys.platform == "win32" and sys.version_info[:2] == (3, 13)
          and sys.maxsize > 2**32 and not str(folder.absolute()).startswith("\\\\"),
          "EXPECTED_LOCAL_WIN64_PY313")
    items = lock()
    result = {}
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PIP_", "PYTHON", "VIRTUAL_ENV"))}
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1", PYTHONUTF8="1", PIP_CONFIG_FILE=os.devnull)
    with TemporaryDirectory(prefix="cs-setup-") as workspace:
        root = Path(workspace).resolve()
        staged = root / "wheels"
        staged.mkdir()
        stage(folder, staged, items)
        venv.EnvBuilder(with_pip=True).create(root / "env")
        py = root / "env/Scripts/python.exe"

        def run(*args):
            return subprocess.run([str(py), "-B", *args], check=True, stdout=subprocess.PIPE,
                                  cwd=ROOT, env=env, timeout=300).stdout

        for tier in ("dev", "phase1"):
            run("-m", "pip", "--disable-pip-version-check", "--no-cache-dir", "install",
                "--no-input", "--no-index", "--no-compile", "--only-binary=:all:",
                "--find-links", str(staged), "-r", "requirements-" + tier + ".txt")
            run("-m", "pip", "--disable-pip-version-check", "check")
            inventory = json.loads(run("-m", "servers.dependency_audit", *(["--dev-only"] if tier == "dev" else [])))
            expected = dependency_audit._pins(ROOT, True) if tier == "dev" else items
            check(inventory["packages"].keys() == expected.keys() and not inventory["issues"]
                  and all(p["version"] == items[k]["version"] for k, p in inventory["packages"].items()),
                  "INSTALL_INVENTORY")
            run("-m", "unittest", "tests.test_roles", "tests.test_page", "tests.test_contracts",
                "tests.test_hub.HubStdio.test_cde_over_stdio", "tests.test_hub.HubStdio.test_handover_over_stdio")
            run("-m", "examples.acceptance.roles")
            run("-m", "examples.acceptance.shifts")
            run("-m", "examples.handover.trial", "--roundtrip")
            run("-m", "examples.cde.trial", "--loopback")
            if tier == "phase1":
                run("-m", "examples.handover.source")
                run("-m", "examples.acceptance.ifc")
                run("-m", "examples.acceptance.bcf_trial", "--check-client")
                run("-m", "examples.field.navis_trial", "--check-client")
            result[tier] = dict(packages=len(expected), passed=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheelhouse", type=Path, help="Local directory of the exact 39 trusted test wheels")
    print(json.dumps(exercise(parser.parse_args().wheelhouse)))
