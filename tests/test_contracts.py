import csv
from decimal import Decimal
from hashlib import sha256
import json
import re
import unittest

import yaml
from jsonschema import ValidationError
from servers.catalog import ROOT, build, load, read_tools, validate_case, wire_tool


def messages():
    data = (ROOT / "docs/mcp-wire.md").read_text(encoding="utf-8")
    return [json.loads(s) for s in re.findall(r"```json\s+([\s\S]*?)```", data)]


class Contracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tools = read_tools()

    def test_workflow(self):
        path = ROOT / ".github/workflows/contracts.yml"
        config = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertIn("pull_request", config["on"])
        self.assertEqual(config["permissions"], {"contents": "read"})
        self.assertTrue({"offline", "openbim"} <= set(config["jobs"]))
        for job in config["jobs"].values():
            for step in job["steps"]:
                if "uses" in step:
                    self.assertRegex(step["uses"], r"@[0-9a-f]{40}$")

    def test_skills(self):
        catalog = build()
        self.assertEqual(build(), catalog)
        for entry in catalog["skills"]:
            files = entry["resources"]
            self.assertEqual(len(files), len({r["uri"] for r in files}))
            self.assertIn(entry["uri"], {r["uri"] for r in files})
            for r in files:
                data = (ROOT / "skills" / r["uri"].removeprefix("skill://")).read_bytes()
                self.assertEqual(len(data), r["size"])
                self.assertEqual(r["digest"], "sha256:" + sha256(data).hexdigest())

    def test_closed_contracts(self):
        def check(node):
            if isinstance(node, list):
                for child in node:
                    check(child)
            if isinstance(node, dict):
                if node.get("type") == "object" and "oneOf" in node:
                    self.assertEqual(set(node), {"type", "oneOf", "unevaluatedProperties"})
                    self.assertIs(node["unevaluatedProperties"], False)
                    self.assertEqual(len(node["oneOf"]), 2)
                    self.assertTrue(all(case.get("type") == "object" and case["required"]
                                        for case in node["oneOf"]))
                elif node.get("type") == "object":
                    self.assertIs(node["additionalProperties"], False)
                    self.assertCountEqual(node["required"], node["properties"].keys())
                for child in node.values():
                    check(child)
        for tool in self.tools.values():
            self.assertNotIn("strict", wire_tool(tool))
            check(tool)
        self.assertEqual(len({t["domain"] for t in self.tools.values()} - {"shared"}), 8)

    def test_examples(self):
        for path in (ROOT / "examples").glob("*.json"):
            validate_case(load(path), self.tools)
        plan = load(ROOT / "examples/plan.json")["output"]
        commit = load(ROOT / "examples/commit.json")["input"]
        for k in ("plan_id", "plan_hash"):
            self.assertEqual(plan[k], commit[k])

    def test_reject_unexpected_fields_and_unsafe_handles(self):
        for filename, key, value in [("commit", "approved", True), ("commit", "plan_hash", "bad"),
                                     ("ids-page", "limit", 500), ("ids-page", "report_id", "../secret")]:
            case = load(ROOT / f"examples/{filename}.json")
            case["input"][key] = value
            with self.assertRaises(ValidationError):
                validate_case(case, self.tools)
        case = load(ROOT / "examples/ids-page.json")
        case["output"]["rows"][0]["command"] = "unexpected"
        with self.assertRaises(ValidationError):
            validate_case(case, self.tools)

    def test_wire_example(self):
        discover, caps, call, task, poll, final = messages()
        for req, res in ((discover, caps), (call, task), (poll, final)):
            self.assertEqual(req["id"], res["id"])
            self.assertEqual(req["params"]["_meta"]["io.modelcontextprotocol/protocolVersion"], "2026-07-28")
        self.assertEqual(task["result"]["taskId"], poll["params"]["taskId"])
        self.assertEqual(task["result"]["taskId"], final["result"]["taskId"])
        result = final["result"]["result"]
        self.assertEqual(result["structuredContent"], json.loads(result["content"][0]["text"]))
        example = {"tool": call["params"]["name"], "input": call["params"]["arguments"],
                   "output": result["structuredContent"]}
        validate_case(example, self.tools)
        self.assertEqual(example, load(ROOT / "skills/ifc-ids-check/examples/case.json"))

    def test_synthetic_quantities(self):
        def rows(name):
            with (ROOT / f"templates/{name}.csv").open(encoding="utf-8", newline="") as f:
                return list(csv.DictReader(f))
        rates = {(r["rate_code"], r["unit"]): Decimal(r["price"]) for r in rows("rates")}
        total = sum(Decimal(r["quantity"]) * rates[r["rate_code"], r["unit"]] for r in rows("boq"))
        self.assertEqual(total, Decimal("6000000"))
        tasks = rows("schedule")
        self.assertEqual({r["predecessor_id"] for r in tasks if r["activity_id"] == "D"}, {"B", "C"})


if __name__ == "__main__":
    unittest.main()
