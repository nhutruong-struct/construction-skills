"""Test imports against nested role-revision tables, not just the flat legacy packets."""
from copy import deepcopy
import csv
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from importlib.util import find_spec
import unittest

from examples.workbench import mapped_role as demo, practice, proof, replay, trial
from servers import assignment_tables, review_export, reviews, workbench_input
from servers.storage import encode


def read(path):
    return json.loads(path.read_bytes())


def packet(code="R23"):
    case = practice.case(code)
    return trial.packet(case["tool"],case)


def simulated_project(code, stage="base"):
    """Construct an isolated fixture with a new project label and its own source IDs."""
    example = practice.case(code, stage)
    source = trial.packet(example["tool"], example)
    header = deepcopy(assignment_tables.manifest(source))
    project = "SYNTHETIC-35"
    header.update(mode="project", project=project)
    generated = {"header": header}
    for name, ref in header["sources"].items():
        key = "simulated-" + code + "-" + name
        table = deepcopy(source["assets"][ref["asset_id"]])
        table["project"] = project
        for row in table["rows"]:
            if row.get("project") == "DEMO":
                row["project"] = project
        generated[key] = table
        ref.update(asset_id=key, sha256=proof.digest(table))
    return dict(tool=example["tool"], assets=generated, args=dict(source_id="header"))


class NestedImports(unittest.TestCase):
    def test_project_namespace_and_evidence_limits_across_all_role_packets(self):
        for code in sorted(practice.jobs()):
            for stage in practice.STATES:
                with self.subTest(code=code, stage=stage):
                    case = simulated_project(code, stage)
                    report = replay.invoke(case)
                    template = practice.case(code, stage)
                    expected = replay.invoke(template)["summary"].copy()
                    if code == "R31":
                        # A private file review cannot draw conclusions from the synthetic STEP reader.
                        expected["moved_assets"] = None
                        self.assertIsNone(report["data"]["asset_changes"])
                        checks = [r for r in report["rows"] if r["rule"] == "version_delivery"]
                        self.assertTrue(checks)
                        self.assertTrue(all(r["asset_location_check"] == "not_checked" for r in checks))
                        self.assertTrue(all("Chưa xác minh tầng" in r["detail"] for r in checks))
                    self.assertEqual(report["summary"], expected)
                    revision = case["assets"]["header"]["revision"]
                    for row in report["rows"]:
                        self.assertEqual(row["review_mode"], "project")
                        self.assertEqual(row["review_project"], "SYNTHETIC-35")
                        self.assertEqual(row["review_revision"], revision)

    def test_same_eight_rows_from_three_sources_with_reopen(self):
        with TemporaryDirectory() as temp:
            results = []
            formats = ["csv", "json"]
            if find_spec("openpyxl") and find_spec("defusedxml"):
                formats.append("xlsx")
            for fmt in formats:
                folder = Path(temp)/fmt
                reports = demo.run(folder,fmt)
                self.assertEqual([r["matched"] for r in reports], [3,4])
                results.append(reports)
                original,old,new = (read(folder/(base+".json")) for base in ("template","B","C"))
                heads = [assignment_tables.manifest(d) for d in (original,old,new)]
                self.assertEqual([h["revision"] for h in heads],["A","B","C"])
                self.assertEqual(len({d["args"]["source_id"] for d in (original,old,new)}),3)
                for name, count in (("epochs",1),("observations",2),("foundation",3)):
                    self.assertEqual(len({h["sources"][name]["asset_id"] for h in heads}),count)
                self.assertEqual(encode(packet()),encode(original))
                history = read(folder/"C.json.sources.json")
                self.assertEqual(history["history"][0]["revision"],"B")
                self.assertEqual(len(history["records"]),8)
                evidence = next(r for r in history["records"] if r["key"] == ["OBS-01"])
                self.assertEqual(int(evidence["original"]["depth"]),1400)
                self.assertEqual(evidence["mapped"]["depth"],1.4)
                self.assertEqual(evidence["mapped"]["unit"],"m")
            for result in results[1:]:
                self.assertEqual(results[0], result)

    def test_legacy_map_accepts_a_single_verified_reference(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)/"demo"
            source,config,target = demo.make_sources(folder)
            settings=read(config)
            line=settings["tables"][0]
            mapping = dict(profile="workbench-input-v1",tool=settings["tool"],project=settings["project"],
                           as_of=settings["as_of"], **{k:line[k] for k in ("asset","path","columns","source","units")})
            key=folder/"map.json"
            key.write_bytes(encode(mapping))
            raw=folder/line["source"]["name"]
            result=workbench_input.run(source,key,raw,target)
            self.assertTrue(result["valid"],result["errors"])
            case=read(target)
            self.assertEqual(replay.invoke(case)["summary"]["matched"],4)
            self.assertEqual(assignment_tables.manifest(case)["revision"],"B")
            self.assertNotEqual(case["args"],read(source)["args"])
            mapping["path"] = ["rows",0,"other"]
            key.write_bytes(encode(mapping))
            self.assertFalse(workbench_input.run(source,key,raw)["valid"])

    def test_wrong_revision_mode_or_unused_source_cannot_be_silently_sealed(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)/"demo"
            source,config,target = demo.make_sources(folder)
            original = read(config)
            for error in ("template","source","mode","key","table","revision"):
                settings = deepcopy(original)
                doc = packet()
                row = settings["tables"][0]
                if error == "template":
                    replay.table(doc,"epochs")[0]["id"]="unexpected"
                elif error == "source":
                    doc["assets"]["extra"]=dict()
                elif error == "mode":
                    settings["mode"]="project"
                elif error == "key":
                    next(c for c in row["columns"] if c["target"]=="id")["type"]="date"
                elif error == "table":
                    row["name"]="other"
                    settings["required"][0]="other"
                elif error == "revision":
                    settings["revision"]="A"
                source.write_bytes(encode(doc))
                settings["template_sha256"]=demo.digest(source)
                config.write_bytes(encode(settings))
                report=workbench_input.run(source,manifest=config,output=target)
                self.assertFalse(report["valid"],error)
                self.assertFalse(target.exists(),error)

    def test_changed_record_with_same_table_revision_is_rejected(self):
        with TemporaryDirectory() as temp:
            folder=Path(temp)/"demo"
            src,cfg,out=demo.make_sources(folder)
            self.assertTrue(workbench_input.run(src,manifest=cfg,output=out)["valid"])
            src,cfg,out=demo.make_sources(folder,revised=True)
            settings=read(cfg)
            settings["tables"][1]["source"]["revision"]="B"
            cfg.write_bytes(encode(settings))
            result=workbench_input.run(src,manifest=cfg,output=out)
            self.assertFalse(result["valid"])
            self.assertIn("CHANGED_TABLE_REQUIRES_NEW_REVISION",str(result["errors"]))
            self.assertFalse(out.exists())

    def test_row_scope_and_demo_flags_are_checked_even_with_a_fresh_digest(self):
        for k, name in (("R23","observations"),("R27","assignments"),("R16","receipts"),("R30","current")):
            for field in ("project","scope"):
                doc=packet(k)
                rows=replay.table(doc,name)
                rows[0][field]="OTHER"
                replay.replace(doc,name,rows)
                with self.assertRaisesRegex(ValueError,"ASSIGNMENT_ROW_SCOPE_MISMATCH"):
                    replay.invoke(doc)
            doc=packet(k)
            header=assignment_tables.manifest(doc)
            header["mode"]="project"
            with self.assertRaisesRegex(ValueError,"DEMO_PROJECT_REQUIRES_SAMPLE_MODE"):
                replay.invoke(doc)
            header["project"]="local-test"
            with self.assertRaisesRegex(ValueError,"SAMPLE_ASSET_IN_PROJECT"):
                replay.invoke(doc)

    def test_mode_is_visible_in_metrics_csv_and_excel(self):
        from io import BytesIO
        for mode in ("sample","project"):
            case = packet("R01") if mode == "sample" else simulated_project("R01")
            doc=replay.invoke(case)
            csv_rows=list(csv.DictReader(StringIO(review_export.draft_csv(doc["rows"]).decode("utf-8-sig"))))
            self.assertTrue(all(r["review_mode"]==mode for r in csv_rows))
            self.assertEqual({m["key"]:m["value"] for m in reviews.public_result(doc)["metrics"]}["review_mode"],mode)
            if not find_spec("openpyxl"):
                self.assertIsNone(review_export.draft_workbook(doc))
                continue
            from openpyxl import load_workbook
            book=load_workbook(BytesIO(review_export.draft_workbook(doc)))
            try:
                self.assertEqual({r[0]:r[1] for r in book.worksheets[0].values if r[0]}["review_mode"], mode)
            finally:
                book.close()
