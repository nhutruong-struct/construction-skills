"""Local Autodesk binding. The model cannot supply a PID, arbitrary method, path or program."""
import json
import re
import secrets
import time

from servers import native_pipe
from servers.catalog import Schema
from servers.native_schema import ALIASES, CHANGES, QUERIES, READ, variants
from servers.storage import check, encode, token


class _NotExecuted(ValueError):
    """A positive pre-execution refusal, never inferred from a timeout."""


_REFUSALS = {"OPERATOR_DECLINED", "PREVIEW_EXPIRED", "REQUEST_EXPIRED", "STALE_DOCUMENT",
             "HOST_BUSY", "UI_NOT_READY", "NO_ACTIVE_DOCUMENT", "DOCUMENT_SWITCHED",
             "DRAWING_NOT_ACTIVE", "AUTOCAD_BUSY", "DOCUMENT_BUSY", "REVIT_BUSY",
             "RECONNECT_DOCUMENT"}
_LOOKUP_ERRORS = {"RECEIPT_NOT_FOUND", "RECEIPT_PENDING", "HOST_TIMEOUT", "HOST_UNAVAILABLE",
                  "HOST_BUSY", "SESSION_CHANGED", "WRONG_PIPE_OWNER", "ADDIN_OUTDATED",
                  "UNSUPPORTED_PROTOCOL", "INVALID_HOST_IDENTITY", "NO_MATCHING_REPLY", "MISSING_NATIVE_RECEIPT"}
_VERIFY_WRITE = ("Tra native_receipt và đối chiếu tài liệu cùng lịch sử trong ứng dụng. Không gửi lại lệnh cũ. "
                 "Chỉ xem trước và duyệt đề xuất mới sau khi người vận hành xác nhận lệnh cũ "
                 "không còn chờ xử lý hay chạy và chưa tạo thay đổi.")


def preview_deadline(pin):
    deadline = pin.get("preview_expires")
    check(type(deadline) is int and time.time() < deadline <= int(time.time()) + 600, "PREVIEW_EXPIRED")
    return deadline


def _typed(value, allowed):
    check(isinstance(value, dict) and Schema(variants(allowed)).is_valid(value), "UNSUPPORTED_NATIVE_ARGUMENTS")
    fields = dict(value)
    action = fields.pop("action")
    check(all(not isinstance(v, str) or v.isprintable() for v in fields.values()), "CONTROL_CHARACTER")
    return action, fields


def call(ctx, host, stage, *, document_id="", revision="", action="", args=None, permit="",
         request_id=None, preview_expires=None):
    pid = ctx.native.get(host)
    check(pid and ctx.mode != "mock_mode", "HOST_NOT_PINNED")
    session = ""
    if stage != "status":
        head = f"{host}_{pid}_"
        session = document_id.removeprefix(head)
        check(document_id.startswith(head) and re.fullmatch("[a-f0-9]{32}", session), "WRONG_TARGET")
        check(re.fullmatch("[a-f0-9]{64}", revision), "INVALID_REVISION")
    if stage in {"preview", "execute"}:
        check(ctx.mode == "plan_and_approve", "PLAN_MODE_REQUIRED")
    if stage in {"query", "preview"} and getattr(ctx, "_native_sessions", {}).get(host) != document_id:
        # A client can retain a document_id across Hub upgrades. Probe the
        # protocol before sending any query or preview for an unverified pin.
        current = call(ctx, host, "status")
        check(current["session"] == session, "SESSION_CHANGED")
        check(current["revision"] == revision, "STALE_DOCUMENT")
    start = int(time.time())
    expires = start + 18
    if stage == "execute":
        expires = min(start + native_pipe.CONFIRM_SECONDS, preview_expires)
        if expires <= start:
            raise _NotExecuted("PREVIEW_EXPIRED")
    # A v1-compatible status request lets an old add-in answer without attempting any command.
    version = 1 if stage == "status" else native_pipe.PROTOCOL_VERSION
    message = dict(id=request_id or secrets.token_hex(16), host=host, version=version, stage=stage, action=action,
                   session=session, revision=revision, args=args or {}, permit=permit,
                   expires=expires)
    try:
        reply = native_pipe.exchange(host, pid, message)
    except native_pipe.NotSent as error:
        if stage == "execute":
            raise _NotExecuted(str(error)) from error
        raise
    check(isinstance(reply, dict) and reply.get("id") == message["id"], "NO_MATCHING_REPLY")
    native_pipe.verify_protocol(reply.get("protocol_version"))
    if reply.get("ok") is not True:
        reason = str(reply.get("error", ""))
        if (stage in {"execute", "receipt"} and reply.get("ok") is False
                and reply.get("not_executed") is True and reply.get("host") == host and reply.get("pid") == pid):
            if reason in _REFUSALS and reply.get("session") == session:
                raise _NotExecuted(reason)
            if (stage == "execute" and reason == "SESSION_CHANGED" and reply.get("requested_session") == session
                    and reply.get("session") != session and isinstance(reply.get("session"), str)
                    and re.fullmatch("[a-f0-9]{32}", reply["session"])):
                raise _NotExecuted(reason)
        raise ValueError(reason if re.fullmatch("[A-Z][A-Z0-9_]{1,75}", reason) else "HOST_REFUSED")
    check(reply.get("host") == host and reply.get("pid") == pid
          and re.fullmatch("[a-f0-9]{32}", str(reply.get("session", "")))
          and re.fullmatch("[a-f0-9]{64}", str(reply.get("revision", ""))), "INVALID_HOST_IDENTITY")
    if stage != "status":
        check(session == reply["session"], "SESSION_CHANGED")
        if stage not in {"execute", "receipt"}:
            check(revision == reply["revision"], "STALE_DOCUMENT")
    if stage == "preview":
        check(re.fullmatch("[a-f0-9]{32}", str(reply.get("permit", ""))), "MISSING_PREVIEW")
        preview_deadline(reply)
    check(isinstance(reply.get("rows"), list) and len(reply["rows"]) <= 200
          and all(isinstance(r, dict) for r in reply["rows"]), "INVALID_RESULT")
    if stage == "status":
        # Only an optimization. Every command still validates the protocol,
        # PID, session and revision at the host and on the reply.
        ctx._native_sessions = {**getattr(ctx, "_native_sessions", {}),
                                host: f"{host}_{pid}_{reply['session']}"}
    return reply


def _evidence(host, action, rows):
    for i, item in enumerate(rows):
        raw = encode(item).decode()
        # No truncation. Long rows are ordered chunks in the same paged report.
        for j in range(0, len(raw), 480):
            yield dict(subject=f"{host}-{i+1}", rule=action, outcome="info", detail=raw[j:j+480])


def _asset(ctx, key, *fields):
    source = ctx.json(key)
    check(isinstance(source, dict) and set(source) == set(fields), "INVALID_NATIVE_PROFILE")
    return source


def _request(ctx, name, args):
    if name in READ:
        return args["query"]
    if name == "native_propose":
        return args["change"]
    if name == "revit_query":
        return ctx.json(args["filter_id"])
    if name == "navis_propose_test":
        return dict(action="rerun", test_id=args["test_id"])
    if name == "revit_propose_elements":
        return dict(action="wall", **_asset(ctx, args["batch_id"], *CHANGES["revit"]["wall"]))
    if name == "revit_propose_parameters":
        return dict(action="parameter", **_asset(ctx, args["family_map_id"], "element_id"),
                    **_asset(ctx, args["bindings_id"], "guid", "value"))
    if name == "revit_propose_export":
        check(_asset(ctx, args["profile_id"], "profile")["profile"] == "default", "UNSUPPORTED_EXPORT_PROFILE")
        return dict(action="export", format=args["format"], **_asset(ctx, args["views_id"], "view_id"))
    if name == "docs_propose_sheets":
        check(ctx.json(args["tag_rules_id"]) == {"tags": []}, "TAGGING_UNAVAILABLE")
        return dict(action="sheet", **_asset(ctx, args["views_id"], "view_id"),
                    **_asset(ctx, args["sheet_template_id"], "number", "title", "titleblock_id", "x_mm", "y_mm"))
    raise ValueError("UNSUPPORTED_NATIVE_TOOL")


def run(ctx, name, args):
    if name == "native_receipt":
        return receipt(ctx, args["receipt_id"])
    if name == "native_status":
        host = args["host"]
        response = call(ctx, host, "status")
        pid = response["pid"]
        return dict(host=host, pid=pid, document_id=f"{host}_{pid}_{response['session']}",
                    revision=response["revision"], protocol_version=response["protocol_version"])
    target, rev = args["document_id"], args["revision"]
    host = READ.get(name) or (ALIASES[name][0] if name in ALIASES else target.split("_", 1)[0])
    check(host in ctx.native, "HOST_NOT_PINNED")
    read = name in READ or name == "revit_query"
    action, fields = _typed(_request(ctx, name, args), (QUERIES if read else CHANGES)[host])
    pin = dict(host=host, document_id=target, revision=rev, action=action, args=fields)
    reply = call(ctx, stage="query" if read else "preview", **pin)
    rows = reply["rows"]
    if read:
        rep = ctx.report(_evidence(host, action, rows))
        # Navisworks also annotates ordinary records with "truncated".
        # Only the page marker, AutoCAD summary and Navisworks test header
        # are non-items. Preserve all three in the evidence report.
        count = len(rows)
        if host == "revit" and rows and set(rows[-1]) == {"returned", "truncated"}:
            count -= 1
        if host == "autocad" and rows and {"count", "scope", "truncated"} <= rows[0].keys():
            count -= 1
        if host == "navisworks" and action == "results" and rows and "returned" in rows[0]:
            count -= 1
        result = dict(report_id=rep, count=count)
        if name == "revit_query":
            result["snapshot_id"] = ctx.save("snapshot", dict(**pin, report_id=rep))
        return result
    check(rows, "EMPTY_PREVIEW")
    proposal = token("prop")
    payload = encode({**pin, "permit": reply["permit"], "preview_expires": reply["preview_expires"]})
    with ctx.db(lock=True) as con:
        con.execute("INSERT INTO proposals VALUES(?,?,?,?,?,?)", (proposal, "native", payload, None, rev, 0))
        rep = ctx._report(con, token("rep"), _evidence(host, action, [pin, *rows]))
    result = dict(proposal_id=proposal, report_id=rep)
    if name == "revit_propose_elements":
        result.update(affected=1, conflicts=0)
    elif name == "revit_propose_parameters":
        result.update(affected=1)
    elif name == "revit_propose_export":
        result.update(files=1)
    elif name == "docs_propose_sheets":
        result.update(sheets=1, unplaced=0)
    return result


def validate_plan(ctx, body, staged):
    pin = json.loads(staged)
    check(body["review"]["tool"] in {*ALIASES, "native_propose"} and
          body["target"] == pin["document_id"] and body["revision"] == pin["revision"], "WRONG_NATIVE_TARGET")
    check(body.get("native") == {k: v for k, v in pin.items() if k != "permit"}, "NATIVE_PLAN_CHANGED")
    check(body["expires"] <= preview_deadline(pin), "PREVIEW_EXPIRED")
    check(pin["host"] in ctx.native and pin["document_id"].startswith(f"{pin['host']}_{ctx.native[pin['host']]}_"),
          "HOST_NOT_PINNED")
    _typed({"action": pin["action"], **pin["args"]}, CHANGES[pin["host"]])
    return pin


def reserve(con, ctx, body, plan_id, key, data):
    pin = validate_plan(ctx, body, data)
    # Persist an unknown-outcome receipt BEFORE sending. Even a killed Hub cannot replay a write.
    guard = "sent_" + body["proposal"]
    check(not con.execute("SELECT 1 FROM private WHERE id=?", (guard,)).fetchone(), "PROPOSAL_ALREADY_DISPATCHED")
    con.execute("INSERT INTO private VALUES(?,?,?,?)", (guard, "sent", encode(plan_id), time.time()))
    report = ctx._report(con, token("rep"), [dict(subject=body["target"], rule="NATIVE_PENDING",
                         outcome="unknown", detail=_VERIFY_WRITE)])
    pending = dict(receipt_id=token("receipt"), state="reconciliation_required", revision=None, report_id=report)
    con.execute("UPDATE plans SET receipt=?,used_key=? WHERE id=?", (encode(pending), key, plan_id))
    pin["request_id"] = secrets.token_hex(16)
    record = dict(pending, plan=body, request_id=pin["request_id"])
    con.execute("INSERT INTO private VALUES(?,?,?,?)",
                (pending["receipt_id"], "receipt", encode(record), time.time()))
    pin["preview_expires"] = body["expires"]
    return pin, pending


def receipt(ctx, receipt_id):
    record = ctx.get("receipt", receipt_id)
    body = record["plan"]
    check(body["project"] == ctx.project and body["action"] == "native", "NOT_NATIVE_RECEIPT")
    scope = body["native"]
    host = scope["host"]
    check(host in ctx.native and body["target"].startswith(f"{host}_{ctx.native[host]}_"), "HOST_NOT_PINNED")
    pending = {k: record[k] for k in ("receipt_id", "state", "revision", "report_id")}
    if record["state"] != "reconciliation_required":
        return dict(pending, reason=None)
    if "request_id" not in record:
        return dict(pending, reason="NO_REQUEST_ID")
    # Only the persisted intent selects the process and the original request.
    # A lookup never sends arguments or an execution permit.
    plan_id = ctx.get("sent", "sent_" + body["proposal"])
    pin = dict(host=host, document_id=body["target"], revision=body["revision"],
               action=scope["action"], request_id=record["request_id"])
    result = finish(ctx, body, plan_id, pin, pending, lookup=True)
    return {"reason": None, **result}


def finish(ctx, body, plan_id, pin, pending, *, lookup=False):
    try:
        response = call(ctx, stage="receipt" if lookup else "execute", **pin)
        check(response["rows"], "MISSING_NATIVE_RECEIPT")
        rows = list(_evidence(pin["host"], pin["action"], response["rows"]))
        result = dict(pending, state="committed", revision=response["revision"])
    except _NotExecuted as error:
        rows = [dict(subject=body["target"], rule="NATIVE_REFUSED", outcome="warning",
                     detail=f"{error}. No change executed. A new operation needs a new preview and approval.")]
        result = dict(pending, state="not_executed")
    except Exception as error:
        if lookup:
            # A busy, restarted or unreachable host cannot disprove a previous write.
            latest = ctx.get("receipt", pending["receipt_id"])
            result = {key: latest[key] for key in pending}
            if result["state"] == "reconciliation_required":
                reason = str(error) if isinstance(error, ValueError) else ""
                result["reason"] = reason if reason in _LOOKUP_ERRORS else "LOOKUP_FAILED"
            return result
        reason = str(error) if type(error) is ValueError and re.fullmatch("[A-Z0-9_]{2,76}", str(error)) else "NO_RECEIPT"
        rows = [dict(subject=body["target"], rule="NATIVE_DISPATCH", outcome="unknown",
                     detail=reason + ". " + _VERIFY_WRITE)]
        result = pending.copy()
    with ctx.db(lock=True) as con:
        current = con.execute("SELECT body,receipt FROM plans WHERE id=?", (plan_id,)).fetchone()
        check(current and current["body"] == encode(body), "NATIVE_PLAN_CHANGED")
        saved = json.loads(current["receipt"])
        check(saved["receipt_id"] == pending["receipt_id"], "RECEIPT_CHANGED")
        if saved["state"] != "reconciliation_required":
            return saved
        result["report_id"] = ctx._report(con, token("rep"), rows)
        con.execute("UPDATE plans SET receipt=? WHERE id=?", (encode(result), plan_id))
        con.execute("UPDATE private SET data=? WHERE id=? AND category='receipt'",
                    (encode(dict(result, plan=body, request_id=pin["request_id"])), result["receipt_id"]))
    return result
