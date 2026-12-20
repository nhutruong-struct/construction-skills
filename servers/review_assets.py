"""Read small, explicitly registered JSON snapshots without following references."""
from hashlib import sha256
import json
from math import isfinite

from servers.storage import check, encode


def _unique(pairs):
    row = dict(pairs)
    check(len(row) == len(pairs), "DUPLICATE_JSON_FIELD")
    return row


def _float(raw):
    value = float(raw)
    check(isfinite(value), "NONFINITE_JSON_NUMBER")
    return value


def parse(raw, limit=2 * 1024**2):
    check(isinstance(raw, bytes) and 0 < len(raw) <= limit, "REVIEW_FILE_SIZE")
    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique,
                          parse_constant=_float, parse_float=_float)
        check(isinstance(data, dict), "EXPECTED_REVIEW_OBJECT")
        encode(data)  # Invalid Unicode, including escaped unpaired surrogates.
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("INVALID_REVIEW_JSON") from exc
    return data


def read(ctx, key):
    check(ctx.kind(key) == "json", "EXPECTED_JSON")
    return parse(ctx.read(key))


def fingerprint(document):
    """Hash the canonical local JSON representation, not its original file bytes."""
    return sha256(encode(document)).hexdigest()
