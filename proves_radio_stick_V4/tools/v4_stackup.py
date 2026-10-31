#!/usr/bin/env python3
"""Six copper layers, stackup and finish as JLC builds V4 (jlcpcb/ORDER-NOTES.md, DECISIONS row 38).

JLC06161H-7628 (jlcpcb.com/impedance): 1 oz outer, 0.5 oz inner,
  F.Cu / 7628 prepreg 0.2104 (er 4.4) / In1 GND / core 0.4 / In2 signal + GND fill / 7628 prepreg 0.2028 /
  In3 +3V3 / core 0.4 / In4 GND / 7628 prepreg 0.2104 / B.Cu.
F.Cu sits on the same 0.2104 mm prepreg as the 4-layer JLC04161H-7628, so the 0.36 mm microstrip
over In1 keeps its 50 ohm. ENIG finish. Every via filled and capped (POFV, free on 6 layers),
because the EP, paddle and LPF-shunt vias sit in pads.

Plain python, idempotent; run it before the pcbnew steps (they need In3/In4) and again at the end:
python3 v4_stackup.py
"""
import os, re

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, '..', 'proves_radio_stick_V4.kicad_pcb')
COPPER = [('F.Cu', 0, 0.035), ('In1.Cu', 4, 0.0152), ('In2.Cu', 6, 0.0152), ('In3.Cu', 8, 0.0152),
          ('In4.Cu', 10, 0.0152), ('B.Cu', 2, 0.035)]
DIELECTRIC = [('prepreg', 0.2104, 4.4), ('core', 0.4, 4.6), ('prepreg', 0.2028, 4.4), ('core', 0.4, 4.6),
              ('prepreg', 0.2104, 4.4)]

def stack_block(indent):
    t = '\t' * indent
    out = []
    for i, (name, _, cu) in enumerate(COPPER):
        out.append('%s(layer "%s"\n%s\t(type "copper")\n%s\t(thickness %g)\n%s)' % (t, name, t, t, cu, t))
        if i < len(DIELECTRIC):
            kind, th, er = DIELECTRIC[i]
            out.append('%s(layer "dielectric %d"\n%s\t(type "%s")\n%s\t(thickness %g)\n%s\t(material "FR4")\n'
                       '%s\t(epsilon_r %g)\n%s\t(loss_tangent 0.02)\n%s)' % (t, i + 1, t, kind, t, th, t, t, er, t, t))
    return '\n'.join(out) + '\n'

s = open(PCB).read()
copper_rows = ''.join('\t\t(%d "%s" signal)\n' % (lid, name) for name, lid, _ in COPPER)
s = re.sub(r'(\(layers\n)(?:\t\t\(\d+ "(?:F|B|In\d+)\.Cu" \w+\)\n)+', lambda m: m.group(1) + copper_rows, s, count=1)
start = s.index('\t\t\t(layer "F.Cu"\n\t\t\t\t(type "copper")')
end = s.index('\t\t\t(layer "B.Mask"', start)
s = s[:start] + stack_block(3) + s[end:]
total = sum(c for _, _, c in COPPER) + sum(d[1] for d in DIELECTRIC) + 0.02
s = re.sub(r'(\(general\s*\(thickness )[\d.]+', r'\g<1>%g' % round(total, 4), s, count=1)
s = re.sub(r'\(copper_finish "[^"]*"\)', '(copper_finish "ENIG")', s)
s = re.sub(r'\(capping no\)', '(capping yes)', s)
s = re.sub(r'\(filling no\)', '(filling yes)', s)
open(PCB, 'w').write(s)
print('stackup: 6 layers, JLC06161H-7628, %.3f mm, ENIG, vias filled and capped' % total)
