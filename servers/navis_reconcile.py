"""Gate draft review on an independent comparison of three saved reports."""
from servers import native_schema, navis_capture, navis_check_tool, navis_compare
from servers.onboarding_schema import obj, pick, string, tool

NAME = "navis_reconcile_saved"


def spec():
    base = navis_check_tool.spec()
    fields = base["inputSchema"]["properties"].copy()
    report, pages = fields.pop("report"), fields.pop("pages")
    guid = fields["test_id"]
    flag = {"type": "boolean"}
    null = {"type": "null"}

    def batch(items, limit, minimum=0):
        return dict(type="array", items=items, minItems=minimum, maxItems=limit)

    def evidence(action):
        page = pages["items"]["anyOf"][0]["properties"]
        part = page["rows"]["items"]["properties"]
        item = obj(**dict(part, rule=pick(action)))
        record = obj(rows=batch(item, 100, 1), next_cursor=page["next_cursor"])
        count = dict(type="integer", minimum=0, maximum=199 if action == "results" else 200)
        return obj(report=obj(report_id=report["properties"]["report_id"], count=count),
                   pages=batch(navis_check_tool.evidence_page(record), 400, 1))

    pin = obj(host=pick("navisworks"), pid=native_schema.ID, **native_schema.PIN)
    capture = obj(pin=pin, models=evidence("models"), tests=evidence("tests"), results=evidence("results"))
    row = obj(result_id=guid, item_a=guid, item_b=guid, status=pick(*navis_capture.RESULT_STATUSES),
              signed_distance_mm=dict(type="number", minimum=-1000000, maximum=1000000))
    reference = obj(test_id=guid, last_run=fields["last_run"], model_ids=batch(guid, 200, 1),
                    results=batch(row, 199))
    issue = obj(code=string(), result_id={"anyOf": [guid, null]}, message=string(512))
    fields["labels"] = dict(fields["labels"], maxItems=199)
    return tool(NAME, "Compare saved Navisworks models, tests and paginated results with a separate "
                "Clash Detective checklist in signed mm (negative penetration). Up to 199 hits, "
                "256 KiB total. Only matching eligible batches of up to 100 hits can yield draft "
                "topics. Never contacts a host, reruns a test, approves, closes or sends issues.",
                obj(**fields, capture=capture, reference=reference),
                obj(source=fields["source"], revision=fields["revision"], test_id=guid,
                    last_run=fields["last_run"], matched=flag, reviewable=flag, rows=batch(row, 199),
                    issues=batch(issue, 2048), review={"anyOf": [base["outputSchema"], null]}))


def evaluate(args):
    values = dict(args)
    capture, reference = values.pop("capture"), values.pop("reference")
    decoded = navis_capture.decode(capture, values["test_id"], values["last_run"])
    comparison = navis_compare.compare(decoded, reference, values["distance_unit"], values["sign_convention"])
    case = None
    if comparison["reviewable"]:
        case = navis_check_tool.case(dict(values, **capture["results"]))
    source = {k: values[k] for k in ("source", "revision", "test_id", "last_run")}
    return dict(**source, **comparison, review=case["output"] if case else None), case


def run(args):
    return evaluate(args)[0]
