"""Regenerate only the six public fixtures. Does not take external paths or project IDs."""
from hashlib import sha256
import json
from pathlib import Path

from servers.catalog import ROOT, load, read_tools, validate_case
from servers.trades import TRADES, worker

HERE = Path(__file__).resolve().parent
SAMPLES = HERE / "samples"


def case_for(item):
    case = load(ROOT / "skills" / item.slug / "examples/case.json")
    if case.get("tool") != item.name or case["output"] != worker(item.name).run(case["input"]):
        raise ValueError("STALE_EXAMPLE " + item.name)
    return case


def case_hash(case):
    return sha256(json.dumps(case, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def filename(item):
    return f"{item.code}-{item.slug}.{item.extension}"


def build_sample(item, case):
    if item.extension == "dxf":
        from examples.trades.export_dxf import build
    elif item.extension == "bcfzip":
        from examples.trades.export_bcf import build
    else:
        from examples.trades.export_xlsx import build
    return build(case)


def samples():
    """The offline guide can embed pre-built public fixtures without the optional SDKs."""
    manifest = load(SAMPLES / "manifest.json")
    for item in TRADES:
        case = case_for(item)
        path = SAMPLES / filename(item)
        if path.is_symlink() or path.stat().st_size > 1_000_000:
            raise ValueError("UNSAFE_SAMPLE " + item.name)
        raw = path.read_bytes()
        digest = sha256(raw).hexdigest()
        if manifest[path.name] != {"case": case_hash(case), "sha256": digest}:
            raise ValueError("STALE_SAMPLE " + item.name)
        yield item, case, path.name, raw


def main():
    tools = read_tools()
    generated = {}
    manifest = {}
    for item in TRADES:
        case = case_for(item)
        validate_case(case, tools)
        name = filename(item)
        raw = build_sample(item, case)
        generated[name] = raw
        manifest[name] = {"case": case_hash(case), "sha256": sha256(raw).hexdigest()}
        print(name, len(raw))
    SAMPLES.mkdir(exist_ok=True)
    for name, raw in generated.items():
        (SAMPLES / name).write_bytes(raw)
    (SAMPLES / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
