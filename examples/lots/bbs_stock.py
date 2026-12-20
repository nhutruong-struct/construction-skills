"""Public scenarios. The BBS comes from readbacks. All lots and rates are fictional."""
import argparse
from base64 import b64encode
from hashlib import sha256
import csv
from io import StringIO
import json
from types import SimpleNamespace

from examples.lots import bbs_trial
from servers.bbs_stock_review import NAME
from servers.runtime import run
from servers.catalog import load
from servers.storage import check
from examples.trades.generate import case_hash


def inputs(bbs, mode):
    def lot(code, diameter, length, state="available", qty=1, grade="A615M-420"):
        return dict(lot_id=code, grade=grade, diameter_mm=diameter,
                    length_mm=length, quantity=qty, status=state)

    lots = [lot("K09-01", "9.5", 7500), lot("K09-02", "9.5", 4900),
            lot("K12-01", "12.7", 7000), lot("K15-01", "15.9", 2350),
            lot("K15-02", "15.9", 1900, qty=2), lot("GIU-01", "15.9", 11700, "reserved"),
            lot("KHOA-01", "9.5", 11700, "blocked"), lot("KHAC-01", "15.9", 11700, grade="CB400-V")]
    rates = [dict(grade="A615M-420", diameter_mm=d, stock_mm=11700, bar_vnd=v)
             for d, v in (("9.5", 122000), ("12.7", 214000), ("15.9", 330000))]
    if mode == "missing":
        rates.pop()
    elif mode == "empty":
        lots = []
    elif mode != "stock":
        raise ValueError("UNKNOWN_STOCK_SCENARIO")
    return dict(bbs=bbs, as_of="2026-12-18", inventory_source="DEMO-EMPTY" if not lots else "DEMO-KHO-01",
                price_source="DEMO-GIA-THIEU" if mode == "missing" else "DEMO-GIA-01",
                inventory=lots, rates=rates, cut_vnd=1500)


def cases():
    result = {}
    for rev, case in bbs_trial.cases().items():
        result[rev] = {}
        for mode in ("stock", "empty", "missing"):
            args = inputs(case["input"], mode)
            output = run(SimpleNamespace(mode="read_only"), NAME, args)
            result[rev][mode] = dict(tool=NAME, input=args, output=output)
    return result


def cutting_csv(out):
    """One row per input bar. Codes are restricted by the Hub schema."""
    buf = StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\r\n")
    keys = ("document", "revision", "as_of", "inventory_source", "price_source", "status", "write_allowed")
    fields = ("origin", "lot_id", "grade", "diameter_mm", "length_mm")
    writer.writerow([*keys, "bar", *fields, "marks", "cuts_mm", "cut_mm", "loss_mm", "offcut_mm",
                     "purchase_vnd", "cutting_vnd", "total_vnd", "complete", "optimal"])
    prices = {(g["grade"], g["diameter_mm"]): g["bar_vnd"] for g in out["cost"]["by_size"]}
    for i, p in enumerate(out["patterns"], 1):
        price = prices[p["grade"], p["diameter_mm"]] if p["origin"] == "new" else 0
        fee = len(p["marks"]) * out["cut_vnd"]
        writer.writerow([*(out[k] for k in keys), i, *(p[k] for k in fields),
                         " | ".join(p["marks"]), " | ".join(map(str, p["cuts_mm"])),
                         sum(p["cuts_mm"]), p["loss_mm"], p["offcut_mm"], price, fee,
                         price + fee if price is not None else None, out["cost"]["complete"], out["optimal"]])
    return "\ufeff" + buf.getvalue()


def public_stock():
    return {rev: {mode: dict(case=case, csv=cutting_csv(case["output"])) for mode, case in modes.items()}
            for rev, modes in cases().items()}


def workbooks(scenarios, *, build=False):
    manifest = bbs_trial.REPORTS / "bbs-stock-manifest.json"
    signatures, books = {}, {}
    for rev in ("A", "B"):
        modes = {m: item["case"] for m, item in scenarios[rev].items()}
        path = bbs_trial.REPORTS / f"bbs-stock-{rev}.xlsx"
        check(not path.is_symlink(), "UNSAFE_STOCK_BOOK")
        if build:
            from examples.lots.bbs_stock_book import build as workbook
            path.write_bytes(workbook(modes))
        check(0 < path.stat().st_size < 1_000_000, "INVALID_STOCK_BOOK")
        data = path.read_bytes()
        signatures[path.name] = dict(cases=case_hash(modes), sha256=sha256(data).hexdigest())
        books[rev] = b64encode(data).decode("ascii")
    if build:
        manifest.write_bytes((json.dumps(signatures, indent=2) + "\n").encode())
    check(load(manifest) == signatures, "STALE_STOCK_BOOK")
    return books


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--revision", choices=["A", "B"], default="B")
    cli.add_argument("--mode", choices=["stock", "empty", "missing"], default="stock")
    cli.add_argument("--export", choices=["input", "output", "csv"], default="output")
    cli.add_argument("--build", action="store_true", help="Regenerate both public workbooks and the manifest")
    args = cli.parse_args()
    scenarios = public_stock()
    if args.build:
        workbooks(scenarios, build=True)
        print("Built stock workbooks A/B")
        raise SystemExit
    entry = scenarios[args.revision][args.mode]
    if args.export == "csv":
        import sys
        sys.stdout.buffer.write(entry["csv"].encode("utf-8"))
    else:
        print(json.dumps(entry["case"][args.export], ensure_ascii=False, indent=2))
