"""Read numeric cells before formatting or unit conversion can erase their source type."""
from decimal import Decimal
import re


def number_format(mapping, field="number_format"):
    """Absent means unspecified. A declaration must name both separators explicitly."""
    if field not in mapping:
        return None
    spec = mapping[field]
    if not (isinstance(spec, dict) and spec.keys() == {"decimal", "thousands"}
            and spec["decimal"] in (".", ",") and spec["thousands"] in (None, ".", ",")
            and spec["decimal"] != spec["thousands"]):
        raise ValueError("INVALID_NUMBER_FORMAT")
    return spec


def _plain(text, spec, integer):
    if spec is None:
        if integer and ("." in text or "," in text):
            raise ValueError("INTEGER_SEPARATOR_NOT_ALLOWED")
        if "," in text or re.fullmatch(r"[+-]?[0-9]+\.[0-9]{3}", text):
            raise ValueError("AMBIGUOUS_DECIMAL_SEPARATOR")
        return text
    whole, point, fraction = text.partition(spec["decimal"])
    if point and integer:
        raise ValueError("INTEGER_SEPARATOR_NOT_ALLOWED")
    group = spec["thousands"]
    if group and group in whole:
        # Validate *before* removing the separator. 12.34 or 1..234 is never 1234.
        parts = whole.split(group)
        if not (re.fullmatch(r"[+-]?[1-9][0-9]{0,2}", parts[0])
                and all(re.fullmatch(r"[0-9]{3}", part) for part in parts[1:])):
            raise ValueError("INVALID_NUMBER_GROUPING")
        whole = "".join(parts)
    if ("," in whole or "." in whole or (point and not re.fullmatch(r"[0-9]+", fraction))):
        raise ValueError("INVALID_NUMBER_GROUPING")
    return whole + ("." + fraction if point else "")


def parse(value, pattern, *, spec=None, integer=False, error="EXPECTED_PLAIN_DECIMAL", canonical=False):
    """Read an external cell. Only typed numbers and fixed-format artifacts bypass locale rules."""
    if type(value) is str:
        raw = value if canonical else _plain(value, spec, integer)
    elif type(value) in (int, float, Decimal):
        raw = str(value)
        if integer and "." in raw:
            if value % 1:
                raise ValueError("FRACTIONAL_INTEGER")
            raise ValueError("INTEGER_SEPARATOR_NOT_ALLOWED")
    else:
        raise ValueError(error)
    if not re.fullmatch(pattern, raw):
        raise ValueError(error)
    result = Decimal(raw)
    return result if result else abs(result)


def localize(value, spec, row, column, *, integer=False):
    """Check separator syntax at the import boundary without changing IDs or typed numbers."""
    if type(value) is not str or not ("." in value or "," in value):
        return value
    # A scalar tolerance has a key but no table row. Neither a zero nor
    # four leading digits can be the first thousands group.
    if row is None and spec is None and not integer and re.fullmatch(r"[+-]?(?:0|[1-9][0-9]{3,})\.[0-9]{3}", value):
        return value
    try:
        return _plain(value, spec, integer)
    except ValueError as exc:
        location = column if row is None else f"dòng {row}, cột {column}"
        raise ValueError(f"{exc} · {location}") from exc


def guard_quantity_leading_zero(value, field):
    """Check the original quantity before parsing can discard leading zeros."""
    if isinstance(value, str) and re.match(r"[+-]?0[0-9]", value):
        raise ValueError(f"LEADING_ZERO_QUANTITY · {field} · Phần nguyên có số 0 dư ở đầu. "
                         "Kiểm lại giá trị và dấu phân cách trên bản gốc trước khi nhập lại.")


def guard_quantity_text(value, field):
    guard_quantity_leading_zero(value, field)
    guard_quantity_separator(value, field)


def guard_quantity_separator(value, field):
    """Reject grouping-like padding in fixed-dot JSON quantities.

    A thousands group can only follow a leading group of 1 to 999.
    Keep unpadded decimals such as 12.375 under the fixed-dot convention.
    """
    if isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,2}\.[0-9]{2}0", value):
        raise ValueError(f"AMBIGUOUS_DECIMAL_SEPARATOR · {field} · Xác minh cách ghi số trên bản gốc. "
                         "Nhập số nguyên liền chữ số hoặc bỏ số 0 thừa ở cuối phần thập phân.")
