"""Read a local role ledger and report exceptions. No network, writes or MCP transport."""
import argparse
from collections import Counter
import csv
from datetime import date
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
CONTROL = ["ma_dong", "phu_trach", "han_xu_ly", "trang_thai", "minh_chung"]
STATES = {"MO", "CHO", "DA_DOI_CHIEU"}
MAX_BYTES = 8 * 1024 * 1024


def parse_date(value):
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("Use YYYY-MM-DD")
    return parsed


def headers(role_id):
    unknown = "UNKNOWN_ROLE · Chọn mã nghề có mẫu sổ trong danh mục vị trí."
    if not isinstance(role_id, str) or not re.fullmatch(r"vn-[a-z0-9]+(-[a-z0-9]+)*", role_id):
        raise ValueError(unknown)
    from servers.route_rules import CREWS
    template = ROOT / "skills" / role_id / "templates" / "ledger.csv"
    if role_id in CREWS:
        template = ROOT / "skills/vn-foreman/templates" / f"{role_id}.csv"
    if not template.is_file():
        raise ValueError(unknown)
    with template.open(encoding="utf-8-sig", newline="") as stream:
        fields = next(csv.reader(stream))
    if fields[:len(CONTROL)] != CONTROL or len(set(fields)) != len(fields):
        raise ValueError("Invalid template")
    return fields


def _csv_rows(reader):
    try:
        yield from reader
    except csv.Error as exc:
        raise ValueError(f"LEDGER_CSV_INVALID · Kiểm dấu ngoặc kép và dấu phẩy ở dòng {reader.line_num}.") from exc


def audit(data, role_id, as_of, max_issues=50):
    if len(data) > MAX_BYTES:
        raise ValueError("Ledger exceeds 8 MiB")
    fields = headers(role_id)
    encoding = "LEDGER_ENCODING_UTF8_REQUIRED · Hãy lưu lại sổ ở định dạng CSV UTF-8."
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError(encoding) from exc
    if "\x00" in text:
        raise ValueError(encoding)
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    rows = _csv_rows(reader)
    header = next(rows, None)
    if header and len(header) == 1 and ";" in header[0]:
        raise ValueError("CSV_USE_COMMA_DELIMITER · Dùng dấu phẩy để tách cột thay cho dấu chấm phẩy.")
    if header != fields:
        raise ValueError("Header must match the role template exactly")
    seen = Counter()
    counts = dict(records=0, incomplete=0, duplicate_ids=0, overdue=0, blocked=0)
    issues = []
    for values in rows:
        if not values:
            continue
        if len(values) != len(fields):
            raise ValueError(f"Wrong column count at line {reader.line_num}")
        if counts["records"] >= 20000:
            raise ValueError("More than 20000 records")
        counts["records"] += 1
        row = dict(zip(fields, (v.strip() for v in values)))
        missing = [k for k, v in row.items() if not v]
        key = row["ma_dong"].casefold()
        state = row["trang_thai"]
        flags = []
        if key:
            seen[key] += 1
            if seen[key] > 1:
                flags.append("duplicate")
        if state not in STATES and state:
            missing.append("trang_thai")
        if state == "CHO":
            flags.append("blocked")
            counts["blocked"] += 1
        try:
            due = parse_date(row["han_xu_ly"])
        except ValueError:
            if "han_xu_ly" not in missing:
                missing.append("han_xu_ly")
        else:
            if due < as_of and (state != "DA_DOI_CHIEU" or missing):
                counts["overdue"] += 1
                flags.append("overdue")
        if missing:
            counts["incomplete"] += 1
            flags.append("incomplete")
        if flags and len(issues) < max_issues:
            issues.append({"line": reader.line_num, "flags": flags, "check_fields": missing})
    counts["duplicate_ids"] = sum(n > 1 for n in seen.values())
    digest = sha256(f"ledger-v1/{role_id}/{as_of}/".encode() + data).hexdigest()
    return {"report_id": "local_" + digest, **counts}, issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role_id")
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--as-of", type=parse_date, required=True)
    args = parser.parse_args()
    try:
        if not args.ledger.is_file():
            raise ValueError("Provide a regular CSV file")
        with args.ledger.open("rb") as stream:
            summary, issues = audit(stream.read(MAX_BYTES + 1), args.role_id, args.as_of)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    print(json.dumps({"summary": summary, "first_50_issues": issues}, indent=2,
                     ensure_ascii=not (sys.stdout.encoding or "").lower().startswith("utf")))


if __name__ == "__main__":
    main()
