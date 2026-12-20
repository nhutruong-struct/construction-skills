"""Review one normalized clash report. No geometry, persistence or BCF writes."""
from collections import defaultdict
import re


_LIMIT = 100
_MM = 1_000_000
_CODE = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}"
_LABEL = r"[\w][\w .+-]{0,47}"
_IDS = {
    "navisworks": r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}",
    "ifc": r"[0-3][a-zA-Z0-9_$]{21}",
}


def spec():
    from servers.onboarding_schema import obj, pick, string, tool

    def rows(item, minimum=0, maximum=_LIMIT):
        return dict(type="array", items=item, minItems=minimum, maxItems=maximum)

    code = dict(string(64), pattern=f"^{_CODE}$")
    label = dict(string(48), pattern=f"^{_LABEL}$")
    ids = {name: dict(string(36 if name == "navisworks" else 22), pattern=f"^{pattern}$")
           for name, pattern in _IDS.items()}
    element = {"anyOf": list(ids.values())}
    flag = {"type": "boolean"}
    mm = dict(type="number", minimum=0, maximum=_MM)
    distance = dict(mm, minimum=-_MM)
    count = dict(type="integer", minimum=0, maximum=_LIMIT)
    context = dict(source=code, revision=code, origin=pick(*_IDS), scope=code, scope_complete=flag,
                   hard_tolerance_mm=mm, clearance_mm=mm)
    clash = obj(result_id=code, a=element, b=element, storey=label, system=label,
                signed_distance_mm=distance)
    previous = obj(issue_id=code, scope=code, a=element, b=element, rechecked=flag)
    inputs = obj(**context, clashes=rows(clash), previous_issues=rows(previous))
    evidence = dict(result_ids=rows(code, 1), signed_distance_mm=distance)
    topic = obj(action=pick("create", "update"), issue_id={"anyOf": [code, {"type": "null"}]},
                title=string(200), description=string(512), priority=pick("high", "normal"),
                kind=pick("hard", "clearance"), storey=label, system=label,
                navis_ids=rows(ids["navisworks"], 0, 2), ifc_guids=rows(ids["ifc"], 0, 2),
                **evidence)
    group = obj(storey=label, system=label, hard=count, clearance=count)
    follow_up = obj(issue_id=code, action=pick("not_checked", "close_candidate"),
                    reason=pick("different_scope", "incomplete_scope", "not_rechecked",
                                "within_tolerance", "not_reported"))
    summary = obj(results=count, duplicates=count, within_tolerance=count, hard=count,
                  clearance=count, create=count, update=count, close_candidate=count, not_checked=count)
    outputs = obj(**context, summary=summary, groups=rows(group), draft_topics=rows(topic),
                  within_tolerance=rows(obj(**evidence)), follow_up=rows(follow_up))
    return tool(
        "clash_bcf_review",
        "Review one Navisworks (InstanceGuid) or IFC (GlobalId) clash scope against open issues. "
        "Use verified signed mm: negative penetration, nonnegative gap. Flag penetration above "
        "hard_tolerance_mm or gap below clearance_mm. Set scope_complete only for full coverage "
        "and rechecked only for a verified repeat check of that pair. Returns BCF drafts only.",
        inputs, outputs)


def _record(value, fields):
    if not isinstance(value, dict) or value.keys() != set(fields.split()):
        raise ValueError("INVALID_FIELDS")


def _code(value, pattern=_CODE):
    if not isinstance(value, str) or not re.fullmatch(pattern, value) or value.endswith(" "):
        raise ValueError("INVALID_CODE")


def _mm(value, minimum=0):
    # A bounded comparison also rejects NaN and infinities without converting huge integers.
    if type(value) not in (float, int) or not minimum <= value <= _MM:
        raise ValueError("INVALID_MM")


def _pair(row, origin):
    a, b = row["a"], row["b"]
    for value in (a, b):
        if (not isinstance(value, str) or not re.fullmatch(_IDS[origin], value)
                or not value.replace("-", "").strip("0")):
            raise ValueError("INVALID_ELEMENT_ID")
    if origin == "navisworks":
        a, b = a.lower(), b.lower()
    if a == b:
        raise ValueError("SELF_PAIR")
    return tuple(sorted((a, b)))


def _context(args):
    _record(args, "source revision origin scope scope_complete hard_tolerance_mm clearance_mm "
                  "clashes previous_issues")
    for field in ("source", "revision", "scope"):
        _code(args[field])
    if not isinstance(args["origin"], str) or args["origin"] not in _IDS:
        raise ValueError("INVALID_ORIGIN")
    if type(args["scope_complete"]) is not bool:
        raise ValueError("INVALID_COVERAGE")
    for field in ("hard_tolerance_mm", "clearance_mm"):
        _mm(args[field])
    for field in ("clashes", "previous_issues"):
        if not isinstance(args[field], list) or len(args[field]) > _LIMIT:
            raise ValueError("INVALID_BATCH")
    return {k: args[k] for k in ("source", "revision", "origin", "scope", "scope_complete",
                                 "hard_tolerance_mm", "clearance_mm")}


def _previous(args):
    issues, seen = {}, set()
    for row in args["previous_issues"]:
        _record(row, "issue_id scope a b rechecked")
        _code(row["issue_id"])
        _code(row["scope"])
        if type(row["rechecked"]) is not bool:
            raise ValueError("INVALID_COVERAGE")
        key = row["scope"], _pair(row, args["origin"])
        if key in issues or row["issue_id"] in seen:
            raise ValueError("AMBIGUOUS_ISSUE")
        seen.add(row["issue_id"])
        issues[key] = row
    return issues


def _observations(args):
    pairs, seen = defaultdict(list), {}
    for row in args["clashes"]:
        _record(row, "result_id a b storey system signed_distance_mm")
        result_id = row["result_id"]
        _code(result_id)
        for field in ("storey", "system"):
            _code(row[field], _LABEL)
        pair = _pair(row, args["origin"])
        d = row["signed_distance_mm"]
        _mm(d, -_MM)
        # Identical result IDs can arrive as -8 and -8.0 in different extracts.
        # Canonicalize whole millimetres without rounding fractional measurements.
        if isinstance(d, float) and d.is_integer():
            d = int(d)
            row = dict(row, signed_distance_mm=d)
        identity = pair, d, row["storey"], row["system"]
        if result_id in seen:
            if seen[result_id] != identity:
                raise ValueError("AMBIGUOUS_RESULT")
            continue
        seen[result_id] = identity
        if d < -args["hard_tolerance_mm"]:
            kind = "hard"
        elif 0 <= d < args["clearance_mm"]:
            kind = "clearance"
        else:
            kind = "within_tolerance"
        pairs[pair].append((kind, row))
    return pairs


def _topic(ctx, pair, issue, kind, row, evidence):
    hard = kind == "hard"
    d = row["signed_distance_mm"]
    finding = (f"Độ xuyên {-d} mm, dung sai cho phép {ctx['hard_tolerance_mm']} mm." if hard else
               f"Khoảng hở {d} mm, yêu cầu tối thiểu {ctx['clearance_mm']} mm.")
    navis = ctx["origin"] == "navisworks"
    identifier = "Navisworks InstanceGuid" if navis else "IFC GlobalId"
    title = f"{row['storey']} · {row['system']} · {kind} · {row['result_id']}"
    description = (f"{finding} {identifier} {pair[0]} / {pair[1]}. "
                   f"Nguồn {ctx['source']} ({ctx['revision']}), phạm vi {ctx['scope']}. "
                   "Đối chiếu vị trí và kiểm lại trên mô hình.")
    return dict(action="update" if issue else "create", issue_id=issue["issue_id"] if issue else None,
                title=title, description=description, priority="high" if hard else "normal",
                kind=kind, storey=row["storey"], system=row["system"],
                navis_ids=list(pair) if navis else [], ifc_guids=[] if navis else list(pair), **evidence)


def _follow_up(ctx, issue, observed):
    if issue["scope"] != ctx["scope"]:
        reason = "different_scope"
    elif not ctx["scope_complete"]:
        reason = "incomplete_scope"
    elif not issue["rechecked"]:
        reason = "not_rechecked"
    else:
        return dict(issue_id=issue["issue_id"], action="close_candidate",
                    reason="within_tolerance" if observed else "not_reported")
    return dict(issue_id=issue["issue_id"], action="not_checked", reason=reason)


def run(args):
    """One draft per unordered pair. Never infer closure from missing results."""
    ctx = _context(args)
    issues, pairs = _previous(args), _observations(args)
    n = len(args["clashes"])
    summary = dict(results=n, duplicates=n - len(pairs), within_tolerance=0, hard=0,
                   clearance=0, create=0, update=0, close_candidate=0, not_checked=0)
    groups, topics, accepted, follow_up = {}, [], [], []
    for pair, hits in sorted(pairs.items()):
        # Deepest hard clash, then smallest failing gap, then non-violations.
        hits.sort(key=lambda h: (h[0] == "within_tolerance", h[1]["signed_distance_mm"], h[1]["result_id"]))
        kind, row = hits[0]
        evidence = dict(result_ids=[r["result_id"] for _, r in hits],
                        signed_distance_mm=row["signed_distance_mm"])
        summary[kind] += 1
        if kind == "within_tolerance":
            accepted.append(evidence)
            continue
        issue = issues.pop((ctx["scope"], pair), None)
        topic = _topic(ctx, pair, issue, kind, row, evidence)
        topics.append(topic)
        summary[topic["action"]] += 1
        key = row["storey"], row["system"]
        group = groups.setdefault(key, dict(storey=key[0], system=key[1], hard=0, clearance=0))
        group[kind] += 1

    for (_, pair), issue in sorted(issues.items()):
        item = _follow_up(ctx, issue, pair in pairs)
        follow_up.append(item)
        summary[item["action"]] += 1
    return dict(**ctx, summary=summary, groups=[groups[k] for k in sorted(groups)],
                draft_topics=topics, within_tolerance=accepted, follow_up=follow_up)
