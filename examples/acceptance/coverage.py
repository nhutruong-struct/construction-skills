"""Reconcile the current roster, crew logs and original evidence profiles."""
import argparse
import json
import re

from examples.acceptance.roles import public_roles, summarize
from examples.workbench import trial
from servers import catalog, coach, practice, professional
from servers.route_rules import CREWS, LEGACY, RULES
from servers.storage import check


def coverage():
    roster = public_roles()
    counts = summarize(roster)
    profiles = practice.evidence_profiles()
    samples = trial.role_cases()
    check(set(roster) == (profiles - LEGACY) | set(RULES["positions"]), "STALE_ROSTER")
    check(samples.keys() == set(roster) | LEGACY, "MISSING_CLI_SAMPLE")
    check(not set(roster).intersection(CREWS), "CREW_LISTED_AS_JOB")
    for key, item in samples.items():
        name = item["tool"]
        check(name in professional.for_role(key), "WRONG_REVIEW " + key)
        trial.sample(name, item)
    for key, row in CREWS.items():
        card = coach.start(row["label"])
        check(card["role_id"] == "vn-foreman" and card["resource"].endswith(f"/{key}.md"),
              "MISSING_CREW_LOG " + key)
    return dict(**counts, skills=len(catalog.build()["skills"]), crews=len(CREWS), checks=3*len(roster),
                profiles=len(profiles), samples=len(samples))


def update(text, stats):
    """Update live figures only. The archived R01–R36 results have a separate denominator."""
    r, c, s = stats["roles"], stats["crews"], stats["skills"]
    replacements = {
        r"\d{2,} vị trí(?! cũ)": f"{r} vị trí",
        r"\d{2,} nghề(?! thợ)": f"{r} nghề",
        r"\d+ hướng dẫn nghề": f"{r} hướng dẫn nghề",
        r"\d+ phụ lục tổ thợ": f"{c} phụ lục tổ thợ",
        r"\d+ skill tiếng Việt": f"{s} skill tiếng Việt",
        r"vị trí, \d+ skill": f"vị trí, {s} skill",
        r"Gói kiểm trước 1.0 có \d+ tệp": f"Gói kiểm trước 1.0 có {15 + 3*r} tệp",
        r"\d+ dòng sổ": f"{stats['cases']} dòng sổ",
        r"\d+ phép kiểm giao ca": f"{stats['checks']} phép kiểm giao ca",
        r"Biên bản \d+ phép kiểm": f"Biên bản {stats['checks']} phép kiểm",
        r"\d+ vị trí và \d+ biên bản": f"{r} vị trí và {stats['cases']} biên bản",
        r"Trong \d+ ca đủ hồ sơ": f"Trong {r} ca đủ hồ sơ",
        r"Trong \d+ ca chờ,": f"Trong {r} ca chờ,",
        r"trên \d+ thẻ": f"trên {stats['steps_checked']} thẻ",
        r"\d+ gói theo 5 nhóm": f"{r} gói theo 5 nhóm",
        r"\d+ mẫu đạt và chờ": f"{stats['cases']} mẫu đạt và chờ",
        r"\d+ (job )?roles\b": rf"{r} \g<1>roles",
        r'id="totalRoles">\d+': f'id="totalRoles">{r}',
        r'id="totalSkills">\d+': f'id="totalSkills">{s}',
    }
    for pattern, new in replacements.items():
        text = re.sub(r"(?<![\d.])" + pattern, new, text)
    return text


def publish(stats, refresh):
    for name in ("README.md", "ROADMAP.md", "HANDOFF.md", "docs/MASTER-BLUEPRINT.md",
                 "docs/acceptance.md", "docs/acceptance-35.md", "docs/workbench.md",
                 "docs/professional-acceptance.md", "docs/release.md", "docs/vi-roles.md", "templates/guide.html.in",
                 "templates/en-workbench.json", "templates/en-markup.json"):
        path = catalog.ROOT / name
        old = path.read_text("utf8")
        # Keep historical milestones intact, including counts recorded at the time.
        marker = {"ROADMAP.md": "<!-- /VERSIONS -->", "HANDOFF.md": "<!-- /CURRENT -->"}.get(name)
        head, sep, tail = old.partition(marker) if marker else (old, "", "")
        new = update(head, stats) + sep + tail
        if new != old:
            check(refresh, "STALE_COVERAGE " + name)
            path.write_text(new, encoding="utf8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    stats = coverage()
    publish(stats, args.refresh)
    print(json.dumps(stats))
