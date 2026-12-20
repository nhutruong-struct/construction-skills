"""Runtime contracts for assignment routing, handovers and review of small supplied snapshots."""
from collections import Counter
import re

from servers import bim_modeler, project_memory, work_router
from servers import cad_check_tool, navis_check_tool, navis_reconcile, revit_check_tool
from servers.onboarding_schema import obj, string, tool
from servers.storage import check, encode

REVIEWS = {"cad_review_layers", "revit_review_parameters"}
BRIDGE_CHECKS = {"cad_check_rectangle": cad_check_tool, "navis_check_saved_clashes": navis_check_tool,
                 "revit_check_wall": revit_check_tool, navis_reconcile.NAME: navis_reconcile}
NAMES = REVIEWS | project_memory.NAMES | {"work_route", "bim_modeler_step"} | BRIDGE_CHECKS.keys()


def _review_specs():
    def batch(items, limit=100, minimum=1):
        return {"type": "array", "items": items, "minItems": minimum, "maxItems": limit}

    flag = {"type": "boolean"}
    layer = obj(name=string(), color_index={"type": "integer", "minimum": 1, "maximum": 255},
                is_locked=flag, is_frozen=flag, is_off=flag)
    param = obj(name=string(), value={"type": "string", "maxLength": 160})
    element = obj(element_id=string(), category=string(), parameters=batch(param, 64, 0))
    rule = obj(category=string(), name=string(), allowed_values=batch(string(160), 32, 0))
    count = {"type": "integer", "minimum": 0}
    output = obj(report_id=string(), source=string(), revision=string(), received=count,
                 reviewed=count, skipped=count,
                 findings=count, warnings=count, scope=string(300))
    return [
        tool("cad_review_layers",
             "Compare a small supplied dwg_list_layers snapshot to explicit project rules. "
             "Use only the five fields in the schema, up to 256 layers, 256 KiB. Supply code and revision. "
             "Read findings with read_report. Skipped records are not verified. "
             "No connection or DWG edits.",
             obj(source=string(), revision=string(), layers=batch(layer, 256, 0), rules=batch(layer, 256)), output),
        tool("revit_review_parameters",
             "Review supplied Revit element parameter strings against project rules. "
             "Use allowed_values=[] for required but unrestricted values. Read report via read_report. "
             "Up to 100 elements and 64 rules, 256 KiB. Skipped elements are not verified. "
             "Does not inspect the active model or grant approval.",
             obj(source=string(), revision=string(), elements=batch(element, 100, 0), rules=batch(rule, 64)), output)
    ]


def specs(mode):
    definitions = [*work_router.specs(mode), *bim_modeler.specs(mode), *project_memory.specs(mode)]
    if mode != "mock_mode":
        definitions.extend(_review_specs())
        definitions.extend(module.spec() for module in BRIDGE_CHECKS.values())
    return definitions


def dispatch(ctx, name, args, available):
    if name in project_memory.NAMES:
        return project_memory.run(ctx, name, args)
    if name == "work_route":
        return work_router.run(ctx, name, args, available)
    if name == "bim_modeler_step":
        return bim_modeler.run(ctx, name, args, available)
    check(name in NAMES and ctx.mode != "mock_mode", "TOOL_NOT_ENABLED")
    check(len(encode(args)) <= 256 * 1024, "SPLIT_REVIEW_SCOPE")
    for field in ("source", "revision"):
        value = args[field]
        check(value.isprintable() and value == value.strip()
              and re.fullmatch(r"[\w.() -]+", value) and ".." not in value and value != ".",
              "EXPECTED_DOCUMENT_CODE_OR_REVISION")
    if name in BRIDGE_CHECKS:
        return BRIDGE_CHECKS[name].run(args)
    rules = args["rules"]
    if name == "cad_review_layers":
        from servers.cad_layer_review import review
        records = args["layers"]
        actual = Counter(r["name"].casefold() for r in records)
        expected = Counter(r["name"].casefold() for r in rules)
        reviewed = sum(n == 1 and expected[k] == 1 for k, n in actual.items())
    else:
        from servers.revit_parameter_review import review
        records = args["elements"]
        actual = Counter(r["element_id"] for r in records)
        categories = {r["category"] for r in rules}
        reviewed = sum(actual[r["element_id"]] == 1 and r["category"] in categories for r in records)
    rows = review(records, rules)
    scope = ("Chỉ đối chiếu bản trích và quy tắc đã cung cấp." if reviewed
             else "Chưa có dòng duy nhất khớp quy tắc. Kiểm tra lại phạm vi trước khi kết luận.")
    return dict(report_id=ctx.report(rows), source=args["source"], revision=args["revision"],
                received=len(records), reviewed=reviewed, skipped=len(records)-reviewed, findings=len(rows),
                warnings=sum(row["outcome"] == "warning" for row in rows),
                scope=scope)
