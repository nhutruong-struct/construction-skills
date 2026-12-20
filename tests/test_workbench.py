"""Cross-check every published exercise through an actual isolated Hub and local CLI."""
from base64 import b64decode
from contextlib import ExitStack
import csv
from hashlib import sha256
from importlib.util import find_spec
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from examples.workbench import standards, trial
from servers import catalog, coach, professional, reviews, runtime
from servers.review_export import draft_csv, draft_workbook
from servers.storage import Project, encode
from tests import test_hub


def route(text, role="", mode="read_only"):
    return runtime.run(SimpleNamespace(mode=mode), "work_route",
                       dict(statement=text, role_id=role, client_tools=[]))


class Workbench(unittest.TestCase):
    def test_distributed_skill_packets_still_use_the_published_source_revisions(self):
        examples = trial.cases()
        for file in (catalog.ROOT/"skills").glob("*/examples/packet.json"):
            with self.subTest(file=str(file)):
                saved = json.loads(file.read_bytes())
                name = saved["tool"]
                current = examples[name]
                self.assertEqual(saved, trial.packet(name, current))
                contract = json.loads(file.with_name("case.json").read_bytes())
                self.assertEqual(contract["input"], current["args"])
                for key, value in reviews.public_result(trial.sample(name, current)).items():
                    self.assertEqual(contract["output"][key], value)

    def test_every_case_matches_public_command_through_stdio(self):
        with TemporaryDirectory() as root, ExitStack() as stack:
            data = Project(root, "desk")
            client = test_hub.HubStdio()
            stack.callback(client.doCleanups)
            client.schemas = {}
            client.start(root=root, project="desk")
            web = json.loads((catalog.ROOT / "index.html").read_text("utf8").split(
                'id="catalog">', 1)[1].split("</script>", 1)[0])
            published = {v["name"]: v for v in web["workbench"]}
            self.assertEqual(published.keys(), reviews.directory().keys())
            self.assertEqual(published.keys(), professional.TASKS.keys())
            for name, case in trial.cases().items():
                with self.subTest(name=name):
                    example = published[name]
                    self.assertEqual(example["packet"], trial.packet(name, case))
                    trial.import_packet(data, example["packet"])
                    reply = client.request("tools/call", dict(name=name, arguments=case["args"]))
                    self.assertFalse(reply.get("isError"), reply["content"][0]["text"][:160])
                    output = reply["structuredContent"]
                    self.assertEqual(output, json.loads(reply["content"][0]["text"]))
                    for k, value in example["output"].items():
                        self.assertEqual(output[k], value)
                    self.assertEqual(data.json(output["result_id"]), example["result"])
                    self.assertEqual(data.read(output["csv_id"]), b64decode(example["csv"]))
                    self.assertEqual(len(data.rows(output["report_id"])), output["total"])
                    self.assertEqual(len(list(csv.DictReader(StringIO(
                        data.read(output["csv_id"]).decode("utf-8-sig"))))), output["total"])
                    if name in reviews.ALIASES:
                        self.assertEqual(output["result_id"], output[reviews.ALIASES[name]])
                    if find_spec("openpyxl"):
                        from openpyxl import load_workbook
                        for raw in (data.read(output["workbook_id"]), b64decode(example["workbook"])):
                            book = load_workbook(BytesIO(raw), read_only=True)
                            try:
                                self.assertEqual(book["Đối chiếu"].max_row-4, output["total"])
                                self.assertEqual(book["Nguồn"].max_row-4, len(example["result"]["trace"]["sources"]))
                                self.assertFalse(any(c.data_type == "f" for tab in book
                                                     for row in tab for c in row))
                            finally:
                                book.close()
                    else:
                        self.assertIsNone(output["workbook_id"])
                    for key, expected in case["expect"].items():
                        self.assertEqual(example["result"]["summary"][key], expected)
                    for ref in example["result"]["trace"]["sources"]:
                        self.assertEqual(ref["sha256"], sha256(data.read(ref["id"])).hexdigest())
                    for key in example["highlights"][:6]:
                        self.assertTrue(key in web["reviewLabels"] or name+"."+key in web["reviewLabels"], (name,key))

    def test_variant_routing_and_downloads(self):
        published = trial.public_variants()
        self.assertEqual(len(published), len(professional.VARIANTS))
        with TemporaryDirectory() as root, ExitStack() as stack:
            client = test_hub.HubStdio()
            stack.callback(client.doCleanups)
            client.schemas = {}
            client.start(root=root, project="variants")
            context = Project(root, "variants")
            for role, name, case in trial.variants():
                with self.subTest(role=role, name=name):
                    card = published[role]
                    task = professional.get_task(name, role)
                    result = route(task.ask, role)
                    self.assertEqual(result["intent"], name)
                    self.assertIn(task.skill, result["skills"])
                    self.assertIn(task.skill, coach.step(role, "draft", runtime.registry("read_only"))["skills"])
                    trial.import_packet(context, card["packet"])
                    out = client.call(name, **card["packet"]["args"])
                    self.assertEqual(context.json(out["result_id"]), card["result"])
                    self.assertEqual(context.read(out["csv_id"]), b64decode(card["csv"]))
                    self.assertEqual(card["result"], trial.sample(name, case))
                    self.assertEqual(len(context.rows(out["report_id"])), card["output"]["total"])
                    if find_spec("openpyxl"):
                        from openpyxl import load_workbook
                        for raw in (context.read(out["workbook_id"]), b64decode(card["workbook"])):
                            book = load_workbook(BytesIO(raw), read_only=True)
                            self.assertEqual(book["Đối chiếu"].max_row-4, out["total"])
                            book.close()
        blocked = route("Đang có sự cố, ghi nhận HSE", "vn-hse-engineer")
        self.assertEqual((blocked["intent"], blocked["tools"]), ("emergency", []))

    def test_original_delivery_and_full_request_are_distinct(self):
        from examples.workbench import delivery, extended
        full = delivery.cases()["cde_check_delivery"]
        name = "cde_check_delivery"
        args = full["args"]
        ctx = extended.Scratch("read_only")
        self.addCleanup(ctx.connection.close)
        trial.import_packet(ctx, trial.packet(name, full))
        five = runtime.run(ctx, name, args)
        self.assertEqual((five["violations"], five["unassigned"]), (1, 1))
        self.assertEqual(len(ctx.rows(five["report_id"])), 3)
        old = {k: args[k] for k in ("bep_id", "manifest_id", "matrix_id")}
        for key in ("manifest_id", "matrix_id"):
            rows = full["assets"][args[key]]["rows"]
            stream = StringIO(newline="")
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
            old[key] = ctx.put("csv", stream.getvalue().encode("utf-8-sig"))
        legacy = runtime.run(ctx, name, old)
        self.assertEqual(set(legacy), {"violations", "unassigned", "report_id"})
        self.assertEqual((legacy["violations"], legacy["unassigned"]), (0, 0))
        for key in ("expected_id", "review_evidence_id", "unexpected", "review_evidence_id_extra"):
            with self.assertRaisesRegex(ValueError, "INVALID_INPUT"):
                runtime.validate(ctx, name, dict(old, **{key: "example"}))
        with self.assertRaisesRegex(ValueError, "DELIVERY_REVIEW_REQUIRES_EXPECTED_ID"):
            trial.import_packet(ctx, dict(tool=name, args=old, assets={}))

    def test_cli_replay_and_collision_protection(self):
        with TemporaryDirectory() as folder:
            folder = Path(folder)
            out = folder / "issue"
            cmd = [sys.executable, "-B", "-m", "examples.workbench.trial", "--output", str(out)]
            result = subprocess.run(cmd, capture_output=True, cwd=catalog.ROOT, timeout=150, check=True)
            self.assertEqual(set(json.loads(result.stdout)), set(reviews.directory()))
            for name, original in trial.cases().items():
                with self.subTest(name=name):
                    self.assertEqual(json.loads((out / name / "result.json").read_bytes()), trial.sample(name, original))
            name = "progress_quantity_track"
            sample = out / name / "packet.json"
            obj = json.loads(sample.read_bytes())
            obj["assets"]["pc-diary"]["rows"][0]["Gross"] = 110
            changed = folder / "edited.json"
            changed.write_bytes(encode(obj))
            cmd = [sys.executable, "-B", "-m", "examples.workbench.trial", "--output", str(folder / "edited"),
                   "--packet", str(changed)]
            receipt = subprocess.run(cmd, capture_output=True, cwd=catalog.ROOT, timeout=30, check=True,
                                     env=dict(os.environ, PYTHONIOENCODING="cp1252"))
            self.assertEqual(json.loads(receipt.stdout)["tool"], name)
            doc = json.loads((folder / "edited/result.json").read_bytes())
            self.assertEqual((doc["summary"]["actual"], doc["summary"]["pending"]), (590, 50))
            self.assertNotEqual(subprocess.run(cmd, capture_output=True, cwd=catalog.ROOT, timeout=30).returncode, 0)

    def test_clarify_job_and_disambiguate_sources(self):
        for title in ("Tôi là kỹ sư QLDA", "Kỹ sư quản lý dự án", "KS quan ly du an"):
            self.assertEqual(coach.start(title)["status"], "ambiguous")
            self.assertNotIn("vn-project-manager", coach.start(title)["candidates"])
        self.assertEqual(coach.start("Tôi là giám đốc dự án")["role_id"], "vn-project-manager")
        routed = route("Tôi là kỹ sư quản lý dự án, theo dõi tiến độ khối lượng nhân lực bằng MS Project.")
        self.assertEqual((routed["role_id"], routed["intent"]), ("vn-planning-engineer", "project_controls_report"))
        for job in ("BIM Specialist", "Tư vấn BIM", "Kỹ sư shopdrawing", "Tôi làm shopdrawing"):
            self.assertEqual(route(job)["intent"], "handover", job)
        for job in ("BIM Consultant", "BIM Specialist", "Kỹ sư triển khai bản vẽ thi công"):
            self.assertEqual(coach.start("Tôi không phải "+job)["status"], "unknown")
        self.assertEqual(coach.start("Tôi là BIM Consultant kiêm BIM Specialist")["status"], "ambiguous")
        res = route("Làm shop MEP từ bản trích Revit", "vn-architect")
        self.assertEqual(res["intent"], "shopdrawing_package_review")
        self.assertNotIn("cad_shopdrawing", res["tools"])
        self.assertEqual(res["client_tools"], [])
        self.assertEqual(route("Làm shop MEP từ bản trích Revit, không có quyền")["status"], "unavailable")

    def test_professional_routes_and_availability(self):
        for name, task in professional.TASKS.items():
            with self.subTest(name=name):
                role = (task.roles or ("vn-architect",))[0]
                self.assertIn(name, route(task.ask, role)["tools"])
                self.assertNotIn(name, route(task.ask, role, "mock_mode")["tools"])
                self.assertIn(name, route(name, role)["tools"])
                self.assertIn(task.skill, coach.step(role, "draft", runtime.registry("read_only"))["skills"])
                self.assertNotIn(name, runtime.registry("mock_mode"))
                self.assertNotIn(name, coach.step(role, "draft", {"records_check"})["tools"])
                self.assertEqual(route("Không có quyền. " + task.ask, role)["tools"], [])
        self.assertFalse(set(professional.TASKS).difference(runtime.registry("plan_and_approve")))

    def test_block_writes_and_invalid_packets(self):
        for name in ("execute_plan", "project_checkpoint", "cad_read", "native_status"):
            with self.assertRaisesRegex(ValueError, "EXPECTED_READ_ONLY_REVIEW"):
                trial.import_packet(None, dict(tool=name, args={}, assets={}))
        with self.assertRaisesRegex(ValueError, "Duplicate key"):
            raw = b'{"x":1,"x":2}'
            ctx = SimpleNamespace(read=lambda key: raw,
                                  inspect=lambda key: dict(kind="json", sha256=sha256(raw).hexdigest()))
            reviews.Sources(ctx).json("bad")
        with self.assertRaises(ValueError):
            reviews.Sources(trial.Samples({})).json("../private")
        with patch.dict("sys.modules", {"openpyxl": None}):
            self.assertIsNone(draft_workbook({}))

    def test_csv_and_workbook_treat_input_as_text(self):
        row = dict(subject=" =1+1", rule="unit", outcome="info", detail="@data", number=-7, key="001")
        raw = draft_csv([row])
        parsed = next(csv.DictReader(StringIO(raw.decode("utf-8-sig"))))
        self.assertEqual((parsed["subject"], parsed["detail"], parsed["number"]), ("' =1+1", "'@data", "-7"))
        if find_spec("openpyxl"):
            from openpyxl import load_workbook
            doc = dict(rows=[dict(row, subject="=1+1")], summary={"count": 1},
                       trace=dict(tool="test", sources=[]))
            raw = draft_workbook(doc)
            self.assertEqual(raw, draft_workbook(doc))
            book = load_workbook(BytesIO(raw))
            try:
                self.assertEqual(book["Đối chiếu"]["A5"].data_type, "s")
                self.assertEqual(book["Đối chiếu"]["A5"].value, "=1+1")
            finally:
                book.close()


class Standards(unittest.TestCase):
    def run_case(self, case):
        return reviews.evaluate(trial.Samples(case["assets"]), "standard_clause_trace", case["args"])

    def test_lookup_disambiguation(self):
        case = standards.cases()["standard_lookup"]
        source = trial.Samples(case["assets"])
        result = reviews.evaluate(source, "standard_lookup", case["args"])
        self.assertEqual(result["data"]["candidate_ids"], ["demo-17-v1", "demo-17-v2"])
        result = reviews.evaluate(source, "standard_lookup", dict(case["args"], edition="R02"))
        self.assertEqual(result["data"]["candidate_ids"], ["demo-17-v2"])
        result = reviews.evaluate(source, "standard_lookup", dict(case["args"], query="TCVN 000000"))
        self.assertEqual(result["data"]["candidate_ids"], [])
        self.assertEqual(result["rows"][0]["outcome"], "unknown")

    def test_metadata_only_and_temporal_conflicts(self):
        for change in [dict(effective="2027-01-01"), dict(transition="review"), dict(access="metadata"),
                       dict(checked_on="2026-02-05"), dict(checked_on="2099-12-31"),
                       dict(effective=None), dict(jurisdiction="DEMO"),
                       dict(expires="2026-07-24"), dict(superseded_by="R03")]:
            with self.subTest(change=change):
                case = standards.cases()["standard_clause_trace"]
                case["assets"]["demo-register"][1].update(change)
                doc = self.run_case(case)
                self.assertEqual(doc["summary"]["traced"], 0)
                self.assertNotIn("demo-index", {r["id"] for r in doc["trace"]["sources"]})
                self.assertTrue(all(r["locator"] is None for r in doc["rows"]))

    def test_empty_or_unusable_references_are_never_evidence(self):
        for ref in ("register:", "register:../../x", "register:#", "https://@example.org/",
                    "https://example.org:70000", "https://a b.example", "https://example.org:"):
            with self.subTest(ref=ref):
                case = standards.cases()["standard_clause_trace"]
                case["assets"]["demo-register"][1]["source"] = ref
                case["assets"]["demo-index"]["source"] = ref
                with self.assertRaisesRegex(ValueError, "STD_EXPECT_"):
                    self.run_case(case)
        for day, expected in [("2026-07-24", 1), ("2026-07-25", 0)]:
            case = standards.cases()["standard_clause_trace"]
            ref = "https://standards.example.org/edition/R02#1"
            case["assets"]["demo-register"][1].update(source=ref, checked_on=day)
            case["assets"]["demo-index"]["source"] = ref
            self.assertEqual(self.run_case(case)["summary"]["traced"], expected)

    def test_rights_revision_and_content_boundary(self):
        for changes in [dict(read_authorized=False), dict(candidate_id="demo-17-v1"), dict(edition="R01")]:
            case = standards.cases()["standard_clause_trace"]
            case["assets"]["demo-index"].update(changes)
            with self.assertRaisesRegex(ValueError, "STD_INDEX_MISMATCH"):
                self.run_case(case)
        case = standards.cases()["standard_clause_trace"]
        case["assets"]["demo-index"]["locators"][0]["body"] = "DO_NOT_EXPORT"
        result = self.run_case(case)
        self.assertNotIn("DO_NOT_EXPORT", json.dumps(result))
        self.assertEqual(result["summary"], dict(requirements=2, traced=1, unresolved=1))
        case["args"]["licensed_asset_id"] = None
        self.assertEqual(self.run_case(case)["summary"]["unresolved"], 2)
        case["args"]["scope"] = "X"
        with self.assertRaisesRegex(ValueError, "SCOPE_MISMATCH"):
            self.run_case(case)
