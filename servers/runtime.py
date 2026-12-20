"""Validated calls shared between the stdio server, local CLI and job worker."""
from datetime import date
from functools import lru_cache
from importlib.util import find_spec
import json

from servers import coach, ledger, native, native_schema, openbim, operations, plans, workflow
from servers.operations.files import ADVISORY, DRAFTS
from servers.catalog import read_tools, Schema, FORMATS, wire_tool
from servers.storage import check
from servers.onboarding_schema import obj, onboarding, pick, string, tool

HEAVY = {"ifc_index", "ifc_validate_ids", "bim_detect_clashes", "qto_diff"}

# Job controls are dispatched by Hub.call rather than as synchronous operations.
JOBS = {"job_status", "job_cancel"}


@lru_cache(maxsize=24)
def registry(mode, hosts=()):
    tools = {t["name"]: t for t in onboarding()}
    tools.update((t["name"], t) for t in workflow.specs(mode))
    if mode == "mock_mode":
        t = tool("mock_native_check", "Simulate a native host preflight using synthetic data only.",
                 obj(host=pick("revit", "autocad", "navisworks"),
                     scenario=pick("ready", "busy", "stale", "denied")),
                 obj(simulated={"type": "boolean"}, state=pick("ready", "retry", "replan", "denied"),
                     report_id=string()))
        tools[t["name"]] = t
    available = set(operations.local()) | set(_core()) | JOBS
    if not find_spec("ezdxf"):
        available -= DRAFTS | {"cad_propose_entities"}
    if not find_spec("ifcopenshell"):
        available -= openbim.TOOLS | {"ifc_propose_conversion"}
    if not find_spec("ifctester"):
        available.discard("ifc_validate_ids")
    for name, definition in read_tools().items():
        if name not in available or definition["phase"] != 1:
            continue
        if definition["effect"] in {"commit", "preview", "plan"} and mode != "plan_and_approve":
            continue
        if mode == "mock_mode":
            continue
        tools[name] = wire_tool(definition)
    if mode == "mock_mode":
        tools["read_report"] = wire_tool(read_tools()["read_report"])
    elif hosts:
        tools.update(native_schema.specs(hosts, mode == "plan_and_approve", read_tools()))
        if mode == "plan_and_approve":
            tools["plan_actions"]["description"] += " For native previews set target_id=document_id and revision from native_status."
            tools["execute_plan"]["description"] += " Native plans require a second confirmation in Autodesk. Never retry an uncertain outcome."
    for name in HEAVY & tools.keys():
        src = tools[name]
        tools["submit_"+name] = tool("submit_"+name,
            "Queue this read-only job for clients without Tasks. Poll job_status. " + src["description"],
            src["inputSchema"], obj(job_id=string()))
        tools["result_"+name] = tool("result_"+name, "Get a completed compatibility job result for "+name,
                                     obj(result_id=string()), src["outputSchema"])
        src["description"] += f" MCP requires Tasks. Otherwise call submit_{name}."
    return tools


def enabled(ctx):
    return registry(ctx.mode, tuple(sorted(getattr(ctx, "native", ()))))


def validate(ctx, name, args, direction="input"):
    spec = enabled(ctx).get(name)
    check(spec, "TOOL_NOT_ENABLED")
    error = next(Schema(spec[direction+"Schema"], format_checker=FORMATS).iter_errors(args), None)
    if error:
        # When two closed signatures share a command, keep the precise error for
        # the requested signature. The complete oneOf validation has already failed.
        if error.validator == "oneOf" and not error.path and isinstance(args, dict):
            branches = error.validator_value
            if len(branches) == 2 and set(branches[1].get("properties", ())) == {"source_id"}:
                chosen = int("source_id" in args)
                error = next((child for child in error.context
                              if child.schema_path and child.schema_path[0] == chosen), error)
        field = ".".join(map(str, error.path)) or "object"
        raise ValueError(f"INVALID_{direction.upper()}: {field} ({error.validator})")


def _mock(ctx, name, args):
    state = {"ready": "ready", "stale": "replan", "busy": "retry", "denied": "denied"}[args["scenario"]]
    report = ctx.report([dict(subject=args["host"], rule="MOCK", outcome="info", detail=state)])
    return dict(simulated=True, report_id=report, state=state)


def _records(ctx, name, args):
    counts, issues = ledger.audit(ctx.read(args["ledger_id"]), args["role_id"],
                                  date.fromisoformat(args["as_of"]), max_issues=20000)
    rows = [dict(subject=f"line-{r['line']}", rule="ledger", outcome="warning",
                 detail=json.dumps(r, ensure_ascii=False)[:512]) for r in issues]
    return {**counts, "report_id": ctx.report(rows)}


def _plan(ctx, name, args):
    return getattr(plans, name)(ctx, **args)


def _core():
    return {"inspect_asset": lambda ctx, name, args: ctx.inspect(args["asset_id"]),
            "read_report": lambda ctx, name, args: ctx.page(**args),
            "records_check": _records,
            **dict.fromkeys(("plan_actions", "execute_plan", "prepare_revert"), _plan)}


@lru_cache(maxsize=1)
def handlers():
    def route(ctx, name, args):
        return workflow.dispatch(ctx, name, args, enabled(ctx))

    return operations.collect(operations.local(), _core(), dict.fromkeys(workflow.NAMES, route),
                              dict.fromkeys(native_schema.NAMES, native.run), {
        "onboarding_start": lambda ctx, name, args: coach.start(args["statement"], enabled(ctx)),
        "onboarding_step": lambda ctx, name, args: coach.step(**args, available=enabled(ctx)),
        "mock_native_check": _mock,
    })


def dispatch(ctx, name, args):
    handler = handlers().get(name)
    check(handler, "NOT_A_DIRECT_OPERATION")
    return handler(ctx, name, args)


def run(ctx, name, args):
    validate(ctx, name, args)
    output = dispatch(ctx, name, args)
    validate(ctx, name, output, "output")
    if "proposal_id" in output and name not in ADVISORY:
        plans.bind_review(ctx, name, output["proposal_id"], output["report_id"])
    return output


def safe_error(exc):
    if type(exc) is ValueError:
        return str(exc).replace("\n", " ")[:360]
    return "INPUT_OR_WORKER_ERROR (" + type(exc).__name__ + ")"
