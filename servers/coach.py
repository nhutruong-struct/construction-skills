"""Stateless onboarding. The host retains conversation state and interprets answers."""
from functools import lru_cache
import json
import re

from servers import professional, professional_cues
from servers.ledger import headers
from servers.trades import TRADES
from servers.routing import match
from servers.route_rules import RULES, CREWS, owner, appendix, entry_note
from servers.start import SKILLS, body, roles

FLOW = {
    "handover": "vn-role-start", "audit": "vn-handover-audit",
    "practice": "vn-first-assignment", "feedback": "vn-first-assignment",
    "draft": "vn-first-assignment", "verify": "vn-first-assignment",
    "handoff": "vn-shift-review", "readiness": "vn-role-readiness",
}
FIELD_ROLES = {
    "vn-site-manager", "vn-site-engineer", "vn-site-qa-qc", "vn-construction-surveyor",
    "vn-foreman", "vn-hse-engineer", "vn-mep-site-engineer", "vn-supervision-consultant",
    "vn-materials-technician", "vn-commissioning-engineer", "vn-fire-protection-engineer", "vn-facility-manager",
    "vn-site-storekeeper", "vn-survey-engineer", "vn-geotechnical-engineer",
}

DESIGN = {"vn-bim-specialist", "vn-shopdrawing-engineer", "vn-bim-modeler", "vn-bim-coordinator", "vn-bim-manager", "vn-architect",
          "vn-structural-engineer", "vn-mep-engineer", "vn-interior-designer",
          "vn-landscape-architect", "vn-quantity-surveyor"}
DRAFTING = DESIGN | {"vn-site-qa-qc", "vn-site-engineer", "vn-survey-engineer",
                      "vn-construction-surveyor"}
# The AI client sees the tools of its other MCP servers. Hub only knows its own tools.
DESKTOP = (
    ("live-revit", "RevitBridge", "revit_list_available_targets", "revit_read", DESIGN),
    ("live-autocad", "AutoCADBridge", "dwg_list_available_targets", "cad_read", DRAFTING),
    ("live-navisworks", None, None, "navis_read", DESIGN | {"vn-site-qa-qc", "vn-planning-engineer"}),
)


def desktop_guidance(role_id, available, selected, tools):
    enabled = available or ()
    if "mock_native_check" in enabled:
        return " Chỉ dùng dữ liệu giả trong mock_mode. Không kết nối ứng dụng thật."
    pinned = "native_status" in enabled
    direct, native = [], []
    for skill, server, discover, read, audience in DESKTOP:
        if role_id not in audience:
            continue
        if server:
            direct.append(f"{skill} với {server} ({discover})")
        if pinned and read in enabled:
            native.append(read)
            selected.append(skill)
        elif server and (not pinned or discover in enabled):
            # Recommend a guide, never advertise external calls as Hub tools.
            selected.append(skill)
    advice = ""
    if direct:
        advice += (" Khi được giao kiểm tra bản vẽ hoặc mô hình đang mở, ưu tiên " +
                   " hoặc ".join(direct) + ". Đây là tài liệu hướng dẫn. Kiểm tra công cụ thực có "
                   "trong ứng dụng AI, xác minh đúng PID và tài liệu trước khi đọc. Gọi trực tiếp "
                   "không nhập mã của Hub. Chức danh không cấp quyền sửa. Dừng khi bị từ chối "
                   "hoặc chưa rõ kết quả, không tự chuyển cầu nối.")
    if native:
        tools.extend(["native_status", *native])
        advice += (" Riêng khi dùng add-in của Hub, đọc native_status rồi dùng " +
                   " hoặc ".join(native) + " và read_report.")
    return advice


def read_profile(folder):
    """Validate role sources during compilation, before serving cached cards."""
    text = body(folder)
    week = folder / "references/first-week.md"
    if not week.is_file():
        raise ValueError(f"{folder.name}/references/first-week.md missing")
    lesson = week.read_text(encoding="utf-8")

    def required(value, label, source="SKILL.md"):
        if not value:
            raise ValueError(f"{folder.name}/{source} missing or invalid {label}")
        return value

    def field(label, document=text):
        values = re.findall(r"^" + re.escape(label) + r" (.+)$", document, re.M)
        source = "SKILL.md" if document is text else "references/first-week.md"
        return required(values[0].strip() if len(values) == 1 else "", label, source)

    parts = re.split(r"^## (.+)$", text, flags=re.M)
    sections = dict(zip(parts[1::2], parts[2::2]))
    if len(sections) != len(parts) // 2:
        raise ValueError(f"{folder.name}/SKILL.md duplicate heading")

    def section(label):
        return required(sections.get(label, "").strip(), "## " + label)

    exercise = section("Ca kiểm thử giả định")
    question, _, answer = exercise.partition("\n\n")
    required(question.startswith("> "), "> question")
    inputs = re.findall(r"^- (.+)$", section("Chọn hồ sơ theo yêu cầu"), re.M)
    return dict(
        title=field("#"),
        product=field("**Sản phẩm bàn giao** —"),
        assignment=field("**Đầu việc đầu tiên** —", lesson),
        mentor=field("**Hỏi người kèm** —", lesson),
        challenge=field("**Đổi tình huống** —", lesson),
        basis=section("Căn cứ thường phải có"),
        worked=section("Từ câu giao việc đến hồ sơ kiểm lại"),
        mapping=sections.get("Ánh xạ sang biểu mẫu dự án", "").strip(),
        inputs=required(inputs, "## Chọn hồ sơ theo yêu cầu · list"),
        steps=section("Thực hiện"),
        safeguards=section("Kiểm tra và chuyển giao"),
        exercise=required(question[2:].strip(), "> question"),
        answer=required(answer.strip(), "## Ca kiểm thử giả định · answer"),
        tools=json.loads((folder / "skill.json").read_text(encoding="utf-8"))["tools"])


@lru_cache(maxsize=128)
def profile(role):
    role = owner(role)
    if role not in roles():
        raise ValueError("UNKNOWN_ROLE")
    return read_profile(SKILLS / role)


def start(statement, available=None):
    decision = match(statement, with_crew=True)
    role = decision["role_id"]
    if role:
        return step(decision.get("crew", role), "handover", available)
    names = [profile(r)["title"] for r in decision["candidates"]]
    return {**decision, "step": "clarify", "role": "", "product": "",
            "message": " / ".join(names), "skills": ["vn-role-start"], "tools": [],
            "resource": "skill://vn-role-start/SKILL.md",
            "guide": "Hỏi đúng một câu phân biệt theo sản phẩm. Ghép câu trả lời với lời giới thiệu "
                     "rồi gọi lại onboarding_start. Không tự gán trách nhiệm hay quyền."}


def step(role_id, step, available=None):
    if step not in FLOW:
        raise ValueError("UNKNOWN_STEP")
    crew = role_id if role_id in CREWS else None
    role_id = owner(role_id)
    p = profile(role_id)
    inputs = "\n".join("• " + v for v in p["inputs"])
    reviewer = p["safeguards"]
    cards = {
        "handover": (
            f"Bắt đầu với {p['title']}. Việc đầu tiên là {p['assignment'][0].lower() + p['assignment'][1:]}\n"
            f"Trước hết, tìm bản đang dùng của “{p['inputs'][0]}”. "
            "Ghi mã, lần sửa và người bàn giao. Chưa có hồ sơ vẫn có thể làm thử.",
            "Bạn đã nhận được hồ sơ nào cho việc này, hay chưa được bàn giao?",
            "Chỉ giới thiệu việc đầu tiên và hỏi về bàn giao. Nếu người dùng đã trả lời, chuyển audit. "
            "Không yêu cầu họ chọn mã skill hoặc lặp lại chức danh."),
        "audit": (
            f"Đối chiếu những gì đã nhận với hồ sơ cần cho việc đang làm.\n{inputs}\n"
            f"Câu cần xác nhận với người hướng dẫn — {p['mentor']}",
            "Trong các nguồn đã có, bản nào được xác nhận còn hiệu lực cho đúng phạm vi?",
            "Lập bảng ngắn gồm đã nhận, cần xác minh, còn thiếu, đầu mối và việc làm được. "
            "Không có giấy tờ thì soạn lời xin hồ sơ và chuyển practice. Có trích đoạn đúng phạm vi, "
            "được phép sử dụng và cần làm ngay thì chuyển draft. Không nhập dữ liệu thật vào bài tập."),
        "practice": (
            "BÀI TẬP GIẢ ĐỊNH\n" + p["exercise"],
            "Bạn thử ghi một dòng kết quả và giải thích căn cứ được không?",
            "Giải nghĩa thuật ngữ, chỉ giao đề, chưa đưa đáp án. Khi người học đã thử, gọi feedback."),
        "feedback": (
            "Đối chiếu bài tập giả định\n" + p["answer"],
            p["challenge"],
            "So với bài làm, giải thích chỗ đúng và cần sửa. Đợi người học giải thích biến thể. "
            "Nếu còn nhầm thì hướng dẫn lại. Khi chuyển draft phải loại mọi số liệu giả."),
        "draft": (
            f"BẢN NHÁP CẦN KIỂM TRA\n{p['product']}\n{p['steps']}\n"
            "Mẫu sổ theo thứ tự cột\n" + " · ".join(headers(role_id)),
            "Bạn có thể cung cấp một dòng dữ liệu thật đã ẩn thông tin nhạy cảm và mã nguồn được phép dùng không?",
            "Làm từng bước, đợi phản hồi trước khi sang bước kế. Tạo một dòng nháp theo mẫu từ "
            "dữ kiện thật đã có, để trống phần thiếu, dẫn mã hồ sơ và đơn vị. Không tự ký, ghi, "
            "vận hành máy hoặc coi lời kể là xác nhận. Nếu chưa đủ nguồn thì quay lại audit. "
            "Khi xong bản nháp hãy gọi verify."),
        "verify": (
            "Kiểm tra trước khi chuyển bản nháp\n" + reviewer,
            "Người kiểm có thể tra ngược từng kết quả đến đúng hồ sơ và lần sửa chưa?",
            "Kiểm theo nhiệm vụ và nguồn, ghi rõ điểm chặn, sửa ở draft hoặc chuyển handoff. "
            "Vẫn bàn giao việc bị chặn với trạng thái chờ, không công nhận đã duyệt."),
        "handoff": (
            "Tách việc đã làm, đã kiểm và đang chờ. Ghi mã việc, nguồn, người nhận, hạn nếu có "
            "và điều kiện để đóng. Chuẩn bị một đoạn ngắn mang sang phiên AI mới.",
            "Việc nào cần người khác xác minh trước khi tiếp tục?",
            "Xuất sổ bàn giao và lời nhắc gồm vai trò, phạm vi, nguồn, việc còn chờ, người nhận và bước sau. "
            "Không tự gửi. Chỉ sang readiness khi có sản phẩm cùng phản hồi người kèm."),
        "readiness": (
            "Ôn lại cách chọn nguồn, làm đúng sản phẩm, xử lý thay đổi và bàn giao. "
            "Mỗi mục cần bằng chứng riêng. Thiếu phản hồi người kèm thì ghi CHỜ.",
            p["challenge"],
            "Đọc vn-role-readiness. Đề nghị người học giải thích và đối chiếu với phản hồi. "
            "Chỉ đề xuất phạm vi cần luyện tiếp, không quyết định thử việc hay quyền."),
    }
    message, question, guide = cards[step]
    if step in ("handover", "draft") and role_id in FIELD_ROLES:
        if role_id in {"vn-hse-engineer", "vn-facility-manager"}:
            caution = reviewer.split("\n\n", 1)[0]
        else:
            caution = ("Nếu có sự cố hoặc nguy hiểm đang diễn ra, báo ngay đầu mối khẩn cấp của dự án. "
                       "Bản nháp không cấp phép thi công hoặc vận hành thiết bị.")
        message = caution + "\n\n" + message
        guide = "Giữ lời nhắc an toàn khi hướng dẫn. " + guide
    skill = FLOW[step]
    selected = list(dict.fromkeys(["vn-role-start", role_id, *FLOW.values()]))
    tools = list(p["tools"])
    if step in {"practice", "feedback"}:
        # A role manifest also lists real project commands for the draft step.
        # Keep these out of the learner's isolated exercise, even for shared tools.
        excluded = {trade.name for trade in TRADES}
        if role_id == "vn-foreman":
            excluded.update(item["tool"] for item in CREWS.values())
        if role_id in RULES["positions"]:
            excluded.add(RULES["positions"][role_id]["tool"])
        job = professional_cues.assignment(crew or role_id)
        if job:
            excluded.add(job.tool)
        tools = [name for name in tools if name not in excluded]
    if role_id in {"vn-bim-coordinator", "vn-bim-modeler", "vn-bim-manager", "vn-site-qa-qc", "vn-bim-specialist"}:
        selected.append("ifc-ids-check")
        if "ifc_validate_ids" not in tools:
            tools.append("ifc_validate_ids")
    if step not in {"practice", "feedback"}:
        for name, task in professional.for_role(role_id).items():
            if available is None or name in available:
                selected.append(task.skill)
                tools.append(name)
        job = professional_cues.assignment(crew or role_id)
        if job and available and job.tool in available:
            selected.append(job.skill)
            tools.append(job.tool)
            if step in {"handover", "draft", "verify"}:
                guide += f" Khi cần {job.title.lower()}, dùng {job.tool}. " + professional_cues.guidance(job)
        guide += desktop_guidance(role_id, available, selected, tools)
        for trade in TRADES:
            if role_id in trade.roles and (available is None or trade.name in available):
                selected.append(trade.slug)
                tools.append(trade.name)
        if (role_id in {"vn-quantity-surveyor", "vn-site-qa-qc", "vn-planning-engineer",
                        "vn-site-engineer", "vn-site-manager", "vn-project-manager", "vn-bim-coordinator"}
                and (available is None or "wall_lot_review" in available)):
            selected.append("wall-lot-review")
            tools.append("wall_lot_review")
            if available and "revit_wall_lot_review" in available:
                tools.append("revit_wall_lot_review")
            if available and "revit_opening_lot_review" in available:
                tools.append("revit_opening_lot_review")
            if step in {"draft", "verify"}:
                guide += (" Khi các bộ phận cùng kiểm tra công tác xây tường, hãy đối chiếu phạm vi và ngày chốt của bốn nguồn "
                          "trước khi dùng wall_lot_review. Tách phần tạm tính khỏi việc chờ kiểm tra.")
        if (role_id in {"vn-quantity-surveyor", "vn-planning-engineer", "vn-bim-modeler",
                        "vn-bim-coordinator", "vn-structural-engineer", "vn-site-engineer"}
                and (available is None or "revit_concrete_review" in available)):
            selected.append("concrete-review")
            tools.append("revit_concrete_review")
            if step in {"draft", "verify"}:
                guide += (" Với BTCT, rà sáu mặt và vật liệu theo Mark trước khi tính cốp pha. "
                          "Đối chiếu mã WBS, đơn giá và tách thanh thép khỏi tạm tính.")
        if (role_id in {"vn-quantity-surveyor", "vn-bim-modeler", "vn-bim-coordinator",
                        "vn-structural-engineer", "vn-site-engineer", "vn-site-qa-qc"}
                and (available is None or "revit_bbs_review" in available)):
            selected.append("rebar-bbs")
            tools.append("revit_bbs_review")
            if step in {"draft", "verify"}:
                guide += (" Khi lập BBS, so đường tim và số thanh với Revit theo Mark. "
                          "Rà móc, nối chồng, bước làm tròn và quy cách cây trước khi chuyển QS.")
        if (role_id in {"vn-quantity-surveyor", "vn-site-storekeeper", "vn-site-engineer"}
                and (available is None or "bbs_stock_review" in available)):
            if "rebar-bbs" not in selected:
                selected.append("rebar-bbs")
            tools.append("bbs_stock_review")
            if step in {"draft", "verify"}:
                guide += (" Đối chiếu bảng thống kê cắt uốn thép (BBS) với các lô thép còn dùng được trong kho, ngày chốt tồn kho và bảng giá thép cây mua mới. "
                          "Kiểm tra tổng chiều dài các đoạn đã cắt, phần hao hụt và phần còn thừa. Không cập nhật sổ kho hoặc lập đơn mua hàng.")
        if ("bim_link_4d5d" in tools and step in {"draft", "verify"}
                and (available is None or "bim_link_4d5d" in available)):
            guide += (" Với 4D/5D hai lần sửa, dùng bim_link_4d5d khi đủ mô hình, lịch, BOQ, bảng phân bổ "
                      "và báo cáo đối chứng. Rà từng sai lệch khi complete=false.")
        if available and "work_route" in available:
            tools.append("work_route")
            if role_id == "vn-bim-modeler":
                tools.append("bim_modeler_step")
                guide += (" Dùng bim_modeler_step để rà các đầu vào theo bước, bắt đầu bằng handover. "
                          "Chỉ đánh dấu điều kiện đã có bằng chứng.")
            if step == "handover":
                tools.append("project_resume")
                guide += " Nếu tiếp tục ca trước, đọc project_resume rồi kiểm tra nguồn và lần sửa."
            if step == "handoff" and "project_checkpoint" in available:
                tools.extend(["project_resume", "project_checkpoint"])
                guide += " Chỉ lưu nếu được yêu cầu. Đọc version bằng project_resume trước khi gọi project_checkpoint."
    resource = f"skill://{skill}/SKILL.md"
    if crew:
        message = entry_note(crew) + "\n\n" + message
        resource = appendix(crew)
        if step not in {"practice", "feedback"} and CREWS[crew]["tool"]:
            selected.append(professional.get_task(CREWS[crew]["tool"], crew).skill)
            tools.append(CREWS[crew]["tool"])
    selected = list(dict.fromkeys(selected))
    tools = list(dict.fromkeys(tools))
    return {"status": "matched", "role_id": role_id, "role": p["title"], "candidates": [role_id],
            "skills": selected, "step": step, "product": p["product"], "message": message,
            "question": question, "guide": guide, "resource": resource,
            "tools": [t for t in tools if available is not None and t in available]}


def present(card):
    return "\n\n".join(part for part in (card["message"], card["question"]) if part)
