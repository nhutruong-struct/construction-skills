"""Price the current measured walls of one work lot in whole Vietnamese đồng."""
from collections import defaultdict
from decimal import Context, Decimal, ROUND_HALF_UP, localcontext

from jsonschema import Draft202012Validator

from servers import qs_wall_boq
from servers.onboarding_schema import obj, pick, string
from servers.storage import check


def _price_schema():
    return dict(string(18), pattern=r"^[1-9][0-9]{0,17}$")


def prices_schema():
    code = qs_wall_boq.spec()["outputSchema"]["properties"]["source"]
    row = obj(item_code=code, unit=pick("m2", "m3"), unit_price_vnd=_price_schema())
    return obj(source=code, revision=code, currency=pick("VND"),
               items=dict(type="array", items=row, minItems=0, maxItems=64))


def output_schema():
    fields = qs_wall_boq.spec()["outputSchema"]["properties"]
    code = fields["source"]
    quantity = fields["lines"]["items"]["properties"]["net_m2"]
    amount = dict(string(32), pattern=r"^(?:0|[1-9][0-9]*)$")

    def optional(field):
        return {"anyOf": [field, pick("")]}

    line = obj(wall_id=code, item_code=optional(code), unit=pick("m2", "m3", ""),
               quantity=optional(quantity), unit_price_vnd=optional(_price_schema()), amount_vnd=optional(amount),
               status=pick("priced", "unmapped", "missing_price", "unit_mismatch"))
    return obj(complete={"type": "boolean"}, subtotal_vnd=amount,
               total_vnd={"anyOf": [amount, {"type": "null"}]},
               lines=dict(type="array", items=line, minItems=1, maxItems=64))


def _key(item, spellings):
    code = item["item_code"]
    check(code.isprintable(), "BAD_ITEM_CODE")
    check(spellings.setdefault(code.lower(), code) == code, "AMBIGUOUS_CODE")
    return code, item["unit"]


def _check_quantities(qs, spellings):
    """Check the snapshot before joining it to a separate price book."""
    current = defaultdict(Decimal)
    walls, unmapped = set(), []
    for line in qs["lines"]:
        check((line["source"], line["revision"]) == (qs["source"], qs["revision"]),
              "QS_SOURCE_MISMATCH")
        wall = line["wall_id"]
        check(wall.isprintable() and wall.lower() not in walls, "INVALID_OR_DUPLICATE_WALL")
        walls.add(wall.lower())
        item = line["boq"]
        if item is None:
            unmapped.append(wall)
            continue
        key = _key(item, spellings)
        quantity = item["quantity"]
        check(quantity.isprintable() and quantity == line["net_" + item["unit"]]
              and Decimal(quantity) > 0, "QS_QUANTITY_MISMATCH")
        current[key] += Decimal(quantity)
    check(unmapped == qs["unmapped"], "QS_UNMAPPED_MISMATCH")

    seen = set()
    for row in qs["totals"]:
        key = _key(row, spellings)
        check(key not in seen and (row["status"] == "previous_only") == (key not in current)
              and row["current"].isprintable()
              and Decimal(row["current"]) == current.get(key, 0), "QS_TOTAL_MISMATCH")
        seen.add(key)
    check(current.keys() <= seen, "QS_TOTAL_MISMATCH")


def evaluate(qs, prices):
    """Price each QS line once. A partial subtotal never becomes the total."""
    check(Draft202012Validator(prices_schema()).is_valid(prices), "INVALID_LOT_PRICES")
    check(Draft202012Validator(qs_wall_boq.spec()["outputSchema"]).is_valid(qs), "INVALID_LOT_QS")
    for source in (prices, qs):
        check(source["source"].isprintable() and source["revision"].isprintable(), "INVALID_LOT_SOURCE")
    spellings, rates = {}, {}
    for item in prices["items"]:
        key = _key(item, spellings)
        check(key not in rates, "DUPLICATE_PRICE")
        check(item["unit_price_vnd"].isascii() and item["unit_price_vnd"].isdigit(), "INVALID_LOT_PRICES")
        rates[key] = item["unit_price_vnd"]
    priced_codes = {code for code, _ in rates}

    # Each net quantity already includes count. At most 24 quantity digits
    # times 18 rate digits, then round per line before summing up to 64 walls.
    subtotal = Decimal(0)
    lines = []
    with localcontext(Context(prec=42, rounding=ROUND_HALF_UP)):
        _check_quantities(qs, spellings)
        for wall in qs["lines"]:
            item = wall["boq"]
            row = dict(wall_id=wall["wall_id"], item_code="", unit="", quantity="",
                       unit_price_vnd="", amount_vnd="", status="unmapped")
            lines.append(row)
            if item is None:
                continue
            row.update(item)
            code = item["item_code"]
            rate = rates.get((code, item["unit"]))
            if rate is None:
                row["status"] = "unit_mismatch" if code in priced_codes else "missing_price"
                continue
            charge = (Decimal(item["quantity"]) * Decimal(rate)).quantize(Decimal(1))
            row.update(status="priced", unit_price_vnd=rate, amount_vnd=str(charge))
            subtotal += charge

    complete = all(line["status"] == "priced" for line in lines)
    return dict(complete=complete, subtotal_vnd=str(subtotal),
                total_vnd=str(subtotal) if complete else None, lines=lines)
