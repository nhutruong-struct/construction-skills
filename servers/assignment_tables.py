"""Bind local imports to a registered role packet without dispatching a command."""
from hashlib import sha256

from servers import practice
from servers.storage import check, encode, valid_id


class _Files:
    def __init__(self, packet):
        self.files = packet["assets"]

    def json(self, key):
        check(key in self.files, "MISSING_ROLE_TABLE")
        return self.files[key]

    def revision(self, key):
        return sha256(encode(self.json(key))).hexdigest()


def manifest(packet):
    """Only an explicit role profile opts in. Check every original source before editing any list."""
    args = packet.get("args", {})
    if not isinstance(args, dict) or set(args) != {"source_id"}:
        return None
    key = args["source_id"]
    valid_id(key)
    header = packet["assets"].get(key)
    profile = header.get("profile") if isinstance(header, dict) else None
    if not isinstance(profile, str) or not profile.startswith("review-r"):
        return None
    job = next((j for j in practice.directory().values() if j.profile == profile), None)
    check(job and job.tool == packet["tool"], "WRONG_ROLE_TOOL")
    practice.validate_manifest(key, header, job, _Files(packet))
    assets = {src["asset_id"] for src in header["sources"].values()}
    check(assets | {key} == packet["assets"].keys(), "UNBOUND_ROLE_TABLE")
    return header


def destination(packet, config):
    header = manifest(packet)
    if header is None:
        return None
    check(header["project"] == config["project"] and header["as_of"] == config["as_of"], "PACKET_SCOPE_MISMATCH")
    asset = config["asset"]
    names = [name for name, src in header["sources"].items() if src["asset_id"] == asset]
    check(len(names) == 1 and config["path"] == ["rows"], "MISSING_OR_UNBOUND_ASSET")
    cols = {col["target"]: col for col in config["columns"]}
    check(cols.get("id", {}).get("type") == "text", "ROLE_TEXT_ID_REQUIRED")
    if header["mode"] == "project":
        check(config["source"].get("sha256"), "ROLE_SOURCE_DIGEST_REQUIRED")
    return names[0]


def _content_id(header, asset):
    prefix = "sample" if header["mode"] == "sample" else "job"
    return prefix + "-" + header["profile"][7:10] + "-" + sha256(encode(asset)).hexdigest()


def seal(packet, header, entries, revision):
    """Mint fresh store IDs for changes. The original packet is never rewritten."""
    if header is None:
        return
    files = packet["assets"]
    before = packet["args"]["source_id"]
    changed = False
    for entry in entries:
        old = entry["asset"]
        asset = files[old]
        ref = header["sources"][asset["table"]]
        check(ref["asset_id"] == old, "ROLE_REFERENCE_CHANGED")
        update = entry["source"]["revision"]
        digest = sha256(encode(asset)).hexdigest()
        if digest == ref["sha256"] and ref["revision"] == update:
            continue
        check(ref["revision"] != update or ref["sha256"] ==
              sha256(encode(dict(asset, rows=[]))).hexdigest(), "ROLE_TABLE_REVISION_REUSED")
        asset["revision"] = update
        uid = _content_id(header, asset)
        check(uid not in files, "ROLE_DESTINATION_EXISTS")
        files[uid] = files.pop(old)
        ref.update(asset_id=uid, revision=update, sha256=sha256(encode(asset)).hexdigest())
        changed = True
    if changed:
        check(revision != header["revision"], "ROLE_MANIFEST_REVISION_REUSED")
    if changed or revision != header["revision"]:
        header["revision"] = revision
        key = _content_id(header, header)
        check(key not in files, "ROLE_DESTINATION_EXISTS")
        files[key] = files.pop(before)
        packet["args"] = dict(source_id=key)
    manifest(packet)


def previous_rows(packet, table):
    header = manifest(packet)
    if header is None:
        original = packet["assets"][table["asset"]]
    else:
        binding = header["sources"][table["name"]]
        original = packet["assets"][binding["asset_id"]]
    for key in table["path"]:
        original = original[key]
    return original
