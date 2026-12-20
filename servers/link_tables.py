"""Read and build the offline WBS and BOQ extracts for 4D/5D review."""
from copy import deepcopy
import csv
from datetime import datetime
from io import BytesIO, StringIO
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from servers import planning_lookahead as planning
from servers import tables
from servers.link_cost import _number, _unit


_STAGES = ("before", "after")
_TRACE = ("project", "scope", "source", "revision", "data_date")
_WBS_TRACE = _TRACE + ("calendar_id", "baseline_id")
_BOQ_TRACE = _TRACE + ("price_source", "price_revision", "price_date", "valid_until", "currency", "region")
_ACTIVITY = ("activity_id", "wbs_id", "baseline_start", "baseline_finish", "status",
             "remaining_days", "actual_start", "actual_finish")
_LINK = ("predecessor_id", "relation", "lag_days")
_ITEM = ("item_code", "unit", "unit_price_vnd")
_DATES = {"data_date", "baseline_start", "baseline_finish", "actual_start", "actual_finish",
          "price_date", "valid_until"}
WBS_COLUMNS = ("stage",) + _WBS_TRACE + _ACTIVITY + _LINK
BOQ_COLUMNS = ("stage",) + _BOQ_TRACE + _ITEM
_SHEET_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _contexts(sources, kind, fields):
    planning._fields(sources, "model schedule boq mapping")
    document = sources[kind]
    _require(isinstance(document, dict), f"Expected {kind} source metadata")
    result = {}
    for stage in _STAGES:
        version = document.get(stage)
        _require(isinstance(version, dict), f"Missing {kind} {stage} metadata")
        trace = {field: (document if field in ("project", "scope") else version).get(field)
                 for field in fields}
        for field, value in trace.items():
            (planning._date if field in _DATES else planning._code)(value)
        result[stage] = trace
    return result


def _ordered_cells(data, max_column):
    """Reject coordinates the read-only workbook iterator would silently skip."""
    from defusedxml.ElementTree import iterparse
    from openpyxl.utils.cell import column_index_from_string

    # The shared reader has already checked package bounds and parsed every XML member.
    with ZipFile(BytesIO(data)) as archive:
        for part in archive.namelist():
            if not part.casefold().endswith(".xml"):
                continue
            with archive.open(part) as stream:
                events = iterparse(stream, events=("start", "end"), forbid_dtd=True)
                _, root = next(events)
                if root.tag != _SHEET_NS + "worksheet":
                    continue
                previous_row = 0
                for event, element in events:
                    if event != "end":
                        continue
                    if element.tag == _SHEET_NS + "sheetFormatPr":
                        _require(element.get("zeroHeight", "0") in ("0", "false")
                                 and float(element.get("defaultRowHeight", "1")) > 0
                                 and float(element.get("defaultColWidth", "1")) > 0,
                                 "Hidden default row or column")
                    if element.tag == _SHEET_NS + "col":
                        _require(float(element.get("width", "1")) > 0, "Hidden zero-width column")
                    if element.tag != _SHEET_NS + "row":
                        continue
                    _require(float(element.get("ht", "1")) > 0, "Hidden zero-height row")
                    previous_row += 1
                    _require(element.get("r") == str(previous_row), "Nonconsecutive worksheet row")
                    previous_column = 0
                    for cell in element:
                        coordinate = re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]*)", cell.get("r", ""))
                        _require(cell.tag == _SHEET_NS + "c" and coordinate
                                 and coordinate[2] == str(previous_row), "Incorrect cell coordinate")
                        column = column_index_from_string(coordinate[1])
                        _require(previous_column < column <= max_column,
                                 "Duplicate, out-of-order or excess cell coordinate")
                        previous_column = column
                    element.clear()


def _rows(data, name, columns, trace):
    """Keep raw XLSX types until checking identifier cells and required headers."""
    _require(isinstance(data, bytes) and 0 < len(data) <= tables.MAX_BYTES,
             f"{name} must be a nonempty table within {tables.MAX_BYTES} bytes")
    line = 1
    try:
        source = (tables._xlsx(data) if name == "BOQ"
                  else csv.reader(StringIO(data.decode("utf-8-sig"), newline=""), strict=True))
        header = next(source, ())
        _require(all(isinstance(value, str) for value in header)
                 and len(header) == len(columns) and set(header) == set(columns),
                 "Unexpected or repeated columns")
        if name == "BOQ":
            _ordered_cells(data, len(columns))
        for line, values in enumerate(source, 2):
            _require(line <= tables.MAX_ROWS + 1, "Too many rows")
            if name == "BOQ" and len(values) + 1 == len(header) and header[-1] == "unit_price_vnd":
                # Excel can omit the final cell when the price is still unknown.
                values.append(None)
            _require(len(values) == len(header), "Wrong number of cells")
            row = {}
            for field, value in zip(header, values):
                _require(value is None or isinstance(value, str) or field in _DATES
                         or (field == "unit_price_vnd" and type(value) is int),
                         f"Expected text in {field}")
                row[field] = tables._cell(value)
                _require(not isinstance(value, str) or value == row[field],
                         f"Unexpected surrounding whitespace in {field}")
            stage = row["stage"]
            _require(stage in trace, "Expected stage before or after")
            for field, expected in trace[stage].items():
                _require(row[field] == expected, f"{field} does not match {stage} source metadata")
            yield line, stage, row
    except ValueError as error:
        raise ValueError(f"{name} row {line}: {error}") from error
    except Exception as error:
        # The bounded workbook reader may raise OOXML, ZIP, or dependency errors.
        raise ValueError(f"{name} row {line}: unreadable table or missing XLSX dependency") from error


def _days(value):
    _require(re.fullmatch(r"(?:0|[1-9][0-9]{0,2})", value), "Expected whole working days")
    return planning._integer(int(value), 0, planning._MAX_DURATION)


def _activity(row):
    result = {field: row[field] for field in _ACTIVITY}
    for field in ("activity_id", "wbs_id"):
        planning._code(result[field])
    for field in ("baseline_start", "baseline_finish", "actual_start", "actual_finish"):
        if field.startswith("baseline") or result[field]:
            planning._date(result[field])
        else:
            result[field] = None
    _require(result["status"] in planning._STATES, "Unknown activity status")
    return dict(result, remaining_days=_days(row["remaining_days"]))


def _predecessor(row):
    key, relation, lag = (row[field] for field in _LINK)
    if not key:
        _require(not relation and not lag, "Relation or lag without a predecessor")
        return None
    planning._code(key)
    _require(relation == "FS", "Expected FS relation")
    return dict(activity_id=key, relation=relation, lag_days=_days(lag))


def _activities(data, trace):
    groups = {stage: {} for stage in _STAGES}
    for line, stage, row in _rows(data, "WBS", WBS_COLUMNS, trace):
        try:
            activity = _activity(row)
            pred = _predecessor(row)
            key = activity["activity_id"]
            prior, links = groups[stage].setdefault(key, (activity, {}))
            _require(activity == prior, "Conflicting definitions for one activity")
            pred_key = None if pred is None else pred["activity_id"]
            _require(pred_key not in links and (not links or pred_key is not None and None not in links),
                     "Repeated activity root or predecessor")
            _require(len(links) < planning._MAX_PREDS, "Too many predecessors")
            links[pred_key] = pred
        except ValueError as error:
            raise ValueError(f"WBS row {line}: {error}") from error
    result = {}
    for stage, versions in groups.items():
        _require(0 < len(versions) <= planning._MAX_TASKS, f"Missing or oversized WBS {stage} stage")
        result[stage] = []
        for key, (activity, links) in versions.items():
            predecessors = [pred for pred in links.values() if pred is not None]
            _require(all(pred["activity_id"] in versions for pred in predecessors),
                     f"Unknown predecessor in WBS {stage} activity {key}")
            result[stage].append(dict(activity, predecessors=predecessors))
    return result


def _items(data, trace):
    groups = {stage: {} for stage in _STAGES}
    for line, stage, row in _rows(data, "BOQ", BOQ_COLUMNS, trace):
        try:
            key = planning._code(row["item_code"])
            _unit(row)
            price = row["unit_price_vnd"] or None
            if price is not None:
                _number(price, r"[1-9][0-9]{0,14}")
            _require(key not in groups[stage], "Duplicate item code")
            groups[stage][key] = dict(item_code=key, unit=row["unit"], unit_price_vnd=price)
        except ValueError as error:
            raise ValueError(f"BOQ row {line}: {error}") from error
    for stage, items in groups.items():
        _require(0 < len(items) <= 256, f"Missing or oversized BOQ {stage} stage")
    return {stage: list(items.values()) for stage, items in groups.items()}


def apply_tables(sources, wbs_csv, boq_xlsx):
    """Replace activities and items from matched extracts in a copy of the JSON sources."""
    activities = _activities(wbs_csv, _contexts(sources, "schedule", _WBS_TRACE))
    items = _items(boq_xlsx, _contexts(sources, "boq", _BOQ_TRACE))
    result = deepcopy(sources)
    for stage in _STAGES:
        result["schedule"][stage]["activities"] = activities[stage]
        result["boq"][stage]["items"] = items[stage]
    return result


def _workbook(rows):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        from openpyxl.writer.excel import ExcelWriter
    except ImportError as error:
        raise ValueError("Missing XLSX dependency") from error
    book = Workbook()
    book.properties.creator = "Construction Skills"
    book.properties.created = book.properties.modified = datetime(2000, 1, 1)
    sheet = book.active
    sheet.title = "BOQ"
    sheet.append(BOQ_COLUMNS)
    for row in rows:
        sheet.append([row[field] for field in BOQ_COLUMNS])
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="213D54")
        sheet.column_dimensions[cell.column_letter].width = max(14, len(cell.value) + 4)
    for cells in sheet.iter_rows(min_row=2, min_col=1, max_col=len(BOQ_COLUMNS)):
        for cell in cells:
            cell.number_format = "@"
            if cell.value is not None:
                cell.data_type = "s"
    sheet.freeze_panes = "D2"
    raw, stable = BytesIO(), BytesIO()
    # Workbook.save rewrites the modified time. Use fixed core and ZIP timestamps.
    with ZipFile(raw, "w") as archive:
        ExcelWriter(book, archive).write_data()
    with ZipFile(raw) as source, ZipFile(stable, "w") as target:
        for name in sorted(source.namelist()):
            info = ZipInfo(name)
            info.create_system = 0  # Same bytes on Windows and Linux as the published samples.
            target.writestr(info, source.read(name), compress_type=ZIP_DEFLATED)
    return stable.getvalue()


def build_tables(sources):
    """Build UTF-8 CSV and deterministic XLSX sample bytes from paired JSON extracts."""
    schedule_trace = _contexts(sources, "schedule", _WBS_TRACE)
    boq_trace = _contexts(sources, "boq", _BOQ_TRACE)
    buf = StringIO(newline="")
    writer = csv.DictWriter(buf, WBS_COLUMNS, lineterminator="\r\n")
    writer.writeheader()
    rows = []
    for stage in _STAGES:
        activities = planning._batch(sources["schedule"][stage].get("activities"), planning._MAX_TASKS, 1)
        for activity in activities:
            planning._fields(activity, " ".join(_ACTIVITY + ("predecessors",)))
            cells = {key: activity.get(key) for key in _ACTIVITY}
            links = planning._batch(activity["predecessors"], planning._MAX_PREDS)
            for link in links:
                planning._fields(link, "activity_id relation lag_days")
            for link in links or (None,):
                edge = {} if link is None else dict(predecessor_id=link["activity_id"],
                                                    relation=link["relation"], lag_days=link["lag_days"])
                writer.writerow(dict(stage=stage, **schedule_trace[stage], **cells, **edge))
        for item in planning._batch(sources["boq"][stage].get("items"), 256, 1):
            planning._fields(item, " ".join(_ITEM))
            planning._code(item["item_code"])
            _unit(item)
            if item["unit_price_vnd"] is not None:
                _number(item["unit_price_vnd"], r"[1-9][0-9]{0,14}")
            rows.append(dict(stage=stage, **boq_trace[stage], **item))
    wbs, boq = buf.getvalue().encode("utf-8-sig"), _workbook(rows)
    _require(apply_tables(sources, wbs, boq) == sources, "Table round trip changed the source data")
    return wbs, boq
