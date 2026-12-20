"""Read authorized local tables into a new packet and a reviewable, versioned receipt."""

import csv
from collections import Counter, defaultdict, deque
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
from zipfile import ZipFile

from servers import review_export, tables, workbench_input as single
from servers.storage import MAX_FILE, check, encode


PROFILE = "workbench-manifest-v1"
RECEIPT = "workbench-manifest-evidence-v1"
MAX_TABLES = 24
MAX_ROWS = 6000
MAX_CELLS = 64000
MAX_HISTORY = 64


def _hash(raw):
    return sha256(raw).hexdigest()


def _name(value):
    # File references inside a manifest are explicit, local leaf names only.
    check(single._label(value) and not any(s in value for s in ("/", "\\", ":"))
          and not value.endswith(".") and value not in (".", "..")
          and not re.fullmatch(r"(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", value, re.I),
          "EXPECTED_LOCAL_FILENAME")
    return value


def _sibling(path, root):
    path = Path(path)
    _name(path.name)
    check(".." not in path.parts and path.absolute().parent == root, "OUTSIDE_MANIFEST_FOLDER")
    return single._local(path.absolute())


def _digest(value):
    check(isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value), "BAD_DIGEST")
    return value


def _letters(column):
    letters = ""
    while column:
        column, pos = divmod(column - 1, 26)
        letters = chr(65 + pos) + letters
    return letters


def _preflight(raw):
    """Check every sheet and every part, including cells outside declared dimensions."""
    from defusedxml.ElementTree import iterparse
    with ZipFile(BytesIO(raw)) as book:
        parts = book.infolist()
        check(0 < len(parts) <= 128 and sum(part.file_size for part in parts) <= 24 * 1024**2,
              "WORKBOOK_LIMIT")
        seen, nodes = set(), 0
        for part in parts:
            name = part.filename.casefold()
            check(name not in seen and not name.startswith("/") and ".." not in name.split("/")
                  and "\\" not in name and not part.flag_bits & 1 and name.endswith((".xml", ".rels"))
                  and not name.startswith(("xl/externallinks/", "xl/embeddings/", "xl/macrosheets/",
                                           "xl/activex/", "xl/connections", "xl/querytables/")), "UNSAFE_XLSX_PART")
            seen.add(name)
            row, column = 0, 0
            with book.open(part) as stream:
                for _, node in iterparse(stream, events=("start",), forbid_dtd=True):
                    nodes += 1
                    tag = node.tag.rsplit("}", 1)[-1]
                    check(nodes <= 600000 and tag not in ("f", "formula", "formula1", "formula2", "definedName",
                          "mergeCell", "hyperlink", "externalReference", "oleObject", "calcChain")
                          and node.get("TargetMode", "").casefold() != "external"
                          and "macro" not in node.get("ContentType", "").casefold(), "UNSAFE_WORKBOOK")
                    if tag == "sheet":
                        check(node.get("state", "visible") == "visible", "HIDDEN_WORKSHEET")
                    if tag in ("row", "col"):
                        check(node.get("hidden", "0") in ("0", "false"), "HIDDEN_CELL")
                    if tag == "row":
                        number = int(node.get("r", "0"))
                        check(row < number <= single.MAX_ROWS + 1, "BAD_WORKSHEET_ROW")
                        row, column = number, 0
                    if tag == "c":
                        match = re.fullmatch(r"([A-Z]{1,2})([1-9][0-9]{0,3})", node.get("r", ""))
                        check(match and int(match[2]) == row, "BAD_WORKSHEET_ADDRESS")
                        pos = 0
                        for letter in match[1]:
                            pos = pos * 26 + ord(letter) - 64
                        check(column < pos <= tables.MAX_COLS, "BAD_WORKSHEET_COLUMN")
                        column = pos
                    node.clear()


def _worksheets(raw, requested):
    try:
        from openpyxl import load_workbook
        _preflight(raw)
        book = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
        try:
            check(len(book.sheetnames) == len(book.worksheets) == len(requested)
                  and set(book.sheetnames) == set(requested), "WORKSHEET_MISMATCH")
            sheets = {}
            for sheet in book.worksheets:
                check(sheet.sheet_state == "visible", "HIDDEN_WORKSHEET")
                sheet.reset_dimensions()
                entries, names = [], None
                for index, row in enumerate(sheet.iter_rows(), 1):
                    check(index <= single.MAX_ROWS + 1 and len(row) <= tables.MAX_COLS
                          and all(cell.data_type not in ("f", "e") for cell in row), "BAD_WORKSHEET_ROW")
                    values = [cell.value for cell in row]
                    if index == 1:
                        single._headers(values)
                        names = values
                        continue
                    check(len(values) <= len(names), "COLUMN_MISMATCH")
                    values.extend([None] * (len(names) - len(values)))
                    entries.append((index, dict(zip(names, values))))
                sheets[sheet.title] = entries
            return sheets
        finally:
            book.close()
    except ImportError as exc:
        raise ValueError("XLSX_READER_UNAVAILABLE") from exc
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("INVALID_XLSX") from exc


def _scope(packet, config):
    # Imported controls may carry their scope inside an earlier, fixed schedule result.
    control_scope = None
    for asset in packet["assets"].values():
        check(isinstance(asset, dict), "INVALID_PACKET_ASSET")
        data = asset.get("data") if isinstance(asset.get("data"), dict) else {}
        for origin in (asset, asset.get("scope"), data.get("scope")):
            if not isinstance(origin, dict):
                continue
            if config["tool"] == "progress_quantity_track" and origin is not asset:
                control_scope = origin if control_scope is None else control_scope
                check(origin == control_scope, "INCONSISTENT_CONTROL_SCOPE")
            for field in ("project", "period_start", "as_of"):
                if field in origin:
                    actual = origin[field]
                    if field == "as_of" and isinstance(actual, str):
                        actual = actual.split("T", 1)[0]
                    check(actual == config[field], "PACKET_SCOPE_MISMATCH")


def _config(config, packet, root):
    required = {"profile", "tool", "mode", "project", "period_start", "as_of", "revision", "reason",
                "template_sha256", "required", "tables", "previous"}
    check(isinstance(config, dict) and set(config) == required and config["profile"] == PROFILE,
          "INVALID_MANIFEST")
    check(config["mode"] in ("sample", "project") and all(single._label(config[k]) for k in
          ("project", "revision", "reason", "tool")), "INVALID_MANIFEST_SCOPE")
    check(single._day(config["period_start"]) <= single._day(config["as_of"]), "INVALID_PERIOD")
    check(isinstance(config["tables"], list) and 1 <= len(config["tables"]) <= MAX_TABLES,
          "INVALID_TABLE_COUNT")
    check(isinstance(config["required"], list) and config["required"], "REQUIRED_TABLES_MISSING")
    single._headers(config["required"])
    entries, bindings, files = {}, [], defaultdict(list)
    for table in config["tables"]:
        fields = {"name", "asset", "path", "key", "source", "recipient", "columns", "units", "depends_on"}
        check(isinstance(table, dict) and fields <= table.keys() <= fields | {"day_field", "number_format"}
              and single._label(table["name"]) and single._label(table["recipient"])
              and isinstance(table["source"], dict), "INVALID_TABLE")
        name, info = table["name"], table["source"]
        filename = _name(info.get("name"))
        _digest(info.get("sha256"))
        source = root / filename
        mapping = dict(profile="workbench-input-v1", tool=config["tool"], project=config["project"],
                       as_of=config["as_of"], **{k: table[k] for k in ("asset", "path", "source", "columns", "units")})
        if "number_format" in table:
            mapping["number_format"] = table["number_format"]
        factors, units = single._mapping(mapping, source)
        target = single._destination(packet, mapping)
        path = (table["asset"], *table["path"])
        check(not any(p[:len(path)] == path or path[:len(p)] == p for p in bindings), "OVERLAPPING_TARGETS")
        bindings.append(path)
        asset = packet["assets"][table["asset"]]
        if "table" in asset and table["path"] == ["rows"]:
            check(name == asset["table"], "TARGET_TABLE_MISMATCH")
        cols = {c["target"]: c["type"] for c in table["columns"]}
        check(isinstance(table["key"], list) and table["key"], "MISSING_ROW_KEY")
        single._headers(table["key"])
        check(set(table["key"]) <= cols.keys(), "UNKNOWN_KEY_FIELD")
        if "day_field" in table:
            check(cols.get(table["day_field"]) == "date", "INVALID_DAY_FIELD")
        if config["tool"] == "progress_quantity_track":
            check(all(cols.get(key) == "text" for key in ("TaskUID", "BOQ", "Area")), "EXPECTED_TEXT_KEYS")
            check(cols.get("Unit") == "unit", "EXPECTED_UNIT_COLUMN")
            if "Day" in cols:
                check(table.get("day_field") == "Day", "MISSING_DAY_FIELD")
        files[filename].append(info)
        check(name not in entries, "DUPLICATE_TABLE")
        entries[name] = (table, target, factors, units)
    single._headers(list(entries))
    single._headers(list(files))
    check(set(config["required"]) <= entries.keys(), "REQUIRED_TABLES_MISSING")
    for asset, data in packet["assets"].items():
        if isinstance(data, dict) and "rows" in data and "table" in data and asset in packet["args"].values():
            check((asset, "rows") in bindings, "UNMAPPED_PACKET_TABLE")
    _scope(packet, config)
    for filename, sources in files.items():
        check(len({s["sha256"] for s in sources}) == 1, "CONFLICTING_FILE_DIGEST")
        check(len({s["sheet"] for s in sources}) == len(sources), "REPEATED_SOURCE_TABLE")
    for table, _, _, _ in entries.values():
        links = table["depends_on"]
        check(isinstance(links, list) and len(links) <= MAX_TABLES, "INVALID_DEPENDENCIES")
        for link in links:
            check(isinstance(link, dict) and link.keys() == {"table", "on"} and link["table"] in entries
                  and link["table"] != table["name"] and isinstance(link["on"], list), "INVALID_DEPENDENCY")
            single._headers(link["on"])
            for row in (table, entries[link["table"]][0]):
                check(set(link["on"]) <= {c["target"] for c in row["columns"]}, "UNKNOWN_JOIN_FIELD")
    return entries, files


def _error(exc):
    # Do not echo values, filesystem paths or parser diagnostics that may contain cell contents.
    code = str(exc) if type(exc) is ValueError else ""
    return code if re.fullmatch("[A-Z_][A-Z_0-9]{1,100}", code) else "UNREADABLE_OR_INVALID_INPUT"


def _columns(values, index, sheet):
    return {name: (f"{_letters(pos)}{index}" if sheet else pos)
            for pos, name in enumerate(values, 1)}


def _record(table, index, row, mapped, key):
    info = table["source"]
    return dict(table=table["name"], key=key, source=info["name"], sheet=info["sheet"],
                revision=info["revision"], sha256=info["sha256"], source_row=index,
                cells=_columns(row, index, info["sheet"]), recipient=table["recipient"],
                original={k: single._original(v) for k, v in row.items()}, mapped=mapped)


def _read_all(entries, files, root, config, result):
    size, cells = 0, 0
    sources, records = {}, {}
    for filename, infos in files.items():
        try:
            path = _sibling(root / filename, root)
            raw = single._read(path, tables.MAX_BYTES)
            size += len(raw)
            check(size <= MAX_FILE, "SPLIT_SOURCE_SET")
            check(_hash(raw) == infos[0]["sha256"], "SOURCE_CHANGED")
            sources[filename] = (_worksheets(raw, [i["sheet"] for i in infos])
                                 if path.suffix.lower() == ".xlsx" else raw)
        except (ValueError, OSError) as exc:
            affected = [name for name, (table, *_) in entries.items() if table["source"]["name"] == filename]
            result["errors"].append(dict(error=_error(exc), tables=affected))
            return {}
    for name, (table, target, factors, units) in entries.items():
        info = table["source"]
        raw = sources[info["name"]]
        stream = (raw[info["sheet"]] if info["sheet"] else
                  single._records(raw, Path(info["name"]).suffix.lower(), None))
        stats = dict(name=name, rows=0, invalid_rows=0, replaced_rows=len(target))
        result["tables"].append(stats)
        columns = table["columns"]
        headers = {c["source"] for c in columns}
        mapped_rows = []
        for pos, row in stream:
            result["rows"] += 1
            stats["rows"] += 1
            cells += len(row)
            check(result["rows"] <= MAX_ROWS and cells <= MAX_CELLS, "SPLIT_MANIFEST")
            errors, converted = [], {}
            if row.keys() != headers:
                errors.append(dict(error="COLUMN_MISMATCH"))
            else:
                for col in columns:
                    key = col["source"]
                    try:
                        converted[col["target"]] = single._cell(row[key], col, factors, units,
                                                                table.get("number_format"))
                    except ValueError as exc:
                        issue = dict(error=_error(exc), column=key, cell=_columns(row, pos, info["sheet"])[key])
                        if issue["error"] in single.NUMBER_HINTS:
                            issue["hint"] = single.NUMBER_HINTS[issue["error"]]
                        errors.append(issue)
            if not errors:
                key = [converted[k] for k in table["key"]]
                marker = (name, encode(key))
                if None in key:
                    errors.append(dict(error="EMPTY_ROW_KEY"))
                if marker in records:
                    errors.append(dict(error="DUPLICATE_ROW_KEY", first_row=records[marker]["source_row"]))
                day = converted.get(table.get("day_field"))
                if "day_field" in table and (day is None or not config["period_start"] <= day <= config["as_of"]):
                    errors.append(dict(error="DAY_OUTSIDE_PERIOD", target=table["day_field"]))
                for field in ("project", "period_start", "as_of"):
                    if field in converted and converted[field] != config[field]:
                        errors.append(dict(error="ROW_SCOPE_MISMATCH", target=field))
            if errors:
                stats["invalid_rows"] += 1
                result["invalid_rows"] += 1
                result["errors"].extend(dict(table=name, sheet=info["sheet"], row=pos, **err)
                                        for err in errors[:single.MAX_ERRORS - len(result["errors"])])
                continue
            records[marker] = _record(table, pos, row, converted, key)
            mapped_rows.append(converted)
        check(stats["rows"], "MISSING_INPUT_ROWS")
        target[:] = mapped_rows
    return records


def _layout(config):
    scope = ("tool", "project", "mode", "period_start", "as_of", "template_sha256")
    schema = {t["name"]: {k: t.get(k) for k in ("asset", "path", "key", "depends_on", "day_field")}
              for t in config["tables"]}
    return [config[k] for k in scope], schema


def _previous(config, root):
    ref = config["previous"]
    if ref is None:
        return {}, [], {}
    check(isinstance(ref, dict) and set(ref) == {"name", "sha256"}, "INVALID_PREVIOUS")
    name = _name(ref["name"])
    check(name.endswith(".json.sources.json"), "EXPECTED_PRIOR_RECEIPT")
    raw = single._read(_sibling(root / name, root), MAX_FILE)
    check(_hash(raw) == _digest(ref["sha256"]), "PREVIOUS_CHANGED")
    old = single._json(raw)
    check(old["profile"] == RECEIPT and old["packet"] + ".sources.json" == name
          and _layout(old["manifest"]) == _layout(config), "PREVIOUS_SCOPE_MISMATCH")
    packet = single._read(_sibling(root / _name(old["packet"]), root), MAX_FILE)
    check(_hash(packet) == old["packet_sha256"], "PREVIOUS_PACKET_CHANGED")
    earlier = old["manifest"]
    history = old["history"] + [dict(**ref, revision=earlier["revision"], reason=earlier["reason"],
                                     packet_sha256=old["packet_sha256"])]
    check(len(history) <= MAX_HISTORY and all(x["revision"] != config["revision"] for x in history),
          "REVISION_REUSED_OR_HISTORY_LIMIT")
    specs = {t["name"]: t for t in earlier["tables"]}
    records = {}
    previous = single._json(packet)
    check(isinstance(old["records"], list) and len(old["records"]) <= MAX_ROWS, "INVALID_PRIOR_ROWS")
    for item in old["records"]:
        table = specs[item["table"]]
        key = [item["mapped"][k] for k in table["key"]]
        marker = item["table"], encode(key)
        check(marker not in records and item["key"] == key and item["sha256"] == table["source"]["sha256"]
              and item["revision"] == table["source"]["revision"], "INVALID_PRIOR_ROWS")
        records[marker] = item
    for name, table in specs.items():
        original = single.assignment_tables.previous_rows(previous, table)
        check(encode(original) == encode([r["mapped"] for r in records.values() if r["table"] == name]),
              "PREVIOUS_ROWS_MISMATCH")
    return records, history, specs


def _projection(item, fields):
    values = [item["mapped"][k] for k in fields]
    check(None not in values, "EMPTY_JOIN_FIELD")
    return encode(values)


def _rechecks(before, after, specs, old_specs):
    # Join both versions: a removed row or a changed join key can affect its former consumers.
    direct, causes = {}, {}
    roots = list(after) + [k for k in before if k not in after]
    for key in roots:
        old, new = before.get(key), after.get(key)
        if not old_specs:
            state = "initial"
        elif old is None:
            state = "added"
        elif new is None:
            state = "removed"
        else:
            changed = (encode(old["mapped"]) != encode(new["mapped"])
                       or any(specs[key[0]].get(k) != old_specs[key[0]].get(k)
                              for k in ("columns", "units", "number_format")))
            state = "changed" if changed else "unchanged"
        if state in ("changed", "added", "removed"):
            check(specs[key[0]]["source"]["revision"] != old_specs[key[0]]["source"]["revision"],
                  "CHANGED_TABLE_REQUIRES_NEW_REVISION")
        direct[key] = state
    joins, followers = defaultdict(set), defaultdict(set)
    count = 0
    for dataset in (before, after):
        for key, item in dataset.items():
            for link in specs[key[0]]["depends_on"]:
                fields = tuple(link["on"])
                joins[link["table"]].add(fields)
                followers[link["table"], fields, _projection(item, fields)].add(key)
                count += 1
                check(count <= 100000, "SPLIT_DEPENDENCIES")
    queue = deque(k for k in roots if direct[k] in ("changed", "added", "removed"))
    while queue:
        key = queue.popleft()
        for dataset in (before, after):
            if key not in dataset:
                continue
            for fields in sorted(joins[key[0]]):
                value = _projection(dataset[key], fields)
                for target in sorted(followers.pop((key[0], fields, value), ())):
                    if direct[target] == "unchanged":
                        direct[target] = "dependent"
                        causes[target] = dict(table=key[0], key=dataset[key]["key"], on=list(fields))
                        queue.append(target)
    return direct, causes


_DETAILS = {"initial": "Lần nhập đầu, cần người nhận đối chiếu.",
            "unchanged": "Không có thay đổi ảnh hưởng đến dòng này.",
            "changed": "Giá trị, cách ghép cột hoặc quy tắc đổi đã thay đổi.",
            "added": "Dòng mới, cần đối chiếu với nguồn.",
            "removed": "Dòng có ở lần trước đã vắng mặt, cần xác minh.",
            "dependent": "Dòng nguồn liên quan thay đổi, cần kiểm lại."}


def _compare(config, before, after, old_specs):
    specs = {t["name"]: t for t in config["tables"]}
    states, causes = _rechecks(before, after, specs, old_specs)
    counts, review = Counter(states.values()), []
    for key, state in states.items():
        record = after.get(key) or before[key]
        old = before.get(key) if state in ("changed", "removed") else None
        table = specs[key[0]] if key in after else old_specs[key[0]]
        changed = []
        if state == "changed":
            first, second = old["mapped"], record["mapped"]
            changed = sorted(k for k in first.keys() | second.keys()
                             if k not in first or k not in second or encode(first[k]) != encode(second[k]))
            changed.extend(field for field in ("columns", "units", "number_format")
                           if table.get(field) != old_specs[key[0]].get(field))
        review.append(dict(subject=key[0] + " / " + " / ".join(map(str, record["key"])),
                           rule=state, outcome="info" if state in ("initial", "unchanged") else "warning",
                           detail=_DETAILS[state], cause=causes.get(key), reason=config["reason"],
                           changed_fields=changed,
                           units=table["units"], previous=old["mapped"] if old else None,
                           previous_source=({k: old[k] for k in ("source", "sheet", "sha256", "source_row", "cells")}
                                            if old else None),
                           previous_revision=old["revision"] if old else None,
                           **{k: v for k, v in record.items() if k != "key"}))
    summary = {k: counts[k] for k in _DETAILS}
    summary.update(mode=config["mode"], tool=config["tool"], project=config["project"], revision=config["revision"],
                   period_start=config["period_start"], as_of=config["as_of"], rows=len(after), tables=len(specs),
                   recheck=sum(counts[k] for k in ("added", "removed", "changed", "dependent")))
    return review, summary


def _publish(output, packet, receipt, review):
    """Reserve every output exclusively, write the packet last, and never truncate a prior run."""
    summary, config = receipt["summary"], receipt["manifest"]
    trace = dict(tool=PROFILE, sources=[dict(id=t["source"]["name"] + (" / " + t["source"]["sheet"]
                 if t["source"]["sheet"] else ""), kind=t["name"], sha256=t["source"]["sha256"])
                 for t in config["tables"]])
    files = {"evidence": (".sources.json", encode(receipt)), "summary": (".summary.json", encode(summary)),
             "csv": (".review.csv", review_export.draft_csv(review))}
    book = review_export.draft_workbook(dict(rows=review, summary=summary, trace=trace))
    if book is not None:
        files["xlsx"] = (".review.xlsx", book)
    files["packet"] = ("", packet)
    pending = {}
    for kind, (suffix, contents) in files.items():
        path = single._local(output.with_name(_name(output.name + suffix)))
        check(len(contents) <= MAX_FILE, "SPLIT_MANIFEST_EXPORT")
        check(not path.exists(), "OUTPUT_ALREADY_EXISTS")
        pending[kind] = (path, contents)
    created = []
    try:
        for path, contents in pending.values():
            with path.open("xb") as stream:
                created.append((path, path.stat()))
                stream.write(contents)
    except OSError:
        for path, original in created:
            if path.exists() and not path.is_symlink() and path.stat().st_ino == original.st_ino:
                path.unlink()
        raise
    return {kind: path.name for kind, (path, _) in pending.items()}


def run(packet, manifest, output=None):
    """Validate a self-contained local folder. No review command is executed by this importer."""
    result = dict(valid=False, rows=0, invalid_rows=0, errors=[], written=None, summary=None, tables=[])
    try:
        manifest = single._local(Path(manifest).absolute())
        root = manifest.parent
        packet = _sibling(packet, root)
        check(manifest.suffix.lower() == packet.suffix.lower() == ".json", "EXPECTED_JSON_CONFIGURATION")
        if output is not None:
            output = _sibling(output, root)
            check(output.suffix == ".json", "OUTPUT_REQUIRES_NEW_JSON")
        raw = single._read(manifest, single.MAX_MAP * 4)
        config = single._json(raw)
        template = single._read(packet, MAX_FILE)
        check(isinstance(config, dict) and _hash(template) == _digest(config.get("template_sha256")),
              "TEMPLATE_CHANGED")
        document = single._json(template)
        entries, files = _config(config, document, root)
        header = single.assignment_tables.manifest(document)
        if header is not None:
            check(header["mode"] == config["mode"], "ROLE_MODE_MISMATCH")
        previous, history, old_specs = _previous(config, root)
        current = _read_all(entries, files, root, config, result)
        if result["errors"]:
            return result
        review, summary = _compare(config, previous, current, old_specs)
        for table in config["tables"]:
            single._normalized_format(document, table)
        single.assignment_tables.seal(document, header, config["tables"], config["revision"])
        packet_bytes = encode(document)
        check(len(packet_bytes) <= MAX_FILE, "PACKET_TOO_LARGE")
        result["summary"] = summary
        if output is not None:
            receipt = dict(profile=RECEIPT, packet=output.name, packet_sha256=_hash(packet_bytes),
                           manifest=config, manifest_sha256=_hash(raw), records=list(current.values()),
                           history=history, summary=summary,
                           changes=[r for r in review if r["outcome"] == "warning"])
            result["written"] = _publish(output, packet_bytes, receipt, review)
        result["valid"] = True
    except (ValueError, TypeError, OSError, csv.Error, RecursionError, ArithmeticError,
            KeyError, IndexError, AttributeError) as exc:
        if len(result["errors"]) < single.MAX_ERRORS:
            result["errors"].append(dict(error=_error(exc)))
    return result
