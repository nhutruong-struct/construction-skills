"""Generate local R23 worksheets and import them without selecting a live project."""
import argparse
from copy import deepcopy
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

from examples.workbench import practice, proof, trial
from examples.workbench.replay import table
from servers import workbench_input as single, workbench_manifest as multi
from servers.storage import check, encode


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def _csv(rows):
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\r\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: str(v).lower() if type(v) is bool else v for k,v in row.items()})
    return stream.getvalue().encode("utf-8-sig")


def make_sources(folder, fmt="csv", *, revised=False):
    """Two flat tables are updated. Retain the signed references for epochs, heads and benchmarks."""
    root = single._local(folder)
    check(fmt in ("csv","json","xlsx"),"SOURCE_FORMAT")
    if not revised:
        root.mkdir(parents=True,exist_ok=False)
    suffix = "C" if revised else "B"
    source = practice.case("R23")
    packet = trial.packet(source["tool"],source)
    template = root/"template.json"
    if not revised:
        template.write_bytes(encode(packet))
    check(template.read_bytes() == encode(packet),"DEMO_TEMPLATE_CHANGED")
    head = source["assets"][source["args"]["source_id"]]
    inputs = {key:deepcopy(table(source,key)) for key in ("observations","foundation")}
    for row in inputs["observations"]:
        row.update(depth=round(row["depth"]*1000), unit="mm")
    if not revised:
        inputs["foundation"][0].update(water_level=98.4)
    else:
        inputs["foundation"][0].update(revision="M02")
    if fmt == "xlsx":
        from openpyxl import Workbook
        book = Workbook()
        book.remove(book.active)
        for tab, rows in inputs.items():
            sheet = book.create_sheet(tab)
            sheet.freeze_panes = "B2"
            sheet.append(list(rows[0]))
            for row in rows:
                sheet.append([row[k] for k in rows[0]])
        file = root / f"survey-{suffix}.xlsx"
        with file.open("xb") as stream:
            book.save(stream)
        book.close()
    tables = []
    for name, values in inputs.items():
        if fmt != "xlsx":
            file = root / f"{name}-{suffix}.{fmt}"
            with file.open("xb") as stream:
                stream.write(_csv(values) if fmt == "csv" else encode(values))
        # Only the foundation extract changes in the second import.
        revision = suffix if name=="foundation" else "B"
        info = dict(name=file.name, authorized=True, revision=revision, sha256=digest(file),
                    sheet=name if fmt=="xlsx" else None)
        columns = []
        for field in values[0]:
            kind = dict(depth="number", water_level="number", confirmed="boolean", page="integer",
                        unit="unit").get(field,"text")
            columns.append(dict(source=field,target=field,type=kind))
        if name == "observations":
            units = [dict(column="unit",rule="mm_to_m",fields=["depth"],**{"from":"mm","to":"m"})]
        else:
            units = [dict(column="unit",rule="identity",fields=["water_level"],**{"from":"m","to":"m"}),
                     dict(column=None,rule="identity",fields=["page"],**{"from":"page","to":"page"})]
        tables.append(dict(name=name, asset=head["sources"][name]["asset_id"], path=["rows"], key=["id"],
                           recipient="Địa kỹ thuật", source=info, columns=columns, units=units, depends_on=[]))
    prior = root / "B.json.sources.json"
    previous = dict(name=prior.name,sha256=digest(prior)) if revised else None
    settings = dict(profile=multi.PROFILE,mode="sample",tool=source["tool"],project=head["project"],
                    period_start="2026-07-01",as_of=head["as_of"],revision=suffix,template_sha256=digest(template),
                    required=list(inputs),tables=tables,previous=previous,
                    reason="Bổ sung thông số móng M02" if revised else "Lần đối chiếu thứ nhất")
    manifest = root / f"import-{suffix}.json"
    with manifest.open("xb") as stream:
        stream.write(encode(settings))
    return template,manifest,root / f"{suffix}.json"


def run(output, fmt="csv"):
    reports = []
    for revised in (False, True):
        template,manifest,file = make_sources(output,fmt,revised=revised)
        result = multi.run(template,manifest,file)
        check(result["valid"], "MAPPED_ROLE_INPUT " + str(result["errors"][:1]))
        packet = json.loads(file.read_bytes())
        doc = proof.invoke(packet["tool"],packet)
        check(doc["summary"]["differences"] == (0 if revised else 1)
              and doc["rows"][0]["delta_m"] == (0 if revised else 0.4),"MAPPED_ROLE_VALUES")
        reports.append(dict(revision=file.stem,matched=doc["summary"]["matched"],rows=result["rows"],
                            packet_sha256=digest(file),result_sha256=proof.digest(doc)))
    return reports


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--format",choices=("csv","json","xlsx"),default="csv")
    args.add_argument("--output",type=Path,required=True)
    opt = args.parse_args()
    print(json.dumps(run(opt.output,opt.format),indent=2))
