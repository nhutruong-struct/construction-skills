"""Review and trade routing, including the two shared command signatures."""
from servers import practice, reviews, tables, trades


def definitions():
    return [*trades.definitions(), *reviews.definitions()]


def _trade(ctx, name, args):
    if practice.using_manifest(name, args):
        return reviews.run(ctx, name, args)
    return trades.worker(name).run(args)


def _delivery(ctx, name, args):
    if "expected_id" in args or practice.using_manifest(name, args):
        return reviews.run(ctx, name, args)
    return tables.run(name, args, ctx)


def handlers():
    return {**dict.fromkeys(reviews.directory(), reviews.run), **dict.fromkeys(trades.NAMES, _trade),
            "cde_check_delivery": _delivery}
