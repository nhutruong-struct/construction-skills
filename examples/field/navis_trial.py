"""Replay only published synthetic evidence. No desktop transport or project files."""
import argparse
from hashlib import sha256
from base64 import b64decode, b64encode
import json
from pathlib import Path
from types import SimpleNamespace

from examples.field.regressions import fixture
from examples.trades import export_bcf
from servers import native, navis_capture, navis_reconcile, runtime, verify_navis

PIN = dict(host="navisworks", pid=1234, document_id="navisworks_1234_" + "a"*32, revision="b"*64)


def inventories(header):
    models = [dict(model_id=f"00000000-0000-0000-0000-00000000010{i}",
                   source_id=f"00000000-0000-0000-0000-00000000020{i}",
                   name=name, units="Millimeters", total=2, truncated=False)
              for i, name in enumerate(("KC", "DHKK"), 1)]
    saved = dict(header, total=2)
    del saved["returned"]
    # A different saved test has the same label. Selection must use the GUID.
    return dict(models=models, tests=[dict(saved, test_id="00000000-0000-0000-0000-00000000000f"), saved])


def simulated_input(key):
    if key not in ("match", "drift", "held"):
        raise ValueError("UNKNOWN_SCENARIO")
    args, ref = fixture("navis-simulated"), fixture("navis-reference")
    headings = inventories(verify_navis._report_rows(args["pages"])[0])
    reports = {"results": args.pop("report")}
    pages = {"results": args.pop("pages")}
    if key == "drift":
        ref["results"][0]["result_id"] = "00000000-0000-0000-0000-00000000001e"
        ref["results"][1].update(status="Reviewed", signed_distance_mm=12)
    if key == "held":
        for raw, row, status in zip(pages["results"][1]["rows"][1:3], ref["results"][1:3],
                                    ("Approved", "Resolved")):
            raw["detail"] = json.dumps(dict(json.loads(raw["detail"]), status=status), ensure_ascii=False)
            row["status"] = status
    for letter, (action, rows) in zip("bc", headings.items()):
        reports[action] = dict(report_id="rep_" + letter*24, count=len(rows))
        pages[action] = [dict(rows=list(native._evidence("navisworks", action, rows)), next_cursor=None)]

    def replay(name, params):
        if name == "native_status":
            return dict(PIN, protocol_version=2)
        if name == "navis_read":
            return reports[params["query"]["action"]]
        if name == "read_report":
            action = next(k for k, rep in reports.items() if rep["report_id"] == params["report_id"])
            return pages[action][{None: 0, "more": 1}[params["cursor"]]]
        raise ValueError("UNEXPECTED_TOOL")

    capture = navis_capture.collect(replay, PIN, args["test_id"], args["last_run"])
    return dict(args, capture=capture, reference=ref)


def public_navis():
    from examples.field.navis_receiver import verify

    cases = {}
    for key in ("match", "drift", "held"):
        inputs = simulated_input(key)
        out = runtime.run(SimpleNamespace(mode="read_only"), navis_reconcile.NAME, inputs)
        cases[key] = dict(tool=navis_reconcile.NAME, input=inputs, output=out)
        if (out["matched"], out["reviewable"], out["review"] is not None) != (
                key != "drift", key == "match", key == "match"):
            raise ValueError("UNEXPECTED_NAVIS_GATE")
    _, case = navis_reconcile.evaluate(cases["match"]["input"])
    payload = export_bcf.build(case)
    return dict(cases=cases, data=b64encode(payload).decode("ascii"), receipt=dict(verify(payload, case), sha256=sha256(payload).hexdigest()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-client", action="store_true", help="Also reopen with bcf-client")
    parser.add_argument("--receive", type=Path, help="Check an offline copy of the DEMO BCF only")
    args = parser.parse_args()
    from examples.field.navis_receiver import verify

    demo = public_navis()
    _, case = navis_reconcile.evaluate(demo["cases"]["match"]["input"])
    payload = b64decode(demo["data"])
    if args.receive:
        if not args.receive.is_file() or args.receive.stat().st_size > 2**20:
            parser.error("Expected a DEMO file up to 1 MiB")
        with args.receive.open("rb") as source:
            payload = source.read(2**20 + 1)
    receipt = verify(payload, case, check_client=args.check_client)
    receipt['sha256'] = sha256(payload).hexdigest()
    summary = {key: dict(matched=o["matched"], reviewable=o["reviewable"],
                         hits=len(o["rows"]), issues=[i["code"] for i in o["issues"]])
               for key, entry in demo["cases"].items() for o in [entry["output"]]}
    print(json.dumps(dict(simulated=True, cases=summary, receipt=receipt), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
