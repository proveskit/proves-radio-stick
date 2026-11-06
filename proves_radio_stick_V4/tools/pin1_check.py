"""Pin 1 board position (CPL frame, y up) of each polarized CPL part, and where it sits on the part
seen from the top, to check against JLC's placement preview.

  python3 tools/pin1_check.py proves_radio_stick_V4.kicad_pcb jlcpcb/production_files/CPL-proves_radio_stick_V4.csv
"""
import csv, math, sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from pcb_pos import footprints
from sexp import find, get, unq
from jlc_export import PIN1_CHECK
import re
cplrows = {r['Designator']: r for r in csv.DictReader(open(sys.argv[2]))}
def absxy(r, px, py):
    a = math.radians(r['Rot'])
    return r['PosX'] + px * math.cos(a) + py * math.sin(a), r['PosY'] - (-px * math.sin(a) + py * math.cos(a))
w = csv.writer(sys.stdout)
w.writerow(['Ref', 'Value', 'Layer', 'CPL rotation', 'Pad centre X', 'Pad centre Y', 'Pin 1 X', 'Pin 1 Y', 'Pin 1 is (top view)'])
for r in footprints(sys.argv[1]):
    if r['Ref'] not in cplrows or not re.match(PIN1_CHECK, r['Ref']): continue
    pads = [(unq(p[1]), float(get(p, 'at')[1]), float(get(p, 'at')[2])) for p in find(r['fp'], 'pad')]
    pts = [absxy(r, x, y) for n, x, y in pads if n]
    cx = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2; cy = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
    p1 = next(absxy(r, x, y) for n, x, y in pads if n in ('1', 'A1'))
    dx, dy = p1[0] - cx, p1[1] - cy
    t = 0.15
    side = ('upper ' if dy > t else 'lower ' if dy < -t else '') + ('right' if dx > t else 'left' if dx < -t else '')
    w.writerow([r['Ref'], r['Val'], r['Side'], cplrows[r['Ref']]['Rotation'].split('.')[0], '%.2f' % cx, '%.2f' % cy, '%.2f' % p1[0], '%.2f' % p1[1], side.strip() or 'centre'])
