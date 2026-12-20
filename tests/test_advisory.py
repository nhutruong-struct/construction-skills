"""Offline-only proposals exercise the original schemas and local evidence store."""
from copy import deepcopy
import unittest

from examples.workbench.advisory import batch_case, cases, cde_case, links_case
from servers.advisory import evaluate, run
from servers.catalog import ROOT, load, validate_case
from servers.review_assets import fingerprint
from tests.test_site_design import MemoryProject


LINKS, BATCH, CDE = "revit_propose_links", "docs_propose_batch", "cde_propose_sync"


def _recheck(job):
    """Represent a new independent preflight record for the changed demonstration source."""
    stamps = job["assets"]["adv-preflight"]["fingerprints"]
    for field, key in (("document", "adv-sheets"), ("set", "adv-set"), ("destination", "adv-dest"),
                       ("manifest", "adv-manifest"), ("checklist", "adv-checklist")):
        stamps[field] = fingerprint(job["assets"][key])
    return job


class Advisory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tools = {entry["name"]: entry for entry in load(ROOT / "schemas/tools.json")}

    def project(self, job):
        ctx = MemoryProject()
        ctx.mode = "plan_and_approve"
        self.addCleanup(ctx.connection.close)
        for key, value in job["assets"].items():
            ctx.put("json", value, key)
        return ctx

    def assert_isolated(self, ctx, count):
        with ctx.db() as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM proposals").fetchone()[0], 0)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM plans").fetchone()[0], 0)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM reports").fetchone()[0], count)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM private WHERE category='advisory'").fetchone()[0],
                             count)

    def checked(self, name, job):
        ctx = self.project(job)
        expected = evaluate(name, job["args"], ctx)
        self.assert_isolated(ctx, 0)
        output = run(name, job["args"], ctx)
        validate_case({"tool": name, "input": job["args"], "output": output}, self.tools)
        self.assert_isolated(ctx, 1)
        doc = ctx.get("advisory", output["proposal_id"])
        self.assertEqual(dict(expected, report_id=output["report_id"]), doc)
        self.assertEqual(ctx.rows(output["report_id"]), doc["rows"])
        self.assertFalse(doc["sent"] or doc["write_allowed"] or doc["executable"])
        self.assertEqual({s["id"]: s["sha256"] for s in doc["trace"]["sources"]},
                         {k: ctx.inspect(k)["sha256"] for k in job["assets"]})
        return output, doc

    def rejected(self, name, job, error):
        ctx = self.project(job)
        with self.assertRaisesRegex(ValueError, error):
            run(name, job["args"], ctx)
        self.assert_isolated(ctx, 0)

    def test_cases_full_trace_original_contract_and_no_plans(self):
        for name, job in cases().items():
            output, doc = self.checked(name, job)
            self.assertTrue(job["expect"].items() <= output.items())
            self.assertEqual(doc["status"], "review_only")
            self.assertTrue(output["proposal_id"].startswith("advisory_"))
            self.assertTrue(doc["draft"])

    def test_read_and_mock_modes_do_not_store_advisories(self):
        for name, job in cases().items():
            ctx = self.project(job)
            for mode in ("read_only", "mock_mode"):
                ctx.mode = mode
                with self.assertRaisesRegex(ValueError, "PLAN_MODE_REQUIRED"):
                    run(name, job["args"], ctx)
            self.assert_isolated(ctx, 0)

    def test_missing_inputs_and_project_boundaries(self):
        for name, job in cases().items():
            del job["assets"][next(iter(job["assets"]))]
            self.rejected(name, job, "ASSET_NOT_FOUND")
        for name, job in cases("other").items():
            self.rejected(name, job, "PROJECT|LINK_TARGET|SCOPE_MISMATCH")

    def test_link_rotation_offset_units_and_euclidean_error(self):
        output, doc = self.checked(LINKS, links_case())
        errors = doc["draft"]["residuals"]
        self.assertEqual([r["error_mm"] for r in errors], [0, 0, 5])
        self.assertEqual((errors[2]["dx_mm"], errors[2]["dy_mm"]), (3, 4))
        self.assertEqual(output["max_error_mm"], 5)
        job = links_case()
        # A string with a single separator and three digits is ambiguous.
        job["assets"]["adv-points"]["limit_mm"] = "4.999"
        self.rejected(LINKS, job, "ADVISORY_POINT_TOLERANCE")
        for exact in (4.999, "4.9990"):
            job["assets"]["adv-points"]["limit_mm"] = exact
            self.rejected(LINKS, job, "RESIDUAL_EXCEEDED")

    def test_link_missing_duplicate_or_non_independent_points(self):
        job = links_case()
        points = job["assets"]["adv-points"]["links"][0]["points"]
        p = points.pop()
        self.rejected(LINKS, job, "MISSING_POINT")
        points.extend([p, dict(p)])
        self.rejected(LINKS, job, "DUPLICATE")
        points.pop()
        p["independent"] = False
        self.rejected(LINKS, job, "NOT_INDEPENDENT")
        p["independent"] = True
        job["assets"]["adv-links"]["links"][0]["fit_points"].append("M03")
        self.rejected(LINKS, job, "NOT_INDEPENDENT")

    def test_link_requires_two_distinct_independent_xy_positions(self):
        for angle in (0, 135, 270):
            with self.subTest(angle=angle):
                job = links_case()
                job["assets"]["adv-target"]["points"] = job["assets"]["adv-target"]["points"][:1]
                moving = job["assets"]["adv-points"]["links"][0]
                moving["points"] = moving["points"][:1]
                job["assets"]["adv-links"]["links"][0]["rotation_deg"] = angle
                self.rejected(LINKS, job, "INSUFFICIENT_GEOMETRY")
        for side in ("reference", "observed"):
            with self.subTest(side=side):
                job = links_case()
                points = (job["assets"]["adv-target"]["points"] if side == "reference"
                          else job["assets"]["adv-points"]["links"][0]["points"])
                for index, point in enumerate(points):
                    point.update(x=points[0]["x"], y=points[0]["y"], z=index)
                self.rejected(LINKS, job, "INSUFFICIENT_GEOMETRY")

    def test_link_two_distinct_xy_positions_and_declared_fit_points(self):
        job = links_case()
        job["assets"]["adv-target"]["points"].pop()
        job["assets"]["adv-points"]["links"][0]["points"].pop()
        self.assertEqual(self.checked(LINKS, job)[0]["max_error_mm"], 0)
        for fit in ([], ["F01"]):
            job["assets"]["adv-links"]["links"][0]["fit_points"] = fit
            self.rejected(LINKS, job, "NOT_INDEPENDENT")

    def test_link_frame_or_revision_mismatch(self):
        for field, value in (("crs", "other"), ("datum", ""), ("axes", "YXZ"), ("revision", "C")):
            job = links_case()
            job["assets"]["adv-points"]["links"][0][field] = value
            self.rejected(LINKS, job, "LINK_FRAME|LINK_REVISION")
        job = links_case()
        job["args"]["revision"] = "C"
        self.rejected(LINKS, job, "LINK_TARGET")
        job = links_case()
        job["assets"]["adv-target"]["links"][0]["revision"] = "C"
        self.rejected(LINKS, job, "LINK_REVISION")

    def test_link_incomplete_or_transform_missing(self):
        for patch in (dict(confirmed=False), dict(dx_mm=None), dict(rotation_deg=361)):
            job = links_case()
            job["assets"]["adv-links"]["links"][0].update(patch)
            self.rejected(LINKS, job, "TRANSFORM")
        job = links_case()
        job["assets"]["adv-points"]["complete"] = False
        self.rejected(LINKS, job, "INCOMPLETE")

    def test_batch_replays_checklist_regardless_of_declared_zeroes(self):
        for patch in (dict(viewport_inside="no"), dict(title_block="TB-OTHER"), dict(missing_tags="2"),
                      dict(missing_tags=""), dict(title="")):
            job = batch_case()
            job["assets"]["adv-manifest"]["rows"][1].update(patch)
            self.rejected(BATCH, _recheck(job), "PREFLIGHT_NOT_CLEAR")

    def test_batch_fingerprints_title_and_revision(self):
        job = batch_case()
        job["assets"]["adv-manifest"]["rows"][0]["title"] = "Title changed"
        self.rejected(BATCH, job, "SOURCE_CHANGED")
        self.rejected(BATCH, _recheck(job), "STALE_SHEET")
        job = batch_case()
        job["assets"]["adv-preflight"]["counts"]["warnings"] = 1
        self.rejected(BATCH, job, "PREFLIGHT_COUNTS")
        for patch in (dict(revision="R1"), dict(current=False), dict(valid_until="2026-06-30")):
            job = batch_case()
            job["assets"]["adv-sheets"]["sheets"][0].update(patch)
            self.rejected(BATCH, _recheck(job), "STALE_SHEET")

    def test_batch_wrong_set_format_and_destination(self):
        for patch in (dict(format="dwg"), dict(destination_id="adv-set"), dict(revision="C")):
            job = batch_case()
            job["args"].update(patch)
            self.rejected(BATCH, job, "BATCH_TARGET")
        for patch in (dict(complete=False), dict(can_export=False), dict(formats=["png"])):
            job = batch_case()
            job["assets"]["adv-dest"].update(patch)
            self.rejected(BATCH, _recheck(job), "DESTINATION")

    def test_batch_collisions_and_unsafe_names(self):
        for value in ("A-01-R1.PDF", "a-02-r2.pdf", "Ａ-02-R2.pdf", "../out.pdf", "C:\\a.pdf",
                      "x.pdf:alternate", "aux.pdf", "bad.pdf.", "sheet.png", "x/inside.pdf", "LPT1.pdf"):
            with self.subTest(value=value):
                job = batch_case()
                job["assets"]["adv-set"]["sheets"][0]["filename"] = value
                self.rejected(BATCH, _recheck(job), "NAME|EXTENSION")

    def test_batch_checks_actual_extension_before_returning_name(self):
        for filename in ("A-01-R2．ｐｄｆ", "A-01-R2.ｐｄｆ", "A-01-R2．pdf"):
            job = batch_case()
            job["assets"]["adv-set"]["sheets"][0]["filename"] = filename
            self.rejected(BATCH, _recheck(job), "ADVISORY_EXTENSION")
        job = batch_case()
        filename = "Mặt bằng tầng 1.PdF"
        job["assets"]["adv-set"]["sheets"][0]["filename"] = filename
        _, doc = self.checked(BATCH, _recheck(job))
        self.assertEqual(doc["draft"]["files"][0]["filename"], filename)

    def test_batch_repeated_sheet_or_manifest_cut(self):
        job = batch_case()
        batch = job["assets"]["adv-set"]["sheets"]
        batch[1] = dict(batch[0], filename="other.pdf")
        self.rejected(BATCH, _recheck(job), "DUPLICATE_SHEET")
        job = batch_case()
        job["assets"]["adv-manifest"]["rows"].pop()
        self.rejected(BATCH, _recheck(job), "MANIFEST_SCOPE")

    def test_batch_other_formats_and_cutoff_boundary(self):
        for fmt in ("dwg", "png"):
            job = batch_case()
            for packet in (job["args"], job["assets"]["adv-set"], job["assets"]["adv-preflight"]):
                packet["format"] = fmt
            for row in job["assets"]["adv-set"]["sheets"]:
                row["filename"] = row["filename"][:-3] + fmt
            job["assets"]["adv-sheets"]["sheets"][0]["valid_until"] = "2026-07-01"
            output, doc = self.checked(BATCH, _recheck(job))
            self.assertEqual(output["files"], 2)
            self.assertTrue(all(r["filename"].endswith("." + fmt) for r in doc["draft"]["files"]))

    def test_batch_raw_csv_digest_matches_exact_bytes(self):
        job = batch_case()
        del job["assets"]["adv-manifest"]
        ctx = self.project(job)
        raw = ("sheet_no,title,revision,title_block,viewport_inside,missing_tags\n"
               "A-01,Mặt bằng,R2,TB-A1,yes,0\nA-02,Mặt cắt,R2,TB-A1,yes,0\n").encode()
        ctx.put("csv", raw, "adv-manifest")
        preflight = ctx.json("adv-preflight")
        preflight["fingerprints"]["manifest"] = ctx.inspect("adv-manifest")["sha256"]
        args = dict(job["args"], preflight_id=ctx.put("json", preflight))
        self.assertEqual(run(BATCH, args, ctx)["files"], 2)
        preflight["manifest_id"] = ctx.put("csv", raw.replace(b"\n", b"\r\n"))
        args["preflight_id"] = ctx.put("json", preflight)
        with self.assertRaisesRegex(ValueError, "SOURCE_CHANGED"):
            run(BATCH, args, ctx)
        self.assert_isolated(ctx, 1)

    def test_cde_all_actions_for_local_review_only(self):
        for action in ("share", "publish", "archive", "sync_bcf"):
            output, doc = self.checked(CDE, cde_case(action=action))
            self.assertEqual(output["conflicts"], 0)
            self.assertEqual(doc["draft"]["review"]["action"], action)
            self.assertFalse(doc["draft"]["review"]["verified_remote"])

    def assert_held(self, job, rule):
        output, doc = self.checked(CDE, job)
        failures = [r for r in doc["rows"] if r["outcome"] == "fail"]
        self.assertIn(rule, [r["rule"] for r in failures])
        self.assertEqual(output["conflicts"], len(failures))
        self.assertEqual(doc["status"], "hold")
        self.assertIsNone(doc["draft"])

    def test_cde_permissions_intersection_and_read_denied(self):
        for source in ("pin", "container"):
            job = cde_case()
            capture = job["assets"]["adv-capture"]
            record = capture["pin"] if source == "pin" else capture["containers"][0]["rows"][0]
            record["permissions"] = ["read"]
            self.assert_held(job, "CDE_ACTION_DENIED")
            record["permissions"] = ["share"]
            self.rejected(CDE, job, "READ_DENIED")

    def test_cde_authority_must_match_snapshot_and_action(self):
        for patch in (dict(confirmed=False), dict(principal_id="other"), dict(action="publish"),
                      dict(base_etag="e12"), dict(snapshot_id="SN02")):
            job = cde_case()
            job["assets"]["adv-authority"].update(patch)
            self.assert_held(job, "cde_authority")
        job = cde_case()
        job["assets"]["adv-packet"]["release_id"] = None
        del job["assets"]["adv-authority"]
        del job["assets"]["adv-authority-source"]
        self.assert_held(job, "cde_authority")

    def test_cde_rejects_dangling_or_self_referencing_authority_source(self):
        for key in ("authority-not-registered", "adv-authority", "adv-intent"):
            job = cde_case()
            job["assets"]["adv-authority"]["source"] = key
            del job["assets"]["adv-authority-source"]
            self.assert_held(job, "cde_authority")
        job = cde_case()
        job["assets"]["adv-authority-source"]["principal_id"] = "other"
        self.assert_held(job, "cde_authority")

    def test_cde_binds_authority_proof_to_exact_intent_and_snapshot(self):
        job = cde_case(action="sync_bcf")
        assets = job["assets"]
        assets["adv-topic"]["topic_guid"] = "f0746a2d-ff31-4c8f-85aa-3cb90cfd7574"
        assets["adv-intent"].update(topic_guid=assets["adv-topic"]["topic_guid"], payload_sha256=fingerprint(assets["adv-topic"]))
        assets["adv-authority"]["intent_sha256"] = fingerprint(assets["adv-intent"])
        self.assert_held(job, "cde_authority")
        assets["adv-authority-source"]["intent_sha256"] = fingerprint(assets["adv-intent"])
        _, doc = self.checked(CDE, job)
        self.assertEqual(doc["summary"]["conflicts"], 0)
        assets["adv-capture"]["pin"]["permissions"].append("archive")
        self.assert_held(job, "cde_authority")

    def test_cde_review_for_demo_roles_project_retains_local_authority_source(self):
        job = cde_case(project="demo-roles")
        ctx = self.project(job)
        ctx.project = "demo-roles"
        doc = evaluate(CDE, job["args"], ctx)
        self.assertEqual(doc["draft"]["authority_source"], "adv-authority-source")
        self.assertIn("adv-authority-source", {row["id"] for row in doc["trace"]["sources"]})

    def test_cde_version_or_document_changed(self):
        for patch, rule in [(dict(etag="e12"), "CDE_STALE_ETAG"), (dict(revision="R3"), "CDE_REVISION")]:
            job = cde_case()
            job["assets"]["adv-capture"]["containers"][0]["rows"][0].update(patch)
            self.assert_held(job, rule)
        job = cde_case()
        job["args"]["remote_revision"] = "e12"
        self.assert_held(job, "cde_version")
        job = cde_case()
        job["assets"]["adv-document"]["sheet"] = "CHANGED"
        self.assert_held(job, "CDE_HASH")

    def test_cde_uncertain_or_bcf_changed_no_retry(self):
        job = cde_case(action="sync_bcf")
        job["assets"]["adv-intent"]["attempt"] = "unknown"
        self.assert_held(job, "CDE_UNKNOWN_ATTEMPT")
        job = cde_case(action="sync_bcf")
        job["assets"]["adv-topic"]["title"] = "Changed"
        self.assert_held(job, "CDE_TOPIC_CONTENT")

    def test_cde_ambiguous_name_and_truncated_snapshot(self):
        job = cde_case()
        page = job["assets"]["adv-capture"]["containers"][0]
        extra = deepcopy(page["rows"][0])
        extra["container_id"] = "CT02"
        page["rows"].append(extra)
        self.rejected(CDE, job, "COUNT_MISMATCH")
        page["total"] = 2
        self.assert_held(job, "CDE_AMBIGUOUS_FILENAME")
