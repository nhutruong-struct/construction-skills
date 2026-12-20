"""Offline catalog compiler. Reads declarative packages, never imports skill code."""
from hashlib import sha256
import json
from pathlib import Path
import re

import yaml
from jsonschema import Draft202012Validator as Schema, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
EFFECTS = ("read", "preview", "plan", "control", "commit")
FORMATS = FormatChecker()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_pairs(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, f"Duplicate key: {key}")
        obj[key] = value
    return obj


def load(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique_pairs)


class Frontmatter(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        return unique_pairs(self.construct_pairs(node, deep=deep))


def validate_case(case, tools):
    require(set(case) == {"tool", "input", "output"}, "Invalid case")
    tool = tools[case["tool"]]
    for key in ("input", "output"):
        Schema(tool[key + "Schema"], format_checker=FORMATS).validate(case[key])


def read_tools():
    tools = {}
    from servers import reviews, practice
    from servers.operations import definitions
    for item in [*load(ROOT / "schemas/tools.json"), *definitions()]:
        name = item["name"]
        if name == "cde_check_delivery":
            item = reviews.with_delivery_review(item)
        item = practice.with_profiles(item)
        require(name not in tools and re.fullmatch("[a-z][a-z0-9_]{0,63}", name), name)
        require(item["effect"] in EFFECTS and item["strict"] is True, name)
        for key in ("inputSchema", "outputSchema"):
            value = item[key]
            require(value["type"] == "object" and '"$ref"' not in json.dumps(value), name)
            Schema.check_schema(value)
        tools[name] = item
    return tools


def wire_tool(tool):
    """Project a design contract into the MCP Tool fields. No implementation implied."""
    return {k: tool[k] for k in ("name", "description", "inputSchema", "outputSchema")}


def package(folder, tools):
    def check_path(path):
        require(not path.is_symlink() and not path.is_junction(), f"Link: {path}")
        require(re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*", path.name), path)

    check_path(folder)
    name = folder.name
    require(re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", name) and len(name) <= 64, name)
    resources, seen = [], set()
    total = 0
    for path in sorted(folder.rglob("*")):
        check_path(path)
        key = path.relative_to(folder).as_posix()
        require(key.casefold() not in seen, key)
        seen.add(key.casefold())
        if path.is_dir():
            continue
        require(path.is_file() and path.suffix in {".md", ".json", ".csv"}, key)
        total += path.stat().st_size
        require(total <= 16 * 1024**2 and len(resources) < 512, name)
        data = path.read_bytes()
        data.decode("utf-8")
        resources.append({"uri": f"skill://{name}/{key}", "size": len(data),
                          "digest": "sha256:" + sha256(data).hexdigest()})

    text = (folder / "SKILL.md").read_text(encoding="utf-8")
    header, sep, body = text[4:].partition("\n---\n")
    require(text.startswith("---\n") and sep and body.strip() and len(header) <= 4096, name)
    require(not any(isinstance(t, (yaml.tokens.AliasToken, yaml.tokens.AnchorToken,
                                  yaml.tokens.TagToken)) for t in yaml.scan(header)), name)
    meta = yaml.load(header, Loader=Frontmatter)
    require(meta["name"] == name and meta["license"] == "MIT", name)
    desc = meta["description"]
    require(isinstance(desc, str) and 0 < len(desc.strip()) and len(desc) <= 1024, name)
    require(set(meta) == {"name", "description", "license", "metadata"}, name)
    require(all(isinstance(v, str) for pair in meta["metadata"].items() for v in pair), name)
    require(re.fullmatch(r"(0|[1-9]\d*)(\.(0|[1-9]\d*)){2}", meta["metadata"]["version"]), name)

    manifest = load(folder / "skill.json")
    Schema(load(ROOT / "schemas/skill.schema.json")).validate(manifest)
    if meta["metadata"].get("role-group") not in (None, "onboarding"):
        # Validate the actual package, even if its lesson file is missing
        # or the runtime already cached an earlier edition of this role.
        from servers.coach import read_profile
        read_profile(folder)
    require(manifest["domain"] == meta["metadata"]["domain"], name)
    selected = {n: tools[n] for n in manifest["tools"]}
    effects = [EFFECTS.index(t["effect"]) for t in selected.values()]
    require(EFFECTS[max(effects)] == manifest["effect"], f"Effect mismatch: {name}")
    prompt = manifest["prompt"]
    require(set(re.findall(r"\{(\w+)\}", prompt["message"])) == set(prompt["arguments"]), name)
    validate_case(load(folder / "examples/case.json"), selected)
    entry = {"uri": f"skill://{name}/SKILL.md", "frontmatter": meta, "resources": resources}
    return entry, prompt["name"]


def build():
    tools = read_tools()
    entries, names = [], set()
    for folder in sorted((ROOT / "skills").iterdir()):
        entry, prompt = package(folder, tools)
        require(prompt not in names, f"Duplicate prompt: {prompt}")
        names.add(prompt)
        entries.append(entry)
    require(entries, "Empty catalog")
    return {"resultType": "complete", "skills": entries, "ttlMs": 60000, "cacheScope": "private"}


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
