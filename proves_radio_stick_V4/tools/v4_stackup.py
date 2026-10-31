#!/usr/bin/env python3
"""Board stackup and finish as JLC builds V4 (layout review LR2-03, jlcpcb/ORDER-NOTES.md).

JLC04161H-7628: 1 oz outer, 7628 prepreg 0.2104 mm (er 4.4) under each outer layer,
0.5 oz inner layers on a 1.065 mm core. ENIG finish. Every via filled and capped (POFV),
because the EP, paddle and LPF-shunt vias sit in pads.

Plain python, idempotent: python3 v4_stackup.py
"""
import os, re

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, '..', 'proves_radio_stick_V4.kicad_pcb')
COPPER = {'F.Cu': 0.035, 'In1.Cu': 0.0152, 'In2.Cu': 0.0152, 'B.Cu': 0.035}
DIELECTRIC = {1: ('prepreg', 0.2104, 4.4), 2: ('core', 1.065, 4.6), 3: ('prepreg', 0.2104, 4.4)}

s = open(PCB).read()
for name, t in COPPER.items():
    s = re.sub(r'(\(layer "%s"\s*\(type "copper"\)\s*\(thickness )[\d.]+' % re.escape(name), r'\g<1>%g' % t, s)
for n, (kind, t, er) in DIELECTRIC.items():
    s = re.sub(r'(\(layer "dielectric %d"\s*\(type ")\w+("\)\s*\(thickness )[\d.]+(\)\s*\(material "FR4"\)\s*\(epsilon_r )[\d.]+'
               % n, r'\g<1>%s\g<2>%g\g<3>%g' % (kind, t, er), s)
s = re.sub(r'\(copper_finish "[^"]*"\)', '(copper_finish "ENIG")', s)
s = re.sub(r'\(capping no\)', '(capping yes)', s)
s = re.sub(r'\(filling no\)', '(filling yes)', s)
open(PCB, 'w').write(s)
print('stackup: JLC04161H-7628, ENIG, vias filled and capped')
