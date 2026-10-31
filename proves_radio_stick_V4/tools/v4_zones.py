#!/usr/bin/env python3
"""V4 copper pours and keep-outs (layout review LS-09, R9, R14, R23).

- Deletes V3's E22 antenna rule area and V3's outer GND pours, which stopped at
  the old left edge, and draws F.Cu and B.Cu GND over the whole board (v4_outline.BOARD).
  V3's inner planes (In1 GND, +3V3) already cover the new section.
- Six layers (v4_stackup.py): V3's +3V3 plane moves from In2 to In3, In4 is a full GND plane,
  and In2 (signal) carries a full-board GND fill round its tracks.
- B.Cu rule area over the PA square: no tracks, no footprints (R14).
- U502's GND pins and EP connect solid, without thermal reliefs (R14).
- LR2-05: an 8 x 8 mm B.Mask opening under U502, inside that rule area, bares the
  solid B.Cu GND for a gap pad or a stick-on heatsink.
- LR2-01: In2 rule area (no tracks) over the Y101/Y102 courtyards + 1 mm, so no
  route cuts V3's In2 GND guard under the MCU crystals again.
- Perimeter GND band (DECISIONS rows 39, 41, v4_outline.py): copper 0.3-2.3 mm in from every edge on
  F.Cu and B.Cu with the mask open from the edge, a no-track rule area on every copper layer, and the
  r4 PA bands (B.Cu x 162-199.5, F.Cu x 161.5-172.2, to y 86.4) joined to it as no-track, no-footprint
  clamp landings. route_v4.py puts the 0.6/0.3 GND via fence in it; v4_rules.py keeps every other
  net's via out of it, so the clamp and the enclosure touch GND copper only.

KiCad 10 python, idempotent: python3 v4_zones.py
"""
import os
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, '..', 'proves_radio_stick_V4.kicad_pcb')
MM = 1e6
from v4_outline import BOARD, BANDS, PA_BANDS, mask_box

PA_SQUARE = (183.0, 90.2, 193.0, 99.5)     # top clear of C529 on the B.Cu PA_VCC run
PA_WINDOW = 8.0          # B.Mask opening edge, mm, centred on U502
XTALS = ('Y101', 'Y102')

# Only GND vias in the PA's B.Mask opening (LR2-05) and the bared bands (route_v4.py, maze_v4.py).
GND_VIA_ONLY = [(184.0, 90.75, 192.0, 98.75)] + [box for _, box in BANDS.values()]

def P(x, y): return pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))

def outline(z, box):
    x0, y0, x1, y1 = box
    o = z.Outline()
    o.RemoveAllContours()
    o.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        o.Append(P(x, y))

def pour(b, net, layer, box, prio, name):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer)
    z.SetNet(b.FindNet(net))
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(int(0.2 * MM))
    z.SetMinThickness(int(0.2 * MM))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(int(0.25 * MM))
    z.SetThermalReliefSpokeWidth(int(0.3 * MM))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetZoneName(name)
    outline(z, box)
    b.Add(z)
    return z

def keepout(b, layer, box, name, footprints=True):
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    if isinstance(layer, pcbnew.LSET):
        z.SetLayerSet(layer)
    else:
        z.SetLayer(layer)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowFootprints(footprints)
    z.SetDoNotAllowVias(False)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowZoneFills(False)
    z.SetZoneName(name)
    outline(z, box)
    b.Add(z)

def xtal_box(b):
    boxes = [b.FindFootprintByReference(r).GetCourtyard(pcbnew.B_CrtYd).BBox() for r in XTALS]
    return (min(c.GetLeft() for c in boxes) / MM - 1, min(c.GetTop() for c in boxes) / MM - 1,
            max(c.GetRight() for c in boxes) / MM + 1, max(c.GetBottom() for c in boxes) / MM + 1)

def mask_rect(b, layer, x0, y0, x1, y1):
    r = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_RECT)
    r.SetLayer(layer)
    r.SetStart(P(x0, y0)); r.SetEnd(P(x1, y1))
    r.SetFilled(True); r.SetWidth(0)
    b.Add(r)

def mask_windows(b):
    for d in list(b.GetDrawings()):
        if d.GetLayer() in (pcbnew.F_Mask, pcbnew.B_Mask) and d.GetClass() == 'PCB_SHAPE':
            b.Delete(d)
    c = b.FindFootprintByReference('U502').GetPosition()
    h = PA_WINDOW / 2
    mask_rect(b, pcbnew.B_Mask, c.x / MM - h, c.y / MM - h, c.x / MM + h, c.y / MM + h)
    for name, (layers, _) in BANDS.items():   # bare from the edge itself to the band's inner side
        for layer, mask_layer in (('F.Cu', pcbnew.F_Mask), ('B.Cu', pcbnew.B_Mask)):
            if layer in layers:
                mask_rect(b, mask_layer, *mask_box(name))

def main():
    b = pcbnew.LoadBoard(PCB)
    for z in list(b.Zones()):
        bb = z.GetBoundingBox()
        e22_keepout = z.GetIsRuleArea() and abs(bb.GetLeft() / MM - 168.5) < 0.3
        outer_gnd = not z.GetIsRuleArea() and z.GetNetname() == 'GND' and z.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu)
        ours = z.GetZoneName().startswith('v4_')
        if e22_keepout or outer_gnd or ours:
            b.Delete(z)
    pour(b, 'GND', pcbnew.F_Cu, BOARD, 0, 'v4_gnd_top')
    pour(b, 'GND', pcbnew.B_Cu, BOARD, 0, 'v4_gnd_bottom')
    for z in b.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() == '+3V3' and z.GetLayer() == pcbnew.In2_Cu:
            z.SetLayer(pcbnew.In3_Cu)          # V3's +3V3 plane, now behind the In2 signal layer
    pour(b, 'GND', pcbnew.In2_Cu, BOARD, 0, 'v4_gnd_in2')
    pour(b, 'GND', pcbnew.In4_Cu, BOARD, 0, 'v4_gnd_in4')
    keepout(b, pcbnew.B_Cu, PA_SQUARE, 'v4_pa_square')
    keepout(b, pcbnew.In2_Cu, xtal_box(b), 'v4_in2_xtal', footprints=False)
    for name, (layers, box) in BANDS.items():
        lset = pcbnew.LSET()
        for layer in layers:
            lset.AddLayer(b.GetLayerID(layer))
        # J12's shell and J3's body sit over the ring (both GND or plastic): footprints are allowed there.
        keepout(b, lset, box, name, footprints=name in PA_BANDS)
    mask_windows(b)
    pa = b.FindFootprintByReference('U502')
    for p in pa.Pads():
        if p.GetNetname() == 'GND':
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    b.BuildConnectivity()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(PCB, b)
    print('zones', [(z.GetZoneName() or z.GetNetname(), b.GetLayerName(z.GetLayer())) for z in b.Zones()])

if __name__ == '__main__':
    main()
