"""Read-only checks on a single Revit snapshot using project-supplied rules."""
from collections import defaultdict


def _label(value):
    return (isinstance(value, str) and 0 < len(value) <= 512 and value.isprintable()
            and value == value.strip())


def _by_category(rules):
    if not isinstance(rules, list) or not rules:
        raise ValueError("INVALID_RULES")
    grouped = defaultdict(dict)
    for rule in rules:
        if (not isinstance(rule, dict) or rule.keys() != {"category", "name", "allowed_values"}
                or not _label(rule["category"]) or not _label(rule["name"])):
            raise ValueError("INVALID_RULE")
        values = rule["allowed_values"]
        if not isinstance(values, list) or not all(isinstance(v, str) and v.strip() for v in values):
            raise ValueError("INVALID_ALLOWED_VALUES")
        category, name = rule["category"], rule["name"]
        if name in grouped[category]:
            raise ValueError("DUPLICATE_RULE")
        grouped[category][name] = set(values)
    return grouped


def _by_id(elements):
    if not isinstance(elements, list):
        raise ValueError("INVALID_ELEMENTS")
    indexed = {}
    for element in elements:
        if (not isinstance(element, dict) or element.keys() != {"element_id", "category", "parameters"}
                or not _label(element["element_id"]) or not _label(element["category"])
                or not isinstance(element["parameters"], list)):
            raise ValueError("INVALID_ELEMENT")
        for parameter in element["parameters"]:
            if (not isinstance(parameter, dict) or parameter.keys() != {"name", "value"}
                    or not _label(parameter["name"]) or not isinstance(parameter["value"], str)):
                raise ValueError("INVALID_PARAMETER")
        element_id = element["element_id"]
        # An ID collision invalidates every copy, including the first.
        indexed[element_id] = None if element_id in indexed else element
    return indexed


def review(elements: list[dict], rules: list[dict]) -> list[dict]:
    """Return findings only. Match category, name and nonblank values exactly."""
    grouped = _by_category(rules)
    indexed = _by_id(elements)
    rows = []

    def report(subject, rule, detail, outcome="warning"):
        if len(rows) >= 20_000:
            raise ValueError("REPORT_TOO_LARGE_SPLIT_SCOPE")
        rows.append({"subject": subject, "rule": rule, "outcome": outcome,
                     "detail": detail if len(detail) <= 512 else detail[:511] + "…"})

    for element_id, element in indexed.items():
        if element is None:
            report(element_id, "duplicate_element", "Trùng ID phần tử. Chưa kiểm các bản ghi có ID này.")
            continue
        category = element["category"]
        if category not in grouped:
            continue
        values = defaultdict(list)
        for parameter in element["parameters"]:
            values[parameter["name"]].append(parameter["value"])
        for name, allowed in grouped[category].items():
            matches = values[name]
            label = f"{category} / {name}"
            if not matches:
                report(element_id, "parameter_missing", f"Thiếu tham số trong bản trích · {label}")
            elif len(matches) > 1:
                report(element_id, "parameter_ambiguous",
                       f"Có {len(matches)} tham số trùng tên, cần xác minh · {label}")
            elif not matches[0].strip():
                report(element_id, "parameter_blank", f"Giá trị trống · {label}")
            elif allowed and matches[0] not in allowed:
                report(element_id, "parameter_not_allowed",
                       f"Giá trị ngoài danh mục dự án · {label} · {matches[0]!r}")

    present = {element["category"] for element in elements}
    for category in grouped:
        if category not in present:
            report(category, "category_not_seen",
                   "Chưa thấy phần tử thuộc nhóm này trong phạm vi đã đọc. Chưa thể kiểm tham số.", "info")
    return rows
