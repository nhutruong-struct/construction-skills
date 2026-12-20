"""Persistent bounded queue for local read-only file jobs."""
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

from servers import runtime
from servers.storage import JOB_TTL, Project, check, encode, stamp, token

TTL = JOB_TTL
LEASE = 15
TIMEOUT = 300


def submit(ctx, name, args):
    check(name in runtime.HEAVY, "NOT_BACKGROUND_CAPABLE")
    runtime.validate(ctx, name, args)
    now, key = time.time(), token("job")
    with ctx.db(lock=True) as con:
        con.execute("DELETE FROM jobs WHERE mode=? AND created < ?", (ctx.mode, now - TTL))
        count = con.execute("SELECT count(*) FROM jobs WHERE mode=? AND status IN ('queued','running')",
                            (ctx.mode,)).fetchone()[0]
        check(count < 16, "QUEUE_FULL")
        con.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (key, name, encode(args), ctx.mode, "queued", now, now, 0, None, None))
    return key


def get(ctx, key):
    with ctx.db() as con:
        row = con.execute("SELECT * FROM jobs WHERE id=? AND mode=? AND created>?",
                          (key, ctx.mode, time.time() - TTL)).fetchone()
    check(row, "JOB_NOT_FOUND_OR_EXPIRED")
    return dict(row)


def cancel(ctx, key):
    get(ctx, key)
    with ctx.db(lock=True) as con:
        return bool(con.execute("UPDATE jobs SET status='cancelled', updated=? WHERE id=? AND mode=? "
                                "AND status IN ('queued','running')", (time.time(), key, ctx.mode)).rowcount)


def status(ctx, row):
    result = json.loads(row["result"]) if row["result"] else {}
    data = result.get("data", {})
    report = data.get("report_id")
    info = dict(truncated=None, report_count=None, stored_count=None)
    if report:
        info = ctx.report_info(report)
    return dict(state=row["status"], result_id=row["id"] if row["status"] in ("done", "error") else None,
                report_id=report, **info)


def task(row, create=False):
    state = row["status"]
    result = dict(resultType="task" if create else "complete", taskId=row["id"],
                  createdAt=stamp(row["created"]), lastUpdatedAt=stamp(row["updated"]),
                  ttlMs=TTL * 1000, status="working")
    if create or state in ("queued", "running"):
        result.update(pollIntervalMs=1000, statusMessage="queued" if create else state)
    elif state == "cancelled":
        result["status"] = "cancelled"
    elif state in ("error", "done"):
        value = json.loads(row["result"])
        result["status"] = "completed"
        result["result"] = tool_result(value)
    return result


def tool_result(value):
    error = "error" in value
    msg = value["error"] if error else encode(value["data"]).decode()
    return {"resultType": "complete", "isError": error,
            "content": [{"type": "text", "text": msg}],
            **({} if error else {"structuredContent": value["data"]})}


def _claim(ctx):
    now, lease = time.time(), token("lease")
    with ctx.db(lock=True) as con:
        con.execute("UPDATE jobs SET status='error',result=?,updated=? WHERE mode=? AND status='running' "
                    "AND updated<? AND attempts>=2",
                    (encode({"error": "WORKER_LOST"}), now, ctx.mode, now-LEASE))
        row = con.execute("SELECT * FROM jobs WHERE mode=? AND created>? AND "
                          "(status='queued' OR (status='running' AND updated<? AND attempts<2)) "
                          "ORDER BY created LIMIT 1", (ctx.mode, now-TTL, now-LEASE)).fetchone()
        if not row:
            return None
        con.execute("UPDATE jobs SET owner=?, status='running', attempts=attempts+1, updated=? "
                    "WHERE id=? AND mode=?", (lease, now, row["id"], ctx.mode))
        return row["id"], lease


def _finish(ctx, key, lease, value, retry=False):
    with ctx.db(lock=True) as con:
        status = "error" if "error" in value else "done"
        con.execute("UPDATE jobs SET status=CASE WHEN ? AND attempts<2 THEN 'queued' ELSE ? END, "
                    "result=?,updated=? WHERE id=? AND owner=? AND mode=? AND status='running'",
                    (retry, status, encode(value), time.time(), key, lease, ctx.mode))


def worker(ctx, key, lease):
    row = get(ctx, key)
    check(row["owner"] == lease and row["operation"] in runtime.HEAVY, "LEASE_LOST")
    try:
        data = runtime.run(ctx, row["operation"], json.loads(row["args"]))
        result = {"data": data}
    except Exception as exc:
        result = {"error": runtime.safe_error(exc)}
    _finish(ctx, key, lease, result)


class Runner:
    """One child at a time per hub. SQLite leases reject late results."""
    def __init__(self, ctx):
        self.ctx = ctx
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.loop, daemon=True)

    def start(self):
        self.thread.start()

    def close(self):
        self.stop.set()
        self.thread.join(5)

    def loop(self):
        while not self.stop.is_set():
            job = _claim(self.ctx)
            if not job:
                self.stop.wait(0.25)
                continue
            key, lease = job
            try:
                self.execute(key, lease)
            except Exception:
                _finish(self.ctx, key, lease, {"error": "WORKER_FAILED"}, True)

    def execute(self, key, lease):
        ctx = self.ctx
        start = time.monotonic()
        args = [sys.executable, "-B", "-m", "servers.jobs", str(ctx.root), ctx.project, ctx.mode, key, lease]
        with subprocess.Popen(args, cwd=Path(__file__).resolve().parents[1],
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL) as proc:
            try:
                while proc.poll() is None:
                    stopping = self.stop.wait(0.2)
                    with ctx.db() as con:
                        active = con.execute("UPDATE jobs SET updated=? WHERE id=? AND owner=? "
                                             "AND mode=? AND status='running'",
                                             (time.time(), key, lease, ctx.mode)).rowcount
                    if not active:
                        return
                    if stopping or time.monotonic()-start > TIMEOUT:
                        _finish(ctx, key, lease, {"error": "INTERRUPTED" if stopping else "TIMEOUT"}, stopping)
                        return
                if proc.returncode:
                    _finish(ctx, key, lease, {"error": "WORKER_EXITED"}, True)
            finally:
                if proc.poll() is None:
                    proc.kill()


if __name__ == "__main__":
    worker(Project(*sys.argv[1:4]), *sys.argv[4:6])
