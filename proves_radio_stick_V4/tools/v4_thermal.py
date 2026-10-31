"""PA thermal (DECISIONS rows 39, 41): six-layer finite-difference model of the board in v4_outline.BOARD (0.5 mm grid per copper layer).

Plain python + numpy + scipy. Run: python3 v4_thermal.py [built]   (several minutes; 'built' runs only the as-built cases)
Each copper layer is a sheet (k_cu * t * fill). Neighbouring layers couple through FR4 (k_z 0.3 W/mK)
and through GND via barrels, which join only GND layers (they pass In3 +3V3 through an antipad).
Heat enters F.Cu under the U502 EP; Tj = T(EP nodes) + P * (theta_jc + R_solder).
Sinks, all at T_sink 40 C: convection h on both faces (air inside the enclosure), an optional gap pad
under the 8 x 8 mm B.Mask window, and optional clamp contact on exposed F.Cu/B.Cu edge bands.
"""
import math
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as sla
from v4_outline import BANDS, CORE, MARGIN, PA_BANDS

DX = 0.5                        # mm
# The grid stays aligned to the r4 outline (CORE), so the EP and gap-pad cells match r4's; the margin
# rounds up to whole cells (2.5 mm modelled for the 2.3 mm board margin).
PAD = DX * math.ceil(MARGIN / DX)
X0, Y0, X1, Y1 = CORE[0] - PAD, CORE[1] - PAD, CORE[2] + PAD, CORE[3] + PAD
NX, NY = int(round((X1 - X0) / DX)), int(round((Y1 - Y0) / DX))
K_CU, K_FR4 = 385.0, 0.3
P, THETA_JC, R_SOLDER, T_SINK, H_AIR = 2.3, 22.0, 1.0, 40.0, 6.0
OZ = {0.5: 15.2e-6, 1: 30.5e-6, 2: 61e-6}   # finished inner copper (JLC calculator: 0.6 / 1.2 mil)
# JLC06161H-7628: F / PP 0.2104 / In1 / core 0.4 / In2 / PP 0.2028 / In3 / core 0.4 / In4 / PP 0.2104 / B
GAPS = [0.2104, 0.4, 0.2028, 0.4, 0.2104]
BAND_X = (162.0, 208.0)         # clear of J2 (SMA, x < 160) and the MCU/USB/switch end
BAND_W = 2.0                    # exposed copper 0.3 .. 2.3 mm from the edge
H_CLAMP = 2000.0                # W/m2K per face, dry clamp, ENIG Cu on bare Al at ~0.5-1 MPa
R_GAPPAD = 1e-3 / (3.0 * 64e-6) + 3.0   # 1 mm k 3 pad over 8 x 8 mm, plus 3 K/W into the 40 C wall
VIA_T = 20e-6
BAND_VIAS = 0.68             # GND vias per mm2 in the PA bands (two staggered rows at 1.2 mm pitch)
FENCE_VIAS = 0.25            # perimeter band: one 0.6/0.3 via per 2 mm of its 2 mm width (route_v4.FENCE_PITCH)
# As built (v4_outline.BANDS): (face, box, vias per mm2); 0 is F.Cu, -1 is B.Cu
BUILT = [(0 if layer == 'F.Cu' else -1, box, BAND_VIAS if name in PA_BANDS else FENCE_VIAS)
         for name, (layers, box) in BANDS.items() for layer in ('F.Cu', 'B.Cu') if layer in layers]
# F.Cu band stretches a clamp cannot reach: J3's body (bottom edge) and J12's shell (right edge)
F_COVERED = [(212.6, 117.0, 239.7, 119.5), (245.0, 93.0, 248.0, 104.6)]

def layers(inner_oz):
    t = OZ[inner_oz]
    return [  # name, copper m, fill outside the band, joined by GND vias
        ('F.Cu', 35e-6, 0.60, True), ('In1 GND', t, 0.92, True), ('In2 sig+GND fill', t, 0.70, True),
        ('In3 +3V3', t, 0.85, False), ('In4 GND', t, 0.92, True), ('B.Cu', 35e-6, 0.70, True)]

def grid_masks(pa_xy, bands):
    yy, xx = np.mgrid[0:NY, 0:NX]
    x, y = X0 + (xx + 0.5) * DX, Y0 + (yy + 0.5) * DX
    ep = (abs(x - pa_xy[0]) <= 1.35) & (abs(y - pa_xy[1]) <= 1.35)
    square = (abs(x - pa_xy[0]) <= 5) & (abs(y - pa_xy[1]) <= 5)
    window = (abs(x - pa_xy[0]) <= 4) & (abs(y - pa_xy[1]) <= 4)
    band = {0: np.zeros_like(ep), -1: np.zeros_like(ep)}
    contact = {0: np.zeros_like(ep), -1: np.zeros_like(ep)}
    band_dens = np.zeros(ep.shape)
    inx = (x >= BAND_X[0]) & (x <= BAND_X[1])
    for face in (0, -1):
        if 'top' in bands: band[face] |= inx & (y >= Y0 + 0.3) & (y <= Y0 + 0.3 + BAND_W)
        if 'bottom' in bands: band[face] |= inx & (y <= Y1 - 0.3) & (y >= Y1 - 0.3 - BAND_W)
    band_dens[band[0] | band[-1]] = BAND_VIAS
    for face in (0, -1):
        contact[face] |= band[face]
    for face, (bx0, by0, bx1, by1), vias in BUILT if 'built' in bands else ():
        m = (x >= bx0) & (x <= bx1) & (y >= by0) & (y <= by1)
        band[face] |= m
        band_dens[m] = np.maximum(band_dens[m], vias)
        if face == 0:
            for cx0, cy0, cx1, cy1 in F_COVERED:
                m &= ~((x >= cx0) & (x <= cx1) & (y >= cy0) & (y <= cy1))
        contact[face] |= m
    # GND via density, vias per mm2: board average (496 GND vias), PA square (37), EP (9 x 0.3 mm), band rows
    dens = np.full(ep.shape, 0.16); dens[square] = 0.37; dens[ep] = 9 / 2.7 ** 2
    dens[band[0] | band[-1]] = np.maximum(dens, band_dens)[band[0] | band[-1]]
    drill = np.full(ep.shape, 0.25); drill[ep | band[0] | band[-1]] = 0.3
    return ep, window, band, contact, dens, drill

def solve(inner_oz=0.5, pa_xy=(188.0, 94.75), bands=(), gap_pad=False, h_clamp=H_CLAMP, t_sink=T_SINK, h_air=H_AIR):
    L = layers(inner_oz); nl = len(L); n = NX * NY
    ep, window, band, contact, dens, drill = grid_masks(pa_xy, bands)
    idx = lambda l: l * n + np.arange(n).reshape(NY, NX)
    rows, cols, vals = [], [], []
    diag = np.zeros(nl * n); b = np.zeros(nl * n)
    def link(a, c, g):
        a, c, g = a.ravel(), c.ravel(), np.broadcast_to(g, a.shape).ravel()
        rows.extend([a, c]); cols.extend([c, a]); vals.extend([-g, -g])
        np.add.at(diag, a, g); np.add.at(diag, c, g)
    for l, (_, t, fill, _) in enumerate(L):
        f = np.full((NY, NX), fill)
        if l in (0, nl - 1): f[band[0 if l == 0 else -1]] = 1.0
        g = K_CU * t * f            # sheet conductance between neighbour nodes (square cells)
        I = idx(l)
        link(I[:, 1:], I[:, :-1], 2 * g[:, 1:] * g[:, :-1] / (g[:, 1:] + g[:, :-1]))
        link(I[1:, :], I[:-1, :], 2 * g[1:, :] * g[:-1, :] / (g[1:, :] + g[:-1, :]))
    area = (DX * 1e-3) ** 2
    for l in range(nl - 1):
        link(idx(l), idx(l + 1), K_FR4 * area / (GAPS[l] * 1e-3))
    gnd = [l for l in range(nl) if L[l][3]]
    for a, c in zip(gnd, gnd[1:]):
        length = sum(GAPS[a:c]) * 1e-3
        g_via = K_CU * math.pi * (drill * 1e-3 + VIA_T) * VIA_T / length
        link(idx(a), idx(c), dens * area * 1e6 * g_via)
    sink = np.zeros((nl, NY, NX))
    sink[0] += h_air * area; sink[-1] += h_air * area
    if gap_pad: sink[-1][window] += 1.0 / R_GAPPAD / window.sum()
    sink[0][contact[0]] += h_clamp * area; sink[-1][contact[-1]] += h_clamp * area
    diag += sink.ravel()
    b[idx(0)[ep]] = P / ep.sum()
    A = sp.csr_matrix((np.concatenate(vals + [diag]),
                       (np.concatenate(rows + [np.arange(nl * n)]), np.concatenate(cols + [np.arange(nl * n)]))))
    T = sla.spsolve(A.tocsc(), b)
    t_ep = T[idx(0)[ep]].mean()
    return t_sink + t_ep + P * (THETA_JC + R_SOLDER), t_ep / P

if __name__ == '__main__':
    import sys
    print('2.3 W, theta_jc %.0f K/W, all sinks %.0f C, h_air %.0f, clamp %.0f W/m2K per face, band %.1f mm x %.0f mm, gap pad %.1f K/W'
          % (THETA_JC, T_SINK, H_AIR, H_CLAMP, BAND_W, BAND_X[1] - BAND_X[0], R_GAPPAD))
    cases = [('bare board, open still air 25 C, h 10', {'t_sink': 25.0, 'h_air': 10.0}),
             ('none (enclosed air only)', {}), ('(a) gap pad', {'gap_pad': True}),
             ('(b) top band', {'bands': ('top',)}), ('(b) both bands', {'bands': ('top', 'bottom')}),
             ('(c) gap pad + top band', {'gap_pad': True, 'bands': ('top',)}),
             ('(c) gap pad + both bands', {'gap_pad': True, 'bands': ('top', 'bottom')}),
             ('(b) top band, PA 5 mm up', {'bands': ('top',), 'pa_xy': (188.0, 89.75)}),
             ('(c) pad + both bands, PA 5 mm up', {'gap_pad': True, 'bands': ('top', 'bottom'), 'pa_xy': (188.0, 89.75)}),
             ('(b) as built bands', {'bands': ('built',)}),
             ('(c) gap pad + as built bands', {'gap_pad': True, 'bands': ('built',)})]
    if 'built' in sys.argv: cases = cases[-2:]
    print('%-34s %16s %16s %16s' % ('case', '0.5 oz inner', '1 oz inner', '2 oz inner'))
    for name, kw in cases:
        r = [solve(oz, **kw) for oz in (0.5, 1, 2)]
        print('%-34s ' % name + ' '.join('%6.0f C %4.1f K/W' % x for x in r), flush=True)
    for hc in (500.0, 5000.0):
        print('clamp %5.0f W/m2K: (c) gap pad + as built bands, 0.5 oz Tj %.0f C' % (hc, solve(0.5, bands=('built',), gap_pad=True, h_clamp=hc)[0]), flush=True)
