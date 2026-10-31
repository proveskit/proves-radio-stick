#!/usr/bin/env python3
"""V4 copper pours and keep-outs (layout review LS-09, R9, R14, R23).

- Deletes V3's E22 antenna rule area and V3's outer GND pours, which stopped at
  the old left edge, and draws F.Cu and B.Cu GND over the whole 94.5 mm board.
  The inner planes (In1 GND, In2 +3V3) already cover the new section.
- In2 under the PA thermal square (183-193 x 89.5-99.5) is GND, so the PA's EP
  vias spread heat into a third GND layer; In2 stays +3V3 elsewhere. The review
  asks only for In1 to be unbroken under the RF lines (R9); In1 is the
  microstrip reference, and In2 sits behind it.
- B.Cu rule area over the same square: no tracks, no footprints (R14).
- U502's GND pins and EP connect solid, without thermal reliefs (R14).
- LR2-05: an 8 x 8 mm B.Mask opening under U502, inside that rule area, bares the
  solid B.Cu GND for a gap pad or a stick-on heatsink.
- LR2-01: In2 rule area (no tracks) over the Y101/Y102 courtyards + 1 mm, so no
  route cuts V3's In2 GND guard under the MCU crystals again.

KiCad 10 python, idempotent: python3 v4_zones.py
"""
import os
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, '..', 'proves_radio_stick_V4.kicad_pcb')
MM = 1e6
BOARD = (151.1, 84.3, 245.5, 117.19)
PA_SQUARE = (183.0, 89.5, 193.0, 99.5)
PA_WINDOW = 8.0          # B.Mask opening edge, mm, centred on U502
XTALS = ('Y101', 'Y102')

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

def mask_window(b):
    for d in list(b.GetDrawings()):
        if d.GetLayer() == pcbnew.B_Mask and d.GetClass() == 'PCB_SHAPE':
            b.Delete(d)
    c = b.FindFootprintByReference('U502').GetPosition()
    h = PA_WINDOW / 2
    r = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_RECT)
    r.SetLayer(pcbnew.B_Mask)
    r.SetStart(P(c.x / MM - h, c.y / MM - h)); r.SetEnd(P(c.x / MM + h, c.y / MM + h))
    r.SetFilled(True); r.SetWidth(0)
    b.Add(r)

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
    pour(b, 'GND', pcbnew.In2_Cu, PA_SQUARE, 5, 'v4_gnd_in2_pa')
    keepout(b, pcbnew.B_Cu, PA_SQUARE, 'v4_pa_square')
    keepout(b, pcbnew.In2_Cu, xtal_box(b), 'v4_in2_xtal', footprints=False)
    mask_window(b)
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
