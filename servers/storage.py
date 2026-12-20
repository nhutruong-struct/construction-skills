"""One local OS account, one project per stdio launch. Paths never cross MCP."""
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import hmac
import json
from pathlib import Path
import re
import secrets
import sqlite3
import time

MODES = ("read_only", "plan_and_approve", "mock_mode")
MAX_FILE = 32 * 1024 * 1024
MAX_PASTED_DRAFTS = 256
JOB_TTL = 86400
MAX_MODEL_ROWS = 25_000
MAX_MODEL_EVIDENCE = 16 * 1024 * 1024
FORMATS = {"json", "csv", "xlsx", "dxf", "ifc", "ids", "bcf", "bcfzip", "txt", "xml"}


def encode(value):
    if isinstance(value, bytes):
        return value
    try:
        return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                          separators=(",", ":")).encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError("INVALID_UNICODE · Kiểm ký tự Unicode và lưu lại dữ liệu UTF-8.") from exc


def stamp(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def token(prefix):
    return f"{prefix}_{secrets.token_hex(12)}"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def valid_id(key):
    check(isinstance(key, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}", key),
          "INVALID_ID")


class ModelEvidence:
    """Keep a bounded prefix while consuming the entire worker stream for its counts."""
    def __init__(self, rows):
        self.rows = rows
        self.total = self.stored = 0

    def __iter__(self):
        remaining = MAX_MODEL_EVIDENCE
        for row in self.rows:
            self.total += 1
            if self.stored >= MAX_MODEL_ROWS or remaining <= 0:
                continue
            if callable(row):
                row = row()
            remaining -= len(encode(row))
            if remaining >= 0:
                self.stored += 1
                yield row


class Project:
    def __init__(self, root, project="demo", mode="read_only", *, native=()):
        check(isinstance(project, str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,47}", project),
              "INVALID_PROJECT")
        check(mode in MODES, "INVALID_MODE")
        from servers.native_pipe import parse_targets
        check(not native or mode != "mock_mode", "MOCK_CANNOT_BIND_HOST")
        self.native = parse_targets(native)
        self.root, self.project, self.mode = Path(root).resolve(), project, mode
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        suffix = ".mock" if mode == "mock_mode" else ""
        self.path = self.root / f"{project}{suffix}.sqlite3"
        check(not self.path.is_symlink() and not self.path.is_junction(), "INVALID_STORE")
        with self.db() as con:
            con.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS assets(
                    id TEXT PRIMARY KEY, kind TEXT, digest TEXT, data BLOB, withdrawn INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY,total INTEGER);
                CREATE TABLE IF NOT EXISTS evidence(
                    report TEXT, position INTEGER, row_json TEXT, PRIMARY KEY(report,position));
                CREATE TABLE IF NOT EXISTS private(
                    id TEXT PRIMARY KEY, category TEXT, data BLOB, created REAL);
                CREATE TABLE IF NOT EXISTS proposals(
                    id TEXT PRIMARY KEY, kind TEXT, data BLOB, source TEXT, rev TEXT, undo INTEGER);
                CREATE TABLE IF NOT EXISTS plans(
                    id TEXT PRIMARY KEY, digest TEXT, body BLOB, expires REAL, approver TEXT,
                    used_key TEXT UNIQUE, receipt TEXT);
                CREATE TABLE IF NOT EXISTS jobs(
                    id TEXT PRIMARY KEY, operation TEXT, args BLOB, mode TEXT, status TEXT,
                    created REAL, updated REAL, attempts INTEGER, owner TEXT, result BLOB);
            """)
            con.execute("INSERT OR IGNORE INTO private VALUES('cursor','secret',?,?)",
                        (secrets.token_bytes(32), time.time()))
            self.secret = con.execute("SELECT data FROM private WHERE id='cursor'").fetchone()[0]

    @contextmanager
    def db(self, lock=False):
        con = sqlite3.connect(self.path, timeout=10)
        con.row_factory = sqlite3.Row
        try:
            with con:
                if lock:
                    con.execute("BEGIN IMMEDIATE")
                yield con
        finally:
            con.close()

    def save(self, category, value):
        key = token(category)
        with self.db() as con:
            con.execute("INSERT INTO private VALUES(?,?,?,?)", (key, category, encode(value), time.time()))
        return key

    def get(self, category, key, max_age=None):
        valid_id(key)
        with self.db() as con:
            row = con.execute("SELECT * FROM private WHERE category=? AND id=?", (category, key)).fetchone()
        check(row and (not max_age or time.time()-row["created"] < max_age), "NOT_FOUND_OR_EXPIRED")
        return json.loads(row["data"])

    def put(self, kind, data, key=None, *, normalized=False):
        # Only a worker producing a new JSON object can mark the number format.
        # Importing JSON bytes (even with the same contents) never copies this mark.
        if normalized:
            check(kind == "json" and key is None and isinstance(data, dict), "INVALID_NORMALIZED_ASSET")
        if isinstance(key, str):
            check(not re.fullmatch("paste_[0-9a-f]{64}", key), "RESERVED_PASTED_DRAFT_ID")
        with self.db(lock=True) as con:
            saved = self._put(con, kind, data, key)
            if normalized:
                con.execute("INSERT INTO private SELECT id, 'normalized_json', digest, ? "
                            "FROM assets WHERE id=?", (time.time(), saved))
            return saved

    def is_normalized(self, key):
        valid_id(key)
        with self.db() as con:
            return con.execute(
                "SELECT 1 FROM assets a JOIN private p ON p.id=a.id AND p.data=a.digest "
                "WHERE a.id=? AND a.kind='json' AND a.withdrawn=0 AND p.category='normalized_json'",
                (key,)).fetchone() is not None

    # Both non-mock modes share immutable inputs and the same project quota.
    # Releasing a slot keeps historical evidence and idempotent receipts readable.
    _ACTIVE_PASTES = """
        FROM assets a LEFT JOIN private p ON p.id=a.id AND p.category='released_paste'
        WHERE a.kind='json' AND a.withdrawn=0 AND a.id GLOB 'paste_*'
          AND length(a.id)=70 AND substr(a.id,7) NOT GLOB '*[^0-9a-f]*' AND p.id IS NULL
    """

    def pasted_drafts(self):
        check(self.mode != "mock_mode", "DRAFT_ADMIN_DENIED")
        with self.db() as con:
            rows = con.execute("SELECT a.id AS source_id, a.digest AS sha256 " + self._ACTIVE_PASTES
                               + " ORDER BY a.id")
            return [dict(row) for row in rows]

    def release_pasted(self, source_id, digest):
        """Local administrator only. Free one slot without mutating the source."""
        check(self.mode != "mock_mode", "DRAFT_ADMIN_DENIED")
        valid_id(source_id)
        with self.db(lock=True) as con:
            row = con.execute("SELECT a.digest " + self._ACTIVE_PASTES + " AND a.id=?",
                              (source_id,)).fetchone()
            check(row, "ACTIVE_PASTED_DRAFT_NOT_FOUND")
            check(row[0] == digest, "DRAFT_HASH_MISMATCH")
            con.execute("INSERT INTO private VALUES(?,?,?,?)",
                        (source_id, "released_paste", encode(digest), time.time()))
        return dict(source_id=source_id, sha256=digest, released=True)

    def put_pasted(self, request_digest, payload):
        """Keep distinct source receipts. Exact replays share an immutable asset."""
        check(re.fullmatch(r"[0-9a-f]{64}", request_digest), "INVALID_SOURCE_DIGEST")
        key = "paste_" + request_digest
        with self.db(lock=True) as con:
            if not con.execute("SELECT 1 FROM assets WHERE id=?", (key,)).fetchone():
                count = con.execute("SELECT COUNT(*) " + self._ACTIVE_PASTES).fetchone()[0]
                check(count < MAX_PASTED_DRAFTS,
                      "PASTED_DRAFT_LIMIT · Kho đã đủ bản nháp. Xem list-drafts, dùng release-draft hoặc bản kê ngoại tuyến.")
            return self._put(con, "json", payload, key)

    def _put(self, con, kind, data, key=None):
        key = key or token("file")
        valid_id(key)
        raw = encode(data)
        check(kind in FORMATS and len(raw) <= MAX_FILE, "UNSUPPORTED_FORMAT_OR_SIZE")
        digest = sha256(raw).hexdigest()
        row = con.execute("SELECT kind,digest,withdrawn FROM assets WHERE id=?", (key,)).fetchone()
        if row:
            check(tuple(row) == (kind, digest, 0), "IMMUTABLE_ID_USE_NEW_ID")
        else:
            con.execute("INSERT INTO assets VALUES(?,?,?,?,0)", (key, kind, digest, raw))
        return key

    def inspect(self, key):
        valid_id(key)
        with self.db() as con:
            row = con.execute("SELECT kind,digest FROM assets WHERE id=? AND withdrawn=0", (key,)).fetchone()
        check(row, "ASSET_NOT_FOUND")
        return dict(kind=row["kind"], revision=row["digest"], sha256=row["digest"])

    def kind(self, key):
        return self.inspect(key)["kind"]

    def revision(self, key):
        return self.inspect(key)["revision"]

    def read(self, key):
        valid_id(key)
        with self.db() as con:
            row = con.execute("SELECT digest,data FROM assets WHERE id=? AND withdrawn=0", (key,)).fetchone()
        check(row, "ASSET_NOT_FOUND")
        check(sha256(row["data"]).hexdigest() == row["digest"], "CORRUPT_ASSET")
        return row["data"]

    def json(self, key):
        check(self.kind(key) == "json", "EXPECTED_JSON")
        try:
            return json.loads(self.read(key).decode("utf-8-sig"))
        except UnicodeDecodeError as exc:
            raise ValueError("JSON_ENCODING_UTF8_REQUIRED · Lưu lại tệp JSON ở dạng UTF-8.") from exc
        except json.JSONDecodeError as exc:
            raise ValueError(f"JSON_INVALID · Kiểm cú pháp JSON ở dòng {exc.lineno}, cột {exc.colno}.") from exc

    def report(self, rows):
        key = token("rep")
        with self.db() as con:
            return self._report(con, key, rows)

    def model_report(self, rows, artifact=None):
        """Persist bounded IFC evidence and an optional complete companion JSON atomically."""
        if not isinstance(rows, ModelEvidence):
            rows = ModelEvidence(rows)
        # Keep the project writable for lease renewals and cancellation while
        # scanning. Only the final transfer and artifact need the project lock.
        with self.db() as con:
            report = self._report(con, token("rep"), rows, limit=MAX_MODEL_ROWS, stage=True)
            expected_asset = callable(artifact)
            if expected_asset:
                artifact = artifact()
            if rows.stored < rows.total:
                category = "incomplete_report"
            elif expected_asset and artifact is None:
                category = "incomplete_artifact"
            else:
                category = "complete_report"
            con.execute("INSERT INTO private VALUES(?,?,?,?)",
                        (report, category, encode(rows.total), time.time()))
            asset = self._put(con, "json", artifact) if artifact is not None else None
            return report, asset

    def _report(self, con, key, rows, *, limit=20_000, stage=False):
        insert = "INSERT INTO evidence VALUES(?,?,?)"
        if stage:
            con.execute("CREATE TEMP TABLE pending_evidence(report TEXT, position INTEGER, row_json TEXT)")
            insert = "INSERT INTO temp.pending_evidence VALUES(?,?,?)"
        count = 0
        batch = []
        for i, row in enumerate(rows):
            check(i < limit, "REPORT_TOO_LARGE_SPLIT_SCOPE")
            check(set(row) == {"subject", "rule", "outcome", "detail"}, "BAD_REPORT_ROW")
            try:
                valid_id(row["rule"])
            except ValueError as exc:
                raise ValueError(f"INVALID_ID · Kiểm rule ở dòng báo cáo {i+1}.") from exc
            check(row["outcome"] in {"pass", "fail", "unknown", "warning", "info"}, "BAD_OUTCOME")
            for k in ("subject", "detail"):
                check(isinstance(row[k], str) and 0 < len(row[k]) <= 512,
                      f"BAD_EVIDENCE · Kiểm {k} ở dòng báo cáo {i+1} (1–512 ký tự).")
            batch.append((key, i, encode(row).decode()))
            if len(batch) == 256:
                con.executemany(insert, batch)
                batch.clear()
            count += 1
        if batch:
            con.executemany(insert, batch)
        if stage:
            con.execute("INSERT INTO evidence SELECT report,position,row_json FROM temp.pending_evidence")
        con.execute("INSERT INTO reports VALUES(?,?)", (key, count))
        # Ordinary reports are complete or the transaction fails. Staged
        # reports get their marker after checking the companion file.
        if not stage:
            con.execute("INSERT INTO private VALUES(?,?,?,?)",
                        (key, "complete_report", encode(count), time.time()))
        return key

    def rows(self, key):
        valid_id(key)
        with self.db() as con:
            self._report_info(con, key, require_rows=True)
            return [json.loads(r[0]) for r in con.execute(
                "SELECT row_json FROM evidence WHERE report=? ORDER BY position", (key,))]

    def cursor(self, scope, pos, expiration=None):
        base = f"{pos}.{expiration or int(time.time()) + 3600}"
        sig = hmac.digest(self.secret, (scope + "|" + base).encode(), "sha256").hex()
        return base + "." + sig

    def offset(self, scope, cursor):
        if cursor is None:
            return 0
        check(isinstance(cursor, str) and re.fullmatch(r"\d{1,9}\.\d{10}\.[a-f0-9]{64}", cursor),
              "INVALID_CURSOR")
        pos, exp, _ = cursor.split(".")
        check(hmac.compare_digest(cursor, self.cursor(scope, int(pos), int(exp))) and int(exp) > time.time(),
              "INVALID_CURSOR")
        return int(pos)

    def _legacy_job_info(self, con, report_id, stored):
        """Only a durable marker can prove completeness. Jobs can show omissions."""
        found = None
        unknown = dict(truncated=None, report_count=None, stored_count=stored)
        for (raw,) in con.execute(
                "SELECT result FROM jobs WHERE mode=? AND status='done' AND created>? "
                "AND instr(CAST(result AS TEXT), ?) > 0", (self.mode, time.time() - JOB_TTL, report_id)):
            try:
                result = json.loads(raw)
            except (ValueError, RecursionError):
                continue
            data = result.get("data") if isinstance(result, dict) else None
            if not isinstance(data, dict) or data.get("report_id") != report_id:
                continue
            flag, total = data.get("truncated"), data.get("report_count")
            if total is None and flag is not True:
                # A report ID by itself says nothing about evidence omitted at the cap.
                continue
            count = data.get("stored_count", stored)
            if (type(count) is not int or count != stored
                    or flag is not None and type(flag) is not bool
                    or total is not None and (type(total) is not int or total < stored
                                              or total > stored and flag is False)):
                return unknown
            # Equal counts alone cannot attest that all evidence was retained.
            if flag is not True and total == stored:
                continue
            info = dict(truncated=True, report_count=total, stored_count=stored)
            if found is not None and found != info:
                return unknown
            found = info
        return found or unknown

    def _report_info(self, con, report_id, *, require_rows=False):
        row = con.execute(
            "SELECT r.total, p.category, p.data FROM reports r LEFT JOIN private p ON p.id=r.id "
            "AND p.category IN ('incomplete_report', 'incomplete_artifact', 'complete_report') WHERE r.id=?",
            (report_id,)).fetchone()
        check(row, "REPORT_NOT_FOUND")
        stored, category, original = row
        if require_rows:
            check(category in ("complete_report", "incomplete_artifact"),
                  "INCOMPLETE_REPORT_SPLIT_IFC_SCOPE · Chưa đủ căn cứ về số dòng. "
                  "Chạy lại từ nguồn đã kiểm. Với BCF, dùng bản sao IFC theo tầng hoặc bộ môn.")
        if category is None:
            return self._legacy_job_info(con, report_id, stored)
        total = json.loads(original)
        check(type(total) is int and total >= stored
              and (total > stored) == (category == "incomplete_report"), "CORRUPT_REPORT")
        return dict(truncated=category in ("incomplete_report", "incomplete_artifact"),
                    report_count=total, stored_count=stored)

    def report_info(self, report_id):
        valid_id(report_id)
        with self.db() as con:
            return self._report_info(con, report_id)

    def page(self, report_id, cursor, limit):
        valid_id(report_id)
        start = self.offset("report:"+report_id, cursor)
        check(1 <= limit <= 100, "BAD_LIMIT")
        with self.db() as con:
            info = self._report_info(con, report_id)
            out, size = [], 0
            for row in con.execute("SELECT row_json FROM evidence WHERE report=? AND position>=? "
                                   "ORDER BY position LIMIT ?", (report_id, start, limit)):
                size += len(row[0].encode("utf-8"))
                if size > 30000:
                    break
                out.append(json.loads(row[0]))
        pos = start + len(out)
        next_cursor = self.cursor("report:"+report_id, pos) if pos < info["stored_count"] else None
        return dict(rows=out, next_cursor=next_cursor, **info)

    def propose(self, kind, data, source_id=None, *, undo=False):
        check(self.mode == "plan_and_approve", "PLAN_MODE_REQUIRED")
        check(kind in {"bcf", "bcfzip", "dxf", "ifc"} and isinstance(data, bytes)
              and len(data) <= MAX_FILE, "BAD_PROPOSAL")
        key = token("prop")
        rev = self.revision(source_id) if source_id else None
        with self.db() as con:
            con.execute("INSERT INTO proposals VALUES(?,?,?,?,?,?)", (key, kind, data, source_id, rev, undo))
        return key
