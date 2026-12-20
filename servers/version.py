"""The release version is shared by the Hub, portable skills, guide and trial receipts."""
from pathlib import Path
import re
import subprocess
import sys

VERSION = "0.36.0"
ROOT = Path(__file__).resolve().parents[1]


def sync(root=ROOT):
    """Update only current metadata. Historical verification records keep their original version."""
    # Match the active headings only. In particular, keep old ZIP names, migration
    # notes and versioned milestones in the same documents unchanged.
    prefixes = {
        "README.md": ("# Construction Skills · v", "[Báo cáo đối chứng v"),
        "HANDOFF.md": ("**v", "## Kiểm lại v"),
        "ROADMAP.md": ("<!-- VERSIONS -->\n**v",),
        "docs/MASTER-BLUEPRINT.md": ("> **Đối chiếu triển khai v",),
        "docs/acceptance-35.md": ("# Kiểm ngoại tuyến v",),
        "docs/acceptance.md": ("[Kết quả v",),
        "docs/assignment-routing.md": ("## Kết quả v",),
        "docs/professional-acceptance.md": ("[Kết quả v",),
        "docs/vi-roles.md": ("[Kết quả v",),
        "docs/workbench.md": ("[Kết quả v", "Bản v"),
    }
    files = [(root / name, "^" + re.escape(prefix) + r"(\d+\.\d+\.\d+)")
             for name, headings in prefixes.items() for prefix in headings]
    files.extend((path, r'^  version: "(\d+\.\d+\.\d+)"$') for path in sorted((root / "skills").glob("*/SKILL.md")))
    updates = {}
    for path, pattern in files:
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Unsafe metadata path {path}")
        content = updates[path] if path in updates else path.read_text(encoding="utf-8")
        fields = list(re.finditer(pattern, content, re.MULTILINE))
        if len(fields) != 1:
            raise ValueError(f"Expected one version field in {path}")
        start, end = fields[0].span(1)
        if content[start:end] != VERSION:
            updates[path] = content[:start] + VERSION + content[end:]
    for path, content in updates.items():
        path.write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    sync()
    for module, *args in (("examples.workbench.assurance", "--refresh"), ("servers.guide",)):
        subprocess.run([sys.executable, "-B", "-m", module, *args], cwd=ROOT, check=True)
