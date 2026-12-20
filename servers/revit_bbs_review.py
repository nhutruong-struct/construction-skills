"""Read-only BBS from planar centre lines and an explicitly declared stock policy."""
from decimal import Decimal, ROUND_HALF_UP, localcontext

from servers import bbs_cut, bbs_geometry, bbs_laps, bbs_schedule, bbs_source
from servers.onboarding_schema import obj, pick, string, tool
from servers.storage import check

NAME = "revit_bbs_review"


def _array(item, maximum, minimum=0):
    return dict(type="array", items=item, minItems=minimum, maxItems=maximum)


def _int(high, low=0):
    return dict(type="integer", minimum=low, maximum=high)


def definition():
    uid = dict(string(19), pattern=r"^[1-9][0-9]{0,18}(?![\s\S])")
    code = dict(string(48), pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*(?![\s\S])")
    q = dict(string(25), pattern=r"^(?:0|[1-9][0-9]*)(?:\.[0-9]{0,5}[1-9])?(?![\s\S])")
    signed = dict(string(30), pattern=r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]{0,5}[1-9])?(?![\s\S])")
    count = _int(256, 1)
    xyz = _array(dict(type="number", minimum=-(2**32), maximum=2**32), 3, 3)
    segment = obj(kind=pick("line", "arc"), a=xyz, mid=xyz, b=xyz, length_mm=q)
    size = dict(grade=code, diameter_mm=q)
    group = dict(**size, shape=code, level=uid, host_mark=code)
    key = dict(**group, mark=code, role=pick("main", "stirrup", "distribution"),
               element_id=uid, host_id=uid, quantity=count)
    bar = obj(**key, type_id=uid, shape_id=uid, hook_ids=_array({"anyOf": [uid, {"type": "null"}]}, 2, 2),
              hook_angles_deg=_array(_int(180), 2, 2), segments=_array(segment, 32, 1),
              offsets_mm=_array(xyz, 256, 1), revit_total_mm=q, rounding_mm=q)
    row = obj(**key, unit_mm=q, bends=_int(32), hooks=_int(2), profile=string(1600),
              length_mm=q, mass_kg=q, cut_mm=_int(100000, 1))
    lap = dict(a=code, b=code, overlap_mm=q, max_center_distance_mm=q)
    common = dict(document=code, revision=code, baseline_revision={"anyOf": [code, {"type": "null"}]},
                  stock_mm=_int(100000, 1), kerf_mm=_int(1000))
    inputs = obj(**common, laps=_array(obj(**lap), 128), bars=_array(bar, 64, 1), baseline=_array(row, 64))
    pattern = obj(**size, marks=_array(code, 256, 1), cuts_mm=_array(_int(100000, 1), 256, 1),
                  loss_mm=_int(100000), offcut_mm=_int(100000))
    comparison = obj(mark=code, change=pick("added", "removed", "changed", "unchanged"),
                     delta_pieces=_int(256, -256), delta_mm=signed, delta_kg=signed)
    readback = obj(mark=code, revit_total_mm=q, rounding_mm=q, difference_mm=signed)
    outputs = obj(**common, status=pick("review_required"), write_allowed={"type": "boolean", "const": False},
                  laps=_array(obj(**lap, measured_center_distance_mm=q), 128),
                  rows=_array(row, 64, 1), groups=_array(obj(**group, pieces=count, length_mm=q, mass_kg=q), 64, 1),
                  pieces=count, total_length_mm=q, total_mass_kg=q, reconciliation=_array(readback, 64, 1),
                  changes=_array(comparison, 128), patterns=_array(pattern, 256, 1),
                  stock_count=count, offcut_mm=_int(25600000), loss_mm=_int(256000), optimal={"type": "boolean"})
    spec = tool(NAME, "Tính khối lượng cốt thép và lập bảng thống kê cốt thép (BBS) từ đường tim thanh trích xuất từ Revit. "
                "Review uniform planar sets, lines and circular bends, actual end hooks, declared lap pairs "
                "with designer-specified maximum center distances, "
                "per-bar nearest rounding and counts by host, level, grade, diameter and shape. "
                "Compare marks with a previous reviewed schedule. Allow a kerf per cut and none at an exact stock end. "
                "No Revit access, design checks, fabrication instructions or approval.", inputs, outputs)
    return dict(spec, phase=1, domain="qto", effect="read", strict=True)


def _hooks(bar, geometry):
    parts = geometry["profile"].split()
    count = 0
    for i, (hook, angle) in enumerate(zip(bar["hook_ids"], bar["hook_angles_deg"], strict=True)):
        check((hook is None) == (angle == 0), "BBS_HOOK_TYPE")
        if hook is None:
            continue
        side = parts if not i else parts[::-1]
        check(len(side) >= 3 and side[0].startswith("L") and side[1].startswith("A")
              and side[2].startswith("L"), "BBS_HOOK_PATH")
        measured = abs(Decimal(side[1][1:].split("R")[0]))
        check(abs(measured - angle) <= Decimal("0.001"), "BBS_HOOK_ANGLE")
        count += 1
    check(count <= geometry["bends"], "BBS_HOOK_PATH")
    return count


def _line(bar):
    offsets = bar["offsets_mm"]
    check(len(offsets) == bar["quantity"] == len(set(map(tuple, offsets)))
          and offsets[0] == [0, 0, 0], "BBS_SET_POSITIONS")
    check(0 < Decimal(bar["diameter_mm"]) <= 1000, "BBS_DIAMETER_RANGE")
    geometry = bbs_geometry.review(bar["segments"])
    line = {k: bar[k] for k in ("mark", "element_id", "host_id", "host_mark", "level", "role",
                                "grade", "diameter_mm", "shape", "quantity")}
    return dict(**line, **geometry, hooks=_hooks(bar, geometry))


def _reconcile(bar, row):
    # Revit schedules can round each piece before multiplying by the set quantity.
    step, unit = Decimal(bar["rounding_mm"]), Decimal(row["unit_mm"])
    with localcontext() as ctx:
        ctx.prec = 60
        expected = (unit / step).to_integral_value(rounding=ROUND_HALF_UP) * step if step else unit
        reported = Decimal(bar["revit_total_mm"])
        check(0 < step <= 1000 or step == 0, "BBS_ROUNDING_STEP")
        check(reported > 0 and abs(expected * row["quantity"] - reported) <= Decimal("0.001"),
              "BBS_REVIT_TOTAL_MISMATCH")
        diff = reported - Decimal(row["length_mm"])
        return dict(mark=row["mark"], revit_total_mm=bar["revit_total_mm"], rounding_mm=bar["rounding_mm"],
                    difference_mm=format(diff.normalize(), "f") if diff else "0")


def run(args):
    baseline = args["baseline_revision"]
    check(bool(args["baseline"]) == (baseline is not None) and baseline != args["revision"],
          "BBS_BASELINE_REVISION")
    bars = args["bars"]
    bbs_source.verify(bars)
    angles, hosts = {}, {}
    for bar in bars:
        for key, angle in zip(bar["hook_ids"], bar["hook_angles_deg"], strict=True):
            if key is not None:
                check(angles.setdefault(key, angle) == angle, "BBS_HOOK_TYPE_ANGLE")
    for previous in args["baseline"]:
        host = previous["host_mark"].lower()
        check(hosts.setdefault(host, previous["host_id"]) == previous["host_id"], "BBS_BASELINE_HOST")
        check(previous["level"] not in (previous["host_id"], previous["element_id"])
              and int(previous["level"]) < 2**63, "BBS_BASELINE_LEVEL")
    lines = [_line(bar) for bar in bars]
    laps = bbs_laps.review([dict(b, hooks=line["hooks"]) for b, line in zip(bars, lines, strict=True)],
                            args["laps"])
    schedule = bbs_schedule.review(lines, args["baseline"])
    rows = schedule["rows"]
    checks = [_reconcile(bar, row) for bar, row in zip(bars, rows, strict=True)]
    cuts = bbs_cut.review(rows, args["stock_mm"], args["kerf_mm"])
    return dict(document=args["document"], revision=args["revision"], baseline_revision=baseline,
                **schedule, **cuts, laps=laps, reconciliation=checks, status="review_required", write_allowed=False)
