"""Run the approved IFC/IDS fixtures in memory. The guide only reads the receipt."""
import argparse
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import sys

from servers import openbim
from servers.storage import check


ROOT = Path(__file__).resolve().parents[2]
RESULT = Path(__file__).with_name("ifc-results.json")
FIXTURES = {
    "legacy.ifc": "1e340582ef5e0c565664069398fd52641cf73b0c2747e2a0618efd8456e63f99",
    "walls.ifc": "66fb2389547727de9b99ffbf1aec82e1b546bb5ac3a38ab9dc0c14f6b9e07d23",
    "infra.ifc": "d26683ce940080c734bbebdffc9a3f8e003930d6ee512629b05ad7ac817d74e0",
    "walls.ids": "77a817a81f6fcfc25e131f43941ed5488fef7b5bb505601e49fdd34223496113",
}
ENGINES = {"ifcopenshell": "0.8.5", "ifctester": "0.8.5", "xmlschema": "4.3.2"}
XSD = "8975dc18bd18f08a345a430a22bf317a54d94671b7db01400042fa43b6c0d1f3"
MISSING = "2O2Fr$t4X7Zf8NOew3FLOH"
EMPTY = "0rTMWQn4X4qwa9v0k5xakl"
SINGLE = "3zh20KCK1PjhJoTQp8WFQs"
SCHEMAS = [
    ("legacy.ifc", "IFC2X3", 1, 11),
    ("walls.ifc", "IFC4", 12, 24),
    ("infra.ifc", "IFC4X3_ADD2", 1, 11),
]


def _case(key, verdict, checked, failed, skipped, findings, reason):
    return dict(id=key, verdict=verdict, checked=checked, failed=failed,
                skipped=skipped, findings=findings, reason=reason)


# Counts are facet evaluations, failed evaluations, excluded specifications and
# report rows respectively. A rejected input has no IDS result.
EXPECTED = [
    _case("w01", "fail", 12, 2, 0, 2, "Pset_WallCommon.FireRating thiếu ở Wall 11, rỗng ở Wall 12."),
    _case("w01_pass", "pass", 12, 0, 0, 0, "Bản sao có giá trị DEMO trên cả 12 tường."),
    _case("wrong_version", "incomplete", 0, 0, 1, 1, "W01 chỉ xét IFC4, bỏ qua IFC4X3_ADD2."),
    _case("empty_required", "fail", 0, 0, 0, 1, "Không có cửa dù quy tắc yêu cầu ít nhất một cửa."),
    _case("empty_optional", "pass", 0, 0, 0, 1, "Cho phép không có cửa, độ phủ bằng 0."),
    _case("prohibited_property", "fail", 12, 10, 0, 10, "Mười tường có giá trị của trường bị cấm."),
    _case("prohibited_scope", "fail", 0, 0, 0, 12, "Cấm tường ngay ở bước chọn đối tượng."),
    _case("duplicate_guid", "fail", None, None, None, 2, "Hai tường cùng GlobalId, tách theo số STEP."),
    _case("invalid_xsd", "rejected", None, None, None, None, "IDS thiếu thuộc tính ifcVersion bắt buộc."),
    _case("dtd", "rejected", None, None, None, None, "Chặn DTD chứa thực thể ngoài trước khi đọc XML."),
    _case("unsupported_schema", "unsupported", None, None, None, None, "Không tự đổi IFC4X3 thành IFC4X3_ADD2."),
]


def _inputs():
    files = {}
    for filename, digest in FIXTURES.items():
        raw = (ROOT / "examples/openbim" / filename).read_bytes()
        check(sha256(raw).hexdigest() == digest, "IFC_FIXTURE_CHANGED " + filename)
        files[filename] = raw
    return files


def _receipt(schemas, cases):
    sources = {"examples/openbim/" + name: digest for name, digest in FIXTURES.items()}
    for path in ("examples/acceptance/ifc.py", "servers/openbim.py"):
        sources[path] = sha256((ROOT / path).read_bytes()).hexdigest()
    return dict(synthetic=True, engines=ENGINES.copy(), xsd_sha256=XSD, sources=sources, schemas=schemas,
                cases=cases, w01=dict(absent=MISSING, empty=EMPTY),
                limits=["Chỉ kiểm thuộc tính và khóa trên mẫu tổng hợp, ghi và đọc lại trong bộ nhớ.",
                        "Chưa kiểm quy tắc EXPRESS, hình học, định vị theo tuyến hoặc chuyển phiên bản.",
                        "DEMO chỉ dùng để thử sự hiện diện của thuộc tính."])


def _encoded(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def _expected_bytes():
    schemas = [dict(schema=schema, source=name, elements=n, roots=roots, length_unit="METRE",
                    roundtrip=True, validation_errors=0, missing_fire_rating=1, empty_fire_rating=int(n == 12))
               for name, schema, n, roots in SCHEMAS]
    return _encoded(_receipt(schemas, EXPECTED))


def public_ifc():
    """Read the allowlisted result without importing the optional file engines."""
    _inputs()
    raw = RESULT.read_bytes()
    check(raw == _expected_bytes(), "IFC_RECEIPT_MISMATCH")
    return json.loads(raw)


class _Memory:
    """One worker call. Retain only its index and report, with no project on disk."""
    def __init__(self, model, ids=None):
        self.files = {"model": model, "ids": ids}

    def read(self, key):
        return self.files[key]

    def put(self, kind, data):
        check(kind == "json", "IFC_INDEX_FORMAT")
        self.index = data
        return "index"

    def report(self, rows):
        self.rows = list(rows)
        return "report"


def _ids(model, xml, expected, findings):
    ctx = _Memory(model, xml)
    result = openbim.run("ifc_validate_ids", dict(model_id="model", ids_id="ids"), ctx)
    counts = tuple(result[k] for k in ("verdict", "checked", "failed", "skipped"))
    actual = [(r["subject"], r["outcome"], r["detail"]) for r in ctx.rows]
    check(counts == expected and all(r["rule"] == "W01" for r in ctx.rows)
          and sorted(actual) == sorted(findings), "IDS_RESULT_MISMATCH")
    return (*counts, len(actual))


def _validate(model):
    from ifcopenshell.validate import json_logger, validate

    log = json_logger()
    validate(model, log, express_rules=False)
    check(not log.statements, "IFC_VALIDATION_ERROR")


def _snapshot(raw, schema, n, roots):
    from ifcopenshell.util.element import get_pset

    model = openbim._model(raw)
    _validate(model)
    ctx = _Memory(raw)
    result = openbim.run("ifc_index", {"model_id": "model"}, ctx)
    index = ctx.index
    check((result["schema"], result["elements"]) == (schema, n) and not ctx.rows
          and index["sha256"] == sha256(raw).hexdigest() and index["units"]["LENGTHUNIT"] == "METRE",
          "IFC_INDEX_MISMATCH")
    keys = sorted((obj.GlobalId, obj.is_a()) for obj in model.by_type("IfcRoot"))
    check(len(keys) == roots == len({guid for guid, _ in keys}), "IFC_KEY_MISMATCH")
    walls = {w.GlobalId: w for w in model.by_type("IfcWall")}
    elements = sorted((e["guid"], e["class"], e["name"], e["container"]) for e in index["elements"])
    check(len(elements) == n and {e[0] for e in elements} == walls.keys()
          and all(typ == "IfcWall" and container and walls[guid].Name == name
                  for guid, typ, name, container in elements), "IFC_ELEMENT_MISMATCH")
    values = {g: get_pset(w, "Pset_WallCommon", "FireRating") for g, w in walls.items()}
    return model, dict(keys=keys, project=index["project"], elements=elements, units=index["units"], values=values)


def _roundtrip(name, raw, xml, schema, n, roots):
    model, before = _snapshot(raw, schema, n, roots)
    copy = model.to_string().encode("utf-8")
    _, after = _snapshot(copy, schema, n, roots)
    check(before == after, "IFC_ROUNDTRIP_MISMATCH")
    absent = MISSING if schema == "IFC4" else SINGLE
    values = before["values"]
    expected = {g: None if g == absent else "" if g == EMPTY else "DEMO" for g in values}
    check(values == expected and len(values) == n, "IFC_PROPERTY_MISMATCH")
    findings = [(absent, "fail", "Pset_WallCommon.FireRating is absent")]
    if schema == "IFC4":
        findings.append((EMPTY, "fail", "Pset_WallCommon.FireRating is empty"))
    adapted = xml.replace(b'ifcVersion="IFC4"', f'ifcVersion="{schema}"'.encode())
    for data in (raw, copy):
        result = _ids(data, adapted, ("fail", n, len(findings), 0), findings)
    summary = dict(schema=model.schema_identifier, source=name, elements=len(before["elements"]),
                   roots=len(before["keys"]), length_unit=before["units"]["LENGTHUNIT"],
                   roundtrip=before == after, validation_errors=0,
                   missing_fire_rating=sum(v is None for v in values.values()),
                   empty_fire_rating=sum(v == "" for v in values.values()))
    return summary, result


def _rejected(model, xml, reason):
    ctx = _Memory(model, xml)
    try:
        if xml is None:
            openbim.run("ifc_index", {"model_id": "model"}, ctx)
        else:
            openbim.run("ifc_validate_ids", dict(model_id="model", ids_id="ids"), ctx)
    except ValueError as exc:
        check(reason in str(exc) and not hasattr(ctx, "rows"), "IFC_UNEXPECTED_REJECTION")
        return ("unsupported" if xml is None else "rejected", None, None, None, None)
    raise ValueError("IFC_EXPECTED_REJECTION")


def run():
    from ifctester import ids
    from ifcopenshell.util.element import get_pset

    check({p: version(p) for p in ENGINES} == ENGINES, "IFC_ENGINE_VERSION")
    check(sha256(Path(ids.__file__).with_name("ids.xsd").read_bytes()).hexdigest() == XSD, "IDS_XSD_HASH")
    files = _inputs()
    walls, xml = files["walls.ifc"], files["walls.ids"]
    schemas, results = [], {}
    for name, schema, n, roots in SCHEMAS:
        summary, observed = _roundtrip(name, files[name], xml, schema, n, roots)
        schemas.append(summary)
        if name == "walls.ifc":
            results["w01"] = observed

    model = openbim._model(walls)
    all_walls = {w.GlobalId for w in model.by_type("IfcWall")}
    # Only change the two synthetic observations. Both are occurrence properties.
    rel = model.by_id(42)
    rel.RelatedObjects = (*rel.RelatedObjects, model.by_guid(MISSING))
    model.by_id(43).NominalValue = model.createIfcLabel("DEMO")
    repaired = model.to_string().encode()
    reread = openbim._model(repaired)
    _validate(reread)
    check({w.GlobalId: get_pset(w, "Pset_WallCommon", "FireRating") for w in reread.by_type("IfcWall")}
          == dict.fromkeys(all_walls, "DEMO"), "IFC_REPAIR_MISMATCH")
    results["w01_pass"] = _ids(repaired, xml, ("pass", 12, 0, 0), [])
    results["wrong_version"] = _ids(files["infra.ifc"], xml, ("incomplete", 0, 0, 1),
                                    [("Wall fire rating", "unknown", "Excluded schema IFC4X3_ADD2")])
    doors = xml.replace(b"IFCWALL", b"IFCDOOR")
    for key, rules, verdict, outcome in (
        ("empty_required", doors, "fail", "fail"),
        ("empty_optional", doors.replace(b'minOccurs="1"', b'minOccurs="0"'), "pass", "info"),
    ):
        results[key] = _ids(walls, rules, (verdict, 0, 0, 0),
                            [("Wall fire rating", outcome, "Empty applicability set")])
    banned = xml.replace(b'cardinality="required"', b'cardinality="prohibited"')
    reason = "Pset_WallCommon.FireRating — The property should not have met the requirement"
    results["prohibited_property"] = _ids(walls, banned, ("fail", 12, 10, 0),
                                          [(g, "fail", reason) for g in all_walls - {EMPTY, MISSING}])
    scope = xml.replace(b'minOccurs="1" maxOccurs="unbounded"', b'minOccurs="0" maxOccurs="0"')
    results["prohibited_scope"] = _ids(walls, scope, ("fail", 0, 0, 0),
                                       [(g, "fail", "Prohibited applicability") for g in all_walls])
    ctx = _Memory(walls.replace(EMPTY.encode(), MISSING.encode()))
    openbim.run("ifc_index", {"model_id": "model"}, ctx)
    check(sorted((r["subject"], r["outcome"], r["rule"]) for r in ctx.rows)
          == [("#30", "fail", "identity"), ("#31", "fail", "identity")], "IFC_DUPLICATE_GUID")
    results["duplicate_guid"] = ("fail", None, None, None, len(ctx.rows))
    results["invalid_xsd"] = _rejected(walls, xml.replace(b' ifcVersion="IFC4"', b""), "XMLSchemaValidationError")
    dtd = b'<!DOCTYPE ids [<!ENTITY demo SYSTEM "https://example.invalid/demo">]>'
    external = xml.replace(b"<ids ", dtd + b"<ids ").replace(b"W01 -", b"&demo; -")
    results["dtd"] = _rejected(walls, external, "without DTD")
    unsupported = files["infra.ifc"].replace(b"IFC4X3_ADD2", b"IFC4X3")
    results["unsupported_schema"] = _rejected(unsupported, None, "Unsupported IFC-SPF")
    observed = [_case(key, *row, expected["reason"]) for (key, row), expected
                in zip(results.items(), EXPECTED, strict=True)]
    receipt = _receipt(schemas, observed)
    check(_encoded(receipt) == _expected_bytes(), "IFC_UNEXPECTED_RESULTS")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Write the checked public receipt")
    args = parser.parse_args()
    raw = _encoded(run())
    if args.build:
        RESULT.write_bytes(raw)
    check(raw == RESULT.read_bytes(), "IFC_RECEIPT_MISMATCH")
    sys.stdout.buffer.write(raw)


if __name__ == "__main__":
    main()
