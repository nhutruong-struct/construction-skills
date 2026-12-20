"""Probe one explicit desktop PID, read a small sample and show local evidence."""
import argparse
import json
import sys

from servers import runtime
from servers.hub import Hub
from servers.storage import Project, check

SAMPLES = {
    "autocad": ("cad_read", [{"action": "drawing"}, {"action": "layers", "limit": 5}]),
    "revit": ("revit_read", [{"action": "view"}, {"action": "category", "category": "OST_Levels", "limit": 5}]),
    "navisworks": ("navis_read", [{"action": "models"}, {"action": "tests"}]),
}


def inspect(ctx):
    check(len(ctx.native) == 1 and ctx.mode == "read_only", "EXACTLY_ONE_READ_ONLY_HOST")
    host, = ctx.native
    hub = Hub(ctx)

    def call(name, **args):
        response = hub.call({"name": name, "arguments": args})
        check(not response["isError"], response["content"][0]["text"])
        return response["structuredContent"]

    status = call("native_status", host=host)
    name, samples = SAMPLES[host]
    result = dict(**status, checks=[])
    for query in samples:
        summary = call(name, document_id=status["document_id"], revision=status["revision"], query=query)
        page = call("read_report", report_id=summary["report_id"], cursor=None, limit=8)
        result["checks"].append(dict(query=query, **summary, **page))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", help="revit:PID, autocad:PID or navisworks:PID")
    parser.add_argument("--project", default="demo")
    parser.add_argument("--root", default=None)
    options = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    from servers.catalog import ROOT
    try:
        ctx = Project(options.root or ROOT / "data", options.project, native=[options.target])
        print(json.dumps(inspect(ctx), ensure_ascii=False, indent=2))
    except (ValueError, OSError) as exc:
        parser.error(runtime.safe_error(exc))


if __name__ == "__main__":
    main()
