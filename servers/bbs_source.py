"""Check Revit element identities and shared references in one BBS extract."""
import re

from servers.storage import check


_IDS = ("element_id", "type_id", "shape_id", "host_id", "level")
_CODE = r"[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*"
_MM = r"(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?"


def _register(kinds, kind, key):
    check(isinstance(key, str) and re.fullmatch(r"[1-9][0-9]{0,18}", key)
          and int(key) < 2**63, "BBS_INVALID_ID")
    if kind == "element_id":
        check(kinds.get(key) != kind, "BBS_DUPLICATE_ID")
    check(kinds.setdefault(key, kind) == kind, "BBS_ID_KIND_MISMATCH")


def verify(bars):
    """Validate source fields without changing the bars or interpreting geometry."""
    check(isinstance(bars, list) and 1 <= len(bars) <= 64, "BBS_INVALID_BARS")
    kinds, types, shapes, hosts, host_ids = {}, {}, {}, {}, {}
    marks = set()
    pieces = 0
    for bar in bars:
        check(isinstance(bar, dict), "BBS_INVALID_BAR")
        for field in _IDS:
            _register(kinds, field, bar.get(field))
        hooks = bar.get("hook_ids")
        check(isinstance(hooks, list) and len(hooks) == 2, "BBS_INVALID_HOOK_IDS")
        for hook in hooks:
            if hook is not None:
                _register(kinds, "hook_id", hook)

        for field in ("mark", "host_mark", "grade", "shape"):
            code = bar.get(field)
            check(isinstance(code, str) and len(code) <= 48 and re.fullmatch(_CODE, code),
                  f"BBS_INVALID_{field.upper()}")
        mark = bar["mark"].lower()
        check(mark not in marks, "BBS_DUPLICATE_MARK")
        marks.add(mark)
        quantity = bar.get("quantity")
        check(type(quantity) is int and 1 <= quantity <= 256 - pieces, "BBS_INVALID_QUANTITY")
        pieces += quantity

        diameter = bar.get("diameter_mm")
        check(isinstance(diameter, str) and len(diameter) <= 64 and diameter != "0"
              and re.fullmatch(_MM, diameter), "BBS_INVALID_DIAMETER")
        spec = bar["grade"], diameter
        check(types.setdefault(bar["type_id"], spec) == spec, "BBS_TYPE_MISMATCH")
        check(shapes.setdefault(bar["shape_id"], bar["shape"]) == bar["shape"],
              "BBS_SHAPE_MISMATCH")
        host, code = bar["host_id"], bar["host_mark"]
        identity = code, bar["level"]
        check(hosts.setdefault(host, identity) == identity, "BBS_HOST_MISMATCH")
        check(host_ids.setdefault(code.lower(), host) == host, "BBS_DUPLICATE_HOST_MARK")
    return True
