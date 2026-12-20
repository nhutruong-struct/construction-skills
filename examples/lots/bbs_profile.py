"""Project a verified planar Revit centreline into a 480 × 240 SVG viewBox."""
import math
import re


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    x, y, z = a
    u, v, w = b
    return y * w - z * v, z * u - x * w, x * v - y * u


def _unit(v):
    length = math.hypot(*v)
    if not length or not math.isfinite(length):
        raise ValueError("BBS_PROFILE_DEGENERATE")
    return tuple(x / length for x in v)


def _plane(points):
    # Use the widest triangle from the start, including arc midpoints. The
    # first two segments can be collinear and the last point can be the first.
    offsets = [_sub(p, points[0]) for p in points]
    axis = _unit(max(offsets, key=lambda p: _dot(p, p)))
    normal = max((_cross(axis, p) for p in offsets), key=lambda p: _dot(p, p))
    if math.hypot(*normal) <= 0.000002:  # Six decimal places in mm.
        horizontal = (axis[0], axis[1], 0)
        right = _unit(horizontal) if any(horizontal) else (1, 0, 0)
        return right, (0, 0, -1)

    # Look down on plan views, or towards +Y / -X on elevations. Keep Z
    # pointing up on elevations and invert the vertical axis for SVG.
    x, y, z = _unit(normal)
    if abs(z) >= max(abs(x), abs(y)):
        up, facing = (0, 1, 0), z
    else:
        up, facing = (0, 0, 1), -y if abs(y) >= abs(x) else x
    front = (x, y, z) if facing > 0 else (-x, -y, -z)
    right = _unit(_cross(up, front))
    return right, _cross(right, front)


def _arc(a, mid, b):
    """Return radius, SVG sweep and any axis extrema on the minor arc."""
    dx, dy = _sub(b, a)
    chord = math.hypot(dx, dy)
    nx, ny = _unit((-dy, dx))
    cx, cy = a[0] + dx / 2, a[1] + dy / 2
    sag = (mid[0] - cx) * nx + (mid[1] - cy) * ny
    if not sag:
        raise ValueError("BBS_PROFILE_DEGENERATE")
    if sag < 0:
        nx, ny = -nx, -ny
    height = min(abs(sag), chord / 2)
    radius = chord ** 2 / (8 * height) + height / 2
    # The visible part of the circle lies on the midpoint side of the chord.
    extrema = [(cx + height * nx + radius * (u - nx),
                cy + height * ny + radius * (v - ny))
               for u, v in ((1, 0), (-1, 0), (0, 1), (0, -1))
               if radius * (u * nx + v * ny) >= radius - height]
    return radius, int(sag < 0), extrema


def _bounds(points):
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


def _labels(lines, obstacles):
    # Horizontal, centred SVG text at 12–14 px. Try the outside first.
    labels = []
    for a, b, text in lines:
        dx, dy = _sub(b, a)
        w, h = 5 * len(text) + 3, 13
        if math.hypot(dx, dy) < 2 * w + 8:
            continue
        x, y = a[0] + dx / 2, a[1] + dy / 2
        nx, ny = _unit((-dy, dx))
        distance = abs(nx) * w + abs(ny) * h + 6
        if (x - 240) * nx + (y - 120) * ny < 0:
            distance = -distance
        for d in (distance, -distance):
            tx, ty = round(x + d * nx, 3), round(y + d * ny, 3)
            left, top, right, bottom = tx - w, ty - h, tx + w, ty + h
            if left < 2 or top < 2 or right > 478 or bottom > 238:
                continue
            if any(left < r and right > l and top < bot and bottom > t
                   for l, t, r, bot in obstacles):
                continue
            # For diagonal lines also test separation along the line normal.
            for p, q, _ in lines:
                u, v = _sub(q, p)
                if (left <= max(p[0], q[0]) and right >= min(p[0], q[0])
                        and top <= max(p[1], q[1]) and bottom >= min(p[1], q[1])
                        and abs((tx - p[0]) * v - (ty - p[1]) * u) <= w * abs(v) + h * abs(u)):
                    break
            else:
                labels.append(dict(x=tx, y=ty, text=text))
                obstacles.append((left, top, right, bottom))
                break
    return labels


def _num(value):
    if not math.isfinite(value):
        raise ValueError("BBS_PROFILE_COORDINATE")
    return f"{value:.6f}".rstrip("0").rstrip(".")


def project(segments):
    """Return SVG path data and centred straight-length labels in mm."""
    if not isinstance(segments, list) or not 1 <= len(segments) <= 32:
        raise ValueError("BBS_PROFILE_SEGMENTS")
    points = []
    for s in segments:
        if s["kind"] not in ("line", "arc") or not re.fullmatch(
                r"[0-9]+(?:\.[0-9]+)?", s["length_mm"]):
            raise ValueError("BBS_PROFILE_SEGMENT")
        for key in ("a", "mid", "b"):
            p = s[key]
            if len(p) != 3 or not all(math.isfinite(v) for v in p):
                raise ValueError("BBS_PROFILE_COORDINATE")
            points.append(p)
    right, down = _plane(points)

    def local(p):
        v = _sub(p, points[0])
        return _dot(v, right), _dot(v, down)

    curves, bounds = [], []
    for s in segments:
        a, mid, b = (local(s[key]) for key in ("a", "mid", "b"))
        if a == b:
            raise ValueError("BBS_PROFILE_DEGENERATE")
        arc = _arc(a, mid, b) if s["kind"] == "arc" else None
        curves.append((a, b, arc, s["length_mm"]))
        bounds.extend((a, b))
        if arc:
            bounds.extend(arc[2])

    left, top, right_edge, bottom = _bounds(bounds)
    scale = 1 / max((right_edge - left) / 384, (bottom - top) / 168)

    def screen(p):
        return (240 + scale * (p[0] - (left + right_edge) / 2),
                120 + scale * (p[1] - (top + bottom) / 2))

    path, lines, obstacles = [], [], []
    previous = None
    for start, end, arc, length in curves:
        a, b = screen(start), screen(end)
        if a != previous:
            path.extend(("M", _num(a[0]), _num(a[1])))
        if arc:
            radius, sweep, extrema = arc
            r = _num(scale * radius)
            path.extend(("A", r, r, "0", "0", str(sweep)))
            obstacles.append(_bounds([a, b, *map(screen, extrema)]))
        else:
            path.append("L")
            lines.append((a, b, length))
        path.extend((_num(b[0]), _num(b[1])))
        previous = b
    return {"path": " ".join(path), "labels": _labels(lines, obstacles)}
