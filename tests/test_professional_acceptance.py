"""Independent checks for the published evidence and exchanges across professions."""
from contextlib import ExitStack
from copy import deepcopy
import csv
from hashlib import sha256
from importlib.util import find_spec
import json
from math import isclose
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from examples.workbench import prepare, proof, trial
from servers import catalog, professional
from servers.start import SKILLS, roles
from servers.route_rules import owner
from servers.storage import encode
from tests import test_hub


class ProfessionalAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(proof.PUBLIC.read_bytes())
        html = (catalog.ROOT / "index.html").read_text("utf8")
        cls.web = json.loads(html.split('id="catalog">', 1)[1].split("</script>", 1)[0])
        cls.english = json.loads(html.split('id="english">', 1)[1].split("</script>", 1)[0])["strings"]

    def test_replay_drafts_history_and_receipts(self):
        """Run all six cases per role, including actual project close and reopen."""
        with TemporaryDirectory() as root:
            out = Path(root) / "evidence"
            data = proof.run(output=out)
            self.assertEqual(proof.PUBLIC.read_bytes(), encode(data)+b"\n")
            self.assertEqual((out/"summary.json").read_bytes(), proof.PUBLIC.read_bytes())
            with self.assertRaises(FileExistsError):
                proof.run(output=out)
            for role, item in data["roles"].items():
                folder = out/role
                self.assertEqual(json.loads((folder/"checks.json").read_bytes()), item)
                self.assertEqual(len(set(item["sources"].values())), 5)
                for branch, expected in item["sources"].items():
                    packet = json.loads((folder/branch/"packet.json").read_bytes())
                    self.assertEqual(proof.digest(packet["assets"]), expected)
                    self.assertEqual(packet["tool"], item["tool"])
                for case in item["checks"]:
                    for name in case["files"]:
                        self.assertTrue((folder/name).is_file(), (role, name))
                feedback = json.loads((folder/"return.json").read_bytes())
                self.assertEqual((feedback["versions"], feedback["recipient_versions"]), (2, 1))
                self.assertIn(feedback["recipient"], roles())
                self.assertNotEqual(feedback["recipient"], role)
                self.assertFalse(feedback["approved"])
                self.assertTrue(feedback["isolated"])
                invalid = json.loads((folder/"invalid/result.json").read_bytes())
                issue = next(row for row in invalid["rows"] if row["subject"] == feedback["row"]
                             and row["rule"] == feedback["rule"] and row["outcome"] == feedback["outcome"]
                             and row.get(feedback["identity_field"]) == item["key"])
                for branch in ("base", "revised"):
                    self.assertNotIn(issue, json.loads((folder/branch/"result.json").read_bytes())["rows"])
                if role == "vn-site-manager":
                    self.assertEqual((issue["subject"], issue["rule"], issue["slot_id"]), ("BG-2","handovers","CA-2"))
            for call in data["calls"]:
                folder = out/"links"/call["folder"]
                request = json.loads((folder/"packet.json").read_bytes())
                self.assertEqual(request["tool"], call["tool"])
                self.assertEqual(call["source_sha256"], proof.digest(request["assets"]))
                filename = "scenario.json" if request["tool"] == "schedule_optimize" else "result.json"
                self.assertEqual(call["output_sha256"], sha256((folder/filename).read_bytes()).hexdigest())
            csv_files = list(out.rglob("review.csv"))
            self.assertEqual(len(csv_files), 229)
            for path in csv_files:
                with path.open("r", encoding="utf-8-sig", newline="") as source:
                    headers, *rows = csv.reader(source)
                doc = json.loads(path.with_name("result.json").read_bytes())
                self.check_export_values(path, headers, rows, doc["rows"], is_csv=True)
                if find_spec("openpyxl"):
                    from openpyxl import load_workbook
                    workbook = path.with_suffix(".xlsx")
                    with ZipFile(workbook) as archive:
                        self.assertIsNone(archive.testzip())
                    book = load_workbook(workbook, read_only=True)
                    try:
                        self.assertEqual(book.sheetnames[:3], ["Tổng hợp", "Đối chiếu", "Nguồn"])
                        for sheet in book:
                            self.assertFalse(any(c.data_type in ("f", "e") for row in sheet for c in row),
                                             (workbook, sheet.title))
                        keys, *cells = book["Đối chiếu"].iter_rows(min_row=4, values_only=True)
                        self.assertEqual(list(keys), headers)
                        self.check_export_values(workbook, keys, cells, doc["rows"], is_csv=False)
                        origins = list(book["Nguồn"].iter_rows(min_row=5, values_only=True))
                        self.assertEqual(origins, [(s["id"], s["kind"], s["sha256"])
                                                   for s in doc["trace"]["sources"]], workbook)
                    finally:
                        book.close()

    def check_export_values(self, path, headers, rows, records, *, is_csv):
        """Decode each export independently, including deliberate spreadsheet text escaping."""
        self.assertEqual(len(headers), len(set(headers)), path)
        self.assertEqual(set(headers), {"subject", "rule", "outcome", "detail"}.union(*records), path)
        self.assertEqual(len(rows), len(records), path)
        for index, (row, record) in enumerate(zip(rows, records), 1):
            self.assertEqual(len(row), len(headers), (path, index))
            for key, actual in zip(headers, row):
                expected = record.get(key)
                where = (path, index, key)
                if expected is None:
                    self.assertEqual(actual, "" if is_csv else None, where)
                elif isinstance(expected, (dict, list)):
                    self.assertEqual(json.loads(actual), expected, where)
                elif isinstance(expected, str):
                    if is_csv and (expected.lstrip().startswith(tuple("=+-@＝＋－＠"))
                                   or expected.startswith(("\t", "\n", "\r"))):
                        expected = "'" + expected
                    self.assertEqual("" if actual is None else actual, expected, where)
                elif is_csv:
                    self.assertEqual(actual, str(expected), where)
                elif type(expected) is float:
                    self.assertTrue(isclose(actual, expected, rel_tol=1e-13, abs_tol=1e-10), where)
                elif type(expected) is int and abs(expected) >= 10**15:
                    self.assertEqual(actual, str(expected), where)
                else:
                    self.assertEqual(actual, expected, where)

    def test_primary_and_additional_commands_open_skills_that_declare_them(self):
        for card in [*self.web["workbench"], *self.web["extendedCases"], *self.web["workbenchVariants"].values()]:
            manifest = self.web["skills"][card["skill"]]["manifest"]
            self.assertIn(card["name"], manifest["tools"], card["skill"])

    def test_primary_cli_packet_matches_role_and_web(self):
        self.assertTrue(self.data["synthetic"])
        from servers.practice import evidence_profiles
        self.assertEqual(set(self.data["roles"]), evidence_profiles())
        self.assertEqual(self.data, self.web["professionalProof"])
        self.assertEqual(len(self.data["roles"]), 36)
        primary = trial.role_cases()
        self.assertEqual(primary.keys(), self.data["roles"].keys() | set(roles()))
        tasks = {t["name"]: t for t in self.web["workbench"]}
        for role, record in self.data["roles"].items():
            with self.subTest(role=role):
                name = record["tool"]
                self.assertIn(name, professional.for_role(role))
                self.assertEqual(record["role"], role)
                alt = self.web["workbenchVariants"].get(role, {})
                item = alt if alt.get("name") == name else tasks[name]
                self.assertEqual(primary[role]["tool"], name)
                self.assertEqual(trial.packet(name, primary[role]), item["packet"])
                self.assertIn(name, json.loads((SKILLS/owner(role)/"skill.json").read_bytes())["tools"])
                self.assertNotIn("examples.workbench.", (SKILLS/owner(role)/"SKILL.md").read_text("utf8"))
                self.assertEqual(tuple(c["id"] for c in record["checks"]), proof.STEPS)
                self.assertTrue(all(c["passed"] and c["expected"] and c["action"] for c in record["checks"]))
                self.assertEqual(record["checks"][4]["command"], None)
                for key in ("ask", "reviewer"):
                    self.assertIn(record[key], self.english)
                for case in record["checks"][:-1]:
                    self.assertIn(case["action"], self.english)

    def test_questions_in_real_stdio_modes(self):
        with TemporaryDirectory() as root, ExitStack() as stack:
            client = test_hub.HubStdio()
            stack.callback(client.doCleanups)
            client.schemas = {}
            client.start(root=root, project="proof")
            for role, record in self.data["roles"].items():
                for prefix, status in (("", "ready"), ("Chưa có nguồn. ", "needs_input"),
                                       ("Chưa được phép đọc hồ sơ. ", "unavailable")):
                    with self.subTest(role=role, status=status):
                        reply = client.call("work_route", statement=prefix+record["ask"], role_id=role,
                                            client_tools=[])
                        self.assertEqual((reply["role_id"], reply["status"]), (role, status))
                        if status == "ready":
                            self.assertEqual(reply["tools"][0], record["tool"])
                        else:
                            self.assertEqual(reply["tools"], [])
                        self.assertEqual(reply["client_tools"], [])

    def test_six_handoffs_preserve_unaffected_work(self):
        paths = self.data["paths"]
        self.assertEqual([p["id"] for p in paths], [1, 2, 3, 4, 5, 6])
        self.assertEqual(len(self.data["calls"]), 76)
        for path in paths:
            selected = [c for c in self.data["calls"] if c["path_id"] == path["id"]]
            self.assertEqual(path["receipts"], [c["folder"] for c in selected])
            self.assertEqual(set(path["labels"]), set(path["before"]))
            for text in [path[k] for k in ("title","change","reviewer","outcome")] + [
                    s["check"] for s in path["steps"]] + list(path["labels"].values()):
                self.assertIn(text, self.english)
            self.assertEqual({c["tool"] for c in selected}, {s["tool"] for s in path["steps"]})
        before, after = paths[0]["before"], paths[0]["after"]
        self.assertEqual(before["period_m3"] - after["period_m3"], 1)
        for key in ("proposal_vnd", "forecast_vnd"):
            self.assertEqual(before[key]-after[key], 2_000_000)
        self.assertEqual((before["paid_vnd"], after["paid_vnd"]), (200_000_000,)*2)
        for state, expected in (("before", 66), ("after", 90)):
            b = paths[1][state]
            self.assertEqual(b["required_m"], b["demand_m"]-b["on_time_m"]-b["available_m"]-b["issued_m"])
            self.assertEqual((b["packed_m"], b["installed_m"]), (expected, b["issued_m"]))
        x, y = paths[2]["before"], paths[2]["after"]
        self.assertEqual(x["opening_mm"]+x["as_built_dx_mm"], y["opening_mm"]+y["as_built_dx_mm"])
        self.assertEqual((y["as_built_dx_mm"], y["changed_sheets"], y["outside_unchanged"]), (-19, 1, 1))
        x, y = paths[3]["before"], paths[3]["after"]
        self.assertEqual((x["peak_people"], y["peak_people"], x["forecast_day"], y["forecast_day"]), (6, 4, 28, 29))
        self.assertEqual((x["actual_m2"], x["remaining_m2"]), (y["actual_m2"], y["remaining_m2"]))
        x, y = paths[4]["before"], paths[4]["after"]
        self.assertEqual((x["held_orders"], y["held_orders"], y["issues_on_hold"]), (0, 1, 8))
        self.assertEqual(x["shift_handover"], y["shift_handover"]+y["held_orders"])
        x, y = paths[5]["before"], paths[5]["after"]
        self.assertEqual((x["drawing_m2"]-x["application_m2"], y["difference_m2"]), (60, 0))
        self.assertEqual((y["open_revisions"], y["forecast_vnd"]), (2, x["forecast_vnd"]))

    def test_appendices_only_reference_real_prepared_requests(self):
        commands = {key:name for key,name,_ in prepare.entries()}
        commands.update({"vn-bim-coordinator-index": "ifc_index", "vn-planning-engineer-import": "schedule_import",
                         "vn-planning-engineer":"planning_lookahead"})
        seen = set()
        pasted = []
        for file in [*(catalog.ROOT/"docs").glob("*plan.md"), catalog.ROOT/"docs/advisory-inputs.md"]:
            content = file.read_text("utf8")
            for tool, key in re.findall(r"call (\w+) '@\.qa/roles-demo/requests/([\w-]+)\.json'", content):
                self.assertEqual(commands[key], tool, file.name)
                seen.add(key)
            for block in re.findall(r"\x60{3}json\n(.*?)\n\x60{3}", content, re.S):
                pasted.append(json.loads(block))
        self.assertEqual(set(commands), seen)
        self.assertEqual(len(pasted), 5)
        published = [case["args"] for _, _, case in prepare.entries()]
        for item in pasted:
            self.assertIn(item, published)
        help_text = self.web["workbenchCommands"]
        self.assertEqual(set(help_text), {alias for alias, _, _ in prepare.entries()})
        for alias, record in help_text.items():
            self.assertEqual(commands[alias], record["name"])
            self.assertIn(f"@.qa/roles-demo/requests/{alias}.json", record["command"])
            self.assertIn(f"--mode','{record['mode']}'", record["command"])
            self.assertEqual(record["mode"] == "plan_and_approve", record["name"] in proof.runtime.ADVISORY)
            self.assertEqual("show-preview" in record["command"], record["name"] in proof.runtime.ADVISORY)

    def test_evidence_cannot_be_relabelled_or_padded_with_an_unused_document(self):
        specs = proof.specifications()
        for role, source in (("vn-site-qa-qc", "vn-hse-engineer"),
                             ("vn-construction-surveyor", "vn-survey-engineer")):
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, "MISMATCHED_"):
                proof.occupation(role, specs[source])
        role = "vn-foreman"
        alternate = deepcopy(specs[role])
        revised = deepcopy(alternate["revised"][0])
        revised["assets"]["not-referenced"] = {"unused": True}
        alternate["duplicate"] = revised, alternate["duplicate"][1]
        with self.assertRaisesRegex(ValueError, "UNCHANGED_REFERENCED_SOURCES"):
            proof.occupation(role, alternate)

    def test_artificial_history_changes_are_detected(self):
        role = "vn-site-engineer"
        spec = proof.specifications()[role]
        docs = [proof.invoke(spec["tool"], spec[k][0]) for k in ("base","invalid","revised")]
        run = proof.runtime.run
        for mode, code in (("stale", "HANDOVER_HISTORY_MISMATCH"), ("no_receipt", "RECEIVER_HISTORY_MISMATCH"),
                           ("decision", "RECEIVER_HISTORY_MISMATCH")):
            def corrupt(ctx, name, args):
                reply = run(ctx, name, args)
                if name == "project_resume" and reply["found"]:
                    if mode == "stale" and args["role_id"] == role:
                        reply["latest"]["sources"] = reply["history"][0]["sources"]
                    if args["role_id"] != role:
                        if mode == "no_receipt":
                            reply["latest"]["sources"] = []
                        if mode == "decision":
                            reply["latest"]["decisions"] = ["unrelated"]
                return reply
            with self.subTest(mode=mode), patch.object(proof.runtime,"run",corrupt):
                with self.assertRaisesRegex(ValueError, code):
                    proof.handback(role, spec, *docs)

    def test_offline_no_optional_workbook_or_live_application_required(self):
        role = "vn-facility-manager"
        spec = proof.specifications()[role]
        with patch.dict("sys.modules", {"openpyxl": None, "ifcopenshell": None}):
            result = proof.invoke(spec["tool"], spec["base"][0])
            self.assertEqual(result["summary"]["on_time_pct"], 75)
            self.assertFalse(result["data"]["closed_by_tool"])
        with self.assertRaisesRegex(ValueError, "UNRELATED_WORKFLOW"):
            proof.invoke("do_not_execute", {"args": {}, "assets": {}})
