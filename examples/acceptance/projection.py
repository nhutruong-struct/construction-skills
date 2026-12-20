"""Offline illustration of the two selected walls in the pinned BCF 3.0 demo.

World coordinates are metres. Scale and field of view span the vertical axis.
SVG x points right (direction × up), y points down. These polygons illustrate
the selection only, not all visible IFC elements or a receiving app's output.
"""
import math

from examples.acceptance.bcf_trial import WALLS, public_bcf


WIDTH, HEIGHT = 360, 240
# Axis intervals (x, y, z) from geometry.ifc, checked against world-space
# vertices in test_acceptance_projection. The guide needs no IFC engine.
BOXES = {
    WALLS[0]: ((0, 2), (0, 0.2), (0, 3)),
    WALLS[1]: ((0.9, 1.1), (-1, 1), (0, 3)),
}


def _faces(view):
    """Exposed surfaces for these two specific cameras above the cross."""
    (x0, x1), (front, back), (base, top) = BOXES[WALLS[0]]
    (left, right), (y0, y1), _ = BOXES[WALLS[1]]
    for wall, a, b, c, d in (
        ("W0", x0, left, front, back),
        ("W0", right, x1, front, back),
        ("W1", left, right, y0, front),
        ("W1", left, right, back, y1),
        ("overlap", left, right, front, back),
    ):
        yield wall, "top", [(a, c, top), (b, c, top), (b, d, top), (a, d, top)]
    if view["camera"] == "OrthogonalCamera":
        return

    # Looking from +X, -Y. Only the two near arms have full vertical faces.
    for wall, a, b, c, d in (("W0", right, x1, front, back), ("W1", left, right, y0, front)):
        yield wall, "front", [(a, c, base), (b, c, base), (b, c, top), (a, c, top)]
        yield wall, "side", [(b, c, base), (b, d, base), (b, d, top), (b, c, top)]

    # Each far arm is hidden below the sightline grazing the nearer wall's
    # top edge. Extend that ray to the outer end to clip the face to a triangle.
    ex, ey, ez = view["position_m"]
    west = top - (ez - top) * (left - x0) / (ex - left)
    north = top - (ez - top) * (y1 - back) / (back - ey)
    yield "W0", "front", [(x0, front, west), (left, front, top), (x0, front, top)]
    yield "W1", "side", [(right, y1, north), (right, y1, top), (right, back, top)]


def _project(view):
    eye, forward, up = view["position_m"], view["direction"], view["up"]
    if view["aspect_ratio"] != WIDTH / HEIGHT:
        raise ValueError("BCF_DEMO_PROJECTION_ASPECT")
    a, b, c = forward
    u, v, w = up
    right = (b * w - c * v, c * u - a * w, a * v - b * u)
    ortho = view["camera"] == "OrthogonalCamera"
    scale = (HEIGHT / view["scale_m"] if ortho else
             HEIGHT / (2 * math.tan(math.radians(view["field_of_view_deg"]) / 2)))
    faces = []
    for wall, shade, vertices in _faces(view):
        points = []
        depths = []
        for vertex in vertices:
            delta = tuple(x - y for x, y in zip(vertex, eye, strict=True))
            depth = math.sumprod(delta, forward)
            factor = scale if ortho else scale / depth
            x = WIDTH / 2 + factor * math.sumprod(delta, right)
            y = HEIGHT / 2 - factor * math.sumprod(delta, up)
            points.append([round(x, 5), round(y, 5)])
            depths.append(depth)
        faces.append((sum(depths) / len(depths), dict(wall=wall, shade=shade, points=points)))
    faces.sort(key=lambda face: face[0], reverse=True)
    return dict(camera=view["camera"], polygons=[polygon for _, polygon in faces])


def public_views(receipt):
    """Use only verified demo cameras, since the visibility cuts are specific to them."""
    expected = public_bcf()["receipt"]
    if any(receipt.get(key) != expected[key] for key in
           ("source", "source_sha256", "sha256", "topic_guid", "viewpoints")):
        raise ValueError("BCF_DEMO_PROJECTION_MISMATCH")
    return [_project(view) for view in receipt["viewpoints"]]
