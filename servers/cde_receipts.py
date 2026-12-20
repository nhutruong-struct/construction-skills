"""Reconcile an intent against a decoded sandbox snapshot, without any I/O."""

_TARGET = {"share": "Shared", "publish": "Published", "archive": "Archived"}
_DOCUMENT = ("container_id", "revision")
_REQUEST = (*_DOCUMENT, "base_etag", "principal_id", "action", "topic_guid", "payload_sha256")


def _same(row, intent, fields):
    return all(row[field] == intent[field] for field in fields)


def _related(receipts, intent, container):
    # One creation per GUID. State changes cannot share a source or a result
    # within the same revision. A prior result can be the next source.
    # Also check the old key of a possible duplicate for reuse on another target.
    keys = {intent["operation_id"]}
    for row in receipts:
        if intent["action"] == "sync_bcf":
            if row["topic_guid"] == intent["topic_guid"]:
                keys.add(row["operation_id"])
        elif row["action"] != "sync_bcf" and _same(row, intent, _DOCUMENT):
            same_result = (container["state"] == _TARGET[intent["action"]]
                           and row["result_etag"] == container["etag"])
            if row["base_etag"] == intent["base_etag"] or same_result:
                keys.add(row["operation_id"])
    return [row for row in receipts if row["operation_id"] in keys]


def _coherent(receipts, container):
    """Same revision, same bytes. Known state transitions must form one forward history."""
    sequence = ("WIP", "Shared", "Published", "Archived")
    current = sequence.index(container["state"])
    etags = {current: container["etag"]}
    times = {}
    for row in receipts:
        if row["action"] == "sync_bcf" or not _same(row, container, _DOCUMENT):
            continue
        stage = sequence.index(_TARGET[row["action"]])
        if stage > current or stage in times or row["payload_sha256"] != container["sha256"]:
            return False
        times[stage] = row["recorded_at"]
        for index, etag in ((stage - 1, row["base_etag"]), (stage, row["result_etag"])):
            if etags.setdefault(index, etag) != etag:
                return False
    ordered = [times[s] for s in sorted(times)]
    return len(set(etags.values())) == len(etags) and ordered == sorted(ordered)


def reconcile(decoded: dict, intent: dict) -> dict:
    """Use validated inputs scoped to one endpoint, project, principal and known container.

    A clear receipt history says nothing about permission or eligibility to act.
    """
    key = intent["operation_id"]
    container_id = intent["container_id"]
    container = next(row for row in decoded["containers"] if row["container_id"] == container_id)
    related = _related(decoded["receipts"], intent, container)

    def hold(status, code, subject, message):
        return dict(status=status, receipt_id=None, matched_key=None,
                    issues=[dict(code=code, subject=subject, message=message)])

    if len(related) > 1:
        return hold("conflict", "CDE_MULTIPLE_RECEIPTS", key,
                    "Nhiều biên nhận liên quan đến cùng mã hoặc cùng đích. Cần đối chiếu từng lần ghi.")
    if not _coherent(decoded["receipts"], container):
        return hold("conflict", "CDE_INCONSISTENT_HISTORY", container_id,
                    "Lịch sử chuyển trạng thái không khớp ETag, nội dung hoặc thứ tự của lần sửa đang đọc.")
    receipt = related[0] if related else None
    if receipt and not _same(receipt, intent, _REQUEST):
        return hold("conflict", "CDE_RECEIPT_MISMATCH", receipt["receipt_id"],
                    "Biên nhận trùng mã hoặc đích nhưng khác người thực hiện, thao tác, phiên bản hoặc nội dung.")

    bcf = intent["action"] == "sync_bcf"
    if bcf:
        topic = next((row for row in decoded["topics"] if row["topic_guid"] == intent["topic_guid"]), None)
        if topic and not _same(topic, intent, (*_DOCUMENT, "payload_sha256")):
            return hold("conflict", "CDE_TOPIC_MISMATCH", intent["topic_guid"],
                        "GUID đã thuộc chủ đề có tài liệu, lần sửa hoặc nội dung khác.")
        reached = topic is not None
    else:
        reached = container["state"] == _TARGET[intent["action"]]

    if not receipt:
        if reached:
            return hold("uncertain", "CDE_RESULT_WITHOUT_RECEIPT", key,
                        "Đã thấy chủ đề hoặc trạng thái đích nhưng thiếu biên nhận. Cần đối soát trước khi xử lý.")
        if intent["attempt"] == "unknown":
            return hold("uncertain", "CDE_UNKNOWN_ATTEMPT", key,
                        "Chưa rõ kết quả lần gửi trước. Không gửi lại hoặc đổi mã để gửi tiếp.")
        return dict(status="clear", receipt_id=None, matched_key=None, issues=[])

    if (container["revision"] != intent["revision"] or container["sha256"] != intent["document_sha256"]
            or container["suitability"] != intent["target_suitability"]):
        return hold("conflict", "CDE_DOCUMENT_MISMATCH", container_id,
                    "Lần sửa, nội dung hoặc mục đích sử dụng của tài liệu đọc lại khác yêu cầu.")
    if bcf:
        if any(row["action"] != "sync_bcf" and _same(row, receipt, _DOCUMENT)
               and row["recorded_at"] > receipt["recorded_at"]
               for row in decoded["receipts"]):
            return hold("conflict", "CDE_TOPIC_BEFORE_SOURCE", container_id,
                        "Biên nhận chủ đề có trước phiên bản tài liệu làm căn cứ.")
        if container["state"] not in ("Shared", "Published") or container["etag"] != intent["base_etag"]:
            return hold("conflict", "CDE_BCF_BASE_MISMATCH", container_id,
                        "Trạng thái hoặc ETag của tài liệu gốc không khớp khi đối chiếu chủ đề BCF.")
        if not topic or topic["etag"] != receipt["result_etag"]:
            return hold("conflict", "CDE_TOPIC_READBACK_MISMATCH", intent["topic_guid"],
                        "Không tìm thấy chủ đề có đúng GUID và ETag ghi trong biên nhận.")
    elif (not reached or receipt["result_etag"] == intent["base_etag"]
          or container["etag"] != receipt["result_etag"]):
        return hold("conflict", "CDE_STATE_READBACK_MISMATCH", container_id,
                    "Chưa xác nhận được trạng thái đích và ETag mới theo biên nhận.")

    matched_key = receipt["operation_id"]
    return dict(status="recorded" if key == matched_key else "duplicate",
                receipt_id=receipt["receipt_id"], matched_key=matched_key, issues=[])
