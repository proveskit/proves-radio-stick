#!/usr/bin/env python3
"""V4 design rules: RF netclass clearance and the 0.5 mm GND-pour keep-back.

The RF netclass used to carry the 0.5 mm pour clearance as its general
clearance, which also applied pad-to-pad inside 0402 parts (0.4 mm gap), the
QFN pins (0.25 mm) and the QPC1022 (0.2 mm). The netclass now has 0.2 mm, and
a custom rule keeps copper pours 0.5 mm from RF copper (review section 4).
Also adds the detector pad nets LS-06 listed to the RF class, lets the QPC1022
paddle via (LR-06, LR2-04) through, keeps GND pours 0.3 mm from the board edge on every layer and
the In3 +3V3 plane 0.5 mm inside the perimeter band (LR2-12, DECISIONS row 41), and keeps other nets'
vias out of the bared bands (DECISIONS rows 39, 41).

Plain python, idempotent: python3 v4_rules.py
"""
import json, os
from v4_outline import BANDS, BAND_OUT

HERE = os.path.dirname(os.path.abspath(__file__))
PRO = os.path.join(HERE, '..', 'proves_radio_stick_V4.kicad_pro')
DRU = os.path.join(HERE, '..', 'proves_radio_stick_V4.kicad_dru')
EXTRA_RF = ['/RF/FWD_PAD', '/RF/FWD_RF', '/RF/REV_PAD', '/RF/REV_RF']

RULES = '''(version 1)
# Layout review r1 section 4: W 0.36 mm microstrip with the GND pour 0.5 mm away.
(rule "RF pour keep-back"
  (layer outer)
  (condition "A.NetClass == 'RF' && B.Type == 'Zone'")
  (constraint clearance (min 0.5mm)))

# Layout review LR-06/LR2-04: the QPC1022 centre paddle takes a 0.30/0.20 mm via in pad
# (filled and capped); its copper is 0.15 mm and its hole 0.20 mm from pads 2 and 6.
(rule "QPC1022 paddle via clearance"
  (condition "A.Parent == 'U507' && B.Parent == 'U507'")
  (constraint clearance (min 0.14mm))
  (constraint hole_clearance (min 0.19mm)))
(rule "QPC1022 paddle via ring"
  (condition "A.Parent == 'U507'")
  (constraint annular_width (min 0.05mm)))

# LR2-12, DECISIONS row 41: GND pours run to 0.3 mm from the routed edge on every layer, through the
# perimeter band; the In3 +3V3 plane stops 0.5 mm inside the band, so the edge is GND on every layer.
(rule "GND pour edge keep-back"
  (condition "A.Type == 'Zone' && A.NetName == 'GND'")
  (constraint edge_clearance (min 0.3mm)))
(rule "Power plane edge keep-back"
  (condition "A.Type == 'Zone' && A.NetName != 'GND' && A.Layer == 'In3.Cu'")
  (constraint edge_clearance (min %(plane).1fmm)))

# DECISIONS rows 39, 41: the bared bands touch the enclosure rail and the clamp, so only GND vias
# (filled and capped, so their copper is bare too) may sit in them.
(rule "Edge band: GND vias only"
  (condition "A.Type == 'Via' && A.NetName != 'GND' && (%(bands)s)")
  (constraint disallow via))
''' % {'plane': BAND_OUT + 0.5, 'bands': ' || '.join("A.intersectsArea('%s')" % n for n in BANDS)}

pro = json.load(open(PRO))
ns = pro['net_settings']
for c in ns['classes']:
    if c['name'] == 'RF':
        c['clearance'] = 0.2
pats = ns['netclass_patterns']
for n in EXTRA_RF:
    if not any(p['pattern'] == n for p in pats):
        pats.append({'netclass': 'RF', 'pattern': n})
json.dump(pro, open(PRO, 'w'), indent=2)
open(PRO, 'a').write('\n')
open(DRU, 'w').write(RULES)
print('rules written')
