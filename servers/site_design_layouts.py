"""Rank submitted axis-aligned layout sketches only after checking mandatory constraints."""
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from itertools import combinations

from servers.site_design_data import number, registers, text
from servers.storage import check


def _edges(values, codes):
    check(isinstance(values, list) and len(values) <= 1024, "DESIGN_ADJACENCY")
    result = set()
    for pair in values:
        check(isinstance(pair, list) and len(pair) == 2 and all(text(c) and c in codes for c in pair)
              and len(set(pair)) == 2, "DESIGN_ADJACENCY")
        result.add(tuple(sorted(pair)))
    check(len(result) == len(values), "DESIGN_DUPLICATE_ADJACENCY")
    return result


def _policy(data):
    check(0 < len(data["brief"]) <= 100 and len(data["constraints"]) == 1, "DESIGN_LAYOUT_BASIS")
    areas = {}
    for r in data["brief"]:
        code = r.get("room")
        minimum, target = number(r.get("min_m2")), number(r.get("target_m2"))
        check(text(code) and code not in areas and minimum is not None and target is not None
              and 0 < minimum <= target, "DESIGN_LAYOUT_BRIEF")
        areas[code] = minimum, target
    rules = data["constraints"][0]
    weights = rules.get("weights")
    check(text(rules.get("source")) and isinstance(weights, dict)
          and set(weights) == {"area", "adjacency", "circulation"}, "DESIGN_LAYOUT_CONSTRAINTS")
    weights = {k: number(v) for k, v in weights.items()}
    check(all(w is not None and w >= 0 for w in weights.values()) and sum(weights.values()) > 0,
          "DESIGN_LAYOUT_WEIGHTS")
    lower, target = number(rules.get("min_clear_m")), number(rules.get("target_clear_m"))
    check(lower is not None and target is not None and 0 < lower <= target, "DESIGN_LAYOUT_CLEARANCE")
    mandatory = _edges(rules.get("required_pairs"), areas)
    preferred = _edges(rules.get("preferred_pairs"), areas)
    check((preferred or not weights["adjacency"]) and not preferred.intersection(mandatory),
          "DESIGN_LAYOUT_PREFERENCES")
    return dict(areas=areas, weights=weights, lower=lower, target=target,
                mandatory=mandatory, preferred=preferred)


def _evaluate(item, policy):
    sketch = item.get("sketch")
    if not isinstance(sketch, list) or not sketch or len(sketch) > 100:
        return "unknown", "Thiếu sơ đồ hoặc quá số phòng hỗ trợ", {}
    actual, boxes, touching = {}, {}, set()
    failures, missing = [], []
    for r in sketch:
        code = r.get("room") if isinstance(r, dict) else None
        if not text(code) or code in boxes or code not in policy["areas"]:
            return "unknown", "Trùng, thiếu hoặc sai mã phòng", {}
        x, y, width, height = (number(r.get(k)) for k in ("x_m", "y_m", "width_m", "height_m"))
        if None in (x, y, width, height) or min(width, height) <= 0:
            return "unknown", f"Thiếu hình học hợp lệ của {code}", {}
        boxes[code] = (x, y, x + width, y + height)
        actual[code] = width * height
        if actual[code] < policy["areas"][code][0]:
            failures.append(f"{code} dưới diện tích bắt buộc")
    if boxes.keys() != policy["areas"].keys():
        missing.append("Thiếu phòng trong sơ đồ")
    for a, b in combinations(sorted(boxes), 2):
        x, y, right, top = boxes[a]
        x2, y2, right2, top2 = boxes[b]
        dx = min(right, right2) - max(x, x2)
        dy = min(top, top2) - max(y, y2)
        if dx > 0 and dy > 0:
            failures.append(f"{a} và {b} chồng lấn")
        if dx == 0 and dy > 0 or dx > 0 and dy == 0:
            touching.add((a, b))
    for a, b in sorted(policy["mandatory"] - touching):
        if a in boxes and b in boxes:
            failures.append(f"{a} và {b} không có cạnh tiếp giáp bắt buộc")
    clearance = number(item.get("clear_m"))
    if clearance is None or not text(item.get("clear_source")):
        missing.append("Thiếu số đo thông thủy lối đi có nguồn")
    elif clearance < policy["lower"]:
        failures.append("Lối đi dưới chiều rộng bắt buộc")
    if failures or missing:
        return ("fail" if failures else "unknown"), ". ".join((failures + missing)[:10]), {}
    fit = sum(min(actual[k], t) / max(actual[k], t) for k, (_, t) in policy["areas"].items()) / len(actual)
    preferred = policy["preferred"]
    adjacent = Decimal(len(preferred & touching)) / len(preferred) if preferred else Decimal(0)
    parts = dict(area=fit, adjacency=adjacent, circulation=min(Decimal(1), clearance / policy["target"]))
    weights = policy["weights"]
    raw = 100 * sum(parts[k] * v for k, v in weights.items()) / sum(weights.values())
    score = float(raw.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))
    return "pass", "Đủ căn cứ xếp hạng theo bộ ràng buộc đã giao", dict(
        score=score, components={k: float(v) for k, v in parts.items()})


def rank_layouts(args, ctx):
    """Implement the existing design_rank_layouts contract separately from the review workbench."""
    data = registers(args, ctx, ("spaces", "brief", "constraints"))
    check(0 < len(data["spaces"]) <= 200, "DESIGN_LAYOUT_COUNT")
    policy = _policy(data)
    check(all(text(r.get("layout_id")) for r in data["spaces"]), "DESIGN_LAYOUT_ID")
    ids = Counter(r["layout_id"] for r in data["spaces"])
    options = []
    for item in data["spaces"]:
        code = item["layout_id"]
        if ids[code] != 1:
            outcome, detail, scores = "unknown", "Trùng mã phương án", {}
        else:
            outcome, detail, scores = _evaluate(item, policy)
        options.append(dict(layout_id=code, source=item["_ref"], outcome=outcome, reason=detail,
                            rank=None, sketch=item.get("sketch"), clear_m=item.get("clear_m"),
                            clear_source=item.get("clear_source"), **scores))
    options.sort(key=lambda o: (o["outcome"] != "pass", -o.get("score", 0), o["layout_id"]))
    counts = Counter(o["outcome"] for o in options)
    ranks, evidence = {}, []
    for i, option in enumerate(options, 1):
        if option["outcome"] == "pass":
            option["rank"] = ranks.setdefault(option["score"], i)
            detail = f'Hạng {option["rank"]} · {option["score"]} / 100'
        else:
            detail = option["reason"]
        evidence.append(dict(subject=option["layout_id"], rule="layout_rank", outcome=option["outcome"],
                             detail=f'{option["source"]} · {detail}'[:512]))
    payload = dict(options=options, unknown=counts["unknown"], constraints=data["constraints"][0],
                   brief=data["brief"], weights={k: float(v) for k, v in policy["weights"].items()},
                   documents={k: dict(asset_id=v, sha256=ctx.inspect(v)["sha256"]) for k, v in args.items()})
    return dict(options_id=ctx.put("json", payload), report_id=ctx.report(evidence),
                feasible=counts["pass"], rejected=counts["fail"])
