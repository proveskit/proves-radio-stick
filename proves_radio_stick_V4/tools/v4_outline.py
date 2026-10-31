"""V4 board outline and its bared GND bands (DECISIONS rows 39 and 41). Plain python.

The parts sit where the r4 board (CORE, 94.4 x 32.9 mm) put them. The r5 outline adds MARGIN on
every side, and that margin carries a GND band all round the board: copper BAND_IN-BAND_OUT mm in
from the edge on F.Cu and B.Cu, the mask open from the edge itself, and a row of 0.6/0.3 GND vias
(route_v4.py) through In1, In2 and In4. The r4 top-edge thermal bands next to the PA now join the
perimeter band. Read by sync_v4_pcb, v4_zones, v4_rules, route_v4 and v4_thermal.
"""

CORE = (151.1, 84.3, 245.5, 117.19)          # r4 outline: x0, y0, x1, y1, mm
MARGIN = 2.3
BOARD = tuple(round(v, 3) for v in (CORE[0] - MARGIN, CORE[1] - MARGIN, CORE[2] + MARGIN, CORE[3] + MARGIN))
BAND_IN, BAND_OUT = 0.3, 2.3                 # band copper from / to, mm in from the edge

# Edge connectors move out with the edge so their overhang or flush face stays as on r4: copper in
# each box (footprint, track ends, vias) shifts by (dx, dy); a track with one end in the box stretches.
EDGE_MOVES = [((236.6, 93.0, 250.0, 104.6), (MARGIN, 0.0)),     # J12 USB-C and its stubs, right edge
              ((212.7, 112.8, 239.7, 120.0), (0.0, MARGIN))]    # J3 terminal block, bottom edge

def _ring():
    x0, y0, x1, y1 = BOARD
    i, o = BAND_IN, BAND_OUT
    r = lambda *box: tuple(round(v, 3) for v in box)
    return {'v4_band_top': r(x0 + i, y0 + i, x1 - i, y0 + o), 'v4_band_bottom': r(x0 + i, y1 - o, x1 - i, y1 - i),
            'v4_band_left': r(x0 + i, y0 + i, x0 + o, y1 - i), 'v4_band_right': r(x1 - o, y0 + i, x1 - i, y1 - i)}

# name -> (copper layers, box). The ring is on every copper layer as a no-track area (the GND
# fill, or no fill on In3, runs to it); the PA bands are F.Cu or B.Cu clamp landings.
PA_BAND_BOTTOM = round(CORE[1] + 2.1, 3)
BANDS = {name: (('F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'B.Cu'), box) for name, box in _ring().items()}
BANDS['v4_band_pa_b'] = (('B.Cu',), (162.0, round(BOARD[1] + BAND_OUT, 3), 199.5, PA_BAND_BOTTOM))
BANDS['v4_band_pa_f'] = (('F.Cu',), (161.5, round(BOARD[1] + BAND_OUT, 3), 172.2, PA_BAND_BOTTOM))
PA_BANDS = ('v4_band_pa_b', 'v4_band_pa_f')

def mask_box(name):
    """Mask opening of a band: its copper box, run out to the board edge on the edge side."""
    x0, y0, x1, y1 = BANDS[name][1]
    bx0, by0, bx1, by1 = BOARD
    near = lambda v, e: abs(v - e) < BAND_IN + 0.01
    return (bx0 if near(x0, bx0) else x0, by0 if near(y0, by0) else y0,
            bx1 if near(x1, bx1) else x1, by1 if near(y1, by1) else y1)
