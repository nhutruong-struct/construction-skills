"""W30 checkpoint and W31 ledger. The examples don't call the reconciliation worker."""
from copy import deepcopy

from examples.workbench import pc


def sources(history="delta"):
    old = pc.sources()
    day = "2026-07-27"
    scope = dict(pc.SCOPE, revision="R04", period_start=day, as_of=day)
    task = dict(old["pc-tasks"]["rows"][0], BOQ="W01", Unit="m²", Approved=1000,
                CalendarUID="CAL01", CalendarRevision="V1")
    tables = dict(
        periods=[dict(pc.SCOPE, id="W30", history="full", checkpoint="CHOT-30"),
                 dict(scope, id="W31", history=history, previous="CHOT-30", previous_revision="R03")],
        tasks=[dict(task, id="WK30", period="W30", export="R03", planned=650, actual=600,
                    accepted=540, rework=0),
               dict(task, id="WK31", period="W31", export="R04")],
        uid_map=[dict(id="M01", from_uid="001", to_uid="001", from_export="R03",
                      to_export="R04", confirmed_by="KS-01")],
        hours=[dict(old["pc-hours"]["rows"][0], id="H27", period="W31", export="R04",
                    Day=day, AssignmentUID="A27", ActualHours=80, Capacity=12, HourUnit="h")],
    )
    for name, packet, change in (("plan", "pc-plan", {"Planned": 130}),
                                 ("diary", "pc-diary", {"Ticket": "T27", "Gross": 100}),
                                 ("acceptance", "pc-qa", {"Record": "BB27", "Accepted": 90})):
        values = old[packet]["rows"]
        tables[name] = [dict(row, id="P"+row["Day"][-2:], period="W30", export="R03") for row in values]
        if history == "full":
            tables[name].extend(dict(row, id="Q"+row["Day"][-2:], period="W31", export="R04")
                                for row in values)
        tables[name].append(dict(values[0], id="Q27", period="W31", export="R04", Day=day, **change))
    return tables


def corrected(history="delta"):
    tables = sources(history)
    rows = tables["diary"]
    if history == "delta":
        rows.append(dict(rows[4], id="Q24", period="W31", export="R04"))
    ticket = next(row for row in rows if row["id"] == "Q24")
    ticket.update(Revision="B", Gross=115, replaces="T24@A", confirmed_by="BB-DC24")
    return tables


def cases():
    revised = corrected()
    invalid = deepcopy(revised)
    invalid["diary"][-1]["replaces"] = "T23@A"
    return {"R18": dict(
        key="T24",
        fault="Phiếu T24 lần B dẫn nhầm phiếu T23 lần A. Giữ riêng T27 và BB27.",
        request="Kỹ sư tiến độ và QS đối chiếu căn cứ sửa T24 với sổ đã chốt W30.",
        change="Nối T24 lần B với T24 lần A theo BB-DC24. Giảm hồi tố 5 m², giữ nguyên nghiệm thu.",
        base=(sources(), {"summary.planned": 780, "summary.actual": 700, "summary.accepted": 630,
                         "summary.pending": 70, "summary.remaining": 300, "summary.required_hours": 240}),
        invalid=(invalid, {"summary.actual": None, "summary.remaining": None, "summary.period_actual": 100,
                           "summary.period_accepted": 90}),
        revised=(revised, {"summary.opening_actual": 600, "summary.actual_adjustment": -5,
                           "summary.actual": 695, "summary.accepted": 630, "summary.pending": 65,
                           "summary.remaining": 305, "summary.required_hours": 244}))}
