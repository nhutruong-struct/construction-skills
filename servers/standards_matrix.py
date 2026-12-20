"""Trace multiple authorized sources per project requirement."""

from collections import Counter, defaultdict
from json import JSONDecodeError
from urllib.parse import urlsplit

from servers import standards_review
from servers.onboarding_schema import obj, pick
from servers.package_common import DAY, FLAG, KEY, TEXT, array, document, nullable, validate
from servers.storage import check


PROFILE = "standards-matrix-v1"
_SCOPE = dict(scope=KEY, jurisdiction=TEXT, discipline=TEXT)
_VERSION = dict(candidate_id=KEY, code=TEXT, edition=TEXT, amendment=nullable(TEXT))
_BASIS = obj(**_VERSION, index_id=nullable(KEY))
_REQUIREMENT = obj(id=KEY, revision=KEY, scope=KEY, reviewer=TEXT, unit=TEXT,
                   relationship=pick("all_required", "conflict"), bases=array(_BASIS, 4, 1),
                   confirmation_id=nullable(KEY))
MATRIX = document(PROFILE, **_SCOPE, revision=KEY, as_of=DAY, catalog_id=KEY,
                  anchor_candidate_id=KEY, previous_matrix_id=nullable(KEY), requirements=array(_REQUIREMENT, 128, 1))
_LOCATOR = obj(requirement_id=KEY, requirement_revision=KEY, scope=KEY, unit=TEXT, reviewer=TEXT, confirmed_on=DAY,
               locator=TEXT, page=TEXT, exception_required=FLAG)
INDEX = document("standards-matrix-index-v1", **_SCOPE, **_VERSION, source=TEXT, revision=KEY, as_of=DAY,
                 read_authorized=FLAG, authorized_by=TEXT, locators=array(_LOCATOR, 512))
CONFIRMATION = document("standards-matrix-confirmation-v1", **_SCOPE, catalog_id=KEY, requirement_id=KEY,
                        requirement_revision=KEY, requirement_scope=KEY, unit=TEXT, revision=KEY,
                        confirmed_by=TEXT, confirmed_on=DAY, record=KEY, locator=TEXT,
                        bases=array(_BASIS, 4, 1), selected_candidate_id=nullable(KEY),
                        exception_candidates=array(KEY, 4, distinct=True))


def _optional(ctx, key, schema):
    if key is None:
        return None, "missing"
    try:
        return validate(ctx.json(key), schema, key), "read"
    except (JSONDecodeError, UnicodeDecodeError):
        return None, "invalid"
    except ValueError as error:
        if str(error) in {"ASSET_NOT_FOUND", "SAMPLE_ASSET_NOT_FOUND"}:
            return None, "missing"
        if str(error) == "EXPECTED_JSON" or str(error).startswith("INVALID_PACKAGE_DATA:"):
            return None, "invalid"
        raise


def _comparable(bases):
    return sorted(bases, key=lambda item: item["candidate_id"])


def _confirmed(ctx, req, matrix, catalogue, load_catalogue):
    key = req["confirmation_id"]
    confirmation, status = _optional(ctx, key, CONFIRMATION)
    if confirmation is None:
        return dict(id=key, status=status)
    ids = {b["candidate_id"] for b in req["bases"]}
    selected = confirmation["selected_candidate_id"]
    valid = (all(confirmation[k] == matrix[k] for k in _SCOPE)
             and confirmation["requirement_id"] == req["id"]
             and confirmation["requirement_revision"] == req["revision"]
             and confirmation["requirement_scope"] == req["scope"] and confirmation["unit"] == req["unit"]
             and confirmation["confirmed_by"] == req["reviewer"] and confirmation["confirmed_on"] <= matrix["as_of"]
             and _comparable(confirmation["bases"]) == _comparable(req["bases"])
             and (selected in ids if req["relationship"] == "conflict" else selected is None)
             and set(confirmation["exception_candidates"]) <= ids)
    if valid and confirmation["catalog_id"] != matrix["catalog_id"]:
        try:
            recorded = load_catalogue(confirmation["catalog_id"])
        except ValueError as error:
            if str(error) not in {"ASSET_NOT_FOUND", "SAMPLE_ASSET_NOT_FOUND"}:
                raise
            return dict(id=key, status="missing_catalog")
        valid = all(candidate in recorded and recorded[candidate] == catalogue.get(candidate) for candidate in ids)
    if not valid:
        return dict(id=key, status="mismatch")
    return dict(id=key, status="confirmed", revision=confirmation["revision"], record=confirmation["record"],
                locator=confirmation["locator"], confirmed_by=confirmation["confirmed_by"],
                confirmed_on=confirmation["confirmed_on"], selected_candidate_id=selected,
                exception_candidates=confirmation["exception_candidates"])


def _inspect_basis(basis, item, req, matrix, index, confirmation):
    info = dict(basis, catalog_id=matrix["catalog_id"], access=None, source=None,
                locator=None, page=None, record_source=None, index_revision=None, authorized_by=None,
                reviewer=None, confirmed_on=None, exception_required=None)
    if item is None:
        return dict(info, state="candidate_missing")
    info.update({k: item[k] for k in ("access", "checked_on", "issued", "effective", "expires", "transition",
                                      "superseded_by", "issuer", "kind")})
    info.update(catalog_edition=item["edition"], catalog_amendment=item["amendment"],
                catalog_code=item["code"], jurisdiction=item["jurisdiction"], discipline=item["discipline"])
    reference = item["source"]
    url = urlsplit(reference)
    if not reference.startswith("register:") and (url.query or url.fragment):
        return dict(info, state="private_reference")
    info["source"] = reference
    if any(item[k] != basis[k] for k in ("code", "edition", "amendment")):
        return dict(info, state="edition_mismatch")
    if any(item[k] != matrix[k] for k in ("jurisdiction", "discipline")):
        return dict(info, state="outside_scope")
    reasons = standards_review._holds(item, matrix["as_of"])
    if reasons:
        return dict(info, state="metadata_hold", reasons=reasons)
    packet, status = index(basis["index_id"])
    if packet is None:
        return dict(info, state="invalid_index" if status == "invalid" else "missing_index")
    if not packet["read_authorized"]:
        return dict(info, state="unauthorized_index")
    if (any(packet[k] != matrix[k] for k in (*_SCOPE, "as_of"))
            or any(packet[k] != basis[k] for k in _VERSION) or packet["source"] != reference):
        return dict(info, state="index_mismatch")
    matches = [(i, r) for i, r in enumerate(packet["locators"], 2)
               if r["requirement_id"] == req["id"] and r["requirement_revision"] == req["revision"]]
    if len(matches) != 1:
        return dict(info, state="ambiguous_locator" if matches else "missing_locator")
    number, loc = matches[0]
    if (any(loc[k] != req[k] for k in ("scope", "unit", "reviewer"))
            or not item["issued"] <= loc["confirmed_on"] <= matrix["as_of"]):
        return dict(info, state="locator_mismatch")
    info.update({k: loc[k] for k in ("locator", "page", "reviewer", "confirmed_on", "exception_required")})
    info.update(index_revision=packet["revision"], authorized_by=packet["authorized_by"],
                record_source=f'{basis["index_id"]}@{packet["revision"]}#{number}')
    approved_exception = basis["candidate_id"] in confirmation.get("exception_candidates", ())
    if loc["exception_required"] and not approved_exception:
        return dict(info, state="exception_pending")
    decision_applies = basis["candidate_id"] == confirmation.get("selected_candidate_id") or approved_exception
    if decision_applies and confirmation["confirmed_on"] < loc["confirmed_on"]:
        return dict(info, state="stale_confirmation")
    return dict(info, state="traced")


_DETAILS = {
    "candidate_missing": "Thiếu bản ghi trong danh mục",
    "private_reference": "Dùng mã danh mục hoặc liên kết công khai không kèm tham số truy cập",
    "edition_mismatch": "Sai số hiệu, phiên bản hoặc sửa đổi",
    "outside_scope": "Sai địa bàn hoặc bộ môn",
    "metadata_hold": "Danh mục còn điều kiện cần xác minh",
    "missing_index": "Thiếu chỉ mục được cấp",
    "invalid_index": "Chỉ mục sai cấu trúc metadata",
    "unauthorized_index": "Chưa có quyền đọc chỉ mục",
    "index_mismatch": "Chỉ mục khác ngày chốt, phạm vi hoặc phiên bản",
    "missing_locator": "Thiếu điều khoản cho mã và lần sửa yêu cầu",
    "ambiguous_locator": "Trùng vị trí đối với một yêu cầu",
    "locator_mismatch": "Vị trí khác khu, đơn vị, người xác nhận hoặc ngày chốt",
    "exception_pending": "Ngoại lệ chưa có xác nhận cho đúng căn cứ",
    "stale_confirmation": "Xác nhận trước ngày ghi nhận vị trí của căn cứ",
}


def _assess(req, bases, confirmation):
    if req["relationship"] == "conflict":
        selected = confirmation.get("selected_candidate_id")
        if selected is None:
            return "conflict", "Giữ các căn cứ xung đột, chuyển người xác nhận đối chiếu."
        relevant = [basis for basis in bases if basis["candidate_id"] == selected]
    else:
        relevant = bases
    pending = [basis for basis in relevant if basis["state"] != "traced"]
    if pending:
        basis = pending[0]
        reason = ", ".join(basis.get("reasons", ())) or _DETAILS[basis["state"]]
        return "pending", f'{basis["candidate_id"]} · {reason}'
    return "traced", "Đã truy vị trí từ hồ sơ được cấp. Chuyển người kiểm xác nhận áp dụng."


def _rows(ctx, matrix, load_catalogue):
    catalogue = load_catalogue(matrix["catalog_id"])
    check(matrix["anchor_candidate_id"] in catalogue, "STD_MATRIX_UNKNOWN_ANCHOR")
    groups = defaultdict(list)
    for req in matrix["requirements"]:
        groups[req["id"]].append(req)
    indexes = {}

    def index(key):
        if key not in indexes:
            indexes[key] = _optional(ctx, key, INDEX)
        return indexes[key]

    rows = []
    for req_id, items in groups.items():
        req = items[0]
        duplicates = Counter(basis["candidate_id"] for basis in req["bases"])
        confirmation = _confirmed(ctx, req, matrix, catalogue, load_catalogue)
        bases = [_inspect_basis(basis, catalogue.get(basis["candidate_id"]), req, matrix, index, confirmation)
                 for basis in req["bases"]]
        if len(items) != 1 or max(duplicates.values()) != 1:
            state, detail = "ambiguous", "Trùng mã yêu cầu hoặc cùng căn cứ được kê lặp."
        else:
            state, detail = _assess(req, bases, confirmation)
        rows.append(dict(subject=req_id, rule="trace_matrix", outcome="info" if state == "traced" else "unknown",
                         detail=detail[:512], state=state, scope=req["scope"], revision=req["revision"],
                         jurisdiction=matrix["jurisdiction"], discipline=matrix["discipline"],
                         as_of=matrix["as_of"], unit=req["unit"], reviewer=req["reviewer"],
                         relationship=req["relationship"], bases=bases, confirmation=confirmation))
    return rows


def _history(ctx, current_id, matrix, rows, load_catalogue):
    key = matrix["previous_matrix_id"]
    if key is None:
        return "none", []
    if key == current_id:
        return "invalid", []
    prior, status = _optional(ctx, key, MATRIX)
    if prior is None:
        return status, []
    if (any(prior[k] != matrix[k] for k in _SCOPE) or prior["revision"] == matrix["revision"]
            or prior["as_of"] > matrix["as_of"]):
        return "mismatch", []
    try:
        prior_rows = _rows(ctx, prior, load_catalogue)
    except ValueError as error:
        if str(error) in {"ASSET_NOT_FOUND", "SAMPLE_ASSET_NOT_FOUND"}:
            return "missing", []
        raise
    old = {row["subject"]: row for row in prior_rows}
    new = {row["subject"]: row for row in rows}

    def signature(row):
        if row is None:
            return None
        result = {k: v for k, v in row.items() if k not in {"as_of", "detail"}}
        # A new register ID alone does not change independent, identical entries.
        result["bases"] = [{k: v for k, v in item.items() if k != "catalog_id"}
                           for item in _comparable(row["bases"])]
        return result

    changes = []
    for key in sorted(old.keys() | new.keys()):
        before, after = old.get(key), new.get(key)
        if signature(before) == signature(after):
            continue
        change = "changed" if before and after else "added" if after else "removed"
        changes.append(dict(requirement_id=key, change=change, before=before, after=after))
    return "compared", changes


def review(args, ctx, rules):
    matrix = validate(rules, MATRIX, args["project_rules_id"])
    check(matrix["scope"] == args["scope"] and matrix["as_of"] == args["as_of"]
          and matrix["anchor_candidate_id"] == args["candidate_id"] and args["licensed_asset_id"] is None,
          "STD_MATRIX_REQUEST_MISMATCH")
    catalogues = {}

    def load_catalogue(key):
        if key not in catalogues:
            catalogues[key] = {item["id"]: item for item in standards_review._entries(ctx, key)}
        return catalogues[key]

    rows = _rows(ctx, matrix, load_catalogue)
    history, changes = _history(ctx, args["project_rules_id"], matrix, rows, load_catalogue)
    by_id = {change["requirement_id"]: change for change in changes}
    for row in rows:
        change = by_id.get(row["subject"])
        row["change"] = change["change"] if change else "unchanged" if history == "compared" else "uncompared"
    counts = Counter(r["state"] for r in rows)
    return dict(rows=rows, summary=dict(requirements=len(rows), traced=counts["traced"],
                                        unresolved=len(rows)-counts["traced"], conflicts=counts["conflict"],
                                        changed=len(changes)),
                data=dict(profile=PROFILE, as_of=matrix["as_of"], project_revision=matrix["revision"],
                          previous_matrix_id=matrix["previous_matrix_id"], history_state=history,
                          changes=changes))
