"""Fictional clause metadata for a multi-source trace with one disputed requirement."""

from copy import deepcopy


TOOL = "standard_clause_trace"
DAY = "2026-07-24"
SCOPE = dict(scope="B", jurisdiction="VN", discipline="structure")
REVIEWER = "Chủ trì kết cấu"
CATALOGUE = "demo-matrix-register"
MATRIX = "demo-standards-matrix"


def _metadata(key, code, revision, kind):
    return dict(id=key, code=code, title=f"Căn cứ minh họa {code}", kind=kind, issuer="Nhóm thử",
                edition=revision, amendment=None, discipline=SCOPE["discipline"], jurisdiction=SCOPE["jurisdiction"],
                issued="2026-03-01", effective="2026-04-01", expires=None, superseded_by=None,
                transition="none", source=f"register:{key}", checked_on=DAY, access="licensed")


def _basis(meta, index_id):
    return dict(candidate_id=meta["id"], code=meta["code"], edition=meta["edition"],
                amendment=meta["amendment"], index_id=index_id)


def _locator(key, sub_scope, number, *, exception=False):
    return dict(requirement_id=key, requirement_revision="Q01", scope=sub_scope, unit="mm",
                reviewer=REVIEWER, confirmed_on=DAY, locator=f"Bảng giả định {number}",
                page=str(number + 2), exception_required=exception)


def _index(meta, basis, *locators):
    fields = {k: v for k, v in basis.items() if k != "index_id"}
    return dict(profile="standards-matrix-index-v1", **SCOPE, **fields, source=meta["source"],
                revision="I01", as_of=DAY, read_authorized=True, authorized_by="Quản lý hồ sơ",
                locators=list(locators))


def _requirement(key, sub_scope, *bases, relationship="all_required"):
    return dict(id=key, revision="Q01", scope=sub_scope, reviewer=REVIEWER, unit="mm",
                relationship=relationship, bases=list(bases), confirmation_id=None)


def cases():
    a_meta = _metadata("demo-basis-a", "DEMO-17", "R02", "specification")
    b_meta = _metadata("demo-basis-b", "DEMO-PS", "R03", "contract")
    a = _basis(a_meta, "demo-a-index")
    b = _basis(b_meta, "demo-b-index")
    assets = {
        CATALOGUE: [a_meta, b_meta],
        a["index_id"]: _index(a_meta, a, _locator("Y01", "B-K1", 1), _locator("Y03", "B-K3", 3, exception=True)),
        b["index_id"]: _index(b_meta, b, _locator("Y02", "B-K2", 2), _locator("Y03", "B-K3", 4)),
        MATRIX: dict(profile="standards-matrix-v1", **SCOPE, revision="M01", as_of=DAY, catalog_id=CATALOGUE,
                     anchor_candidate_id=a_meta["id"], previous_matrix_id=None,
                     requirements=[_requirement("Y01", "B-K1", a), _requirement("Y02", "B-K2", b),
                                   _requirement("Y03", "B-K3", a, b, relationship="conflict")]),
    }
    return {TOOL: dict(args=dict(candidate_id=a_meta["id"], scope=SCOPE["scope"], project_rules_id=MATRIX,
                                 licensed_asset_id=None, as_of=DAY),
                       assets=assets, expect=dict(requirements=3, traced=2, unresolved=1, conflicts=1, changed=0))}


def revised_case(*, confirm_exception=True):
    case = cases()[TOOL]
    revised = deepcopy(case["assets"][MATRIX])
    revised.update(revision="M02", previous_matrix_id=MATRIX)
    key = f"{MATRIX}-m02"
    case["args"]["project_rules_id"] = key
    case["assets"][key] = revised
    _, _, req = revised["requirements"]
    confirmation_id = "demo-y03-confirmation"
    req["confirmation_id"] = confirmation_id
    selected = req["bases"][0]["candidate_id"]
    case["assets"][confirmation_id] = dict(
        profile="standards-matrix-confirmation-v1", **SCOPE, catalog_id=CATALOGUE,
        requirement_id=req["id"], requirement_revision=req["revision"], requirement_scope=req["scope"],
        unit=req["unit"], revision="C01", record="BB-Y03-01", locator="Dòng quyết định 3",
        confirmed_by=REVIEWER, confirmed_on=DAY, bases=deepcopy(req["bases"]), selected_candidate_id=selected,
        exception_candidates=[selected] if confirm_exception else [],
    )
    case["expect"] = dict(requirements=3, traced=3 if confirm_exception else 2,
                          unresolved=0 if confirm_exception else 1, conflicts=0, changed=1)
    return case
