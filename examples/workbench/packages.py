"""Independent, fictional JSON workbench cases for the three package reviews."""

from hashlib import sha256

from servers.storage import encode


WALLS = (
    "1RnlfrytyTedv8Kx5PLsRY", "1aHVxy8rKf3GbG93d0d0QZ", "1HjNx6mDlcaQd4Jc5GXyMr",
    "13EX8DjpDl6cPz4OO2JOCX", "163C3H0mTHV41HEpyGBD46", "11NjeTkYCXARzb4A2F2w7j",
    "1cLiVtHenD6kXKcbOk$FP8", "1O6IOYoiz6CEt5jCao2Q2t", "1BXcjS3vAxfoUQxWDkUyBI",
    "1JD9CiHReVK$np2mR8cytA", "2O2Fr$t4X7Zf8NOew3FLOH", "0rTMWQn4X4qwa9v0k5xakl",
)


def _source(assets, key, revision, locator):
    return dict(asset_id=key, revision=revision, locator=locator, digest=sha256(encode(assets[key])).hexdigest())


def _confirmation(revision, records):
    return dict(profile="bim-requirement-confirmations-v1", scope="PILOT-B", milestone="M2",
                revision=revision, records=records)


def _rules_case():
    assets = {
        "demo-rule-basis": {"sample": "Yêu cầu thuộc tính có nội dung · W01", "revision": "B01"},
        "demo-wall-current": {"sample": "Bản quan sát giả định 12 tường", "revision": "M02"},
        "demo-wall-previous": {"sample": "Bản quan sát giả định trước khi sửa", "revision": "M01"},
    }
    metadata = dict(guid=None, data_type="text", unit="none", binding="property-set")
    assets["demo-wall-rules"] = dict(
        profile="bim-rules-v1", revision="P01", scope="WALL-QA", exceptions=[],
        rules=[dict(id="W01", version="1", category="IfcWall", property="Pset_WallCommon.FireRating",
                    **metadata, test="nonblank", allowed=[], severity="error",
                    source=_source(assets, "demo-rule-basis", "B01", "§ W01"), owner="Nhóm dựng hình", due="2026-07-29")],
    )
    previous = dict(model_revision="M01", rule_pack_revision="P01", library_version="L01")
    assets["demo-wall-scope"] = dict(profile="bim-rule-scope-v1", scope="WALL-QA", model_id="MODEL-DEMO",
                                    model_revision="M02", schema="IFC4", as_of="2026-07-24", complete=True,
                                    previous=previous, changed_families=[],
                                    objects=[dict(id=guid, category="IfcWall", family=None) for guid in WALLS])

    def observations(ids, revision, library, key, missing, blank):
        checks = []
        for idx, guid in enumerate(ids, 1):
            checks.append(dict(rule_id="W01", rule_version="1", object_id=guid, property="Pset_WallCommon.FireRating",
                               state="missing" if idx in missing else "observed",
                               metadata=None if idx in missing else metadata.copy(),
                               value=None if idx in missing else "" if idx in blank else "60 min",
                               source=_source(assets, key, revision, f"GlobalId={guid}, W01"), report=None))
        return dict(profile="bim-rule-observations-v1", scope="WALL-QA", model_id="MODEL-DEMO", schema="IFC4",
                    model_revision=revision, rule_pack_revision="P01", library_version=library, checks=checks)

    assets["demo-wall-qa-m02"] = observations(WALLS, "M02", "L02", "demo-wall-current", {11}, {12})
    assets["demo-wall-qa-m01"] = observations((*WALLS, "0AAAAAAAAAAAAAAAAAAAAA"), "M01", "L01",
                                               "demo-wall-previous", {10, 11}, set())
    return dict(args=dict(rules_id="demo-wall-rules", scope_id="demo-wall-scope",
                          current_report_ids=["demo-wall-qa-m02"], previous_report_ids=["demo-wall-qa-m01"],
                          library_version="L02"), assets=assets,
                expect=dict(expected_objects=12, checked=12, passed=10, failed=2, unknown=0,
                            new_failures=1, persisting_failures=1, resolved_failures=1, left_scope_checks=1))


def _requirements_case():
    assets = {
        "demo-eir-basis": {"sample": "Tám yêu cầu thí điểm", "revision": "E02"},
        "demo-eir-delivery-r02": _confirmation("R02", []),
        "demo-eir-delivery-r01": _confirmation("R01", []),
    }
    requirements, links = [], []
    for index, title in enumerate(("Phủ bộ môn", "Mốc chung", "Không gian", "Mã tài sản", "Phép đo",
                                   "Danh sách thử va chạm", "Ánh xạ vận hành", "Kiểm trường IFC"), 1):
        key = f"EIR-{index:02}"
        requirements.append(dict(id=key, priority="mandatory", basis="client_requirement", objective=title,
                                 user="Đại diện bên thuê", deliverable=f"Biên bản kiểm {title.lower()}", format="JSON",
                                 target_revision="R02", objects="Các đối tượng thuộc phạm vi khối B, tầng 5",
                                 criterion=f"Có dòng đối chiếu riêng cho {key}", check_method="So với danh mục EIR",
                                 reviewer="Tư vấn kiểm độc lập", owner="Nhóm giao nộp", due="2026-07-30",
                                 source=_source(assets, "demo-eir-basis", "E02", f"§ {key}")))
        if index <= 5 or index == 8:
            revision = "R01" if index == 8 else "R02"
            asset_id = f"demo-eir-delivery-{revision.lower()}"
            confirmer = "Tư vấn kiểm độc lập"
            assets[asset_id]["records"].append(dict(locator=f"Dòng {index}", requirement_id=key, format="JSON",
                                                    confirmer=confirmer, outcome="pass", basis=None, report=None))
            links.append(dict(id=f"EVD-{index:02}", requirement_id=key, scope="PILOT-B", milestone="M2", format="JSON",
                              confirmer=confirmer,
                              source=dict(asset_id=asset_id, revision=revision, locator=f"Dòng {index}"),
                              report=None, outcome="pass"))
    for link in links:
        link["source"] = _source(assets, link["source"]["asset_id"], link["source"]["revision"], link["source"]["locator"])
    assets["demo-eir"] = dict(profile="bim-requirements-v1", revision="E02", scope="PILOT-B", milestone="M2",
                              requirements=requirements)
    assets["demo-eir-scope"] = dict(
        profile="bim-requirements-scope-v1", scope="PILOT-B", milestone="M2", requirements_revision="E02",
        client_decision_owner="Đại diện bên thuê", pilot=dict(
            area="Khối B · Tầng 5", readiness_condition="Kiểm đủ các dòng bắt buộc trước khi đề xuất chuyển mốc",
            recipients=["Bên thuê", "Nhóm vận hành"], alternatives=[
                dict(id="A", resources="Một nhóm rà hồ sơ", gaps="Thiếu ánh xạ vận hành", owner="Trưởng nhóm BIM",
                     milestone="M2", cost_basis=None),
                dict(id="B", resources="Tư vấn và một đầu mối vận hành", gaps="Chờ xác nhận lịch thử",
                     owner="Đại diện bên thuê", milestone="M2", cost_basis=None),
            ],
        ),
    )
    assets["demo-eir-evidence"] = dict(profile="bim-requirement-evidence-v1", links=links)
    return dict(args=dict(requirements_id="demo-eir", scope_id="demo-eir-scope", evidence_id="demo-eir-evidence"),
                assets=assets, expect=dict(requirements=8, mandatory=8, supported=5, missing=2, wrong_revision=1,
                                           pending=3, ready_for_client_review=False))


def _drawing_case():
    assets = {
        "demo-shop-design": {"sample": "Nền thiết kế MEP · T05-B", "revision": "D03"},
        "demo-shop-structure": {"sample": "Bản kết cấu đối chứng tại lỗ chờ", "revision": "K03"},
        "demo-shop-s05-r03": {"sample": "Mặt bằng tuyến khu B", "revision": "R03"},
        "demo-shop-s05-r02": {"sample": "Mặt bằng tuyến khu B trước thay đổi", "revision": "R02"},
        "demo-shop-s06-r01": {"sample": "Sơ đồ nguyên lý MEP", "revision": "R01"},
        "demo-shop-s04-r01": {"sample": "Chi tiết tờ cũ đã bỏ khỏi gói", "revision": "R01"},
    }
    basis = _source(assets, "demo-shop-design", "D03", "MEP-05 · trục B/4")
    structure = _source(assets, "demo-shop-structure", "K03", "KC-05 · trục B/4")
    scope = dict(scope="T05-B", discipline="MEP")

    def sheet(key, rev, title, chain_ids=(), detail_ids=(), checks=()):
        return dict(id=key, number=key, revision=rev, title=title, owner="Nhóm Shopdrawing",
                    reviewer="Chủ trì MEP", due="2026-07-28", layout=dict(title_block=True, scale=True, viewport=True, print=True),
                    source=_source(assets, f"demo-shop-{key.lower().replace('-', '')}-{rev.lower()}", rev, title),
                    references=[dict(id="BASE-01", revision="D03")], detail_ids=list(detail_ids), chain_ids=list(chain_ids),
                    required_checks=list(checks), dimension_exempt_reason=None if chain_ids else "Sơ đồ không theo kích thước")

    s05 = sheet("S-05", "R03", "Mặt bằng tuyến khu B", ["BX"], ["CT-01"], ["coordination"])
    s06 = sheet("S-06", "R01", "Sơ đồ nguyên lý MEP")
    s05_before = sheet("S-05", "R02", "Mặt bằng tuyến khu B trước thay đổi", ["BX"], ["CT-01"], ["coordination"])
    s04 = sheet("S-04", "R01", "Chi tiết tờ cũ đã bỏ khỏi gói")
    now = dict(**scope, package_revision="R03")
    assets["demo-shop-register-r03"] = dict(profile="shop-register-v1", **now, sheets=[s05, s06])
    assets["demo-shop-register-r02"] = dict(profile="shop-register-v1", **scope, package_revision="R02", sheets=[s05_before, s06, s04])
    assets["demo-shop-references"] = dict(profile="shop-references-v1", **now,
                                           references=[dict(id="BASE-01", kind="design", status="allowed",
                                                            source=basis, basis_checked=True)])
    assets["demo-shop-details"] = dict(profile="shop-details-v1", **now,
                                       details=[dict(id="CT-01", sheet="S-05", sheet_revision="R03", object_id="M-105",
                                                     source=s05["source"], required_sheets=[dict(id="S-06", revision="R01")],
                                                     state="pass")])
    assets["demo-shop-rfi"] = dict(profile="shop-issues-v1", **now, issues=[
        dict(id="RFI-17", status="open", affected=[dict(sheet="S-05", revision="R03")], object_id="M-105",
             question="Xin xác nhận cao độ lỗ chờ theo bản MEP và kết cấu.", location="T05 · B/4", owner="Chủ trì thiết kế",
             due="2026-07-23", references=[basis, structure], resolution=None),
    ])
    assets["demo-shop-checks"] = dict(profile="shop-checks-v1", **now,
                                       dimensions=[dict(id="BX", sheet="S-05", sheet_revision="R03", object_id="M-105",
                                                        unit="mm", tolerance=1, total_tolerance=1, source=s05["source"],
                                                        segments=[dict(id="X1", expected=1200, actual=1202),
                                                                  dict(id="X2", expected=1800, actual=1798)])],
                                       checks=[dict(id="coordination", sheet="S-05", sheet_revision="R03", object_id="M-105",
                                                    source=s05["source"], outcome="pass", report=None)])
    return dict(args=dict(**scope, drawing_register_id="demo-shop-register-r03", references_id="demo-shop-references",
                          details_id="demo-shop-details", issue_log_id="demo-shop-rfi", evidence_ids=["demo-shop-checks"],
                          previous_register_id="demo-shop-register-r02", as_of="2026-07-24"), assets=assets,
                expect=dict(sheets=2, ready_for_review=1, held_sheets=1, failed_segments=2, passed_totals=1,
                            passing_totals_with_segment_failures=1, open_rfis=1, changed_sheets=1, removed_sheets=1))


def cases():
    return {"bim_rule_pack_review": _rules_case(), "bim_requirements_trace": _requirements_case(),
            "shopdrawing_package_review": _drawing_case()}
