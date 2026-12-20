"""Reconcile a sandbox delivery from local immutable assets. No remote operation."""
from hashlib import sha256

from servers import cde_capture, cde_receipts, review_assets, tables
from servers.onboarding_schema import obj, pick, tool
from servers.storage import check

NAME = "cde_reconcile_delivery"
FILES = ("capture", "intent", "document", "payload", "manifest", "bep", "matrix")
TRANSITIONS = {"share": ("WIP", "Shared"), "publish": ("Shared", "Published"),
               "archive": ("Published", "Archived")}
MESSAGES = {
    "review_only": "Đủ dữ liệu để người phụ trách rà soát. Chưa có biên nhận.",
    "denied": "Thiếu quyền ở dự án hoặc tài liệu. Dừng tại bước kiểm.",
    "hold": "Bảng giao nộp chưa khớp quy định hoặc phân công.",
    "conflict": "Có xung đột. Cần đối chiếu nguồn và phiên bản.",
    "recorded": "Biên nhận và dữ liệu đọc lại trong bản trích khớp nhau. Không gửi lại.",
    "duplicate": "Đã có biên nhận của cùng yêu cầu với mã khác. Không gửi lại.",
    "uncertain": "Chưa đủ bằng chứng xác nhận kết quả. Không gửi lại hoặc đổi mã.",
}


def definition():
    key = {"type": "string", "pattern": "^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}$"}
    nullable = {"anyOf": [key, {"type": "null"}]}
    fixed = {"type": "boolean", "const": False}
    spec = tool(NAME, "Reconcile one pinned CDE sandbox snapshot against an intent, document, "
                "optional normalized BCF topic, delivery CSV, BEP and responsibility CSV. "
                "Local evidence only. Never grants access, sends or retries.",
                obj(**{name + "_id": nullable if name == "payload" else key for name in FILES}),
                obj(report_id=key, review_id=key, status=pick(*MESSAGES), receipt_id=nullable,
                    issues={"type": "integer", "minimum": 0}, sent=fixed, write_allowed=fixed))
    return dict(domain="coordination", phase=1, effect="read", strict=True, **spec)


def _topic(topic):
    fields = {"project_id", "container_id", "revision", "document_sha256", "topic_guid",
              "title", "description", "type", "priority", "status", "action"}
    check(set(topic) == fields and all(type(v) is str and v and v == v.strip() and v.isprintable()
                                       and len(v) <= (1000 if k == "description" else 128)
                                       for k, v in topic.items()), "CDE_INVALID_TOPIC")
    check((topic["type"], topic["status"], topic["action"]) == ("Issue", "Open", "create")
          and topic["priority"] in ("low", "normal", "high"), "CDE_TOPIC_NOT_DRAFT")


def evaluate(ctx, args):
    keys = {k: args[k + "_id"] for k in FILES}
    sources = [v for v in keys.values() if v is not None]
    check(len(set(sources)) == len(sources), "DISTINCT_SOURCE_IDS_REQUIRED")
    capture = review_assets.read(ctx, keys["capture"])
    decoded = cde_capture.decode(capture)
    pin = decoded["pin"]
    intent = review_assets.read(ctx, keys["intent"])
    cde_capture.validate_intent(intent)
    check(ctx.project == pin["project_id"] and all(intent[k] == pin[k] for k in
          ("project_id", "endpoint_id", "principal_id")), "CDE_SCOPE_MISMATCH")
    container_id, action = intent["container_id"], intent["action"]
    doc = next((c for c in decoded["containers"] if c["container_id"] == container_id), None)
    check(doc is not None, "CDE_CONTAINER_NOT_FOUND")
    permissions = sorted(set(pin["permissions"]) & set(doc["permissions"]))
    bcf = action == "sync_bcf"
    check((keys["payload"] is not None) == bcf, "CDE_UNEXPECTED_PAYLOAD")
    check(ctx.kind(keys["document"]) == doc["filename"].rsplit(".", 1)[1].lower(),
          "CDE_DOCUMENT_KIND")
    raw = ctx.read(keys["document"])
    check(raw, "CDE_EMPTY_DOCUMENT")
    digest = sha256(raw).hexdigest()
    bep = review_assets.read(ctx, keys["bep"])
    matrix = tables._table(ctx, keys["matrix"], tables.ASSIGNMENT_FIELDS,
                           allowed=tables.ASSIGNMENT_FIELDS, fmt="csv")
    rows = tables._table(ctx, keys["manifest"], tables.DELIVERY_FIELDS,
                         allowed=tables.DELIVERY_FIELDS, fmt="csv")
    check(len(rows) == 1, "CDE_ONE_DELIVERY_REQUIRED")
    _, _, notes = tables.delivery_review(bep, matrix, rows)
    target = doc["state"] if bcf else TRANSITIONS[action][1]
    fingerprints = {name: review_assets.fingerprint(data) for name, data in
                    (("capture", capture), ("intent", intent), ("bep", bep))}
    fingerprints["document"] = digest
    for name in ("matrix", "manifest"):
        fingerprints[name] = sha256(ctx.read(keys[name])).hexdigest()
    issues, flags = [], set()

    def flag(status, code, message):
        flags.add(status)
        issues.append(dict(code=code, subject=container_id, message=message))

    if action not in permissions:
        flag("denied", "CDE_ACTION_DENIED", "Quyền chung của dự án và tài liệu thiếu " + action + ".")
    if any(c["container_id"] != container_id and c["filename"].casefold() == doc["filename"].casefold()
           for c in decoded["containers"]):
        flag("conflict", "CDE_AMBIGUOUS_FILENAME", "Tên tệp trỏ đến nhiều mã tài liệu trong bản chụp.")
    if digest != doc["sha256"] or digest != intent["document_sha256"]:
        flag("conflict", "CDE_HASH", "Nội dung tệp khác với dấu SHA-256 trong yêu cầu hoặc bản chụp.")
    if doc["revision"] != intent["revision"]:
        flag("conflict", "CDE_REVISION", "Lần sửa của tài liệu khác lần sửa cần đối chiếu.")
    if bcf:
        topic = review_assets.read(ctx, keys["payload"])
        _topic(topic)
        fingerprints["payload"] = review_assets.fingerprint(topic)
        if (fingerprints["payload"] != intent["payload_sha256"] or
                any(topic[k] != intent[k] for k in
                    ("project_id", "container_id", "revision", "document_sha256", "topic_guid"))):
            flag("conflict", "CDE_TOPIC_CONTENT", "Chủ đề BCF sai phạm vi, GUID hoặc nội dung.")
        if doc["state"] not in ("Shared", "Published") or doc["suitability"] != intent["target_suitability"]:
            flag("conflict", "CDE_TOPIC_STATE", "Trạng thái hoặc mục đích sử dụng không phù hợp với nháp BCF.")
    if doc["suitability"] not in bep["states"].get(doc["state"], []):
        flag("hold", "CDE_SOURCE_BEP", "Trạng thái và mục đích đang ghi nhận không khớp BEP.")
    expected = dict(filename=doc["filename"], revision=intent["revision"], state=target,
                    suitability=intent["target_suitability"])
    if any(rows[0][k] != v for k, v in expected.items()):
        flag("hold", "CDE_MANIFEST", "Bảng giao nộp sai tên tệp, lần sửa, trạng thái hoặc mục đích dự kiến.")
    for note in notes:
        if note["rule"] == "owner":
            flag("hold", "CDE_OWNER", "Thiếu người phụ trách hoặc phân công theo bộ môn và mức cần thông tin.")
        else:
            flag("hold", "CDE_BEP", "Kiểm lại tên, lần sửa, mục đích và người phụ trách theo BEP và ma trận.")
    history = cde_receipts.reconcile(decoded, intent)
    if history["issues"]:
        flags.add(history["status"])
        issues.extend(history["issues"])
    reached = not bcf and doc["state"] == target
    if not bcf and not reached and doc["state"] != TRANSITIONS[action][0]:
        flag("conflict", "CDE_TRANSITION", "Trạng thái hiện tại không phù hợp với chuyển bước cần kiểm.")
    if not reached and doc["etag"] != intent["base_etag"]:
        flag("conflict", "CDE_STALE_ETAG", "ETag đã thay đổi so với phiên bản được chọn.")
    if reached and (doc["suitability"] != intent["target_suitability"] or doc["etag"] == intent["base_etag"]):
        flag("conflict", "CDE_TARGET", "Mục đích hoặc ETag sau chuyển bước chưa khớp yêu cầu.")
    status = next((s for s in ("denied", "conflict", "uncertain", "hold") if s in flags),
                  "review_only" if history["status"] == "clear" else history["status"])
    matched = status in ("recorded", "duplicate")
    return dict(status=status, message=MESSAGES[status], sent=False, write_allowed=False,
                sandbox=True, verified_remote=False, project_id=pin["project_id"], endpoint_id=pin["endpoint_id"],
                principal_id=pin["principal_id"], snapshot_id=pin["snapshot_id"], observed_at=pin["observed_at"],
                counts={name: len(decoded[name]) for name in ("containers", "topics", "receipts")},
                operation_id=intent["operation_id"], action=action, attempt=intent["attempt"],
                container_id=container_id, filename=doc["filename"], revision=doc["revision"],
                etag=doc["etag"], base_etag=intent["base_etag"], state=doc["state"], target=target,
                effective_permissions=permissions, topic_guid=intent["topic_guid"],
                history_status=history["status"], receipt_id=history["receipt_id"] if matched else None,
                matched_key=history["matched_key"] if matched else None,
                fingerprints=fingerprints, issues=issues)


def _evidence(review):
    yield dict(subject=review["operation_id"], rule="CDE_REVIEW", outcome="info",
               detail=review["message"] + " Chỉ kiểm bản trích thử. Không cấp phép hoặc gửi.")
    for finding in review["issues"]:
        yield dict(subject=finding["subject"], rule=finding["code"],
                   outcome="unknown" if review["status"] == "uncertain" else "fail", detail=finding["message"])
    for source, digest in review["fingerprints"].items():
        yield dict(subject=source, rule="CDE_SHA256", outcome="info", detail=digest)


def run(ctx, args):
    review = evaluate(ctx, args)
    return dict(review_id=ctx.put("json", review), report_id=ctx.report(_evidence(review)),
                status=review["status"], receipt_id=review["receipt_id"], issues=len(review["issues"]),
                sent=False, write_allowed=False)
