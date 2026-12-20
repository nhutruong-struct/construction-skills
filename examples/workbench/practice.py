"""Synthetic exercises for individual assignments. No discovery of user files."""
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256

from servers import practice
from servers.storage import encode, check

STATES = ("base", "invalid", "revised")


@lru_cache(maxsize=1)
def _exercises():
    from examples.workbench import (period_controls, period_management, equipment_loads, airflow_review,
                                    print_coordination, field_records, trade_quantities, trade_trace,
                                    supply_dates, quantity_revisions, payment_evidence, survey_epochs,
                                    ground_references, room_openings, delivery_versions,
                                    permit_operations, asset_requirements)
    loaded = {}
    for suite in (period_controls, period_management, equipment_loads, airflow_review, print_coordination,
                  field_records, trade_quantities, trade_trace, supply_dates, quantity_revisions,
                  payment_evidence, survey_epochs, ground_references, room_openings, delivery_versions,
                  permit_operations, asset_requirements):
        examples = suite.cases()
        check(not set(loaded).intersection(examples), "REPEATED_ASSIGNMENT_CODE")
        loaded.update(examples)
    check(set(loaded) == {x.code for x in practice.directory().values()}, "INCOMPLETE_ASSIGNMENT_SAMPLES")
    return loaded


def exercises():
    return deepcopy(_exercises())


def jobs():
    return {x.code: x for x in practice.directory().values()}


def case(code, stage="base"):
    """Return an isolated, JSON-only sample in the same format as trial.cases."""
    job = jobs()[code]
    spec = _exercises()[code]
    tables, expected = deepcopy(spec[stage])
    check(isinstance(expected, dict) and expected, "NO_ASSIGNMENT_ASSERTIONS")
    revision = dict(zip(STATES, "ABC"))[stage]
    # Do not give a new revision to sources that did not change.
    header = dict(profile=job.profile, role_id=job.role_id, project="DEMO", scope="B",
                  as_of="2026-07-31", revision=revision, mode="sample", sources={})
    prefix = "demo-" + code.lower()
    manifest = prefix + "-" + revision
    assets = {manifest: header}
    for name, rows in sorted(tables.items()):
        first = next(i for i, kind in enumerate(STATES) if spec[kind][0].get(name) == rows)
        source_revision = "ABC"[first]
        key = prefix + "-" + name + "-" + source_revision
        source = dict(project=header["project"], scope=header["scope"], revision=source_revision,
                      table=name, rows=rows)
        assets[key] = source
        header["sources"][name] = dict(asset_id=key, revision=source_revision, authorized=True,
                                       sha256=sha256(encode(source)).hexdigest())
    metrics = {k[8:]: v for k, v in expected.items() if k.startswith("summary.") and k.count(".") == 1}
    return dict(tool=job.tool, args=dict(source_id=manifest), assets=assets, expect=metrics)


def cases():
    """New tool names only. Extensions keep the earlier primary sample."""
    return {job.tool: {k: v for k, v in case(code).items() if k != "tool"}
            for code, job in jobs().items() if job.new}
