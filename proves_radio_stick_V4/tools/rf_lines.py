#!/usr/bin/env python3
"""Draw the V4 50-ohm lines and their GND via fences (review sections 3-4, R9).

Every RF net is laid here, never by the autorouter: F.Cu over the In1 GND plane,
0.36 mm wide, mitred corners, necked to 0.16-0.25 mm only where it enters a
fine-pitch pad (QPC1022, QFN, DFN). After the lines, GND vias 0.46/0.2 go on
both sides of every line at 1.5 mm pitch (layout review LR-08), 0.85-1.5 mm from the
line centre, preferring 1.2 mm (just outside the 0.5 mm pour keep-back). A site blocked by other copper is
retried at the other offsets and up to 0.5 mm along the line.

Re-runnable: copper and vias from an earlier run are tagged with the groups
'rf_lines' and 'rf_fence' and are deleted first.

KiCad 10 python: python3 rf_lines.py   (edits ../proves_radio_stick_V4.kicad_pcb)
"""
import math, os, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, '..', 'proves_radio_stick_V4.kicad_pcb')
MM = 1e6
W = 0.36
MITRE = 0.35

# net -> list of paths. A path is a list of points: 'REF.PAD' (pad centre) or (x, y);
# a bare number sets the width of the segments that follow it.
LINES = {
    'LR_RFO': [[(203.00, 94.50), 'L503.1'], [(201.55, 94.50), 'L502.2']],
    'TXM1': [['L503.2', 'C512.1']],
    'TXM2': [['C512.2', (197.0, 94.5), 'L504.1'], [(197.0, 94.5), 'C513.1'], ['L504.1', 'C514.1']],
    'TXM3': [['L504.2', 'L505.1'], ['C514.2', 'L504.2', 'C515.1']],
    'LR_TX_OUT': [['L505.2', 'TP501.1', 'R511.1'], ['TP501.1', 'R510.1'], [(198.30, 88.30), 'C516.1']],
    'PA_IN_PAD': [['R511.2', 'C517.1'], [(194.47, 88.30), 'R512.1']],
    'PA_IN_M': [['C517.2', (191.65, 88.30), 'L506.1'], [(191.65, 88.30), 'C518.1']],
    'PA_RFIN': [['L506.2', 'TP502.1', (191.65, 94.50), (190.60, 94.50), 0.3, 'U502.4'],
                [0.25, (190.20, 94.50), (190.20, 94.00), 'U502.5'], [(191.65, 94.50), 'C519.1']],
    'PA_RFOUT': [[0.25, (185.80, 94.00), (185.80, 95.00)], [0.25, 'U502.14', (185.80, 94.00)],
                 [0.25, 'U502.16', (185.80, 95.00)],
                 ['U502.15', (183.10, 94.50), (183.10, 98.80), (179.90, 98.80), (179.90, 94.50), 'C526.1'],
                 ['L507.2', (184.00, 94.50)], [(179.90, 98.80), 'C525.1']],
    'PA_OUT_M': [['C526.2', 'TP503.1', 'U504.1'], ['TP503.1', 'C527.1']],
    'SW_TX': [['U504.4', (169.30, 92.52), (169.30, 94.50), (169.10, 94.50), 0.16, 'U507.8']],
    'CPL_FWD': [['U504.6', 'R517.1'], [(170.98, 96.00), 'R516.1']],
    'FWD_PAD': [['R517.2', 'C530.1'], [(170.98, 97.90), 'R518.1']],
    'FWD_RF': [['C530.2', (170.98, 100.20), (171.35, 100.40), 0.25, 'U505.6'], [(170.98, 100.20), 'R519.1']],
    'CPL_REV': [['U504.3', 'R522.1'], [(173.03, 91.00), 'R521.1']],
    'REV_PAD': [['R522.2', 'C534.1'], [(173.03, 88.90), 'R523.1']],
    'REV_RF': [['C534.2', (173.03, 86.85), (175.30, 86.85), 0.25, 'U506.6'], [(174.50, 86.85), 'R524.1']],
    'SW_ANT': [[0.16, (168.00, 94.06), (168.00, 93.60), W, (168.00, 88.61), 'L508.1'], [(168.00, 92.60), 'C541.1']],
    'LPF_M': [['L508.2', 'L509.1'], [(164.60, 88.61), 'C542.1']],
    'RF_ANT': [['L509.2', 'J2.1'], [(160.32, 88.61), 'L2.1'], [(160.32, 88.61), 'C543.1']],
    'SW_RX': [[0.16, 'U507.4', (166.90, 94.50), W, (162.30, 94.50), 'FL501.2']],
    'SAW_OUT': [['FL501.5', 'C544.1']],
    'LNA_IN': [['C544.2', (162.30, 103.20), 0.2, 'U508.2']],
    'LNA_RFOUT': [[0.2, 'U508.7', (162.30, 105.90), W, 'C547.1'], [(162.30, 106.15), 'L510.2']],
    'LNA_OUT_DC': [['C547.2', (162.30, 108.00), 'R533.1'],
                   ['FL502.2', (175.90, 105.25), (175.90, 108.00)]],
    'RX_POST': [['R533.2', 'R535.1'], [(180.00, 108.00), 'R534.1'],
                ['FL502.5', (181.10, 105.25), (181.10, 108.00)]],
    'LR_RX_IN': [['R535.2', (198.60, 108.00), 'TP506.1', 'C548.1'], [(183.00, 108.00), 'R536.1']],
    'RXM1': [['C548.2', (198.60, 95.55), 'L511.1'], [(199.80, 95.55), 'C549.1']],
    'LR_RFI': [['L511.2', (202.35, 95.25), 0.25, (203.00, 95.25)]],
    'LR_RFI_HF': [[0.25, (203.00, 96.25), (201.15, 96.25), W, 'L515.1']],
    'LR_RFO_HF': [[0.25, (203.00, 96.75), (202.35, 96.75), (202.35, 97.40), W, 'L512.2', 'L513.1']],
    'HF1': [['L513.2', 'C560.1']],
    'HF2': [['C560.2', 'L514.1'], [(202.35, 102.40), 'C561.1'], ['L514.1', 'C562.1']],
    'HF3': [['L514.2', 'L516.1'], ['C562.2', 'L514.2'], ['C564.2', (201.15, 104.60), (202.35, 104.60)],
            [(202.35, 105.30), 'C565.1']],
    'HF4': [['L515.2', 'C564.1'], [(201.15, 99.20), 'C563.1']],
    'RF_ANT_HF': [['L516.2', (202.35, 109.10), 'J501.1'], [(202.35, 106.50), 'C566.1'],
                  [(202.35, 106.50), 'L517.1']],
}

# Fence vias are not placed in these boxes (fine-pitch fan-outs, where they
# would only crowd the pads).
NO_FENCE = [(201.0, 92.0, 212.4, 98.3)]
FENCE_D, FENCE_DRILL = 0.46, 0.2
FENCE_OFFS = (1.2, 1.0, 0.85, 1.35, 1.5)
FENCE_SHIFTS = (0, 0.25, -0.25, 0.5, -0.5)
FENCE_PITCH = 1.5

def P(x, y): return pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))

def netname(b, short):
    for cand in ('/RF/' + short, short):
        if b.FindNet(cand) is not None:
            return cand
    raise KeyError(short)

def resolve(b, item):
    if isinstance(item, str):
        ref, num = item.split('.')
        f = b.FindFootprintByReference(ref)
        p = next(p for p in f.Pads() if p.GetNumber() == num and p.IsOnLayer(pcbnew.F_Cu))
        return p.GetX() / MM, p.GetY() / MM
    return item

def mitre(pts):
    """Cut every corner of a polyline at 45 degrees (MITRE mm back along each leg)."""
    out = [pts[0]]
    for (x0, y0, w0), (x1, y1, w1), (x2, y2, _) in zip(pts, pts[1:], pts[2:]):
        a, c = math.hypot(x1 - x0, y1 - y0), math.hypot(x2 - x1, y2 - y1)
        cross = (x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1)
        if a < 1e-6 or c < 1e-6 or abs(cross) < 1e-9 or min(a, c) < 2 * MITRE:
            out.append((x1, y1, w1))
            continue
        out.append((x1 - (x1 - x0) / a * MITRE, y1 - (y1 - y0) / a * MITRE, w0))
        out.append((x1 + (x2 - x1) / c * MITRE, y1 + (y2 - y1) / c * MITRE, w1))
    out.append(pts[-1])
    return out

def group(b, name):
    for g in b.Groups():
        if g.GetName() == name:
            return g
    g = pcbnew.PCB_GROUP(b)
    g.SetName(name)
    b.Add(g)
    return g

def clear_groups(b):
    for name in ('rf_lines', 'rf_fence'):
        for g in list(b.Groups()):
            if g.GetName() == name:
                for it in list(g.GetItems()):
                    b.Delete(it)
                b.Delete(g)

def draw(b):
    g = group(b, 'rf_lines')
    segs = []
    for short, paths in LINES.items():
        net = b.FindNet(netname(b, short))
        for path in paths:
            w, pts = W, []
            for it in path:
                if isinstance(it, (int, float)):
                    w = it
                    if pts:
                        pts[-1] = pts[-1][:2] + (w,)
                    continue
                x, y = resolve(b, it)
                pts.append((x, y, w))
            for (x0, y0, w0), (x1, y1, _) in zip(*(lambda m: (m, m[1:]))(mitre(pts))):
                if math.hypot(x1 - x0, y1 - y0) < 1e-4:
                    continue
                t = pcbnew.PCB_TRACK(b)
                t.SetStart(P(x0, y0)); t.SetEnd(P(x1, y1))
                t.SetWidth(int(w0 * MM)); t.SetLayer(pcbnew.F_Cu); t.SetNet(net); t.SetLocked(True)
                b.Add(t); g.AddItem(t)
                segs.append((x0, y0, x1, y1, w0, net.GetNetname()))
    return segs

def fence(b, segs):
    g = group(b, 'rf_fence')
    gnd = b.FindNet('GND')
    edge = b.GetBoardEdgesBoundingBox()
    ex0, ey0, ex1, ey1 = edge.GetLeft() / MM + 0.6, edge.GetTop() / MM + 0.6, edge.GetRight() / MM - 0.6, edge.GetBottom() / MM - 0.6
    items = [t for t in b.GetTracks()] + [p for f in b.GetFootprints() for p in f.Pads()]
    holes = [(t.GetX() / MM, t.GetY() / MM, t.GetDrill() / MM) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    holes += [(p.GetX() / MM, p.GetY() / MM, p.GetDrillSize().x / MM) for f in b.GetFootprints() for p in f.Pads()
              if p.GetDrillSize().x > 0]
    rf = {n for n in (netname(b, s) for s in LINES)}
    r = FENCE_D / 2
    keepouts = [z for z in list(b.Zones()) + [z for f in b.GetFootprints() for z in f.Zones()]
                if z.GetIsRuleArea() and z.GetDoNotAllowVias()]

    def ok(x, y, own):
        if not (ex0 < x < ex1 and ey0 < y < ey1):
            return False
        if any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in NO_FENCE):
            return False
        if any(math.hypot(x - hx, y - hy) < (FENCE_DRILL + hd) / 2 + 0.5 for hx, hy, hd in holes):
            return False
        pt = P(x, y)
        if any(z.Outline().Collide(pt, int(r * MM)) for z in keepouts):
            return False
        for it in items:
            n = it.GetNetname()
            if it.Type() == pcbnew.PCB_PAD_T and it.GetDrillSize().x == 0 and n == 'GND':
                if it.HitTest(pt, int(r * MM)):
                    return False          # no via in an SMD pad
                continue
            if n == 'GND':
                continue
            # Other RF lines keep their pour keep-back clear; the fenced line itself may have its
            # vias inside its own keep-back (they tie straight to In1).
            clr = 0.25 if n == own else 0.5 + 0.1 if n in rf else 0.2
            if any(it.IsOnLayer(l) for l in (pcbnew.F_Cu, pcbnew.B_Cu)) and it.HitTest(pt, int((r + clr) * MM)):
                return False
        return True

    placed = 0
    for x0, y0, x1, y1, w, own in segs:
        L = math.hypot(x1 - x0, y1 - y0)
        if w < 0.15 or L < 0.3:
            continue
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        n = max(1, int(math.ceil(L / FENCE_PITCH)))
        for k in range(n + 1):
            for side in (1, -1):
                spot = next(((x0 + ux * s - uy * off * side, y0 + uy * s + ux * off * side)
                             for ds in FENCE_SHIFTS for off in FENCE_OFFS
                             for s in [L * k / n + ds] if -0.3 <= s <= L + 0.3
                             and ok(x0 + ux * s - uy * off * side, y0 + uy * s + ux * off * side, own)), None)
                if spot:
                    x, y = spot
                    v = pcbnew.PCB_VIA(b)
                    v.SetPosition(P(x, y)); v.SetWidth(int(FENCE_D * MM)); v.SetDrill(int(FENCE_DRILL * MM))
                    v.SetNet(gnd); v.SetLocked(True)
                    b.Add(v); g.AddItem(v)
                    holes.append((x, y, FENCE_DRILL))
                    items.append(v)
                    placed += 1
    return placed

if __name__ == '__main__':
    b = pcbnew.LoadBoard(PCB)
    clear_groups(b)
    segs = draw(b)
    nv = fence(b, segs) if '--no-fence' not in sys.argv else 0
    b.BuildConnectivity()
    pcbnew.SaveBoard(PCB, b)
    print('rf segments', len(segs), 'fence vias', nv)
