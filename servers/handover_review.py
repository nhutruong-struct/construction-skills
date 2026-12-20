"""A bounded, single-facility review of normalized handover data. No external I/O."""
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import date
import re

from servers import review_assets
from servers.storage import check

NAME = "bim_handover"
PROFILE = "CS-FM-1"
COLUMNS = {
    "Facility": ("name", "description"),
    "Level": ("name", "facility_name"),
    "Space": ("name", "level_name"),
    "Type": ("name", "category", "manufacturer", "model_number"),
    "Component": ("name", "type_name", "space_name", "asset_id", "fm_id", "ifc_guid", "serial",
                  "installed_on", "warranty_until", "capacity", "unit", "verified"),
    "System": ("name", "component_names"),
    "Document": ("name", "component_name", "kind", "reference", "revision"),
}
BIND = ("project_id", "source_id", "revision", "source_sha256")
EXPECTED = ("asset_id", "fm_id", "ifc_guid", "type_name", "space_name", "system_name", "capacity", "unit")
UNITS = ("kW", "L/s", "m3/h")
CODE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}")
DIGEST = re.compile(r"[0-9a-f]{64}")
MEASURE = re.compile(r"(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{0,5}[1-9])?")
GUID = re.compile(r"[0-3][A-Za-z0-9_$]{21}")
FM_FIELDS = ("asset_id", "fm_id", "ifc_guid", "name", "type_name", "category", "manufacturer",
             "model_number", "serial", "facility_name", "level_name", "space_name", "system_name",
             "capacity", "unit", "installed_on", "warranty_until", "manual", "manual_revision",
             "warranty", "warranty_revision", "verified", *BIND, "observed_on", "effective_on")


def _object(data, fields):
    check(type(data) is dict and data.keys() == set(fields), "HANDOVER_INVALID_FIELDS")


def _code(value):
    return type(value) is str and CODE.fullmatch(value) is not None and ".." not in value


def _identity(field, value):
    return value if field == "ifc_guid" else value.casefold()


def _date(value):
    if type(value) is not str or len(value) != 10:
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _valid(field, value):
    if field == "verified":
        return value is True
    if field == "component_names":
        return type(value) is list and 1 <= len(value) <= 500 and all(_code(v) for v in value)
    if type(value) is not str:
        return False
    if field in ("manufacturer", "description"):
        return (0 < len(value) <= 160 and value.isprintable() and value == value.strip()
                and value[0].isalnum())
    if field in ("installed_on", "warranty_until"):
        return _date(value)
    if field == "ifc_guid":
        return GUID.fullmatch(value) is not None and value != "0" * 22
    if field == "capacity":
        return MEASURE.fullmatch(value) is not None and value != "0"
    if field == "unit":
        return value in UNITS
    if field == "kind":
        return value in ("manual", "warranty")
    return _code(value)


def _source(doc, project):
    check(doc["project_id"] == project and type(project) is str
          and re.fullmatch("[a-z0-9][a-z0-9_-]{0,47}", project), "HANDOVER_SCOPE_MISMATCH")
    check(_code(doc["source_id"]) and _code(doc["revision"])
          and type(doc["source_sha256"]) is str and DIGEST.fullmatch(doc["source_sha256"])
          and doc["source_sha256"] != "0" * 64, "HANDOVER_BAD_SOURCE")


def _prepare(model, req, project):
    _object(model, (*BIND, "observed_on", "tables"))
    _object(req, (*BIND, "effective_on", "facility_name", "categories", "units", "expected"))
    for doc in (model, req):
        _source(doc, project)
    check(_date(model["observed_on"]) and _date(req["effective_on"]), "HANDOVER_BAD_DATE")
    _object(model["tables"], COLUMNS)
    for table, fields in COLUMNS.items():
        rows = model["tables"][table]
        check(type(rows) is list and len(rows) <= (500 if table == "Component" else 1000),
              "HANDOVER_TABLE_LIMIT")
        for row in rows:
            _object(row, fields)
    check(_code(req["facility_name"]), "HANDOVER_BAD_FACILITY")
    for k, field in (("categories", "category"), ("units", "unit")):
        values = req[k]
        check(type(values) is list and 0 < len(values) <= 100 and all(_valid(field, v) for v in values)
              and len({v.casefold() for v in values}) == len(values), "HANDOVER_BAD_ENUMERATION")
    expected = req["expected"]
    check(type(expected) is list and 0 < len(expected) <= 500, "HANDOVER_EMPTY_OR_LARGE_SCOPE")
    for row in expected:
        _object(row, EXPECTED)
        check(all(_valid(k, row[k]) for k in EXPECTED) and row["unit"] in req["units"],
              "HANDOVER_INVALID_EXPECTATION")
    for key in ("asset_id", "fm_id", "ifc_guid"):
        check(len({_identity(key, r[key]) for r in expected}) == len(expected), "HANDOVER_AMBIGUOUS_SCOPE")


def _fm_rows(model, req, systems, documents):
    tables = model["tables"]
    types = {r["name"]: r for r in tables["Type"]}
    rooms = {r["name"]: r for r in tables["Space"]}
    result = []
    for component in sorted(tables["Component"], key=lambda c: c["asset_id"]):
        name = component["name"]
        kind = types[component["type_name"]]
        row = {**component, **{k: kind[k] for k in ("manufacturer", "model_number", "category")},
               **{k: model[k] for k in BIND}, "observed_on": model["observed_on"],
               "effective_on": req["effective_on"], "facility_name": req["facility_name"],
               "level_name": rooms[component["space_name"]]["level_name"], "system_name": systems[name][0]}
        for key in ("manual", "warranty"):
            doc = documents[name, key][0]
            row[key], row[key + "_revision"] = doc["reference"], doc["revision"]
        result.append({k: row[k] for k in FM_FIELDS})
    return result


def evaluate(model, requirements, profile, *, project):
    check(profile in ("cobie", "fm"), "HANDOVER_UNSUPPORTED_PROFILE")
    req = requirements
    _prepare(model, req, project)
    tables = model["tables"]
    issues, warnings = [], []

    def issue(table, line, field, code, message):
        check(len(issues) < 10000, "HANDOVER_TOO_MANY_FAILURES")
        issues.append(dict(table=table, line=line, field=field, code=code, message=message))

    for key in BIND:
        if model[key] != req[key]:
            issue("Source", 0, key, "SOURCE_MISMATCH", "Nguồn, lần sửa hoặc dấu băm IFC khác yêu cầu.")
    if model["observed_on"] > req["effective_on"]:
        issue("Source", 0, "observed_on", "FUTURE_SOURCE", "Ngày trích sau ngày chốt bàn giao.")
    if len(tables["Facility"]) != 1 or tables["Facility"][0]["name"] != req["facility_name"]:
        issue("Facility", 0, "name", "FACILITY_SCOPE", "Cần đúng một cơ sở khớp yêu cầu.")

    names = {}
    for table, fields in COLUMNS.items():
        names[table] = set()
        unique = ("name", "asset_id", "fm_id", "ifc_guid", "serial") if table == "Component" else ("name",)
        keys = {k: Counter(_identity(k, row[k]) for row in tables[table] if _valid(k, row[k])) for k in unique}
        if not tables[table]:
            issue(table, 0, "name", "EMPTY_TABLE", "Thiếu dữ liệu trong bảng bắt buộc.")
        for line, row in enumerate(tables[table], 2):
            for field in fields:
                value = row[field]
                if not _valid(field, value):
                    issue(table, line, field, "UNVERIFIED" if field == "verified" else "INVALID_VALUE",
                          "Chưa xác minh thiết bị." if field == "verified" else "Thiếu hoặc sai giá trị " + field + ".")
                elif field in keys and keys[field][_identity(field, value)] > 1:
                    issue(table, line, field, "DUPLICATE_KEY", "Trùng khóa " + field + ".")
                elif field == "name":
                    names[table].add(value)

    def reference(table, line, field, value, to):
        if _code(value) and value not in names[to]:
            issue(table, line, field, "BROKEN_REFERENCE", "Không tìm được đúng một dòng trong bảng " + to + ".")
            return False
        return _code(value)

    for table, key, target in (("Level", "facility_name", "Facility"), ("Space", "level_name", "Level"),
                               ("Document", "component_name", "Component")):
        for line, row in enumerate(tables[table], 2):
            reference(table, line, key, row[key], target)
    for line, row in enumerate(tables["Type"], 2):
        if row["category"] not in req["categories"]:
            issue("Type", line, "category", "CATEGORY", "Phân loại nằm ngoài danh mục bàn giao.")
    systems, documents = defaultdict(list), defaultdict(list)
    for line, row in enumerate(tables["System"], 2):
        values = row["component_names"]
        if not _valid("component_names", values):
            continue
        if len(set(values)) != len(values):
            issue("System", line, "component_names", "DUPLICATE_LINK", "Lặp thiết bị trong cùng hệ thống.")
        for value in dict.fromkeys(values):
            if reference("System", line, "component_names", value, "Component"):
                systems[value].append(row["name"])
    for row in tables["Document"]:
        if _code(row["component_name"]) and _valid("kind", row["kind"]):
            documents[row["component_name"], row["kind"]].append(row)
    required = {r["asset_id"]: r for r in req["expected"]}
    present = set()
    for line, row in enumerate(tables["Component"], 2):
        def fail(field, code, message):
            issue("Component", line, field, code, message)

        reference("Component", line, "type_name", row["type_name"], "Type")
        reference("Component", line, "space_name", row["space_name"], "Space")
        if row["unit"] not in req["units"]:
            fail("unit", "UNIT", "Đơn vị chưa được chấp nhận trong hồ sơ.")
        installed, until = row["installed_on"], row["warranty_until"]
        if _date(installed) and installed > model["observed_on"]:
            fail("installed_on", "NOT_INSTALLED", "Ngày lắp sau ngày trích.")
        if _date(until) and _date(installed):
            if until < installed:
                fail("warranty_until", "WARRANTY_DATES", "Hạn bảo hành trước ngày lắp.")
            elif until < req["effective_on"]:
                warnings.append(dict(table="Component", line=line, field="warranty_until",
                                     code="EXPIRED", message="Đã hết bảo hành tại ngày chốt."))
        name = row["name"]
        if not _code(name):
            continue
        group = systems[name]
        if len(group) != 1:
            fail("name", "SYSTEM_LINK", "Cần đúng một hệ thống cho thiết bị.")
        for kind in ("manual", "warranty"):
            if len(documents[name, kind]) != 1:
                fail("name", "DOCUMENT_LINK", "Cần đúng một tài liệu loại " + kind + ".")
        if not _code(row["asset_id"]):
            continue
        key = row["asset_id"]
        if key not in required:
            fail("asset_id", "UNEXPECTED_ASSET", "Tài sản nằm ngoài danh sách cần bàn giao.")
            continue
        present.add(key)
        for field in EXPECTED:
            if field == "system_name":
                if len(group) != 1:
                    continue
                actual = group[0]
            else:
                actual = row[field]
            if _valid(field, actual) and actual != required[key][field]:
                fail(field, "ASSET_MISMATCH", "Khác danh sách yêu cầu ở trường " + field + ".")
    for line, row in enumerate(req["expected"], 2):
        if row["asset_id"] not in present:
            issue("Expected", line, "asset_id", "MISSING_ASSET", "Thiếu tài sản " + row["asset_id"] + ".")

    fingerprints = dict(model=review_assets.fingerprint(model), requirements=review_assets.fingerprint(req))
    package = None
    if not issues:
        package = dict(schema=PROFILE, profile=profile, review_only=True,
                       **{key: model[key] for key in BIND}, observed_on=model["observed_on"],
                       effective_on=req["effective_on"], count=len(required), fingerprints=fingerprints.copy(),
                       warnings=deepcopy(warnings))
        if profile == "fm":
            package["assets"] = _fm_rows(model, req, systems, documents)
        else:
            package["tables"] = deepcopy(tables)
        package["review_sha256"] = review_assets.fingerprint(package)
    return dict(profile=profile, complete=not issues, expected=len(required), actual=len(tables["Component"]),
                fingerprints=fingerprints, invalid=len(issues), issues=issues, warnings=warnings, package=package)


def _evidence(review):
    yield dict(subject=review["profile"], rule="HANDOVER", outcome="pass" if review["complete"] else "fail",
               detail=f"{review['actual']}/{review['expected']} tài sản, {review['invalid']} lỗi. "
                      "Chỉ rà hồ sơ cục bộ, chưa nhập hệ vận hành.")
    for key, outcome in (("issues", "fail"), ("warnings", "warning")):
        for issue in review[key]:
            line = f"/{issue['line']}" if issue["line"] else ""
            yield dict(subject=issue["table"] + line + "/" + issue["field"], rule=issue["code"],
                       detail=issue["message"], outcome=outcome)
    for name, digest in review["fingerprints"].items():
        yield dict(subject=name, rule="HANDOVER_SHA256", detail=digest, outcome="info")


def run(ctx, args):
    check(args["model_id"] != args["requirements_id"], "DISTINCT_SOURCE_IDS_REQUIRED")
    review = evaluate(review_assets.read(ctx, args["model_id"]), review_assets.read(ctx, args["requirements_id"]),
                      args["profile"], project=ctx.project)
    package = ctx.put("json", review["package"]) if review["complete"] else None
    return dict(package_id=package, invalid=review["invalid"], report_id=ctx.report(_evidence(review)))
