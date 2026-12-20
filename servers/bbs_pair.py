"""Review source identity before comparing two BBS extracts, without measuring bars."""
from collections import defaultdict
from math import isfinite

from servers import bbs_source, revit_bbs_review
from servers.catalog import Schema


_FIELDS = revit_bbs_review.definition()["inputSchema"]["properties"]
_BAR = Schema(_FIELDS["bars"]["items"])
_LABELS = dict(source="nguồn trích", scope="phạm vi trích", document="mã tài liệu", revision="lần sửa")
_IDS = ("mark", "element_id", "host_mark", "host_id", "level")
_SPEC = ("role", "grade", "diameter_mm", "shape", "hook_angles_deg")


def _text(value):
    return value if isinstance(value, str) and value.isprintable() and value == value.strip() else ""


def _extract(data, side, issues):
    data = data if isinstance(data, dict) else {}
    meta = {key: _text(data.get(key)) for key in _LABELS}
    for key, label in _LABELS.items():
        if not meta[key] or (key in _FIELDS and not Schema(_FIELDS[key]).is_valid(meta[key])):
            issues.append(dict(code=f"BBS_INVALID_{key.upper()}", mark="", side=side,
                               message=f"Thiếu hoặc sai {label}."))

    bars = data.get("bars")
    refs, valid = defaultdict(list), {}
    if not isinstance(bars, list) or not 1 <= len(bars) <= _FIELDS["bars"]["maxItems"]:
        issues.append(dict(code="BBS_INVALID_BARS", mark="", side=side,
                           message="Cần từ 1 đến 64 dòng thép cho mỗi bản trích."))
        return meta, refs, valid

    seen = set()
    for number, bar in enumerate(bars, 1):
        bar = bar if isinstance(bar, dict) else {}
        ref = dict(meta, row=number, **{key: _text(bar.get(key)) for key in _IDS})
        mark = ref["mark"]
        refs[mark].append(ref)
        where = dict(mark=mark, side=side, row=number)
        if not mark:
            issues.append(dict(**where, code="BBS_MISSING_MARK", message="Dòng trích thiếu Mark hợp lệ."))
            continue
        if mark.lower() in seen:
            issues.append(dict(**where, code="BBS_DUPLICATE_MARK", message="Mark trùng trong cùng bản trích."))
            continue
        seen.add(mark.lower())
        error = next(_BAR.iter_errors(bar), None)
        if error or not _finite_positions(bar):
            field = next(iter(error.path), "bars") if error else "XYZ"
            issues.append(dict(**where, code="BBS_INVALID_BAR", message=f"Dữ liệu dòng thép sai hoặc thiếu ({field})."))
            continue
        try:
            # Check references within this extract only. Retain the offending row number.
            bbs_source.verify([*valid.values(), bar])
        except ValueError as exc:
            issues.append(dict(**where, code=str(exc), message="Kiểm lại ID, mã chủ, tầng và quy cách trong bản trích."))
            continue
        valid[mark] = bar
    return meta, refs, valid


def _finite_positions(bar):
    points = [s[k] for s in bar["segments"] for k in ("a", "mid", "b")]
    return all(isfinite(n) for point in points + bar["offsets_mm"] for n in point)


def _similar(a, b):
    # One anchored end permits length edits and reversed centre lines.
    def ends(bar):
        return {tuple(bar["segments"][0]["a"]), tuple(bar["segments"][-1]["b"])}

    return all(a[k] == b[k] for k in _SPEC) and not ends(a).isdisjoint(ends(b))


def review_pair(before, after):
    """Return a source register, never a quantity delta or an inferred remapping.

    Each extract declares source, scope, document, revision and raw BBS bars.
    Rows retain all references (one-based positions). Only compare quantities
    after resolving all issues and independently checking geometry and scope.
    """
    issues = []
    old, left, a = _extract(before, "before", issues)
    new, right, b = _extract(after, "after", issues)
    rows = [dict(mark=m, before=left.get(m, []), after=right.get(m, []))
            for m in sorted(left.keys() | right.keys())]
    for key, equal, message in (
        ("document", True, "Hai bản khác mã tài liệu."),
        ("scope", True, "Phạm vi hoặc bộ lọc trích khác nhau."),
        ("revision", False, "Hai bản trùng lần sửa."),
        ("source", False, "Cần nguồn phân biệt cho từng bản trích."),
    ):
        if old[key] and new[key] and (old[key] == new[key]) != equal:
            suffix = "MISMATCH" if equal else "DUPLICATE"
            issues.append(dict(code=f"BBS_{key.upper()}_{suffix}", mark="", message=message))

    # Never suggest a mapping from ambiguous sources or incompatible scopes.
    can_infer = not issues
    for row in rows:
        mark = row["mark"]
        if not mark or len(row["before"]) > 1 or len(row["after"]) > 1:
            continue
        if not row["before"] or not row["after"]:
            missing = "before" if not row["before"] else "after"
            issues.append(dict(code="BBS_MISSING_MARK", mark=mark, side=missing,
                               message="Mark chỉ có ở một bản. Kiểm lại phạm vi và bảng đối chiếu mã."))
            continue
        previous, current = row["before"][0], row["after"][0]
        if previous["host_mark"] != current["host_mark"]:
            issues.append(dict(code="BBS_HOST_MISMATCH", mark=mark, message="Mark thuộc hai mã chủ khác nhau."))
        if previous["level"] != current["level"]:
            issues.append(dict(code="BBS_LEVEL_MISMATCH", mark=mark,
                               message="Mã tầng thay đổi. Cần bảng đối chiếu tầng trước khi so sánh."))
        if can_infer and not _similar(a[mark], b[mark]):
            issues.append(dict(code="BBS_POSSIBLE_REUSE", mark=mark,
                               message="Quy cách hoặc cả hai đầu thanh thay đổi. Kiểm tra khả năng tái dùng Mark."))

    if can_infer:
        for mark in sorted(a.keys() - b.keys()):
            candidates = sorted(m for m in b.keys() - a.keys()
                                if a[mark]["host_mark"] == b[m]["host_mark"]
                                and a[mark]["level"] == b[m]["level"] and _similar(a[mark], b[m]))
            if candidates:
                issues.append(dict(code="BBS_POSSIBLE_RENAME", mark=mark, candidates=candidates,
                                   message="Nghi đổi Mark. Cần xác nhận bảng đối chiếu trước khi ghép."))
    return dict(comparable=not issues, issues=issues, rows=rows)
