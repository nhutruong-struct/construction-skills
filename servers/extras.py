"""Small scoped implementations of rule checks, clash grouping and staged copies."""
from collections import Counter, defaultdict
from math import dist, isfinite
import operator

from servers.storage import check, valid_id

TOOLS = {"bim_group_clashes", "design_check_rules", "ifc_propose_conversion", "cad_propose_entities"}


def number(v, location):
    check(type(v) in (float, int) and abs(v) < 1e12 and isfinite(v), f"INVALID_NUMBER · Kiểm {location}.")
    return v


def _id(value, location):
    try:
        valid_id(value)
    except ValueError as exc:
        raise ValueError(f"INVALID_ID · Kiểm {location}.") from exc


def _fields(item, fields, code, location):
    check(isinstance(item, dict), f"{code}_OBJECT_REQUIRED · {location} cần là đối tượng JSON.")
    for field in fields:
        check(field in item, f"{code}_FIELD_MISSING · Bổ sung trường {field} trong {location}.")


def check_rules(ctx, model_id, rulepack_id, jurisdiction, edition):
    facts, spec = ctx.json(model_id), ctx.json(rulepack_id)
    _fields(spec, ("jurisdiction", "edition", "rules"), "RULEPACK", "bộ quy tắc")
    check(spec["jurisdiction"] == jurisdiction and spec["edition"] == edition, "RULE_SCOPE_MISMATCH")
    check(isinstance(facts, list) and facts and isinstance(spec["rules"], list) and spec["rules"] and
          len(facts)*len(spec["rules"]) <= 20000, "EMPTY_OR_EXCESSIVE_SCOPE")
    ops = {"min": operator.ge, "max": operator.le, "equal": operator.eq}
    rows, counts = [], Counter()
    seen = set()
    for i, item in enumerate(facts, 1):
        _fields(item, ("subject",), "FACT", f"dòng dữ liệu {i}")
        check(isinstance(item["subject"], str) and 0 < len(item["subject"]) <= 512,
              f"FACT_SUBJECT_INVALID · Kiểm trường subject ở dòng {i}.")
    for i, rule in enumerate(spec["rules"], 1):
        _fields(rule, ("id", "field", "op", "source", "unit", "value"), "RULEPACK", f"quy tắc {i}")
        _id(rule["id"], f"id ở quy tắc {i}")
        _id(rule["field"], f"field ở quy tắc {i}")
        check(isinstance(rule["op"], str) and rule["op"] in ops and rule["id"] not in seen
              and all(isinstance(rule[k], str) and rule[k].strip() for k in ("source", "unit")),
              "INVALID_RULE")
        seen.add(rule["id"])
        limit = number(rule["value"], f"value ở quy tắc {i}")
        for j, item in enumerate(facts, 1):
            observed = item.get(rule["field"])
            verdict = "unknown"
            if isinstance(observed, dict) and observed.get("unit") == rule["unit"] and observed.get("value") is not None:
                value = number(observed["value"], f"value ở dòng {j}, quy tắc {i}")
                verdict = "pass" if ops[rule["op"]](value, limit) else "fail"
            counts[verdict] += 1
            detail = f"{rule['source']} · {rule['field']} {rule['op']} {limit} {rule['unit']} · {observed}"
            rows.append(dict(subject=item["subject"], rule=rule["id"], outcome=verdict, detail=detail[:512]))
    return dict(report_id=ctx.report(rows), passed=counts["pass"], failed=counts["fail"],
                unknown=counts["unknown"])


def group(ctx, pairs_id, grouping, radius_mm):
    data = ctx.json(pairs_id)
    _fields(data, ("pairs",), "CLASH", "bảng va chạm")
    pairs = data["pairs"]
    check(isinstance(pairs, list) and len(pairs) <= 2000, "SPLIT_CLASH_SCOPE")
    check(grouping in ("storey", "system", "storey_system") and
          0 <= number(radius_mm, "radius_mm") <= 100000, "INVALID_GROUPING")
    groups, rows = [], []
    by_key = defaultdict(list)
    fields = grouping.split("_")
    for i, pair in enumerate(pairs):
        _fields(pair, (*fields, "point_m", "kind", "a", "b"), "CLASH_PAIR", f"cặp va chạm {i+1}")
        for field in (*fields, "kind", "a", "b"):
            check(isinstance(pair[field], str) and pair[field].strip(),
                  f"CLASH_PAIR_INVALID · Điền chuỗi {field} ở cặp va chạm {i+1}.")
        key = tuple(pair[k] for k in fields)
        coords = pair["point_m"]
        check(isinstance(coords, list) and len(coords) == 3, "BAD_POINT")
        by_key[key].append((i, tuple(number(v, f"point_m[{j}] ở cặp {i+1}") for j, v in enumerate(coords))))
    for key, points in by_key.items():
        # Connected components, never losing the link to an original pair.
        unseen = dict(points)
        while unseen:
            seed, point = unseen.popitem()
            component, queue = [seed], [point]
            while queue:
                base = queue.pop()
                for idx, near in list(unseen.items()):
                    if dist(base, near) * 1000 <= radius_mm:
                        component.append(idx)
                        queue.append(unseen.pop(idx))
            group_id = "G" + str(len(groups)+1)
            groups.append(dict(id=group_id, key=key, members=sorted(component)))
            for idx in sorted(component):
                pair = pairs[idx]
                rows.append(dict(subject=pair["a"], rule=group_id, outcome="fail",
                                 detail=f"{pair['kind']} vs {pair['b']} · {key}"[:512]))
    unresolved = data.get("unresolved", [])
    check(isinstance(unresolved, list) and all(isinstance(g, str) and g for g in unresolved),
          "CLASH_UNRESOLVED_INVALID · Cung cấp danh sách mã phần tử chưa kiểm.")
    for guid in unresolved:
        rows.append(dict(subject=guid, rule="geometry", outcome="unknown", detail="Unresolved geometry"))
    report = ctx.report(rows)
    index = ctx.put("json", dict(pairs_id=pairs_id, groups=groups, report_id=report))
    return dict(groups_id=index, groups=len(groups), report_id=report)


def patch_ifc(ctx, model_id, mapping_id, schema):
    from servers.openbim import GUID, _model
    model = _model(ctx.read(model_id))
    check(model.schema_identifier == schema, "CROSS_SCHEMA_CONVERSION_UNSUPPORTED")
    changes = ctx.json(mapping_id)
    check(isinstance(changes, list) and 1 <= len(changes) <= 100, "BAD_PATCH_SIZE")
    identities = Counter(x.GlobalId for x in model.by_type("IfcRoot"))
    rows, seen = [], set()
    for change in changes:
        check(isinstance(change, dict) and set(change) == {"guid", "attribute", "before", "after"} and
              change["attribute"] in ("Name", "Description", "Tag"), "INVALID_PATCH")
        field, guid, after = change["attribute"], change["guid"], change["after"]
        check(isinstance(guid, str) and GUID.fullmatch(guid) and identities[guid] == 1,
              "UNKNOWN_OR_AMBIGUOUS_GUID")
        entity = model.by_guid(guid)
        check(entity.is_a("IfcElement") and hasattr(entity, field) and (guid, field) not in seen and
              getattr(entity, field) == change["before"] and isinstance(after, str) and
              after.isprintable() and 0 < len(after) <= 200, "PATCH_PRECONDITION_FAILED")
        seen.add((guid, field))
        setattr(entity, field, after)
        rows.append(dict(subject=guid, rule=field, outcome="info",
                         detail=f"{change['before']} → {after}"[:512]))
    raw = model.to_string().encode()
    reopened = _model(raw)
    check(identities ==
          Counter(x.GlobalId for x in reopened.by_type("IfcRoot")), "IDENTITY_LOSS")
    for change in changes:
        check(getattr(reopened.by_guid(change["guid"]), change["attribute"]) ==
              change["after"], "PATCH_READBACK_FAILED")
    return dict(proposal_id=ctx.propose("ifc", raw, model_id), losses=0, report_id=ctx.report(rows))


def entities(ctx, drawing_id, revision, batch_id, space):
    from servers.drafting import _drawing, _serialize
    check(ctx.revision(drawing_id) == revision, "STALE_REVISION")
    doc, items = _drawing(ctx.read(drawing_id)), ctx.json(batch_id)
    check(isinstance(items, list) and 1 <= len(items) <= 100, "BAD_BATCH_SIZE")
    check(space in ("model", "paper"), "INVALID_SPACE")
    layout = doc.modelspace() if space == "model" else doc.layout()
    rows = []

    def xy(point):
        check(isinstance(point, list) and len(point) == 2, "INVALID_POINT")
        return tuple(number(v, f"tọa độ {j} ở đối tượng {i}") for j, v in enumerate(point, 1))

    for i, item in enumerate(items, 1):
        check(isinstance(item, dict) and item.get("op") in ("layout", "insert", "dim", "hatch"),
              "UNSUPPORTED_ENTITY")
        op = item["op"]
        if op == "layout":
            check(space == "paper" and set(item) == {"op", "name"}, "INVALID_LAYOUT")
            _id(item["name"], f"name ở đối tượng {i}")
            check(item["name"] not in doc.layouts, "DUPLICATE_LAYOUT")
            # Subsequent paper-space operations belong to this new layout.
            layout = doc.layouts.new(item["name"])
        else:
            layer = item.get("layer")
            check(isinstance(layer, str) and layer in doc.layers and not doc.layers.get(layer).is_locked()
                  and not doc.layers.get(layer).dxf.flags & 16, "BAD_LAYER")
            attrs = {"layer": layer}
            base = {"op", "layer"}
            if op == "insert" and set(item) == base | {"block", "point"}:
                block = item["block"]
                check(isinstance(block, str) and block in doc.blocks and not block.startswith("*") and not
                      doc.blocks.get(block).block.is_xref, "UNSUPPORTED_BLOCK")
                layout.add_blockref(block, xy(item["point"]), dxfattribs=attrs)
            elif op == "hatch" and set(item) == base | {"points"}:
                check(isinstance(item["points"], list) and 3 <= len(item["points"]) <= 1000, "BAD_HATCH_SIZE")
                points = [xy(pt) for pt in item["points"]]
                from shapely.geometry import Polygon
                boundary = Polygon(points)
                check(boundary.is_valid and boundary.area > 0, "BAD_HATCH")
                layout.add_hatch(dxfattribs=attrs).paths.add_polyline_path(points, is_closed=True)
            elif op == "dim" and set(item) == base | {"base", "a", "b"}:
                a, b = xy(item["a"]), xy(item["b"])
                check(a[0] != b[0], "ONLY_HORIZONTAL_DIMENSIONS")
                layout.add_linear_dim(base=xy(item["base"]), p1=a, p2=b, dxfattribs=attrs).render()
            else:
                raise ValueError("UNSUPPORTED_ENTITY")
        rows.append(dict(subject=drawing_id, rule="DXF", outcome="info", detail=op))
    raw = _serialize(doc)
    return dict(proposal_id=ctx.propose("dxf", raw, drawing_id), affected=len(items),
                report_id=ctx.report(rows))


def run(name, args, ctx):
    return {"design_check_rules": check_rules, "bim_group_clashes": group,
            "ifc_propose_conversion": patch_ifc, "cad_propose_entities": entities}[name](ctx, **args)
