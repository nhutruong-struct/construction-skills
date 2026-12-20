"""Create-only publishing to the project registry. Approval is never an MCP method."""
import getpass
from hashlib import sha256
import json
import time

from servers.storage import token, stamp, check, encode


def require_mode(ctx):
    check(ctx.mode == "plan_and_approve", "PLAN_MODE_REQUIRED")


def _evidence(con, report_id):
    """Hash every ordered evidence row, keeping only a bounded CLI preview."""
    report = con.execute("SELECT total FROM reports WHERE id=?", (report_id,)).fetchone()
    check(report, "REVIEW_REPORT_MISSING")
    preview, digest, count = [], sha256(b"["), 0
    for item in con.execute("SELECT row_json FROM evidence WHERE report=? ORDER BY position",
                            (report_id,)):
        if count:
            digest.update(b",")
        digest.update(item[0].encode("utf-8"))
        if count < 20:
            preview.append(json.loads(item[0]))
        count += 1
    digest.update(b"]")
    check(count == report[0], "REVIEW_INCOMPLETE")
    return {"report_id": report_id, "rows": count, "sha256": digest.hexdigest()}, preview


def bind_review(ctx, name, proposal_id, report_id):
    """Attach the validated tool result to its staged bytes, before returning the proposal ID."""
    require_mode(ctx)
    with ctx.db(lock=True) as con:
        check(con.execute("SELECT 1 FROM proposals WHERE id=?", (proposal_id,)).fetchone(),
              "PROPOSAL_NOT_FOUND")
        evidence, _ = _evidence(con, report_id)
        con.execute("INSERT INTO private VALUES(?,?,?,?)",
                    (proposal_id, "review", encode({"tool": name, **evidence}), time.time()))


def _review(con, proposal_id):
    row = con.execute("SELECT data FROM private WHERE id=? AND category='review'",
                      (proposal_id,)).fetchone()
    if row is None:
        # Low-level Project.propose calls have no tool report.
        return {"tool": "direct", "report_id": None, "rows": 0, "sha256": None}
    return json.loads(row[0])


def _preview(con, body):
    binding = _review(con, body["proposal"])
    check(binding == body.get("review"), "REVIEW_CHANGED_REPLAN")
    if binding["report_id"] is None:
        return []
    evidence, preview = _evidence(con, binding["report_id"])
    check(binding == {"tool": binding["tool"], **evidence}, "REVIEW_CHANGED_REPLAN")
    return preview


def _verify(con, ctx, plan_id, digest):
    row = con.execute("SELECT * FROM plans WHERE id=?", (plan_id,)).fetchone()
    check(row and row["digest"] == digest and sha256(row["body"]).hexdigest() == digest,
          "PLAN_HASH_MISMATCH")
    body = json.loads(row["body"])
    check(body["project"] == ctx.project, "WRONG_PROJECT")
    return row, body


def _fresh(con, body):
    _preview(con, body)
    p = con.execute("SELECT * FROM proposals WHERE id=?", (body["proposal"],)).fetchone()
    check(p and p["kind"] == body["kind"] and sha256(p["data"]).hexdigest() == body["digest"],
          "STALE_PROPOSAL")
    if p["kind"] == "native":
        check(body["action"] == "native" and p["rev"] == body["revision"], "STALE_NATIVE_PROPOSAL")
        return p
    if body["source"]:
        source = con.execute("SELECT digest FROM assets WHERE id=? AND withdrawn=0",
                             (body["source"],)).fetchone()
        check(source and source[0] == body["source_revision"], "STALE_REVISION")
    target = con.execute("SELECT digest FROM assets WHERE id=?", (body["target"],)).fetchone()
    if body["action"] == "create":
        check(not target and body["revision"] == "absent", "TARGET_EXISTS_OR_INVALID_REVISION")
    else:
        check(body["source"] == body["target"] and body["revision"] == body["source_revision"],
              "STALE_REVISION")
    return p


def plan_actions(ctx, target_id, revision, proposal_ids):
    require_mode(ctx)
    check(len(proposal_ids) == 1, "ONE_OUTPUT_PER_PLAN")
    expires = int(time.time()) + 600
    with ctx.db(lock=True) as con:
        p = con.execute("SELECT * FROM proposals WHERE id=?", (proposal_ids[0],)).fetchone()
        check(p, "PROPOSAL_NOT_FOUND")
        body = dict(project=ctx.project, version=2, proposal=p["id"], source=p["source"],
                    review=_review(con, p["id"]),
                    source_revision=p["rev"], target=target_id, revision=revision, kind=p["kind"],
                    action="withdraw" if p["undo"] else "create", expires=expires,
                    size=len(p["data"]), digest=sha256(p["data"]).hexdigest())
        if p["kind"] == "native":
            from servers import native
            body["action"] = "native"
            body["native"] = {k: v for k, v in json.loads(p["data"]).items() if k != "permit"}
            expires = body["expires"] = min(expires, native.preview_deadline(body["native"]))
            native.validate_plan(ctx, body, p["data"])
        _fresh(con, body)
        raw = encode(body)
        key, digest = token("plan"), sha256(raw).hexdigest()
        con.execute("INSERT INTO plans(id,digest,body,expires) VALUES(?,?,?,?)",
                    (key, digest, raw, expires))
        diff = ctx._report(con, token("rep"), [
            {"subject": target_id, "rule": field, "outcome": "info", "detail": str(value)}
            for field, value in body.items() if field != "native"] +
            ([{"subject": target_id, "rule": "native", "outcome": "info",
               "detail": body["native"]["action"] + " · read full evidence " + body["review"]["report_id"]}]
             if "native" in body else []))
    return dict(plan_id=key, plan_hash=digest, diff_id=diff, expires_at=stamp(expires),
                reversible=body["action"] == "create")


def inspect_plan(ctx, key):
    require_mode(ctx)
    with ctx.db() as con:
        row = con.execute("SELECT digest FROM plans WHERE id=?", (key,)).fetchone()
        check(row, "PLAN_NOT_FOUND")
        _, body = _verify(con, ctx, key, row[0])
        preview = _preview(con, body)
        return {"plan_hash": row[0], "scope": body, "preview": preview,
                "preview_truncated": len(preview) < body["review"]["rows"]}


def approve(ctx, key, digest):
    require_mode(ctx)
    with ctx.db(lock=True) as con:
        row, body = _verify(con, ctx, key, digest)
        check(not row["receipt"] and row["expires"] > time.time(), "EXPIRED_OR_USED")
        _fresh(con, body)
        con.execute("UPDATE plans SET approver=? WHERE id=?",
                    (getpass.getuser() + "@" + stamp(time.time()), key))
    return {"approved_plan": key}


def execute_plan(ctx, plan_id, plan_hash, idempotency_key):
    require_mode(ctx)
    with ctx.db(lock=True) as con:
        row, body = _verify(con, ctx, plan_id, plan_hash)
        if row["receipt"]:
            check(row["used_key"] == idempotency_key, "ALREADY_EXECUTED")
            return json.loads(row["receipt"])
        check(row["approver"], "HUMAN_APPROVAL_REQUIRED")
        check(row["expires"] > time.time(), "PLAN_EXPIRED")
        check(not con.execute("SELECT 1 FROM plans WHERE used_key=?", (idempotency_key,)).fetchone(),
              "KEY_REUSED")
        p = _fresh(con, body)
        if body["action"] == "native":
            from servers import native
            pin, pending = native.reserve(con, ctx, body, plan_id, idempotency_key, p["data"])
        else:
            if body["action"] == "create":
                rev = body["digest"]
                con.execute("INSERT INTO assets VALUES(?,?,?,?,0)", (body["target"], body["kind"], rev, p["data"]))
            else:
                con.execute("UPDATE assets SET withdrawn=1 WHERE id=?", (body["target"],))
                rev = None
            rep = ctx._report(con, token("rep"), [dict(subject=body["target"], rule="REGISTRY",
                              outcome="info", detail=body["action"] + " " + body["kind"])])
            result = dict(receipt_id=token("receipt"), state="committed", revision=rev, report_id=rep)
            con.execute("UPDATE plans SET receipt=?,used_key=? WHERE id=?",
                        (encode(result), idempotency_key, plan_id))
            con.execute("INSERT INTO private VALUES(?,?,?,?)",
                        (result["receipt_id"], "receipt", encode({**result, "plan": body}), time.time()))
            return result
    return native.finish(ctx, body, plan_id, pin, pending)


def prepare_revert(ctx, receipt_id, current_revision):
    require_mode(ctx)
    r = ctx.get("receipt", receipt_id)
    target = r["plan"]["target"]
    check(r["plan"]["action"] == "create" and r["revision"] == current_revision == ctx.revision(target),
          "STALE_REVISION")
    prop = ctx.propose(r["plan"]["kind"], b"", target, undo=True)
    rep = ctx.report([dict(subject=target, rule="WITHDRAW", outcome="warning",
                      detail="Chỉ thu hồi bản sao trong registry. Tệp đã tải ra ngoài vẫn còn.")])
    return dict(proposal_id=prop, conflicts=0, report_id=rep)
