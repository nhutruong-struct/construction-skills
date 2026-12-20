"""Synthetic source extracts with independently calculated acceptance values."""


def _record(ref, scope, *, revision="R02", date="2026-07-24", locator="Dòng 1", **attrs):
    return dict(project="DEMO-CS", ref=ref, revision=revision, date=date, locator=locator, **scope, **attrs)


def _header(ref, scope, **attrs):
    return _record(ref, scope, profile="commercial-v1", as_of="2026-07-24T17:00:00+07:00", **attrs)


def _case(key, source, **expected):
    return dict(args=dict(source_id=key), assets={key: source}, expect=expected)


PIPE = dict(item_code="DN100", spec="Ống thép DN100 SCH40", area="T08", unit="m")
PRICE = dict(currency="VND", tax_basis="before_tax")
WORK = dict(contract="HD-15", boq="BT-S04", area="T04-A/B4", unit="m3", drawing_id="S04")
PERIOD = dict(previous_period="K4", period="K5")


def _tender():
    scope = dict(**PIPE, package="XL-03", requirement="BOQ-12")
    source = _header("DT-01", scope,
                     invitation=_record("HSMT-03", scope, date="2026-07-03", revision="R01", quantity=240),
                     addendum=_record("PL-02", scope, replaces="HSMT-03", previous_revision="R01", quantity=265,
                                      deadline="2026-07-30T10:00:00+07:00"),
                     proof=_record("HS-08", scope, applies_to="R02", locator="Trang 8"),
                     rate=_record("DG-12", scope, **PRICE, applies_to="R02", unit_price_vnd=380000),
                     boq=_record("TH-02", scope, **PRICE, quantity=265, amount_vnd=100700000),
                     bid=_record("DDT-01", scope, **PRICE, revision="R01", quantity=240, amount_vnd=91200000))
    return _case("demo-tender", source, difference_vnd=9500000, revised_vnd=100700000, mismatched_forms=1)


def _procurement():
    def delivery(batch, arrival, quantity, received):
        return _record("PO-77/" + batch, PIPE, po="PO-77", line_id="01", batch_id=batch, arrival=arrival,
                       confirmed=True, allocated=True, on_hold=False, quantity=quantity, received=received)

    def quote(vendor, rate, included, freight):
        return _record("BG-" + vendor, PIPE, **PRICE, vendor=vendor, unit_price_vnd=rate,
                       freight_included=included, freight_vnd=freight, pack=6,
                       order_by="2026-07-26", arrival="2026-07-29")

    source = _header("MH-08", PIPE,
                     demand=_record("YC-08", PIPE, quantity=1000, need_by="2026-07-30"),
                     reserve=_record("DT-08", PIPE, quantity=0, approved=True),
                     stock=[_record("TK-08", PIPE, lot_id="LO-11", quantity=220, held=10, reserved=30, available=180)],
                     deliveries=[delivery("D1", "2026-07-27", 250, 30), delivery("D2", "2026-08-05", 100, 0)],
                     quotes=[quote("A", 42000, False, 900000), quote("B", 43000, True, 0)])
    return _case("demo-procurement", source, required=600, lowest_vendor="B", lowest_vnd=25800000,
                 difference_vnd=300000, late=100)


def _qs():
    scope = dict(**WORK, drawing_revision="R02")
    return _header("QS-05", WORK, **PERIOD,
                   measurement=_record("QT-01", scope, method="slab_less_openings", confirmed=True),
                   drawing=_record("BV-04", scope, gross_m2=420, openings_m2=20, thickness_mm=150),
                   previous=_record("KL-04", scope, period="K4", date="2026-06-30", cumulative=40),
                   current=_record("KL-05", scope, period="K5", cumulative=56),
                   records=[_record("BB-11", scope, period="K5", date="2026-07-11", accepted=True, quantity=10),
                            _record("BB-14", scope, period="K5", date="2026-07-22", accepted=True, quantity=6)])


def _contract():
    scope = dict(contract="HD-15", clause_revision="R02", **PRICE)
    this = dict(**scope, period="K5")
    source = _header("DH-05", WORK, **PERIOD, drawing_revision="R02", qs=_qs(),
                     rate=_record("DG-15", WORK, **PRICE, clause_revision="R02", unit_price_vnd=2000000),
                     previous=_record("XN-04", scope, period="K4", date="2026-06-30", certified_vnd=1900000000),
                     current=_record("XN-05", this, certified_vnd=2400000000, other_work_vnd=468000000, qs_ref="QS-05"),
                     deductions=_record("GT-05", this, recovery_vnd=60000000, retention_vnd=25000000),
                     adjustments=[],
                     receipts=[_record("PT-05", this, amount_vnd=200000000, confirmed=True)],
                     events=[_record("CT-09", this, event_id="PS-09", instruction="CT-09", amount_vnd=80000000,
                                     approved=False, included=False, notice_due="2026-07-27", notice_basis="PL-01, mục 3")])
    return _case("demo-contract", source, change_vnd=500000000, proposal_vnd=415000000, pending_vnd=80000000,
                 received_vnd=200000000)


def _advance():
    scope = dict(advance_id="TU-08", cost_code="VT-04", party="NV-09", period="K5")
    ledger = dict(**scope, currency="VND")
    source = _header("SO-08", scope, opening=_record("DK-08", ledger, date="2026-07-01", balance_vnd=0),
                     receivable=_record("CN-08", ledger, balance_vnd=5000000),
                     vouchers=[
                         _record("PC-08", ledger, kind="issued", confirmed=True, amount_vnd=30000000),
                         _record("HD-08", ledger, kind="expense", confirmed=True, amount_vnd=21000000,
                                 seller_tax_id="MST-DEMO", invoice_series="KY-A", invoice_no="00015"),
                         _record("PT-08", ledger, kind="returned", confirmed=True, amount_vnd=4000000),
                         _record("BK-08", ledger, kind="expense", confirmed=False, amount_vnd=3000000)])
    return _case("demo-advance", source, balance_vnd=5000000, pending_vnd=3000000, unexplained_vnd=2000000)


def cases():
    return {"tender_addendum_review": _tender(),
            "procurement_delivery_review": _procurement(),
            "qs_period_review": _case("demo-qs-period", _qs(), design=60, accepted=16, design_difference=4),
            "contract_period_review": _contract(),
            "site_advance_review": _advance()}
