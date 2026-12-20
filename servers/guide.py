"""Build the offline Vietnamese guide from the published skill folders."""
from base64 import b64encode
import json
from pathlib import Path
import re

from servers.version import VERSION
from servers.start import roles, STAGES, SKILLS, build, body, learner_text
from servers.routing import lexicon
from servers.route_rules import CREWS, RULES
from servers.coach import FLOW, step
from servers.bundle import build_bundle, chat_note
from servers.onboarding_schema import onboarding
from servers.native_schema import ALIASES, NAMES
from servers.ledger import headers
from servers import workflow
from servers.catalog import read_tools
from publish.library import demonstrations

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "index.html"
GROUPS = {"management": "Quản lý và điều hành", "design": "Thiết kế và tư vấn",
          "site": "Thi công và hiện trường", "commercial": "Kinh tế và đấu thầu",
          "support": "Vận hành và hỗ trợ"}


def public_library():
    # Explicit list. Never publish local notes, credentials or the project's data directory.
    pages = ["README.md", "CONTRIBUTING.md", "SECURITY.md", "LICENSE",
             "docs/onboarding.md", "docs/vi-roles.md", "docs/MASTER-BLUEPRINT.md", "docs/trades.md",
             "docs/mcp-wire.md", "docs/file-workers.md", "docs/openbim.md",
             "docs/tables.md", "docs/native-bridges.md", "examples/openbim/README.md",
             "docs/phase2.md", "native/Revit/README.md", "native/AutoCAD/README.md",
             "native/Navisworks/README.md", "docs/project-memory.md", "docs/work-router.md",
             "docs/bim-modeler.md", "skills/live-autocad/references/layer-review.md",
             "skills/live-revit/references/parameter-review.md", "docs/field.md", "docs/verify-cad.md",
             "docs/verify-revit.md", "docs/verify-navis.md", "docs/wall-lot.md", "docs/revit-lot.md",
             "docs/revit-openings.md", "docs/revit-concrete.md", "docs/revit-bbs.md", "docs/bbs-handover.md",
             "docs/release.md", "docs/bbs-stock.md", "docs/navis-trial.md", "docs/link-4d5d.md", "docs/cde-snapshot.md",
             "docs/handover.md", "docs/dependencies.md", "docs/setup.md", "docs/acceptance.md",
             "docs/professional-acceptance.md", "docs/workbench.md",
             "docs/acceptance-35.md", "docs/handoff-periods.md", "docs/handoff-scope.md", "docs/handoff-delivery.md",
             "docs/delivery-versions.md", "docs/permit-operations.md", "docs/asset-requirements.md", "docs/delivery-chain.md",
             "docs/survey-epochs.md", "docs/ground-references.md", "docs/room-openings.md", "docs/survey-chain.md",
             "docs/supply-dates.md", "docs/quantity-revisions.md", "docs/payment-evidence.md", "docs/supply-chain.md",
             "docs/field-records.md", "docs/trade-quantities.md", "docs/trade-trace.md", "docs/shift-chain.md",
             "docs/airflow-review.md", "docs/equipment-loads.md", "docs/print-coordination.md", "docs/design-chain.md",
             "docs/assignments.md", "docs/period-management.md", "docs/period-controls.md", "docs/period-chain.md",
             "docs/workbench-manifest.md", "docs/standards-matrix.md", "docs/assignment-routing.md",
             "docs/evidence.md", "docs/evidence-design.md", "docs/evidence-period.md", "docs/evidence-field.md",
             "docs/operations-inputs.md", "docs/advisory-inputs.md", "docs/delivery-inputs.md",
             "docs/coordination-inputs.md", "docs/workbench-input.md", "docs/design-inputs.md",
             "docs/schedule-options.md", "docs/management-inputs.md", "docs/commercial-inputs.md",
             "docs/trade-shift-inputs.md", "docs/shift-inputs.md", "docs/pc-inputs.md", "docs/csi-inputs.md",
             "docs/package-inputs.md"]
    texts = {key: (ROOT / key).read_text(encoding="utf-8-sig") for key in pages}
    skills = {}
    for path in sorted(SKILLS.glob("*/SKILL.md")):
        folder = path.parent
        manifest = json.loads((folder / "skill.json").read_text(encoding="utf-8"))
        skills[folder.name] = {"text": learner_text(body(folder), practice=True).strip(), "manifest": manifest}
    tools = list(read_tools().values())
    for entry in tools:
        if entry["name"] in ALIASES:
            entry["description"] = ALIASES[entry["name"]][1]
    for tool in onboarding():
        tools.append({**tool, "domain": "onboarding", "phase": 1, "effect": "read", "strict": True})
    for spec in workflow.specs("plan_and_approve"):
        effect = "journal" if spec["name"] == "project_checkpoint" else "read"
        tools.append({**spec, "domain": "workflow", "phase": 2.5, "effect": effect, "strict": True})
    return {"docs": texts, "skills": skills, "tools": tools, "live": sorted(NAMES), **demonstrations(),
            "zip": b64encode(build_bundle()).decode("ascii"), "note": chat_note()}



def _review_files(data):
    """Serialize once with the same number representation and key order as the CLI.

    Re-serializing JS numbers turns 1.0 into 1. Equal numeric values can still
    describe different bytes in a referenced source table.
    """
    from servers.storage import encode
    files = {}

    def add(key, item):
        if key in files:
            raise ValueError("DUPLICATE_DOWNLOAD " + key)
        files[key] = {part: encode(item[part]).decode("utf8") for part in ("packet", "result")}

    for item in (*data["workbench"], *data["extendedCases"], *data["workbenchVariants"].values()):
        add(item["role"] or item["name"], item)
    for item in data["evidenceCases"]:
        add(item["code"], item)
    for i, item in enumerate(data.get("inbox", {}).get("matrix", [])):
        add(f"standards-{i}", item)
    for job in data.get("assignments", []):
        for stage in job["stages"]:
            add(job["code"] + "-" + stage["id"], stage)
    return files


def render():
    data = {}
    for role in roles():
        folder = SKILLS / role
        doc = (folder / "SKILL.md").read_text(encoding="utf-8")
        group = re.search(r"role-group: ([a-z-]+)", doc)[1]
        title = body(folder).strip().splitlines()[0][2:]
        task = (folder / "references/first-week.md").read_text(encoding="utf-8").splitlines()[2]
        data[role] = {
            "name": title, "group": GROUPS.get(group, group),
            "task": task.split("— ", 1)[1],
            "cards": {key: step(role, key) for key in FLOW},
            "product": re.search(r"\*\*Sản phẩm bàn giao\*\* — (.*)", doc)[1],
            "fields": headers(role),
            "csv": (folder / "templates/ledger.csv").read_text(encoding="utf-8-sig"),
            "notes": {key: build(role, key) for key in STAGES},
        }
    stages = {key: (SKILLS / value / "templates/ledger.csv").read_text(encoding="utf-8-sig")
              for key, value in STAGES.items()}
    page = (ROOT / "templates/guide.html.in").read_text(encoding="utf-8")
    page = page.replace("{{RELEASE_VERSION}}", VERSION)
    # Bundle the locally maintained interface. Opening the result needs no server.
    for token, filename in (("<!--GUIDE_STYLE-->", "guide.css"), ("<!--GUIDE_NAV-->", "guide.js"),
                            ("<!--ASSIGNMENTS-->", "assignments.js"), ("<!--ASSURANCE-->", "assurance.js"),
                            ("<!--WORKBENCH-->", "workbench.js"), ("<!--WORKBENCH_STYLE-->", "workbench.css"),
                            ("<!--PREFERENCES_CSS-->", "preferences.css"), ("<!--GUIDE_I18N-->", "guide-i18n.js")):
        page = page.replace(token, (ROOT / "templates" / filename).read_text(encoding="utf-8"))
    # Preserve the Vietnamese catalog and all evidence files exactly. Keep the
    # display translations separate and embed only the approved local resources.
    english = {}
    for group in ("practice", "roles", "markup", "interface", "workbench",
                  "qa-field", "qa-business", "qa-design"):
        path = ROOT / "templates" / f"en-{group}.json"
        english.update(json.loads(path.read_text(encoding="utf-8").replace("{{RELEASE_VERSION}}", VERSION)))
    library = json.loads((ROOT / "templates/en-library.json").read_text(encoding="utf-8"))
    crews = {}
    for key, crew in CREWS.items():
        title = crew["label"]
        english[title] = crew["en"]
        english["Đội trưởng · " + title] = "Foreman · " + crew["en"]
        root = SKILLS / "vn-foreman"
        crews[key] = dict(name="Đội trưởng · " + title, label=title, tool=crew["tool"],
                          skills=step(key, "draft")["skills"], fields=headers(key), csv=(root / f"templates/{key}.csv").read_text("utf-8-sig"),
                          text=(root / f"references/crews/{key}.md").read_text("utf8"))
    translations = {"strings": english, "library": library}
    page = page.replace("<!--ENGLISH-->", json.dumps(translations, ensure_ascii=False).replace("<", r"\u003c"))
    for token, filename in (("{{HERO_PNG}}", "construction-hero-v2.png"),
                            ("{{CAD_ART_PNG}}", "cad-illustration.png")):
        image = (ROOT / "templates" / filename).read_bytes()
        page = page.replace(token, b64encode(image).decode("ascii"))
    for year in (2024, 2025):
        preview = (ROOT / f"templates/autocad-{year}.png").read_bytes()
        page = page.replace("{{CAD" + str(year) + "_PREVIEW}}", b64encode(preview).decode("ascii"))
    # Keep untrusted package text in JSON and out of the HTML parser.
    published = public_library()
    payload = json.dumps({"roles": data, "crews": crews, "positions": RULES["positions"], "stages": stages, "modules": STAGES, "flow": FLOW,
                          "routing": lexicon(), "reviewFiles": _review_files(published),
                          **published}, ensure_ascii=False, separators=(",", ":"))
    return page.replace("<!--CATALOG-->", payload.replace("<", r"\u003c"))


if __name__ == "__main__":
    OUT.write_text(render(), encoding="utf-8", newline="\n")
