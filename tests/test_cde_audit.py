"""Independent end-to-end sandbox cases. All inputs live in memory."""
from hashlib import sha256
from itertools import product
import json
import unittest

from servers.cde_review import evaluate


STEPS = {"share": ("WIP", "Shared"), "publish": ("Shared", "Published"),
         "archive": ("Published", "Archived"), "sync_bcf": ("Shared", "Shared")}
SUIT = {"WIP": "S0", "Shared": "S1", "Published": "A1", "Archived": "Z1"}
GUID = "a8aa630c-abad-41a8-8346-acf0e815e2aa"


def canonical_hash(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256(data.encode()).hexdigest()


class Delivery:
    project = "audit"

    def __init__(self, action="publish", *, completed=False):
        source, target = STEPS[action]
        bcf = action == "sync_bcf"
        state = target if completed else source
        scope = dict(project_id=self.project, endpoint_id="lab", principal_id="user1")
        self.pin = dict(scope, environment="sandbox", snapshot_id="snap",
                        observed_at="2026-10-12T10:00:00Z", permissions=["read", action])
        self.document = b"ISO-10303-21;\nEND-ISO-10303-21;\n"
        digest = sha256(self.document).hexdigest()
        self.doc = dict(container_id="C1", revision="R2", filename="P-M-01.ifc", sha256=digest,
                        state=state, suitability=SUIT[state], permissions=[action, "read"],
                        etag="v3" if completed and not bcf else "v2")
        self.payload = dict(project_id=self.project, container_id="C1", revision="R2",
                            document_sha256=digest, topic_guid=GUID, title="Lỗ chờ",
                            description="Kiểm tra", type="Issue", priority="normal",
                            status="Open", action="create")
        payload_hash = canonical_hash(self.payload) if bcf else digest
        common = dict(container_id="C1", revision="R2", operation_id="op1", base_etag="v2",
                      action=action, topic_guid=GUID if bcf else None, payload_sha256=payload_hash)
        self.intent = dict(scope, **common, target_suitability=SUIT[target],
                           document_sha256=digest, attempt="none")
        self.receipt = dict(common, principal_id="user1", receipt_id="rec1",
                            result_etag="t1" if bcf else "v3", recorded_at="2026-10-12T09:30:00Z")
        self.topic = dict(container_id="C1", revision="R2", topic_guid=GUID, topic_id="T1",
                          etag="t1", payload_sha256=payload_hash)
        self.capture = dict(pin=self.pin)
        self.pages("containers", [self.doc])
        self.pages("topics", [self.topic] if completed and bcf else [])
        self.pages("receipts", [self.receipt] if completed else [])
        self.bep = dict(prefix="P", revisions=["R2"], states={k: [v] for k, v in SUIT.items()})
        self.matrix = b"discipline,loin,owner\nM,L2,An\n"
        self.manifest = ("filename,revision,state,suitability,discipline,loin,owner\n"
                         f"P-M-01.ifc,R2,{target},{SUIT[target]},M,L2,An\n").encode()
        self.args = dict(capture_id="capture", intent_id="intent", document_id="document",
                         payload_id="payload" if bcf else None, bep_id="bep",
                         matrix_id="matrix", manifest_id="manifest")

    def pages(self, resource, rows):
        # Keep competing receipts on separate pages.
        self.capture[resource] = [
            dict(resource=resource, snapshot_id="snap", total=len(rows), rows=rows[i:i + 1],
                 next_cursor=f"next{i}" if i + 1 < len(rows) else None)
            for i in range(max(1, len(rows)))]

    def kind(self, key):
        return {"document": "ifc", "matrix": "csv", "manifest": "csv"}.get(key, "json")

    def read(self, key):
        data = getattr(self, key)
        return data if isinstance(data, bytes) else json.dumps(data, indent=2).encode()


class DeliveryAudit(unittest.TestCase):
    def review(self, case, status, *codes):
        result = evaluate(case, case.args)
        self.assertEqual(result["status"], status, result["issues"])
        self.assertIs(result["sandbox"], True)
        for key in ("sent", "write_allowed", "verified_remote"):
            self.assertIs(result[key], False)
        self.assertTrue(set(codes) <= {i["code"] for i in result["issues"]}, result["issues"])
        return result

    def test_observed_results_and_duplicates_for_all_actions(self):
        for action, (_, target) in STEPS.items():
            with self.subTest(action=action):
                case = Delivery(action, completed=True)
                case.intent["attempt"] = "unknown"
                result = self.review(case, "recorded")
                self.assertEqual((result["target"], result["state"]), (target, target))
                self.assertEqual(result["issues"], [])
                expected = {k: canonical_hash(getattr(case, k)) for k in ("bep", "capture", "intent")}
                for k in ("document", "matrix", "manifest"):
                    expected[k] = sha256(case.read(k)).hexdigest()
                if action == "sync_bcf":
                    expected["payload"] = canonical_hash(case.payload)
                self.assertEqual(result["fingerprints"], expected)
                case.intent["operation_id"] = "op2"
                duplicate = self.review(case, "duplicate")
                for evidence in (result, duplicate):
                    self.assertEqual((evidence["receipt_id"], evidence["matched_key"]), ("rec1", "op1"))

    def test_missing_receipt_before_and_after(self):
        for action in STEPS:
            with self.subTest(action=action):
                case = Delivery(action)
                self.assertEqual(self.review(case, "review_only")["issues"], [])
                case.intent["attempt"] = "unknown"
                self.review(case, "uncertain", "CDE_UNKNOWN_ATTEMPT")
                case = Delivery(action, completed=True)
                case.pages("receipts", [])
                result = self.review(case, "uncertain", "CDE_RESULT_WITHOUT_RECEIPT")
                self.assertIsNone(result["receipt_id"])

    def test_receipt_alone_does_not_confirm_state_or_topic(self):
        for action in STEPS:
            with self.subTest(action=action):
                case = Delivery(action)
                case.pages("receipts", [case.receipt])
                self.review(case, "conflict")

    def test_transition_matrix(self):
        for action in ("share", "publish", "archive"):
            source, target = STEPS[action]
            valid = {(source, "v2", False): "review_only",
                     (target, "v3", False): "uncertain",
                     (target, "v3", True): "recorded"}
            for state, etag, receipt in product(SUIT, ("v2", "v3"), (False, True)):
                with self.subTest(action=action, state=state, etag=etag, receipt=receipt):
                    case = Delivery(action, completed=receipt)
                    case.doc.update(state=state, etag=etag, suitability=SUIT[state])
                    self.review(case, valid.get((state, etag, receipt), "conflict"))

    def test_competing_receipts_across_pages(self):
        for action in STEPS:
            with self.subTest(action=action):
                case = Delivery(action, completed=True)
                other = dict(case.receipt, receipt_id="rec2", operation_id="op2", result_etag="other")
                for pair in ([case.receipt, other], [other, case.receipt]):
                    case.pages("receipts", pair)
                    result = self.review(case, "conflict")
                    self.assertIsNone(result["receipt_id"])
                    self.assertEqual(result["counts"]["receipts"], 2)
                case.capture["receipts"][1]["snapshot_id"] = "different"
                with self.assertRaisesRegex(ValueError, "CDE_SNAPSHOT_CHANGED"):
                    evaluate(case, case.args)

    def test_current_document_version_cannot_already_have_been_consumed(self):
        for action in ("share", "sync_bcf"):
            with self.subTest(action=action):
                case = Delivery(action, completed=True)
                later = dict(case.receipt, receipt_id="rec2", operation_id="op2", action="publish",
                             base_etag=case.doc["etag"], result_etag="v4", recorded_at="2026-10-12T09:40:00Z",
                             topic_guid=None, payload_sha256=case.doc["sha256"])
                case.pages("receipts", [case.receipt, later])
                self.review(case, "conflict", "CDE_INCONSISTENT_HISTORY")

    def test_previous_transition_must_agree_with_source(self):
        case = Delivery("publish")
        prev = dict(case.receipt, action="share", operation_id="op0", receipt_id="rec0",
                    base_etag="v1", result_etag="v2")
        case.pages("receipts", [prev])
        self.review(case, "review_only")
        for change in (dict(action="archive"), dict(payload_sha256="1" * 64)):
            with self.subTest(change=change):
                case.pages("receipts", [dict(prev, **change)])
                self.review(case, "conflict", "CDE_INCONSISTENT_HISTORY")

    def test_archive_history_depends_on_recorded_times_and_versions_not_page_order(self):
        case = Delivery("archive", completed=True)
        share = dict(case.receipt, action="share", operation_id="opS", receipt_id="recS",
                     base_etag="v0", result_etag="v1", recorded_at="2026-10-12T09:10:00Z")
        publish = dict(case.receipt, action="publish", operation_id="opP", receipt_id="recP",
                       base_etag="v1", result_etag="v2", recorded_at="2026-10-12T09:20:00Z")
        case.pages("receipts", [case.receipt, publish, share])
        self.review(case, "recorded")
        for change in (dict(recorded_at="2026-10-12T09:21:00Z"), dict(result_etag="vX"),
                       dict(base_etag="v3")):
            with self.subTest(change=change):
                case.pages("receipts", [case.receipt, publish, dict(share, **change)])
                self.review(case, "conflict", "CDE_INCONSISTENT_HISTORY")

    def test_topic_cannot_predate_its_base_version(self):
        for action, state in (("share", "Shared"), ("publish", "Published")):
            with self.subTest(state=state):
                case = Delivery("sync_bcf", completed=True)
                case.doc.update(state=state, suitability=SUIT[state])
                case.intent["target_suitability"] = SUIT[state]
                case.manifest = case.manifest.replace(b"Shared,S1", f"{state},{SUIT[state]}".encode())
                prev = dict(case.receipt, action=action, operation_id="op0", receipt_id="rec0",
                            base_etag="v1", result_etag="v2", topic_guid=None,
                            payload_sha256=case.doc["sha256"], recorded_at="2026-10-12T09:20:00Z")
                case.pages("receipts", [case.receipt, prev])
                self.review(case, "recorded")
                prev["recorded_at"] = case.receipt["recorded_at"]
                self.review(case, "recorded")
                prev["recorded_at"] = "2026-10-12T09:35:00Z"
                self.review(case, "conflict", "CDE_TOPIC_BEFORE_SOURCE")
                if state == "Published":
                    # Missing publish evidence cannot make a topic older than share valid.
                    prev.update(action="share", base_etag="v0", result_etag="v1")
                    self.review(case, "conflict", "CDE_TOPIC_BEFORE_SOURCE")
                    prev["recorded_at"] = "2026-10-12T09:20:00Z"
                    self.review(case, "recorded")

    def test_project_and_container_permissions_intersect(self):
        for key in ("pin", "doc"):
            with self.subTest(key=key):
                case = Delivery(completed=True)
                source = getattr(case, key)
                source["permissions"] = ["read", "share"]
                result = self.review(case, "denied", "CDE_ACTION_DENIED")
                self.assertEqual(result["effective_permissions"], ["read"])
                source["permissions"] = ["publish"]
                with self.assertRaisesRegex(ValueError, "CDE_READ_DENIED"):
                    evaluate(case, case.args)

    def test_source_scope_and_binding(self):
        for key in ("project_id", "principal_id", "endpoint_id"):
            case = Delivery()
            case.intent[key] = "other"
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, "CDE_SCOPE_MISMATCH"):
                evaluate(case, case.args)
        case = Delivery()
        case.project = "other"
        with self.assertRaisesRegex(ValueError, "CDE_SCOPE_MISMATCH"):
            evaluate(case, case.args)
        case = Delivery()
        case.args["intent_id"] = "capture"
        with self.assertRaisesRegex(ValueError, "DISTINCT_SOURCE_IDS_REQUIRED"):
            evaluate(case, case.args)

    def test_duplicate_json_fields_never_silently_overwrite_evidence(self):
        for key in ("capture", "intent", "bep", "payload"):
            case = Delivery("sync_bcf", completed=True)
            raw = case.read(key)
            first_field = next(iter(getattr(case, key)))
            setattr(case, key, ('{"' + first_field + '":null,').encode() + raw[1:])
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "DUPLICATE_JSON_FIELD"):
                evaluate(case, case.args)

    def test_document_and_version_conflicts(self):
        case = Delivery(completed=True)
        case.document += b" "
        self.review(case, "conflict", "CDE_HASH")
        case = Delivery()
        case.doc.update(revision="R1", etag="v1", state="WIP", suitability="S0")
        self.review(case, "conflict", "CDE_REVISION", "CDE_STALE_ETAG", "CDE_TRANSITION")
        case = Delivery("archive")
        case.pages("containers", [case.doc, dict(case.doc, container_id="C2", filename="p-m-01.IFC")])
        self.review(case, "conflict", "CDE_AMBIGUOUS_FILENAME")

    def test_manifest_bep_and_assignment_are_independent_gates(self):
        case = Delivery()
        case.manifest = case.manifest.replace(b"01.ifc", b"02.ifc")
        case.matrix = case.matrix.replace(b"L2", b"L3")
        case.bep["states"]["Shared"] = ["S2"]
        self.review(case, "hold", "CDE_MANIFEST", "CDE_OWNER", "CDE_SOURCE_BEP")
        case.manifest += case.manifest.splitlines(keepends=True)[1]
        with self.assertRaisesRegex(ValueError, "CDE_ONE_DELIVERY_REQUIRED"):
            evaluate(case, case.args)

    def test_topic_identity_and_payload_even_with_matching_receipt(self):
        case = Delivery("sync_bcf", completed=True)
        case.payload["description"] = "Khác"
        self.review(case, "conflict", "CDE_TOPIC_CONTENT")
        case.payload["project_id"] = "other"
        digest = canonical_hash(case.payload)
        for row in (case.intent, case.receipt, case.topic):
            row["payload_sha256"] = digest
        self.review(case, "conflict", "CDE_TOPIC_CONTENT")
        case.payload["status"] = "Closed"
        with self.assertRaisesRegex(ValueError, "CDE_TOPIC_NOT_DRAFT"):
            evaluate(case, case.args)

    def test_topic_readback_is_distinct_from_document(self):
        case = Delivery("sync_bcf", completed=True)
        self.assertEqual(self.review(case, "recorded")["etag"], "v2")
        case.topic["etag"] = "v2"
        self.review(case, "conflict", "CDE_TOPIC_READBACK_MISMATCH")
        case.topic.update(etag="t1", revision="R1")
        self.review(case, "conflict", "CDE_TOPIC_MISMATCH")
        case.topic.update(revision="R2")
        case.doc["etag"] = "t1"
        self.review(case, "conflict", "CDE_STALE_ETAG")

    def test_only_topic_requires_separate_payload(self):
        for action in STEPS:
            case = Delivery(action)
            case.args["payload_id"] = None if action == "sync_bcf" else "payload"
            with self.subTest(action=action), self.assertRaisesRegex(ValueError, "CDE_UNEXPECTED_PAYLOAD"):
                evaluate(case, case.args)
