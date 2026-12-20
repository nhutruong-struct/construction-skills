"""Optional verification against local copies of upstream JSON Schemas."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from jsonschema import Draft202012Validator
from servers.catalog import ROOT, build, load, read_tools, wire_tool, require
from servers.onboarding_schema import onboarding
from servers.workflow import specs
from tests.test_contracts import messages


def check(folder):
    documents = {}
    for key, metadata in load(ROOT / "schemas/protocol.lock.json").items():
        raw = (folder / f"mcp-{key}.json").read_bytes()
        require(sha256(raw).hexdigest() == metadata["sha256"], f"Bad digest for {key}")
        documents[key] = json.loads(raw)

    def validate(key, typename, data):
        spec = {**documents[key], "$ref": "#/$defs/" + typename}
        Draft202012Validator(spec).validate(data)

    discover, caps, call, task, poll, final = messages()
    validate("core", "DiscoverRequest", discover)
    validate("core", "DiscoverResultResponse", caps)
    validate("core", "CallToolRequest", call)
    validate("core", "JSONRPCResultResponse", task)
    validate("tasks", "CreateTaskResult", task["result"])
    validate("tasks", "GetTaskRequest", poll)
    validate("core", "JSONRPCResultResponse", final)
    validate("tasks", "GetTaskResult", final["result"])
    validate("core", "CallToolResult", final["result"]["result"])
    validate("skills", "ListSkillsResult", build())
    projected = [wire_tool(t) for t in read_tools().values()]
    projected.extend(onboarding())
    projected.extend(specs("plan_and_approve"))
    require(len({entry["name"] for entry in projected}) == len(projected), "Duplicate tool name")
    validate("core", "ListToolsResult", {"resultType": "complete", "cacheScope": "private",
                                         "ttlMs": 60000, "tools": projected})
    print(f"Schema checks passed: 6 messages, {len(projected)} catalog entries, {len(build()['skills'])} skills.")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
