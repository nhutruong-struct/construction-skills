"""Check an explicit, confirmed rigid XY rotation and XYZ offset on independent points."""
from decimal import Decimal, localcontext
from math import cos, radians, sin

from servers import review_assets
from servers.site_design_data import number
from servers.storage import check, valid_id


def _index(records, field):
    check(isinstance(records, list) and 0 < len(records) <= 1000, "ADVISORY_LINK_ROWS")
    items = {}
    for r in records:
        valid_id(r[field])
        check(r[field] not in items, "ADVISORY_DUPLICATE_LINK_OR_POINT")
        items[r[field]] = r
    return items


def _xyz(record):
    scale = {"m": 1000, "mm": 1}.get(record.get("unit"))
    values = [number(record.get(k)) for k in ("x", "y", "z")]
    check(scale and None not in values, "ADVISORY_POINT_COORDINATES")
    return tuple(v * scale for v in values)


def _point_coordinates(points):
    positions = {point: _xyz(record) for point, record in points.items()}
    # A vertical line has no horizontal baseline with which to check a rotation about Z.
    check(len({xyz[:2] for xyz in positions.values()}) >= 2, "ADVISORY_LINK_INSUFFICIENT_GEOMETRY")
    return positions


def _transform(link):
    check(link.get("confirmed") is True and link.get("axes") == "XYZ", "ADVISORY_TRANSFORM")
    valid_id(link["source"])
    angle = number(link.get("rotation_deg"))
    offset = [number(link.get(k)) for k in ("dx_mm", "dy_mm", "dz_mm")]
    check(angle is not None and -360 <= angle <= 360 and None not in offset, "ADVISORY_TRANSFORM")
    if angle % 90 == 0:
        c, s = ((1, 0), (0, 1), (-1, 0), (0, -1))[int(angle / 90) % 4]
    else:
        theta = radians(float(angle))
        c, s = Decimal(str(cos(theta))), Decimal(str(sin(theta)))

    def apply(xyz):
        x, y, z = xyz
        return x * c - y * s + offset[0], x * s + y * c + offset[1], z + offset[2]

    return apply


def links(args, sources, project):
    check(len({args["document_id"], args["links_id"], args["control_points_id"]}) == 3,
          "ADVISORY_DISTINCT_SOURCES")
    doc, request, control = [review_assets.read(sources, args[k])
                             for k in ("document_id", "links_id", "control_points_id")]
    for snapshot in (doc, request, control):
        check(snapshot["project_id"] == project and snapshot["revision"] == args["revision"]
              and snapshot["document_id"] == args["document_id"], "ADVISORY_LINK_TARGET")
    for k in ("datum", "crs"):
        valid_id(doc[k])
    check(doc.get("axes") == "XYZ" and doc.get("complete") is True and control.get("complete") is True,
          "ADVISORY_LINK_INCOMPLETE")
    current = _index(doc["links"], "link_id")
    expected = _index(doc["points"], "point_id")
    incoming = _index(request["links"], "link_id")
    observations = _index(control["links"], "link_id")
    check(incoming.keys() == observations.keys() and incoming.keys() <= current.keys(),
          "ADVISORY_LINK_SCOPE")
    valid_id(control["source"])
    limit = number(control.get("limit_mm"))
    check(limit is not None and 0 <= limit <= 100000 and control.get("confirmed") is True,
          "ADVISORY_POINT_TOLERANCE")
    check(len(incoming) * len(expected) <= 10000, "ADVISORY_SPLIT_LINK_SET")
    rows, residuals, largest = [], [], Decimal(0)
    with localcontext() as precision:
        precision.prec = 48
        targets = _point_coordinates(expected)
        for code, link in incoming.items():
            actual = observations[code]
            valid_id(link["reload_revision"])
            valid_id(link["current_revision"])
            check(link["current_revision"] == current[code]["revision"]
                  and link["reload_revision"] == actual["revision"], "ADVISORY_LINK_REVISION")
            check(all(r.get(k) == doc[k] for r in (link, actual) for k in ("crs", "datum", "axes")),
                  "ADVISORY_LINK_FRAME")
            fit = link["fit_points"]
            check(isinstance(fit, list) and 2 <= len(fit) <= 1000 and all(isinstance(p, str) and p for p in fit)
                  and len(set(fit)) == len(fit) and not set(fit).intersection(expected),
                  "ADVISORY_POINT_NOT_INDEPENDENT")
            for point_id in fit:
                valid_id(point_id)
            observed = _index(actual["points"], "point_id")
            check(observed.keys() == expected.keys(), "ADVISORY_LINK_MISSING_POINT")
            positions = _point_coordinates(observed)
            apply = _transform(link)
            rows.append(dict(subject=code, rule="link_revision", outcome="info",
                             detail=f'{link["current_revision"]} → {link["reload_revision"]} · '
                                    f'Đích {args["document_id"]} {args["revision"]} · Căn cứ {link["source"]}'))
            for point, ref in expected.items():
                raw = observed[point]
                check(raw.get("independent") is True and ref.get("independent") is True,
                      "ADVISORY_POINT_NOT_INDEPENDENT")
                xyz = apply(positions[point])
                target = targets[point]
                offsets = tuple(x - y for x, y in zip(xyz, target))
                distance = sum(d*d for d in offsets).sqrt()
                check(distance <= limit, "ADVISORY_LINK_RESIDUAL_EXCEEDED")
                largest = max(largest, distance)
                residuals.append(dict(link_id=code, point_id=point, dx_mm=float(offsets[0]),
                                      dy_mm=float(offsets[1]), dz_mm=float(offsets[2]), error_mm=float(distance)))
                detail = f'{code} · Sai lệch XYZ ({", ".join(f"{v:+f}" for v in offsets)}) mm · Độ lệch {distance:f} mm'
                rows.append(dict(subject=point, rule="link_residual", outcome="pass", detail=detail[:512]))
    fields = ("link_id", "current_revision", "reload_revision", "source", "crs", "datum",
              "axes", "rotation_deg", "dx_mm", "dy_mm", "dz_mm", "fit_points")
    preview = [{field: r[field] for field in fields} for r in incoming.values()]
    return dict(max_error_mm=float(largest)), rows, dict(control_source=control["source"], limit_mm=float(limit),
                                                        links=preview, residuals=residuals)
