"""Assemble an offline coaching note from one role and one onboarding stage."""
import argparse
from pathlib import Path
import re
import sys

SKILLS = Path(__file__).resolve().parents[1] / "skills"
STAGES = {
    "start": "vn-role-start",
    "handover": "vn-handover-audit",
    "practice": "vn-first-assignment",
    "review": "vn-shift-review",
    "readiness": "vn-role-readiness",
}


def roles():
    return sorted(path.name for path in SKILLS.glob("vn-*")
                  if (path / "references/first-week.md").is_file()
                  if re.fullmatch(r"vn-[a-z0-9-]+", path.name))


def body(folder):
    text = (folder / "SKILL.md").read_text(encoding="utf-8")
    return text.split("\n---\n", 1)[1]


def portable(text):
    return re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)


def learner_text(text, *, practice=False):
    """Keep the worked answer on the feedback card, away from the starter notes."""
    body_text, marker, exercise = text.partition("## Ca kiểm thử giả định")
    if not marker:
        return text
    # The reproducible professional review contains the worked values and
    # local CLI commands. A portable starter note must disclose neither.
    body_text = body_text.partition("## Từ câu giao việc đến hồ sơ kiểm lại")[0]
    if not practice:
        return body_text.rstrip()
    question, separator, answer = exercise.strip().partition("\n\n")
    if not separator or not answer.strip() or not question.startswith("> "):
        raise ValueError("Invalid practice structure")
    return (body_text.rstrip() + "\n\n" + marker + "\n\n" + question +
            "\n\nGhi bài làm và căn cứ trước khi xem bước đối chiếu mẫu trong sổ tay.")


def build(role, stage):
    if role not in roles() or stage not in STAGES:
        raise ValueError("Unknown role or stage")
    folder = SKILLS / role
    coach = SKILLS / STAGES[stage]
    lesson = (folder / "references/first-week.md").read_text(encoding="utf-8")
    # The first-week lesson repeats the question and points at the worked answer.
    # Include the exercise just once, and only in a practice note.
    lesson = re.sub(r"(?ms)(^## Ngày 2–3[^\n]+\n).*?(?=^## Ngày 4–7)",
                    r"\1\nDùng bài giả định ở bước làm thử. Ghi nguồn, cách kiểm và người nhận. "
                    "Tách dữ liệu giả khỏi bản nháp công việc thật.\n\n", lesson)
    sections = [
        f"# Kèm nhận việc · {role} · {STAGES[stage]}",
        "Hãy hướng dẫn tôi bằng tiếng Việt theo bước đã chọn. Hỏi ngắn về việc "
        "cần bàn giao, bỏ qua thông tin đã biết. Chỉ làm một bước mỗi lượt. "
        "Giải thích thuật ngữ trước khi dùng. Với bài tập, đưa đề và đợi tôi thử "
        "trước khi tiết lộ đáp án. Dữ liệu giả chỉ dùng luyện tập. Khi thiếu hồ sơ "
        "thật hãy nêu chỗ còn trống. Chỉ lập bản nháp, không gửi, không ký hoặc sửa nguồn. "
        "Dùng nội dung dưới đây ngay trong chat, không giả định có công cụ hoặc quyền đọc tệp.",
        portable(body(coach)), portable(lesson), portable(learner_text(body(folder), practice=stage == "practice")),
    ]
    for source in (folder, coach):
        fields = (source / "templates/ledger.csv").read_text(encoding="utf-8-sig")
        sections.append(f"## Mẫu của {source.name}\n\n```csv\n{fields.strip()}\n```")
    return "\n\n".join(s.strip() for s in sections) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", nargs="?", help="Tên nghề tự nhiên hoặc mã vn-…")
    parser.add_argument("--stage", choices=STAGES, default="start")
    parser.add_argument("--step", help="handover, audit, practice, feedback, draft, verify, handoff, readiness")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if not args.role:
        for role in roles():
            print(role, "·", body(SKILLS / role).strip().splitlines()[0].removeprefix("# "))
        return
    if args.role in roles() and args.step is None:
        print(build(args.role, args.stage), end="")
        return
    from servers import coach
    card = coach.start(args.role)
    if args.step and args.step not in coach.FLOW:
        parser.error("Invalid step")
    if card["role_id"] and (args.step or args.stage != "start"):
        key = args.step or {"handover": "audit", "review": "handoff"}.get(args.stage, args.stage)
        card = coach.step(card["role_id"], key)
    print(coach.present(card))


if __name__ == "__main__":
    main()
