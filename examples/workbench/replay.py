"""Shared replay steps. Source contents are always synthetic and local."""
from copy import deepcopy

from examples.workbench import practice, proof
from servers.storage import check


def table(case, name):
    assets = case["assets"]
    source = assets[case["args"]["source_id"]]["sources"][name]
    return assets[source["asset_id"]]["rows"]


def replace(case, name, rows):
    """Replace a whole table in a NEW, in-memory case before it enters a clean project."""
    assets = case["assets"]
    source = assets[case["args"]["source_id"]]["sources"][name]
    asset = assets[source["asset_id"]]
    asset["rows"] = deepcopy(rows)
    source["sha256"] = proof.digest(asset)


def invoke(case):
    return proof.invoke(case["tool"], case)


def run_role(code, stage="revised", **tables):
    case = practice.case(code, stage)
    for key, rows in tables.items():
        replace(case, key, rows)
    return invoke(case)


def one(rows, **keys):
    selected = [row for row in rows if all(row[k] == value for k, value in keys.items())]
    check(len(selected) == 1, "EXPECTED_ONE_ROW_" + "_".join(str(v) for v in keys.values()))
    return selected[0]


def publish(folder, report, tabs):
    """Write to an unused local directory and re-read the synthetic handoff for the recipient."""
    import csv
    from io import BytesIO, StringIO
    import json

    from servers.review_export import cell, _safe_csv, _sheet, _stable_workbook
    from servers.storage import encode
    from servers.workbench_input import _local

    path = _local(folder)
    check(report.get("synthetic") is True and report.get("issued") is False, "SAMPLE_ONLY")
    files = {"report.json": encode(report)}
    try:
        from openpyxl import Workbook, load_workbook
    except ImportError:
        book = None
    else:
        book = Workbook()
        book.remove(book.active)
    expected = {}
    for name, (title, note, records) in tabs.items():
        check(name.isascii() and name.isidentifier() and records, "BAD_TAB")
        keys = list(dict.fromkeys(k for row in records for k in row))
        values = [[cell(r.get(k)) for k in keys] for r in records]
        stream = StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerows([[_safe_csv(v) for v in row] for row in [keys, *values]])
        raw = stream.getvalue().encode("utf-8-sig")
        files[name + ".csv"] = raw
        if book is not None:
            _sheet(book, title, "Mẫu  ·  " + note, keys, values)
            expected[title] = [keys, *values]
    if book is not None:
        files["review.xlsx"] = _stable_workbook(book)
        book.close()
    path.mkdir(parents=True, exist_ok=False)
    for name, raw in files.items():
        with (path / name).open("xb") as stream:
            stream.write(raw)
        check((path / name).read_bytes() == raw, "HANDOFF_BYTES")
    check(json.loads((path / "report.json").read_bytes()) == json.loads(encode(report)), "HANDOFF_JSON")
    for name, (_, _, rows) in tabs.items():
        with (path / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
            saved = list(csv.DictReader(stream))
        for item, row in zip(saved, rows, strict=True):
            for k, value in row.items():
                check(item[k] == ("" if value is None else str(_safe_csv(value))), "HANDOFF_CSV")
    if book is not None:
        copy = load_workbook(BytesIO((path / "review.xlsx").read_bytes()))
        try:
            check(copy.sheetnames == list(expected), "HANDOFF_TABS")
            for title, records in expected.items():
                for i, row in enumerate(records, 4):
                    for j, value in enumerate(row, 1):
                        item = copy[title].cell(i, j)
                        check(item.data_type != "f" and item.value == (None if value == "" else value),
                              "HANDOFF_EXCEL")
        finally:
            copy.close()
