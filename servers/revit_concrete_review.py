"""Reconcile single-material rectangular Revit solids and individually observed straight bars."""
from decimal import Decimal, localcontext

from servers import concrete_geometry, concrete_pricing, concrete_steel, read_concrete
from servers.onboarding_schema import obj, pick, string, tool
from servers.storage import check

NAME = "revit_concrete_review"
KINDS = {"-2001300": "footing", "-2001330": "column", "-2001320": "beam", "-2000032": "slab"}
SAFE_VND = 2**53 - 1


def _array(item, maximum, minimum=0):
    return dict(type="array", items=item, minItems=minimum, maxItems=maximum)


def definition():
    code = dict(string(48), pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*(?![\s\S])")
    uid = dict(string(19), pattern=r"^[1-9][0-9]{0,18}(?![\s\S])")
    day = dict(string(10), format="date")
    q = dict(string(25), pattern=r"^(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?(?![\s\S])")
    point = _array(dict(type="integer", minimum=-100_000_000, maximum=100_000_000), 3, 3)
    faces = _array(_array(point, 4, 4), 6, 6)
    rate = dict(type="integer", minimum=1, maximum=10**10)
    cost = dict(type="integer", minimum=0, maximum=SAFE_VND)
    common = dict(element_id=uid, mark=code, level=uid, kind=pick(*KINDS.values()))
    member = obj(**common, type_id=uid, category=pick(*KINDS), faces=faces,
                 volume_m3=q, solid_m3=q, concrete_m3=q)
    plan = dict(mark=code, wbs=code, boq=code, finish=day, concrete_rate=rate, formwork_rate=rate)
    bar = dict(element_id=uid, host_id=uid, start_mm=point, end_mm=point, diameter_mm=q, length_mm=q)
    context = dict(document=code, revision=code, as_of=day,
                   baseline_revision={"anyOf": [code, {"type": "null"}]})
    inputs = obj(**context, members=_array(member, 64, 1), bars=_array(obj(**bar), 256),
                 plan=_array(obj(**plan), 64, 1),
                 baseline=_array(obj(mark=code, concrete_m3=q, formwork_m2=q), 64))
    outputs = obj(
        **context, status=pick("review_required"), write_allowed={"type": "boolean", "const": False},
        rows=_array(obj(**common, concrete_m3=q, gross_formwork_m2=q, contact_m2=q, formwork_m2=q), 64, 1),
        contacts=_array(obj(a=code, b=code, area_m2=q), 2016),
        items=_array(obj(**plan, delay_days={"type": "integer", "minimum": 0},
                         concrete_vnd=cost, formwork_vnd=cost, total_vnd=cost), 64, 1),
        changes=_array(obj(mark=code, change=pick("added", "removed", "changed", "unchanged"),
                           delta_m3=string(64), delta_m2=string(64)), 128),
        bars=_array(obj(**bar, mark=code, mass_kg=string(64)), 256),
        total_length_mm=string(64), total_mass_kg=string(64), steel_in_price=pick("excluded"),
        concrete_m3=q, formwork_m2=q, total_vnd=cost)
    spec = tool(NAME,
                "Đo bóc khối lượng bê tông, cốp pha và thống kê cốt thép thanh thẳng từ dữ liệu trích xuất Revit cho móng, cột, dầm, sàn. "
                "Read-only RC takeoff from six ordered rectangular face loops in shared XYZ mm, Level IDs, "
                "solid, concrete material and scheduled volumes in m3. Supply observed single bars only, "
                "one open plan line per mark and optional earlier net quantities from this document. "
                "Reconcile contacts, compare revisions and price concrete and formwork only. "
                "No model access, engineering approval or inference of missing steel.", inputs, outputs)
    return dict(spec, phase=1, effect="read", domain="qto", strict=True)


def _members(args):
    members, categories = [], {}
    levels = {r["level"] for r in args["members"]}
    instances = {r["element_id"] for r in args["members"] + args["bars"]}
    for row in args["members"]:
        key = row["type_id"]
        check(int(key) < 2**63 and int(row["level"]) < 2**63, "CONCRETE_INVALID_SOURCE_ID")
        check(KINDS.get(row["category"]) == row["kind"] == categories.setdefault(key, row["kind"]),
              "CONCRETE_CATEGORY_MISMATCH")
        member = read_concrete.extract({k: row[k] for k in (
            "element_id", "mark", "kind", "level", "volume_m3", "faces")})
        check(row["solid_m3"] == row["volume_m3"] == row["concrete_m3"],
              "CONCRETE_MATERIAL_MISMATCH")
        members.append(member)
    check(not (levels & categories.keys() or instances & (levels | categories.keys())),
          "CONCRETE_SOURCE_ID_COLLISION")
    return members


def run(args):
    base = args["baseline_revision"]
    check(bool(args["baseline"]) == (base is not None) and base != args["revision"],
          "CONCRETE_BASELINE_REVISION")
    members = _members(args)
    geometry = concrete_geometry.review(members)
    rows = geometry["rows"]
    prices = concrete_pricing.review(rows, args["plan"], args["baseline"], args["as_of"])
    check(prices["total_vnd"] <= SAFE_VND, "CONCRETE_UNSAFE_MONEY_TOTAL")
    steel = concrete_steel.review(members, args["bars"])

    def total(field):
        with localcontext() as ctx:
            ctx.prec = 48
            return format(sum(Decimal(row[field]) for row in rows).normalize(), "f")

    return dict(document=args["document"], revision=args["revision"], baseline_revision=base,
                as_of=args["as_of"], **geometry, **prices, **steel, steel_in_price="excluded",
                concrete_m3=total("concrete_m3"), formwork_m2=total("formwork_m2"),
                status="review_required", write_allowed=False)
