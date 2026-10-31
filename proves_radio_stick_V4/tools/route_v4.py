#!/usr/bin/env python3
"""Route everything on the V4 board that rf_lines.py does not draw.

  python3 route_v4.py prep <drc.json>   drop dangling V3 stubs, lay the PA_VCC run, lock all copper
  python3 route_v4.py dsn <out.dsn>     Specctra export without the outer pours; RF copper keeps
                                        0.5 mm from new wiring
  python3 route_v4.py ses <in.ses>      import the routed session
  python3 route_v4.py finish            GND stitching over the new section, refill
  python3 route_v4.py close <drc.json>  maze_v4 for every open connection
  python3 route_v4.py tidy <drc.json>   drop the tracks and vias DRC calls dangling (rip-up leftovers), refill

KiCad 10 python; edits ../proves_radio_stick_V4.kicad_pcb in place.
"""
import json, math, os, re, sys
import pcbnew
import v4_zones
from v4_outline import BANDS, BAND_IN, BAND_OUT, BOARD, PA_BANDS

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, '..', 'proves_radio_stick_V4.kicad_pcb')
MM = 1e6
RF_ZONE = (151.1, 84.3, 212.6, 117.19)

def P(x, y): return pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))

def pad_xy(b, ref, num):
    p = next(p for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber() == num)
    return p.GetX() / MM, p.GetY() / MM

def track(b, net, layer, w, pts):
    made = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(P(x0, y0)); t.SetEnd(P(x1, y1))
        t.SetLayer(layer); t.SetWidth(int(w * MM)); t.SetNet(b.FindNet(net)); t.SetLocked(True)
        b.Add(t)
        made.append(t)
    return made

def via(b, net, x, y, d=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(P(x, y)); v.SetWidth(int(d * MM)); v.SetDrill(int(drill * MM))
    v.SetNet(b.FindNet(net)); v.SetLocked(True)
    b.Add(v)

PA = '/RF/PA_VCC'
RUN_Y = 87.4         # B.Cu PA_VCC run: its copper stops 0.5 mm below the B.Cu PA band (v4_outline.BANDS)

def pa_vcc(b):
    """Review section 3: U503 -> 1.0 mm B.Cu north on x 194.2 -> west on y 87.4 (above the
    PA square, below the B.Cu edge band) -> up to the L507 cold-end cap column; taps for C529 and Vbias pin 1."""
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
    track(b, PA, pcbnew.B_Cu, 1.0, [(195.0, ty - 0.5), (194.2, ty - 1.3), (194.2, 88.2), (193.4, RUN_Y),
                                    (182.3, RUN_Y)])
    for y in (RUN_Y - 0.45, RUN_Y + 0.45):
        via(b, PA, 182.3, y)
    # F.Cu cap column: 22u/10u at the top, 100 pF nearest L507 (R11 order).
    c23 = pad_xy(b, 'C523', '1')
    l07 = pad_xy(b, 'L507', '1')
    track(b, PA, pcbnew.F_Cu, 0.8, [(183.45, c23[1]), (183.45, l07[1])])
    track(b, PA, pcbnew.F_Cu, 0.8, [(182.3, RUN_Y - 0.45), (182.3, RUN_Y + 0.45), (183.45, RUN_Y + 0.45)])
    for ref in ('C524', 'C521', 'C522', 'C523'):
        x, y = pad_xy(b, ref, '1')
        track(b, PA, pcbnew.F_Cu, 0.5, [(x, y), (183.45, y)])
    # C529 22 uF sits on B.Cu with its PA_VCC pad centred on the y 87.4 run (LR-12 moved it off F.Cu).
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
    # REV detector supply over the top of U506 to its caps; its +3V3 via sits in C536's pad, below the B.Cu PA band.
    ('+3V3', F, 0.2, [(175.762, 85.55), (175.762, 84.9), (178.75, 84.9), (179.32, 85.55), (179.32, 86.8)]),
    ('/RF/REV_VOUT', F, 0.2, [(177.438, 85.55), (178.15, 85.55), (178.6, 86.0), (178.6, 87.3), (179.05, 87.75),
                              (179.29, 87.75)]),
    # LR2021 right-side pins: VPAX1/VDCC1 drop to B.Cu caps under the pin ends, whose GND
    # pads strap west onto U501's B.Cu EP pad (LR-01b); LNA_SD/RF_LR_TX escape below them.
    ('/RF/LR_VPAX1', F, 0.2, [(208.05, 94.75), (210.1, 94.75), (210.1, 94.85)]),
    ('/RF/LR_VDCC1', F, 0.2, [(208.05, 95.25), (209.4, 95.25), (209.4, 95.45)]),
    ('/RF/LR_VPAX1', B, 0.25, [(210.1, 94.85), (209.43, 94.75)]),
    ('/RF/LR_VDCC1', B, 0.25, [(209.4, 95.45), (209.43, 96.0)]),
    ('GND', B, 0.3, [(208.47, 94.75), (207.3, 94.75)]),
    ('GND', B, 0.3, [(208.47, 96.0), (207.3, 96.0)]),
    ('/RF/LNA_SD', F, 0.2, [(208.05, 95.75), (209.0, 95.75), (209.9, 96.65), (209.9, 96.75)]),
    ('/RF/RF_LR_TX', F, 0.2, [(208.05, 96.25), (208.75, 96.25), (208.75, 97.3)]),
    # PA bias: R514 from the Vbias feed above it, IREF down the left of the PA, IREF_M under both
    # resistors. Laid before the GND via ring so the ring leaves them a channel.
    ('/RF/PA_VCC', F, 0.25, [(190.7, 96.0), (190.7, 97.2), (190.4, 97.5), (188.375, 97.5), (188.375, 98.3)]),
    ('/RF/PA_IREF', F, 0.2, [(186.037, 96.0), (185.7, 96.0), (185.7, 97.2), (186.825, 98.3)]),
    ('/RF/PA_IREF_M', F, 0.2, [(185.175, 98.3), (185.175, 99.15), (190.025, 99.15), (190.025, 98.3)]),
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
    ('/RF/SW_CTRL', F, 0.2, [(166.35, 95.92), (165.65, 95.92)]),      # LR-04: via west of C539
    ('/RF/SW_EN', F, 0.15, [(168.0, 94.97), (168.0, 96.7), (167.6, 97.1), (167.42, 97.3)]),
    ('GND', F, 0.15, [(168.4, 94.1), (168.65, 93.55), (168.65, 93.3)]),
    ('GND', F, 0.15, [(167.6, 94.1), (167.35, 93.6), (167.35, 93.45)]),
    # MCU-end escapes for SPI1 SCK (pin 30) and MISO (pin 31), as V3 had them: the maze then starts
    # from their vias instead of fighting for the 0.5 mm pin pitch (LR-02).
    ('SPI1_SCK', F, 0.2, [(218.2, 106.525), (218.2, 107.576), (218.468, 107.844), (218.468, 108.579),
                          (217.766, 109.28), (216.151, 109.28)]),
    ('SPI1_MISO', F, 0.2, [(218.7, 106.525), (218.7, 107.543), (219.026, 107.869), (219.026, 108.203)]),
    # MCU-end escapes for RF1_RST (pin 2, to R5 on B.Cu) and RF1_IO1 (pin 95), as V3 routed them.
    ('RF1_RST', F, 0.2, [(214.525, 93.35), (214.434, 93.441), (213.35, 93.441), (212.966, 93.825)]),
    ('RF1_RST', B, 0.2, [(212.966, 93.825), (212.806, 93.985), (211.275, 93.985), (210.69, 93.4)]),
    # MCU VSS pin 99: the IO1 escape and two +3V3 vias box its pour in, so it gets its own via.
    ('GND', F, 0.25, [(216.7, 90.6), (216.7, 90.2)]),
    ('RF1_IO1', F, 0.2, [(218.7, 91.175), (218.7, 90.37), (218.402, 90.072), (217.806, 90.072), (217.502, 89.769),
                         (217.502, 88.088), (216.961, 87.547)]),
    # PA_TEMP (pin 26, new in V4): V3's pin 27 GND fan-out fills the outside of the pin, so it
    # escapes inward to a via between the +3V3 diagonal on F.Cu and the SPI fan on B.Cu.
    ('PA_TEMP', F, 0.2, [(216.2, 106.0), (216.2, 105.53), (216.5, 105.23)]),
    # R14/R15 (LS-10, moved to x >= 210 on B.Cu) back onto V3's +3V3 stub.
    ('+3V3', B, 0.25, [(210.6, 89.31), (212.6, 89.31)]),
    ('+3V3', F, 0.25, [(212.6, 89.31), (213.45, 89.32)]),
]
# The REV detector's +3V3 via (179.32, 86.8) is a filled via in C536's +3V3 pad, its ring 0.17 mm
# below the B.Cu PA band (r4 had it at (178.75, 84.9) in a 1.7 mm gap in that band).
HAND_VIAS = [('/RF/LR_VDCC', 202.32, 93.75), ('+3V3', 179.32, 86.8), ('GND', 168.65, 93.3),
             ('/RF/LR_VPAX1', 210.1, 94.85), ('/RF/LR_VDCC1', 209.4, 95.45), ('/RF/LNA_SD', 209.9, 96.75), ('/RF/SW_CTRL', 165.65, 95.92),
             ('/RF/RF_LR_TX', 208.75, 97.3), ('GND', 176.6, 86.2), ('+3V3', 168.95, 95.25), ('+3V3', 212.35, 93.4), ('RF_FWD_DET', 230.95, 101.3), ('RF_REF_DET', 231.1, 100.5),
             ('GND', 228.2, 100.775), ('GND', 200.0, 113.8), ('/RF/LR_VPAX', 204.85, 98.25), ('/RF/TCXO_VCC', 207.6, 100.95), ('/RF/TCXO_VCC', 206.9, 102.55),
             ('/RF/LNA_SD_R', 161.45, 106.15), ('/RF/LNA_SD_R', 158.4, 104.25),
             ('GND', 167.35, 93.45), ('+3V3', 212.6, 89.31), ('SPI1_SCK', 216.151, 109.28),
             ('SPI1_MISO', 219.026, 108.203), ('RF1_RST', 212.966, 93.825), ('GND', 216.7, 90.2), ('RF1_IO1', 216.961, 87.547),
             ('PA_TEMP', 216.5, 105.23)]

# The 470R rows' MCU side (LR-02): every pad 1 drops to its own via above the rows, lower-row
# nets up the channels between the upper-row parts to y 87.35, upper-row nets to y 86.6.
ROW_VIAS = [('SPI1_CS0', 203.25, 90.09, 87.35), ('SPI1_MOSI', 204.5, 90.09, 87.35), ('RF1_RST', 205.75, 90.09, 87.35),
            ('RF1_IO2', 207.0, 90.09, 87.35), ('RF1_IO0', 202.6, 88.09, 86.6), ('SPI1_SCK', 203.875, 88.09, 86.6),
            ('SPI1_MISO', 205.125, 88.09, 86.6), ('RF1_IO1', 206.375, 88.09, 86.6)]
HAND += [(net, F, 0.2, [(x, y0), (x, y1)]) for net, x, y0, y1 in ROW_VIAS]
HAND_VIAS += [(net, x, y1) for net, x, y0, y1 in ROW_VIAS]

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

# GND vias placed before the maze router, so it routes round them (layout review LR-05,
# LR-07, LR-08, LR-09, LR-12). ref -> furthest via centre from the GND pad centre, mm; every
# other GND pad in the RF half gets one within 0.8 mm (the fine-pitch ICs use their EP vias).
PAD_VIAS = {r: 0.5 for r in (
    'C501 C502 C503 C505 C507 C508 C509 C510 C513 C515 C518 C519 C520 C521 C522 C523 C524 C525 '
    'C527 C529 C532 C533 C536 C537 C538 C539 C540 C545 C546 C549 C561 C565 C566 R510 R512 R516 '
    'R518 R519 R521 R523 R524 R534 R536 L2 Y501 U505 U506 FL501 FL502').split()}
PAD_VIAS.update({'C541': 0.3, 'C542': 0.3, 'C543': 0.3})          # LPF shunts (R18)
PAD_VIAS.update({'TP50%d' % i: 0.9 for i in range(1, 7)})         # probe GND pads
SECOND_VIA = {'C541': 0.6, 'C542': 0.6, 'C543': 0.6, 'C524': 0.7, 'C525': 0.7}
PA_RING_N = 16         # R14: >= 10 GND vias within 1.5 mm of the body
ROW = (188.0, [85.0, 86.0, 88.6, 89.4, 90.2, 91.0, 92.0])          # LR-12, clear of the y 87.4 PA_VCC run
EDGE = (151.1, 84.3, 212.6, 117.19)          # RF half of the r4 outline (v4_outline.CORE)
EDGE_IN, EDGE_PITCH, EDGE_TOP_END = 0.8, 2.5, 200.0
BAND_PITCH = 1.2
FENCE_PITCH, FENCE_MAX = 2.0, 3.0      # perimeter fence: lambda/20 at 2.4 GHz is about 6 mm

class Space:
    """Other-net copper and every hole, bucketed by 1 mm, for legal via sites."""
    def __init__(self, b):
        self.b = b
        e = b.GetBoardEdgesBoundingBox()
        self.edge = (e.GetLeft() / MM, e.GetTop() / MM, e.GetRight() / MM, e.GetBottom() / MM)
        self.grid = {}
        self.net = 'GND'
        for it in list(b.GetTracks()) + [p for f in b.GetFootprints() for p in f.Pads()]:
            self.add(it)
        ns = b.GetDesignSettings().m_NetSettings
        self.clr = {}
        self.clearance = lambda nc: self.clr.setdefault(nc, ns.GetNetClassByName(nc).GetClearance() / MM + 0.01)
        self.keepouts = [z for z in list(b.Zones()) + [z for f in b.GetFootprints() for z in f.Zones()]
                         if z.GetIsRuleArea() and z.GetDoNotAllowVias()]

    def add(self, it):
        bb = it.GetBoundingBox()
        for i in range(int(bb.GetLeft() / MM - 1.2), int(bb.GetRight() / MM + 1.2) + 1):
            for j in range(int(bb.GetTop() / MM - 1.2), int(bb.GetBottom() / MM + 1.2) + 1):
                self.grid.setdefault((i, j), []).append(it)

    def free(self, x, y, d, drill, own=None):
        r = d / 2
        if not (self.edge[0] + r + 0.3 < x < self.edge[2] - r - 0.3 and self.edge[1] + r + 0.3 < y < self.edge[3] - r - 0.3):
            return False
        pt = P(x, y)
        if any(z.Outline().Collide(pt, int(r * MM)) for z in self.keepouts):
            return False
        if self.net != 'GND' and any(x0 - r < x < x1 + r and y0 - r < y < y1 + r for x0, y0, x1, y1 in v4_zones.GND_VIA_ONLY):
            return False
        for it in self.grid.get((int(x), int(y)), ()):
            is_via = it.Type() == pcbnew.PCB_VIA_T
            hole = it.GetDrill() if is_via else (it.GetDrillSize().x if it.Type() == pcbnew.PCB_PAD_T else 0)
            if hole and math.hypot(it.GetX() / MM - x, it.GetY() / MM - y) < (drill + hole / MM) / 2 + 0.5:
                return False
            if it.GetNetname() == self.net:
                if it.Type() == pcbnew.PCB_PAD_T and not hole and (own is None or id_(it) != id_(own)) \
                        and it.HitTest(pt, int(r * MM)):
                    return False          # no via in another part's pad
                continue
            clr = 1.0 if it.GetNetname() == '' else max(0.16, self.clearance(it.GetNetClassName()))
            if it.HitTest(pt, int((r + clr) * MM)):      # no-net pads are fiducials: keep their mask clear
                return False
        return True

    def put(self, x, y, d=0.46, drill=0.2, net='GND'):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(P(x, y)); v.SetWidth(int(d * MM)); v.SetDrill(int(drill * MM))
        v.SetNet(self.b.FindNet(net)); v.SetLocked(True)
        self.b.Add(v)
        self.add(v)
        return v

def pad_via(sp, f, p, reach):
    """A via of p's net within reach of pad p's centre, as far out from the part as the reach allows."""
    net = sp.net = p.GetNetname()
    cx, cy = p.GetX() / MM, p.GetY() / MM
    ux, uy = cx - f.GetX() / MM, cy - f.GetY() / MM
    n = math.hypot(ux, uy) or 1.0
    tx, ty = cx + ux / n * reach * 0.8, cy + uy / n * reach * 0.8
    k = int(reach / 0.05)
    cands = [(cx + i * 0.05, cy + j * 0.05) for i in range(-k, k + 1) for j in range(-k, k + 1)
             if math.hypot(i, j) * 0.05 <= reach]
    cands.sort(key=lambda c: math.hypot(c[0] - tx, c[1] - ty))
    spot = next((c for c in cands if sp.free(c[0], c[1], 0.46, 0.2, own=p)), None)
    if spot:
        sp.put(*spot, net=net)
        if not p.HitTest(P(*spot), int(0.23 * MM)):
            layer = F if p.IsOnLayer(F) else B
            for t in track(sp.b, net, layer, 0.3, [spot, (cx, cy)]):
                sp.add(t)
    return spot

def plane_vias(b, sp):
    """+3V3 pads in the RF half without a hand track get their In3 plane via before the GND vias
    take the room (the maze's plane ties come last)."""
    tracks = [t for t in b.GetTracks() if t.GetNetname() == '+3V3' and t.Type() == pcbnew.PCB_TRACE_T]
    n = 0
    for f in b.GetFootprints():
        if f.GetX() / MM > EDGE[2] or f.GetReference() in ('U501', 'U502', 'U507', 'U508'):
            continue
        for p in f.Pads():
            if p.GetNetname() != '+3V3' or p.GetDrillSize().x or \
                    any(p.HitTest(t.GetStart(), 0) or p.HitTest(t.GetEnd(), 0) for t in tracks):
                continue
            n += bool(pad_via(sp, f, p, 0.8) or pad_via(sp, f, p, 1.2))
    return n

def gnd_vias(b):
    sp = Space(b)
    print('+3V3 pad vias', plane_vias(b, sp))
    placed, missed = 0, []
    reaches = {f.GetReference(): PAD_VIAS.get(f.GetReference(), 0.8) for f in b.GetFootprints()
               if f.GetX() / MM < EDGE[2] and f.GetReference() not in ('U501', 'U502', 'U507', 'U508')
               and any(p.GetNetname() == 'GND' for p in f.Pads())}
    for ref, reach in sorted(reaches.items(), key=lambda kv: kv[1]):
        f = b.FindFootprintByReference(ref)
        for p in f.Pads():
            if p.GetNetname() != 'GND' or p.GetDrillSize().x or p.GetSize().x * p.GetSize().y > 2.5 * MM * MM:
                continue      # exposed pads have their own via fields
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
            got = pad_via(sp, f, p, reach) or pad_via(sp, f, p, reach + 0.4)
            placed += bool(got)
            if not got and ref in PAD_VIAS:
                missed.append('%s.%s' % (ref, p.GetNumber()))
            if got and ref in SECOND_VIA:
                placed += bool(pad_via(sp, f, p, SECOND_VIA[ref]))
    # PA ring: 0.6/0.3 vias where they fit, else 0.46/0.2, on squares 2.5-3.5 mm from the centre.
    sp.net = 'GND'
    ring = 0
    pa = b.FindFootprintByReference('U502').GetPosition()
    PA_C = (pa.x / MM, pa.y / MM)
    for half in (2.6, 3.0, 3.4, 2.8, 3.2):
        steps = int(2 * half / 0.25)
        for k in range(4 * steps):
            side, t = divmod(k, steps)
            u = -half + t * 0.25
            x, y = [(u, -half), (half, u), (-u, half), (-half, -u)][side]
            x, y = PA_C[0] + x, PA_C[1] + y
            for d, dr in ((0.6, 0.3), (0.46, 0.2)):
                if ring < PA_RING_N and sp.free(x, y, d, dr):
                    sp.net = 'GND'; sp.put(x, y, d, dr); ring += 1
                    break
    row = 0
    for y in ROW[1]:
        for dx in (0, 0.25, -0.25, 0.5):
            if sp.free(ROW[0] + dx, y, 0.46, 0.2):
                sp.put(ROW[0] + dx, y); row += 1
                break
    # PA bands: two staggered rows of 0.6/0.3 vias tie every GND layer to the bared copper.
    band = 0
    for name in PA_BANDS:
        bx0, by0, bx1, by1 = BANDS[name][1]
        for k, y in enumerate((by0 + 0.55, by1 - 0.55)):
            x = bx0 + 0.5 + 0.6 * k
            while x < bx1 - 0.4:
                for dx in (0, 0.2, -0.2):
                    if sp.free(x + dx, y, 0.6, 0.3):
                        sp.put(x + dx, y, 0.6, 0.3); band += 1
                        break
                x += BAND_PITCH
    fence = perimeter_fence(sp)
    edge = 0
    x0, y0, x1, y1 = EDGE
    # The top edge stops at x 200: east of it the y 85-88 band carries the SPI bus to the MCU.
    lines = [((x0 + 1.0, y0 + EDGE_IN), (1, 0), EDGE_TOP_END - x0 - 1.0, (0, 1)),
             ((x0 + 1.0, y1 - EDGE_IN), (1, 0), x1 - x0 - 1.0, (0, -1)),
             ((x0 + EDGE_IN, y0 + 1.0), (0, 1), y1 - y0 - 2.0, (1, 0))]
    for (sx, sy), (ux, uy), length, (nx, ny) in lines:
        s = 0.0
        while s <= length:
            spot = next(((sx + ux * (s + ds) + nx * di, sy + uy * (s + ds) + ny * di)
                         for ds in (0, 0.4, -0.4, 0.8, -0.8) for di in (0, 0.3, 0.6)
                         if sp.free(sx + ux * (s + ds) + nx * di, sy + uy * (s + ds) + ny * di, 0.46, 0.2)), None)
            if spot:
                sp.put(*spot); edge += 1
            s += EDGE_PITCH
    print('gnd vias: pads', placed, 'missed', missed, 'PA ring', ring, 'row', row, 'band', band, 'edge', edge,
          'fence', len(fence), 'max pitch %.2f' % fence_gap(fence))
    assert fence_gap(fence) <= FENCE_MAX, 'perimeter fence has a step over %.1f mm' % FENCE_MAX

def ring_point(s, inset):
    """The point s mm clockwise along the rectangle inset from the board edge, from its top-left corner."""
    x0, y0, x1, y1 = BOARD[0] + inset, BOARD[1] + inset, BOARD[2] - inset, BOARD[3] - inset
    w, h = x1 - x0, y1 - y0
    s %= 2 * (w + h)
    for (sx, sy), (ux, uy), n in (((x0, y0), (1, 0), w), ((x1, y0), (0, 1), h),
                                  ((x1, y1), (-1, 0), w), ((x0, y1), (0, -1), h)):
        if s <= n:
            return sx + ux * s, sy + uy * s, (-uy, ux)       # point, inward normal
        s -= n

def perimeter_fence(sp):
    """DECISIONS row 41: 0.6/0.3 GND vias along the middle of the perimeter band, FENCE_PITCH apart,
    each nudged along or across the band round whatever already sits there."""
    mid = (BAND_IN + BAND_OUT) / 2
    x0, y0, x1, y1 = BOARD
    length = 2 * ((x1 - x0 - 2 * mid) + (y1 - y0 - 2 * mid))
    n = math.ceil(length / FENCE_PITCH)
    sp.net = 'GND'
    placed = []
    for k in range(n):
        s = k * length / n
        for ds in (0, 0.3, -0.3, 0.6, -0.6):
            hit = None
            for di in (0, 0.3, -0.3):
                x, y, (nx, ny) = ring_point(s + ds, mid)
                x, y = x + nx * di, y + ny * di
                if sp.free(x, y, 0.6, 0.3):
                    hit = (x, y)
                    break
            if hit:
                sp.put(*hit, d=0.6, drill=0.3); placed.append(hit)
                break
    return placed

def fence_gap(pts):
    """Largest centre-to-centre step between neighbouring fence vias round the loop."""
    return max(math.dist(a, b) for a, b in zip(pts, pts[1:] + pts[:1])) if len(pts) > 1 else float('inf')

def drop_dangling(b, drc_json):
    stale = {i['uuid'] for v in json.load(open(drc_json))['violations']
             if v['type'] in ('track_dangling', 'via_dangling') for i in v['items']}
    n = 0
    for t in list(b.GetTracks()):
        if t.m_Uuid.AsString() in stale:
            b.Delete(t); n += 1
    return n

def drop_fence_conflicts(b):
    """Fence vias that the PA_VCC run or the hand fan-outs (tracks and vias) now overlap."""
    pa = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() != 'GND'
          and t.GetNetClassName() != 'RF']
    for g in b.Groups():
        if g.GetName() != 'rf_fence':
            continue
        fence = {t.m_Uuid.AsString() for t in g.GetItems()}
        vias = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.m_Uuid.AsString() not in fence]
        for v in list(g.GetItems()):
            r = v.GetWidth(F) / MM / 2
            if any(t.HitTest(v.GetPosition(), int((r + 0.25) * MM)) for t in pa) or any(
                    math.hypot(w.GetX() - v.GetX(), w.GetY() - v.GetY()) / MM <
                    (w.GetDrill() + v.GetDrill()) / MM / 2 + 0.5 or
                    (w.GetNetname() != 'GND' and w.HitTest(v.GetPosition(), int((r + 0.2) * MM))) for w in vias):
                b.Delete(v)

def prep(b, drc_json):
    print('dropped dangling', drop_dangling(b, drc_json))
    pa_vcc(b)
    hand(b)
    drop_fence_conflicts(b)
    fiducials(b)
    gnd_vias(b)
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
    """GND vias on a 2.5 mm grid over the RF section, where F.Cu, B.Cu, In1 and In4 all have
    GND fill around the via (R24, In2 GND fill means no In2 track) and the In3 +3V3 plane is whole round it, plus one in each GND fill fragment without a via."""
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    gz = lambda layer: [z for z in b.Zones() if z.GetNetname() == 'GND' and z.GetLayer() == layer
                        and not z.GetIsRuleArea()]
    need = [gz(pcbnew.F_Cu), gz(pcbnew.B_Cu), gz(pcbnew.In1_Cu), gz(pcbnew.In2_Cu), gz(pcbnew.In4_Cu)]
    in3 = [z for z in b.Zones() if z.GetLayer() == pcbnew.In3_Cu and not z.GetIsRuleArea()]
    holes = [(t.GetX() / MM, t.GetY() / MM) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    holes += [(p.GetX() / MM, p.GetY() / MM) for f in b.GetFootprints() for p in f.Pads() if p.GetDrillSize().x > 0]
    ring = [(0.0, 0.0)] + [(0.55 * math.cos(a * math.pi / 4), 0.55 * math.sin(a * math.pi / 4)) for a in range(8)]

    def ok(x, y):
        return all((x - hx) ** 2 + (y - hy) ** 2 > 1.0 for hx, hy in holes) and \
            all(any(z.HitTestFilledArea(z.GetLayer(), P(x + dx, y + dy)) for z in zs)
                for zs in need for dx, dy in ring) and \
            all(any(z.HitTestFilledArea(z.GetLayer(), P(x + dx, y + dy)) for z in in3) for dx, dy in ring)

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
    """Board name to V4; RF passives lose their silk refs (no silk on RF pads or lines, R23).
    The probe pads and the RF ICs, connectors and filters get a 1.0 / 0.16 mm reference set
    clear of every mask opening, other silk and the RF lines (LR2-11). Idempotent."""
    for d in b.GetDrawings():
        if d.GetClass() == 'PCB_TEXT' and d.GetText().startswith('PROVES Radio Stick V3'):
            d.SetText('PROVES Radio Stick V4\nSTM32U575 + LR2021, 2026')
    labels = []
    for f in b.GetFootprints():
        ref = f.GetReference()
        if f.GetX() / MM >= RF_ZONE[2]:
            continue
        if LABEL.match(ref) and f.GetLayer() == F:
            labels.append(f)
        elif re.match(r'(C|R|L|FB|RT)\d+$', ref):
            f.Reference().SetVisible(False)
    labels.sort(key=lambda f: (not f.GetReference().startswith('TP'), f.GetReference()))
    missed = [f.GetReference() for f in labels
              if not any(place_label(b, f, labels, size, w) for size, w in LABEL_SIZES)]
    print('silk labels', len(labels) - len(missed), 'not placed', missed)

LABEL = re.compile(r'(TP|U|J|FL|Y|D|Q)\d+$')
LABEL_SIZES = ((1.0, 0.16), (0.8, 0.15))      # height, stroke (mm); the smaller one where 1.0 does not fit

def box_of(it, m=0.0):
    bb = it.BBox() if isinstance(it, pcbnew.SHAPE_POLY_SET) else it.GetBoundingBox()
    return (bb.GetLeft() / MM - m, bb.GetTop() / MM - m, bb.GetRight() / MM + m, bb.GetBottom() / MM + m)

def overlaps(a, c): return a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]

def place_label(b, f, labels, size, stroke):
    """Nearest spot (0.2 mm grid, 0 or 90 degrees) within 6 mm where the reference clears pads
    and fiducial apertures by 0.15 mm, silk, RF tracks and F.Mask openings by 0.1 mm, the edge by 0.3 mm, and
    (first pass) other parts' courtyards."""
    t = f.Reference()
    t.SetVisible(True)
    t.SetTextSize(pcbnew.VECTOR2I(int(size * MM), int(size * MM)))
    t.SetTextThickness(int(stroke * MM))
    t.SetKeepUpright(True)
    cx, cy = f.GetX() / MM, f.GetY() / MM
    near = lambda it: math.hypot(it.GetX() / MM - cx, it.GetY() / MM - cy) < 12
    pads = [p for g in b.GetFootprints() for p in g.Pads() if p.IsOnLayer(F) and near(p)]
    rf = [w for w in b.GetTracks() if w.IsOnLayer(F) and w.GetNetClassName() == 'RF' and
          w.Type() == pcbnew.PCB_TRACE_T and near(w)]
    silk_items = [it for g in b.GetFootprints() if near(g) for it in g.GraphicalItems()
                  if it.GetLayer() == pcbnew.F_SilkS and it.GetClass() == 'PCB_SHAPE']
    silk_items += [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.F_SilkS]
    texts = [box_of(x, 0.1) for g in b.GetFootprints() if g is not f and near(g)
             for x in (g.Reference(), g.Value()) if x.IsVisible() and x.GetLayer() == pcbnew.F_SilkS
             and (g not in labels or labels.index(g) < labels.index(f))]
    yards = [box_of(g.GetCourtyard(pcbnew.F_CrtYd)) for g in b.GetFootprints()
             if g is not f and g.GetLayer() == F and near(g) and g.GetCourtyard(pcbnew.F_CrtYd).OutlineCount()]
    e = b.GetBoardEdgesBoundingBox()
    edge = (e.GetLeft() / MM + 0.3, e.GetTop() / MM + 0.3, e.GetRight() / MM - 0.3, e.GetBottom() / MM - 0.3)
    masks = [box_of(d, 0.1) for d in b.GetDrawings() if d.GetLayer() == pcbnew.F_Mask]   # the bared bands
    own = box_of(f.GetCourtyard(pcbnew.F_CrtYd)) if f.GetCourtyard(pcbnew.F_CrtYd).OutlineCount() else box_of(f)
    t.SetTextAngleDegrees(0)
    t.SetPosition(f.GetPosition())
    w0, h0 = (lambda bb: (bb[2] - bb[0], bb[3] - bb[1]))(box_of(t))
    def gap(x, y):      # distance from the label centre to the part's courtyard
        return math.hypot(max(own[0] - x, 0, x - own[2]), max(own[1] - y, 0, y - own[3]))
    cands = [(cx + i * 0.2, cy + j * 0.2, a) for i in range(-30, 31) for j in range(-30, 31) for a in (0, 90)]
    cands.sort(key=lambda c: (gap(c[0], c[1]) + (0.3 if c[2] else 0), abs(c[0] - cx) + abs(c[1] - cy)))
    for strict in (True, False):
        for x, y, a in cands:
            w, h = (w0, h0) if a == 0 else (h0, w0)
            bx = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
            if not (edge[0] < bx[0] and bx[2] < edge[2] and edge[1] < bx[1] and bx[3] < edge[3]):
                continue
            if overlaps(bx, own) or any(overlaps(bx, o) for o in texts + masks) or \
                    (strict and any(overlaps(bx, o) for o in yards)):
                continue
            r = pcbnew.BOX2I(P(bx[0], bx[1]), P(w, h))
            r15 = pcbnew.BOX2I(P(bx[0] - 0.15, bx[1] - 0.15), P(w + 0.3, h + 0.3))
            r10 = pcbnew.BOX2I(P(bx[0] - 0.1, bx[1] - 0.1), P(w + 0.2, h + 0.2))
            if any(p.HitTest(r15, False, int((0.5 if not p.GetNetname() else 0) * MM)) for p in pads):
                continue
            if any(it.HitTest(r10, False, 0) for it in rf + silk_items):
                continue
            t.SetTextAngleDegrees(a)
            t.SetPosition(P(x, y))
            return True
    t.SetVisible(False)
    return False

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

def id_(item): return item.m_Uuid.AsString()

def merge_close_vias(b, gap=0.5):
    """A maze path can drop two vias of its own net closer than the hole rule (LR-14): keep the
    first, move the second's track ends onto it and delete the second."""
    vias = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    info = [(v.GetPosition(), v.GetDrill(), v.GetNetCode(), v.GetParentGroup() is not None) for v in vias]
    gone = set()
    for i, (pa, da, na, ga) in enumerate(info):
        for j in range(i + 1, len(info)):
            pv, dv, nv, gv = info[j]
            if i in gone or j in gone or na != nv:
                continue
            if math.hypot(pa.x - pv.x, pa.y - pv.y) >= (da + dv) / 2 + gap * MM:
                continue
            keep, drop = (j, i) if gv and not ga else (i, j)
            for t in b.GetTracks():
                if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetCode() == na:
                    if t.GetStart() == info[drop][0]:
                        t.SetStart(info[keep][0])
                    if t.GetEnd() == info[drop][0]:
                        t.SetEnd(info[keep][0])
            gone.add(drop)
    for k in gone:
        b.Delete(vias[k])
    return len(gone)

# LR-23: three global fiducials (1 mm copper, 2 mm mask opening); FID2 inside the top edge
# and two on B.Cu for the bottom-side parts (LR2-12, LR2-13).
FIDUCIALS = {'FID1': (152.6, 116.0, F), 'FID2': (191.0, 86.4, F), 'FID3': (243.6, 115.6, F),
             'FID4': (152.6, 116.0, B), 'FID5': (228.0, 86.0, B)}

def fiducials(b):
    import os as _os
    lib = _os.path.join(_os.environ.get('KICAD_FOOTPRINT_DIR', '/usr/share/kicad/footprints'), 'Fiducial.pretty')
    for ref, (x, y, layer) in FIDUCIALS.items():
        if b.FindFootprintByReference(ref):
            continue
        f = pcbnew.FootprintLoad(lib, 'Fiducial_1mm_Mask2mm')
        f.SetFPID(pcbnew.LIB_ID('Fiducial', 'Fiducial_1mm_Mask2mm'))
        f.SetReference(ref)
        f.Reference().SetVisible(False)
        b.Add(f)
        f.SetPosition(P(x, y))
        if layer == B:
            f.SetLayerAndFlip(B)

def finish(b):
    silk(b)
    print('merged close vias', merge_close_vias(b))
    print('stitching vias', stitch(b))
    print('dropped vias by PTH holes', drop_hole_clashes(b))
    b.BuildConnectivity()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())

def tidy(b, drc_json):
    print('dropped dangling', drop_dangling(b, drc_json))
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
    {'prep': prep, 'dsn': dsn, 'ses': ses, 'finish': finish, 'tidy': tidy}[cmd](b, *args)
    if cmd != 'dsn':
        pcbnew.SaveBoard(PCB, b)
    print(cmd, 'ok: tracks', len(b.GetTracks()), 'zones', len(list(b.Zones())))
