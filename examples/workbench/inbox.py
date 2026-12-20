"""Build the offline data-import and standards examples exclusively from synthetic sources."""
import argparse
from base64 import b64encode
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from examples.workbench import manifest_demo, standards_matrix, trial
from servers import workbench_manifest
from servers.review_export import draft_csv, draft_workbook
from servers.storage import check, encode

PUBLIC = Path(__file__).with_name("inbox-samples.json")
FORMATS = ("csv", "json", "xlsx")


def data64(value):
    return b64encode(value).decode("ascii")


def archive(root):
    """Only called on a new, private TemporaryDirectory populated by manifest_demo."""
    out = BytesIO()
    with ZipFile(out, "w") as z:
        for file in sorted(root.iterdir()):
            check(file.is_file() and not file.is_symlink(), "UNEXPECTED_SAMPLE_FILE")
            info = ZipInfo(file.name)
            info.create_system = 0  # Same bytes on Windows and Linux as the published samples.
            z.writestr(info, file.read_bytes(), compress_type=ZIP_DEFLATED)
    return data64(out.getvalue())


def demo(root, fmt):
    args = manifest_demo.build(root, fmt)
    before = root / "a.json"
    after = root / "b.json"
    results = []
    for target in (before, after):
        if target == after:
            args = manifest_demo.revise(root, root / "a.json.sources.json")
        report = workbench_manifest.run(**args, output=target)
        check(report["valid"], "MANIFEST_DEMO_ERROR " + str(report["errors"]))
        packet = json.loads(target.read_bytes())
        doc = trial.sample(packet["tool"], dict(packet, expect={}))
        summary = doc["summary"]
        results.append({k: summary[k] for k in ("planned", "actual", "accepted", "remaining", "rework")})
    check(results == [dict(planned=650, actual=600, accepted=540, remaining=400, rework=0),
                      dict(planned=650, actual=620, accepted=540, remaining=380, rework=5)], "EXPECTED_WEEKLY_TOTALS")
    receipt = json.loads((root / "b.json.sources.json").read_bytes())
    changes = receipt["changes"]
    check({v["subject"] for v in changes} == {"Progress / T24", "Accepted / BB24"}
          and receipt["summary"]["unchanged"] == 14, "EXPECTED_LINKED_CHANGES")
    return dict(summary=receipt["summary"], changes=changes, results=results, zip=archive(root))


def build():
    with TemporaryDirectory(prefix="cs-inbox-") as temp:
        sets = {fmt: demo(Path(temp) / fmt, fmt) for fmt in FORMATS}
        for revision in ("a", "b"):
            files = [(Path(temp) / fmt / (revision + ".json")).read_bytes() for fmt in FORMATS]
            check(len(set(files)) == 1, "IMPORT_FORMAT_DISAGREEMENT")
    tool = standards_matrix.TOOL
    cases = [standards_matrix.cases()[tool], standards_matrix.revised_case(confirm_exception=False),
             standards_matrix.revised_case()]
    matrix = []
    for case in cases:
        doc = trial.sample(tool, case)
        book = draft_workbook(doc)
        check(book is not None, "OPENPYXL_REQUIRED_TO_REBUILD")
        matrix.append(dict(packet=trial.packet(tool, case), result=doc,
                           csv=data64(draft_csv(doc["rows"])), workbook=data64(book)))
    return dict(synthetic=True, imports=sets, matrix=matrix)


def public():
    return json.loads(PUBLIC.read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Refresh the repository's synthetic fixtures")
    opts = parser.parse_args()
    payload = encode(build()) + b"\n"
    if opts.refresh:
        check(not PUBLIC.is_symlink(), "INVALID_SAMPLE_DESTINATION")
        PUBLIC.write_bytes(payload)
    check(payload == PUBLIC.read_bytes(), "OUTDATED_INBOX_FIXTURE")
    print("3 formats × 2 revisions, 3 standards examples")
