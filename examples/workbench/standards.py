"""Fictitious metadata and locators, without copyrighted standards or project material."""


def cases():
    meta = dict(code="DEMO-17", kind="specification", title="Bảng kích thước minh họa",
                issuer="Nhóm thử", jurisdiction="VN", discipline="structure",
                amendment=None, effective="2026-04-01", issued="2026-03-01", expires=None,
                checked_on="2026-07-24", source="register:demo-17-R02", superseded_by=None,
                transition="none", access="licensed", edition="R02", id="demo-17-v2")
    old = dict(meta, id="demo-17-v1", edition="R01", source="register:demo-17-R01",
               access="metadata", issued="2025-02-01", effective="2025-03-01",
               expires="2026-04-01", superseded_by="demo-17-v2")
    common = dict(catalog_id="demo-register", discipline="structure", jurisdiction="VN", as_of="2026-07-24")
    reqs = [dict(id=key, reviewer="Chủ trì kết cấu", unit="mm", conflict=False) for key in ("R01", "R02")]
    rules = dict(common, edition="R02", code="DEMO-17", amendment=None, revision="B", scope="B",
                 allowed_index_id="demo-index", requirements=reqs)
    locators = [dict(requirement_id="R01", locator="Bảng giả định 1", page="3", scope="B",
                     unit="mm", exception_check="confirmed")]
    index = dict(candidate_id=meta["id"], source=meta["source"], edition="R02", amendment=None,
                 read_authorized=True, locators=locators)
    register = {"demo-register": [old, meta]}
    return {
        "standard_lookup": dict(args=dict(common, query="DEMO-17", edition=None),
                                assets=register, expect=dict(candidates=2, unresolved=1)),
        "standard_clause_trace": dict(args=dict(candidate_id=meta["id"], scope="B", as_of=common["as_of"],
                                                project_rules_id="demo-rules", licensed_asset_id="demo-index"),
                                      assets={**register, "demo-rules": rules, "demo-index": index},
                                      expect=dict(requirements=2, traced=1, unresolved=1)),
    }
