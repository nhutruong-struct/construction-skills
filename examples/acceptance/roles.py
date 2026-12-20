"""Kiểm thử ngoại tuyến việc nhận nghề và sổ bàn giao với dữ liệu giả định."""

import argparse
import csv
from datetime import date
import io
import json
from pathlib import Path
import sys

from servers import coach, ledger, start


AS_OF = date(2026, 5, 7)
STEPS = ("handover", "audit", "practice", "feedback", "draft", "verify", "handoff", "readiness")
DATA = Path(__file__).with_name("role_rows.json")


def _require(condition, role_id, message):
    if not condition:
        raise ValueError(f"{role_id}: {message}")


def _onboarding(role_id, statement):
    entry = coach.start(statement)
    _require(entry["role_id"] == role_id and entry["step"] == "handover",
             role_id, "Lời giới thiệu định tuyến sai nghề")
    profile = coach.profile(role_id)
    _require(bool(profile["answer"].strip()), role_id, "Thiếu đáp án thực hành")
    steps = []
    for step in STEPS:
        # Trong luồng của host, người học thử giữa thẻ practice và thẻ feedback.
        card = coach.step(role_id, step)
        _require(card["role_id"] == role_id and card["step"] == step and card["product"] == entry["product"],
                 role_id, f"Thẻ {step} lệch vai trò hoặc sản phẩm")
        if step == "handover":
            _require(entry == card, role_id, "Lời giới thiệu và thẻ bàn giao trả kết quả khác nhau")
        _require(all(card[field].strip() for field in ("message", "guide", "question")),
                 role_id, f"Thẻ {step} thiếu nội dung")
        if step in STEPS[:3]:
            for field in ("message", "guide", "question"):
                _require(profile["answer"] not in card[field], role_id, f"Thẻ {step} có đáp án")
        if step == "practice":
            _require(card["message"] == "BÀI TẬP GIẢ ĐỊNH\n" + profile["exercise"],
                     role_id, "Thẻ thực hành phải chỉ chứa đề bài")
        if step == "feedback":
            _require(profile["answer"] in card["message"], role_id, "Thẻ phản hồi thiếu đáp án")
        steps.append(card["step"])
    return entry, steps


def _case(role_id, fields, reviewer, kind, fixture):
    blocked = kind == "hold"
    source, due, note = (fixture[key] for key in ("source", "due", "note"))
    values = fixture["values"]
    work_fields = fields[len(ledger.CONTROL):]
    _require(len(values) == len(work_fields), role_id, f"Ca {kind} lệch số cột nghề")
    _require(all(isinstance(value, str) and "\r" not in value and "\n" not in value and value == value.strip()
                 for value in values),
             role_id, f"Ca {kind} có ô không phải văn bản một dòng")
    missing = fixture.get("missing")
    missing_fields = [field for field, value in zip(work_fields, values) if not value]
    _require(missing_fields == ([missing] if blocked else []),
             role_id, f"Ca {kind} có cột thiếu sai dự kiến")
    _require((ledger.parse_date(due) < AS_OF) == blocked, role_id, f"Ca {kind} sai hạn mô phỏng")
    _require(source.startswith("DEMO-") and note.strip() and reviewer.strip(),
             role_id, f"Ca {kind} thiếu nguồn giả định, ghi chú hoặc người kiểm")

    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(fields)
    row_id = f"DEMO-{role_id.removeprefix('vn-').upper()}-{'02' if blocked else '01'}"
    writer.writerow([row_id, reviewer, due, "CHO" if blocked else "DA_DOI_CHIEU", source, *values])
    content = stream.getvalue()
    summary, issues = ledger.audit(content.encode("utf-8"), role_id, AS_OF)
    expected = dict(records=1, incomplete=int(blocked), duplicate_ids=0, overdue=int(blocked),
                    blocked=int(blocked))
    _require({key: value for key, value in summary.items() if key != "report_id"} == expected,
             role_id, f"Ca {kind} sai kết quả kiểm sổ")
    expected_issues = [{"line": 2, "flags": ["blocked", "overdue", "incomplete"],
                        "check_fields": [missing]}] if blocked else []
    _require(issues == expected_issues, role_id, f"Ca {kind} báo sai cột cần kiểm")
    return dict(csv=content, summary=summary, issues=issues, note=note)


def public_roles():
    """Trả ca giả định cùng kết quả kiểm sổ, dùng được khi dựng trang ngoại tuyến."""
    fixtures = json.loads(DATA.read_text(encoding="utf-8"))
    role_ids = start.roles()
    _require(set(fixtures) == set(role_ids), "roles", "Mẫu và danh mục nghề lệch nhau")
    results = {}
    for role_id in role_ids:
        row = fixtures[role_id]
        statement, reviewer = row["statement"], row["reviewer"]
        entry, steps = _onboarding(role_id, statement)
        fields = ledger.headers(role_id)
        results[role_id] = {
            "title": entry["role"],
            "statement": statement,
            "product": entry["product"],
            "reviewer": reviewer,
            "steps": steps,
            "pass": _case(role_id, fields, reviewer, "pass", row["pass"]),
            "hold": _case(role_id, fields, reviewer, "hold", row["hold"]),
        }
    return results


def summarize(roles):
    cases = [item[kind] for item in roles.values() for kind in ("pass", "hold")]
    totals = {key: sum(case["summary"][key] for case in cases)
              for key in ("records", "incomplete", "duplicate_ids", "overdue", "blocked")}
    return {"as_of": AS_OF.isoformat(), "simulated": True, "roles": len(roles), "cases": len(cases),
            "pass": sum(not case["issues"] for case in cases),
            "hold": sum(bool(case["issues"]) for case in cases),
            "steps_checked": sum(len(item["steps"]) for item in roles.values()), **totals}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="Xuất toàn bộ ca và báo cáo theo mã nghề")
    args = parser.parse_args()
    results = public_roles()
    print(json.dumps(results if args.full else summarize(results), indent=2,
                     ensure_ascii=not (sys.stdout.encoding or "").lower().startswith("utf")))


if __name__ == "__main__":
    main()
