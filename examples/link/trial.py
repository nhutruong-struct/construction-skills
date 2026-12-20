"""Review a pair of 4D/5D extracts locally. Defaults to the public, synthetic examples."""
import argparse
from base64 import b64encode
import json
from pathlib import Path

from servers import link_review, review_assets
from servers.storage import check

HERE = Path(__file__).resolve().parent
SCENARIOS = ("base", "codes", "price", "reports")


def _bytes(path, limit):
    check(path.is_file() and path.stat().st_size <= limit, "INVALID_LOCAL_REVIEW_FILE")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    check(len(raw) <= limit, "INVALID_LOCAL_REVIEW_FILE")
    return raw


def read(folder, tables=False):
    sources = {k: review_assets.parse(_bytes(folder / (k + ".json"), 2 * 1024**2))
               for k in link_review.SOURCES}
    if tables:
        from servers.link_tables import apply_tables

        sources = apply_tables(sources, _bytes(folder / "wbs.csv", 8 * 1024**2),
                               _bytes(folder / "boq.xlsx", 8 * 1024**2))
    return sources


def sample(key="base"):
    check(key in SCENARIOS, "UNKNOWN_LINK_SCENARIO")
    sources = read(HERE)
    if key == "codes":
        rows = sources["mapping"]["after"]["allocations"]
        rows[0]["weight"] = "0.50"
        rows[2]["wbs_id"] = "02"
        rows[3]["item_code"] = "404"
    elif key == "price":
        sources["boq"]["after"]["items"][0]["unit_price_vnd"] = None
    elif key == "reports":
        control = sources["schedule"]["after"]["planning_report"]["activities"][-1]
        control.update(forecast_finish="2026-05-06", finish_variance_days=1)
        qs = sources["boq"]["after"]["qs_report"]
        qs["items"][0].update(quantity="14", amount_vnd="18200000")
        qs["total_vnd"] = "30505000"
    return sources


def cases():
    result = {}
    for key in SCENARIOS:
        sources = sample(key)
        review = link_review.evaluate(sources)
        check(review["complete"] == (key == "base"), "UNEXPECTED_LINK_RESULT")
        result[key] = dict(input=sources, output=review)
    return result


def public_link():
    from examples.link.control import audit

    demos = cases()
    base = demos["base"]
    control = audit(base["input"], base["output"])
    files = {name: b64encode((HERE / name).read_bytes()).decode("ascii")
             for name in ("wbs.csv", "boq.xlsx", "review.xlsx")}
    return dict(cases=demos, control=control, files=files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--case", choices=SCENARIOS)
    options.add_argument("--input", type=Path, help="Combined JSON or a directory with four JSON assets")
    parser.add_argument("--tables", action="store_true", help="Read activities and prices from wbs.csv and boq.xlsx")
    parser.add_argument("--full", action="store_true", help="Print complete review including any blocking issues")
    args = parser.parse_args()
    if args.tables and (args.case or args.input and not args.input.is_dir()):
        parser.error("Use --tables with a directory or with the default example only")
    try:
        if args.input and not args.input.is_dir():
            sources = review_assets.parse(_bytes(args.input, 8 * 1024**2), 8 * 1024**2)
        elif args.input or args.tables:
            sources = read(args.input or HERE, args.tables)
        else:
            sources = sample(args.case or "base")
        review = link_review.evaluate(sources)
        if not args.input and args.case in (None, "base"):
            from examples.link.control import audit
            audit(sources, review)
        result = review if args.full else dict(
            complete=review["complete"], delta_vnd=review["delta_vnd"], effects=review["changes"]["effects"],
            totals_vnd=[review[k]["total_vnd"] for k in link_review.STAGES],
            forecast_finish=[review[k]["forecast"]["forecast_finish"] for k in link_review.STAGES],
            unmatched=review["unmatched"], ambiguous=review["ambiguous"], issues=review["issues"])
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    except (ValueError, OSError, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
