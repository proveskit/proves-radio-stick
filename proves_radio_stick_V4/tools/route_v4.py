#!/usr/bin/env python3
"""Route everything on the V4 board that rf_lines.py does not draw.

  python3 route_v4.py prep <drc.json>   drop dangling V3 stubs, lay the PA_VCC run, lock all copper
  python3 route_v4.py dsn <out.dsn>     Specctra export without the outer pours; RF copper keeps
                                        0.5 mm from new wiring
  python3 route_v4.py ses <in.ses>      import the routed session
  python3 route_v4.py finish            GND stitching over the new section, refill
  python3 route_v4.py close <drc.json>  maze_v4 for every open connection

KiCad 10 python; edits ../proves_radio_stick_V4.kicad_pcb in place.
"""
import json, math, os, re, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, '..', 'proves_radio_stick_V4.kicad_pcb')
MM = 1e6
RF_ZONE = (151.1, 84.3, 212.6, 117.19)

def P(x, y): return pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))

def pad_xy(b, ref, num):
    p = next(p for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber() == num)
    return p.GetX() / MM, p.GetY() / MM

def track(b, net, layer, w, pts):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(P(x0, y0)); t.SetEnd(P(x1, y1))
        t.SetLayer(layer); t.SetWidth(int(w * MM)); t.SetNet(b.FindNet(net)); t.SetLocked(True)
        b.Add(t)

def via(b, net, x, y, d=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(P(x, y)); v.SetWidth(int(d * MM)); v.SetDrill(int(drill * MM))
    v.SetNet(b.FindNet(net)); v.SetLocked(True)
    b.Add(v)

PA = '/RF/PA_VCC'

def pa_vcc(b):
    """Review section 3: U503 -> 1.0 mm B.Cu north on x 194.2 -> west on y 87.0 (above the
    PA square) -> up to the L507 cold-end cap column; taps for C529 and Vbias pin 1."""
    if any(t.GetNetname() == PA for t in b.GetTracks()):
        return
    x5, y5 = pad_xy(b, 'U503', '5')
    x6, y6 = pad_xy(b, 'U503', '6')
    tx, ty = pad_xy(b, 'TP507', '1')
    track(b, PA, pcbnew.F_Cu, 0.6, [(x6, y6), (x5, y5), (195.6, y5)])
    track(b, PA, pcbnew.F_Cu, 1.0, [(195.6, y5), (tx, ty)])
    for y in (ty - 0.5, ty + 0.5):
        via(b, PA, 195.0, y)
        track(b, PA, pcbnew.F_Cu, 0.6, [(195.6, y5), (195.0, y)])
    track(b, PA, pcbnew.B_Cu, 1.0, [(195.0, ty - 0.5), (195.0, ty + 0.5)])
    track(b, PA, pcbnew.B_Cu, 1.0, [(195.0, ty - 0.5), (194.2, ty - 1.3), (194.2, 87.8), (193.4, 87.0),
                                    (182.3, 87.0)])
    for y in (86.55, 87.45):
        via(b, PA, 182.3, y)
    # F.Cu cap column: 22u/10u at the top, 100 pF nearest L507 (R11 order).
    c23 = pad_xy(b, 'C523', '1')
    l07 = pad_xy(b, 'L507', '1')
    track(b, PA, pcbnew.F_Cu, 0.8, [(183.45, c23[1]), (183.45, l07[1])])
    track(b, PA, pcbnew.F_Cu, 0.8, [(182.3, 86.55), (182.3, 87.45), (183.45, 87.45)])
    for ref in ('C524', 'C521', 'C522', 'C523'):
        x, y = pad_xy(b, ref, '1')
        track(b, PA, pcbnew.F_Cu, 0.5, [(x, y), (183.45, y)])
    # C529 22 uF: its own via onto the B.Cu run.
    x, y = pad_xy(b, 'C529', '1')
    via(b, PA, x, 87.0)
    track(b, PA, pcbnew.F_Cu, 0.8, [(x, y), (x, 87.0)])
    # Vbias pin 1 and C520 from a via on the B.Cu run (outside the PA square).
    px, py = pad_xy(b, 'U502', '1')
    via(b, PA, 194.2, py)
    track(b, PA, pcbnew.F_Cu, 0.4, [(194.2, py), (px + 1.0, py)])
    track(b, PA, pcbnew.F_Cu, 0.25, [(px + 1.0, py), (px, py)])

F, B = pcbnew.F_Cu, pcbnew.B_Cu
# Fan-outs at fine-pitch pads that a grid router cannot place: (net, layer, width, points).
HAND = [
    # LR2021 SPI/DIO: pins 24..18 to the two staggered 470R rows (R22), 45-degree fan.
    ('/RF/LR_NSS', F, 0.2, [(203.85, 92.55), (203.85, 91.95), (203.25, 91.35), (203.25, 91.11)]),
    ('/RF/LR_SCK', F, 0.2, [(204.35, 92.55), (204.35, 91.95), (203.875, 91.475), (203.875, 89.11)]),
    ('/RF/LR_MOSI', F, 0.2, [(204.85, 92.55), (204.85, 91.95), (204.5, 91.6), (204.5, 91.11)]),
    ('/RF/LR_MISO', F, 0.2, [(205.35, 92.55), (205.35, 91.95), (205.125, 91.725), (205.125, 89.11)]),
    ('/RF/LR_NRESET', F, 0.2, [(205.85, 92.55), (205.85, 91.95), (205.75, 91.85), (205.75, 91.11)]),
    ('/RF/LR_DIO5', F, 0.2, [(206.35, 92.55), (206.35, 91.95), (206.375, 91.925), (206.375, 89.11)]),
    ('/RF/LR_DIO6', F, 0.2, [(206.85, 92.55), (206.85, 91.95), (207.0, 91.8), (207.0, 91.11)]),
    ('/RF/LR_VBAT', F, 0.25, [(207.35, 92.55), (207.35, 92.1), (207.65, 91.8), (208.05, 91.4)]),
    ('/RF/LR_BUSY', F, 0.2, [(203.15, 93.25), (202.6, 93.25), (202.6, 89.11)]),
    # VDCC (pin 26) drops to C503 on B.Cu beside the pin (R6); the rest of VDCC is maze-routed.
    ('/RF/LR_VDCC', F, 0.2, [(203.15, 93.75), (202.32, 93.75)]),
    ('/RF/LR_VDCC', B, 0.25, [(202.32, 93.75), (202.1, 93.18)]),
    # SIMO switch nodes straight to L501 (2.1 mm, R1).
    ('/RF/LR_LXA', F, 0.3, [(208.05, 93.25), (211.0, 93.25), (211.0, 92.963)]),
    ('/RF/LR_LXB', F, 0.3, [(208.05, 94.25), (211.0, 94.25), (211.0, 94.537)]),
    # REV detector supply over the top of U506 to its caps and a +3V3 via; REV_VOUT down the right.
    ('+3V3', F, 0.2, [(175.762, 85.55), (175.762, 84.9), (178.75, 84.9), (179.32, 85.55), (179.32, 86.65)]),
    ('/RF/REV_VOUT', F, 0.2, [(177.438, 85.55), (178.15, 85.55), (178.6, 86.0), (178.6, 87.3), (179.05, 87.75),
                              (179.29, 87.75)]),
    # LR2021 right-side pins: VPAX1/VDCC1 drop to B.Cu caps, LNA_SD/RF_LR_TX escape below them.
    ('/RF/LR_VPAX1', F, 0.2, [(208.05, 94.75), (210.1, 94.75), (210.1, 94.85)]),
    ('/RF/LR_VDCC1', F, 0.2, [(208.05, 95.25), (209.4, 95.25), (209.4, 95.45)]),
    ('/RF/LR_VPAX1', B, 0.25, [(210.1, 94.85), (210.52, 95.2)]),
    ('/RF/LR_VDCC1', B, 0.25, [(209.4, 95.45), (209.9, 96.4), (210.52, 96.4)]),
    ('/RF/LNA_SD', F, 0.2, [(208.05, 95.75), (208.9, 95.75), (209.3, 96.15), (209.3, 96.45)]),
    ('/RF/RF_LR_TX', F, 0.2, [(208.05, 96.25), (208.75, 96.25), (208.75, 97.3)]),
    # PA bias resistor R514 from the Vbias feed, round C520's GND pad and under R514.
    ('/RF/PA_VCC', F, 0.3, [(190.7, 96.0), (190.7, 97.5), (191.0, 97.8), (191.0, 98.9), (190.6, 99.3),
                            (188.38, 99.3), (188.38, 98.3)]),
    # REV detector GND: pins 2 and 5 meet at a via under U506; R524 to the fence via beside it.
    ('GND', F, 0.2, [(175.762, 86.2), (177.438, 86.2)]),
    ('GND', F, 0.25, [(174.5, 85.09), (173.03, 85.57)]),
    # U503 GND pin to a via, and C79's GND pad on B.Cu to the same via.
    ('GND', F, 0.3, [(199.037, 113.8), (200.0, 113.8)]),
    ('GND', B, 0.25, [(200.0, 113.8), (200.72, 113.1), (200.72, 112.5)]),
    # LS-12 RC caps under U1 pins 58/59: a via off each pin end, B.Cu to the cap, GND via between the caps.
    ('RF_FWD_DET', F, 0.2, [(229.875, 101.35), (230.85, 101.35), (230.95, 101.3)]),
    ('RF_FWD_DET', B, 0.2, [(230.95, 101.3), (229.88, 101.25)]),
    ('RF_REF_DET', F, 0.2, [(229.875, 100.85), (230.7, 100.85), (231.1, 100.5)]),
    ('RF_REF_DET', B, 0.2, [(231.1, 100.5), (230.85, 100.3), (229.88, 100.3)]),
    ('GND', B, 0.25, [(228.92, 100.3), (228.2, 100.775), (228.92, 101.25)]),
    # +3V3 plane vias: the QPC1022 VDD cap, and V3's RST pull-up R5 under L501.
    ('+3V3', F, 0.2, [(168.45, 95.4), (168.95, 95.25)]),
    ('+3V3', B, 0.25, [(211.71, 93.4), (212.35, 93.4)]),
    # VPAX pin 2 is boxed in by VR_PA and XTA: a via under NC pin 3, then C505 on B.Cu.
    ('/RF/LR_VPAX', F, 0.2, [(204.35, 97.45), (204.35, 98.0), (204.6, 98.25), (204.85, 98.25)]),
    ('/RF/LR_VPAX', B, 0.25, [(204.85, 98.25), (204.35, 98.72)]),
    # TCXO: XTA and VTCXO fan down without crossing; TCXO_VCC hops on B.Cu under TCXO_OUT (R8).
    ('/RF/LR_XTA', F, 0.2, [(205.35, 97.45), (205.35, 98.6), (205.8, 99.05), (205.8, 99.415)]),
    ('/RF/LR_VTCXO', F, 0.2, [(206.35, 97.45), (206.35, 98.6), (207.0, 99.25), (207.0, 99.565)]),
    ('/RF/TCXO_OUT', F, 0.2, [(205.8, 100.385), (205.8, 101.4), (206.3, 101.9), (208.05, 101.9)]),
    ('/RF/TCXO_VCC', F, 0.25, [(207.0, 100.535), (207.6, 100.95)]),
    ('/RF/TCXO_VCC', B, 0.25, [(207.6, 100.95), (206.9, 102.55)]),
    ('/RF/TCXO_VCC', F, 0.25, [(206.9, 102.55), (206.78, 103.3), (208.05, 103.3)]),
    # LNA shutdown: U508 pin 6 to a via, B.Cu under the R530 stub to R531.
    ('/RF/LNA_SD_R', F, 0.15, [(161.8, 105.44), (161.8, 105.8), (161.45, 106.15)]),
    ('/RF/LNA_SD_R', B, 0.2, [(161.45, 106.15), (160.0, 106.15), (158.4, 104.25)]),
    ('/RF/LNA_SD_R', F, 0.2, [(158.4, 104.25), (158.4, 104.89)]),
    # QPC1022 DC pins to their caps (R17); GND corner pads to their own vias.
    ('+3V3', F, 0.15, [(168.4, 94.9), (168.45, 95.4), (168.52, 96.0)]),
    ('/RF/SW_CTRL', F, 0.15, [(167.6, 94.9), (167.6, 95.35), (166.35, 95.35), (166.35, 95.92)]),
    ('/RF/SW_EN', F, 0.15, [(168.0, 94.9), (168.0, 96.7), (167.6, 97.1), (167.42, 97.3)]),
    ('GND', F, 0.15, [(168.4, 94.1), (168.65, 93.55), (168.65, 93.3)]),
    ('GND', F, 0.15, [(167.6, 94.1), (167.35, 93.6), (167.35, 93.45)]),
    # R14/R15 (LS-10, moved to x >= 210 on B.Cu) back onto V3's +3V3 stub.
    ('+3V3', B, 0.25, [(210.6, 89.31), (212.6, 89.31)]),
    ('+3V3', F, 0.25, [(212.6, 89.31), (213.45, 89.32)]),
]
HAND_VIAS = [('/RF/LR_VDCC', 202.32, 93.75), ('+3V3', 178.75, 84.9), ('GND', 168.65, 93.3),
             ('/RF/LR_VPAX1', 210.1, 94.85), ('/RF/LR_VDCC1', 209.4, 95.45), ('/RF/LNA_SD', 209.3, 96.45),
             ('/RF/RF_LR_TX', 208.75, 97.3), ('GND', 176.6, 86.2), ('+3V3', 168.95, 95.25), ('+3V3', 212.35, 93.4), ('RF_FWD_DET', 230.95, 101.3), ('RF_REF_DET', 231.1, 100.5),
             ('GND', 228.2, 100.775), ('GND', 200.0, 113.8), ('/RF/LR_VPAX', 204.85, 98.25), ('/RF/TCXO_VCC', 207.6, 100.95), ('/RF/TCXO_VCC', 206.9, 102.55),
             ('/RF/LNA_SD_R', 161.45, 106.15), ('/RF/LNA_SD_R', 158.4, 104.25),
             ('GND', 167.35, 93.45), ('+3V3', 212.6, 89.31)]

def ep_ties(b):
    """GND pins on the RF sides of U501/U502 tied straight into the exposed pad (the RF pour
    keep-back stops the F.Cu pour from reaching the pins beside the RF pins)."""
    for ref in ('U501', 'U502'):
        f = b.FindFootprintByReference(ref)
        ep = max((p for p in f.Pads() if p.GetNetname() == 'GND' and p.IsOnLayer(F)),
                 key=lambda p: p.GetSize().x)
        cx, cy = ep.GetX() / MM, ep.GetY() / MM
        half = ep.GetSize().x / MM / 2 - 0.1
        for p in f.Pads():
            if p is ep or p.GetNetname() != 'GND' or not p.IsOnLayer(F) or p.GetDrillSize().x:
                continue
            x, y = p.GetX() / MM, p.GetY() / MM
            if abs(x - cx) <= abs(y - cy):
                continue      # top/bottom pins reach the pour
            end = (cx + math.copysign(half, x - cx), y)
            track(b, 'GND', F, 0.25, [(x, y), end])

def hand(b):
    if any(t.GetNetname() == '/RF/LR_NSS' for t in b.GetTracks()):
        return
    for net, layer, w, pts in HAND:
        track(b, net, layer, w, pts)
    for net, x, y in HAND_VIAS:
        via(b, net, x, y, 0.46, 0.2)
    ep_ties(b)

def drop_dangling(b, drc_json):
    stale = {i['uuid'] for v in json.load(open(drc_json))['violations']
             if v['type'] in ('track_dangling', 'via_dangling') for i in v['items']}
    n = 0
    for t in list(b.GetTracks()):
        if t.m_Uuid.AsString() in stale:
            b.Delete(t); n += 1
    return n

def drop_fence_conflicts(b):
    """Fence vias that the PA_VCC run or the hand fan-outs now overlap."""
    pa = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() != 'GND'
          and t.GetNetClassName() != 'RF']
    for g in b.Groups():
        if g.GetName() != 'rf_fence':
            continue
        for v in list(g.GetItems()):
            if any(t.HitTest(v.GetPosition(), int((0.28 + 0.25) * MM)) for t in pa):
                b.Delete(v)

def prep(b, drc_json):
    print('dropped dangling', drop_dangling(b, drc_json))
    pa_vcc(b)
    hand(b)
    drop_fence_conflicts(b)
    for t in b.GetTracks():
        t.SetLocked(True)

def dsn(b, out):
    for z in list(b.Zones()):
        if not z.GetIsRuleArea() and z.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu):
            b.Delete(z)
    assert pcbnew.ExportSpecctraDSN(b, out)
    s = open(out).read()
    s = s.replace('(clearance 37.5 (type smd_smd))',
                  '(clearance 37.5 (type smd_smd))\n      (clearance 200 (type via_via))')
    # New wiring keeps the 0.5 mm pour keep-back from RF copper: raise the RF class clearance.
    i = s.index('(class RF ')
    j = s.index('(clearance', i)
    s = s[:j] + '(clearance 500)' + s[s.index(')', j) + 1:]
    open(out, 'w').write(s)

def ses(b, ses_in):
    assert pcbnew.ImportSpecctraSES(b, ses_in)
    b.BuildConnectivity()

STITCH = 2.5

def stitch(b):
    """GND vias on a 2.5 mm grid over the RF section, where F.Cu, B.Cu and In1 all have
    GND fill around the via (R24), plus one in each GND fill fragment without a via."""
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    gz = lambda layer: [z for z in b.Zones() if z.GetNetname() == 'GND' and z.GetLayer() == layer
                        and not z.GetIsRuleArea()]
    need = [gz(pcbnew.F_Cu), gz(pcbnew.B_Cu), gz(pcbnew.In1_Cu)]
    in2 = [z for z in b.Zones() if z.GetLayer() == pcbnew.In2_Cu and not z.GetIsRuleArea()]
    holes = [(t.GetX() / MM, t.GetY() / MM) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    holes += [(p.GetX() / MM, p.GetY() / MM) for f in b.GetFootprints() for p in f.Pads() if p.GetDrillSize().x > 0]
    ring = [(0.0, 0.0)] + [(0.55 * math.cos(a * math.pi / 4), 0.55 * math.sin(a * math.pi / 4)) for a in range(8)]

    def ok(x, y):
        return all((x - hx) ** 2 + (y - hy) ** 2 > 1.0 for hx, hy in holes) and \
            all(any(z.HitTestFilledArea(z.GetLayer(), P(x + dx, y + dy)) for z in zs)
                for zs in need for dx, dy in ring) and \
            any(z.HitTestFilledArea(z.GetLayer(), P(x + dx, y + dy)) for z in in2 for dx, dy in ring)

    added = 0
    y = RF_ZONE[1] + 1.0
    while y < RF_ZONE[3] - 0.6:
        x = RF_ZONE[0] + 1.0
        while x < RF_ZONE[2]:
            if ok(x, y):
                via(b, 'GND', x, y); holes.append((x, y)); added += 1
            x += STITCH
        y += STITCH
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        for z in gz(layer):
            polys = z.GetFilledPolysList(layer)
            for k in range(polys.OutlineCount()):
                bb = polys.Outline(k).BBox()
                x0, y0, x1, y1 = bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM
                if x0 > RF_ZONE[2]:
                    continue
                inside = lambda hx, hy: polys.Outline(k).PointInside(P(hx, hy))
                if any(inside(hx, hy) for hx, hy in holes):
                    continue
                spots = [(x0 + i * 0.1, y0 + j * 0.1) for i in range(int((x1 - x0) / 0.1) + 1)
                         for j in range(int((y1 - y0) / 0.1) + 1)]
                spot = next(((x, y) for x, y in spots if inside(x, y) and ok(x, y)), None)
                if spot:
                    via(b, 'GND', *spot); holes.append(spot); added += 1
    return added

def silk(b):
    """Board name to V4; RF passives and probe pads lose their silk refs (no silk on RF
    pads or lines, R23); ICs, connectors and filters keep theirs. Idempotent."""
    for d in b.GetDrawings():
        if d.GetClass() == 'PCB_TEXT' and d.GetText().startswith('PROVES Radio Stick V3'):
            d.SetText('PROVES Radio Stick V4\nSTM32U575 + LR2021, 2026')
    for f in b.GetFootprints():
        ref = f.GetReference()
        if re.match(r'(C|R|L|FB|TP|RT)\d+$', ref) and f.GetX() / MM < RF_ZONE[2]:
            f.Reference().SetVisible(False)

def drop_hole_clashes(b, gap=0.5):
    """Delete GND stitching vias whose hole sits within gap of a PTH pad's hole (J2's legs)."""
    holes = [(p.GetX(), p.GetY(), p.GetDrillSize().x) for f in b.GetFootprints() for p in f.Pads()
             if p.GetDrillSize().x > 0]
    gone = 0
    for v in [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == 'GND']:
        if any(math.hypot(v.GetX() - x, v.GetY() - y) < (v.GetDrill() + d) / 2 + gap * MM for x, y, d in holes):
            b.Delete(v)
            gone += 1
    return gone

def finish(b):
    silk(b)
    print('stitching vias', stitch(b))
    print('dropped vias by PTH holes', drop_hole_clashes(b))
    b.BuildConnectivity()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())

def close(drc_json):
    import maze_v4
    maze_v4.close_from_drc(drc_json)

if __name__ == '__main__':
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == 'close':
        close(*args)
        sys.exit(0)
    b = pcbnew.LoadBoard(PCB)
    {'prep': prep, 'dsn': dsn, 'ses': ses, 'finish': finish}[cmd](b, *args)
    if cmd != 'dsn':
        pcbnew.SaveBoard(PCB, b)
    print(cmd, 'ok: tracks', len(b.GetTracks()), 'zones', len(list(b.Zones())))
