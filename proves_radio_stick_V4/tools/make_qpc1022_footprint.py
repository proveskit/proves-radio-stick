#!/usr/bin/env python3
"""QPC1022 T/R switch land pattern (layout review LR-06).

The pad grid is unchanged from the hand-drawn r1 footprint: 0.2 mm pads on a 0.4 mm
grid in the 1.1 x 1.5 mm body, centre GND paddle 0.2 x 0.6 mm. Qorvo's package and
PCB mounting-pattern drawings are vector figures that could not be read from the
cloud (every fetch returned the notes only), so the grid is still unverified.

The centre paddle is boxed in by pads 2, 4, 6 and 8 with 0.2 mm gaps, so no track
can reach it. It gets a 0.30/0.20 mm via in pad, filled and capped (JLC POFV),
which drops it straight onto In1 GND (LR2-04: JLC's standard 0.2 mm drill, not the 0.15 mm
minimum class). Its copper is 0.15 mm and its hole 0.20 mm from pads 2 and 6, so the board
rules allow it through a custom rule in v4_rules.py (clearance 0.14, hole clearance 0.19,
annular 0.05 mm).

Plain python: python3 make_qpc1022_footprint.py   (writes ../proves_rf.pretty)
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'proves_rf.pretty', 'Qorvo_QPC1022_LGA-9_1.1x1.5mm.kicad_mod')
PADS = [('1', -0.4, -0.4), ('2', -0.4, 0), ('3', -0.4, 0.4), ('4', 0, 0.6),
        ('5', 0.4, 0.4), ('6', 0.4, 0), ('7', 0.4, -0.4), ('8', 0, -0.6)]
VIA_D, VIA_DRILL = 0.30, 0.20

def smd(num, x, y, w, h):
    return ('\t(pad "%s" smd roundrect (at %g %g) (size %g %g) (layers "F.Cu" "F.Paste" "F.Mask") '
            '(roundrect_rratio 0.25))\n' % (num, x, y, w, h))

def main():
    s = '''(footprint "Qorvo_QPC1022_LGA-9_1.1x1.5mm"
	(version 20260206)
	(generator "v4_tools")
	(layer "F.Cu")
	(descr "Qorvo QPC1022 SPDT, 9-pad LGA 1.1 x 1.5 x 0.375 mm. Pad grid 0.4 mm, centre GND paddle with a 0.30/0.20 mm via in pad (filled and capped). Grid, pad sizes and pin 1 match the CERN, OreSat (KiCad and Eagle) and AMSAT PacSat QPC1022 footprints (DECISIONS row 42).")
	(tags "QPC1022 LGA")
	(attr smd)
	(property "Reference" "REF**" (at 0 -1.6 0) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))
	(property "Value" "QPC1022" (at 0 1.6 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))
	(fp_rect (start -0.55 -0.75) (end 0.55 0.75) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))
	(fp_rect (start -0.85 -1.05) (end 0.85 1.05) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))
	(fp_line (start -0.75 -0.95) (end -0.75 -0.65) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_line (start -0.75 -0.95) (end -0.45 -0.95) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
'''
    for num, x, y in PADS:
        s += smd(num, x, y, 0.2, 0.2)
    s += smd('9', 0, 0, 0.2, 0.6)
    s += ('\t(pad "9" thru_hole circle (at 0 0) (size %g %g) (drill %g) (layers "*.Cu") '
          '(property pad_prop_heatsink) (zone_connect 2))\n' % (VIA_D, VIA_D, VIA_DRILL))
    s += ')\n'
    open(OUT, 'w').write(s)
    print(os.path.basename(OUT))

if __name__ == '__main__':
    main()
