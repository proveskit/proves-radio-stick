#!/usr/bin/env python3
"""Project-local exposed-pad footprints with the via fields of layout review LS-04.

Each one is the KiCad 10 library footprint with its thermal vias and paste
windows replaced:
  U501 LR2021    QFN-32 5x5, EP 3.7: 5 x 5 vias 0.2/0.46 at 0.75 mm (EVK-like)
  U502 TQP7M9106 QFN-24 4x4, EP 2.7: 3 x 3 vias 0.3/0.56 at 1.0 mm (18 K/W)
  U508 TQP3M9036 DFN-8 2x2,  EP 0.6x1.2: 2 vias 0.2/0.46 at 0.7 mm
Vias are open on F.Cu and tented on B.Cu (KiCad's ThermalVias convention).
Paste is a grid of windows that keeps 0.1 mm off every via pad.

Run with KiCad 10 python: python3 make_ep_footprints.py   (writes ../proves_rf.pretty)
"""
import os
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'proves_rf.pretty')
KLIB = os.environ.get('KICAD_FOOTPRINT_DIR', '/usr/share/kicad/footprints')
MM = 1e6

# name -> (library, base footprint, EP pad number, via grid offsets, drill, via pad, paste window)
PARTS = {
    'QFN-32-1EP_5x5mm_P0.5mm_EP3.7x3.7mm_Vias5x5_0.2': (
        'Package_DFN_QFN', 'QFN-32-1EP_5x5mm_P0.5mm_EP3.7x3.7mm', '33',
        [(x, y) for x in (-1.5, -0.75, 0, 0.75, 1.5) for y in (-1.5, -0.75, 0, 0.75, 1.5)], 0.2, 0.46, 0.25),
    'QFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm_Vias3x3_0.3': (
        'Package_DFN_QFN', 'QFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm', '25',
        [(x, y) for x in (-1.0, 0, 1.0) for y in (-1.0, 0, 1.0)], 0.3, 0.56, 0.46),
    'Qorvo_DFN-8-1EP_2x2mm_P0.5mm_Vias2_0.2': (
        'Package_DFN_QFN', 'Qorvo_DFN-8-1EP_2x2mm_P0.5mm', '9',
        [(0, -0.35), (0, 0.35)], 0.2, 0.46, None),
}

def lset(*layers):
    ls = pcbnew.LSET()
    for layer in layers:
        ls.AddLayer(layer)
    return ls

def P(x, y): return pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))

def build(name, lib, base, ep_num, vias, drill, vpad, window):
    f = pcbnew.FootprintLoad(os.path.join(KLIB, lib + '.pretty'), base)
    assert f, base
    ep = next(p for p in f.Pads() if p.GetNumber() == ep_num and p.IsOnLayer(pcbnew.F_Cu))
    ew, eh = ep.GetSize().x / MM, ep.GetSize().y / MM
    for p in list(f.Pads()):
        # Library paste windows (unnumbered F.Paste-only pads) give way to our grid.
        if window and p.GetNumber() == '' and not p.IsOnLayer(pcbnew.F_Cu):
            f.Remove(p)
    # The EP keeps its own paste only when no window grid replaces it (the 2x2 DFN).
    if window:
        ep.SetLayerSet(lset(pcbnew.F_Cu, pcbnew.F_Mask))
    bottom = pcbnew.PAD(f)
    bottom.SetNumber(ep_num)
    bottom.SetShape(pcbnew.PAD_SHAPE_RECTANGLE)
    bottom.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    bottom.SetSize(P(ew, eh))
    bottom.SetLayerSet(lset(pcbnew.B_Cu))
    bottom.SetPosition(ep.GetPosition())
    f.Add(bottom)
    for x, y in vias:
        v = pcbnew.PAD(f)
        v.SetNumber(ep_num)
        v.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        v.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
        v.SetSize(P(vpad, vpad))
        v.SetDrillSize(P(drill, drill))
        v.SetLayerSet(pcbnew.LSET.AllCuMask())
        v.SetPosition(P(x, y))
        v.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        v.SetProperty(pcbnew.PAD_PROP_HEATSINK)    # keeps the footprint an SMD part
        f.Add(v)
    if window:
        # Windows on the midpoints between vias, kept 0.1 mm clear of each via pad.
        xs = sorted({x for x, _ in vias})
        mids = [(a + b) / 2 for a, b in zip(xs, xs[1:])]
        edge = ew / 2 - window / 2 - 0.05
        cells = mids + [-edge, edge]
        for cx in cells:
            for cy in cells:
                if all(max(abs(cx - x), abs(cy - y)) - window / 2 >= vpad / 2 + 0.1 or
                       ((cx - x) ** 2 + (cy - y) ** 2) ** 0.5 - window * 0.71 >= vpad / 2 + 0.1
                       for x, y in vias):
                    w = pcbnew.PAD(f)
                    w.SetNumber('')
                    w.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
                    w.SetShape(pcbnew.PAD_SHAPE_RECTANGLE)
                    w.SetSize(P(window, window))
                    w.SetLayerSet(lset(pcbnew.F_Paste))
                    w.SetPosition(P(cx, cy))
                    f.Add(w)
    f.SetFPID(pcbnew.LIB_ID('proves_rf', name))
    f.SetLibDescription('%s with %d EP vias %.2f/%.2f (layout review LS-04); from KiCad %s' %
                        (base, len(vias), drill, vpad, base))
    pcbnew.PCB_IO_KICAD_SEXPR().FootprintSave(OUT, f)
    print(name, 'vias', len(vias))

if __name__ == '__main__':
    import subprocess, sys
    if len(sys.argv) > 1:
        build(sys.argv[1], *PARTS[sys.argv[1]])
    else:
        # One process per footprint: pcbnew's plugin cache breaks after a save.
        for name in PARTS:
            subprocess.run([sys.executable, __file__, name])   # pcbnew may segfault at exit after saving
        for name in PARTS:
            assert os.path.exists(os.path.join(OUT, name + ".kicad_mod")), name
