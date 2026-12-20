"""Validate declarative phrase sets before the Hub accepts a request."""
import re

from servers.catalog import ROOT, Schema, load, require
from servers.routing import normalize


def groups(rules):
    yield from rules["phrases"].values()
    yield from rules["host_terms"].values()
    for _, terms, _ in rules["reviews"].values():
        yield terms
    for row in rules["files"]:
        yield row["phrases"]


def validated(rules):
    Schema(load(ROOT / "schemas/route-rules.schema.json")).validate(rules)
    for terms in groups(rules):
        for i, word in enumerate(terms):
            terms[i] = normalize(word)
        require(all(terms) and len(terms) == len(set(terms)), "EMPTY_OR_DUPLICATE_ROUTE_TERM")
    allowed = {item["name"] for item in load(ROOT / "schemas/tools.json")}
    require(all(set(row["tools"]) <= allowed for row in rules["files"]), "UNKNOWN_FILE_TOOL")
    intents = [row["intent"] for row in rules["files"]]
    require(len(intents) == len(set(intents)), "DUPLICATE_FILE_INTENT")
    for pattern in rules["patterns"].values():
        re.compile(pattern)
    return rules


RULES = validated(load(ROOT / "schemas/route-rules.json"))
PHRASES = RULES["phrases"]
PATTERNS = RULES["patterns"]
CREWS = RULES["crews"]
LEGACY = {key for key, crew in CREWS.items() if crew["tool"]}


def owner(role):
    return "vn-foreman" if role in CREWS else role


def appendix(key):
    return f"skill://vn-foreman/references/crews/{key}.md"


def entry_note(key):
    return (f"{CREWS[key]['label']} · Đội trưởng nhập thay hoặc giao người phụ trách thầu phụ nhỏ ghi sổ. "
            f"Đọc {appendix(key)} và dùng mẫu skill://vn-foreman/templates/{key}.csv.")
