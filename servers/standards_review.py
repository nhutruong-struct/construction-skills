"""Trace project requirements to authorized local references. No legal determination."""
from collections import Counter
from datetime import date
import re
from urllib.parse import urlsplit

from servers.onboarding_schema import obj, string
from servers.routing import normalize
from servers.storage import check, valid_id

DAY = {"type": "string", "format": "date"}
ID = {"type": "string", "pattern": "^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}$"}
NULL = {"type": "null"}
KINDS = {"TCVN", "QCVN", "international", "contract", "specification", "internal"}
META = ("id", "code", "title", "kind", "issuer", "edition", "amendment", "discipline", "jurisdiction",
        "issued", "effective", "expires", "superseded_by", "transition", "source", "checked_on", "access")


def contracts():
    return {
        "standard_lookup": ("docs", "Find editions in an authorized local standards register as of a date.",
                            obj(catalog_id=ID, query=string(200), discipline=string(), jurisdiction=string(),
                                edition={"anyOf": [string(), NULL]}, as_of=DAY)),
        "standard_clause_trace": ("docs", "Trace requirements to allowed clause locators without copying source text.",
                                  obj(candidate_id=ID, scope=string(), project_rules_id=ID,
                                      licensed_asset_id={"anyOf": [ID, NULL]}, as_of=DAY))
    }


def _date(value):
    check(type(value) is str and date.fromisoformat(value).isoformat() == value, "STD_INVALID_DATE")
    return value


def _text(value):
    check(type(value) is str and value == value.strip() and value and len(value) <= 512
          and value.isprintable(), "STD_INVALID_TEXT")
    return value


def _entries(ctx, key):
    source = ctx.json(key)
    check(isinstance(source, list) and 0 < len(source) <= 5000, "STD_EXPECT_REGISTER")
    seen = set()
    for raw in source:
        check(isinstance(raw, dict) and set(raw) == set(META), "STD_INVALID_METADATA")
        item = dict(raw)
        for field in META:
            if field in ("expires", "effective", "superseded_by", "amendment") and item[field] is None:
                continue
            _text(item[field])
        key = item["id"]
        valid_id(key)
        check(key not in seen, "STD_DUPLICATE_CANDIDATE")
        seen.add(key)
        check(item["kind"] in KINDS and item["access"] in ("metadata", "licensed", "public")
              and item["transition"] in ("none", "review", "resolved"), "STD_INVALID_STATUS")
        ref = item["source"]
        if ref.startswith("register:"):
            check(re.fullmatch(ID["pattern"], ref.removeprefix("register:")),
                  "STD_EXPECT_REGISTER_ENTRY_ID")
        else:
            try:
                url = urlsplit(ref)
                port = url.port
            except ValueError as exc:
                raise ValueError("STD_EXPECT_PUBLIC_REFERENCE") from exc
            check(url.scheme == "https" and url.hostname and url.username is None
                  and url.password is None and port != 0 and not url.netloc.endswith(":")
                  and not re.search(r"[\s\\]", ref), "STD_EXPECT_PUBLIC_REFERENCE")
        _date(item["issued"])
        _date(item["checked_on"])
        if item["effective"]:
            _date(item["effective"])
        if item["expires"]:
            _date(item["expires"])
            check(not item["effective"] or item["effective"] < item["expires"], "STD_BAD_INTERVAL")
        yield item


def _holds(item, as_of):
    holds = []
    if as_of < item["issued"]:
        holds.append("chưa ban hành")
    if not item["effective"]:
        holds.append("chưa có ngày áp dụng")
    elif as_of < item["effective"]:
        holds.append("chưa đến ngày áp dụng")
    if item["expires"] and as_of >= item["expires"]:
        holds.append("đã hết khoảng áp dụng trong danh mục")
    if item["superseded_by"] and item["transition"] != "resolved":
        holds.append("cần đối chiếu văn bản thay thế")
    if item["transition"] == "review":
        holds.append("chưa rõ điều khoản chuyển tiếp")
    if item["access"] == "metadata":
        holds.append("chỉ có thông tin thư mục")
    if item["checked_on"] < as_of:
        holds.append("cần cập nhật nguồn đến ngày chốt")
    if item["checked_on"] > as_of:
        holds.append("ngày kiểm tra nguồn sau ngày chốt")
    return holds


def _lookup(args, ctx):
    query = normalize(args["query"])
    check(query and len(query.split()) <= 25, "STD_BAD_QUERY")
    as_of = _date(args["as_of"])
    rows = []
    candidates = []
    for item in _entries(ctx, args["catalog_id"]):
        if any(normalize(item[k]) != normalize(args[k]) for k in ("jurisdiction", "discipline")):
            continue
        if args["edition"] is not None and item["edition"] != args["edition"]:
            continue
        haystack = set(normalize(" ".join(item[x] for x in ("code", "title", "edition", "issuer"))).split())
        if not set(query.split()).issubset(haystack):
            continue
        holds = _holds(item, as_of)
        candidates.append(item)
        check(len(candidates) <= 100, "STD_REFINE_QUERY")
        rows.append(dict(item, subject=item["id"], rule="edition", outcome="unknown" if holds else "info",
                         detail=", ".join(holds) or "Đã tìm thấy bản ghi. Kiểm căn cứ áp dụng của dự án."))
    if not rows:
        rows.append(dict(subject=args["query"], rule="no_match", outcome="unknown",
                         detail="Không tìm thấy trong danh mục đã cấp. Kiểm bộ môn, địa bàn và năm."))
    return dict(rows=rows, summary=dict(candidates=len(candidates),
                                       unresolved=sum(r["outcome"] == "unknown" for r in rows)),
                data=dict(candidate_ids=[item["id"] for item in candidates], candidates=candidates,
                          as_of=as_of, catalog_id=args["catalog_id"]))


def _licensed(ctx, asset_id, candidate, rules):
    """Read only a curated locator index, never the text of the licensed document."""
    if candidate["access"] == "metadata" or asset_id is None:
        return {}
    check(asset_id == rules.get("allowed_index_id"), "STD_UNAUTHORIZED_INDEX")
    index = ctx.json(asset_id)
    check(isinstance(index, dict) and index.get("read_authorized") is True
          and index.get("candidate_id") == candidate["id"] and index.get("edition") == candidate["edition"]
          and index.get("amendment") == candidate["amendment"] and index.get("source") == candidate["source"],
          "STD_INDEX_MISMATCH")
    records = index["locators"]
    check(isinstance(records, list) and len(records) <= 5000, "STD_INVALID_LOCATORS")
    by_id = {}
    for record in records:
        key = _text(record["requirement_id"])
        check(key not in by_id, "STD_AMBIGUOUS_LOCATOR")
        by_id[key] = {k: _text(record[k]) for k in ("locator", "page", "scope", "unit", "exception_check")}
    return by_id


def _trace(args, ctx):
    from servers import standards_matrix

    rules = ctx.json(args["project_rules_id"])
    if isinstance(rules, dict) and rules.get("profile") == standards_matrix.PROFILE:
        return standards_matrix.review(args, ctx, rules)
    check(isinstance(rules, dict) and rules["scope"] == args["scope"]
          and _date(rules["as_of"]) == _date(args["as_of"]), "STD_PROJECT_SCOPE_MISMATCH")
    matches = [item for item in _entries(ctx, rules["catalog_id"]) if item["id"] == args["candidate_id"]]
    check(len(matches) == 1, "STD_UNKNOWN_CANDIDATE")
    item = matches[0]
    holds = _holds(item, args["as_of"])
    if any(rules.get(k) != item[k] for k in ("jurisdiction", "discipline", "edition", "code", "amendment")):
        holds.append("khác căn cứ dự án")
    index = {} if holds else _licensed(ctx, args["licensed_asset_id"], item, rules)
    requirements = rules["requirements"]
    check(isinstance(requirements, list) and 0 < len(requirements) <= 5000, "STD_INVALID_REQUIREMENTS")
    ids = Counter(_text(r["id"]) for r in requirements)
    rows = []
    for req in requirements:
        key = req["id"]
        row_holds = list(holds)
        if ids[key] != 1:
            row_holds.append("trùng mã yêu cầu")
        if req.get("conflict") is not False:
            row_holds.append("chưa giải quyết xung đột nguồn")
        ref = index.get(key)
        if not ref:
            row_holds.append("chưa có vị trí được phép đối chiếu")
        elif ref["scope"] != args["scope"] or ref["unit"] != req.get("unit"):
            row_holds.append("phạm vi hoặc đơn vị không khớp")
        elif ref["exception_check"] != "confirmed":
            row_holds.append("chưa xác nhận ngoại lệ")
        rows.append(dict(subject=key, rule="trace", outcome="unknown" if row_holds else "info",
                         detail=", ".join(row_holds) or "Đã truy vị trí. Chuyển người kiểm xác nhận áp dụng.",
                         revision=_text(rules["revision"]), code=item["code"], edition=item["edition"],
                         amendment=item["amendment"], source=item["source"], scope=args["scope"],
                         reviewer=_text(req["reviewer"]), unit=_text(req["unit"]),
                         locator=ref["locator"] if ref else None, page=ref["page"] if ref else None))
    count = sum(row["outcome"] == "info" for row in rows)
    return dict(rows=rows, summary=dict(requirements=len(rows), traced=count, unresolved=len(rows)-count),
                data=dict(candidate_id=item["id"], as_of=args["as_of"], project_revision=rules["revision"]))


def review(name, args, ctx):
    check(name in contracts(), "STD_UNKNOWN_COMMAND")
    return (_lookup if name == "standard_lookup" else _trace)(args, ctx)
