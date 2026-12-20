"""Shared evidence, scope and exact arithmetic for one commercial work package."""
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
import re

from servers.storage import check, encode
from servers.table_numbers import guard_quantity_separator


def label(value):
    return type(value) is str and 0 < len(value) <= 180 and value == value.strip() and value.isprintable()


def day(value):
    if label(value) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    return None


def instant(value):
    if label(value) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d)?(Z|[+-]\d\d:\d\d)", value):
        try:
            stamp = datetime.fromisoformat(value)
            if value.endswith("Z") or int(value[-2:]) < 60:
                return stamp
        except ValueError:
            pass
    return None


def quantity(value, field="quantity"):
    # Leading zeros are row-level syntax errors in commercial packets.
    guard_quantity_separator(value, field)
    # Fractions travel as decimal strings. A float decoded by json.loads may already be rounded.
    if type(value) in (int, str) and re.fullmatch(r"(0|[1-9]\d{0,11})(\.\d{1,6})?", str(value), re.ASCII):
        return Decimal(value)
    return None


def vnd(value):
    return type(value) is int and 0 <= value < 10**18


def serial(value):
    if isinstance(value, Decimal):
        return int(value) if value == int(value) else format(value.normalize(), "f")
    if isinstance(value, dict):
        return {k: serial(v) for k, v in value.items()}
    if isinstance(value, list):
        return [serial(v) for v in value]
    return value


def select(record, *keys):
    return {k: record[k] for k in keys}


REF = ("project", "ref", "revision", "date", "locator")


class Packet:
    def __init__(self, raw, fields):
        check(isinstance(raw, dict) and raw.get("profile") == "commercial-v1", "COMMERCIAL_PROFILE")
        check(all(label(raw.get(k)) for k in (*REF, *fields)), "COMMERCIAL_SCOPE")
        self.cutoff = instant(raw.get("as_of"))
        check(self.cutoff and day(raw["date"]) and day(raw["date"]) <= self.cutoff.date(), "COMMERCIAL_DATE")
        self.raw, self.rows = raw, []
        self.data, self.blocked = {"source_rows": []}, set()

    def note(self, source, rule, outcome, detail, **fields):
        if outcome in ("fail", "unknown"):
            self.blocked.add(rule)
        if not isinstance(source, dict):
            source = {}
        origin = {k: source[k] for k in REF if label(source.get(k))}
        self.rows.append(dict(subject=origin.get("ref", self.raw["ref"]), rule=rule, outcome=outcome,
                              detail=detail, **origin, **fields))

    def checked(self, row, rule, scope, *, labels=(), qty=(), optional_qty=(), money=(), dates=(), flags=(),
                row_number=None):
        """Keep invalid rows visible without using their values in downstream calculations."""
        expected = {"project": self.raw["project"], **scope}
        if not isinstance(row, dict):
            self.note(None, rule, "unknown", f"Thiếu nguồn {rule}. Cần bổ sung bản trích.")
            return None
        keys = (*REF, *expected, *labels, *qty, *money, *dates, *flags)
        missing = sorted({k for k in keys if row.get(k) in ("", None)})
        if missing:
            self.note(row, rule, "unknown", "Thiếu dữ liệu " + ", ".join(missing) + ".")
            return None
        invalid = {k for k in (*REF, *labels) if not label(row[k])}
        invalid.update(k for k in expected if row[k] != expected[k])
        position = f"{rule}, dòng {row_number}" if row_number is not None else rule
        amounts = {k: quantity(row[k], f"{position}, cột {k}") for k in qty}
        # Keep optional fields intact for conditional validation, including missing vs malformed.
        for k in optional_qty:
            guard_quantity_separator(row.get(k), f"{position}, cột {k}")
        invalid.update(k for k in qty if amounts[k] is None)
        invalid.update(k for k in money if not vnd(row[k]))
        invalid.update(k for k in dates if not day(row[k]))
        invalid.update(k for k in flags if type(row[k]) is not bool)
        if not day(row["date"]) or day(row["date"]) > self.cutoff.date():
            invalid.add("date")
        if invalid:
            self.note(row, rule, "fail", "Tách dòng sai phạm vi hoặc giá trị " + ", ".join(sorted(invalid)) + ".")
            return None
        self.data["source_rows"].append(dict(table=rule, **select(row, *REF)))
        return {**row, **amounts}

    def source(self, rule, scope, **kwargs):
        return self.checked(self.raw.get(rule), rule, scope, **kwargs)

    def series(self, rule, scope, *, key=("ref",), **kwargs):
        """An unresolved identifier cannot be settled by picking the first or the last revision."""
        rows = self.raw.get(rule)
        if not isinstance(rows, list):
            self.note(None, rule, "unknown", f"Thiếu bảng {rule}. Xác minh cả trường hợp không có phát sinh.")
            return
        check(len(rows) <= 1000, "SPLIT_COMMERCIAL_TABLE")
        groups = defaultdict(list)
        for i, row in enumerate(rows, 1):
            if not isinstance(row, dict) or not all(label(row.get(k)) for k in key):
                self.note(row, rule, "unknown", f"Dòng {i} thiếu mã định danh " + ", ".join(key) + ".")
                continue
            groups[tuple(row[k] for k in key)].append((i, row))
        for group in groups.values():
            first = group[0][1]
            if len(group) > 1:
                # Python considers 1 and True equal. Compare serialized evidence instead.
                baseline = encode(first)
                conflict = any(encode(row) != baseline for _, row in group[1:])
                self.note(first, rule, "fail" if conflict else "warning",
                          "Trùng mã, dữ liệu khác nhau. Tách cả nhóm." if conflict else "Nguồn lặp, chỉ tính một lần.",
                          duplicate_lines=[i for i, _ in group])
                if conflict:
                    continue
            row = self.checked(first, rule, scope, row_number=group[0][0], **kwargs)
            if row:
                yield row

    def finish(self, reviewer, **summary):
        self.note(self.raw, "handover", "info", reviewer, as_of=self.raw["as_of"])
        return serial(dict(rows=self.rows, summary=summary, data=self.data))
