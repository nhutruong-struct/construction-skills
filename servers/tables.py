"""Bounded, read-only workers for flat construction schedules, quantities and sheets."""
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP, localcontext
from heapq import heapify, heappop, heappush
import io
import re
from zipfile import BadZipFile, ZipFile

from servers import table_numbers

MAX_ROWS = 10_000
MAX_BYTES = 8 * 1024**2
MAX_COLS = 32


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _object(value, keys, optional=()):
    _require(isinstance(value, dict) and set(keys) <= value.keys()
             and value.keys() <= set(keys) | set(optional), "Expected fields: " + ", ".join(keys))
    return value


def _text(value):
    _require(isinstance(value, str) and 0 < len(value) <= 128 and value == value.strip()
             and value.isprintable(), "Expected a short non-empty text value")
    return value


def _names(values):
    _require(isinstance(values, list) and 0 < len(values) <= MAX_ROWS, "Expected a list of names")
    result = {_text(v) for v in values}
    _require(len(result) == len(values), "Repeated name in settings")
    return result


def _date(value):
    result = date.fromisoformat(_text(value))
    _require(result.isoformat() == value, "Expected YYYY-MM-DD")
    return result


def _number(value, *, spec=None, canonical=False):
    return table_numbers.parse(value, r"[0-9]{1,18}(?:\.[0-9]{1,8})?", spec=spec, canonical=canonical,
                               error="EXPECTED_PLAIN_DECIMAL · Nhập số không âm có tối đa 18 chữ số nguyên và 8 chữ số lẻ.")


def _minutes(value):
    _require(re.fullmatch(r"[0-9]{1,7}", _text(value)), "Nhập số nguyên không âm, tối đa 7 chữ số.")
    return int(value)


class _TableRow(dict):
    """Keep the physical source row without adding a column to the saved JSON."""
    def __init__(self, fields, values, line, original):
        super().__init__(zip(fields, values, strict=True))
        self.line = line
        self.numbers = {k: v for k, v in zip(fields, original) if type(v) in (int, float)}


def _location(line, column):
    # Up to 32 columns (A through AF), numbered from 1.
    high, low = divmod(column - 1, 26)
    letters = (chr(64 + high) if high else "") + chr(65 + low)
    return f"{letters}{line} (dòng {line}, cột {column})"


def _numeric_cell(row, field, parse=_number, *, spec=None, integer=False):
    try:
        if parse is _number:
            value = row.numbers.get(field, row[field]) if isinstance(row, _TableRow) else row[field]
            number = parse(value, spec=spec, canonical=not isinstance(row, _TableRow))
            if integer:
                if type(value) is float and not value.is_integer():
                    raise ValueError("FRACTIONAL_INTEGER · Đơn giá VND có phần lẻ, cần đối chiếu trước khi tính.")
                _require(str(value).isdigit(), "INTEGER_SEPARATOR_NOT_ALLOWED · Nhập VND liền chữ số.")
            return number
        return parse(row[field])
    except ValueError as exc:
        if not isinstance(row, _TableRow):
            raise
        address = _location(row.line, list(row).index(field) + 1)
        raise ValueError(f"TABLE_NUMBER_INVALID · {address} · {field} · {exc}") from exc


def _finding(subject, rule, detail, outcome="info"):
    return {"subject": subject[:512], "rule": rule, "outcome": outcome, "detail": detail[:512]}


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, datetime):
        _require(value.time() == time(), "Only date cells without times are supported")
        value = value.date().isoformat()
    raw = str(value)
    text = raw.strip()
    _require(len(raw) <= 512 and raw.isprintable() and not text.startswith(("=", "+", "-", "@")),
             "Control character, formula-like text or oversized field")
    return text


def _xlsx(data):
    """Preflight the bounded OOXML package before opening one read-only, visible worksheet."""
    from defusedxml.ElementTree import iterparse
    from openpyxl import load_workbook

    with ZipFile(io.BytesIO(data)) as archive:
        parts = archive.infolist()
        _require(0 < len(parts) <= 128 and sum(p.file_size for p in parts) <= 24 * 1024**2,
                 "Workbook package exceeds limits")
        seen = set()
        nodes = 0
        for part in parts:
            path = part.filename.casefold()
            _require(path not in seen and not path.startswith("/") and "\\" not in path
                     and ".." not in path.split("/") and not part.flag_bits & 1
                     and path.endswith((".xml", ".rels")) and not path.startswith(
                         ("xl/externallinks/", "xl/embeddings/", "xl/macrosheets/")),
                     "Unsupported workbook part")
            seen.add(path)
            with archive.open(part) as stream:
                for _, elem in iterparse(stream, events=("end",), forbid_dtd=True):
                    nodes += 1
                    tag = elem.tag.rsplit("}", 1)[-1]
                    _require(nodes <= 600_000 and tag not in ("f", "definedName", "mergeCell")
                             and elem.get("TargetMode", "").casefold() != "external"
                             and "macroenabled" not in elem.get("ContentType", "").casefold(),
                             "Unsupported workbook size, formulas, merges, macros or external links")
                    if tag in ("row", "col"):
                        _require(elem.get("hidden", "0") in ("0", "false"), "Hidden rows or columns")
                    if tag == "row":
                        _require(1 <= int(elem.get("r", "0")) <= MAX_ROWS + 1, "Row outside table bound")
                    elem.clear()
    book = load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
    try:
        _require(len(book.sheetnames) == len(book.worksheets) == 1, "Expected one worksheet")
        sheet = book.worksheets[0]
        _require(sheet.sheet_state == "visible", "Worksheet must be visible")
        sheet.reset_dimensions()
        for row in sheet.iter_rows():
            _require(len(row) <= MAX_COLS and all(cell.data_type not in ("e", "f") for cell in row),
                     "Invalid worksheet cells")
            yield [cell.value for cell in row]
    finally:
        book.close()


def _table(ctx, key, required, *, aliases=None, allowed=None, fmt=None):
    kind = ctx.kind(key)
    _require(kind in ("csv", "xlsx") and fmt in (None, kind), "Expected a matching CSV or XLSX file")
    data = ctx.read(key)
    _require(0 < len(data) <= MAX_BYTES, "Empty or oversized table")
    rows, fields = [], []
    try:
        source = (_xlsx(data) if kind == "xlsx" else
                  csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True))
        for n, row in enumerate(source):
            _require(n <= MAX_ROWS and len(row) <= MAX_COLS, "Table exceeds row or column limit")
            values = []
            for column, value in enumerate(row, 1):
                try:
                    values.append(_cell(value))
                except ValueError as exc:
                    raise ValueError(f"{_location(n+1, column)} · {exc}") from exc
            if n == 0:
                aliases = {} if aliases is None else aliases
                _require(isinstance(aliases, dict) and set(aliases) <= set(allowed or required),
                         "Unknown alias in column map")
                inverse = {_text(raw): name for name, raw in aliases.items()}
                _require(len(inverse) == len(aliases) and inverse.keys() <= set(values),
                         "Missing or repeated mapped column")
                fields = [inverse.get(_text(v), v) for v in values]
                _require(len(fields) == len(set(fields)) and set(required) <= set(fields),
                         "Duplicate header or missing columns: " + ", ".join(required))
                if allowed is not None:
                    _require(set(fields) <= set(allowed), "Unsupported columns in table")
            elif any(values):
                if kind == "xlsx" and len(values) < len(fields):
                    values.extend([""] * (len(fields) - len(values)))
                _require(len(values) == len(fields), f"Wrong number of cells in row {n + 1}")
                rows.append(_TableRow(fields, values, n + 1, row))
    except (UnicodeError, BadZipFile, csv.Error, ImportError) as error:
        raise ValueError("Unsupported spreadsheet, encoding or missing XLSX dependency") from error
    except ValueError:
        raise
    except Exception as error:
        # OOXML parsing raises a range of zip, SAX, parser and workbook-specific errors.
        raise ValueError("Unreadable spreadsheet") from error
    _require(rows, "No data rows")
    return rows


ACTIVITY = ("activity_id", "wbs_id", "duration_work_min", "calendar_id",
            "predecessor_id", "relation", "lag_work_min")
EXTRA = ("baseline_start", "baseline_finish", "constraint")


def _network(rows):
    _require(isinstance(rows, list) and 0 < len(rows) <= MAX_ROWS, "Invalid schedule size")
    tasks, links, warnings = {}, defaultdict(dict), []
    warned_constraints = set()
    for row in rows:
        _object(row, ACTIVITY, EXTRA)
        _require(all(isinstance(v, str) for v in row.values()), "Invalid activity values")
        key = _text(row["activity_id"])
        start, end = row.get("baseline_start"), row.get("baseline_finish")
        if start or end:
            _require(start and end and _date(start) <= _date(end), "Invalid baseline dates")
        definition = (_numeric_cell(row, "duration_work_min", _minutes), _text(row["calendar_id"]),
                      _text(row["wbs_id"]), start, end, row.get("constraint"))
        if key in tasks:
            _require(tasks[key] == definition and links[key] and row["predecessor_id"],
                     "Conflicting activity definition or repeated root")
        tasks[key] = definition
        if row.get("constraint") and key not in warned_constraints:
            warned_constraints.add(key)
            warnings.append(_finding(key, "constraint", "Constraints are not supported", "warning"))
        pred = row["predecessor_id"]
        if pred:
            _text(pred)
            _require(pred not in links[key], "Duplicate predecessor")
            links[key][pred] = _numeric_cell(row, "lag_work_min", _minutes)
            if row["relation"] != "FS":
                warnings.append(_finding(key, "relation", "Only finish-to-start is supported", "warning"))
        else:
            _require(not row["relation"] and not row["lag_work_min"], "Link without predecessor")
    if len({t[1] for t in tasks.values()}) != 1:
        warnings.append(_finding("calendar", "mixed", "Only one work calendar is supported", "warning"))
    for predecessors in links.values():
        _require(predecessors.keys() <= tasks.keys(), "Unknown predecessor")
    return tasks, links, warnings


def _import(args, ctx):
    _require(args["format"] in ("csv", "xlsx"), "Export the schedule as CSV or XLSX first")
    mapping = _object(ctx.json(args["mapping_id"]), ["columns"])
    _require(isinstance(mapping["columns"], dict), "Invalid schedule column mapping")
    rows = _table(ctx, args["source_id"], ACTIVITY, aliases=mapping["columns"],
                  allowed=ACTIVITY + EXTRA, fmt=args["format"])
    tasks, _, notes = _network(rows)
    artifact = {"type": "schedule-v1", "rows": rows}
    return {"schedule_id": ctx.put("json", artifact), "activities": len(tasks),
            "warnings": len(notes), "report_id": ctx.report(notes)}


def _work_clock(config, data_date, finish):
    """Map offsets in working minutes to a local single-shift calendar."""
    _object(config, ["calendar_id", "weekdays", "holidays", "start", "minutes", "utc_offset"])
    day = _date(data_date)
    weekdays, holidays = config["weekdays"], config["holidays"]
    _require(isinstance(weekdays, list) and 0 < len(weekdays) <= 7
             and all(type(i) is int and 1 <= i <= 7 for i in weekdays)
             and len(set(weekdays)) == len(weekdays), "Invalid ISO weekdays")
    _require(isinstance(holidays, list) and len(holidays) <= 1000, "Invalid holidays")
    holidays = {_date(v) for v in holidays}
    start, minutes, offset = config["start"], config["minutes"], config["utc_offset"]
    _require(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", _text(start))
             and re.fullmatch(r"[+-](?:0\d|1[0-3]):[0-5]\d|[+-]14:00", _text(offset)),
             "Expected HH:MM and a fixed UTC offset")
    clock = time.fromisoformat(start + offset)
    _require(type(minutes) is int and 0 < minutes <= 1440 - 60 * clock.hour - clock.minute,
             "Work shift must fit in one day")
    starts = []
    for _ in range(3660):
        if day.isoweekday() in weekdays and day not in holidays:
            starts.append(datetime.combine(day, clock))
            if len(starts) * minutes >= finish:
                break
        day += timedelta(days=1)
    else:
        raise ValueError("Schedule exceeds 3660 calendar days")

    def stamp(value, end=False):
        index, delta = divmod(value, minutes)
        if value and not delta and (end or index == len(starts)):
            index, delta = index - 1, minutes
        return (starts[index] + timedelta(minutes=delta)).isoformat()

    return stamp


def _cpm(args, ctx):
    artifact = _object(ctx.json(args["schedule_id"]), ["type", "rows"])
    _require(artifact["type"] == "schedule-v1", "Expected a normalized schedule")
    tasks, links, warnings = _network(artifact["rows"])
    _require(not warnings, "Resolve unsupported logic, constraints or calendars before CPM")
    calendar = ctx.json(args["calendar_id"])
    _require(isinstance(calendar, dict) and calendar.get("calendar_id") == next(iter(tasks.values()))[1],
             "Wrong work calendar")
    outgoing = defaultdict(list)
    indegree = {k: len(links[k]) for k in tasks}
    for key, preds in links.items():
        for pred in preds:
            outgoing[pred].append(key)
    ready = [k for k in tasks if not indegree[k]]
    heapify(ready)
    early, late = {}, {}
    while ready:
        key = heappop(ready)
        early[key] = max((early[p] + tasks[p][0] + lag for p, lag in links[key].items()), default=0)
        for child in outgoing[key]:
            indegree[child] -= 1
            if not indegree[child]:
                heappush(ready, child)
    _require(len(early) == len(tasks), "Cyclic schedule logic")
    finish = max(early[k] + tasks[k][0] for k in tasks)
    for key in reversed(early):
        late[key] = min((late[c] - links[c][key] for c in outgoing[key]), default=finish) - tasks[key][0]
    stamp = _work_clock(calendar, args["data_date"], finish)
    findings, floats = [], []
    for key, es in early.items():
        duration, ls = tasks[key][0], late[key]
        floats.append(ls - es)
        detail = (f"ES={stamp(es, not duration)} EF={stamp(es + duration, True)} "
                  f"LS={stamp(ls, not duration)} LF={stamp(ls + duration, True)} float_min={ls - es}")
        findings.append(_finding(key, "critical" if es == ls else "dates", detail))
        if es == ls:
            for pred, lag in links[key].items():
                if early[pred] == late[pred] and early[pred] + tasks[pred][0] + lag == es:
                    findings.append(_finding(key, "critical_link", f"predecessor={pred} lag_min={lag}"))
    return {"finish": stamp(finish, True), "critical_count": floats.count(0),
            "min_float_min": min(floats), "report_id": ctx.report(findings)}


MEASURE = ("source_id", "element_ref", "measure", "quantity", "unit")
GROUP = ("item_code", "wbs_id", "rate_code", "unit")
RATES = ("rate_code", "unit", "currency", "price", "region", "as_of")


_EXACT_FORMAT = {"decimal": ".", "thousands": None}


def _put_normalized(ctx, document):
    """Keep normalization provenance in the store, never on a copyable JSON field."""
    options = {"normalized": True} if hasattr(ctx, "is_normalized") else {}
    return ctx.put("json", document, **options)


def _data(ctx, key, expected):
    artifact = _object(ctx.json(key), ["type", "rows", "pending"], ["number_format", "quantity_number_format"])
    normalized = hasattr(ctx, "is_normalized") and ctx.is_normalized(key)
    _require(not ("number_format" in artifact and "quantity_number_format" in artifact),
             "CONFLICTING_NUMBER_FORMAT")
    legacy = table_numbers.number_format(artifact)
    spec = legacy or table_numbers.number_format(artifact, "quantity_number_format")
    pending, rows = artifact["pending"], artifact["rows"]
    _require(artifact["type"] == expected and type(pending) is int and pending >= 0
             and isinstance(rows, list) and 0 < len(rows) + pending <= MAX_ROWS,
             "Expected bounded " + expected + " data")
    # Recheck externally supplied JSON, even if its type matches a Hub artifact.
    for i, row in enumerate(rows, 1):
        _require(isinstance(row, dict), "Expected a quantity row")
        value = row.get("quantity")
        location = f"dòng {i}, cột quantity"
        if not normalized:
            try:
                table_numbers.guard_quantity_leading_zero(value, location)
            except ValueError as exc:
                raise ValueError(f"TABLE_NUMBER_INVALID · {exc}") from exc
        try:
            # Older Hub exports always included this dot declaration. An
            # imported copy needs fresh confirmation for possible thousands.
            if (not normalized and legacy == _EXACT_FORMAT and isinstance(value, str)
                    and re.fullmatch(r"[1-9][0-9]{0,2}\.[0-9]{3}", value)):
                raise ValueError("AMBIGUOUS_DECIMAL_SEPARATOR")
            row["quantity"] = format(_number(value, spec=spec, canonical=normalized), "f")
        except ValueError as exc:
            hint = ""
            if str(exc) == "AMBIGUOUS_DECIMAL_SEPARATOR":
                change = ("thay number_format bằng quantity_number_format" if legacy
                          else "thêm quantity_number_format")
                hint = (" · Giữ nguyên bản trong kho. Kiểm nguồn rồi chạy lại từ qto_extract "
                        f"hoặc {change} trên bản sao và nhập bằng mã mới.")
            raise ValueError(f"TABLE_NUMBER_INVALID · {location} · {exc}{hint}") from exc
    return rows, pending


def _extract(args, ctx):
    measurement = _object(ctx.json(args["measurement_id"]), ["measures"], ["number_format"])
    spec = table_numbers.number_format(measurement)
    rules = measurement["measures"]
    _require(isinstance(rules, dict) and 0 < len(rules) <= MAX_ROWS, "Missing measurement rules")
    units = {_text(k): _text(v) for k, v in rules.items()}
    sources = _names(_object(ctx.json(args["scope_id"]), ["source_ids"])["source_ids"])
    rows = _table(ctx, args["snapshot_id"], MEASURE)
    measured, notes, seen = [], [], set()
    for row in rows:
        if _text(row["source_id"]) not in sources:
            continue
        ref = tuple(_text(row[k]) for k in MEASURE[:3])
        _require(ref not in seen, "Duplicate source/element/measure")
        seen.add(ref)
        subject = "/".join(ref)
        if units.get(row["measure"]) != row["unit"] or not row["quantity"]:
            notes.append(_finding(subject, "missing_measure", "Missing value or mismatched measurement rule", "unknown"))
            continue
        row["quantity"] = format(_numeric_cell(row, "quantity", spec=spec), "f")
        measured.append({key: row[key] for key in MEASURE})
        notes.append(_finding(subject, "measured", f'{row["quantity"]} {row["unit"]}', "pass"))
    _require(sources == {k[0] for k in seen}, "Requested source missing from snapshot")
    pending = len(notes) - len(measured)
    artifact = {"type": "takeoff-v1", "rows": measured, "pending": pending}
    return {"takeoff_id": _put_normalized(ctx, artifact), "measured": len(measured),
            "unresolved": pending, "report_id": ctx.report(notes)}


def _group(rows, spec=None):
    totals, seen = defaultdict(Decimal), set()
    for row in rows:
        key = tuple(_text(row[k]) for k in GROUP)
        ref = tuple(_text(row[k]) for k in MEASURE[:3])
        _require(ref not in seen, "Duplicate BOQ contribution")
        seen.add(ref)
        totals[key] += _numeric_cell(row, "quantity", spec=spec)
    return [dict(zip(GROUP, k), quantity=format(q, "f")) for k, q in sorted(totals.items())]


def _map(args, ctx):
    rows, pending = _data(ctx, args["takeoff_id"], "takeoff-v1")
    mapping = defaultdict(list)
    for row in _table(ctx, args["mapping_id"], ("measure",) + GROUP):
        mapping[_text(row["measure"]), _text(row["unit"])].append({k: _text(row[k]) for k in GROUP})
    mapped, notes = [], []
    for row in rows:
        _object(row, MEASURE)
        source, element, measure, _, unit = (_text(row[k]) for k in MEASURE)
        options = mapping[measure, unit]
        subject = "/".join([source, element, measure])
        if len(options) != 1:
            notes.append(_finding(subject, "mapping", f"Found {len(options)} mappings", "unknown"))
        else:
            mapped.append({**row, **options[0]})
            notes.append(_finding(subject, "mapped", f'{options[0]["item_code"]} / {options[0]["wbs_id"]}', "pass"))
    if pending:
        notes.append(_finding("takeoff", "incomplete", f"{pending} unresolved upstream measurements", "unknown"))
    missing = pending + len(rows) - len(mapped)
    groups = _group(mapped)
    for group in groups:
        notes.append(_finding(group["item_code"], "quantity",
                              f'{group["wbs_id"]} / {group["rate_code"]}: {group["quantity"]} {group["unit"]}'))
    # Preserve individual contributions. Re-aggregate deterministically before pricing.
    result = {"type": "boq-v1", "rows": mapped, "pending": missing}
    return {"boq_id": _put_normalized(ctx, result), "items": len(groups),
            "unmapped": missing, "report_id": ctx.report(notes)}


def _money(amount):
    _require(abs(amount) < 10**18, "Amount exceeds output precision")
    return format(amount, "f")


def _price(row, places, adjustment=Decimal(1)):
    # Computed decimal strings in estimate-v1 have a fixed dot, independent of the source locale.
    amount = (_number(row["quantity"], canonical=True) * _number(row["price"], canonical=True)
              * _number(row["factor"], canonical=True) * adjustment)
    return amount.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _estimate(args, ctx):
    policy = _object(ctx.json(args["policy_id"]), ["region", "round_places"],
                     ["boq_number_format", "rates_number_format"])
    boq_spec = table_numbers.number_format(policy, "boq_number_format")
    rate_spec = table_numbers.number_format(policy, "rates_number_format")
    region, places = _text(policy["region"]), policy["round_places"]
    _require(type(places) is int and 0 <= places <= 8, "Invalid decimal places")
    norms = _object(ctx.json(args["norms_id"]), ["factors"], ["number_format"])
    factor_spec = table_numbers.number_format(norms)
    _require(isinstance(norms["factors"], dict), "Thiếu bảng hệ số định mức.")
    factors = {}
    for key, value in norms["factors"].items():
        _text(key)
        try:
            factor = _number(value, spec=factor_spec)
            _require(factor > 0, "Hệ số định mức phải lớn hơn 0.")
        except ValueError as exc:
            raise ValueError(f"TABLE_NUMBER_INVALID · factors.{key} · {exc}") from exc
        factors[key] = format(factor, "f")
    cutoff, currency = _date(args["as_of"]), _text(args["currency"])
    if ctx.kind(args["boq_id"]) == "json":
        _require(boq_spec is None, "BOQ_ARTIFACT_ALREADY_NORMALIZED")
        rows, missing = _data(ctx, args["boq_id"], "boq-v1")
    else:
        rows, missing = _table(ctx, args["boq_id"], MEASURE + GROUP[:3]), 0
    rates = defaultdict(dict)
    for rate in _table(ctx, args["rates_id"], RATES):
        code, unit, cur, price, location, valid = (_text(rate[k]) for k in RATES)
        valid = _date(valid)
        whole_vnd = cur == "VND" and rate_spec is None
        price = format(_numeric_cell(rate, "price", spec=rate_spec, integer=whole_vnd), "f")
        if (cur, location) == (currency, region) and valid <= cutoff:
            book = rates[code, unit]
            book[valid] = price if valid not in book else None
    total, notes, items = Decimal(0), [], []
    if missing:
        notes.append(_finding("boq", "incomplete", f"{missing} unresolved contributions", "unknown"))
    for row in _group(rows, boq_spec):
        code = row["rate_code"]
        offers = rates[code, row["unit"]]
        price = offers[max(offers)] if offers else None
        detail = f'{row["wbs_id"]} / {code} / {row["unit"]}'
        if price is None or code not in factors:
            notes.append(_finding(row["item_code"], "unpriced", detail + " missing rate, factor or ambiguous rate", "unknown"))
            missing += 1
            continue
        row.update(price=price, factor=factors[code], rate_date=max(offers).isoformat())
        amount = _price(row, places)
        row["amount"] = _money(amount)
        total += amount
        items.append(row)
        notes.append(_finding(row["item_code"], "amount", f'{detail} = {row["amount"]} {currency}', "pass"))
    result = {"total": None if missing else _money(total), "unpriced": missing, "currency": currency}
    estimate = {**result, "type": "estimate-v1", "rows": items, "places": places,
                "as_of": args["as_of"], "region": region}
    return {**result, "estimate_id": _put_normalized(ctx, estimate), "report_id": ctx.report(notes)}


ITEM = GROUP + ("quantity", "price", "factor", "rate_date", "amount")


def _complete(ctx, key):
    result = _object(ctx.json(key), ["type", "rows", "places", "currency", "total", "unpriced", "as_of", "region"],
                     ["number_format"])
    normalized = hasattr(ctx, "is_normalized") and ctx.is_normalized(key)
    spec = table_numbers.number_format(result)
    items, places = result["rows"], result["places"]
    _require(result["type"] == "estimate-v1" and result["unpriced"] == 0
             and isinstance(items, list) and 0 < len(items) <= MAX_ROWS
             and type(places) is int and 0 <= places <= 8
             and re.fullmatch("[A-Z]{3}", _text(result["currency"])), "Expected a complete estimate")
    total = Decimal(0)
    for index, row in enumerate(items, 1):
        _object(row, ITEM)
        _require(all(_text(v) for v in row.values()) and _date(row["rate_date"]) <= _date(result["as_of"]),
                 "Invalid priced item")
        if not normalized:
            for field in ("quantity", "price", "factor", "amount"):
                try:
                    row[field] = format(_number(row[field], spec=spec), "f")
                except ValueError as exc:
                    raise ValueError(f"TABLE_NUMBER_INVALID · dòng {index}, cột {field} · {exc}") from exc
        amount = _price(row, places)
        _require(_number(row["amount"], canonical=True) == amount, "Inconsistent priced item")
        total += amount
    try:
        reported = _number(result["total"], spec=spec, canonical=normalized)
    except ValueError as exc:
        raise ValueError(f"TABLE_NUMBER_INVALID · total · {exc}") from exc
    _require(total == reported, "Inconsistent estimate total")
    result["total"] = format(reported, "f")
    return result


def _sensitivity(args, ctx):
    estimate = _complete(ctx, args["estimate_id"])
    code, pct = args["material_id"], args["delta_pct"]
    _require(type(pct) in (int, float) and -100 <= pct <= 1000, "Invalid percentage")
    adjustment = 1 + Decimal(str(pct)) / 100
    delta, reports, items = Decimal(0), [], []
    for item in estimate["rows"]:
        if item["rate_code"] == code:
            value = _price(item, estimate["places"], adjustment)
            diff = value - _number(item["amount"], canonical=True)
            delta += diff
            reports.append(_finding(item["item_code"], "rate_delta", f'{code} {item["wbs_id"]} = {_money(diff)}'))
            item = {**item, "amount": _money(value)}
        items.append(item)
    _require(reports, "No matching rate_code in estimate")
    result = {"delta": _money(delta), "currency": estimate["currency"]}
    scenario = {**result, **args, "rows": items, "total": _money(_number(estimate["total"], canonical=True) + delta)}
    return {**result, "scenario_id": ctx.put("json", scenario), "report_id": ctx.report(reports)}


def _report(args, ctx):
    _require(args["format"] == "csv", "Only CSV cost reports are supported")
    estimate = _complete(ctx, args["estimate_id"])
    columns = _object(ctx.json(args["template_id"]), ["columns"])["columns"]
    _require(_names(columns) == set(ITEM) | {"currency", "region", "as_of"}, "Invalid cost report columns")
    buf = io.StringIO(newline="")
    writer = csv.writer(buf)
    writer.writerow(columns)
    for item in estimate["rows"]:
        data = {**item, **{k: estimate[k] for k in ("currency", "region", "as_of")}}
        writer.writerow([_cell(_text(data[k])) for k in columns])
    payload = buf.getvalue().encode("utf-8-sig")
    _require(len(payload) <= MAX_BYTES, "Cost report exceeds file limit")
    note = _finding("boq", "total", f'{estimate["total"]} {estimate["currency"]}')
    return {"artifact_id": ctx.put("csv", payload), "report_id": ctx.report([note])}


SHEET = ("sheet_no", "title", "revision")
CHECKS = ("title_block", "viewport_inside", "missing_tags")


def _sheets(ctx, key, mapping):
    _require(isinstance(mapping, dict), "Invalid drawing column mapping")
    rows = _table(ctx, key, SHEET, aliases=mapping, allowed=SHEET + CHECKS)
    revisions = defaultdict(set)
    counts = Counter()
    for row in rows:
        number = _text(row["sheet_no"]).casefold()
        revisions[number].add(row["revision"])
        counts[number] += 1
    duplicates = {k: "revision_conflict" if len(revisions[k]) > 1 else "duplicate"
                  for k, n in counts.items() if n > 1}
    return rows, duplicates


def _register(args, ctx):
    mapping = _object(ctx.json(args["template_id"]), ["columns"])["columns"]
    rows, duplicates = _sheets(ctx, args["manifest_id"], mapping)
    notes = [_finding(number, rule, "Number appears more than once", "fail")
             for number, rule in duplicates.items()]
    return {"register_id": ctx.put("json", rows), "sheets": len(rows),
            "duplicates": len(duplicates), "report_id": ctx.report(notes)}


def _preflight(args, ctx):
    cfg = _object(ctx.json(args["checklist_id"]), ["title_blocks"], ["columns"])
    title_blocks = _names(cfg["title_blocks"])
    rows, duplicates = _sheets(ctx, args["manifest_id"], cfg.get("columns", {}))
    _require(len(rows) <= 5000, "Split preflight into scopes of at most 5000 sheets")
    notes = [_finding(k, error, "Repeated sheet number", "fail") for k, error in duplicates.items()]
    for row in rows:
        sheet = row["sheet_no"]
        failures = [k for k in ("title", "revision") if not row[k]]
        unknown = [k for k in CHECKS if not row.get(k)]
        if row.get("title_block") and row["title_block"] not in title_blocks:
            failures.append("title_block")
        if row.get("viewport_inside"):
            _require(row["viewport_inside"] in ("yes", "no"), "Expected viewport_inside yes or no")
            if row["viewport_inside"] == "no":
                failures.append("viewport_inside")
        if failures:
            notes.append(_finding(sheet, "preflight", "Check " + ", ".join(failures), "fail"))
        if unknown:
            notes.append(_finding(sheet, "no_evidence", "Skipped " + ", ".join(unknown), "unknown"))
        if row.get("missing_tags") and _numeric_cell(row, "missing_tags", _minutes):
            notes.append(_finding(sheet, "tags", f'Missing tags: {row["missing_tags"]}', "warning"))
    counts = Counter(r["outcome"] for r in notes)
    return {"blockers": counts["fail"], "warnings": counts["warning"],
            "skipped": counts["unknown"], "report_id": ctx.report(notes)}


DELIVERY_FIELDS = ("filename", "revision", "state", "suitability", "discipline", "loin", "owner")
ASSIGNMENT_FIELDS = ("discipline", "loin", "owner")


def delivery_review(cfg, assignments, rows):
    """Use the same BEP and responsibility checks for both delivery workflows."""
    cfg = _object(cfg, ["prefix", "states", "revisions"])
    prefix, revisions = _text(cfg["prefix"]), _names(cfg["revisions"])
    _require(isinstance(cfg["states"], dict) and cfg["states"], "Missing state definitions")
    states = {_text(k): _names(v) for k, v in cfg["states"].items()}
    matrix = {}
    for row in assignments:
        key = _text(row["discipline"]), _text(row["loin"])
        _require(key not in matrix, "Duplicate assignment in responsibility matrix")
        matrix[key] = _text(row["owner"])
    fields = DELIVERY_FIELDS
    filenames = Counter(r["filename"].casefold() for r in rows)
    notes, violations, unassigned = [], 0, 0
    for index, row in enumerate(rows, 2):
        name, rev, state, suit, discipline, loin, owner = (row[f] for f in fields)
        subject = name or f"row-{index}"
        errors = []
        if (not discipline or filenames[name.casefold()] > 1 or not re.fullmatch(
                re.escape(f"{prefix}-{discipline}-") + r"[A-Za-z0-9_-]+\.[A-Za-z0-9]+", name)):
            errors.append("name")
        if rev not in revisions:
            errors.append("revision")
        if not suit or suit not in states.get(state, set()):
            errors.append("state/suitability")
        if not owner or (discipline, loin) not in matrix:
            unassigned += 1
            notes.append(_finding(subject, "owner", "Missing owner or discipline/LOIN assignment", "unknown"))
        elif matrix[discipline, loin] != owner:
            errors.append("owner")
        if errors:
            violations += 1
            notes.append(_finding(subject, "bep", "Check " + ", ".join(errors), "fail"))
    return violations, unassigned, notes


def _delivery(args, ctx):
    violations, unassigned, notes = delivery_review(
        ctx.json(args["bep_id"]), _table(ctx, args["matrix_id"], ASSIGNMENT_FIELDS),
        _table(ctx, args["manifest_id"], DELIVERY_FIELDS))
    return {"violations": violations, "unassigned": unassigned, "report_id": ctx.report(notes)}


_HANDLERS = {
    "schedule_import": _import, "schedule_cpm": _cpm,
    "qto_extract": _extract, "qto_map_boq": _map, "cost_estimate": _estimate,
    "cost_sensitivity": _sensitivity, "cost_report": _report, "docs_build_register": _register,
    "docs_preflight": _preflight, "cde_check_delivery": _delivery,
}
TOOLS = set(_HANDLERS)


def run(name, args, ctx):
    """The hub validates the public input/output schemas. Validate file contents here."""
    _require(name in TOOLS and isinstance(args, dict), "Unknown table operation or invalid arguments")
    try:
        with localcontext() as precision:
            precision.prec = 96
            return _HANDLERS[name](args, ctx)
    except (ArithmeticError, KeyError, TypeError, RecursionError) as error:
        raise ValueError("Invalid table settings or numeric range") from error
