#!/usr/bin/env python3
"""Report overlapping text on a schematic sheet.

Text boxes come from the plotted SVG (`kicad-cli sch export svg`), so they are what
KiCad actually draws: every visible field, label, inter-sheet reference, pin name and
note. Geometry comes from the .kicad_sch: wires, symbol bodies and pins, rectangles
(block frames, sheet symbols) and graphic lines.

Reported:
  text-text    two texts intersect
  text-wire    a text crosses a wire
  text-body    a text crosses a symbol body (a symbol's own pin names/numbers excepted)
  text-pin     a text crosses another symbol's pin line
  text-frame   a text crosses a frame/sheet edge
  frame-border a frame leaves the drawing area or enters the title block
  frame-frame  two frames intersect

Usage: python3 sch_overlap.py SHEET.kicad_sch SHEET.svg [more pairs...]   exit 1 on any finding
"""
import html
import re
import sys

from sexp import parse, find, get, unq
from sch_geom import (body_bbox, pin_segments, lib_pin_names, seg_hits_box, boxes_hit, shrink)

GAP = 0.1   # boxes shrink by this much, so texts that only touch are not reported
PAPER_MARGIN = 12.0
TITLE_W, TITLE_H = 108.0, 32.0


def svg_texts(path):
    s = open(path).read()
    vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', s).group(1).split()]
    out = []
    for m in re.finditer(r'<g class="stroked-text"><desc>(.*?)</desc>(.*?)</g>', s, re.S):
        nums = [float(v) for d in re.findall(r'd="([^"]*)"', m.group(2)) for v in re.findall(r'-?[\d.]+', d)]
        if not nums:
            continue
        xs, ys = nums[0::2], nums[1::2]
        out.append((html.unescape(m.group(1)), (min(xs), min(ys), max(xs), max(ys))))
    # KiCad plots some items twice (once per plot pass); count each once.
    out = list(dict.fromkeys((t, tuple(round(v, 3) for v in b)) for t, b in out))
    return vb[2], vb[3], out


def sheet_geometry(path):
    t = parse(open(path).read())
    libs = {unq(s[1]): s for s in find(get(t, 'lib_symbols'), 'symbol')}
    syms = []
    for s in find(t, 'symbol'):
        lib = libs[unq(get(s, 'lib_name')[1]) if get(s, 'lib_name') else unq(get(s, 'lib_id')[1])]
        a = get(s, 'at')
        x, y, rot = float(a[1]), float(a[2]), float(a[3])
        assert not get(s, 'mirror'), 'mirrored symbols are not handled'
        ref = next(unq(p[2]) for p in find(s, 'property') if unq(p[1]) == 'Reference')
        syms.append(dict(ref=ref, body=body_bbox(lib, x, y, rot), pins=pin_segments(lib, x, y, rot),
                         names=lib_pin_names(lib)))
    wires = []
    for w in find(t, 'wire') + find(t, 'polyline'):
        pts = [(float(p[1]), float(p[2])) for p in find(get(w, 'pts'), 'xy')]
        wires += [(w[0], a, b) for a, b in zip(pts, pts[1:])]
    rects = []
    for r in find(t, 'rectangle'):
        s, e = get(r, 'start'), get(r, 'end')
        rects.append((min(float(s[1]), float(e[1])), min(float(s[2]), float(e[2])),
                      max(float(s[1]), float(e[1])), max(float(s[2]), float(e[2]))))
    for sh in find(t, 'sheet'):
        a, sz = get(sh, 'at'), get(sh, 'size')
        x, y = float(a[1]), float(a[2])
        rects.append((x, y, x + float(sz[1]), y + float(sz[2])))
    return syms, wires, rects


def edges(r):
    x1, y1, x2, y2 = r
    return [((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))]


def check(sch, svg):
    W, H, texts = svg_texts(svg)
    syms, wires, rects = sheet_geometry(sch)
    inner = (PAPER_MARGIN, PAPER_MARGIN, W - PAPER_MARGIN, H - PAPER_MARGIN)
    title = (W - PAPER_MARGIN - TITLE_W, H - PAPER_MARGIN - TITLE_H, W - PAPER_MARGIN, H - PAPER_MARGIN)

    def inside(b, r):
        return r[0] <= b[0] and r[1] <= b[1] and b[2] <= r[2] and b[3] <= r[3]
    # Border numbering and the title block are KiCad's, not ours.
    texts = [(s, b) for s, b in texts if inside(b, inner) and not inside(b, title)]
    found = []

    def owner_pins(s, b):
        """Symbols whose pin name/number this text is: their body and pins don't count against it."""
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        own = set()
        for i, sy in enumerate(syms):
            if s not in sy['names']:
                continue
            pts = [p for _, a, c in sy['pins'] for p in (a, c)]
            if sy['body']:
                pts += [sy['body'][:2], sy['body'][2:]]
            if not pts:
                continue
            x1, y1 = min(p[0] for p in pts) - 1, min(p[1] for p in pts) - 1
            x2, y2 = max(p[0] for p in pts) + 1, max(p[1] for p in pts) + 1
            if x1 <= cx <= x2 and y1 <= cy <= y2:
                own.add(i)
        return own

    order = sorted(range(len(texts)), key=lambda i: texts[i][1][0])
    for k, i in enumerate(order):
        si, bi = texts[i]
        bi_s = shrink(bi, GAP)
        for j in order[k + 1:]:
            sj, bj = texts[j]
            if bj[0] > bi[2]:
                break
            if boxes_hit(bi_s, shrink(bj, GAP)):
                found.append(('text-text', si, sj, bi))
    for s, b in texts:
        bs = shrink(b, GAP)
        own = owner_pins(s, b)
        for kind, a, c in wires:
            if seg_hits_box(a, c, bs):
                found.append(('text-wire', s, '%s %s-%s' % (kind, a, c), b))
                break
        for i, sy in enumerate(syms):
            if i in own:
                continue
            if sy['body'] and boxes_hit(bs, sy['body']):
                found.append(('text-body', s, sy['ref'], b))
            for n, a, c in sy['pins']:
                if a != c and seg_hits_box(a, c, bs):
                    found.append(('text-pin', s, '%s pin %s' % (sy['ref'], n), b))
                    break
        for r in rects:
            if any(seg_hits_box(a, c, bs) for a, c in edges(r)):
                found.append(('text-frame', s, 'rect %s' % (r,), b))
    for r in rects:
        if not inside(r, inner) or boxes_hit(r, title):
            found.append(('frame-border', 'rect %s' % (r,), '', r))
    for i, r in enumerate(rects):
        for q in rects[i + 1:]:
            if boxes_hit(r, q) and not (inside(r, q) or inside(q, r)):
                found.append(('frame-frame', 'rect %s' % (r,), 'rect %s' % (q,), r))
    return found


def main(args):
    total = 0
    for sch, svg in zip(args[0::2], args[1::2]):
        found = check(sch, svg)
        total += len(found)
        print('%s: %d overlaps' % (sch, len(found)))
        for kind, a, b, box in found:
            print('  %-12s %-40r %-40r at (%.1f, %.1f)' % (kind, a[:40], b[:40], box[0], box[1]))
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
