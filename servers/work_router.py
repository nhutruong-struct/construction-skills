"""Recommend one next action. No bridge calls, asset reads or writes."""
import re

from servers.route_rules import RULES, PHRASES, PATTERNS, LEGACY, owner, entry_note
from servers import coach, professional, professional_cues as cues, trades
from servers.onboarding_schema import obj, pick, string, tool
from servers.native_schema import NAMES as HUB_NATIVE
from servers.routing import lexicon, match, normalize
from servers.start import roles
from servers.storage import check


def specs(mode):
    text = {"type": "string", "maxLength": 128}
    names = {"type": "array", "items": string(192), "maxItems": 512}
    return [tool(
        "work_route",
        "Use for a Vietnamese job introduction, a construction assignment or 'tiếp tục công việc hôm qua'. "
        "Set role_id to the current role or an empty string. Pass actual peer tool names from the client "
        "catalog, or [] when unknown. Returns guidance only. Never executes tools or grants access.",
        obj(statement=string(1500), role_id=text, client_tools=names),
        obj(status=pick("ready", "clarify", "needs_input", "unavailable"),
            role_id=text, role={"type": "string"}, candidates=names, intent=string(),
            provider=pick("", "Hub", "RevitBridge", "AutoCADBridge"), skills=names, tools=names,
            client_tools=names, reason=string(1000), next_step=string(2000), question={"type": "string"}))]


def _has(text, *phrases):
    return any(f" {p} " in text for p in phrases)


def _emergency(statement):
    """Look for an active event without negating a different clause or area."""
    for part in re.split(r"[.,\n!?;]", statement):
        words = normalize(part)
        for phrase in re.split(PATTERNS["clause_break"], words):
            clause = " " + phrase.strip() + " "
            clause = re.sub(
                PATTERNS["incident_denied"], " ", clause)
            clause = re.sub(PATTERNS["incident_denied_en"], " ", clause)
            if _has(clause, *PHRASES["su_co_dang_dien_ra"]):
                return True
    return False


def _introduction(text, matched):
    """Separate self-identification from another occupation mentioned in a task."""
    rules = lexicon()
    if matched:
        heading = normalize(coach.profile(matched)["title"])
        left, found, _ = text.partition(f" {heading} ")
        if found and (not left or left.endswith(tuple(rules["intro"]))) and not left.endswith(tuple(rules["skip"])):
            return heading
    words = text.split()
    for i, word in enumerate(words):
        left = " " + " ".join(words[max(0, i - 8):i])
        if left.endswith(tuple(rules["skip"])):
            continue
        for term, _, strength, _ in rules["index"].get(word, []):
            end = i + term.count(" ") + 1
            if term != " ".join(words[i:end]):
                continue
            # "Biên bản kiểm. Revit đang mở." normalizes kiểm and kiêm alike.
            # An application state is not a second job title.
            if term in HOST_TERMS and any(words[end:end + len(v.split())] == v.split() for v in PHRASES["open_state"]):
                break
            if strength != 2 and (not i or left.endswith(tuple(rules["intro"]))):
                return term
            break
    return ""


MODELER = "vn-bim-modeler"
HOST_TERMS = RULES["host_terms"]
BRIDGES = RULES["bridges"]
REVIT_PARAMETERS = PHRASES["revit_parameters"]
REVIT_LOT = "revit_wall_lot_review"
REVIT_LOT_INPUTS = (
    "Kiểm mã nguồn và lần sửa của bản trích nhiều tường đặc. Với từng ID, cần diện tích và thể tích gốc "
    "(Area, Volume) độc lập với phép tính từ kích thước và xác nhận không có lỗ mở. "
    "Đối chiếu liên kết công việc WBS, mã BOQ, hồ sơ QA và đơn giá VND cùng lô và ngày chốt. "
    "Yêu cầu bổ sung dữ liệu thiếu. Không tự suy số hoặc gán mã.")
REVIT_OPENING_LOT = "revit_opening_lot_review"
NON_RECTANGULAR = re.compile(PATTERNS["non_rectangular"])
REVIT_OPENING_INPUTS = (
    "Chỉ đọc dữ liệu cùng tài liệu Revit và lần sửa. "
    "Kiểm tường thẳng, đứng với cửa đi hoặc lỗ mở chữ nhật xuyên tường. "
    "Ghép ID phần tử chèn (insert_id) với ID tường chủ (host_id). Cần kích thước và tọa độ ô cắt thật "
    "theo mm nguyên (rộng, cao và góc dưới trái, x từ đầu trục tường, y từ chân tường). "
    "Không dùng kích thước cánh cửa danh nghĩa. "
    "Lấy diện tích và thể tích gốc (Area, Volume) độc lập từ Revit cho từng tường. "
    "Đối chiếu quy tắc trừ lỗ, công việc WBS, mã BOQ, hồ sơ QA và đơn giá VND cùng lô và ngày chốt. "
    "Không tự suy số hoặc gán mã.")
REVIT_CONCRETE = "revit_concrete_review"
REVIT_CONCRETE_INPUTS = (
    "Chỉ đọc bản trích đúng tài liệu Revit và lần sửa. Kiểm từng móng, cột, dầm, sàn là khối hộp chữ nhật "
    "theo cùng hệ trục. Đối chiếu ID, tầng, mã cấu kiện (Mark), tọa độ min/max theo mm nguyên và thể tích "
    "gốc (Volume) độc lập từ Revit. Kiểm thể tích bê tông (m³), mặt tiếp xúc và diện tích ván khuôn (m²). "
    "Cần đủ sáu vòng biên mặt, khối đặc và thể tích vật liệu bê tông, các thanh thẳng đã đo riêng. "
    "Ghép từng Mark với một dòng kế hoạch có WBS, BOQ, ngày hoàn thành và hai đơn giá VND. "
    "Kiểm ngày chốt và bản chốt trước nếu có. Không tự suy số đo, mã hoặc giá.")
BBS_STOCK = "bbs_stock_review"
STOCK_INPUTS = (
    "Đối chiếu bản trích BBS theo Mark với sổ kho và nguồn giá cùng ngày chốt. "
    "Tách theo lô, mác thép, đường kính và chiều dài mm. Chỉ xét cây khả dụng. "
    "Kiểm cắt, hao và dư từng cây, đơn giá VND/cây mới và phí VND/thanh. "
    "Không tự ghi kho, đặt mua hoặc phê duyệt gia công.")
REVIT_BBS = "revit_bbs_review"
REVIT_BBS_INPUTS = (
    "Chỉ đọc bản trích đúng tài liệu Revit và lần sửa. Đối chiếu bảng thống kê cốt thép (BBS) theo Mark "
    "duy nhất cho từng ID Rebar đơn hoặc bộ thanh đều nhau. Kiểm ID và Mark cấu kiện chủ, tầng, vai trò, "
    "mác thép, đường kính, số lượng, mã hình, ID loại, hình và móc. Kiểm từng đoạn thẳng và cung uốn. "
    "Dùng chiều dài khai triển một thanh theo đường tim (mm) đã gồm uốn và móc. Không cộng lại nối chồng. "
    "Báo khối lượng lý thuyết (kg). Kiểm chiều dài cây và hao đường cắt mỗi thanh (mm) kể cả thanh cuối. "
    "Phương án cắt và hao cắt chỉ để minh họa. Không suy đoán cấu tạo hay chỉ đạo gia công.")
BBS_TERMS = PHRASES["bbs_terms"]
REVIEWS = RULES["reviews"]


CHECKS = RULES["checks"]


def _navis_checklist(text):
    return _has(text, *PHRASES["bang_kiem"])


def _snapshot_check(host, text):
    if host == "navisworks" and _navis_checklist(text):
        return ("navis_reconcile_saved", (),
                "Đối chiếu đủ models, tests, results với bảng kiểm Clash Detective độc lập. "
                "Giữ GUID, lần chạy, đơn vị và dấu. Dừng lập nháp khi reviewable là false.")
    return CHECKS[host]


def check_host(text):
    if _has(text, *PHRASES["hinh_chu_nhat"]) and _has(text, *HOST_TERMS["autocad"]):
        return "autocad"
    if _has(text, *PHRASES["tuong"]) and _has(text, *HOST_TERMS["revit"]):
        # A generic check of wall parameters belongs to the parameter review, even if disabled.
        measurement = _has(text, *PHRASES["kich_thuoc"])
        generic = _has(text, *PHRASES["kiem"]) and not _has(text, *REVIT_PARAMETERS)
        if measurement or generic:
            return "revit"
    if (_has(text, *HOST_TERMS["navisworks"]) and _has(text, *PHRASES["clash"])
            and (_has(text, *PHRASES["da_luu"]) or _navis_checklist(text))):
        return "navisworks"
    return None


def has_peer(host, tools):
    """A partial peer catalog must not silently reroute work to the Hub."""
    server, _, prefix, _ = BRIDGES[host]
    hub_reviews = ("revit_review_parameters", "revit_check_wall", REVIT_LOT, REVIT_OPENING_LOT,
                   REVIT_CONCRETE, REVIT_BBS)
    return bool(server) and any(t not in HUB_NATIVE and t not in trades.NAMES and t not in hub_reviews and
                                t.startswith((prefix + "_", f"mcp__{server}__{prefix}_")) for t in tools)


def direct_tools(host, tools):
    """Only explicitly recognised peer calls, retaining the client's exact names."""
    server, _, prefix, info = BRIDGES[host]
    if not server:
        return [], False
    key = f"mcp__{server}__"
    names = {name.removeprefix(key): name for name in tools}
    calls = [prefix + suffix for suffix in ("_list_available_targets", "_switch_target", "_health",
                                           "_get_current_target")] + [info]
    chosen = [names[c] for c in calls if c in names]
    # A pinned, read-only client may not expose switch_target.
    return chosen, all(c in names for c in (calls[0], calls[3], info))


def _has_openings(text):
    # Ignore a negated list but keep separate positive evidence in the same lot.
    noun = PATTERNS["opening_noun"]
    positive = re.sub(rf"\b(?:khong (?:co )?|0 ){noun}(?: (?:va |hay |hoac )?{noun})?\b", " ", text)
    positive = re.sub(PATTERNS["zero_openings"], " ", positive)
    return _has(positive, *PHRASES["co_cua"])


def _missing_opening_data(text):
    return (_has(text, *PHRASES["khong_co_kich_thuoc"])
            or (_has(text, *PHRASES["chi_co"]) and _has(text, *PHRASES["danh_nghia"])))


def _rc_scope(text):
    # No bars is a valid partial takeoff. Never discard missing concrete evidence.
    return re.sub(PATTERNS["steel_omission"], " ", text)


def _collapse(text, names, token):
    for phrase in PHRASES[names]:
        text = text.replace(f" {phrase} ", f" {PHRASES[token][0]} ")
    return text


def _concrete_task(text):
    # "Bê tông cốt thép" names the material. A separate request for steel is out of scope.
    scope = _collapse(_rc_scope(text), "rc_material", "rc_token")
    scope = re.sub(PATTERNS["measured_bars"], " ", scope)
    materials = PHRASES["concrete_materials"]
    if not _has(scope, *materials):
        return False
    if _has(scope, *BBS_TERMS, *PHRASES["thep"]):
        return False
    if re.search(PATTERNS["create_concrete"], scope):
        return False
    if _has(scope, *PHRASES["boc"]):
        return True
    if _has(scope, *REVIT_PARAMETERS, *PHRASES["nghiem_thu"]):
        return False
    return (_has(scope, *PHRASES["kiem_do_btct"])
            or scope.lstrip().startswith(tuple(materials)))


def _bbs_task(text, *, stock=False):
    """Separate measured reinforcing bars from the material name, design and modeling."""
    scope = _collapse(text, "rc_material", "rc_token")
    scope = re.sub(PATTERNS["excluded_design"], " ", scope)
    if _has(scope, *PHRASES["boc_bbs"]) and not _has(scope, *PHRASES["de_xuat"]):
        scope = _collapse(scope, "bar_detail", "bar_token")
    if _has(scope, *PHRASES["thiet_ke"]):
        return False
    if re.search(PATTERNS["create_bars"], scope):
        return False
    if _has(scope, *BBS_TERMS) or (stock and _has(scope, *PHRASES["thep_rebar"])):
        return True
    if _has(scope, *REVIT_PARAMETERS, *PHRASES["nghiem_thu"]):
        return False
    if _has(scope, *PHRASES["thong_ke_thanh"]) and not _has(scope, *PHRASES["thanh_tien"]):
        return True
    if _has(scope, *PHRASES["thep_dai"]):
        return True
    if _has(scope, *PHRASES["dam_thep"]) and not _has(scope, *PHRASES["thep_dam"]):
        return False
    return (_has(scope, *PHRASES["thep_stirrups"])
            and _has(scope, *PHRASES["boc_schedule"]))


def _missing_bbs_data(text):
    # Optional earlier revisions, bars without hooks and zero laps are valid.
    required = re.sub(PATTERNS["optional_bbs_revision"], " ", text)
    fields = PHRASES["bbs_fields"]
    return _has(required, *(f"khong co {field}" for field in fields), *PHRASES["thieu"])


def _missing_concrete_data(text):
    # Steel exclusions have already been handled by _rc_scope.
    required = re.sub(PATTERNS["optional_concrete_revision"], " ", text)
    fields = PHRASES["concrete_fields"]
    return _has(required, *(f"khong co {field}" for field in fields), *PHRASES["thieu_khong_du_du_lieu"])


def _file_task(text):
    """The first matching evidence format wins, preserving catalog order."""
    for rule in RULES["files"]:
        if _has(text, *rule["phrases"]):
            return rule["intent"], list(rule["tools"]), rule["guide"]
    return None


def run(ctx, name, args, available):
    check(name == "work_route", "UNKNOWN_WORK_TOOL")
    text = " " + normalize(args["statement"]) + " "
    check(text.strip(), "EMPTY_STATEMENT")
    decision = match(args["statement"], with_crew=True)
    previous = args["role_id"]
    check(not previous or previous in roles() or previous in LEGACY, "UNKNOWN_ROLE")
    # A literal tool name can start with a role cue ("bim"). Keep the supplied role.
    title = "" if args["statement"].strip() in (*professional.TASKS, *professional.SUPPLEMENTS) else _introduction(text, decision["role_id"])
    # "Lỗ mở không phải hình chữ nhật" describes geometry, not a change of role.
    rejected = _has(NON_RECTANGULAR.sub(" ", text), *PHRASES["khong_phai"])
    # A new explicit title outranks the cached role. A task cue alone never replaces it.
    requested_by_other = title and _has(text, *(f"{title} {term}" for term in
                                                PHRASES["delegated_by"]))
    if requested_by_other:
        role = previous
    elif rejected and not title:
        role = None
    elif previous and title in PHRASES["schedule_intro"] and text.startswith(f" {title} ") and text.strip() != title:
        role, title = previous, ""
    else:
        role = decision["role_id"] if title else previous or decision["role_id"]
    crew = decision.get("crew") if role == "vn-foreman" else None
    if role in LEGACY:
        crew = role
    if crew in LEGACY and not previous:
        role = crew
    resume = _has(text, *PHRASES["tiep_tuc"])
    if not role and not rejected and resume and decision["status"] == "unknown" and "project_resume" in available:
        from servers.project_memory import recorded_roles
        saved = recorded_roles(ctx)
        if len(saved) == 1 and saved[0] in roles():
            role = saved[0]
    card = coach.profile(role) if role else None

    def result(intent, reason, next_step, *, status="ready", provider="Hub", question="",
               skills=(), tools=(), peers=()):
        public = role if previous in LEGACY and role == previous else owner(role)
        if crew and intent not in {"emergency", "blocked", "target"}:
            next_step = entry_note(crew) + " " + next_step
        return dict(status=status, role_id=public or "", role=card["title"] if role else "",
                    candidates=[public] if role else (decision["candidates"] if decision["question"] else []),
                    intent=intent,
                    provider=provider, skills=list(dict.fromkeys(filter(None, ["vn-role-start", owner(role), *skills]))),
                    tools=list(dict.fromkeys(t for t in tools if t in available)), client_tools=list(peers),
                    reason=reason, next_step=next_step, question=question)

    if _emergency(args["statement"]):
        return result("emergency", "Có dấu hiệu sự cố đang diễn ra.",
                      "Báo ngay đầu mối khẩn cấp theo quy trình của dự án. Tạm dừng việc ghi sổ.",
                      status="unavailable", provider="")
    if not role:
        return result("clarify", "Chưa xác định được một vị trí duy nhất.",
                      "Hỏi một câu theo sản phẩm cần bàn giao rồi định tuyến lại.",
                      status="clarify", provider="", question=decision["question"] or lexicon()["unknown"])
    if cues.denied_access(text) or _has(text, *PHRASES["bi_tu_choi"]):
        return result("blocked", "Quyền hoặc kết quả cần xác minh trước khi tiếp tục.",
                      "Dừng, kiểm tra lại quyền và biên nhận trên cùng phiên. Không tự gửi lại hoặc đổi cầu nối.",
                      status="unavailable", provider="")
    if cues.missing_target(text):
        return result("target", "Chưa xác định được đúng đích.",
                      "Xác nhận đúng tài liệu và phạm vi trước khi dùng dữ liệu.",
                      status="needs_input", provider="",
                      question="Bạn muốn kiểm tài liệu và lần sửa nào, trên phiên nào (PID) nếu đang mở?")
    denied = re.search(PATTERNS["denied_live"], text)
    if denied and _has(text, *PHRASES["dang_mo"]):
        return result("blocked", "Yêu cầu không cho phép truy cập tài liệu đang mở.",
                      "Giữ nguyên phiên đang mở. Chỉ dùng bản trích đã được phép sau khi xác định nguồn.",
                      status="unavailable", provider="")
    positive = cues.positive_request(args["statement"])
    if positive is not None:
        text = positive
        remaining = text.replace(" " + title + " ", " ", 1).strip()
        if not remaining or remaining in PHRASES["introduction_only"]:
            return result("clarify", "Yêu cầu đã loại trừ việc này.",
                          "Xác định sản phẩm cần giao trước khi chọn lệnh.", status="clarify",
                          provider="", question="Bạn muốn kiểm hồ sơ nào hoặc lập bảng gì?")
        resume = resume and _has(text, *PHRASES["tiep_tuc"])
    if resume:
        if "project_resume" not in available:
            return result("resume", "Chưa có công cụ đọc bàn giao.",
                          "Dùng ghi chú bàn giao do nhân viên cung cấp.", status="unavailable")
        return result("resume", "Cần lấy lại việc đang làm trong đúng dự án và vai trò.",
                      "Gọi project_resume theo role_id. Nếu chưa có bản ghi, bắt đầu bàn giao. "
                      "Đối chiếu lại nguồn, lần sửa và phạm vi trước khi tiếp tục.",
                      skills=["vn-shift-review"], tools=["project_resume"])

    # A display title can contain a task cue, e.g. "Kỹ sư QS – Bóc tách ...".
    if title:
        text = text.replace(" " + title + " ", " ", 1)
    opened = _has(text, *PHRASES["dang_mo"])
    hosts = [host for host, terms in HOST_TERMS.items() if _has(text, *terms)]
    concrete = "revit" in hosts and _concrete_task(text)
    # A BBS request without a named source needs evidence, never an implicit live connection.
    stock = _has(text, *PHRASES["ton_kho"])
    bbs = not concrete and ("revit" in hosts or not hosts) and _bbs_task(text, stock=stock)
    stock = bbs and stock
    if concrete:
        text = _rc_scope(text)
    snapshot = _has(text, *PHRASES["da_trich"])
    if (concrete or bbs) and _has(text, *PHRASES["chua_co_ban_trich"]):
        snapshot = False
    offline = snapshot or _has(text, *PHRASES["ngoai_tuyen"])
    cross_check = (_has(text, *PHRASES["tien_do"]) and
                   _has(text, *PHRASES["boq"]) and
                   _has(text, *PHRASES["nghiem_thu_ban_giao"]))
    wall_lot = _has(text, *PHRASES["lo_tuong"])
    openings = wall_lot and "revit" in hosts and _has_openings(text)
    lot = not bbs and wall_lot and (
        cross_check or _has(text, *PHRASES["4d_5d"])
        or (openings and _has(text, *PHRASES["doi_chieu_lo_tuong"])))
    revit_lot = lot and "revit" in hosts
    revit_review = revit_lot or concrete or bbs
    no_records = _has(text, *PHRASES["chua_co_ho_so"])
    extra = cues.additional(text, role)
    if ctx.mode == "mock_mode" or _has(text, *PHRASES["bai_tap"]) or (
            no_records and not revit_review and not extra and not professional.select(text, role)):
        return result("practice", "Đang luyện tập hoặc chưa đủ hồ sơ.",
                      "Gọi onboarding_step với step=practice. Chỉ dùng dữ liệu giả, đợi bài làm trước khi góp ý.",
                      skills=["vn-first-assignment"], tools=["onboarding_step"])
    if role in professional.TASKS["project_controls_report"].roles and _has(text, *PHRASES["mpp"]) and (
            _has(text, *PHRASES["chi_co_no_export"])
            and _has(text, *PHRASES["mpp_schedule"])):
        return result("project_schedule_import", "Chưa có bảng tiến độ đọc được.",
                      "Giữ nguyên tệp gốc. Xin bản xuất có mã công việc, lịch, kế hoạch gốc và ngày chốt.",
                      status="needs_input", skills=["project-controls"],
                      question="Bạn có bảng công việc và lịch đã xuất sang Excel hoặc CSV cùng lần sửa chưa?")
    missing = no_records or cues.missing_source(text)
    if opened and missing and (extra or professional.select(text, role) or not revit_review):
        return result("source", "Chưa có đủ căn cứ đọc tài liệu đang mở.",
                      "Xác nhận nguồn và lần sửa trước khi chọn công cụ.", status="needs_input",
                      provider="", question=extra.question if extra else cues.request_source(
                          professional.select(text, role), role))
    if len(hosts) > 1 or (hosts and offline and opened):
        return result("source", "Có nhiều nguồn trong yêu cầu.", "Chọn nguồn đầu tiên trước khi kiểm tra.",
                      status="clarify", provider="", question="Bạn muốn bắt đầu từ nguồn nào?")
    if role == "vn-shopdrawing-engineer" and re.fullmatch(
            PATTERNS["shop_title"], text.strip()):
        return result("handover", "Đã nhận diện vị trí triển khai bản vẽ.",
                      "Chọn bộ môn và tờ cần trước, xin bản nền cùng lần sửa.",
                      skills=["shopdrawing-package-review"], tools=["onboarding_step"])
    if extra:
        if opened or missing:
            return result("source", "Cần nguồn đối chiếu độc lập.",
                          "Chỉ dùng hồ sơ bổ sung đã được phép đọc, đúng phạm vi và lần sửa.",
                          status="needs_input", provider="", question=extra.question)
        extension = cues.assignment(role)
        if extension and extension.tool in available:
            return result(extension.tool, extension.title + " trên hồ sơ bổ sung.", cues.guidance(extension),
                          skills=[extension.skill], tools=[extension.tool, "read_report"])
        if extension or not extra.tool or extra.tool not in available:
            return result("unsupported_assignment", "Chưa có phép kiểm này trong chế độ làm việc hiện tại.",
                          f"Giữ riêng yêu cầu này. Cần đối chiếu {extra.source} trước khi kết luận.",
                          status="unavailable", provider="")
        task_name = extra.tool
    else:
        task_name = professional.select(text, role) if not (opened or revit_review) else None
    if task_name:
        job = professional.get_task(task_name, role)
        if job.roles and role not in job.roles and _has(text, normalize(task_name)):
            return result("scope", "Lệnh được nêu thuộc phạm vi của vị trí khác.",
                          "Xác định lại sản phẩm và vị trí phụ trách.", status="clarify",
                          provider="", question=f"Bạn cần {job.title.lower()} hay làm việc theo vị trí {card['title']}?")
        if task_name not in available:
            return result(task_name, "Công cụ chưa có trong chế độ làm việc này.", job.first,
                          status="unavailable", skills=[job.skill])
        if missing:
            return result(task_name, "Còn thiếu căn cứ đầu vào.", job.first,
                          status="needs_input", skills=[job.skill],
                          question=cues.request_source(task_name, role))
        first = job.first + " " + extra.limit if extra else job.first
        return result(task_name, job.title + " trên dữ liệu được phép dùng.", first,
                      skills=[job.skill], tools=[task_name, "read_report"])
    handover = (not opened and not hosts
                and _has(text, *PHRASES["cobie"])
                and _has(text, *PHRASES["kiem_bim_handover"]))
    cde = (not opened and not hosts and _has(text, *PHRASES["cde"]) and _has(text, *PHRASES["bien_nhan"]))
    if handover and cde:
        return result("source", "Có cả hồ sơ vận hành và thông tin giao nộp.",
                      "Chọn một bộ nguồn để đối chiếu trước.", status="clarify", provider="",
                      question="Bạn muốn kiểm hồ sơ tài sản hay đối soát bản chụp CDE trước?")
    if handover:
        tool = "bim_handover"
        tip = ("Đối chiếu một cơ sở với danh sách yêu cầu độc lập cùng nguồn và lần sửa. Kiểm mã, đơn vị, "
               "bảo hành và tài liệu. Đọc read_report, giữ trạng thái chờ nếu không có package_id. "
               "Bộ CS-FM-1 chỉ lập hồ sơ nháp cục bộ.")
        if tool not in available:
            return result(tool, "Chưa bật bộ kiểm vận hành.", tip, status="unavailable")
        if not snapshot or _has(text, *PHRASES["chua_co_ban_trich"]):
            return result(tool, "Cần nguồn bàn giao.", tip, status="needs_input",
                          question="Bạn đã có bản trích thiết bị và yêu cầu của bên nhận cùng lần sửa chưa?")
        return result(tool, "Có thể kiểm hồ sơ vận hành đã trích.", tip, tools=[tool, "read_report"])
    if cde:
        tool = "cde_reconcile_delivery"
        tip = ("Chỉ đối chiếu bản chụp CDE thử, yêu cầu, tài liệu, nháp chủ đề nếu có, bảng giao nộp, "
               "BEP và ma trận trách nhiệm. Không gửi lại, đồng bộ hoặc cấp quyền.")
        if tool not in available:
            return result(tool, "Chưa bật bộ kiểm CDE.", tip, status="unavailable")
        if not (snapshot or _has(text, *PHRASES["ban_chup"])) or _has(text, *PHRASES["chua_co_ban_trich_thieu_ban_chup"]):
            return result(tool, "Cần nguồn cục bộ.", tip, status="needs_input",
                          question="Bạn đã có bản chụp môi trường CDE thử và các tệp đối chiếu chưa?")
        return result(tool, "Có thể kiểm bản chụp ngoại tuyến.", tip, tools=[tool, "read_report"])
    if (not opened and not wall_lot and not revit_review and not hosts
            and (_has(text, *PHRASES["4d_5d_bim_link_4d5d"]) or
                 (_has(text, *PHRASES["wbs"]) and _has(text, *PHRASES["boq_boq"]) and
                  _has(text, *PHRASES["phan_bo"])))):
        tool = "bim_link_4d5d"
        tip = ("Giữ bốn bản trích mô hình, lịch, BOQ và phân bổ cùng phạm vi. So ngày chốt, "
               "bản giá, báo cáo Planning và QS. Đọc read_report và kiểm complete trước khi dùng chênh lệch.")
        if tool not in available:
            return result(tool, "Chưa bật bộ kiểm 4D/5D.", tip, status="unavailable")
        if not snapshot or _has(text, *PHRASES["chua_co_ban_trich"]):
            return result(tool, "Chưa đủ nguồn đối chiếu.", tip, status="needs_input",
                          question="Bạn đã có bốn bản trích cho hai lần sửa và ngày chốt tương ứng chưa?")
        return result(tool, "Đối chiếu hai lần sửa 4D/5D ngoại tuyến.", tip,
                      skills=["vn-handover-audit"], tools=[tool, "read_report"])
    if revit_review and _has(text, *PHRASES["nham_nguon"]):
        return result("source", "Chưa xác định đúng nguồn Revit của lô.", "Dừng và đối chiếu nguồn trước khi đọc.",
                      status="clarify", provider="", question="Lô này dùng tài liệu Revit và lần sửa nào?")
    if cross_check and _has(text, *PHRASES["lo"]) and not wall_lot and not hosts:
        return result("scope", "Cần xác định loại lô trước khi tính.", "Xác nhận phạm vi và ngày chốt.",
                      status="clarify", provider="", question="Lô này gồm công tác gì và chốt đến ngày nào?")
    if stock:
        if BBS_STOCK not in available:
            return result(BBS_STOCK, "Chưa bật công cụ đối chiếu kho.", STOCK_INPUTS,
                          status="unavailable", skills=["rebar-bbs"])
        operation = PATTERNS["stock_action"]
        requested = re.sub(PATTERNS["prohibit_action"] + operation + r"\b", " ", text)
        if re.search(r"\b" + operation + r"\b", requested):
            return result(BBS_STOCK, "Công cụ chỉ lập dự trù để kiểm.", STOCK_INPUTS,
                          status="unavailable", skills=["rebar-bbs"])
        # A missing price still permits a length-only review.
        evidence = re.sub(PATTERNS["missing_price"], " ", text)
        if (not snapshot or no_records or _missing_bbs_data(evidence)
                or _has(text, *PHRASES["khong_co_so_kho"])):
            return result(BBS_STOCK, "Cần bản trích và sổ kho đã chốt.", STOCK_INPUTS,
                          status="needs_input", skills=["rebar-bbs"],
                          question="Bạn có bản trích BBS và sổ kho của ngày chốt nào?")
        return result(BBS_STOCK, "Lập dự trù cắt và mua mới từ bản trích.", STOCK_INPUTS,
                      skills=["rebar-bbs"], tools=[BBS_STOCK])
    if bbs:
        lot_worker, lot_tip = REVIT_BBS, REVIT_BBS_INPUTS
        if lot_worker not in available:
            return result(lot_worker, "Chưa bật bộ kiểm bảng thống kê cốt thép.", lot_tip,
                          status="needs_input", skills=["rebar-bbs"],
                          question="Ai phụ trách kiểm bảng thống kê cốt thép này?")
        if not hosts or not (snapshot or opened) or no_records or _missing_bbs_data(text):
            return result(lot_worker, "Chưa đủ dữ liệu kiểm bảng thống kê cốt thép.", lot_tip,
                          status="needs_input", skills=["rebar-bbs"],
                          question="Bạn có thể bổ sung số đo thanh từ tài liệu Revit và lần sửa nào?")
        if not opened:
            return result(lot_worker, "Đối chiếu bảng thống kê cốt thép từ bản trích Revit.", lot_tip,
                          skills=["rebar-bbs"], tools=[lot_worker])
    elif concrete:
        lot_worker, lot_tip = REVIT_CONCRETE, REVIT_CONCRETE_INPUTS
        if lot_worker not in available:
            return result(lot_worker, "Chưa bật bộ kiểm bê tông và ván khuôn.", lot_tip, status="needs_input",
                          question="Ai phụ trách kiểm khối lượng bê tông và ván khuôn cho lô này?")
        if NON_RECTANGULAR.search(text) or _has_openings(text) or _has(text, *PHRASES["cot_tron"]):
            return result(lot_worker, "Chưa xác minh được hình học khối hộp chữ nhật.", lot_tip,
                          status="needs_input", question="Những ID nào đã được kiểm là khối hộp theo cùng hệ trục?")
        if no_records or _missing_concrete_data(text) or not (snapshot or opened):
            return result(lot_worker, "Chưa đủ dữ liệu kiểm bê tông và ván khuôn.", lot_tip,
                          status="needs_input", question="Bạn có thể bổ sung bản trích và lần sửa nào cho lô này?")
        if not opened:
            return result(lot_worker, "Đối chiếu bê tông và ván khuôn trên bản trích Revit.", lot_tip,
                          skills=["concrete-review"], tools=[lot_worker])
    elif revit_lot:
        lot_worker, lot_tip = ((REVIT_OPENING_LOT, REVIT_OPENING_INPUTS) if openings
                               else (REVIT_LOT, REVIT_LOT_INPUTS))
        if openings and lot_worker not in available:
            return result(lot_worker, "Chưa bật bộ kiểm lô có lỗ mở.",
                          "Dừng. Bộ kiểm tường đặc chỉ áp dụng khi không có lỗ mở. " + lot_tip,
                          status="needs_input", skills=["wall-lot-review"],
                          question="Ai phụ trách kiểm riêng các ô cắt trong lô này?")
        if NON_RECTANGULAR.search(text) or _has(text, *PHRASES["tuong_cong"]):
            return result(lot_worker, "Hình học ngoài phạm vi kiểm lô Revit.", lot_tip,
                          status="needs_input", skills=["wall-lot-review"],
                          question="Những ID nào thuộc phạm vi tường thẳng đứng có hình học được hỗ trợ?")
        missing = no_records or _has(text, *PHRASES["thieu_khong_co_volume"])
        if openings and (missing or _missing_opening_data(text)):
            return result(lot_worker, "Chưa đủ dữ liệu kiểm lô có lỗ mở.", lot_tip,
                          status="needs_input", skills=["wall-lot-review"],
                          question="Bạn có thể bổ sung phần còn thiếu từ bản trích nào và lần sửa nào?")
    if lot and (not opened or no_records) and (not hosts or snapshot or revit_lot):
        if revit_lot:
            worker, tip = lot_worker, lot_tip
            confirmed = snapshot and not missing
        else:
            worker = "wall_lot_review"
            tip = ("Đối chiếu cùng lô và ngày chốt cho bản trích QS, ITP, tiến độ và đơn giá VND. "
                   "Cần mã nguồn, lần sửa riêng và liên kết tường với công việc WBS.")
            confirmed = snapshot or _has(text, *PHRASES["du_bon_nguon"])
        if worker not in available:
            return result(worker, "Chưa bật công cụ đối chiếu công tác xây tường.", tip, status="unavailable")
        if not confirmed:
            question = ("Bạn có thể bổ sung dữ liệu còn thiếu từ nguồn và lần sửa nào?" if snapshot else
                        "Bạn đã có bản trích nào cho lô và ngày chốt này?")
            return result(worker, "Cần xác nhận nguồn.", tip, status="needs_input",
                          skills=["wall-lot-review"], question=question)
        return result(worker, "Đối chiếu công tác xây tường giữa các bộ phận.", tip,
                      skills=["wall-lot-review"], tools=[worker])
    # A live Revit lot is one review even when it mentions several individual trades.
    task = _file_task(text)
    matches = [] if revit_review else trades.matches(text)
    item = matches[0] if len(matches) == 1 else None
    verifier = check_host(text)
    file_source = (task or matches or verifier) and not opened and (
        offline or _has(text, *PHRASES["tep_ifc"]))
    host = hosts[0] if hosts and not file_source else None
    if len(matches) > 1:
        return result("scope", "Có nhiều sản phẩm được yêu cầu.", "Chốt sản phẩm đầu tiên rồi định tuyến lại.",
                      status="clarify", provider="", question="Bạn cần giao trước phần nào trong các việc sau — "
                      + ", ".join(t.title for t in matches) + "?")
    if verifier and file_source:
        worker, _, tip = _snapshot_check(verifier, text)
        if worker not in available:
            return result(worker, "Chưa bật bộ kiểm tra bản trích.", tip, status="unavailable")
        if not snapshot:
            return result(worker, "Chưa xác nhận nguồn.", tip, status="needs_input",
                          question="Bạn đã có bản trích và mã lần sửa nào?")
        return result(worker, "Có bản trích để đối chiếu, giữ nguyên tài liệu gốc.", tip,
                      skills=["live-" + verifier], tools=[worker])
    if host and (item or verifier or opened or _has(text, *REVIT_PARAMETERS, *PHRASES["kiem_lop_dwg"])):
        server, hub_read, _, _ = BRIDGES[host]
        review, terms, readers = REVIEWS.get(host, (None, (), ()))
        reviews = [review, "read_report"] if review in available and _has(text, *terms) else []
        rules = " Đối chiếu dữ liệu đã trích với quy tắc của dự án trong Hub." if reviews else ""
        active_skills = ["live-" + host]
        if revit_review:
            if bbs:
                active_skills.append("rebar-bbs")
                scope = "Rebar và cấu kiện chủ"
            elif concrete:
                active_skills.append("concrete-review")
                scope = "cấu kiện"
            else:
                active_skills.append("wall-lot-review")
                scope = "tường và phần tử chèn" if openings else "tường"
            readers = (*CHECKS["revit"][1], "revit_get_element_parameters")
            reviews = [lot_worker] if lot_worker in available else []
            rules = f" Đọc đúng các ID {scope} được giao. " + lot_tip
            rules += (f" Chỉ dùng {lot_worker} sau khi đủ bản trích." if reviews else
                      " Chưa bật bộ kiểm lô Revit. Dừng ở bước đọc.")
        elif verifier == host:
            worker, readers, tip = _snapshot_check(host, text)
            reviews = [worker] if worker in available else []
            rules = " " + tip if reviews else ""
        elif item and item.name in available:
            active_skills.append(item.slug)
            reviews.append(item.name)
            rules += f" Chỉ dùng {item.name} sau khi có bản trích đúng lần sửa. " + item.inputs
        if offline:
            if not reviews:
                return result(host, "Chưa có công cụ kiểm bản trích phù hợp.",
                              "Giữ nguyên phạm vi bản trích, không tự mở tài liệu gốc.",
                              status="unavailable", provider="")
            if not snapshot:
                return result(host, "Chưa xác nhận nguồn ngoại tuyến.", "Giữ nguyên tài liệu gốc.",
                              status="needs_input", question="Bạn đã có bản trích và mã lần sửa nào?")
            return result(host, "Đã có dữ liệu trích xuất, không cần truy cập ứng dụng đang mở.",
                          "Xác minh nguồn, lần sửa và quy tắc của dự án trước khi đối chiếu.",
                          tools=reviews, skills=["vn-handover-audit"])
        peers, enough = direct_tools(host, args["client_tools"])
        guidance = ("Kiểm PID, giờ mở và mã tài liệu trước khi đọc. Chỉ dùng phiên đã ghim khi thiếu "
                    "lệnh chuyển đích. Dừng nếu bị từ chối, đích thay đổi hoặc kết quả chưa rõ.")
        if has_peer(host, args["client_tools"]):
            if enough and (revit_review or _has(text, *terms) or verifier == host):
                names = {t.removeprefix(f"mcp__{server}__"): t for t in args["client_tools"]}
                peers.extend(names[t] for t in readers if t in names)
            return result(host, f"Đã thấy công cụ của {server} trong danh mục máy khách.",
                          guidance + rules if enough else "Kiểm tra lại danh mục và kết nối trực tiếp trước khi thao tác.",
                          status="ready" if enough else "unavailable", provider=server,
                          skills=active_skills, peers=peers if enough else [], tools=reviews if enough else [])
        if "native_status" in available and hub_read in available:
            return result(host, "Hub có bộ đọc dành cho ứng dụng đã ghim.", guidance + rules,
                          skills=active_skills, tools=["native_status", hub_read, "read_report", *reviews])
        return result(host, "Chưa thấy bộ đọc tương ứng.",
                      "Kiểm tra danh mục công cụ của ứng dụng AI và phiên kết nối, rồi định tuyến lại.",
                      status="unavailable", provider="", skills=["live-" + host])

    if item:
        skills = ["vn-handover-audit", item.slug]
        action = "Đối chiếu nguồn, lần sửa và chuẩn hóa bản trích. " + item.inputs + " " + item.check
        if not snapshot and not _has(text, *PHRASES["bang_trich_xuat"]):
            return result(item.name, "Cần bản trích có thể kiểm tra.", action, status="needs_input",
                          skills=skills, tools=["onboarding_step"],
                          question="Bạn đã có bản trích nào và lần sửa nào cho phần " + item.title + "?")
        if item.name not in available:
            return result(item.name, "Thiếu công cụ chuyên môn trong phiên này.",
                          "Mở hướng dẫn và kiểm tra thủ công với người phụ trách.",
                          skills=skills, status="unavailable")
        return result(item.name, "Có bản trích để lập nháp và đối chiếu.", action,
                      skills=skills, tools=[item.name])
    if task:
        intent, needed, action = task
        source = _has(text, *PHRASES["csv"])
        skills = ["vn-handover-audit"]
        if intent == "ids":
            skills.append("ifc-ids-check")
        if not all(t in available for t in needed):
            return result(intent, "Hub chưa bật đủ công cụ cho nhiệm vụ này.",
                          "Kiểm tra cấu hình và thư viện của Hub. Không giả định đã xử lý dữ liệu.",
                          skills=skills, status="unavailable")
        if not source:
            return result(intent, "Đã rõ nhiệm vụ, còn thiếu nguồn đã xác minh.", action,
                          status="needs_input", skills=skills, tools=["onboarding_step"],
                          question="Bạn đã nhận được tài liệu hoặc bảng trích xuất nào và lần sửa nào?")
        return result(intent, "Có dấu hiệu về loại nguồn phù hợp. Cần đối chiếu mã dữ liệu trong dự án.",
                      action, skills=[*skills, "vn-first-assignment"], tools=[*needed, "read_report"])

    if positive is not None:
        return result("clarify", "Chưa rõ phần việc còn lại sau khi loại trừ.",
                      "Xác định sản phẩm trước khi chọn lệnh.", status="clarify",
                      provider="", question="Bạn muốn kiểm hồ sơ nào hoặc lập bảng gì?")
    if role == MODELER and "bim_modeler_step" in available:
        return result("handover", "Có quy trình chuyên biệt cho BIM Modeler.",
                      "Gọi bim_modeler_step với step=handover, evidence=[] và danh mục công cụ thực có.",
                      skills=["vn-handover-audit"], tools=["bim_modeler_step"])
    return result("handover", "Đã xác định vị trí, cần kiểm tra hồ sơ bàn giao.",
                  "Gọi onboarding_step với step=handover để nêu việc đầu tiên và hỏi về nguồn.",
                  tools=["onboarding_step"])
