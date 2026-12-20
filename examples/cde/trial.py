"""Replay the approved CDE fixtures or check a local, self-contained sandbox export."""
import argparse
from base64 import b64decode, b64encode
from binascii import Error
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from servers import cde_capture, cde_review, review_assets
from servers.storage import check, encode

EXPECTED = {"review": "review_only", "denied": "denied", "stale": "conflict", "hold": "hold",
            "recorded": "recorded", "duplicate": "duplicate", "unknown": "uncertain", "conflict": "conflict"}
PROJECT = "demo-vn"
MAX_SIZE = 2 * 1024**2


def sources(packet):
    """Decode bytes without following paths, URLs, links or project IDs from a file."""
    check(type(packet) is dict and set(packet) == set(cde_review.FILES) | {"document_kind"},
          "CDE_PACKET_FIELDS")
    check(packet["document_kind"] in ("ifc", "bcfzip") and type(packet["document"]) is str,
          "CDE_PACKET_DOCUMENT")
    try:
        document = b64decode(packet["document"], validate=True)
    except (ValueError, Error):
        raise ValueError("CDE_PACKET_BASE64") from None
    check(b64encode(document).decode("ascii") == packet["document"], "CDE_PACKET_BASE64")
    files = {"document": (packet["document_kind"], document)}
    for k in ("capture", "intent", "bep", "payload"):
        if k == "payload" and packet[k] is None:
            continue
        check(type(packet[k]) is dict, "CDE_PACKET_JSON")
        files[k] = ("json", encode(packet[k]))
    for k in ("manifest", "matrix"):
        check(type(packet[k]) is str, "CDE_PACKET_CSV")
        files[k] = ("csv", packet[k].encode("utf-8"))
    return files


class _Replay:
    def __init__(self, files, project):
        self.files, self.project = files, project

    def read(self, key):
        return self.files[key][1]

    def kind(self, key):
        return self.files[key][0]


def evaluate(packet, project=PROJECT):
    files = sources(packet)
    args = {k + "_id": k if k in files else None for k in cde_review.FILES}
    return cde_review.evaluate(_Replay(files, project), args)


def _capture(pin, containers, topics, receipts):
    result = {"pin": pin}
    for resource, rows in (("containers", containers), ("topics", topics), ("receipts", receipts)):
        result[resource] = [dict(resource=resource, snapshot_id=pin["snapshot_id"], total=len(rows),
                                 rows=rows[i:i + 1], next_cursor="P2" if i + 1 < len(rows) else None)
                            for i in range(max(1, len(rows)))]
    return result


def _packet(key, navis):
    rights = ["read", "share", "publish", "archive", "sync_bcf"]
    pin = dict(environment="sandbox", endpoint_id="test-vn", project_id=PROJECT, principal_id="DOC-01",
               snapshot_id="S-" + key, observed_at="2026-05-07T02:00:00Z", permissions=rights)
    ifc = (Path(__file__).resolve().parents[1] / "openbim/walls.ifc").read_bytes()
    bcf = b64decode(navis["data"], validate=True)
    arc = dict(container_id="ARC-01", filename="DEMO-ARC-001.ifc", revision="P01", etag="e11",
               state="WIP", suitability="S0", sha256=sha256(ifc).hexdigest(), permissions=["read", "share"])
    bim = dict(container_id="BIM-02", filename="DEMO-BIM-002.bcfzip", revision="R02", etag="e27",
               state="Shared", suitability="S1", sha256=sha256(bcf).hexdigest(), permissions=["read", "sync_bcf"])
    bcf_case = key in ("recorded", "duplicate", "unknown", "conflict")
    doc = bim if bcf_case else arc
    intent = dict(endpoint_id=pin["endpoint_id"], project_id=PROJECT, principal_id=pin["principal_id"],
                  operation_id="OP-21" if bcf_case else "OP-11", action="sync_bcf" if bcf_case else "share",
                  container_id=doc["container_id"], revision=doc["revision"], base_etag=doc["etag"],
                  document_sha256=doc["sha256"], payload_sha256=doc["sha256"], topic_guid=None,
                  target_suitability="S1", attempt="none")
    payload, topics, receipts = None, [], []
    if key == "denied":
        arc["permissions"] = ["read"]
    if key == "stale":
        arc["etag"] = "e12"
    if bcf_case:
        draft, = (row for row in navis["receipt"]["topics"] if row["action"] == "create")
        payload = dict(project_id=PROJECT, container_id=bim["container_id"], revision=bim["revision"],
                       document_sha256=bim["sha256"], topic_guid=draft["guid"],
                       **{k: draft[k] for k in ("title", "description", "type", "priority", "status", "action")})
        intent.update(topic_guid=payload["topic_guid"], payload_sha256=review_assets.fingerprint(payload),
                      attempt="unknown")
        if key != "unknown":
            receipt = {k: intent[k] for k in ("operation_id", "principal_id", "action", "container_id",
                                               "revision", "base_etag", "topic_guid", "payload_sha256")}
            receipts.append(dict(receipt, receipt_id="RC-21", result_etag="issue-v1",
                                 recorded_at="2026-05-07T01:55:00Z"))
            topics.append(dict(topic_guid=payload["topic_guid"], topic_id="T-21", container_id=bim["container_id"],
                               revision=bim["revision"], etag="issue-v1", payload_sha256=intent["payload_sha256"]))
        if key == "duplicate":
            intent.update(operation_id="OP-22", attempt="none")
        if key == "conflict":
            topics[0]["etag"] = "issue-v2"
    bep = dict(prefix="DEMO", states=dict(WIP=["S0"], Shared=["S1"], Published=["A1"], Archived=["A2"]),
               revisions=["P01", "R02"])
    matrix = "discipline,loin,owner\nARC,Stage1,TEAM1\nBIM,Stage1,TEAM2\n"
    assignment = "BIM,Stage1,TEAM2" if bcf_case else "ARC,Stage1," + ("" if key == "hold" else "TEAM1")
    manifest = ("filename,revision,state,suitability,discipline,loin,owner\n"
                f"{doc['filename']},{doc['revision']},Shared,S1,{assignment}\n")
    return dict(capture=_capture(pin, [arc, bim], topics, receipts), intent=intent,
                document_kind="bcfzip" if bcf_case else "ifc",
                document=b64encode(bcf if bcf_case else ifc).decode("ascii"),
                payload=payload, bep=bep, matrix=matrix, manifest=manifest)


def public_cde(navis=None):
    if navis is None:
        from examples.field.navis_trial import public_navis
        navis = public_navis()
    cases = {}
    for key, status in EXPECTED.items():
        packet = _packet(key, navis)
        result = evaluate(packet)
        check(result["status"] == status and not result["write_allowed"] and not result["sent"],
              "CDE_UNEXPECTED_RESULT")
        cases[key] = dict(input=packet, output=result)
    return dict(cases=cases, simulated=True)


def loopback(case):
    """Only the built-in demonstration is served. Cursors are transient opaque values."""
    from examples.cde.sandbox import serve

    packet = deepcopy(case["input"])
    expected = cde_capture.decode(packet["capture"])
    with serve(expected) as client:
        packet["capture"] = cde_capture.collect(client.get, expected["pin"], page_size=1)
        check(client.requests == [("GET", name) for name in
              ("status", "containers", "containers", "topics", "receipts", "status")], "CDE_REQUEST_TRACE")
    check(cde_capture.decode(packet["capture"]) == expected, "CDE_TRANSPORT_MISMATCH")
    actual = evaluate(packet)
    original = deepcopy(case["output"])
    for review in (actual, original):
        review["fingerprints"].pop("capture")
    check(original == actual, "CDE_REPLAY_MISMATCH")
    return len(client.requests)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--loopback", action="store_true", help="Read the built-in fixtures over local HTTP")
    group.add_argument("--input", type=Path, help="One local JSON packet to replay, no HTTP")
    parser.add_argument("--project", default=PROJECT, help="Expected local project ID for --input")
    options = parser.parse_args()
    if options.input:
        path = options.input
        if not path.is_file() or path.is_symlink() or path.stat().st_size > MAX_SIZE:
            parser.error("Expected a local packet, at most 2 MiB")
        with path.open("rb") as src:
            result = evaluate(review_assets.parse(src.read(MAX_SIZE + 1)), options.project)
    else:
        check(options.project == PROJECT, "CDE_DEMO_PROJECT_REQUIRED")
        cases = public_cde()["cases"]
        result = dict(simulated=True, sent=False, write_allowed=False,
                      cases={k: c["output"]["status"] for k, c in cases.items()})
        if options.loopback:
            result["loopback_gets"] = sum(loopback(c) for c in cases.values())
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
