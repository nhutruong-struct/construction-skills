"""Independent geometric replay of the two published CS11-BBS captures, in mm.

Only one path per set was exported. Offsets and curveSum can disprove uniformity
but cannot establish it when differences between individual bars cancel out.
"""
from decimal import Decimal, ROUND_HALF_UP, localcontext
import math


_FIELDS = set("mark id host hostMark level type typeId diameter material shape shapeId hooks "
              "hookNames q pos offsets segments curveSum roundMethod roundStep roundUnit total_mm".split())
_HOOKS = {None: 0, "Standard - 90 deg.": 90, "Stirrup/Tie - 135 deg.": 135}
# Expected shape, bend angles and hook at either end of each sample.
_SHAPES = {"D01": ("M_T1", [135, 90, 90, 90, 135], 135),
           "M01": ("M_02", [90, 90], 90), "U01": ("M_17", [90, 90], 0),
           **{mark: ("M_00", [], 0) for mark in ("T01", "T02", "T03", "T04")}}


def _check(ok, label):
    if not ok:
        raise ValueError(f"BBS crosscheck: {label}")


def _text(number):
    return format(number.normalize(), "f")


def _dimension(mm):
    return f"{mm:.3f}".rstrip("0").rstrip(".")


def _point(p):
    _check(isinstance(p, list) and len(p) == 3 and
           all(type(x) in (float, int) and abs(x) <= 2**32 for x in p), "invalid xyz")
    return tuple(p)


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _unit(v):
    length = math.hypot(*v)
    _check(length > 0, "degenerate segment")
    return tuple(x / length for x in v)


def _cross(a, b):
    x, y, z = a
    u, v, w = b
    return y*w - z*v, z*u - x*w, x*v - y*u


def _path(segments, bends):
    """Recover circular arcs from chord and sagitta, independently of the Hub."""
    _check(len(segments) == 2 * len(bends) + 1, "shape segment count")
    points = [tuple(_point(s[k]) for k in ("a", "mid", "b")) for s in segments]
    # Each bent sample begins with two nonparallel straight legs.
    if bends:
        origin = points[0][0]
        normal = _unit(_cross(_sub(points[0][2], origin), _sub(points[2][2], points[2][0])))
        _check(all(abs(math.sumprod(_sub(p, origin), normal)) <= 1e-5 for triple in points for p in triple),
               "unsupported nonplanar path")
    measured, total, previous = 0., Decimal(0), None
    profile = []
    for i, (segment, (a, mid, b)) in enumerate(zip(segments, points)):
        _check(not i or math.dist(a, points[i-1][2]) <= 2e-6, "discontinuous path")
        axis, chord = _unit(_sub(b, a)), math.dist(a, b)
        sag = _sub(mid, [(x+y)/2 for x, y in zip(a, b)])
        height = math.hypot(*sag)
        if i % 2:
            _check(segment["kind"] == "arc" and 0 < height <= chord/2
                   and abs(math.sumprod(sag, axis)) <= 2e-6, "invalid arc midpoint")
            angle = 4 * math.atan2(2 * height, chord)
            radius = chord**2 / (8 * height) + height/2
            length = radius * angle
            _check(abs(math.degrees(angle) - bends[i//2]) <= .001, "bend or hook angle")
            c, s = math.cos(angle/2), math.sin(angle/2)
            side = _unit(sag)
            start = tuple(c*x + s*y for x, y in zip(axis, side))
            end = tuple(c*x - s*y for x, y in zip(axis, side))
            _check(math.sumprod(normal, _cross(start, end)) > 0, "reversed bend")
            profile.append(f"A+{bends[i//2]}R{_dimension(radius)}")
        else:
            _check(segment["kind"] == "line" and height <= 2e-6, "invalid line midpoint")
            length, start, end = chord, axis, axis
            profile.append("L" + _dimension(length))
        _check(previous is None or math.dist(previous, start) <= 1e-6, "not tangent")
        _check(type(segment["length"]) in (int, float) and abs(length - segment["length"]) <= .001,
               f"segment {i+1} length")
        measured += length
        total += Decimal(str(segment["length"]))
        previous = end
    return total, measured, " ".join(profile)


def _match(record, **expected):
    for field, value in expected.items():
        _check(type(record[field]) is type(value) and record[field] == value, field)


def _bar(t, bar, row, comparison, rev):
    mark = t["mark"]
    _check(t.keys() == _FIELDS, f"unsupported capture fields {sorted(t.keys() ^ _FIELDS)}")
    offsets = [_point(p) for p in t["offsets"]]
    n = len(offsets)
    _check(type(t["pos"]) is type(t["q"]) is int and t["pos"] == t["q"] == n == len(set(offsets))
           and n > 0 and offsets[0] == (0, 0, 0), "missing or duplicate position")
    pitch = 900 if rev == "A" else 600
    layout = [(0, 0, z) for z in range(0, 3601, pitch)] if mark == "D01" else [(0, 0, 0)]
    _check(offsets == layout, "unsupported set layout")
    shape, bends, hook = _SHAPES[mark]
    _check(t["shape"] == shape, "shape")
    angles = [_HOOKS.get(name, -1) for name in t["hookNames"]]
    _check(angles == [hook, hook] and len(t["hooks"]) == 2
           and all(type(k) is int and (k > 0 if hook else k == -1) for k in t["hooks"]), "hook type")
    unit, measured, profile = _path(t["segments"], bends)
    length = unit * n
    _check(str(t["curveSum"]) == _text(length), "curveSum mismatch or varying set")
    _check(t["roundMethod"] == "Nearest" and t["roundUnit"].startswith("autodesk.unit.unit:millimeters-")
           and t["roundStep"] == 10, "unsupported rounding")
    revit = unit.quantize(Decimal("1E1"), rounding=ROUND_HALF_UP) * n
    _check(str(t["total_mm"]) == _text(revit), "Revit total per-bar rounding")

    diameter = Decimal(str(t["diameter"]))
    _check({"10M": "9.5", "13M": "12.7", "16M": "15.9"}.get(t["type"]) == _text(diameter), "diameter")
    _check(t["material"] == "Rebar - ASTM A615M - Grade 420 - Billet Steel", "material")
    mass = (Decimal(str(math.pi)) * (diameter/2)**2 * length * 7850 / 10**9).quantize(
        Decimal(".001"), rounding=ROUND_HALF_UP)
    source = dict(element_id=str(t["id"]), host_id=str(t["host"]), host_mark=t["hostMark"],
                  level=str(t["level"]), shape=shape, quantity=n, diameter_mm=_text(diameter), grade="A615M-420")
    totals = dict(revit_total_mm=_text(revit), rounding_mm="10")
    segments = [dict(kind=s["kind"], a=s["a"], b=s["b"], mid=s["mid"], length_mm=str(s["length"]))
                for s in t["segments"]]
    _match(bar, **source, **totals, offsets_mm=t["offsets"], segments=segments, hook_angles_deg=angles,
           hook_ids=[str(k) if hook else None for k in t["hooks"]], type_id=str(t["typeId"]), shape_id=str(t["shapeId"]))
    amounts = dict(unit_mm=_text(unit), length_mm=_text(length), mass_kg=_text(mass), bends=len(bends),
                   hooks=2 if hook else 0)
    _match(row, **source, **amounts, profile=profile)
    diff = _text(revit-length)
    _match(comparison, **totals, difference_mm=diff)
    return dict(mark=mark, **source, **amounts, **totals, difference_mm=diff,
                hook_angles_deg=angles, measured_unit_mm=f"{measured:.6f}")


def _laps(raw, revision):
    # The fixture declares exactly one pair of vertical single bars.
    a, b = raw["T01"], raw["T02"]
    _check(all(a[k] == b[k] for k in ("host", "hostMark", "diameter", "material", "level")),
           "T01/T02 lap source")
    p, q = (a["segments"][0][k] for k in ("a", "b"))
    r, s = (b["segments"][0][k] for k in ("a", "b"))
    spacing = math.dist(p[:2], r[:2])
    _check(p[:2] == q[:2] and r[:2] == s[:2] and a["diameter"] <= spacing <= 51,
           "T01/T02 lap axes")
    lo, hi = sorted((p[2], q[2]))
    start, end = sorted((r[2], s[2]))
    _check(lo < start < hi < end and hi-start == (400 if revision == "A" else 550), "T01/T02 overlap")
    declared = dict(a="T01", b="T02", overlap_mm=str(hi-start), max_center_distance_mm="51")
    measured = f"{spacing:.6f}".rstrip("0").rstrip(".")
    return [declared], [dict(declared, measured_center_distance_mm=measured)]


def _index(rows):
    index = {r["mark"]: r for r in rows}
    _check(index.keys() == _SHAPES.keys() and len(index) == len(rows), "unexpected, missing or duplicate Mark")
    return index


def verify(capture, case):
    """Return a JSON-ready check by Mark. Raise ValueError on any discrepancy."""
    mark = "case"
    try:
        args, out = case["input"], case["output"]
        rev = args["revision"]
        _check(rev in ("A", "B") and args["document"] == "CS11-BBS", "revision or document")
        _match(out, revision=rev, document=args["document"], status="review_required", write_allowed=False)
        raw, bars = _index(capture), _index(args["bars"])
        rows, comparison = _index(out["rows"]), _index(out["reconciliation"])
        checked = []
        with localcontext() as ctx:
            ctx.prec = 48
            for mark in sorted(raw):
                checked.append(_bar(raw[mark], bars[mark], rows[mark], comparison[mark], rev))
            mark = "T01/T02"
            declared, laps = _laps(raw, rev)
            _check(args["laps"] == declared and out["laps"] == laps, "declared lap or measured center distance")
            mark = "totals"
            length, revit, mass = (sum(Decimal(row[k]) for row in checked)
                                   for k in ("length_mm", "revit_total_mm", "mass_kg"))
            totals = dict(pieces=sum(row["quantity"] for row in checked),
                          total_length_mm=_text(length), total_mass_kg=_text(mass))
            _match(out, **totals)
            return dict(revision=rev, **totals, revit_total_mm=_text(revit), difference_mm=_text(revit-length),
                        laps=laps, rows=checked, status="review_required")
    except (ValueError, ArithmeticError, AttributeError, KeyError, TypeError, IndexError) as exc:
        raise ValueError(f"{mark}: {exc}") from exc
