"""Build fictional weekly progress files for the manifest importer, without running the review."""

import argparse
import csv
from copy import deepcopy
from hashlib import sha256
from io import StringIO
from pathlib import Path

from examples.workbench import pc, trial
from servers import review_export, workbench_input as single, workbench_manifest as batch
from servers.storage import check, encode


TOOL = "progress_quantity_track"
WORK = ["TaskUID", "BOQ", "Area", "Unit"]
DAILY = [*WORK, "Day"]
TABLES = {"pc-boq": (WORK, ["Approved"], "QS", []),
          "pc-plan": ([*DAILY, "Shift"], ["Planned"], "Kỹ sư kế hoạch", [dict(table="Quantities", on=WORK)]),
          "pc-diary": (["Ticket"], ["Gross", "Rework"], "Kỹ sư thi công",
                       [dict(table="PlanByDay", on=[*DAILY, "Shift"])]),
          "pc-qa": (["Record"], ["Accepted"], "QA/QC", [dict(table="Progress", on=DAILY)])}


def _source(rows, numeric):
    values = []
    for row in rows:
        source = dict(row, Unit="mm²")
        for field in numeric:
            source[field] *= 1_000_000
        values.append(source)
    return values


def _csv(values):
    text = StringIO(newline="")
    writer = csv.DictWriter(text, fieldnames=list(values[0]))
    writer.writeheader()
    writer.writerows(values)
    return text.getvalue().encode("utf-8-sig")


def _bundle(directory, fmt, previous):
    check(fmt in ("csv", "json", "xlsx"), "UNKNOWN_DEMO_FORMAT")
    packet = trial.packet(TOOL, pc.cases()[TOOL])
    original = encode(packet)
    revision = "B" if previous else "A"
    config = dict(profile=batch.PROFILE, tool=TOOL, mode="sample", project=pc.SCOPE["project"],
                  period_start=pc.SCOPE["period_start"], as_of=pc.SCOPE["as_of"], revision=revision,
                  reason="Sửa T24 theo phiếu tổ giao lại" if previous else "Nhập hồ sơ giả định tuần 30",
                  template_sha256=sha256(original).hexdigest(), required=[], tables=[], previous=previous)
    files = {}
    if fmt == "xlsx":
        try:
            from openpyxl import Workbook
        except ImportError as exc:
            raise ValueError("XLSX_READER_UNAVAILABLE") from exc
        book = Workbook()
        book.remove(book.active)
    for asset, (keys, numbers, recipient, links) in TABLES.items():
        data = packet["assets"][asset]
        rows = deepcopy(data["rows"])
        name = data["table"]
        if previous and asset == "pc-diary":
            rows[-1].update(Gross=145, Rework=5, Revision="B")
        values = _source(rows, numbers)
        path = (f"week-{revision}.xlsx" if fmt == "xlsx" else f"{asset}-{revision}.{fmt}")
        info = dict(name=path, revision=revision if asset == "pc-diary" else "A", authorized=True,
                    sheet=name if fmt == "xlsx" else None)
        cols = [dict(source=k, target=k, type="number" if k in numbers else
                     "unit" if k == "Unit" else "date" if k == "Day" else "text") for k in rows[0]]
        unit = {"column": "Unit", "from": "mm²", "to": "m²", "rule": "mm2_to_m2", "fields": numbers}
        table = dict(name=name, asset=asset, path=["rows"], key=keys, source=info,
                     recipient=recipient, columns=cols, units=[unit], depends_on=links)
        if "Day" in rows[0]:
            table["day_field"] = "Day"
        config["tables"].append(table)
        config["required"].append(name)
        if fmt == "xlsx":
            sheet = book.create_sheet(name)
            sheet.append(list(values[0]))
            for row in values:
                sheet.append(list(row.values()))
        else:
            files[path] = _csv(values) if fmt == "csv" else encode(values)
    if fmt == "xlsx":
        try:
            files[path] = review_export._stable_workbook(book)
        finally:
            book.close()
    for table in config["tables"]:
        info = table["source"]
        info["sha256"] = sha256(files[info["name"]]).hexdigest()
    if not previous:
        files["packet.json"] = original
    else:
        check(single._read(single._local(directory / "packet.json"), batch.MAX_FILE) == original,
              "DEMO_TEMPLATE_CHANGED")
    manifest = "manifest-B.json" if previous else "manifest.json"
    files[manifest] = encode(config)
    check(not any(single._local(directory / name).exists() for name in files), "OUTPUT_ALREADY_EXISTS")
    for name, contents in files.items():
        with (directory / name).open("xb") as stream:
            stream.write(contents)
    return dict(packet=directory / "packet.json", manifest=directory / manifest)


def build(directory, fmt="csv"):
    directory = single._local(Path(directory).absolute())
    directory.mkdir(parents=True, exist_ok=False)
    return _bundle(directory, fmt, None)


def revise(directory, previous):
    directory = single._local(Path(directory).absolute())
    path = batch._sibling(previous, directory)
    raw = single._read(path, batch.MAX_FILE)
    receipt = single._json(raw)
    config = receipt["manifest"]
    check(receipt["profile"] == batch.RECEIPT and config["mode"] == "sample" and config["tool"] == TOOL
          and config["revision"] == "A" and config["project"] == pc.SCOPE["project"], "EXPECTED_DEMO_RECEIPT")
    fmt = Path(config["tables"][0]["source"]["name"]).suffix[1:]
    return _bundle(directory, fmt, dict(name=path.name, sha256=sha256(raw).hexdigest()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--format", choices=("csv", "json", "xlsx"), default="csv")
    parser.add_argument("--previous", type=Path, help="Prior synthetic .sources.json in the same folder")
    opts = parser.parse_args()
    files = revise(opts.output, opts.previous) if opts.previous else build(opts.output, opts.format)
    print(files["packet"].name, files["manifest"].name)


if __name__ == "__main__":
    main()
