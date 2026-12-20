"""Public demonstration data. Only this build layer depends on the example runners."""
from base64 import b64encode
import json
from pathlib import Path

from servers import bim_modeler
from examples.trades.generate import samples
from examples.workbench.assurance import public as published_assurance
from examples.workbench.assignments import public as published_assignments
from examples.workbench.inbox import public as inbox_samples
from examples.workbench.evidence import public_cases as evidence_cases
from examples.workbench.trial import public_cases, public_variants
from examples.workbench.extended import public_cases as extended_cases
from examples.workbench.prepare import web_commands
from examples.field.navis_trial import public_navis
from examples.acceptance.roles import public_roles
from examples.acceptance.shifts import public_shifts
from examples.acceptance.projection import public_views
from examples.acceptance.ifc import public_ifc
from examples.acceptance.bcf_trial import public_bcf
from examples.handover.trial import public_handover
from examples.cde.trial import public_cde
from examples.link.trial import public_link
from examples.field.replay import public_field
from examples.field.regressions import report as regression_report
from examples.lots.generate import public_lots
from examples.lots.revit_trial import public_trial
from examples.lots.opening_trial import public_trials
from examples.lots.concrete_trial import public_concrete
from examples.lots.bbs_trial import public_bbs
from examples.lots.bbs_stock import public_stock, workbooks
from examples.lots.bbs_review import exercise

ROOT = Path(__file__).resolve().parents[1]


def demonstrations():
    checks = regression_report()
    missing = [key for key, row in checks.items() if not row["passed"]]
    if missing:
        raise ValueError("FAILED_RELEASE_CHECKS " + ", ".join(missing))
    navis = public_navis()
    bcf = public_bcf()
    bcf["text"] = json.dumps(bcf["receipt"], ensure_ascii=False, indent=2)
    bcf["views"] = public_views(bcf["receipt"])
    bcf["geometry"] = b64encode((ROOT / "examples/openbim/geometry.ifc").read_bytes()).decode("ascii")
    reviews = public_roles()
    acceptance = dict(handover=public_handover(), roles=reviews, shifts=public_shifts(reviews),
                      ifc=public_ifc(), bcf=bcf)
    bbs = public_bbs()
    bbs["qs"] = exercise(bbs)
    bbs["stock"] = public_stock()
    bbs["stockBooks"] = workbooks(bbs["stock"])
    return {"workbench": public_cases(),
            "assignments": published_assignments(), "assurance": published_assurance(),
            "evidenceCases": evidence_cases(), "inbox": inbox_samples(),
            "professionalProof": json.loads((ROOT/"examples/workbench/professional-results.json").read_bytes()),
            "workbenchCommands": web_commands(),
            "workbenchVariants": public_variants(), "extendedCases": extended_cases(),
            "reviewLabels": json.loads((ROOT / "templates/review-labels.json").read_text(encoding="utf-8")),
            "acceptance": acceptance, "bbs": bbs, "concrete": public_concrete(), "checks": checks, "lots": {**public_lots(), "revit": public_trial()}, "openings": public_trials(),
            "modeler": bim_modeler.workflow(), "field": public_field(), "navis": navis, "links": public_link(), "cde": public_cde(navis),
            "trades": [dict(code=t.code, title=t.title, slug=t.slug, role=t.roles[0], ask=t.ask,
                            inputs=t.inputs, check=t.check, case=case, filename=name,
                            data=b64encode(raw).decode("ascii"))
                       for t, case, name, raw in samples()]}
