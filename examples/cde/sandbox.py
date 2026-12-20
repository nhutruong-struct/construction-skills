"""Loopback-only HTTP fixture for the synthetic, read-only CDE example."""

from contextlib import contextmanager
from copy import deepcopy
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler
import json
import re
from secrets import token_hex
from socketserver import TCPServer
from threading import Thread
from urllib.parse import parse_qs, urlencode


_HOST = "127.0.0.1"
_TIMEOUT = 3
_PIN_FIELDS = set("environment endpoint_id project_id principal_id snapshot_id observed_at permissions".split())
_ROW_FIELDS = {
    "containers": set("container_id filename revision etag state suitability sha256 permissions".split()),
    "topics": set("topic_guid topic_id container_id revision etag payload_sha256".split()),
    "receipts": set(("receipt_id operation_id principal_id action container_id revision "
                     "base_etag result_etag topic_guid payload_sha256 recorded_at").split()),
}
_ROUTES = {f"/{resource}": resource for resource in ("status", *_ROW_FIELDS)}
_PAGE_PARAMS = {"snapshot_id", "cursor", "limit"}
_METHODS = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "CONNECT", "TRACE"}
_CREDENTIAL_HEADERS = ("Authorization", "Proxy-Authorization", "Cookie")


def _is_code(value):
    return (type(value) is str and ".." not in value
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value) is not None)


def _fixture_record(record, fields):
    if type(record) is not dict or record.keys() != fields:
        raise ValueError("CDE_SANDBOX_INVALID_FIXTURE")
    for name, value in record.items():
        if name == "permissions":
            valid = (type(value) is list and len(value) <= 5
                     and all(type(item) is str and item in ("read", "share", "publish", "archive", "sync_bcf")
                             for item in value))
        elif name in ("recorded_at", "observed_at"):
            valid = type(value) is str and re.fullmatch(
                r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value
            )
        else:
            valid = _is_code(value) or (name == "topic_guid" and value is None)
        if not valid:
            raise ValueError("CDE_SANDBOX_INVALID_FIXTURE")


def _fixture(snapshot):
    if type(snapshot) is not dict or snapshot.keys() != {"pin", *_ROW_FIELDS}:
        raise ValueError("CDE_SANDBOX_INVALID_FIXTURE")
    _fixture_record(snapshot["pin"], _PIN_FIELDS)
    if snapshot["pin"]["environment"] != "sandbox":
        raise ValueError("CDE_SANDBOX_INVALID_FIXTURE")
    for resource, fields in _ROW_FIELDS.items():
        rows = snapshot[resource]
        if type(rows) is not list or len(rows) > 500:
            raise ValueError("CDE_SANDBOX_INVALID_FIXTURE")
        for row in rows:
            _fixture_record(row, fields)
    return deepcopy(snapshot)


class _SandboxClient:
    def __init__(self, port, requests):
        self._port = port
        self._requests = requests
        self._closed = False

    @property
    def address(self):
        """Local socket address for HTTP checks."""
        return _HOST, self._port

    @property
    def requests(self):
        """Only method and resource labels, with unknown values replaced."""
        return list(self._requests)

    def get(self, resource, params):
        if self._closed:
            raise ValueError("CDE_SANDBOX_CLOSED")
        if (type(resource) is not str or resource not in ("status", *_ROW_FIELDS)
                or type(params) is not dict):
            raise ValueError("CDE_SANDBOX_INVALID_REQUEST")
        target = f"/{resource}"
        if resource == "status":
            if params:
                raise ValueError("CDE_SANDBOX_INVALID_REQUEST")
        else:
            if (params.keys() != _PAGE_PARAMS or not _is_code(params["snapshot_id"])
                    or (params["cursor"] is not None and not _is_code(params["cursor"]))
                    or type(params["limit"]) is not int or not 1 <= params["limit"] <= 100):
                raise ValueError("CDE_SANDBOX_INVALID_REQUEST")
            target += "?" + urlencode(dict(params, cursor=params["cursor"] or ""))
        connection = HTTPConnection(_HOST, self._port, timeout=_TIMEOUT)
        try:
            connection.request("GET", target)
            with connection.getresponse() as response:
                if response.status != 200:
                    raise ValueError(f"CDE_SANDBOX_HTTP_{response.status}")
                return json.load(response)
        except (OSError, HTTPException, json.JSONDecodeError, UnicodeError):
            raise ValueError("CDE_SANDBOX_TRANSPORT_ERROR") from None
        finally:
            connection.close()


@contextmanager
def serve(snapshot):
    """Serve a private copy of one flat synthetic snapshot for the life of the context."""
    data = _fixture(snapshot)
    pin = data["pin"]
    requests = []
    readable = {c["container_id"] for c in data["containers"] if "read" in c["permissions"]}
    can_read = ("read" in pin["permissions"] and all(row["container_id"] in readable
                for resource in _ROW_FIELDS for row in data[resource])
                and len(readable) == len(data["containers"]))
    tokens = {resource: [None] + [token_hex(16) for _ in range(1, len(data[resource]))]
              for resource in _ROW_FIELDS}
    offsets = {resource: {token: i for i, token in enumerate(cursor_list) if i}
               for resource, cursor_list in tokens.items()}

    class Handler(BaseHTTPRequestHandler):
        timeout = _TIMEOUT

        def handle(self):
            try:
                super().handle()
            except ConnectionError:
                self.close_connection = True

        def log_message(self, format, *args):
            pass

        def _reply(self, code, value):
            body = json.dumps(value).encode("ascii")
            self.send_response_only(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            if code == 405:
                self.send_header("Allow", "GET")
            self.end_headers()
            self.close_connection = True
            if self.command != "HEAD":
                self.wfile.write(body)

        def send_error(self, code, message=None, explain=None):
            self._reply(code, {"error": "CDE_SANDBOX_REQUEST_REJECTED"})

        def parse_request(self):
            if not super().parse_request():
                return False
            # Use the original target so //status cannot become an alias for /status.
            path, separator, self.query = self.requestline.split()[1].partition("?")
            self.resource = _ROUTES.get(path)
            requests.append((self.command if self.command in _METHODS else "UNKNOWN",
                             self.resource or "unknown"))
            if self.command != "GET":
                self.send_error(405)
                return False
            if self.resource is None:
                self.send_error(404)
                return False
            if (self.headers.get_all("Host") != [f"{_HOST}:{self.server.server_address[1]}"]
                    or any(header in self.headers for header in _CREDENTIAL_HEADERS)
                    or "Transfer-Encoding" in self.headers
                    or self.headers.get_all("Content-Length") not in (None, ["0"])
                    or (self.resource == "status" and separator)):
                self.send_error(400)
                return False
            return True

        def do_GET(self):
            if self.resource == "status":
                self._reply(200, pin)
                return
            if not can_read:
                self.send_error(403)
                return
            try:
                query = parse_qs(self.query, strict_parsing=True, keep_blank_values=True,
                                 max_num_fields=3)
            except ValueError:
                self.send_error(400)
                return
            if query.keys() != _PAGE_PARAMS or any(len(values) != 1 for values in query.values()):
                self.send_error(400)
                return
            snapshot_id, cursor, limit = (query[name][0] for name in ("snapshot_id", "cursor", "limit"))
            start = offsets[self.resource].get(cursor) if cursor else 0
            if (not _is_code(snapshot_id) or start is None
                    or re.fullmatch(r"[1-9][0-9]?|100", limit) is None):
                self.send_error(400)
                return
            if snapshot_id != pin["snapshot_id"]:
                self.send_error(409)
                return
            rows = data[self.resource]
            stop = start + int(limit)
            next_cursor = tokens[self.resource][stop] if stop < len(rows) else None
            self._reply(200, dict(resource=self.resource, snapshot_id=snapshot_id, total=len(rows),
                                  rows=rows[start:stop], next_cursor=next_cursor))

    # TCPServer binds to the numeric address without a hostname lookup.
    with TCPServer((_HOST, 0), Handler) as server:
        client = _SandboxClient(server.server_address[1], requests)
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        worker.start()
        try:
            yield client
        finally:
            client._closed = True
            server.shutdown()
            worker.join()
