"""Run a published sample, or an edited input packet, in an isolated project."""
import argparse
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import tempfile

from examples.workbench import practice, csi, operations, delivery, coordination, design, management, commercial, trade_shift, shifts, packages, pc, standards
from servers import professional, reviews, runtime
from servers.catalog import unique_pairs
from servers.review_export import draft_csv, draft_workbook
from servers.storage import Project, MAX_FILE, check, encode, valid_id


def cases():
    source = {}
    for suite in (practice, packages, operations, delivery, coordination, design, management, commercial, trade_shift, shifts, csi, standards, pc):
        for name, case in suite.cases().items():
            check(name not in source, "DUPLICATE_SAMPLE")
            source[name] = case
    check(source.keys() == reviews.directory().keys(), "MISSING_REVIEW_SAMPLE")
    return source


class Samples:
    """Only the bundled JSON fixtures. Never read an active project to build the website."""

    mode = "read_only"

    def __init__(self, assets):
        self._assets = {key: encode(value) for key, value in assets.items()}

    def read(self, key):
        valid_id(key)
        check(key in self._assets, "SAMPLE_ASSET_NOT_FOUND")
        return self._assets[key]

    def inspect(self, key):
        rev = sha256(self.read(key)).hexdigest()
        return dict(kind="json", revision=rev, sha256=rev)


def packet(name, case):
    return dict(tool=name, args=case["args"], assets=case["assets"])


def sample(name, case):
    data = Samples(case["assets"])
    runtime.validate(data, name, case["args"])
    doc = reviews.evaluate(data, name, case["args"])
    for key, value in case["expect"].items():
        check(doc["summary"][key] == value, f"SAMPLE_MISMATCH {name} {key}")
    return doc


def role_cases():
    """The per-role entry point must match the primary file offered on the page."""
    from examples.workbench.prepare import NAMES
    from servers.practice import evidence_profiles
    from servers.route_rules import RULES

    source = cases()
    names = evidence_profiles()
    items = {alias: dict(tool=name, **source[name]) for name, alias in NAMES.items()
             if alias in names}
    items.update(shifts.role_cases())
    items.update(trade_shift.role_cases())
    items["vn-construction-surveyor"] = dict(tool="survey_point_compare", **design.as_built_case())
    items["vn-planning-engineer"] = dict(tool="progress_quantity_track", **source["progress_quantity_track"])
    check(items.keys() == names, "MISSING_OCCUPATION_SAMPLE")
    for role, row in RULES["positions"].items():
        items[role] = dict(tool=row["tool"], **source[row["tool"]])
    return items


def variants():
    """Only extra cases, not copies of a shared command's main example."""
    samples = role_cases()
    for role, name in professional.VARIANTS:
        example = (trade_shift.store_transfer() if role == "vn-site-storekeeper" else samples[role])
        check(example["tool"] == name, "MISMATCHED_ROLE_EXAMPLE")
        yield role, name, example


def card(name, case, role=""):
    doc = sample(name, case)
    task = professional.get_task(name, role)
    return dict(name=name, skill=task.skill, title=task.title, en=task.en, ask=task.ask,
                first=task.first, roles=task.roles, role=role, packet=packet(name, case), result=doc,
                output=reviews.public_result(doc), highlights=list(case["expect"]),
                csv=b64encode(draft_csv(doc["rows"])).decode("ascii"))


BOOKS = Path(__file__).with_name("books")


def public_card(name, case, role=""):
    item = card(name, case, role)
    path = BOOKS / f"{role or name}.xlsx"
    check(not path.is_symlink(), "INVALID_SAMPLE_BOOK")
    return dict(item, workbook=b64encode(path.read_bytes()).decode("ascii"))


def public_cases():
    return [public_card(name, case) for name, case in cases().items()]


def public_variants():
    return {role: public_card(name, case, role) for role, name, case in variants()}


def build_books():
    """Refresh only the in-repo synthetic exports. Never use this with project data."""
    BOOKS.mkdir(exist_ok=True)
    primary = cases()
    units = [("", k, v) for k, v in primary.items()] + list(variants())
    # Skill packets are also distributed through the offline catalog. Keep the
    # fixture under each skill in sync when source revisions or schemas change.
    from servers.catalog import ROOT
    for path in (ROOT / "skills").glob("*/examples/packet.json"):
        check(not path.is_symlink() and path.resolve().is_relative_to((ROOT/"skills").resolve()),
              "INVALID_PACKET_PATH")
        name = json.loads(path.read_bytes(), object_pairs_hook=unique_pairs)["tool"]
        check(name in primary, "UNKNOWN_PRIMARY_PACKET")
        raw = (json.dumps(packet(name, primary[name]), ensure_ascii=False, indent=2) + "\n").encode()
        if raw != path.read_bytes():
            path.write_bytes(raw)
    for role, name, case in units:
        raw = draft_workbook(sample(name, case))
        check(raw is not None, "OPENPYXL_REQUIRED")
        path = BOOKS / f"{role or name}.xlsx"
        check(not path.is_symlink(), "INVALID_SAMPLE_BOOK")
        if not path.exists() or path.read_bytes() != raw:
            path.write_bytes(raw)
    print(f"Reviewed workbooks: {len(units)}")


def import_packet(ctx, request):
    """Import data only. A packet cannot select a bridge, a writer, a path or another project."""
    check(isinstance(request, dict) and set(request) == {"tool", "assets", "args"}, "INVALID_PACKET")
    name = request["tool"]
    from servers import practice as assignments
    check(type(name) is str and type(request["args"]) is dict and (name in reviews.directory() or
          assignments.using_manifest(name, request["args"])), "EXPECTED_READ_ONLY_REVIEW")
    runtime.validate(ctx, name, request["args"])
    if name == "cde_check_delivery" and not assignments.using_manifest(name, request["args"]):
        check("expected_id" in request["args"], "DELIVERY_REVIEW_REQUIRES_EXPECTED_ID")
    assets = request["assets"]
    check(isinstance(assets, dict) and len(assets) <= 512, "BAD_PACKET_ASSETS")
    for key, obj in assets.items():
        valid_id(key)
        ctx.put("json", obj, key)


def outputs(ctx, result):
    return {file: ctx.read(result[key]) for file, key in (
        ("result.json", "result_id"), ("review.csv", "csv_id"), ("review.xlsx", "workbook_id"))
        if result[key]}


def run_packet(request, out=None):
    with tempfile.TemporaryDirectory(prefix="cs-work-") as folder:
        ctx = Project(folder, "isolated-review")
        import_packet(ctx, request)
        response = runtime.run(ctx, request["tool"], request["args"])
        files = outputs(ctx, response)
        if out is not None:
            out.mkdir(parents=True, exist_ok=False)
            for name, data in files.items():
                with (out / name).open("xb") as stream:
                    stream.write(data)
        doc = json.loads(files["result.json"])
        return doc, {k: response[k] for k in reviews.public_result(doc)}, sorted(files)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    pick = cli.add_mutually_exclusive_group()
    pick.add_argument("--case", choices=sorted(reviews.directory()))
    pick.add_argument("--role", choices=sorted(role_cases()), help="Use the role-specific example")
    pick.add_argument("--packet", type=Path, help="JSON with tool, args and assets")
    pick.add_argument("--build-books", action="store_true", help="Refresh packaged synthetic Excel examples")
    cli.add_argument("--output", type=Path, help="New folder for the results, never overwrite a previous run")
    opts = cli.parse_args()
    if opts.build_books:
        build_books()
        return
    if opts.packet:
        with opts.packet.open("rb") as stream:
            raw = stream.read(MAX_FILE + 1)
        check(len(raw) <= MAX_FILE, "OVERSIZED_PACKET")
        request = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_pairs)
        _, result, files = run_packet(request, opts.output)
        print(json.dumps(dict(tool=request["tool"], files=files, **result), ensure_ascii=True, indent=2))
        return
    if opts.output and not (opts.case or opts.role):
        opts.output.mkdir(parents=True, exist_ok=False)
    summary = {}
    selected = cases()
    if opts.role:
        item = role_cases()[opts.role]
        selected = {item["tool"]: item}
    for name, case in selected.items():
        if opts.case and name != opts.case:
            continue
        out = opts.output if not opts.output or opts.case or opts.role else opts.output / name
        req = packet(name, case)
        doc, result, files = run_packet(req, out)
        check(doc == sample(name, case), "SAMPLE_REPLAY_MISMATCH " + name)
        summary[name] = dict(total=result["total"], pending=result["pending"], files=files)
        if out:
            (out / "packet.json").write_bytes(encode(req))
            (out / "request.json").write_bytes(encode(req["args"]))
            inputs = out / "assets"
            inputs.mkdir()
            for key, value in req["assets"].items():
                (inputs / f"{key}.json").write_bytes(encode(value))
    print(json.dumps(summary, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
