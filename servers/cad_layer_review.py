"""Compare a DWG layer snapshot with the supplied project rules, without I/O."""
from collections import defaultdict


_STATES = {
    "is_locked": ("LAYER_LOCKED", ("không khóa", "khóa")),
    "is_frozen": ("LAYER_FROZEN", ("không đóng băng", "đóng băng")),
    "is_off": ("LAYER_OFF", ("bật", "tắt")),
}
_FIELDS = {"name", "color_index", *_STATES}


def _group(rows, *, project_rules=False):
    if not isinstance(rows, list):
        raise ValueError("BAD_RULES" if project_rules else "BAD_LAYERS")
    groups = defaultdict(list)
    for row in rows:
        # The bridge can return metadata. Never silently ignore a project criterion.
        if not isinstance(row, dict) or not _FIELDS.issubset(row):
            raise ValueError("BAD_RULE" if project_rules else "BAD_LAYER")
        if project_rules and row.keys() != _FIELDS:
            raise ValueError("BAD_RULE")
        name = row["name"]
        if (not isinstance(name, str) or len(name) > 512
                or not name.strip() or not name.isprintable()):
            raise ValueError("BAD_LAYER_NAME")
        color = row["color_index"]
        if type(color) is not int or not 1 <= color <= 255:
            raise ValueError("BAD_ACI")
        if any(type(row[field]) is not bool for field in _STATES):
            raise ValueError("BAD_LAYER_STATE")
        groups[name.casefold()].append(row)
    return groups


def review(layers: list[dict], rules: list[dict]) -> list[dict]:
    """Report differences only. Compare properties only for unambiguous pairs."""
    actual = _group(layers)
    expected = _group(rules, project_rules=True)
    findings = []

    def report(subject, rule, detail, outcome="warning"):
        findings.append({"subject": subject, "rule": rule, "outcome": outcome, "detail": detail})

    for key, entries in expected.items():
        name = entries[0]["name"]
        if len(entries) > 1:
            report(name, "LAYER_DUPLICATE_RULE",
                   f"Tên xuất hiện {len(entries)} lần trong bảng quy tắc.")
        if key not in actual:
            report(name, "LAYER_MISSING", "Không tìm thấy lớp theo yêu cầu trong danh sách đã đọc.")

    for key, entries in actual.items():
        layer = entries[0]
        name = layer["name"]
        if len(entries) > 1:
            report(name, "LAYER_DUPLICATE",
                   f"Tên xuất hiện {len(entries)} lần trong danh sách lớp.")
        if key not in expected:
            report(name, "LAYER_UNLISTED", "Lớp ngoài danh sách quy tắc, cần xem xét.", "info")
            continue
        if len(entries) != 1 or len(expected[key]) != 1:
            continue
        rule = expected[key][0]
        if layer["color_index"] != rule["color_index"]:
            report(name, "LAYER_ACI",
                   f'Màu ACI hiện có {layer["color_index"]}, yêu cầu {rule["color_index"]}.')
        for field, (code, labels) in _STATES.items():
            if layer[field] != rule[field]:
                current, required = labels[layer[field]], labels[rule[field]]
                report(name, code, f"Lớp đang {current}, yêu cầu {required}.")
    return findings
