"""Price one revision of allocated quantities and reconcile its independent QS report."""
from decimal import Context, Decimal, ROUND_HALF_UP, localcontext
from operator import itemgetter
import re

from servers.planning_lookahead import _batch, _code, _date, _fields
from servers.storage import check
from servers.table_numbers import guard_quantity_text


_TRACE = "source revision data_date region currency price_source price_revision"
_UNITS = ("m", "m2", "m3", "kg", "t", "ea")
_LINE_CODES = "measure_id element_id basis rule activity_id wbs_id item_code"
_KEY = itemgetter("measure_id", "activity_id", "item_code")
_MONEY = r"(?:0|[1-9][0-9]{0,35})"
_QS_QUANTITY = r"(?:0|[1-9][0-9]{0,15})(?:\.[0-9]{1,12})?"
_QUANTITY = r"(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,12})?"


def _number(value, pattern):
    check(isinstance(value, str) and re.fullmatch(pattern, value), "BAD_COST_NUMBER")
    return Decimal(value)


def _plain(value):
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _unit(row):
    check(row["unit"] in _UNITS, "BAD_COST_UNIT")


def validate(boq):
    """Reject malformed inputs. Missing prices and inconsistent evidence are review issues."""
    _fields(boq, _TRACE + " price_date valid_until items qs_report")
    _date(boq["price_date"])
    _date(boq["valid_until"])
    report = boq["qs_report"]
    _fields(report, _TRACE + " items total_vnd")
    _number(report["total_vnd"], _MONEY)
    for table, is_qs in ((boq, False), (report, True)):
        for field in _TRACE.split():
            if field == "data_date":
                _date(table[field])
            else:
                _code(table[field])
        seen = set()
        for index, row in enumerate(_batch(table["items"], 256), 1):
            _fields(row, "item_code unit " + ("quantity amount_vnd" if is_qs else "unit_price_vnd"))
            code = _code(row["item_code"])
            check(code not in seen, "DUPLICATE_QS_ITEM" if is_qs else "DUPLICATE_BOQ_ITEM")
            seen.add(code)
            _unit(row)
            if is_qs:
                guard_quantity_text(row["quantity"], f"qs_report.items, dòng {index}, cột quantity")
                _number(row["quantity"], _QS_QUANTITY)
                _number(row["amount_vnd"], _MONEY)
            elif row["unit_price_vnd"] is not None:
                _number(row["unit_price_vnd"], r"[1-9][0-9]{0,14}")


def _lines(lines):
    seen = set()
    output = []
    for index, line in enumerate(_batch(lines, 1024), 1):
        _fields(line, _LINE_CODES + " unit weight quantity")
        for field in _LINE_CODES.split():
            _code(line[field])
        _unit(line)
        key = _KEY(line)
        check(key not in seen, "DUPLICATE_COST_LINE")
        seen.add(key)
        weight = _number(line["weight"], r"[01](?:\.[0-9]{1,6})?")
        guard_quantity_text(line["quantity"], f"lines, dòng {index}, cột quantity")
        quantity = _number(line["quantity"], _QUANTITY)
        check(0 < weight <= 1 and quantity > 0, "BAD_COST_ALLOCATION")
        output.append(dict(line, quantity=_plain(quantity), weight=_plain(weight),
                           unit_price_vnd=None, amount_vnd=None))
    return sorted(output, key=_KEY)


def _apportion(lines, quantity, price):
    """Round once per BOQ item. Give the residual đồng to the largest fractions."""
    rate = Decimal(price)
    amount = int((quantity * rate).to_integral_value(rounding=ROUND_HALF_UP))
    floors = 0
    ranked = []
    for line in lines:
        exact = Decimal(line["quantity"]) * rate
        floor = int(exact)
        line.update(unit_price_vnd=price, amount_vnd=str(floor))
        floors += floor
        ranked.append((floor - exact, _KEY(line), line))
    for _, _, line in sorted(ranked)[:amount - floors]:
        line["amount_vnd"] = str(int(line["amount_vnd"]) + 1)
    return amount


def _reconcile(boq, items, total, issue):
    report = boq["qs_report"]
    source = boq["source"]
    labels = dict(source="Nguồn BOQ", revision="Lần sửa BOQ", data_date="Ngày chốt",
                  region="Vùng giá", currency="Tiền tệ", price_source="Nguồn giá",
                  price_revision="Lần sửa đơn giá")
    for field, label in labels.items():
        if report[field] != boq[field]:
            issue("QS_" + field.upper(), source,
                  f"{label} theo BOQ là {boq[field]}, báo cáo QS ghi {report[field]}.")
        elif field == "currency" and report[field] != "VND":
            issue("QS_CURRENCY", source, f"Báo cáo QS dùng {report[field]}, cần đối chiếu bằng VND.")

    reference = {row["item_code"]: row for row in report["items"]}
    for item in items:
        code = item["item_code"]
        row = reference.pop(code, None)
        if row is None:
            issue("QS_MISSING", code, "Báo cáo QS thiếu dòng BOQ này.")
            continue
        if row["unit"] != item["unit"]:
            issue("QS_UNIT", code, f"BOQ dùng {item['unit']}, báo cáo QS ghi {row['unit']}.")
        elif Decimal(row["quantity"]) != Decimal(item["quantity"]):
            issue("QS_QUANTITY", code, f"Đã phân bổ {item['quantity']} {item['unit']}, "
                  f"báo cáo QS ghi {row['quantity']} {row['unit']}.")
        if item["amount_vnd"] is not None and row["amount_vnd"] != item["amount_vnd"]:
            issue("QS_AMOUNT", code, f"Dòng BOQ tính được {item['amount_vnd']} VND, "
                  f"báo cáo QS ghi {row['amount_vnd']} {report['currency']}.")
    for code in sorted(reference):
        issue("QS_EXTRA", code, "Báo cáo QS có mã ngoài BOQ.")
    reported = f"{report['total_vnd']} {report['currency']}"
    row_sum = sum(int(row["amount_vnd"]) for row in report["items"])
    if row_sum != int(report["total_vnd"]):
        issue("QS_SUM", source, f"Cộng các dòng QS được {row_sum} {report['currency']}, "
              f"báo cáo QS ghi tổng {reported}.")
    if total is not None and report["total_vnd"] != total:
        issue("QS_TOTAL", source, f"Tổng BOQ tính được {total} VND, báo cáo QS ghi {reported}.")


def evaluate(boq, lines):
    """Return priced lines and BOQ totals. A partial subtotal never clears a discrepancy."""
    validate(boq)
    output = _lines(lines)
    issues = []

    def issue(code, subject, message):
        issues.append(dict(code=code, subject=subject, message=message))

    source = boq["source"]
    if boq["currency"] != "VND":
        issue("BOQ_CURRENCY", source, f"BOQ dùng {boq['currency']}, chỉ tính đơn giá bằng VND.")
    if boq["price_date"] > boq["data_date"]:
        issue("PRICE_FUTURE", source, f"Ngày báo giá {boq['price_date']} sau ngày chốt {boq['data_date']}.")
    if boq["valid_until"] < boq["data_date"]:
        issue("PRICE_EXPIRED", source, f"Báo giá hết hạn {boq['valid_until']} trước ngày chốt {boq['data_date']}.")
    prices_valid = not issues
    rates = {item["item_code"]: item for item in boq["items"]}
    if not rates:
        issue("BOQ_EMPTY", source, "BOQ chưa có dòng dự toán.")
    groups = {code: [] for code in rates}
    for line in output:
        measure, activity, code = _KEY(line)
        if code not in rates:
            issue("BOQ_UNKNOWN", measure, f"Công việc {activity} dùng mã {code} ngoài BOQ.")
        elif line["unit"] != rates[code]["unit"]:
            issue("BOQ_UNIT", measure, f"Công việc {activity} dùng {line['unit']}, "
                  f"dòng BOQ {code} dùng {rates[code]['unit']}.")
        else:
            groups[code].append(line)

    items = []
    amounts = []
    # Up to 16 integer and 12 fractional quantity digits, multiplied by a 15-digit rate.
    with localcontext(Context(prec=48)):
        for code in sorted(rates):
            group = groups[code]
            rate = rates[code]
            quantity = sum((Decimal(line["quantity"]) for line in group), Decimal(0))
            if not group:
                issue("BOQ_UNUSED", code, "Dòng BOQ chưa có liên kết đúng đơn vị.")
            if rate["unit_price_vnd"] is None:
                issue("PRICE_MISSING", code, "Thiếu đơn giá cho dòng BOQ.")
            price = rate["unit_price_vnd"] if prices_valid else None
            amount = None
            if group and price is not None:
                amount = _apportion(group, quantity, price)
                amounts.append(amount)
            items.append(dict(item_code=code, unit=rate["unit"], quantity=_plain(quantity),
                              unit_price_vnd=price, amount_vnd=None if amount is None else str(amount)))

    subtotal = str(sum(amounts)) if amounts else None
    _reconcile(boq, items, None if issues else subtotal, issue)
    return dict(items=items, lines=output, subtotal_vnd=subtotal,
                total_vnd=None if issues else subtotal, issues=issues)
