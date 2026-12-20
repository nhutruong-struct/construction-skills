"""Exercise the isolated CDE example over HTTP on an ephemeral loopback port."""

from contextlib import redirect_stderr
from copy import deepcopy
from http.client import HTTPConnection
from io import StringIO
import socket
import unittest
from uuid import UUID

from examples.cde.sandbox import serve
from servers.cde_capture import collect, decode


def fixture(count=3):
    pin = dict(environment="sandbox", endpoint_id="LOCAL-CDE", project_id="DEMO",
               principal_id="READER", snapshot_id="sample-A", observed_at="2026-01-02T09:00:00Z",
               permissions=["read", "share"])
    containers = [dict(container_id=f"C{i}", filename=f"Plan{i}.ifc", revision="A", etag="etag-A",
                       state="Shared", suitability="S1", sha256="a" * 64, permissions=["read"])
                  for i in range(count)]
    topics = [dict(topic_guid=str(UUID(int=i + 1)), topic_id=f"T{i}", container_id=f"C{i}",
                   revision="A", etag="etag-A", payload_sha256="b" * 64)
              for i in range(count)]
    receipts = [dict(receipt_id=f"R{i}", operation_id=f"O{i}", principal_id="HISTORICAL",
                     action="sync_bcf", container_id=f"C{i}", revision="A", base_etag="etag-A",
                     result_etag="etag-B", topic_guid=topic["topic_guid"],
                     payload_sha256=topic["payload_sha256"], recorded_at="2026-01-02T08:00:00Z")
                for i, topic in enumerate(topics)]
    return dict(pin=pin, containers=containers, topics=topics, receipts=receipts)


def page_params(**changes):
    return dict(dict(snapshot_id="sample-A", cursor=None, limit=1), **changes)


def http(client, method, target, **kwargs):
    connection = HTTPConnection(*client.address, timeout=3)
    try:
        connection.request(method, target, **kwargs)
        with connection.getresponse() as response:
            return response.status, response.getheader("Location"), response.read()
    finally:
        connection.close()


class Sandbox(unittest.TestCase):
    def test_collect_paginates_end_to_end(self):
        snapshot = fixture()
        with serve(snapshot) as client:
            self.assertEqual(client.address[0], "127.0.0.1")
            self.assertGreater(client.address[1], 0)
            capture = collect(client.get, snapshot["pin"], page_size=2)
            self.assertEqual(client.requests, [
                ("GET", "status"), ("GET", "containers"), ("GET", "containers"),
                ("GET", "topics"), ("GET", "topics"), ("GET", "receipts"), ("GET", "receipts"),
                ("GET", "status"),
            ])
        self.assertEqual(decode(capture), snapshot)
        for resource in ("containers", "topics", "receipts"):
            first, last = capture[resource]
            self.assertEqual([len(first["rows"]), len(last["rows"])], [2, 1])
            self.assertEqual(first["total"], 3)
            self.assertIsInstance(first["next_cursor"], str)
            self.assertIsNone(last["next_cursor"])

    def test_empty_collections_and_full_page_at_limit(self):
        for count, expected in ((0, [0]), (100, [100]), (101, [100, 1]), (500, [100] * 5)):
            with self.subTest(count=count):
                snapshot = fixture(count)
                with serve(snapshot) as client:
                    capture = collect(client.get, snapshot["pin"])
                self.assertEqual(decode(capture), snapshot)
                for resource in ("containers", "topics", "receipts"):
                    self.assertEqual([len(page["rows"]) for page in capture[resource]], expected)

    def test_methods_rejected_and_history_unchanged(self):
        snapshot = fixture()
        original = deepcopy(snapshot)
        blocked = ("HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "CONNECT", "TRACE")
        with serve(snapshot) as client:
            for method in blocked:
                with self.subTest(method=method):
                    status, location, _ = http(client, method, "/receipts")
                    self.assertEqual(status, 405)
                    self.assertIsNone(location)
            self.assertEqual(client.requests, [(method, "receipts") for method in blocked])
            self.assertEqual(decode(collect(client.get, original["pin"])), original)
        self.assertEqual(snapshot, original)

    def test_private_snapshot_is_unchanged_by_caller(self):
        snapshot = fixture()
        original = deepcopy(snapshot)
        with serve(snapshot) as client:
            snapshot["pin"]["principal_id"] = "different"
            snapshot["containers"].clear()
            pin = client.get("status", {})
            pin["permissions"].clear()
            self.assertEqual(decode(collect(client.get, original["pin"])), original)
            client.requests.clear()
            self.assertEqual(client.requests[0], ("GET", "status"))

    def test_pin_changes_abort_at_first_or_last_status(self):
        snapshot = fixture()
        for field, value in (("snapshot_id", "sample-B"), ("principal_id", "ANOTHER")):
            changed = deepcopy(snapshot)
            changed["pin"][field] = value
            with self.subTest(field=field), serve(snapshot) as first, serve(changed) as second:
                with self.assertRaisesRegex(ValueError, "^CDE_PIN_CHANGED$"):
                    collect(second.get, snapshot["pin"])
                self.assertEqual(second.requests, [("GET", "status")])

                def changed_at_end(resource, params):
                    if resource == "status" and first.requests:
                        return second.get(resource, params)
                    return first.get(resource, params)

                with self.assertRaisesRegex(ValueError, "^CDE_PIN_CHANGED$"):
                    collect(changed_at_end, snapshot["pin"])
                self.assertEqual(first.requests,
                                 [("GET", resource) for resource in ("status", "containers", "topics", "receipts")])
                self.assertEqual(second.requests, [("GET", "status")] * 2)

    def test_cursor_is_bound_to_resource_and_server(self):
        snapshot = fixture()
        with serve(snapshot) as client, serve(snapshot) as another:
            first = client.get("containers", page_params())
            cursor = first["next_cursor"]
            second = client.get("containers", page_params(cursor=cursor, limit=2))
            self.assertEqual(second["rows"], snapshot["containers"][1:])
            self.assertIsNone(second["next_cursor"])
            for fake_client, resource, query in (
                (client, "containers", page_params(cursor="malformed")),
                (client, "topics", page_params(cursor=cursor)),
                (another, "containers", page_params(cursor=cursor)),
            ):
                with self.subTest(resource=resource), self.assertRaisesRegex(ValueError, "^CDE_SANDBOX_HTTP_400$"):
                    fake_client.get(resource, query)
            with self.assertRaisesRegex(ValueError, "^CDE_SANDBOX_HTTP_409$"):
                client.get("containers", page_params(snapshot_id="wrong-snapshot"))

    def test_incomplete_document_access_blocks_each_collection_before_disclosure(self):
        for key in ("containers", "topics", "receipts"):
            data = fixture()
            if key == "containers":
                data[key][-1]["permissions"] = []
            else:
                data[key][-1]["container_id"] = "unlisted"
            with self.subTest(key=key), serve(data) as client:
                self.assertEqual(client.get("status", {}), data["pin"])
                for resource in ("containers", "topics", "receipts"):
                    with self.assertRaisesRegex(ValueError, "^CDE_SANDBOX_HTTP_403$"):
                        client.get(resource, page_params())

    def test_pinned_identity_and_read_permission(self):
        snapshot = fixture()
        snapshot["pin"]["permissions"] = ["share"]
        with serve(snapshot) as client:
            self.assertEqual(client.get("status", {}), snapshot["pin"])
            with self.assertRaisesRegex(ValueError, "^CDE_SANDBOX_HTTP_403$"):
                client.get("containers", page_params())
            self.assertEqual(client.requests, [("GET", "status"), ("GET", "containers")])

    def test_client_refuses_extra_parameters_and_non_resource_targets(self):
        with serve(fixture()) as client:
            for resource, query in (
                ("https://example.invalid/status", {}),
                ("status?token=sentinel", {}),
                ("status", {"token": "sentinel"}),
                ("containers", page_params(principal_id="someone-else")),
                ("containers", page_params(cursor="../something")),
                ("containers", page_params(limit=True)),
                ("containers", page_params(limit=101)),
            ):
                with self.subTest(resource=resource), self.assertRaisesRegex(
                    ValueError, "^CDE_SANDBOX_INVALID_REQUEST$"
                ):
                    client.get(resource, query)
            self.assertEqual(client.requests, [])

    def test_raw_requests_have_no_credentials_redirects_or_sensitive_logs(self):
        stderr = StringIO()
        with redirect_stderr(stderr), serve(fixture()) as client:
            attempts = (
                ("GET", "/status?token=sentinel", {}, 400, ("GET", "status")),
                ("GET", "/status", {"headers": {"Authorization": "sentinel"}}, 400, ("GET", "status")),
                ("GET", "/status", {"headers": {"Host": "sentinel.invalid"}}, 400, ("GET", "status")),
                ("GET", "http://sentinel.invalid/status", {}, 404, ("GET", "unknown")),
                ("GET", "//status", {}, 404, ("GET", "unknown")),
                ("GET", "/redirect/sentinel", {}, 404, ("GET", "unknown")),
                ("GET", "/topics?snapshot_id=sample-A&cursor=&limit=1&limit=2", {}, 400, ("GET", "topics")),
                ("GET", "/topics?snapshot_id=sample-A&cursor=sentinel&limit=1", {}, 400, ("GET", "topics")),
                ("POST", "/receipts", {"body": b"sentinel"}, 405, ("POST", "receipts")),
                ("sentinel", "/sentinel", {}, 405, ("UNKNOWN", "unknown")),
            )
            for method, target, kwargs, expected_status, _ in attempts:
                status, location, body = http(client, method, target, **kwargs)
                self.assertEqual(status, expected_status)
                self.assertIsNone(location)
                self.assertNotIn(b"sentinel", body)
            self.assertEqual(client.requests, [entry[-1] for entry in attempts])
        self.assertEqual(stderr.getvalue(), "")

    def test_invalid_fixture_rejected_before_serving(self):
        fixture_with_url = fixture()
        fixture_with_url["pin"]["endpoint_id"] = "https://example.invalid"
        fixture_with_credentials = fixture()
        fixture_with_credentials["receipts"][0]["token"] = "sentinel"
        for snapshot in (fixture_with_url, fixture_with_credentials, fixture(501)):
            with self.assertRaisesRegex(ValueError, "^CDE_SANDBOX_INVALID_FIXTURE$"):
                with serve(snapshot):
                    self.fail("invalid fixture was served")

    def test_context_closes_the_socket_and_invalidates_client_on_error(self):
        with self.assertRaisesRegex(RuntimeError, "^test exit$"):
            with serve(fixture()) as client:
                self.assertEqual(client.get("status", {})["snapshot_id"], "sample-A")
                raise RuntimeError("test exit")
        with self.assertRaises(OSError):
            with socket.create_connection(client.address, timeout=0.3):
                self.fail("CDE sandbox is still accepting connections")
        with self.assertRaisesRegex(ValueError, "^CDE_SANDBOX_CLOSED$"):
            client.get("status", {})


if __name__ == "__main__":
    unittest.main()
