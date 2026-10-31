"""Schematic geometry shared by gen_v4_schematic.py and sch_overlap.py.

Coordinates are sheet millimetres, y down. Library symbols are y up and rotate
counter-clockwise by the instance angle (mirror-free instances only).
"""
import math
from sexp import find, get, unq

CHAR_W = 0.95      # stroke-font advance per character, in units of the font size (upper bound)
LINE_PITCH = 1.62  # line spacing of multi-line text, in units of the font size


def xform(x, y, rot, px, py):
    """Library point (px, py) of a symbol at (x, y) rotated by rot -> sheet point."""
    r = math.radians(rot)
    return (round(x + px * math.cos(r) - py * math.sin(r), 4),
            round(y - (px * math.sin(r) + py * math.cos(r)), 4))


def outward(rot, pang):
    """Unit (dx, dy) on the sheet pointing from a pin's body end out to its connection end."""
    a = math.radians(pang + 180 + rot)
    return round(math.cos(a)), -round(math.sin(a))


def lib_pins(libsym):
    """number -> (px, py, angle, length) for every pin of a library symbol."""
    out = {}
    for sub in find(libsym, 'symbol'):
        for p in find(sub, 'pin'):
            a = get(p, 'at')
            ln = get(p, 'length')
            out.setdefault(unq(get(p, 'number')[1]),
                           (float(a[1]), float(a[2]), float(a[3]), float(ln[1]) if ln else 0.0))
    return out


def lib_pin_names(libsym):
    names = set()
    for sub in find(libsym, 'symbol'):
        for p in find(sub, 'pin'):
            names.add(unq(get(p, 'name')[1]))
            names.add(unq(get(p, 'number')[1]))
    return names


def lib_body_points(libsym):
    """Library-space points of the drawn body (everything but pins and fields)."""
    pts = []
    for sub in find(libsym, 'symbol'):
        for g in sub:
            if not isinstance(g, list):
                continue
            if g[0] == 'rectangle':
                s, e = get(g, 'start'), get(g, 'end')
                pts += [(float(s[1]), float(s[2])), (float(e[1]), float(e[2]))]
            elif g[0] in ('polyline', 'bezier'):
                pts += [(float(p[1]), float(p[2])) for p in find(get(g, 'pts'), 'xy')]
            elif g[0] == 'circle':
                c, r = get(g, 'center'), float(get(g, 'radius')[1])
                cx, cy = float(c[1]), float(c[2])
                pts += [(cx - r, cy - r), (cx + r, cy + r)]
            elif g[0] == 'arc':
                for k in ('start', 'mid', 'end'):
                    v = get(g, k)
                    pts.append((float(v[1]), float(v[2])))
    return pts


def bbox(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def body_bbox(libsym, x, y, rot):
    pts = lib_body_points(libsym)
    if not pts:
        return None
    return bbox([xform(x, y, rot, px, py) for px, py in pts])


def pin_segments(libsym, x, y, rot):
    """[(number, (x1, y1), (x2, y2))]: each pin from its connection end to its body end."""
    out = []
    for n, (px, py, pa, ln) in lib_pins(libsym).items():
        a = math.radians(pa)
        bx, by = px + ln * math.cos(a), py + ln * math.sin(a)
        out.append((n, xform(x, y, rot, px, py), xform(x, y, rot, bx, by)))
    return out


def text_bbox(s, x, y, size, angle=0, hjust='left', vjust='center'):
    """Estimated box of a stroke-font text drawn at (x, y). Angle 0 or 90 (reads bottom-up)."""
    lines = s.split('\n')
    w = max(len(l) for l in lines) * CHAR_W * size
    h = size + (len(lines) - 1) * LINE_PITCH * size
    x0 = {'left': 0, 'center': -w / 2, 'right': -w}[hjust]
    y0 = {'top': 0, 'center': -h / 2, 'bottom': -h}[vjust]
    if angle % 180 == 0:
        return x + x0, y + y0, x + x0 + w, y + y0 + h
    return x + y0, y - x0 - w, x + y0 + h, y - x0


def seg_hits_box(p, q, b):
    """Axis-aligned or general segment p-q intersects box b (x1, y1, x2, y2)?"""
    (x1, y1), (x2, y2) = p, q
    bx1, by1, bx2, by2 = b
    if max(x1, x2) < bx1 or min(x1, x2) > bx2 or max(y1, y2) < by1 or min(y1, y2) > by2:
        return False
    if x1 == x2 or y1 == y2:
        return True
    # Liang-Barsky clip for diagonal pin/graphic segments.
    t0, t1 = 0.0, 1.0
    dx, dy = x2 - x1, y2 - y1
    for pp, qq in ((-dx, x1 - bx1), (dx, bx2 - x1), (-dy, y1 - by1), (dy, by2 - y1)):
        if pp == 0:
            if qq < 0:
                return False
        else:
            t = qq / pp
            if pp < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
    return t0 <= t1


def boxes_hit(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def shrink(b, d):
    return b[0] + d, b[1] + d, b[2] - d, b[3] - d
