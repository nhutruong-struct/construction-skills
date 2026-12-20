"""Local advisory records. Never create executable proposals, plans or native commands."""
import csv
from datetime import date
from io import StringIO
import re
from unicodedata import normalize

from servers import cde_review, review_assets, tables
from servers.advisory_links import links
from servers.reviews import Sources
from servers.storage import check, valid_id


class _EvidenceTables:
    """Project registered JSON rows to read-only CSV for the existing table validators."""

    def __init__(self, sources, project):
        self.sources, self.project = sources, project
        self.csv = {}

    def table(self, key, fields):
        if self.sources.kind(key) != "json":
            return self.sources.inspect(key)["sha256"]
        obj = self.sources.json(key)
        check(isinstance(obj, dict) and set(obj) == {"rows"} and isinstance(obj["rows"], list)
              and 0 < len(obj["rows"]) <= 1000, "ADVISORY_TABLE")
        buf = StringIO()
        writer = csv.DictWriter(buf, fieldnames=fields)
        writer.writeheader()
        for row in obj["rows"]:
            check(isinstance(row, dict) and row.keys() == set(fields)
                  and all(isinstance(v, str) for v in row.values()), "ADVISORY_COLUMNS")
            writer.writerow(row)
        self.csv[key] = buf.getvalue().encode("utf-8-sig")
        return review_assets.fingerprint(obj)

    def kind(self, key):
        return "csv" if key in self.csv else self.sources.kind(key)

    def json(self, key):
        return self.sources.json(key)

    def read(self, key):
        return self.csv[key] if key in self.csv else self.sources.read(key)

    def report(self, rows):
        # Replaying docs_preflight must not create a report if any check fails.
        check(not list(rows), "ADVISORY_PREFLIGHT_NOT_CLEAR")
        return "local-check"


def _day(value):
    check(type(value) is str and len(value) == 10 and date.fromisoformat(value).isoformat() == value,
          "ADVISORY_INVALID_DATE")
    return value


def _name(value):
    check(isinstance(value, str) and 0 < len(value) <= 128 and value.isprintable()
          and value == value.strip(), "ADVISORY_BAD_NAME")
    key = normalize("NFKC", value).casefold()
    check(not re.search(r'[\\/:*?"<>|]', key) and not key.endswith((".", " ")) and ".." not in key
          and not key.startswith((".", "=", "@", "-", "+"))
          and not re.fullmatch(r"con|prn|aux|nul|com[1-9]|lpt[1-9]", key.split(".")[0].rstrip()),
          "ADVISORY_UNSAFE_FILENAME")
    return key


def _batch(args, sources, project):
    doc, batch, result, dest = [review_assets.read(sources, args[k + "_id"])
                                for k in ("document", "set", "preflight", "destination")]
    check(all(v.get("project_id") == project for v in (doc, batch, result, dest)), "ADVISORY_PROJECT")
    check(doc["revision"] == args["revision"] and args["format"] in ("pdf", "dwg", "png")
          and all(v.get(k) == args[k] for v in (batch, result)
                  for k in ("document_id", "revision", "format", "destination_id"))
          and result.get("set_id") == args["set_id"], "ADVISORY_BATCH_TARGET")
    as_of = _day(doc["as_of"])
    check(all(r.get("as_of") == as_of for r in (batch, result, dest)), "ADVISORY_BATCH_DATE")
    valid_id(result["reviewed_by"])
    check(isinstance(dest["formats"], list) and args["format"] in dest["formats"]
          and dest.get("complete") is True and dest.get("can_export") is True
          and isinstance(dest.get("existing"), list), "ADVISORY_DESTINATION")
    check(all(isinstance(v, list) and 0 < len(v) <= 1000 for v in (doc["sheets"], batch["sheets"])),
          "ADVISORY_SHEETS")
    check(len(set(args[k] for k in ("set_id", "document_id", "destination_id", "preflight_id"))
              | {result["manifest_id"], result["checklist_id"]}) == 6, "ADVISORY_DISTINCT_SOURCES")
    adapter = _EvidenceTables(sources, project)
    manifest_sha = adapter.table(result["manifest_id"], tables.SHEET + tables.CHECKS)
    checklist = review_assets.read(sources, result["checklist_id"])
    fingerprints = {k: review_assets.fingerprint(v) for k, v in
                    (("document", doc), ("set", batch), ("destination", dest), ("checklist", checklist))}
    fingerprints["manifest"] = manifest_sha
    check(fingerprints == result.get("fingerprints"), "ADVISORY_PREFLIGHT_SOURCE_CHANGED")
    preflight = tables.run("docs_preflight", {k: result[k] for k in ("manifest_id", "checklist_id")}, adapter)
    counts = result.get("counts")
    check(isinstance(counts, dict) and all(type(counts.get(k)) is int and counts[k] == preflight[k] == 0
          for k in ("blockers", "warnings", "skipped")), "ADVISORY_PREFLIGHT_COUNTS")
    manifest, duplicates = tables._sheets(adapter, result["manifest_id"], checklist.get("columns", {}))
    check(not duplicates and len(manifest) == len(batch["sheets"]), "ADVISORY_MANIFEST_SCOPE")
    expected = {row["sheet_no"]: row for row in manifest}
    current, current_numbers = {}, set()
    for row in doc["sheets"]:
        valid_id(row["sheet_id"])
        check(row["sheet_id"] not in current, "ADVISORY_DUPLICATE_SHEET_ID")
        if row.get("current") is True:
            number = _name(row["sheet_no"])
            check(number not in current_numbers, "ADVISORY_DUPLICATE_SHEET")
            current_numbers.add(number)
        current[row["sheet_id"]] = row
    inventory = {_name(name) for name in dest["existing"]}
    check(len(inventory) == len(dest["existing"]), "ADVISORY_DUPLICATE_DESTINATION")
    numbers, seen, rows, files = set(), set(), [], []
    for i, request in enumerate(batch["sheets"], 1):
        sheet_id, sheet_no, filename = (request[k] for k in ("sheet_id", "sheet_no", "filename"))
        valid_id(sheet_id)
        number = _name(sheet_no)
        check(sheet_id not in seen and number not in numbers, "ADVISORY_DUPLICATE_SHEET")
        seen.add(sheet_id)
        numbers.add(number)
        source, checked = current.get(sheet_id), expected.get(sheet_no)
        check(source and checked and source.get("current") is True and _day(source["valid_until"]) >= as_of
              and source["sheet_no"] == sheet_no and source["title"] == checked["title"]
              and source["revision"] == request["revision"] == checked["revision"], "ADVISORY_STALE_SHEET")
        key = _name(filename)
        # Normalization serves collision checks. The preview returns the actual filename.
        basename, dot, suffix = filename.rpartition(".")
        check(basename and dot and suffix.isascii() and suffix.lower() == args["format"], "ADVISORY_EXTENSION")
        check(key not in inventory, "ADVISORY_FILENAME_COLLISION")
        inventory.add(key)
        files.append(dict(sheet_id=sheet_id, sheet_no=sheet_no, revision=source["revision"], filename=filename))
        rows.append(dict(subject=sheet_no, rule="batch_sheet", outcome="info",
                         detail=f'{args["set_id"]}#{i} · {source["revision"]} · {filename} · Đích {args["destination_id"]}'))
    return dict(files=len(files)), rows, dict(files=files, preflight_fingerprints=fingerprints,
                                              reviewed_by=result["reviewed_by"])


def _authority(sources, release, review, args, used_ids):
    binding = {k: review[k] for k in ("endpoint_id", "project_id", "principal_id", "container_id",
                                      "revision", "action", "snapshot_id")}
    binding.update(base_etag=args["remote_revision"], intent_sha256=review["fingerprints"]["intent"],
                   capture_sha256=review["fingerprints"]["capture"])
    source_id = release.get("source")
    try:
        valid_id(source_id)
        if source_id in used_ids:
            return None
        authority = review_assets.read(sources, source_id)
        valid_id(authority.get("record_ref"))
    except ValueError as exc:
        if str(exc) in {"ASSET_NOT_FOUND", "SAMPLE_ASSET_NOT_FOUND", "INVALID_ID", "EXPECTED_JSON",
                        "INVALID_REVIEW_JSON", "EXPECTED_REVIEW_OBJECT"}:
            return None
        raise
    if (release.keys() != binding.keys() | {"source", "confirmed"}
            or authority.keys() != binding.keys() | {"record_ref", "confirmed"}
            or release.get("confirmed") is not True or authority.get("confirmed") is not True
            or any(release[k] != v or authority[k] != v for k, v in binding.items())):
        return None
    return source_id


def _cde(args, sources, project):
    check(args["action"] in ("share", "publish", "archive", "sync_bcf"), "ADVISORY_ACTION")
    packet = review_assets.read(sources, args["payload_id"])
    check(packet.keys() == {"intent_id", "document_id", "manifest_id", "bep_id", "matrix_id", "topic_id",
                             "release_id"}, "ADVISORY_CDE_PACKET")
    inputs = {k: packet[k] for k in ("intent_id", "document_id", "manifest_id", "bep_id", "matrix_id")}
    inputs.update(capture_id=args["connector_id"], payload_id=packet["topic_id"])
    ids = [v for v in (*inputs.values(), args["payload_id"], packet["release_id"]) if v is not None]
    check(len(ids) == len(set(ids)), "ADVISORY_DISTINCT_SOURCES")
    adapter = _EvidenceTables(sources, project)
    adapter.table(packet["manifest_id"], tables.DELIVERY_FIELDS)
    adapter.table(packet["matrix_id"], tables.ASSIGNMENT_FIELDS)
    review = cde_review.evaluate(adapter, inputs)
    release = review_assets.read(sources, packet["release_id"]) if packet["release_id"] else {}
    rows = [dict(subject=review["container_id"], rule="cde_snapshot", outcome="info",
                 detail=f'{review["snapshot_id"]} · {review["filename"]} · {review["revision"]} · {review["etag"]}')]
    conflicts = [dict(subject=r["subject"], rule=r["code"], outcome="fail", detail=r["message"])
                 for r in review["issues"]]

    def flag(code, message):
        conflicts.append(dict(subject=review["container_id"], rule=code, outcome="fail", detail=message))

    if review["status"] != "review_only" and not conflicts:
        flag("cde_history", review["message"])
    if args["action"] != review["action"]:
        flag("cde_action", "Thao tác cần xem khác yêu cầu trong gói.")
    if args["remote_revision"] != review["base_etag"]:
        flag("cde_version", "Phiên bản chọn khác ETag cơ sở của gói.")
    authority_source = _authority(sources, release, review, args, ids)
    if authority_source is None:
        flag("cde_authority", "Thiếu hồ sơ thẩm quyền khớp người, bản chụp và nội dung chính xác của gói.")
    rows.extend(conflicts)
    if conflicts:
        return dict(conflicts=len(conflicts)), rows, None
    rows.append(dict(subject=review["operation_id"], rule="cde_review", outcome="info",
                     detail=f'{review["state"]} → {review["target"]} · Chuyển quản lý BIM rà bản trích, chưa gửi.'))
    return dict(conflicts=0), rows, dict(review=review, authority_source=authority_source)


_WORKERS = {"revit_propose_links": links, "docs_propose_batch": _batch, "cde_propose_sync": _cde}


def evaluate(name, args, ctx):
    """Generate a deterministic evidence document, without writing a report or proposal."""
    check(name in _WORKERS, "ADVISORY_UNKNOWN_TOOL")
    sources = Sources(ctx)
    try:
        common = {"document_id", "revision"}
        signatures = {
            "revit_propose_links": common | {"links_id", "control_points_id"},
            "docs_propose_batch": common | {"set_id", "preflight_id", "destination_id", "format"},
            "cde_propose_sync": {"connector_id", "payload_id", "remote_revision", "action"},
        }
        check(isinstance(args, dict) and args.keys() == signatures[name], "ADVISORY_ARGUMENTS")
        for key, value in args.items():
            if key.endswith("_id") or key.endswith("revision"):
                valid_id(value)
        summary, rows, draft = _WORKERS[name](args, sources, ctx.project)
    except (KeyError, IndexError, TypeError, AttributeError, ArithmeticError, RecursionError) as exc:
        raise ValueError("ADVISORY_INVALID_INPUT") from exc
    trace = sources.trace(name, args)
    rows.insert(0, dict(subject=name, rule="local_only", outcome="info",
                        detail="Bản xem cục bộ, không thể duyệt hoặc thực thi. Chưa thay đổi nguồn hoặc gửi ra ngoài."))
    rows.extend(dict(subject=r["id"], rule="source_sha256", outcome="info", detail=r["sha256"])
                for r in trace["sources"])
    return dict(tool=name, project=ctx.project, inputs=dict(args), rows=rows, summary=summary, draft=draft,
                trace=trace, status="hold" if draft is None else "review_only",
                executable=False, write_allowed=False, sent=False)


def run(name, args, ctx):
    check(ctx.mode == "plan_and_approve", "PLAN_MODE_REQUIRED")
    doc = evaluate(name, args, ctx)
    report_id = ctx.report(doc["rows"])
    key = ctx.save("advisory", dict(doc, report_id=report_id))
    return dict(proposal_id=key, report_id=report_id, **doc["summary"])
