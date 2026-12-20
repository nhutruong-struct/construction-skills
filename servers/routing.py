"""Offline role lookup. Both the Python client and HTML guide read the same lexicon."""
from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata
from servers.start import SKILLS, body, roles


def normalize(text):
    text = unicodedata.normalize("NFD", text.lower()).replace("đ", "d")
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"[\u0300-\u036f]", "", text)).strip()


@lru_cache(maxsize=1)
def lexicon():
    raw = Path(__file__).resolve().parents[1] / "schemas" / "roles.json"
    data = json.loads(raw.read_text(encoding="utf-8"))
    index = {}

    def register(alias, ids, strength, question=""):
        term = normalize(alias)
        first = term.split()[0]
        index.setdefault(first, {})[term] = [term, ids, strength, question]

    # A title beats a task cue. "BIM" or "trắc đạc" alone requires clarification.
    for group in data["groups"]:
        for term in group["terms"]:
            register(term, group["roles"], 1, group["question"])
    for role, names in data["roles"].items():
        for cue in names["work"]:
            register(cue, [role], 2)
        for alias in [role, *names["titles"]]:
            register(alias, [role], 3)

    # Treat the party as part of the title only when directly attached.
    # The same longest match reaches the offline guide. Keep the skip list
    # for recipients, former jobs and negations preceding the whole title.
    for entry in data["affiliations"]:
        # An ambiguous affiliation is a group so a follow-up can narrow it.
        strength = 3 if len(entry["roles"]) == 1 else 1
        for title in entry["titles"]:
            for suffix in entry["suffixes"]:
                register(f"{title} {suffix}", entry["roles"], strength, entry.get("question", ""))

    from servers.route_rules import CREWS
    crew_terms = {}
    for key, info in CREWS.items():
        for term in [key, *info["titles"], *info["work"]]:
            register(term, ["vn-foreman"], 2 if term in info["work"] else 3)
            crew_terms[normalize(term)] = key

    # A one-folder contribution works immediately. Keep explicit aliases and
    # require clarification if two new positions have the same display title.
    for role in roles():
        if role in data["roles"] or role in CREWS:
            continue
        register(role, [role], 3)
        title = normalize(body(SKILLS / role).strip().splitlines()[0])
        if title:
            existing = index.get(title.split()[0], {}).get(title)
            if existing:
                existing[1] = list(dict.fromkeys([*existing[1], role]))
                existing[3] = data["choose"]
            else:
                register(title, [role], 3)

    result = {k: [" " + normalize(x) for x in data[k]] for k in ("intro", "join", "skip")}
    result["index"] = {word: sorted(rules.values(), key=lambda r: -len(r[0]))
                       for word, rules in index.items()}
    return {**result, "crew_terms": crew_terms, "choose": data["choose"], "unknown": data["unknown"]}


def match(text: str, *, with_crew=False) -> dict:
    """Identify the user's role, asking when strong evidence points to multiple roles."""
    rules = lexicon()
    words = normalize(text).split()
    best, candidates, question = 0, [], ""
    found = set()
    i = 0
    while i < len(words):
        # Consume the longest match at this position, e.g. "landscape architect".
        for term, ids, level, ask in rules["index"].get(words[i], []):
            end = i + term.count(" ") + 1
            if " ".join(words[i:end]) != term:
                continue
            left = " " + " ".join(words[max(0, i - 8):i])
            i = end
            if (left.endswith(tuple(rules["skip"])) or
                    (term == "pm" and left[-1:].isdigit())):
                break
            if level == 3:
                if left.endswith(tuple(rules["join"])) and best >= 3:
                    level = best
                elif left.endswith(tuple(rules["intro"])):
                    level = 4
            if term in rules["crew_terms"]:
                found.add(rules["crew_terms"][term])
            if level > best:
                best, candidates, question = level, [], ask
            if level == best:
                if candidates and ask != question:
                    question = ""
                candidates.extend(role for role in ids if role not in candidates)
            break
        else:
            i += 1

    if len(candidates) == 1:
        extra = {}
        if with_crew and candidates == ["vn-foreman"] and len(found) == 1:
            extra["crew"] = found.pop()
        return {**extra, "status": "matched", "role_id": candidates[0], "candidates": candidates, "question": ""}
    if candidates:
        return {"status": "ambiguous", "role_id": None, "candidates": candidates,
                "question": question or rules["choose"]}
    return {"status": "unknown", "role_id": None, "candidates": [], "question": rules["unknown"]}
