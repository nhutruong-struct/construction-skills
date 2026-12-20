"""A strict CSV exchange for CS-FM-1, including local readback comparison."""
from collections import Counter
import csv
from hashlib import sha256
import io

from servers.handover_review import BIND, DIGEST, FM_FIELDS, PROFILE, _date, _identity, _source, _valid
from servers.review_assets import fingerprint
from servers.storage import check


def _cell(text):
    check(type(text) is str and text and text.isprintable() and text == text.strip()
          and text[0].isalnum() and len(text) <= 160, "FM_INVALID_CELL")
    return text


def _rows(package):
    check(type(package) is dict and package.get("schema") == PROFILE and package.get("profile") == "fm"
          and package.get("review_only") is True, "FM_EXPECTED_LOCAL_PACKAGE")
    assets = package.get("assets")
    check(type(assets) is list and type(package.get("count")) is int
          and 0 < len(assets) == package["count"] <= 500, "FM_INVALID_COUNT")
    metadata = {"schema", "profile", "review_only", "count", "fingerprints", "warnings", *BIND,
                "observed_on", "effective_on", "review_sha256", "assets"}
    check(set(package) == metadata and type(package["fingerprints"]) is dict
          and set(package["fingerprints"]) == {"model", "requirements"}
          and all(type(v) is str and DIGEST.fullmatch(v) for v in
                  [package["source_sha256"], *package["fingerprints"].values()])
          and type(package["warnings"]) is list and _date(package["observed_on"])
          and _date(package["effective_on"]) and package["observed_on"] <= package["effective_on"],
          "FM_INVALID_METADATA")
    _source(package, package["project_id"])
    consistent = (*BIND, "observed_on", "effective_on")
    result = []
    for asset in assets:
        check(type(asset) is dict and set(asset) == set(FM_FIELDS) and asset["verified"] is True,
              "FM_INVALID_ROW")
        check(all(asset[k] == package[k] for k in consistent)
              and all(_valid(k, v) for k, v in asset.items()
                      if k not in ("observed_on", "effective_on", "source_sha256"))
              and asset["installed_on"] <= asset["observed_on"]
              and asset["installed_on"] <= asset["warranty_until"], "FM_INVALID_VALUE")
        result.append({k: "true" if k == "verified" else _cell(asset[k]) for k in FM_FIELDS})
    for k in ("name", "asset_id", "fm_id", "ifc_guid", "serial"):
        check(len({_identity(k, r[k]) for r in result}) == len(result), "FM_AMBIGUOUS_KEYS")
    check(package["review_sha256"] == fingerprint({k: v for k, v in package.items() if k != "review_sha256"}),
          "FM_REVIEW_MISMATCH")
    return result


def export(package):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=FM_FIELDS, lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(_rows(package))
    return out.getvalue().encode("utf-8-sig")


def parse(data):
    check(type(data) is bytes and 0 < len(data) <= 2 * 1024**2, "FM_INVALID_SIZE")
    records = []
    try:
        reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        check(next(reader, []) == list(FM_FIELDS), "FM_INVALID_COLUMNS")
        for row in reader:
            check(len(records) < 500 and len(row) == len(FM_FIELDS), "FM_INVALID_TABLE")
            records.append(dict(zip(FM_FIELDS, map(_cell, row), strict=True)))
    except (csv.Error, UnicodeError) as error:
        raise ValueError("FM_INVALID_CSV") from error
    return records


def compare(package, returned):
    """Compare every cell using the owner's case-sensitive asset ID, never by row order."""
    expected = {row["asset_id"]: row for row in _rows(package)}
    rows = parse(returned)
    counts = Counter(row["asset_id"].casefold() for row in rows)
    received, issues = set(), []
    for line, row in enumerate(rows, 2):
        key = row["asset_id"]
        if counts[key.casefold()] != 1:
            issues.append(dict(line=line, code="FM_DUPLICATE", field="asset_id"))
        if key not in expected:
            issues.append(dict(line=line, code="FM_EXTRA", field="asset_id"))
            continue
        received.add(key)
        for field in FM_FIELDS:
            if row[field] != expected[key][field]:
                issues.append(dict(line=line, code="FM_CHANGED", field=field))
    for key in sorted(expected.keys() - received):
        issues.append(dict(line=0, code="FM_MISSING", field="asset_id", asset_id=key))
    return dict(matched=not issues, expected=len(expected), received=len(rows), issues=issues,
                sent=False, sha256=sha256(returned).hexdigest())
