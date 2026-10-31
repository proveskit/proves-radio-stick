#!/usr/bin/env python3
"""Generate the V4 schematic from the V3 schematic.

Root sheet: V3 with the E22-400M30S (U3), its antenna cap C7, the RXEN pull-down R11
and the never-fitted test points TP1-TP7 removed, the antenna net promoted to a
global label, three new MCU signals (PD11/PD12/PD13) and a sheet symbol for rf.kicad_sch.

RF sheet: LR2021 transceiver, 32 MHz TCXO, discrete TX chain (match, pad, 1 W PA,
coupler with two log detectors, T/R switch, LPF) and RX chain (SAW, LNA), plus
the TX gate and hardware time-out. Drawn to the PROVES schematic style guide
(Greenberg, "Useful Schematics"): each block flows left to right and is wired, not
labelled; labels name nets on their wires and mark nets that leave a block; rails
point up and ground down. Design notes, rail annotations and probe-pad levels sit
in each block. Part sourcing (LCSC Part, MPN) comes from v4_supply.csv plus SUPPLY_DECISIONS.

Usage: python3 gen_v4_schematic.py   (run from tools/ with KiCad 10's symbol library; needs
../proves_radio_stick_V4.kicad_sch as copied from V3 at c07f66a; refuses to run twice).
Then check: sch_overlap.py on both sheets' SVG plots, and netlist_diff.py against the last netlist.
"""
import csv, math, os, uuid
from sexp import parse, dump, find, get, unq, q
import v4_symbols
from sch_build import Block, ladder, emit, snap, csnap, tw, num
from sch_geom import text_bbox

HERE = os.path.dirname(os.path.abspath(__file__))
V4 = os.path.dirname(HERE)
ROOT = os.path.join(V4, 'proves_radio_stick_V4.kicad_sch')
RF = os.path.join(V4, 'rf.kicad_sch')
PROJECT = 'proves_radio_stick_V4'
KICAD_SYM = os.environ.get('KICAD_SYMBOL_DIR', '/usr/share/kicad/symbols')
RF_SHEET_UUID = 'c6a3bad7-71bf-4333-8673-fcee75588ad2'
RF_FILE_UUID = '0b5d6c1e-6a52-4d1f-9a7b-2f3f6f1d4e01'

_ROOT_UIDS = [0]
def uid():
    _ROOT_UIDS[0] += 1
    return q(str(uuid.uuid5(uuid.UUID(RF_FILE_UUID), 'root/%d' % _ROOT_UIDS[0])))
def hidden(): return ['effects', ['font', ['size', '1.27', '1.27']], ['hide', 'yes']]
def at_of(e):
    a = get(e, 'at'); return float(a[1]), float(a[2])
def ref_of(sym):
    for p in find(sym, 'property'):
        if unq(p[1]) == 'Reference':
            return unq(p[2])

root = parse(open(ROOT).read())
assert not any(ref_of(s) == 'U501' for s in find(root, 'symbol')), 'already generated'
assert any(ref_of(s) == 'U3' for s in find(root, 'symbol')), 'expected the V3 sheet with U3'
root_uuid = unq(get(root, 'uuid')[1])
libsyms = get(root, 'lib_symbols')

# ---------------------------------------------------------------- lib symbols

def lib_symbol_from(libfile, name):
    lt = parse(open(os.path.join(KICAD_SYM, libfile + '.kicad_sym')).read())
    syms = {unq(s[1]): s for s in find(lt, 'symbol')}
    s = syms[name]
    ext = get(s, 'extends')
    if ext:
        parent = syms[unq(ext[1])]
        pname = unq(parent[1])
        s = [e for e in parent if not (isinstance(e, list) and e[0] == 'property')] + \
            [e for e in s if isinstance(e, list) and e[0] == 'property']
        s[1] = q(name)
        for sub in find(s, 'symbol'):
            sub[1] = q(unq(sub[1]).replace(pname, name, 1))
    s = list(s)
    s[1] = q(libfile + ':' + name)
    return s

v4_symbols.write(os.path.join(V4, 'symbols', 'proves_rf.kicad_sym'))
rf_libsyms = ['lib_symbols']
for name in v4_symbols.PARTS:
    s = v4_symbols.symbol(name)
    s[1] = q('proves_rf:' + name)
    rf_libsyms.append(s)
for libfile, name in [('Device', 'R'), ('Device', 'C'), ('Device', 'L'), ('Device', 'FerriteBead'),
                      ('Device', 'D'), ('Device', 'Thermistor_NTC'), ('74xGxx', '74LVC1G11'), ('74xGxx', '74LVC1G08'),
                      ('Comparator', 'LMV331'), ('Transistor_FET', '2N7002'), ('Connector', 'TestPoint'),
                      ('Connector', 'TestPoint_2Pole'), ('Connector', 'Conn_Coaxial'), ('power', 'GND'),
                      ('power', '+3V3'), ('power', 'PWR_FLAG')]:
    rf_libsyms.append(lib_symbol_from(libfile, name))
rf_libsyms.append([e for e in libsyms if isinstance(e, list) and e[0] == 'symbol'
                   and unq(e[1]) == 'easyeda2kicad:TPS22918DBV'][0])
LIB = {unq(s[1]): s for s in find(rf_libsyms, 'symbol')}
LIB.update({unq(s[1]): s for s in find(libsyms, 'symbol')})


def lib_pins3(lib_id):
    out = {}
    for sub in find(LIB[lib_id], 'symbol'):
        for p in find(sub, 'pin'):
            a = get(p, 'at')
            out.setdefault(unq(get(p, 'number')[1]), (float(a[1]), float(a[2]), float(a[3])))
    return out

def pin_xy(sx, sy, rot, px, py):
    r = math.radians(rot)
    return round(sx + px * math.cos(r) - py * math.sin(r), 4), round(sy - (px * math.sin(r) + py * math.cos(r)), 4)

def outward(rot, pang):
    a = math.radians(pang + 180 + rot)
    return round(math.cos(a)), -round(math.sin(a))

DIR_ANGLE = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}


class RootSheet:
    """The few items the root-sheet edit adds (wires, global labels, a note, the sheet symbol)."""
    def __init__(self):
        self.items = []

    def wire(self, x1, y1, x2, y2):
        self.items.append(['wire', ['pts', ['xy', num(x1), num(y1)], ['xy', num(x2), num(y2)]],
                           ['stroke', ['width', '0'], ['type', 'default']], ['uuid', uid()]])

    def label(self, name, x, y, d, glob):
        ang = DIR_ANGLE[d]
        just = 'left' if ang in (0, 90) else 'right'
        self.items.append(['global_label', q(name), ['shape', 'bidirectional'],
                           ['at', num(x), num(y), str(ang)], ['fields_autoplaced', 'yes'],
                           ['effects', ['font', ['size', '1.27', '1.27']], ['justify', just]], ['uuid', uid()],
                           ['property', '"Intersheetrefs"', '"${INTERSHEET_REFS}"',
                            ['at', num(x), num(y), '0'], hidden()]])

    def text(self, s, x, y, size=1.27):
        self.items.append(['text', q(s.replace('\n', '\\n')), ['exclude_from_sim', 'no'], ['at', num(x), num(y), '0'],
                           ['effects', ['font', ['size', str(size), str(size)]], ['justify', 'left', 'top']],
                           ['uuid', uid()]])

# ---------------------------------------------------------------- parts and sourcing

R0402, C0402, L0402 = 'Resistor_SMD:R_0402_1005Metric', 'Capacitor_SMD:C_0402_1005Metric', 'Inductor_SMD:L_0402_1005Metric'
R0603, L0603 = 'Resistor_SMD:R_0603_1608Metric', 'Inductor_SMD:L_0603_1608Metric'
C0805 = 'Capacitor_SMD:C_0805_2012Metric'
TP_PAD = 'TestPoint:TestPoint_Pad_1.0x1.0mm'
TP_RF = 'proves_rf:TestPoint_RF_1.0x1.0mm_GND'
# LCSC numbers already ordered on V3 or confirmed in research/rf-parts.md (by kind and value).
LCSC = {('R', '10k'): 'C25744', ('R', '1k'): 'C11702', ('R', '4.7k'): 'C25900', ('R', '100k'): 'C25741',
        ('C', '100nF'): 'C1525', ('C', '1uF'): 'C52923', ('C', '4.7uF'): 'C23733', ('C', '10uF'): 'C19702',
        ('C', '6.8pF'): 'C2169817', ('C', '12pF'): 'C161305', ('L', '22nH'): 'C84341'}
# Supply-chain rulings that override v4_supply.csv (tighter-tolerance LCSC stock instead of consigning).
SUPPLY_DECISIONS = {'L501': ('C337911', 'LQM18PN2R2MGHD'), 'L502': ('C98057', 'LQW15AN27NG00D'),
                    'L512': ('C91622', 'LQW15AN18NG00D'), 'L515': ('C113113', 'LQW15AN2N4B00D'),
                    'L505': ('C98064', 'LQW15AN4N7B00D'), 'L516': ('C6287355', 'LQG15HS1N1B02D')}
NO_STOCK = {'R511', 'R516', 'R518', 'R522', 'R535'}   # odd pad values with no LCSC stock


def load_supply():
    out = {}
    with open(os.path.join(HERE, 'v4_supply.csv')) as f:
        for row in csv.DictReader(f):
            if row['status'] in ('CONFIRMED', 'SUBSTITUTE') and row['lcsc']:
                for ref in row['refs'].split(','):
                    out[ref.strip()] = (row['lcsc'], row['mpn'])
    out.update(SUPPLY_DECISIONS)
    return out

SUPPLY = load_supply()


def part(lib, ref, value, fp, kind='', mpn='', ds='~', dnp=False, **extra):
    lcsc, smpn = SUPPLY.get(ref, (LCSC.get((kind, value), ''), ''))
    d = dict(lib=lib, ref=ref, value=value, dnp=dnp, Footprint=fp, Datasheet=ds)
    d['MPN'] = smpn or mpn
    d['LCSC Part'] = lcsc
    if ref in NO_STOCK:
        d['BOM Note'] = 'consign or nearest stocked value'
    d.update(extra)
    return d

def R(ref, val, fp=R0402, **kw): return part('Device:R', ref, val, fp, 'R', **kw)
def C(ref, val, fp=C0402, **kw): return part('Device:C', ref, val, fp, 'C', **kw)
def L(ref, val, fp=L0402, **kw): return part('Device:L', ref, val, fp, 'L', **kw)
def FB(ref): return part('Device:FerriteBead', ref, '50R@100MHz', L0402)
def TP2(ref): return part('Connector:TestPoint_2Pole', ref, 'RF probe', TP_RF)
def TP1(ref): return part('Connector:TestPoint', ref, 'RF probe', TP_PAD)
def DNP(ref, kind, fp=C0402): return part('Device:' + kind, ref, 'DNP', fp, kind, dnp=True)


def pin_off(lib_id, n):
    """Sheet offset of pin n's connection point from the symbol origin (unrotated)."""
    px, py, _ = lib_pins3(lib_id)[n]
    return px, -py


def ic_fields(lib_id):
    """Reference and value under the body, right of the bottom (ground) pins and their symbols."""
    from sch_geom import body_bbox
    x1, y1, x2, y2 = body_bbox(LIB[lib_id], 0, 0, 0)
    bottom = [pin_off(lib_id, n)[0] for n, (px, py, pa) in lib_pins3(lib_id).items() if pa == 90]
    x = max(bottom) + 2.54 if bottom else x1
    return {'Reference': (x, y2 + 1.905, 'left'), 'Value': (x, y2 + 4.445, 'left')}


def ic(b, lib, ref, value, x, y, nets, fields, **kw):
    p = part(lib, ref, value, kw.pop('fp'), **kw)
    p.pop('lib'), p.pop('ref'), p.pop('value')
    return b.sym(lib, ref, value, x, y, 0, nets=nets, f=fields, **p)


def place_ladder(b, x, y, items, right=None):
    """Build a ladder off to the side, then move it so its clear edge sits at `right` (or start at x)."""
    t = Block(LIB)
    end, marks, clear = ladder(t, 0, 0, items)
    dx = x if right is None else math.floor((right - clear) / 1.27 + 1e-6) * 1.27
    t.shift(dx, y)
    b.merge(t)
    return end + dx, {k: (v[0] + dx, v[1] + y) for k, v in marks.items()}, clear + dx


def note(b, s, gap=5.08):
    x1, y1, x2, y2 = b.bbox()
    b.text(s, x1, y2 + gap)


# ---------------------------------------------------------------- RF blocks (block-local mm)

def block_lr2021():
    b = Block(LIB, '1  LR2021 TRANSCEIVER (U501): SPI, SIMO SUPPLIES, RF PORTS')
    cx, cy = 0, 0
    U = b.sym('proves_rf:LR2021', 'U501', 'LR2021IMLTRT', cx, cy, nets={
        '24': 'LR_NSS', '23': 'LR_SCK', '22': 'LR_MOSI', '21': 'LR_MISO', '20': 'LR_NRESET', '25': 'LR_BUSY',
        '19': 'LR_DIO5', '18': 'LR_DIO6', '11': 'L:LNA_SD', '10': 'L:RF_LR_TX', '9': 'NC', '8': 'NC', '7': 'NC',
        '28': 'L:LR_RFO', '27': 'LR_RFO', '29': 'L:LR_RFI', '32': 'L:LR_RFO_HF', '31': 'L:LR_RFI_HF',
        '4': 'L:LR_XTA', '5': 'NC', '6': 'L:LR_VTCXO', '3': 'NC',
        '17': 'LR_VBAT', '1': 'LR_VR_PA', '2': 'LR_VPAX', '13': 'LR_VPAX1', '26': 'LR_VDCC', '12': 'LR_VDCC1',
        '16': 'LR_LXA', '14': 'LR_LXB', '15': 'P:GND', '30': 'P:GND', '33': 'P:GND'},
        f=ic_fields('proves_rf:LR2021'),
        **{k: v for k, v in part('proves_rf:LR2021', 'U501', 'LR2021IMLTRT',
                                 'proves_rf:QFN-32-1EP_5x5mm_P0.5mm_EP3.7x3.7mm_Vias5x5_0.2', mpn='LR2021IMLTRT',
                                 ds='https://www.semtech.com/products/wireless-rf/lora-plus/lr2021').items()
           if k not in ('lib', 'ref', 'value')})
    b.wire(b.pin('U501', '27'), b.pin('U501', '28'))
    # SPI and control series resistors at the chip (AN1200.66: slow the edges for desense).
    xpl, yp0 = b.pin('U501', '24')
    # Resistor rows at 5.08 mm start one row above NSS, so every jog but NSS's rises to its pin and
    # the staircase never crosses itself or the supply fan above the chip.
    x0 = xpl - 29.21
    x2 = x0 - 13.97
    spi = [('R502', 'SPI1_CS0', 'LR_NSS', '24'), ('R503', 'SPI1_SCK', 'LR_SCK', '23'),
           ('R504', 'SPI1_MOSI', 'LR_MOSI', '22'), ('R505', 'SPI1_MISO', 'LR_MISO', '21'),
           ('R506', 'RF1_RST', 'LR_NRESET', '20'), ('R507', 'RF1_IO0', 'LR_BUSY', '25'),
           ('R508', 'RF1_IO1', 'LR_DIO5', '19'), ('R509', 'RF1_IO2', 'LR_DIO6', '18')]
    for i, (ref, g, l, pn) in enumerate(spi):
        yr = yp0 - 2.54 + 5.08 * i
        p = R(ref, '470')
        b.sym(p.pop('lib'), p.pop('ref'), p.pop('value'), x2 - 3.81, yr, 90, nets={'1': 'G:' + g, '2': l},
              f='above', **p)
        xt = x0 + 2.54 * max(i - 1, 0) if i != 0 else x0 + 12.7 + 2.54
        px, py = b.pin('U501', pn)
        b.wire((x2, yr), (xt, yr), (xt, py), (px, py))
        b.label(l, x2 + 1.27, yr)
    # Top supplies: one ladder per SIMO/LDO pin, fanned out above the chip.
    t = Block(LIB)
    rows = [
        [('net', '+3V3', None), ('pwr', '+3V3'), ('ser', FB('FB501')), ('net', 'LR_VBAT'),
         ('sh', C('C501', '100nF')), ('sh', C('C502', '4.7uF')), ('flag',), ('mark', '17')],
        [('net', 'LR_VR_PA', 'in'), ('sh', C('C507', '47pF')), ('sh', C('C508', '47pF')),
         ('sh', C('C509', '1nF')), ('mark', '1')],
        [('net', 'LR_VPAX'), ('mark', '2', 0), ('sh', C('C505', '2.2uF')), ('ser', FB('FB503')),
         ('net', 'LR_VPAX1'), ('sh', C('C506', '2.2uF')), ('flag',), ('mark', '13')],
        [('net', 'LR_VDCC'), ('mark', '26', 0), ('sh', C('C503', '1uF')), ('ser', FB('FB502')),
         ('net', 'LR_VDCC1'), ('sh', C('C504', '1uF')), ('flag',), ('mark', '12')],
        [('net', 'LR_LXA'), ('mark', '16', 0), ('ser', L('L501', '2.2uH', fp=L0603)), ('net', 'LR_LXB'),
         ('mark', '14')]]
    x, marks = 0, {}
    for items in rows:
        if items[0][2:] == ('in',):
            x += tw(items[0][1]) + 2.54
        end, m, clear = ladder(t, csnap(x), 0, items)
        marks.update(m)
        x = clear + 5.08
    top = ['17', '1', '2', '13', '26', '12', '16', '14']
    pins = {n: b.pin('U501', n) for n in top}
    yt = pins['17'][1]
    dx = snap(sum(p[0] for p in pins.values()) / 8 - sum(marks[n][0] for n in top) / 8)
    left = sorted([n for n in top if marks[n][0] + dx < pins[n][0]], key=lambda n: pins[n][0])
    right = sorted([n for n in top if marks[n][0] + dx > pins[n][0]], key=lambda n: -pins[n][0])
    nlev = max(len(left), len(right))
    ys = yt - 2.54 * nlev - 17.78
    t.shift(dx, ys)
    b.merge(t)
    b.text('+3V3 = U2 TPS62085 buck (root sheet), (?, 3.32, ?) V, 3 A part.\n'
           'RF load: LR2021, LNA (L510), detectors 2 x 7 mA, logic; not budgeted yet.', dx, ys - 15.24)
    for group in (left, right):
        for k, n in enumerate(group):
            h = yt - 2.54 * (k + 1)
            (px, py), mx = pins[n], marks[n][0] + dx
            b.wire((px, py), (px, h), (mx, h), (mx, ys))
    note(b, 'Supplies and SIMO per Semtech e788v01a EVK: VBAT bead + 100 nF + 4.7 uF; VDCC2 -> bead -> VDCC1 and\n'
            'VPAX2 -> bead -> VPAX1 with 1 uF / 2.2 uF each side; L501 2.2 uH (0603) LXA-LXB, >= 1.5 mm from the chip,\n'
            'LX nets on an inner layer; VR_PA 47 pF + 47 pF + 1 nF. VBAT runs from +3V3 (always on); the 5 V RF_VCC\n'
            'only feeds the PA. R502-R509 470R at the chip on SPI/BUSY/NRESET/DIO5/DIO6 (AN1200.66 desense guidance).\n'
            'DIO5 = IRQ (RF1_IO1, PB8). DIO6 = RF1_IO2 (PC5). DIO7 = LNA shutdown, DIO8 = RF_LR_TX: both RF_SWITCH\n'
            'outputs (SetDioRfSwitchConfig): DIO7 low only in rx_lf, DIO8 high only in tx_lf. DIO7-11 are high-Z at\n'
            'POR, so R532 holds the LNA off and R537 holds RF_LR_TX low until firmware configures them.\n'
            'LR_RFO -> block 3, LR_RFI <- block 7, LR_RFO_HF / LR_RFI_HF -> block 9 (2.4 GHz), XTA / VTCXO -> block 2.')
    return b


def block_tcxo():
    b = Block(LIB, '2  REFERENCE: Y501 32 MHz TCXO')
    _, m, _ = ladder(b, 0, 0, [('net', 'LR_VTCXO', 'in'), ('ser', FB('FB504')), ('net', 'TCXO_VCC'),
                               ('sh', C('C510', '100nF')), ('flag',), ('gap', 5.08), ('mark', 'vcc')])
    mx, my = m['vcc']
    ox_, oy_ = pin_off('proves_rf:TCXO_2016', '4')
    xy, yy = mx - ox_, my + 7.62 - oy_
    ic(b, 'proves_rf:TCXO_2016', 'Y501', 'OW7EL89CENUXK7YLC-32M', xy, yy,
       {'4': 'TCXO_VCC', '3': 'TCXO_OUT', '1': 'NC', '2': 'P:GND'},
       {'Reference': (1.27, -5.08, 'left'), 'Value': (0, 5.715, 'left')},
       fp='Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm', mpn='OW7EL89CENUXK7YLC-32M', **{'LCSC Part': 'C48332760'})
    b.wire((mx, my), b.pin('Y501', '4'))
    ox, oy = b.pin('Y501', '3')
    ladder(b, ox, oy, [('net', 'TCXO_OUT'), ('ser', R('R501', '0')), ('net', 'LR_XTA', 'out')])
    note(b, '32 MHz clipped-sine TCXO, +/-0.5 ppm (218 Hz at 437 MHz),\n'
            'powered from LR2021 VTCXO (firmware sets 3.3 V) through FB504\n'
            '(AN1200.66). R501 0R: swap for a DC-block cap if the LR20xx\n'
            'datasheet TCXO section asks for one (unverified). XTB unconnected\n'
            'in TCXO mode. Footprint pinout 1 NC, 2 GND, 3 OUT, 4 VCC: check\n'
            'against the YXC drawing (unverified).')
    return b


def block_tx_match():
    b = Block(LIB, '3  TX MATCH AND DRIVE PAD (LR2021 RFO_LF -> PA)')
    ladder(b, 0, 0, [
        ('net', 'LR_RFO', 'in'), ('up', L('L502', '27nH'), 'L:LR_VR_PA'), ('ser', L('L503', '10nH', mpn='LQW15AN10NJ00D')),
        ('net', 'TXM1'), ('ser', C('C512', '47pF')), ('net', 'TXM2'), ('sh', C('C513', '15pF')),
        ('par', L('L504', '8.2nH', mpn='LQW15AN8N2J00D'), C('C514', '3.9pF')), ('net', 'TXM3'),
        ('sh', C('C515', '8.2pF')), ('ser', L('L505', '4.7nH')), ('net', 'LR_TX_OUT'), ('sh', DNP('C516', 'C')),
        ('tp', TP2('TP501'), '+16..+18 dBm est.'), ('sh', R('R510', '294')), ('ser', R('R511', '17.8')),
        ('net', 'PA_IN_PAD', 'out'), ('sh', R('R512', '294'))])
    note(b, 'LF PA match = Semtech EVK 868/915 topology (L2 C2 C3, L3||C4 2nd-harmonic notch, C9, L5) with every\n'
            'reactance scaled x2.04 to 437 MHz; L502 VR_PA choke >= 200 mA, Q >= 30. Starting values: replace with\n'
            'Semtech 490 MHz reference values (datasheet Table 7-20 / CN490 design) or the openEMS + S-parameter sim\n'
            'before order. C516 = tuning spot.\n'
            'R510-R512 = 3 dB pi pad (294/17.8/294): PA needs ~+13-15 dBm in for 30 dBm out at 15-17 dB gain, so the\n'
            'LR2021 runs ~+16-18 dBm (max +22). 6 dB: 150/37.4/150; 10 dB: 95.3/71.5/95.3.\n'
            'PA BYPASS (no bypass trace, it would loop around the PA): lift C517 and C526 and solder a coax pigtail\n'
            'TP501 -> TP503; the LR2021 then drives the coupler/switch/LPF at ~+22 dBm.')
    return b


def block_pa():
    b = Block(LIB, '4  POWER AMPLIFIER (U502 TQP7M9106) AND PA SUPPLY SWITCH (U503)')
    gnd = {n: 'P:GND' for n in ('2', '3', '6', '7', '8', '9', '10', '11', '12', '13', '17', '19', '20', '21', '22',
                                '23', '24', '25')}
    ic(b, 'proves_rf:TQP7M9106', 'U502', 'TQP7M9106', 0, 0,
       dict(gnd, **{'4': 'PA_RFIN', '5': 'PA_RFIN', '14': 'PA_RFOUT', '15': 'PA_RFOUT', '16': 'PA_RFOUT',
                    '1': 'PA_VCC', '18': 'PA_IREF'}),
       {'Reference': (5.08, 10.16, 'left'), 'Value': (5.08, 12.7, 'left')},
       fp='proves_rf:QFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm_Vias3x3_0.3', mpn='TQP7M9106',
       ds='https://www.qorvo.com/products/p/TQP7M9106')
    b.wire(b.pin('U502', '5'), b.pin('U502', '4'))
    b.wire(b.pin('U502', '16'), b.pin('U502', '15'), b.pin('U502', '14'))
    px, py = b.pin('U502', '4')
    end, _, clear = place_ladder(b, 0, py, [
        ('net', 'PA_IN_PAD', 'in'), ('ser', C('C517', '100pF')), ('net', 'PA_IN_M'), ('sh', DNP('C518', 'C')),
        ('ser', L('L506', '0', fp=L0603)), ('net', 'PA_RFIN'), ('sh', DNP('C519', 'C')),
        ('tp', TP2('TP502'), '+13..+15 dBm est.')], right=px - 2.54)
    b.wire((end, py), (px, py))
    ox, oy = b.pin('U502', '14')
    lt = L('L507', '47nH', fp='Inductor_SMD:L_1008_2520Metric', mpn='1008CS-470XJLC')
    lt['_topnet'] = 'PA_VCC'
    _, m, oclear = ladder(b, ox, oy, [
        ('net', 'PA_RFOUT'), ('up', lt, 'M:L507'), ('sh', C('C525', '15pF')), ('ser', C('C526', '100pF')),
        ('net', 'PA_OUT_M', 'out'), ('sh', DNP('C527', 'C')), ('tp', TP2('TP503'), '+30 dBm est.')])
    # Bias: VBIAS straight to PA_VCC, IREF through R515 + R514.
    vx, vy = b.pin('U502', '1')
    ix, iy = b.pin('U502', '18')
    yr = iy - 27.94
    b.sym('Device:R', 'R515', '280', ix, iy - 8.89, 0, nets={'1': 'PA_IREF_M', '2': 'PA_IREF'},
          **{k: v for k, v in R('R515', '280', fp=R0603).items() if k not in ('lib', 'ref', 'value')})
    b.sym('Device:R', 'R514', '240', ix, iy - 20.32, 0, nets={'1': 'PA_VCC', '2': 'PA_IREF_M'},
          **{k: v for k, v in R('R514', '240', fp=R0603).items() if k not in ('lib', 'ref', 'value')})
    b.wire((ix, iy), (ix, iy - 5.08))
    b.label('PA_IREF', ix, iy - 2.54)
    b.wire((ix, iy - 12.7), (ix, iy - 16.51))
    b.label('PA_IREF_M', ix, iy - 13.97)
    b.wire((ix, iy - 24.13), (ix, yr))
    b.wire((vx, vy), (vx, yr))
    lx, ly = m['L507']
    b.wire((lx, ly), (lx, yr))
    # PA_VCC rail from the switch, caps between the switch and VBIAS.
    rail = [('net', 'PA_VCC'), ('tp1', TP1('TP507')), ('sh', C('C520', '100pF')), ('sh', C('C521', '1nF')),
            ('sh', C('C522', '100nF')), ('sh', C('C523', '10uF', fp=C0805)), ('sh', C('C524', '100pF')),
            ('sh', C('C529', '22uF', fp=C0805))]
    rend, _, rclear = place_ladder(b, 0, yr, rail, right=vx - 2.54)
    b.wire((rend, yr), (lx, yr))
    rstart = min(w[0][0] for w in b.wires if w[0][1] == yr == w[1][1])
    x3, y3 = rstart - 10.16, yr + 2.54
    ic(b, 'easyeda2kicad:TPS22918DBV', 'U503', 'TPS22918DBVR', x3, y3,
       {'1': 'RF_VCC', '2': 'P:GND', '3': 'L:PA_PWR_EN', '4': 'NC', '5': 'PA_VCC', '6': 'PA_VCC'},
       {'Reference': (-6.35, -6.35, 'left'), 'Value': (1.27, -6.35, 'left')},
       fp='Package_TO_SOT_SMD:SOT-23-6', **{'LCSC Part': 'C131941'})
    b.wire(b.pin('U503', '5'), b.pin('U503', '6'), (rstart, yr))
    vix, viy = b.pin('U503', '1')
    iend, _, _ = place_ladder(b, 0, viy, [('net', 'RF_VCC', 'gin'), ('sh', C('C528', '1uF'))],
                              right=vix - 2.54 - tw('PA_PWR_EN') - 5.08)
    b.wire((iend, viy), (vix, viy))
    b.text('RF_VCC = USB VBUS via FB1 + U19 (root sheet)\n'
           '(4.5, 5.0, 5.5) V @ (?, 0.65, 0.8) A est. in TX', iend - 50.8, viy - 12.7)
    b.text('PA_VCC = RF_VCC through U503, on only while PA_PWR_EN\n'
           '(4.5, 5.0, 5.5) V @ (0, 0.65, 0.8) A est.', rstart + 2.54, yr - 12.7)
    # PA temperature divider (RT501 sits at the PA pad).
    tx = max(oclear, lx + 15.24) + 5.08
    ty = yr + 7.62
    b.sym('Device:R', 'R545', '10k', tx, ty + 3.81, 0, nets={'1': 'P:+3V3', '2': 'PA_TEMP'},
          **{k: v for k, v in R('R545', '10k').items() if k not in ('lib', 'ref', 'value')})
    b.sym('Device:Thermistor_NTC', 'RT501', '10k NTC', tx, ty + 19.05, 0, nets={'1': 'PA_TEMP', '2': 'P:GND'},
          **{k: v for k, v in part('Device:Thermistor_NTC', 'RT501', '10k NTC', R0402, mpn='NCP15XH103F03RC').items()
             if k not in ('lib', 'ref', 'value')})
    b.wire((tx, ty + 7.62), (tx, ty + 15.24))
    b.wire((tx, ty + 11.43), (tx + 5.08, ty + 11.43))
    b.label('PA_TEMP', tx + 5.08, ty + 11.43, 0, glob=True)
    note(b, 'TQP7M9106 2 W InGaP HBT (50-1500 MHz, P1dB +33 dBm, 5 V): replaces OreSat C3\'s EOL TQP7M9105. Bias per\n'
            'Qorvo PCB900: VBIAS = VCC; IREF via R514 240R + R515 280R 1% -> ICQ ~455 mA. L507 collector choke 47 nH\n'
            '>= 1 A (1008). C525 shunt at ~10 mm from the pins and L506/C518/C519 input match are STARTING VALUES: set\n'
            'them from Qorvo\'s 450-800 MHz reference design (ra008346) / S-parameters before order (datasheet tunes\n'
            '920-960 MHz only). Unmatched S21 at 400 MHz is 11.4 dB; expect ~17 dB tuned (guess).\n'
            'U503 TPS22918 powers the PA from PA_PWR_EN = RF1_TX_EN AND RF_TOT_OK (U511), so firmware raises TX_EN\n'
            '>= 1 ms before the LR2021 starts TX (CT open). PA draws ~0.6-0.8 A at 5 V: 1.5 A USB-C host.\n'
            'Exposed pad: full via field into In1/B.Cu GND. Dissipation ~2.3-3 W at 30 dBm (EE-03): firmware duty\n'
            'budget from PA_TEMP (RT501 NTC at the PA pad, PA3 ADC1_IN8).')
    return b


def detector(b, x, y, chain, u, out, det, cap, caps, en_x):
    """One coupler arm: pad, DC block, 50R load, LT5534, RC to the ADC."""
    end, _, clear = ladder(b, x, y, chain)
    xu = csnap(max(clear + 2.54 + tw('PA_EN') + 6.35, en_x)) - pin_off('proves_rf:LT5534', '6')[0]
    ic(b, 'proves_rf:LT5534', u, 'LT5534ESC6', xu, y + 1.27,
       {'6': chain[-2][1], '1': 'L:PA_EN', '3': out, '4': '+3V3', '2': 'P:GND', '5': 'P:GND'},
       ic_fields('proves_rf:LT5534'),
       fp='Package_TO_SOT_SMD:SOT-363_SC-70-6', mpn='LT5534ESC6#TRPBF', **{'LCSC Part': 'C459867'})
    b.wire((end, y), b.pin(u, '6'))
    ox, oy = b.pin(u, '3')
    ladder(b, ox, oy, [('net', out), ('ser', R(det[0], '1k')), ('net', det[1], 'gout'), ('sh', C(cap, '10nF'))])
    vx, vy = b.pin(u, '4')
    yv = vy - 12.7
    b.wire((vx, vy), (vx, yv))
    ladder(b, vx, yv, [('net', '+3V3', None), ('pwr', '+3V3'), ('sh', C(caps[0], '100nF')),
                       ('sh', C(caps[1], '100pF'))])
    return xu


def block_coupler():
    b = Block(LIB, '5  COUPLER (U504) AND FWD/REF POWER DETECTORS (U505, U506)')
    ic(b, 'proves_rf:BDCN-20-13+', 'U504', 'BDCN-20-13+', 0, 0,
       {'1': 'L:PA_OUT_M', '4': 'L:SW_TX', '6': 'CPL_FWD', '3': 'CPL_REV', '2': 'P:GND', '5': 'P:GND'},
       ic_fields('proves_rf:BDCN-20-13+'),
       fp='Filter:Filter_Mini-Circuits_FV1206-1', mpn='BDCN-20-13+',
       ds='https://www.minicircuits.com/pdfs/BDCN-20-13+.pdf', **{'LCSC Part': 'C5362457'})
    fx, fy = b.pin('U504', '6')
    rx, ry = b.pin('U504', '3')
    yR = fy - 22.86
    yF = yR - 34.29
    b.wire((rx, ry), (rx, yR))
    b.wire((fx, fy), (fx, yF))
    rev = [('net', 'CPL_REV'), ('sh', R('R521', '95.3')), ('ser', R('R522', '71.5')), ('net', 'REV_PAD'),
           ('sh', R('R523', '95.3')), ('ser', C('C534', '1nF')), ('net', 'REV_RF'), ('sh', R('R524', '47'))]
    fwd = [('net', 'CPL_FWD'), ('sh', R('R516', '61.9')), ('ser', R('R517', '249')), ('net', 'FWD_PAD'),
           ('sh', R('R518', '61.9')), ('ser', C('C530', '1nF')), ('net', 'FWD_RF'), ('sh', R('R519', '47'))]
    # Lay both arms out once to find a common detector column, then draw them for real.
    c1 = ladder(Block(LIB), fx, yF, fwd)[2]
    c2 = ladder(Block(LIB), rx, yR, rev)[2]
    en_x = csnap(max(c1, c2) + 2.54 + tw('PA_EN') + 6.35)
    detector(b, fx, yF, fwd, 'U505', 'FWD_VOUT', ('R520', 'RF_FWD_DET'), 'C531', ('C532', 'C533'), en_x)
    detector(b, rx, yR, rev, 'U506', 'REV_VOUT', ('R525', 'RF_REF_DET'), 'C535', ('C536', 'C537'), en_x)
    note(b, 'BDCN-20-13+: ~23.5 dB coupling at 437 MHz, 0.17 dB loss, directivity only 12-13 dB: REF is good\n'
            'for open/short/VSWR > ~2.5 detection, not precision VSWR. FWD at 30 dBm = +6.5 dBm -> 20 dB pi pad\n'
            '(61.9/249/61.9) -> -13.5 dBm into U505. REF -> 10 dB pad (95.3/71.5/95.3). LT5534 range -60..0 dBm,\n'
            '~41 mV/dB, VOUT 0.14-2.4 V straight into STM32 ADC4: RF_FWD_DET = PD11 (ADC4_IN15),\n'
            'RF_REF_DET = PD12 (ADC4_IN16). Detectors enabled only while PA_EN is high (7 mA each).')
    return b


def block_switch():
    b = Block(LIB, '6  T/R SWITCH (U507 QPC1022) AND 5th-ORDER LPF -> ANTENNA')
    ic(b, 'proves_rf:QPC1022', 'U507', 'QPC1022', 0, 0,
       {'4': 'L:SW_RX', '8': 'L:SW_TX', '5': 'SW_CTRL', '6': 'SW_EN', '2': 'SW_ANT', '7': '+3V3',
        '1': 'P:GND', '3': 'P:GND', '9': 'P:GND'},
       ic_fields('proves_rf:QPC1022'),
       fp='proves_rf:Qorvo_QPC1022_LGA-9_1.1x1.5mm', mpn='QPC1022TR7',
       ds='https://www.qorvo.com/products/p/QPC1022')
    ax, ay = b.pin('U507', '2')
    ladder(b, ax, ay, [
        ('net', 'SW_ANT'), ('tp', TP2('TP504'), '~+30 dBm est. (TX)'),
        ('sh', C('C541', '6.8pF', mpn='GJM1555C1H6R8WB01D')),
        ('ser', L('L508', '22nH', fp=L0603, mpn='LQW18AN22NG00D')), ('net', 'LPF_M'),
        ('sh', C('C542', '12pF', mpn='GJM1555C1H120GB01D')),
        ('ser', L('L509', '22nH', fp=L0603, mpn='LQW18AN22NG00D')), ('net', 'RF_ANT', 'gout'),
        ('sh', C('C543', '6.8pF', mpn='GJM1555C1H6R8WB01D'))])
    vx, vy = b.pin('U507', '7')
    b.wire((vx, vy), (vx, vy - 15.24))
    ladder(b, vx, vy - 15.24, [('net', '+3V3', None), ('pwr', '+3V3'), ('sh', C('C538', '2.2nF'))])
    # CTRL: 10k/10k divider to 1.65 V; Q501 pulls it low (TX) while PA_EN is high.
    cx, cy = b.pin('U507', '5')
    t = Block(LIB)
    q = part('Transistor_FET:2N7002', 'Q501', '2N7002', 'Package_TO_SOT_SMD:SOT-23', **{'LCSC Part': 'C8545'})
    end, m, clear = ladder(t, 0, 0, [('net', 'SW_CTRL'), ('up', R('R526', '10k'), 'P:+3V3'), ('mark', 'q'),
                                     ('gap', 10.16), ('sh', R('R527', '10k')), ('sh', C('C539', '100pF'))])
    mx, my = m['q']
    q.pop('lib'), q.pop('ref'), q.pop('value')
    t.sym('Transistor_FET:2N7002', 'Q501', '2N7002', mx - 2.54, my + 2.54 + 5.08, 0,
          nets={'1': 'L:PA_EN', '3': 'SW_CTRL', '2': 'P:GND'}, f={'Reference': (5.08, -1.27, 'left'),
                                                                  'Value': (5.08, 1.27, 'left')}, **q)
    t.wire((mx, my), (mx, my + 2.54))
    dx = math.floor((cx - 12.7 - tw('SW_TX') - 5.08 - clear) / 1.27) * 1.27
    t.shift(dx, cy)
    b.merge(t)
    b.wire((end + dx, cy), (cx, cy))
    ex, ey = b.pin('U507', '6')
    ye = cy + 33.02
    eend, _, _ = place_ladder(b, 0, ye, [('net', 'SW_EN'), ('up', R('R528', '10k'), 'P:+3V3'),
                                         ('sh', R('R529', '10k')), ('sh', C('C540', '100pF'))], right=ex - 5.08)
    b.wire((eend, ye), (ex - 2.54, ye), (ex - 2.54, ey), (ex, ey))
    note(b, 'QPC1022: CTRL high = ANT-RF1, low = ANT-RF2; EN low = shutdown. CTRL/EN abs max 3.0 V, VIH 1.3-2.75 V,\n'
            'so 10k/10k dividers give 1.65 V from 3.3 V logic. EN always on. RX on RF1 and TX on RF2 so the TX/RX loop\n'
            'routes on one layer; Q501 inverts PA_EN, so CTRL low = TX. Q501 off (PA_EN low, time-out, cold start)\n'
            '= CTRL 1.65 V = antenna on RX.\n'
            'LPF: 0.1 dB Chebyshev, ripple edge 520 MHz: 6.8p-22n-12p-22n-6.8p; ideal 0.05 dB at 437, 26 dB at\n'
            '874 MHz, 46 dB at 1311 MHz. High-Q C0G (GJM) and 0603 wirewound (LQW18).\n'
            'L2 (root sheet) 120 nH shunt at J2 = ESD/DC path to GND.')
    return b


def block_rx():
    b = Block(LIB, '7  RX: SAW (FL501), LNA (U508), SPARE FILTER (FL502), RX PAD AND MATCH')
    ic(b, 'proves_rf:TA0692A', 'FL501', 'TA0692A', 0, 1.27,
       {'2': 'L:SW_RX', '5': 'SAW_OUT', '1': 'P:GND', '3': 'P:GND', '4': 'P:GND', '6': 'P:GND'},
       ic_fields('proves_rf:TA0692A'),
       fp='Filter:Filter_SAW-6_3.8x3.8mm', mpn='TA0692A')
    ox, oy = b.pin('FL501', '5')
    end, _, clear = ladder(b, ox, oy, [('net', 'SAW_OUT'), ('ser', C('C544', '100pF')), ('net', 'LNA_IN')])
    xu = csnap(clear + 2.54) - pin_off('proves_rf:TQP3M9036', '2')[0]
    ic(b, 'proves_rf:TQP3M9036', 'U508', 'TQP3M9036', xu, 1.27,
       {'2': 'LNA_IN', '6': 'LNA_SD_R', '7': 'LNA_RFOUT', '1': 'NC', '3': 'NC', '4': 'NC', '5': 'NC', '8': 'NC',
        '9': 'P:GND'},
       ic_fields('proves_rf:TQP3M9036'),
       fp='proves_rf:Qorvo_DFN-8-1EP_2x2mm_P0.5mm_Vias2_0.2', mpn='TQP3M9036', **{'LCSC Part': 'C920261'})
    b.wire((end, 0), b.pin('U508', '2'))
    sx, sy = b.pin('U508', '6')
    ysd = sy + 24.13
    send, _, _ = place_ladder(b, 0, ysd, [('net', 'LNA_SD', 'in'), ('up', R('R532', '10k'), 'P:+3V3'),
                                          ('ser', R('R531', '1k')), ('net', 'LNA_SD_R')], right=sx - 5.08)
    b.wire((send, ysd), (sx - 2.54, ysd), (sx - 2.54, sy), (sx, sy))
    ox, oy = b.pin('U508', '7')
    lt = L('L510', '68nH', fp=L0603, mpn='LQW18AN68NG00D')
    lt['_topnet'] = '+3V3'
    end, m, clear = ladder(b, ox, oy, [
        ('net', 'LNA_RFOUT'), ('up', lt, 'M:L510'), ('ser', C('C547', '100pF')), ('net', 'LNA_OUT_DC'),
        ('tp', TP2('TP505'), '~+2 dBm est. in TX (leakage)')])
    lx, ly = m['L510']
    b.wire((lx, ly), (lx, ly - 7.62))
    ladder(b, lx, ly - 7.62, [('net', '+3V3', None), ('pwr', '+3V3'), ('gap', 7.62), ('sh', C('C545', '100pF')),
                              ('sh', C('C546', '1uF'))])
    # Spare SAW footprint FL502 in line, R533 0R bypass on a loop above it.
    a = csnap(clear)
    b.wire((end, 0), (a, 0))
    fl = part('proves_rf:TA0692A', 'FL502', 'DNP (spare SAW)', 'Filter:Filter_SAW-6_3.8x3.8mm', dnp=True)
    fl.pop('lib'), fl.pop('ref'), fl.pop('value')
    b.sym('proves_rf:TA0692A', 'FL502', 'DNP (spare SAW)', a + 12.7, 1.27, 0,
          nets={'2': 'LNA_OUT_DC', '5': 'RX_POST', '1': 'P:GND', '3': 'P:GND', '4': 'P:GND', '6': 'P:GND'},
          f=ic_fields('proves_rf:TA0692A'), **fl)
    rb = R('R533', '0')
    rb.pop('lib'), rb.pop('ref'), rb.pop('value')
    b.sym('Device:R', 'R533', '0', a + 12.7, -10.16, 90, nets={'1': 'LNA_OUT_DC', '2': 'RX_POST'}, f='series', **rb)
    bx = a + 25.4
    b.wire((a, 0), b.pin('FL502', '2'))
    b.wire(b.pin('FL502', '5'), (bx, 0))
    b.wire((a, 0), (a, -10.16), b.pin('R533', '1'))
    b.wire(b.pin('R533', '2'), (bx, -10.16), (bx, 0))
    ladder(b, bx, 0, [
        ('net', 'RX_POST'), ('gap', 12.7), ('sh', R('R534', '95.3')), ('ser', R('R535', '71.5')), ('net', 'LR_RX_IN'),
        ('sh', R('R536', '95.3')), ('tp', TP2('TP506'), '<= +8 dBm est.'),
        ('ser', C('C548', '39pF')), ('net', 'RXM1'), ('sh', C('C549', '4.7pF')),
        ('ser', L('L511', '47nH', mpn='LQW15AN47NJ00D')), ('net', 'LR_RFI', 'out')])
    note(b, 'SAW before LNA (blocking first; costs ~1.4 dB NF). TA0692A: 433 MHz centre, >= 20 MHz BW, 1.4 dB IL,\n'
            '+10 dBm max in (after the switch: TX leakage 30 - 46 = -16 dBm). No 436.5 MHz part found.\n'
            'TQP3M9036: 50-2000 MHz, NF ~0.4 dB, ~19 dB gain, OP1dB +18 dBm at 3.3 V via L510 68 nH (Qorvo board).\n'
            'SD high = off: R532 holds it off until LR2021 DIO7 (RF switch output) pulls it low in RX.\n'
            'FL502 = spare filter footprint (2nd SAW, as OreSat C3) with R533 0R bypass fitted.\n'
            'R534-R536 = 10 dB RX pad (EE-04): a 30 dBm stick 1 m away puts ~+5 dBm at J2; the saturated LNA\n'
            '(+18 dBm) then lands at +8 dBm, under the LR2021 +10 dBm abs max. Costs ~1 dB NF; 0R/DNP removes it.\n'
            'RX match = EVK RFI_LF (C8 series, C7 shunt, L4 series) scaled x2.04: tune before order.')
    return b


def block_gate():
    b = Block(LIB, '8  TX GATE (U509, U511) AND HARDWARE TX TIME-OUT (U510)')
    x1, x2 = 12.7, 27.94
    yd = 35.56
    b.label('RF1_TX_EN', 0, 0, 180, glob=True)
    for ref, val, x, n2 in (('R540', '10k', x1, 'TOT_DIS'), ('R539', '1M', x2, 'TOT_RC')):
        p = R(ref, val)
        p.pop('lib'), p.pop('ref'), p.pop('value')
        b.sym('Device:R', ref, val, x, 6.35, 0, nets={'1': 'RF1_TX_EN', '2': n2}, **p)
        b.wire((x, 0), (x, 2.54))
        b.wire((x, 10.16), (x, yd))
    d = part('Device:D', 'D501', '1N4148WS', 'Diode_SMD:D_SOD-323')
    d.pop('lib'), d.pop('ref'), d.pop('value')
    b.sym('Device:D', 'D501', '1N4148WS', (x1 + x2) / 2, yd, 0, nets={'1': 'TOT_DIS', '2': 'TOT_RC'},
          f={'Reference': (0, -2.54, None), 'Value': (0, 2.54, None)}, **d)
    b.wire((x1, yd), b.pin('D501', '1'))
    b.wire(b.pin('D501', '2'), (x2, yd))
    b.label('TOT_DIS', x1, 15.24)
    # Comparator: TOT_RC on IN-, TOT_REF (R541/R542 + R544 hysteresis) on IN+.
    yc = 20.32
    rend, rm, rclear = ladder(b, x2 + 12.7, yc - 2.54, [
        ('net', 'TOT_REF'), ('up', R('R541', '100k'), 'P:+3V3'), ('sh', R('R542', '180k')), ('markup', 'hy')])
    xc = csnap(rclear + 2.54) + 7.62
    ic(b, 'Comparator:LMV331', 'U510', 'LMV331', xc, yc,
       {'1': 'TOT_REF', '3': 'TOT_RC', '4': 'RF_TOT_OK', '5': 'P:+3V3', '2': 'P:GND'},
       {'Reference': (2.54, -6.35, 'left'), 'Value': (2.54, 6.35, 'left')},
       fp='Package_TO_SOT_SMD:SOT-353_SC-70-5', mpn='LMV331IDCKR', **{'LCSC Part': 'C7976'})
    b.wire((rend, yc - 2.54), b.pin('U510', '1'))
    mx = xc - 10.16
    tend, _, _ = ladder(b, x2, yd, [('net', 'TOT_RC'), ('sh', C('C551', '10uF', fp=C0805))])
    b.wire((tend, yd), (mx, yd), (mx, yc + 2.54), b.pin('U510', '3'))
    c5 = C('C552', '100nF')
    c5.pop('lib'), c5.pop('ref'), c5.pop('value')
    b.sym('Device:C', 'C552', '100nF', xc + 12.7, yc + 15.24, 0, nets={'1': 'P:+3V3', '2': 'P:GND'}, **c5)
    ox, oy = b.pin('U510', '4')
    oend, om, oclear = ladder(b, ox, oy, [('net', 'RF_TOT_OK', None), ('markup', 'fb'), ('up', R('R543', '10k'), 'P:+3V3'),
                                          ('mark', 'g')])
    hx = rm['hy'][0]
    fbx = om['fb'][0]
    yh = yc - 13.97
    r44 = R('R544', '1M')
    r44.pop('lib'), r44.pop('ref'), r44.pop('value')
    b.sym('Device:R', 'R544', '1M', csnap(hx + 5.08) + 3.81, yh, 90, nets={'1': 'TOT_REF', '2': 'RF_TOT_OK'},
          f='above', **r44)
    b.wire((hx, yc - 2.54), (hx, yh), b.pin('R544', '1'))
    b.wire(b.pin('R544', '2'), (fbx, yh), (fbx, oy))
    gx, gy = om['g']
    b.wire((gx, gy), (gx, gy + 5.08), (gx + 2.54, gy + 5.08))
    b.label('RF_TOT_OK', gx + 2.54, gy + 5.08, 0, glob=True)
    # Gates: U511 (PA supply) above U509 (PA_EN).
    xb = csnap(oend + 45.72)
    yb, ya = 15.24, 45.72
    ic(b, '74xGxx:74LVC1G08', 'U511', '74LVC1G08', xb, yb,
       {'1': 'RF1_TX_EN', '2': 'RF_TOT_OK', '4': 'PA_PWR_EN', '5': 'P:+3V3', '3': 'P:GND'},
       {'Reference': (-5.08, -7.62, None), 'Value': (7.62, 7.62, None)},
       fp='Package_TO_SOT_SMD:SOT-353_SC-70-5', mpn='SN74LVC1G08DCKR')
    ic(b, '74xGxx:74LVC1G11', 'U509', '74LVC1G11', xb, ya,
       {'1': 'RF1_TX_EN', '3': 'RF_LR_TX', '6': 'RF_TOT_OK', '4': 'PA_EN', '5': 'P:+3V3', '2': 'P:GND'},
       {'Reference': (-5.08, -10.16, None), 'Value': (7.62, 10.16, None)},
       fp='Package_TO_SOT_SMD:SOT-363_SC-70-6', mpn='SN74LVC1G11DCKR')
    for ref, x, y in (('C553', xb + 10.16, yb - 10.16), ('C550', xb + 10.16, ya - 13.97)):
        p = C(ref, '100nF')
        p.pop('lib'), p.pop('ref'), p.pop('value')
        b.sym('Device:C', ref, '100nF', x, y, 0, nets={'1': 'P:+3V3', '2': 'P:GND'}, **p)
    xe, xt = xb - 22.86, xb - 17.78
    a1 = b.pin('U511', '1')
    a2 = b.pin('U511', '2')
    g1 = b.pin('U509', '1')
    g6 = b.pin('U509', '6')
    g3 = b.pin('U509', '3')
    b.wire((0, 0), (xe, 0), (xe, a1[1]), a1)
    b.wire((xe, a1[1]), (xe, g1[1]), g1)
    b.wire((oend, oy), (xt, oy))
    b.wire(a2, (xt, a2[1]), (xt, g6[1]), g6)
    lend, _, _ = place_ladder(b, 0, g3[1], [('net', 'RF_LR_TX', 'in'), ('sh', R('R537', '100k'))], right=xe - 2.54)
    b.wire((lend, g3[1]), g3)
    ladder(b, *b.pin('U511', '4'), [('net', 'PA_PWR_EN', 'out'), ('sh', R('R546', '100k'))])
    ladder(b, *b.pin('U509', '4'), [('net', 'PA_EN', 'out'), ('sh', R('R538', '100k')), ('tp1', TP1('TP508'))])
    note(b, 'PA_PWR_EN = RF1_TX_EN (MCU PA2) AND RF_TOT_OK (U511) -> U503 PA supply, so the PA is biased before\n'
            'the LR2021 starts TX. PA_EN = RF1_TX_EN AND RF_LR_TX (LR2021 DIO8, high only in tx_lf) AND RF_TOT_OK\n'
            '(U509) -> T/R switch CTRL and detector enables. Time-out: R539 1M x C551 10uF charges while RF1_TX_EN\n'
            'is high; U510 trips at ~2.19 V and re-arms at ~1.99 V (R544 1M hysteresis) after ~10 s of continuous\n'
            'TX_EN, dropping both enables (PA off, switch to RX). D501 + R540 10k discharge C551 when TX_EN falls\n'
            '(<= 0.3 mA into PA2). Firmware reads RF_TOT_OK on PD13. All enables default low (R537/R538/R546 100k,\n'
            'R12 on root).')
    return b


def block_hf():
    b = Block(LIB, '9  2.4 GHz PORT J501 (EXPERIMENTAL: +12 dBm, NO PA, LNA OR FILTER)')
    end, m, clear = ladder(b, 0, 0, [
        ('net', 'LR_RFO_HF', 'in'), ('up', L('L512', '18nH'), 'L:LR_VR_PA'),
        ('ser', L('L513', '1.5nH', mpn='LQW15AN1N5C00D')), ('net', 'HF1'), ('ser', C('C560', '6.8pF')),
        ('net', 'HF2'), ('sh', C('C561', '2.7pF')), ('par', L('L514', '1.6nH', mpn='LQW15AN1N6C00D'), C('C562', '1.1pF')),
        ('net', 'HF3'), ('mark', 'hf3'), ('sh', C('C565', '1.2pF')), ('ser', L('L516', '1.1nH')),
        ('net', 'RF_ANT_HF'), ('sh', C('C566', '2.0pF')), ('sh', DNP('L517', 'L', L0402))])
    j = part('Connector:Conn_Coaxial', 'J501', 'U.FL 2.4 GHz', 'Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical',
             mpn='U.FL-R-SMT-1(10)')
    j.pop('lib'), j.pop('ref'), j.pop('value')
    jx = csnap(clear + 2.54) + 5.08
    b.sym('Connector:Conn_Coaxial', 'J501', 'U.FL 2.4 GHz', jx, 0, 0, nets={'1': 'RF_ANT_HF', '2': 'P:GND'},
          f={'Reference': (2.54, -6.35, 'left'), 'Value': (2.54, -3.81, 'left')}, **j)
    b.wire((end, 0), b.pin('J501', '1'))
    hx, hy = m['hf3']
    yrx = 22.86
    rend, _, _ = place_ladder(b, 0, yrx, [('net', 'LR_RFI_HF', 'in'), ('ser', L('L515', '2.4nH')), ('net', 'HF4'),
                                          ('sh', DNP('C563', 'C')), ('ser', C('C564', '18pF')), ('net', 'HF3', None)],
                              right=hx - 2.54)
    b.wire((rend, yrx), (hx, yrx), (hx, hy))
    note(b, 'Semtech e788v01a EVK 2.4 GHz network, values unchanged (EVK refs): VR_PA choke L512 [L7], RFO_HF L513 [L8]\n'
            '- C560 [C13] - C561 shunt [C14] - L514||C562 [L9||C15]; RFI_HF L515 [L6] - C563 DNP [C11] - C564 [C12];\n'
            'common node C565 [C19] - L516 [L10] - C566 [C20], L517 DNP [L15]. Switchless direct tie: TX and RX share\n'
            'J501. +12 dBm max, no PA, LNA or filter; 2390-2450 MHz is amateur, 2.4-2.4835 GHz ISM. Leave J501 empty\n'
            'and the HF path idle in firmware if it is not needed.')
    return b


# ---------------------------------------------------------------- sheet layout

MARGIN = 5.08
TITLE_H = 6.35
# Frame top-left corner of each block on an A1 sheet (841 x 594 mm). Rows follow the signal:
# transceiver -> TX match -> PA on top; reference, TX gate, coupler, switch/antenna below; RX and the
# 2.4 GHz port at the bottom. One sheet keeps every net name (/RF/...) that the layout tools use.
POS = {1: (25.4, 25.4), 3: (309.88, 25.4), 4: (527.05, 25.4),
       2: (25.4, 198.12), 8: (156.21, 198.12), 5: (382.27, 198.12), 6: (590.55, 198.12),
       9: (25.4, 383.54), 7: (382.27, 383.54)}
PAPER, PAPER_W = 'A1', 841


def frame(b):
    x1, y1, x2, y2 = b.bbox()
    b.frame = (x1 - MARGIN, y1 - MARGIN - TITLE_H, max(x2, x1 + tw(b.title, 2.0)) + MARGIN, y2 + MARGIN)


def build_rf():
    blocks = [block_lr2021(), block_tcxo(), block_tx_match(), block_pa(), block_coupler(), block_switch(),
              block_rx(), block_gate(), block_hf()]
    for b in blocks:
        frame(b)
    if not POS:   # shelf-pack for a first look
        x, y, h = 15.24, 15.24, 0
        for i, b in enumerate(blocks, 1):
            w = b.frame[2] - b.frame[0]
            if x + w > PAPER_W - 15:
                x, y, h = 15.24, y + h + 5.08, 0
            POS[i] = (x, y)
            x += w + 5.08
            h = max(h, b.frame[3] - b.frame[1])
    for i, b in enumerate(blocks, 1):
        fx, fy = POS[i]
        b.shift(csnap(fx - b.frame[0]), csnap(fy - b.frame[1]))
    return blocks


# ---------------------------------------------------------------- root sheet edits

def sym_pin_ends(t):
    """(x, y) of every symbol pin on the sheet (mirror-free symbols only)."""
    pts = set()
    for s in find(t, 'symbol'):
        lid = unq(get(s, 'lib_id')[1])
        if lid not in LIB:
            continue
        x, y = at_of(s); rot = float(get(s, 'at')[3])
        assert not get(s, 'mirror'), ref_of(s)
        for px, py, _ in lib_pins3(lid).values():
            pts.add(pin_xy(x, y, rot, px, py))
    return pts

def edit_root(t, sheet_uuid):
    drop = {'U3', 'C7', 'R11'} | {'TP%d' % i for i in range(1, 8)}
    gone_pins = set()
    keep = []
    for e in t:
        if isinstance(e, list) and e[0] == 'symbol' and ref_of(e) in drop:
            x, y = at_of(e); rot = float(get(e, 'at')[3])
            for px, py, _ in lib_pins3(unq(get(e, 'lib_id')[1])).values():
                gone_pins.add(pin_xy(x, y, rot, px, py))
            continue
        keep.append(e)
    t[:] = keep

    def pts(w): return [(round(float(p[1]), 4), round(float(p[2]), 4)) for p in find(get(w, 'pts'), 'xy')]
    # Labels / NC flags that sat on removed pins go too.
    t[:] = [e for e in t if not (isinstance(e, list) and e[0] in ('global_label', 'label', 'no_connect')
                                 and tuple(round(v, 4) for v in at_of(e)) in gone_pins)]
    # RXEN is gone everywhere (the LNA is now switched by the LR2021).
    t[:] = [e for e in t if not (isinstance(e, list) and e[0] == 'global_label' and unq(e[1]) == 'RF1_RX_EN')]
    # Iteratively drop wires left dangling.
    while True:
        anchors = sym_pin_ends(t)
        for k in ('global_label', 'label'):
            anchors |= {tuple(round(v, 4) for v in at_of(e)) for e in find(t, k)}
        ends = {}
        for w in find(t, 'wire'):
            for p in pts(w):
                ends[p] = ends.get(p, 0) + 1
        segs = [(w, pts(w)) for w in find(t, 'wire')]
        def on_other(p, me):
            for w, (a, b) in segs:
                if w is me:
                    continue
                if min(a[0], b[0]) - 1e-3 <= p[0] <= max(a[0], b[0]) + 1e-3 and \
                   min(a[1], b[1]) - 1e-3 <= p[1] <= max(a[1], b[1]) + 1e-3 and \
                   abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) < 1e-3:
                    return True
            return False
        dead = [w for w, ps in segs if any(p not in anchors and not on_other(p, w) for p in ps)]
        if not dead:
            break
        t[:] = [e for e in t if not any(e is d for d in dead)]
    # Junctions, power symbols and labels left without a connection.
    def r4(e): return tuple(round(v, 4) for v in at_of(e))
    def is_pwr(s): return unq(get(s, 'lib_id')[1]).startswith('power:')
    def touches(p):
        n = 0
        for w in find(t, 'wire'):
            a, b = pts(w)
            if p in (a, b):
                n += 1
            elif min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= p[1] <= max(a[1], b[1]) and \
                    abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) < 1e-3:
                n += 2
        return n
    real_pins = sym_pin_ends([x for x in find(t, 'symbol') if not is_pwr(x)])
    all_pins = sym_pin_ends(t)
    t[:] = [e for e in t if not (isinstance(e, list) and e[0] == 'junction' and
                                 touches(r4(e)) + (1 if r4(e) in all_pins else 0) < 3)]
    t[:] = [e for e in t if not (isinstance(e, list) and (
        (e[0] == 'symbol' and is_pwr(e)) or e[0] in ('global_label', 'label'))
        and touches(r4(e)) == 0 and r4(e) not in real_pins)]

    # RF_ANT: the local label at J2/L2 becomes global so the RF sheet reaches it.
    for e in find(t, 'label'):
        if unq(e[1]) == 'RF_ANT':
            e[0] = 'global_label'
            ang = get(e, 'at')[3]
            e[:] = ['global_label', '"RF_ANT"', ['shape', 'bidirectional'], get(e, 'at'),
                    ['fields_autoplaced', 'yes'],
                    ['effects', ['font', ['size', '1.27', '1.27']], ['justify', 'left' if ang in ('0', '90') else 'right']],
                    get(e, 'uuid'), ['property', '"Intersheetrefs"', '"${INTERSHEET_REFS}"', get(e, 'at'), hidden()]]

    # New MCU pins: PD11 / PD12 (ADC4_IN15/16) detectors, PD13 time-out flag. PA3 (old RXEN) -> NC.
    u1 = [s for s in find(t, 'symbol') if ref_of(s) == 'U1'][0]
    ux, uy = at_of(u1); urot = float(get(u1, 'at')[3])
    mcu_pins = lib_pins3('MCU_ST_STM32U5:STM32U575VITx')
    R_ = RootSheet()
    for pnum, net in (('58', 'RF_FWD_DET'), ('59', 'RF_REF_DET'), ('60', 'RF_TOT_OK')):
        px, py, pa = mcu_pins[pnum]
        tx, ty = pin_xy(ux, uy, urot, px, py)
        t[:] = [e for e in t if not (isinstance(e, list) and e[0] == 'no_connect' and
                                     tuple(round(v, 4) for v in at_of(e)) == (tx, ty))]
        d = outward(urot, pa)
        R_.wire(tx, ty, tx + d[0] * 2.54, ty + d[1] * 2.54)
        R_.label(net, tx + d[0] * 2.54, ty + d[1] * 2.54, d, True)
    px, py, pa = mcu_pins['26']
    tx, ty = pin_xy(ux, uy, urot, px, py)
    d = outward(urot, pa)
    R_.wire(tx, ty, tx + d[0] * 2.54, ty + d[1] * 2.54)
    R_.label('PA_TEMP', tx + d[0] * 2.54, ty + d[1] * 2.54, d, True)

    # Sheet symbol for the RF sheet inside the old E22 block.
    # Sheet symbol in the empty lower half of the radio block (the V3 E22 parts R5/R9/C1/C3 stay above).
    sheet = ['sheet', ['at', '200.66', '167.64'], ['size', '50.8', '20.32'], ['exclude_from_sim', 'no'],
             ['in_bom', 'yes'], ['on_board', 'yes'], ['dnp', 'no'], ['fields_autoplaced', 'yes'],
             ['stroke', ['width', '0.1524'], ['type', 'solid']], ['fill', ['color', '0', '0', '0', '0.0000']],
             ['uuid', q(sheet_uuid)],
             ['property', '"Sheetname"', '"RF"', ['at', '200.66', '166.9284', '0'],
              ['effects', ['font', ['size', '1.27', '1.27']], ['justify', 'left', 'bottom']]],
             ['property', '"Sheetfile"', '"rf.kicad_sch"', ['at', '200.66', '188.6746', '0'],
              ['effects', ['font', ['size', '1.27', '1.27']], ['justify', 'left', 'top']]],
             ['instances', ['project', q(PROJECT), ['path', q('/' + root_uuid), ['page', '"2"']]]]]
    R_.items.append(sheet)
    R_.text('RF sheet (sheet 2): LR2021 + discrete 30 dBm front end.\n'
            'Global labels in: SPI1_*, RF1_RST, RF1_IO0 (BUSY), RF1_IO1 (IRQ), RF1_IO2,\n'
            'RF1_TX_EN, RF_VCC, +3V3. Out: RF_ANT (to J2), RF_FWD_DET (PD11),\n'
            'RF_REF_DET (PD12), RF_TOT_OK (PD13), PA_TEMP (PA3, was RF1_RX_EN:\n'
            'the LR2021 now switches the LNA).',
            200.66, 193.04)
    for e in find(t, 'text'):
        s = unq(e[1])
        if s.startswith('6  RADIO'):
            e[1] = q('6  RADIO (RF SHEET: LR2021 + 30 dBm FRONT END) AND ANTENNA (J2)')
        elif s.startswith('SPI1 + BUSY'):
            e[1] = q('R12 holds TX_EN low (PA off) until firmware drives it.\\n'
                     'R14/R15 BUSY/IRQ pull-ups stay DNP.\\nL2 120 nH = ESD/DC shunt at J2.')
            get(e, 'at')[1:3] = ['200.66', '207.01']
    si = t.index(get(t, 'sheet_instances'))
    t[si:si] = R_.items
    get(t, 'sheet_instances').append(['path', q('/' + sheet_uuid), ['page', '"2"']])
    tb = get(t, 'title_block')
    for e in tb:
        if isinstance(e, list) and e[0] == 'title':
            e[1] = '"PROVES Radio Stick V4"'
        if isinstance(e, list) and e[0] == 'rev':
            e[1] = '"4.0"'
        if isinstance(e, list) and e[0] == 'date':
            e[1] = '"2026-10-31"'
        if isinstance(e, list) and e[0] == 'comment' and e[1] == '1':
            e[2] = '"STM32U575VIT6 (LQFP-100) + Semtech LR2021 + 1 W discrete front end"'
    # Drop lib symbols nothing uses.
    used = {unq(get(s, 'lib_id')[1]) for s in find(t, 'symbol')}
    used |= {unq(get(s, 'lib_name')[1]) for s in find(t, 'symbol') if get(s, 'lib_name')}
    libsyms[:] = [e for e in libsyms if not (isinstance(e, list) and e[0] == 'symbol' and unq(e[1]) not in used)]


# Root-sheet text that overlapped in V3: field positions (x, y, justify) by reference.
ROOT_FIELDS = {
    'FB1': {'Reference': (254, 26.035, None), 'Value': (254, 28.575, None)},
    'C80': {'Reference': (263.0, 38.1, 'right'), 'Value': (263.0, 40.64, 'right')},
    'C79': {'Reference': (270.8, 42.545, 'right'), 'Value': (270.8, 44.45, 'right')},
    'R27': {'Reference': (70.485, 45.72, None), 'Value': (76.2, 45.72, None)},
    'SW2': {'Reference': (322.58, 205.74, 'right'), 'Value': (322.58, 208.28, 'right')},
}
# Labels that stood on top of C106/C107, by (name, x, y): new angle.
ROOT_LABEL_ANGLE = {('VCAP', '69.85', '129.54'): '180', ('~{RESET}', '80.01', '129.54'): '0'}
# Inter-sheet refs that landed on R9's wire, by (name, x, y): (x, y, justify).
ROOT_LABEL_REFS = {('RF1_RST', '223.52', '138.43'): (223.52, 140.97, 'right')}


def tidy_root(t):
    for s in find(t, 'symbol'):
        ref = ref_of(s)
        for p in find(s, 'property'):
            name = unq(p[1])
            if unq(get(s, 'lib_id')[1]) == 'power:PWR_FLAG' and name == 'Value':
                eff = get(p, 'effects')
                if not get(eff, 'hide'):
                    eff.append(['hide', 'yes'])
            if name in ROOT_FIELDS.get(ref, {}):
                x, y, just = ROOT_FIELDS[ref][name]
                a = get(p, 'at')
                a[1], a[2] = num(x), num(y)
                eff = get(p, 'effects')
                eff[:] = [e for e in eff if not (isinstance(e, list) and e[0] == 'justify')]
                if just:
                    eff.append(['justify', just])
    for k in ('label', 'global_label'):
        for e in find(t, k):
            a = get(e, 'at')
            key = (unq(e[1]), a[1], a[2])
            if key in ROOT_LABEL_REFS:
                x, y, just = ROOT_LABEL_REFS[key]
                p = next(p for p in find(e, 'property') if unq(p[1]) == 'Intersheetrefs')
                pa = get(p, 'at')
                pa[1], pa[2] = num(x), num(y)
                for j in find(get(p, 'effects'), 'justify'):
                    j[1] = just
                e[:] = [f for f in e if not (isinstance(f, list) and f[0] == 'fields_autoplaced')]
            if key in ROOT_LABEL_ANGLE:
                a[3] = ROOT_LABEL_ANGLE[key]
                eff = get(e, 'effects')
                for j in find(eff, 'justify'):
                    j[1] = 'left' if a[3] in ('0', '90') else 'right'


def main():
    blocks = build_rf()
    for i, b in enumerate(blocks, 1):
        print('block %d frame %s size %.1f x %.1f' % (i, tuple(round(v, 1) for v in b.frame),
                                                     b.frame[2] - b.frame[0], b.frame[3] - b.frame[1]))
    items, ncross = emit(blocks, PROJECT, '/%s/%s' % (root_uuid, RF_SHEET_UUID), 'rf')
    print('wire crossings without a junction:', ncross)
    rf = ['kicad_sch', ['version', '20260306'], ['generator', '"eeschema"'], ['generator_version', '"10.0"'],
          ['uuid', q(RF_FILE_UUID)], ['paper', q(PAPER)],
          ['title_block', ['title', '"PROVES Radio Stick V4: RF"'], ['date', '"2026-10-31"'], ['rev', '"4.0"'],
           ['company', '"PROVES Kit / Open Source Space Foundation"'],
           ['comment', '1', '"LR2021 + discrete 1 W chain; OreSat C3 used as reference only (no files copied)"']],
          rf_libsyms] + items + [['embedded_fonts', 'no']]
    open(RF, 'w').write(dump(rf) + '\n')
    edit_root(root, RF_SHEET_UUID)
    tidy_root(root)
    open(ROOT, 'w').write(dump(root) + '\n')
    print('wrote', RF, 'and', ROOT)


if __name__ == '__main__':
    main()
