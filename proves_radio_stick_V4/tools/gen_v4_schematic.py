#!/usr/bin/env python3
"""Generate the V4 schematic from the V3 schematic.

Root sheet: V3 with the E22-400M30S (U3), its antenna cap C7, the RXEN pull-down R11
and the never-fitted test points TP1-TP7 removed, the antenna net promoted to a
global label, three new MCU signals (PD11/PD12/PD13) and a sheet symbol for rf.kicad_sch.

RF sheet: LR2021 transceiver, 32 MHz TCXO, discrete TX chain (match, pad, 1 W PA,
coupler with two log detectors, T/R switch, LPF) and RX chain (SAW, LNA), plus
the TX gate and hardware time-out. Design notes live on the sheet next to each block.

Usage: python3 gen_v4_schematic.py   (run from tools/; needs ../proves_radio_stick_V4.kicad_sch
as copied from V3 at 819b4ae; refuses to run twice).
"""
import math, os, sys, uuid
from sexp import parse, dump, find, get, unq, q
import v4_symbols

HERE = os.path.dirname(os.path.abspath(__file__))
V4 = os.path.dirname(HERE)
ROOT = os.path.join(V4, 'proves_radio_stick_V4.kicad_sch')
RF = os.path.join(V4, 'rf.kicad_sch')
PROJECT = 'proves_radio_stick_V4'
KICAD_SYM = os.environ.get('KICAD_SYMBOL_DIR', '/usr/share/kicad/symbols')

def uid(): return q(str(uuid.uuid4()))
def num(v): return ('%.4f' % v).rstrip('0').rstrip('.')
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
                      ('Device', 'D'), ('Device', 'Thermistor_NTC'), ('74xGxx', '74LVC1G11'), ('74xGxx', '74LVC1G08'), ('Comparator', 'LMV331'), ('Transistor_FET', '2N7002'),
                      ('Connector', 'TestPoint'), ('Connector', 'Conn_Coaxial'), ('power', 'GND'), ('power', '+3V3'), ('power', 'PWR_FLAG')]:
    rf_libsyms.append(lib_symbol_from(libfile, name))
rf_libsyms.append([e for e in libsyms if isinstance(e, list) and e[0] == 'symbol'
                   and unq(e[1]) == 'easyeda2kicad:TPS22918DBV'][0])
LIB = {unq(s[1]): s for s in find(rf_libsyms, 'symbol')}
LIB.update({unq(s[1]): s for s in find(libsyms, 'symbol')})

def lib_pins(lib_id):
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

# ---------------------------------------------------------------- sheet builder

class Sheet:
    def __init__(self, path):
        self.items = []
        self.path = path
        self.pwr = [500]

    def instances(self, ref):
        return ['instances', ['project', q(PROJECT), ['path', q(self.path), ['reference', q(ref)], ['unit', '1']]]]

    def symbol(self, lib_id, ref, value, x, y, rot=0, fp='', lcsc='', ds='~', mpn='', dnp=False,
               ref_at=None, val_at=None, show_val=True):
        power = ref.startswith('#')
        rx, ry = ref_at or (x + 2.54, y - 1.27)
        vx, vy = val_at or (x + 2.54, y + 1.27)
        s = ['symbol', ['lib_id', q(lib_id)], ['at', num(x), num(y), str(rot)], ['unit', '1'],
             ['exclude_from_sim', 'no'], ['in_bom', 'no' if (power or dnp) else 'yes'],
             ['on_board', 'no' if power else 'yes'], ['dnp', 'yes' if dnp else 'no'], ['uuid', uid()],
             ['property', '"Reference"', q(ref), ['at', num(rx), num(ry), '0'],
              hidden() if power else ['effects', ['font', ['size', '1.27', '1.27']], ['justify', 'left']]],
             ['property', '"Value"', q(value), ['at', num(vx), num(vy), '0'],
              ['effects', ['font', ['size', '1.27', '1.27']], ['justify', 'left']] if show_val else hidden()],
             ['property', '"Footprint"', q(fp), ['at', num(x), num(y), '0'], hidden()],
             ['property', '"Datasheet"', q(ds), ['at', num(x), num(y), '0'], hidden()]]
        if mpn:
            s.append(['property', '"MPN"', q(mpn), ['at', num(x), num(y), '0'], hidden()])
        if lcsc:
            s.append(['property', '"LCSC Part"', q(lcsc), ['at', num(x), num(y), '0'], hidden()])
        for n in lib_pins(lib_id):
            s.append(['pin', q(n), ['uuid', uid()]])
        s.append(self.instances(ref))
        self.items.append(s)
        return s

    def power(self, net, x, y, d):
        base = {'GND': (0, 1), '+3V3': (0, -1)}[net]
        rot = (DIR_ANGLE[d] - DIR_ANGLE[base]) % 360
        self.pwr[0] += 1
        self.symbol('power:' + net, '#PWR%04d' % self.pwr[0], net, x, y, rot, show_val=(net != 'GND'),
                    val_at=(x + d[0] * 6.35, y + d[1] * 4.445 + (0.635 if d[1] == 0 else 0)))

    def wire(self, x1, y1, x2, y2):
        self.items.append(['wire', ['pts', ['xy', num(x1), num(y1)], ['xy', num(x2), num(y2)]],
                           ['stroke', ['width', '0'], ['type', 'default']], ['uuid', uid()]])

    def label(self, name, x, y, d, glob):
        ang = DIR_ANGLE[d]
        if glob:
            just = 'left' if ang in (0, 90) else 'right'
            self.items.append(['global_label', q(name), ['shape', 'bidirectional'],
                               ['at', num(x), num(y), str(ang)], ['fields_autoplaced', 'yes'],
                               ['effects', ['font', ['size', '1.27', '1.27']], ['justify', just]], ['uuid', uid()],
                               ['property', '"Intersheetrefs"', '"${INTERSHEET_REFS}"',
                                ['at', num(x), num(y), '0'], hidden()]])
        else:
            just = ['justify', 'left' if ang in (0, 90) else 'right', 'bottom']
            self.items.append(['label', q(name), ['at', num(x), num(y), str(ang)],
                               ['effects', ['font', ['size', '1.27', '1.27']], just], ['uuid', uid()]])

    def text(self, s, x, y, size=1.27):
        self.items.append(['text', q(s.replace('\n', '\\n')), ['exclude_from_sim', 'no'], ['at', num(x), num(y), '0'],
                           ['effects', ['font', ['size', str(size), str(size)]], ['justify', 'left', 'top']],
                           ['uuid', uid()]])

    def frame(self, n, title, x1, y1, x2, y2):
        self.items.append(['rectangle', ['start', num(x1), num(y1)], ['end', num(x2), num(y2)],
                           ['stroke', ['width', '0'], ['type', 'dash']], ['fill', ['type', 'none']], ['uuid', uid()]])
        self.text('%d  %s' % (n, title), x1 + 1.27, y1 + 1.27, 2.0)

    def no_connect(self, x, y):
        self.items.append(['no_connect', ['at', num(x), num(y)], ['uuid', uid()]])

    def part(self, lib_id, ref, value, x, y, rot=0, nets=None, stub=2.54, **kw):
        """nets: pin -> 'G:NAME' global, 'L:NAME' local, 'P:NET' power on the pin,
        'U:NET' power at the stub end, 'NC'."""
        self.symbol(lib_id, ref, value, x, y, rot, **kw)
        pins = lib_pins(lib_id)
        for n, spec in (nets or {}).items():
            px, py, pa = pins[n]
            tx, ty = pin_xy(x, y, rot, px, py)
            d = outward(rot, pa)
            if spec == 'NC':
                self.no_connect(tx, ty); continue
            kind, name = spec.split(':', 1)
            if kind == 'P':
                self.power(name, tx, ty, d); continue
            ex, ey = tx + d[0] * stub, ty + d[1] * stub
            self.wire(tx, ty, ex, ey)
            if kind == 'U':
                self.power(name, ex, ey, (0, 1) if name == 'GND' else (0, -1)); continue
            self.label(name, ex, ey, d, kind == 'G')

# ---------------------------------------------------------------- RF sheet parts

R0402, C0402, L0402 = 'Resistor_SMD:R_0402_1005Metric', 'Capacitor_SMD:C_0402_1005Metric', 'Inductor_SMD:L_0402_1005Metric'
R0603, C0603, L0603 = 'Resistor_SMD:R_0603_1608Metric', 'Capacitor_SMD:C_0603_1608Metric', 'Inductor_SMD:L_0603_1608Metric'
TP_RF = 'TestPoint:TestPoint_Pad_1.0x1.0mm'
# LCSC numbers already ordered on V3 or confirmed in research/rf-parts.md; blanks are filled
# by the supply-chain pass.
LCSC = {('R', '10k'): 'C25744', ('R', '1k'): 'C11702', ('R', '4.7k'): 'C25900', ('R', '100k'): 'C25741',
        ('C', '100nF'): 'C1525', ('C', '1uF'): 'C52923', ('C', '4.7uF'): 'C23733', ('C', '10uF'): 'C19702',
        ('C', '6.8pF'): 'C2169817', ('C', '12pF'): 'C161305', ('L', '22nH'): 'C84341'}

S = None  # current sheet
N_SPREAD = 0

def R(ref, val, x, y, a, b, rot=0, fp=R0402, dnp=False):
    S.part('Device:R', ref, val, x, y, rot, nets={'1': a, '2': b}, fp=fp, dnp=dnp, lcsc=LCSC.get(('R', val), ''))

def C(ref, val, x, y, a, b='P:GND', rot=0, fp=C0402, dnp=False, mpn=''):
    S.part('Device:C', ref, val, x, y, rot, nets={'1': a, '2': b}, fp=fp, dnp=dnp, mpn=mpn,
           lcsc=LCSC.get(('C', val), ''))

def L(ref, val, x, y, a, b, rot=0, fp=L0402, mpn='', dnp=False):
    S.part('Device:L', ref, val, x, y, rot, nets={'1': a, '2': b}, fp=fp, mpn=mpn, dnp=dnp,
           lcsc=LCSC.get(('L', val), ''))

def FB(ref, x, y, a, b):
    S.part('Device:FerriteBead', ref, '50R@100MHz', x, y, 90, nets={'1': a, '2': b},
           fp='Inductor_SMD:L_0402_1005Metric')

def TP(ref, x, y, net):
    S.part('Connector:TestPoint', ref, 'RF probe', x, y, 0, nets={'1': net}, fp=TP_RF, show_val=False)

def chain_series(kind, ref, val, x, y, a, b, **kw):
    """Horizontal series part: pin 1 left (net a), pin 2 right (net b)."""
    {'R': R, 'C': C, 'L': L}[kind](ref, val, x, y, a, b, rot=90, **kw)

def shunt(kind, ref, val, x, y, a, **kw):
    {'R': R, 'C': C, 'L': L}[kind](ref, val, x, y, a, 'P:GND', **kw)

def build_rf(sheet_path):
    global S
    S = Sheet(sheet_path)
    LR = 'proves_rf:LR2021'

    # 1 LR2021 core -------------------------------------------------------------
    S.frame(1, 'LR2021 TRANSCEIVER (U501)', 12.7, 12.7, 152.4, 120.65)
    S.part(LR, 'U501', 'LR2021IMLTRT', 76.2, 68.58,
           fp='Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.7x3.7mm_ThermalVias',
           mpn='LR2021IMLTRT', ds='https://www.semtech.com/products/wireless-rf/lora-plus/lr2021',
           ref_at=(66.04, 43.18), val_at=(66.04, 45.72), stub=5.08,
           nets={'24': 'L:LR_NSS', '23': 'L:LR_SCK', '22': 'L:LR_MOSI', '21': 'L:LR_MISO',
                 '20': 'L:LR_NRESET', '25': 'L:LR_BUSY', '19': 'L:LR_DIO5', '18': 'L:LR_DIO6',
                 '11': 'L:LNA_SD', '10': 'L:RF_LR_TX', '9': 'NC', '8': 'NC', '7': 'NC',
                 '28': 'L:LR_RFO', '27': 'L:LR_RFO', '29': 'L:LR_RFI', '32': 'L:LR_RFO_HF', '31': 'L:LR_RFI_HF',
                 '4': 'L:LR_XTA', '5': 'NC', '6': 'L:LR_VTCXO', '3': 'NC',
                 '17': 'L:LR_VBAT', '1': 'L:LR_VR_PA', '2': 'L:LR_VPAX', '13': 'L:LR_VPAX1',
                 '26': 'L:LR_VDCC', '12': 'L:LR_VDCC1', '16': 'L:LR_LXA', '14': 'L:LR_LXB',
                 '15': 'P:GND', '30': 'P:GND', '33': 'P:GND'})
    # SPI and control series resistors at the chip (AN1200.66: limit edge rates for desense).
    for i, (ref, a, b) in enumerate([('R502', 'G:SPI1_CS0', 'L:LR_NSS'), ('R503', 'G:SPI1_SCK', 'L:LR_SCK'),
                                     ('R504', 'G:SPI1_MOSI', 'L:LR_MOSI'), ('R505', 'G:SPI1_MISO', 'L:LR_MISO'),
                                     ('R506', 'G:RF1_RST', 'L:LR_NRESET'), ('R507', 'G:RF1_IO0', 'L:LR_BUSY'),
                                     ('R508', 'G:RF1_IO1', 'L:LR_DIO5'), ('R509', 'G:RF1_IO2', 'L:LR_DIO6')]):
        chain_series('R', ref, '470', 30.48, 50.8 + 6.35 * i, a, b)
    # Supplies: VBAT from +3V3 through a bead; SIMO outputs VDCC and VPAX feed back through beads.
    FB('FB501', 101.6, 22.86, 'U:+3V3', 'L:LR_VBAT')
    C('C501', '100nF', 111.76, 22.86, 'L:LR_VBAT')
    C('C502', '4.7uF', 119.38, 22.86, 'L:LR_VBAT')
    C('C503', '1uF', 101.6, 35.56, 'L:LR_VDCC')
    FB('FB502', 111.76, 35.56, 'L:LR_VDCC', 'L:LR_VDCC1')
    C('C504', '1uF', 121.92, 35.56, 'L:LR_VDCC1')
    C('C505', '2.2uF', 101.6, 48.26, 'L:LR_VPAX')
    FB('FB503', 111.76, 48.26, 'L:LR_VPAX', 'L:LR_VPAX1')
    C('C506', '2.2uF', 121.92, 48.26, 'L:LR_VPAX1')
    for i, net in enumerate(('LR_VBAT', 'LR_VDCC1', 'LR_VPAX1', 'TCXO_VCC')):
        S.part('power:PWR_FLAG', '#FLG%03d' % (501 + i), 'PWR_FLAG', 132.08, 22.86 + 12.7 * i, 0,
               nets={'1': 'L:' + net}, show_val=False)
    L('L501', '2.2uH', 134.62, 73.66, 'L:LR_LXA', 'L:LR_LXB', rot=90, fp=L0603, mpn='LQM18PN2R2MFR')
    C('C507', '47pF', 101.6, 73.66, 'L:LR_VR_PA')
    C('C508', '47pF', 109.22, 73.66, 'L:LR_VR_PA')
    C('C509', '1nF', 116.84, 73.66, 'L:LR_VR_PA')
    S.text('LR2021 supply and SIMO per Semtech e788v01a EVK: VBAT bead + 100 nF + 4.7 uF,\n'
           'VDCC2->VDCC1 bead, 1 uF each side; VPAX2->VPAX1 bead, 2.2 uF each side;\n'
           'L501 2.2 uH (0603 LQM18P) LXA-LXB, >= 1.5 mm from the chip, LX nets on an inner layer;\n'
           'VR_PA 47 pF + 47 pF + 1 nF. VBAT runs from +3V3 (always on); the 5 V RF_VCC only feeds PA and LNA.\n'
           'R502-R509 470R at the chip on SPI/BUSY/NRESET/DIO5/DIO6 (AN1200.66 desense guidance).\n'
           'DIO5 = IRQ (RF1_IO1, PB8). DIO6 = RF1_IO2 (PC5). DIO7 = LNA shutdown, DIO8 = RF_LR_TX:\n'
           'both set as RF_SWITCH outputs (SetDioRfSwitchConfig): DIO7 low only in rx_lf,\n'
           'DIO8 high only in tx_lf. DIO7-11 are high-Z at POR, so R532 holds the LNA off and\n'
           'R537 holds RF_LR_TX low until firmware configures them. HF port (2.4 GHz): block 9.',
           12.7 + 2.54, 92.71)

    # 2 TCXO ----------------------------------------------------------------------
    S.frame(2, 'REFERENCE (Y501 32 MHz TCXO)', 152.4 + 2.54, 12.7, 236.22, 63.5)
    FB('FB504', 165.1, 27.94, 'L:LR_VTCXO', 'L:TCXO_VCC')
    C('C510', '100nF', 175.26, 33.02, 'L:TCXO_VCC')
    S.part('proves_rf:TCXO_2016', 'Y501', 'OW7EL89CENUXK7YLC-32M', 198.12, 33.02,
           nets={'4': 'L:TCXO_VCC', '3': 'L:TCXO_OUT', '1': 'NC', '2': 'P:GND'},
           fp='Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm', lcsc='C48332760', mpn='OW7EL89CENUXK7YLC-32M')
    chain_series('R', 'R501', '0', 220.98, 33.02, 'L:TCXO_OUT', 'L:LR_XTA')
    S.text('32 MHz clipped-sine TCXO, +/-0.5 ppm (218 Hz at 437 MHz), powered from LR2021 VTCXO\n'
           '(firmware sets 3.3 V) through FB504 (AN1200.66). R501 0R: swap for a DC-block cap if the\n'
           'LR20xx datasheet TCXO section asks for one (unverified). XTB unconnected in TCXO mode.\n'
           'Footprint pinout 1 NC, 2 GND, 3 OUT, 4 VCC: check against the YXC drawing (unverified).',
           152.4 + 3.81, 45.72)

    # 3 TX match + pad + PA bypass --------------------------------------------------
    S.frame(3, 'TX MATCH AND DRIVE PAD', 238.76, 12.7, 408.94, 76.2)
    L('L502', '27nH', 248.92, 25.4, 'L:LR_VR_PA', 'L:LR_RFO', mpn='LQW15AN27NJ00D')
    chain_series('L', 'L503', '10nH', 259.08, 35.56, 'L:LR_RFO', 'L:TXM1', mpn='LQW15AN10NJ00D')
    chain_series('C', 'C512', '47pF', 271.78, 35.56, 'L:TXM1', 'L:TXM2')
    shunt('C', 'C513', '15pF', 281.94, 43.18, 'L:TXM2')
    chain_series('L', 'L504', '8.2nH', 292.1, 30.48, 'L:TXM2', 'L:TXM3', mpn='LQW15AN8N2J00D')
    chain_series('C', 'C514', '3.9pF', 292.1, 40.64, 'L:TXM2', 'L:TXM3')
    shunt('C', 'C515', '8.2pF', 304.8, 43.18, 'L:TXM3')
    chain_series('L', 'L505', '4.7nH', 314.96, 35.56, 'L:TXM3', 'L:LR_TX_OUT', mpn='LQW15AN4N7J00D')
    shunt('C', 'C516', 'DNP', 325.12, 43.18, 'L:LR_TX_OUT', dnp=True)
    TP('TP501', 325.12, 25.4, 'L:LR_TX_OUT')
    shunt('R', 'R510', '294', 335.28, 43.18, 'L:LR_TX_OUT')
    chain_series('R', 'R511', '17.8', 345.44, 35.56, 'L:LR_TX_OUT', 'L:PA_IN_PAD')
    shunt('R', 'R512', '294', 355.6, 43.18, 'L:PA_IN_PAD')
    S.text('LF PA match = Semtech EVK 868/915 topology (L2 C2 C3, L3||C4 2nd-harmonic notch, C9, L5)\n'
           'with every reactance scaled x2.04 to 437 MHz; L502 VR_PA choke >= 200 mA, Q >= 30.\n'
           'Starting values: replace with Semtech 490 MHz reference values (datasheet Table 7-20 /\n'
           'CN490 design) or the openEMS + S-parameter sim before order. C516 = tuning spot.\n'
           'R510-R512 = 3 dB pi pad (294/17.8/294): PA needs ~+13-15 dBm in for 30 dBm out at 15-17 dB gain,\n'
           'so the LR2021 runs ~+16-18 dBm (max +22). 6 dB: 150/37.4/150; 10 dB: 96.3/71.5/96.3.\n'
           'PA BYPASS (no bypass trace, it would loop around the PA): lift C517 and C526 and solder a\n'
           'coax pigtail TP501 -> TP503; the LR2021 then drives the coupler/switch/LPF at ~+22 dBm.', 238.76 + 2.54, 53.34)

    # 4 PA ------------------------------------------------------------------------
    S.frame(4, 'POWER AMPLIFIER (U502 TQP7M9106) AND PA SUPPLY SWITCH (U503)', 152.4 + 2.54, 66.04, 408.94, 165.1)
    chain_series('C', 'C517', '100pF', 165.1, 99.06, 'L:PA_IN_PAD', 'L:PA_IN_M')
    shunt('C', 'C518', 'DNP', 175.26, 106.68, 'L:PA_IN_M', dnp=True)
    chain_series('L', 'L506', '0', 185.42, 99.06, 'L:PA_IN_M', 'L:PA_RFIN', fp=L0603)
    shunt('C', 'C519', 'DNP', 195.58, 106.68, 'L:PA_RFIN', dnp=True)
    TP('TP502', 195.58, 88.9, 'L:PA_RFIN')
    S.part('proves_rf:TQP7M9106', 'U502', 'TQP7M9106', 233.68, 101.6,
           fp='Package_DFN_QFN:QFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm_ThermalVias', mpn='TQP7M9106',
           ds='https://www.qorvo.com/products/p/TQP7M9106', stub=5.08,
           nets={'4': 'L:PA_RFIN', '5': 'L:PA_RFIN', '14': 'L:PA_RFOUT', '15': 'L:PA_RFOUT', '16': 'L:PA_RFOUT',
                 '1': 'L:PA_VCC', '18': 'L:PA_IREF', **{n: 'P:GND' for n in
                 ('2', '3', '6', '7', '8', '9', '10', '11', '12', '13', '17', '19', '20', '21', '22', '23', '24', '25')}})
    R('R514', '240', 213.36, 78.74, 'L:PA_VCC', 'L:PA_IREF_M', rot=90, fp=R0603)
    R('R515', '280', 226.06, 78.74, 'L:PA_IREF_M', 'L:PA_IREF', rot=90, fp=R0603)
    C('C520', '100pF', 248.92, 81.28, 'L:PA_VCC')
    C('C521', '1nF', 256.54, 81.28, 'L:PA_VCC')
    C('C522', '100nF', 264.16, 81.28, 'L:PA_VCC')
    C('C523', '10uF', 271.78, 81.28, 'L:PA_VCC', fp='Capacitor_SMD:C_0805_2012Metric')
    L('L507', '47nH', 284.48, 81.28, 'L:PA_VCC', 'L:PA_RFOUT', fp='Inductor_SMD:L_1008_2520Metric',
      mpn='1008CS-470XJLC')
    C('C524', '100pF', 294.64, 81.28, 'L:PA_VCC')
    C('C529', '22uF', 304.8, 81.28, 'L:PA_VCC', fp='Capacitor_SMD:C_0805_2012Metric')
    shunt('C', 'C525', '15pF', 271.78, 116.84, 'L:PA_RFOUT')
    chain_series('C', 'C526', '100pF', 284.48, 106.68, 'L:PA_RFOUT', 'L:PA_OUT_M')
    shunt('C', 'C527', 'DNP', 297.18, 116.84, 'L:PA_OUT_M', dnp=True)
    TP('TP503', 297.18, 96.52, 'L:PA_OUT_M')
    S.part('easyeda2kicad:TPS22918DBV', 'U503', 'TPS22918DBVR', 345.44, 93.98,
           fp='Package_TO_SOT_SMD:SOT-23-6', lcsc='C131941',
           nets={'1': 'G:RF_VCC', '2': 'P:GND', '3': 'L:PA_PWR_EN', '4': 'NC', '5': 'L:PA_VCC', '6': 'L:PA_VCC'})
    C('C528', '1uF', 368.3, 93.98, 'G:RF_VCC')
    S.part('Device:Thermistor_NTC', 'RT501', '10k NTC', 381.0, 111.76, 0, nets={'1': 'G:PA_TEMP', '2': 'P:GND'},
           fp=R0402, mpn='NCP15XH103F03RC')
    R('R545', '10k', 381.0, 96.52, 'P:+3V3', 'G:PA_TEMP')
    TP('TP507', 335.28, 81.28, 'L:PA_VCC')
    S.text('TQP7M9106 2 W InGaP HBT (50-1500 MHz, P1dB +33 dBm, 5 V): replaces OreSat C3\'s EOL TQP7M9105.\n'
           'Bias per Qorvo PCB900: VBIAS = VCC; IREF via R514 240R + R515 280R 1% -> ICQ ~455 mA.\n'
           'L507 collector choke 47 nH >= 1 A (1008). C525 shunt at ~10 mm from the pins and\n'
           'L506/C518/C519 input match are STARTING VALUES: set them from Qorvo\'s 450-800 MHz reference\n'
           'design (ra008346) / S-parameters before order (datasheet tunes 920-960 MHz only).\n'
           'Unmatched S21 at 400 MHz is 11.4 dB; expect ~17 dB tuned (guess).\n'
           'U503 TPS22918 powers the PA from PA_PWR_EN = RF1_TX_EN AND RF_TOT_OK (U511), so firmware raises\n'
           'TX_EN >= 1 ms before the LR2021 starts TX (CT open). PA draws ~0.6-0.8 A at 5 V: 1.5 A USB-C host.\n'
           'Exposed pad: full via field into In1/B.Cu GND. Dissipation ~2.3-3 W at 30 dBm (EE-03): firmware\n'
           'duty budget from PA_TEMP (RT501 NTC at the PA pad, PA3 ADC1_IN8).',
           152.4 + 3.81, 127.0)

    # 5 coupler + detectors -------------------------------------------------------------
    S.frame(5, 'COUPLER (U504) AND FWD/REF POWER DETECTORS (U505, U506)', 12.7, 167.64, 203.2, 284.48)
    S.part('proves_rf:BDCN-20-13+', 'U504', 'BDCN-20-13+', 40.64, 205.74,
           fp='Filter:Filter_Mini-Circuits_FV1206-1', lcsc='C5362457', mpn='BDCN-20-13+',
           ds='https://www.minicircuits.com/pdfs/BDCN-20-13+.pdf',
           nets={'1': 'L:PA_OUT_M', '4': 'L:SW_TX', '6': 'L:CPL_FWD', '3': 'L:CPL_REV', '2': 'P:GND', '5': 'P:GND'})
    shunt('R', 'R516', '61.9', 71.12, 190.5, 'L:CPL_FWD')
    chain_series('R', 'R517', '249', 81.28, 182.88, 'L:CPL_FWD', 'L:FWD_PAD')
    shunt('R', 'R518', '61.9', 91.44, 190.5, 'L:FWD_PAD')
    chain_series('C', 'C530', '1nF', 101.6, 182.88, 'L:FWD_PAD', 'L:FWD_RF')
    shunt('R', 'R519', '47', 111.76, 190.5, 'L:FWD_RF')
    S.part('proves_rf:LT5534', 'U505', 'LT5534ESC6', 137.16, 190.5, fp='Package_TO_SOT_SMD:SOT-363_SC-70-6',
           lcsc='C459867', mpn='LT5534ESC6#TRPBF',
           nets={'6': 'L:FWD_RF', '1': 'L:PA_EN', '3': 'L:FWD_VOUT', '4': 'P:+3V3', '2': 'P:GND', '5': 'P:GND'})
    chain_series('R', 'R520', '1k', 165.1, 187.96, 'L:FWD_VOUT', 'G:RF_FWD_DET')
    C('C531', '10nF', 177.8, 195.58, 'G:RF_FWD_DET')
    C('C532', '100nF', 154.94, 172.72 + 5.08, 'P:+3V3')
    C('C533', '100pF', 162.56, 172.72 + 5.08, 'P:+3V3')
    shunt('R', 'R521', '96.3', 71.12, 233.68, 'L:CPL_REV')
    chain_series('R', 'R522', '71.5', 81.28, 226.06, 'L:CPL_REV', 'L:REV_PAD')
    shunt('R', 'R523', '96.3', 91.44, 233.68, 'L:REV_PAD')
    chain_series('C', 'C534', '1nF', 101.6, 226.06, 'L:REV_PAD', 'L:REV_RF')
    shunt('R', 'R524', '47', 111.76, 233.68, 'L:REV_RF')
    S.part('proves_rf:LT5534', 'U506', 'LT5534ESC6', 137.16, 233.68, fp='Package_TO_SOT_SMD:SOT-363_SC-70-6',
           lcsc='C459867', mpn='LT5534ESC6#TRPBF',
           nets={'6': 'L:REV_RF', '1': 'L:PA_EN', '3': 'L:REV_VOUT', '4': 'P:+3V3', '2': 'P:GND', '5': 'P:GND'})
    chain_series('R', 'R525', '1k', 165.1, 231.14, 'L:REV_VOUT', 'G:RF_REF_DET')
    C('C535', '10nF', 177.8, 238.76, 'G:RF_REF_DET')
    C('C536', '100nF', 154.94, 215.9 + 5.08, 'P:+3V3')
    C('C537', '100pF', 162.56, 215.9 + 5.08, 'P:+3V3')
    S.text('BDCN-20-13+: ~23.5 dB coupling at 437 MHz, 0.17 dB loss, directivity only 12-13 dB:\n'
           'REF is good for open/short/VSWR > ~2.5 detection, not precision VSWR.\n'
           'FWD at 30 dBm = +6.5 dBm -> 20 dB pi pad (61.9/249/61.9) -> -13.5 dBm into U505.\n'
           'REF -> 10 dB pad (96.3/71.5/96.3). LT5534 range -60..0 dBm, ~41 mV/dB, VOUT 0.14-2.4 V\n'
           'straight into STM32 ADC4: RF_FWD_DET = PD11 (ADC4_IN15), RF_REF_DET = PD12 (ADC4_IN16).\n'
           'Detectors enabled only while PA_EN is high (7 mA each).', 12.7 + 2.54, 250.19)

    # 6 T/R switch + LPF ----------------------------------------------------------------
    S.frame(6, 'T/R SWITCH (U507 QPC1022) AND 5th-ORDER LPF', 205.74, 167.64, 408.94, 228.6)
    S.part('proves_rf:QPC1022', 'U507', 'QPC1022', 241.3, 195.58, fp='proves_rf:Qorvo_QPC1022_LGA-9_1.1x1.5mm',
           mpn='QPC1022TR7', ds='https://www.qorvo.com/products/p/QPC1022',
           nets={'4': 'L:SW_RX', '8': 'L:SW_TX', '5': 'L:SW_CTRL', '6': 'L:SW_EN', '2': 'L:SW_ANT',
                 '7': 'P:+3V3', '1': 'P:GND', '3': 'P:GND', '9': 'P:GND'})
    C('C538', '2.2nF', 256.54, 180.34, 'P:+3V3')
    R('R526', '10k', 213.36, 213.36, 'P:+3V3', 'L:SW_CTRL', rot=90)
    S.part('Transistor_FET:2N7002', 'Q501', '2N7002', 223.52, 182.88, fp='Package_TO_SOT_SMD:SOT-23',
           lcsc='C8545', nets={'1': 'L:PA_EN', '3': 'L:SW_CTRL', '2': 'P:GND'})
    shunt('R', 'R527', '10k', 223.52, 220.98, 'L:SW_CTRL')
    shunt('C', 'C539', '100pF', 231.14, 220.98, 'L:SW_CTRL')
    R('R528', '10k', 246.38, 213.36, 'P:+3V3', 'L:SW_EN', rot=90)
    shunt('R', 'R529', '10k', 256.54, 220.98, 'L:SW_EN')
    shunt('C', 'C540', '100pF', 264.16, 220.98, 'L:SW_EN')
    TP('TP504', 275.59, 182.88, 'L:SW_ANT')
    shunt('C', 'C541', '6.8pF', 287.02, 203.2, 'L:SW_ANT', mpn='GJM1555C1H6R8WB01D')
    chain_series('L', 'L508', '22nH', 297.18, 195.58, 'L:SW_ANT', 'L:LPF_M', fp=L0603, mpn='LQW18AN22NG00D')
    shunt('C', 'C542', '12pF', 307.34, 203.2, 'L:LPF_M', mpn='GJM1555C1H120GB01D')
    chain_series('L', 'L509', '22nH', 317.5, 195.58, 'L:LPF_M', 'G:RF_ANT', fp=L0603, mpn='LQW18AN22NG00D')
    shunt('C', 'C543', '6.8pF', 330.2, 203.2, 'G:RF_ANT', mpn='GJM1555C1H6R8WB01D')
    S.text('QPC1022: CTRL high = ANT-RF1, low = ANT-RF2; EN low = shutdown. CTRL/EN abs max 3.0 V,\n'
           'VIH 1.3-2.75 V, so 10k/10k dividers give 1.65 V from 3.3 V logic. EN always on.\n'
           'RX on RF1 and TX on RF2 so the TX/RX loop routes on one layer; Q501 inverts PA_EN, so CTRL\n'
           'low = TX. Q501 off (PA_EN low, time-out, cold start) = CTRL 1.65 V = antenna on RX.\n'
           'LPF: 0.1 dB Chebyshev, ripple edge 520 MHz: 6.8p-22n-12p-22n-6.8p; ideal 0.05 dB at 437,\n'
           '26 dB at 874 MHz, 46 dB at 1311 MHz. High-Q C0G (GJM) and 0603 wirewound (LQW18).\n'
           'L2 (root sheet) 120 nH shunt at J2 = ESD/DC path to GND.', 284.48, 210.82)

    # 7 RX chain --------------------------------------------------------------------
    S.frame(7, 'RX: SAW (FL501), LNA (U508), SPARE FILTER (FL502), RX MATCH', 205.74, 231.14, 408.94, 284.48)
    S.part('proves_rf:TA0692A', 'FL501', 'TA0692A', 218.44, 248.92, fp='Filter:Filter_SAW-6_3.8x3.8mm',
           mpn='TA0692A', nets={'2': 'L:SW_RX', '5': 'L:SAW_OUT', '1': 'P:GND', '3': 'P:GND', '4': 'P:GND', '6': 'P:GND'})
    chain_series('C', 'C544', '100pF', 238.76, 246.38, 'L:SAW_OUT', 'L:LNA_IN')
    chain_series('R', 'R530', '0', 254.0, 236.22, 'L:SAW_OUT', 'L:LNA_OUT_DC', dnp=True)
    S.part('proves_rf:TQP3M9036', 'U508', 'TQP3M9036', 264.16, 251.46, fp='Package_DFN_QFN:Qorvo_DFN-8-1EP_2x2mm_P0.5mm',
           lcsc='C920261', mpn='TQP3M9036',
           nets={'2': 'L:LNA_IN', '6': 'L:LNA_SD_R', '7': 'L:LNA_RFOUT', '1': 'NC', '3': 'NC', '4': 'NC',
                 '5': 'NC', '8': 'NC', '9': 'P:GND'})
    R('R531', '1k', 248.92, 264.16, 'L:LNA_SD', 'L:LNA_SD_R', rot=90)
    R('R532', '10k', 236.22, 271.78, 'P:+3V3', 'L:LNA_SD')
    L('L510', '68nH', 287.02, 241.3, 'U:+3V3', 'L:LNA_RFOUT', fp=L0603, mpn='LQW18AN68NG00D')
    C('C545', '100pF', 299.72, 241.3, 'P:+3V3')
    C('C546', '1uF', 307.34, 241.3, 'P:+3V3')
    chain_series('C', 'C547', '100pF', 299.72, 256.54, 'L:LNA_RFOUT', 'L:LNA_OUT_DC')
    TP('TP505', 309.88, 266.7, 'L:LNA_OUT_DC')
    S.part('proves_rf:TA0692A', 'FL502', 'DNP (spare SAW)', 322.58, 271.78, fp='Filter:Filter_SAW-6_3.8x3.8mm',
           dnp=True, nets={'2': 'L:LNA_OUT_DC', '5': 'L:RX_POST', '1': 'P:GND', '3': 'P:GND', '4': 'P:GND', '6': 'P:GND'})
    chain_series('R', 'R533', '0', 322.58, 256.54, 'L:LNA_OUT_DC', 'L:RX_POST')
    shunt('R', 'R534', '96.3', 337.82, 264.16, 'L:RX_POST')
    chain_series('R', 'R535', '71.5', 347.98, 256.54, 'L:RX_POST', 'L:LR_RX_IN')
    shunt('R', 'R536', '96.3', 358.14, 264.16, 'L:LR_RX_IN')
    TP('TP506', 358.14, 246.38, 'L:LR_RX_IN')
    chain_series('C', 'C548', '39pF', 370.84, 256.54, 'L:LR_RX_IN', 'L:RXM1')
    shunt('C', 'C549', '4.7pF', 381.0, 264.16, 'L:RXM1')
    chain_series('L', 'L511', '47nH', 391.16, 256.54, 'L:RXM1', 'L:LR_RFI', mpn='LQW15AN47NJ00D')
    S.text('SAW before LNA (blocking first; costs ~1.4 dB NF). TA0692A: 433 MHz centre, >= 20 MHz BW,\n'
           '1.4 dB IL, +10 dBm max in (after the switch: TX leakage 30 - 46 = -16 dBm). No 436.5 MHz part found.\n'
           'TQP3M9036: 50-2000 MHz, NF ~0.4 dB, ~19 dB gain, OP1dB +18 dBm at 3.3 V via L510 68 nH (Qorvo board).\n'
           'SD high = off: R532 holds it off until LR2021 DIO7 (RF switch output) pulls it low in RX.\n'
           'FL502 = spare filter footprint (2nd SAW, as OreSat C3) with R533 0R bypass fitted.\n'
           'R534-R536 = 10 dB RX pad (EE-04): a 30 dBm stick 1 m away puts ~+5 dBm at J2; the saturated LNA\n'
           '(+18 dBm) then lands at +8 dBm, under the LR2021 +10 dBm abs max. Costs ~1 dB NF; 0R/DNP removes it.\n'
           'R530 (DNP) = LNA BYPASS: fit R530, remove C544/C547.\n'
           'RX match = EVK RFI_LF (C8 series, C7 shunt, L4 series) scaled x2.04: tune before order.',
           205.74 + 2.54, 268.0)

    # 8 TX gate + time-out ---------------------------------------------------------------
    global N_SPREAD
    N_SPREAD = len(S.items)  # block 8 is drawn in its final place; spread() skips it
    S.frame(8, 'TX GATE (U509) AND HARDWARE TX TIME-OUT (U510)', 12.7, 123.19, 152.4, 198.12)
    S.part('74xGxx:74LVC1G11', 'U509', '74LVC1G11', 40.64, 144.78, fp='Package_TO_SOT_SMD:SOT-363_SC-70-6',
           mpn='SN74LVC1G11DCKR',
           nets={'1': 'G:RF1_TX_EN', '3': 'L:RF_LR_TX', '6': 'G:RF_TOT_OK', '4': 'L:PA_EN', '5': 'P:+3V3', '2': 'P:GND'})
    shunt('R', 'R537', '100k', 20.32, 154.94, 'L:RF_LR_TX')
    shunt('R', 'R538', '100k', 63.5, 154.94, 'L:PA_EN')
    C('C550', '100nF', 55.88, 134.62, 'P:+3V3')
    R('R539', '1M', 81.28, 132.08, 'G:RF1_TX_EN', 'L:TOT_RC', rot=90)
    shunt('C', 'C551', '10uF', 91.44, 139.7, 'L:TOT_RC', fp='Capacitor_SMD:C_0805_2012Metric')
    S.part('Device:D', 'D501', '1N4148WS', 81.28, 152.4, 90, nets={'1': 'L:TOT_DIS', '2': 'L:TOT_RC'},
           fp='Diode_SMD:D_SOD-323')
    R('R540', '10k', 71.12, 152.4, 'G:RF1_TX_EN', 'L:TOT_DIS', rot=90)
    S.part('Comparator:LMV331', 'U510', 'LMV331', 119.38, 144.78, fp='Package_TO_SOT_SMD:SOT-353_SC-70-5',
           lcsc='C7976', mpn='LMV331IDCKR',
           nets={'1': 'L:TOT_REF', '3': 'L:TOT_RC', '4': 'G:RF_TOT_OK', '5': 'P:+3V3', '2': 'P:GND'})
    R('R541', '100k', 101.6, 129.54, 'P:+3V3', 'L:TOT_REF')
    shunt('R', 'R542', '180k', 101.6, 157.48, 'L:TOT_REF')
    R('R543', '10k', 139.7, 132.08, 'P:+3V3', 'G:RF_TOT_OK')
    R('R544', '1M', 119.38, 162.56, 'L:TOT_REF', 'G:RF_TOT_OK', rot=90)
    S.part('74xGxx:74LVC1G08', 'U511', '74LVC1G08', 40.64, 177.8, fp='Package_TO_SOT_SMD:SOT-353_SC-70-5',
           mpn='SN74LVC1G08DCKR',
           nets={'1': 'G:RF1_TX_EN', '2': 'G:RF_TOT_OK', '4': 'L:PA_PWR_EN', '5': 'P:+3V3', '3': 'P:GND'})
    shunt('R', 'R546', '100k', 63.5, 185.42, 'L:PA_PWR_EN')
    C('C553', '100nF', 55.88, 167.64, 'P:+3V3')
    TP('TP508', 76.2, 180.34, 'L:PA_EN')
    C('C552', '100nF', 139.7, 157.48, 'P:+3V3')
    # 9 2.4 GHz port ------------------------------------------------------------------
    S.frame(9, '2.4 GHz PORT (EXPERIMENTAL, +12 dBm, NO FRONT END) J501', 416.56, 12.7, 589.28, 88.9)
    L('L512', '18nH', 426.72, 27.94, 'L:LR_VR_PA', 'L:LR_RFO_HF', mpn='LQW15AN18NJ00D')
    chain_series('L', 'L513', '1.5nH', 436.88, 38.1, 'L:LR_RFO_HF', 'L:HF1', mpn='LQW15AN1N5C00D')
    chain_series('C', 'C560', '6.8pF', 449.58, 38.1, 'L:HF1', 'L:HF2')
    shunt('C', 'C561', '2.7pF', 459.74, 45.72, 'L:HF2')
    chain_series('C', 'C562', '1.1pF', 472.44, 33.02, 'L:HF2', 'L:HF3')
    chain_series('L', 'L514', '1.6nH', 472.44, 43.18, 'L:HF2', 'L:HF3', mpn='LQW15AN1N6C00D')
    chain_series('L', 'L515', '2.4nH', 436.88, 60.96, 'L:LR_RFI_HF', 'L:HF4', mpn='LQW15AN2N4C00D')
    shunt('C', 'C563', 'DNP', 449.58, 68.58, 'L:HF4', dnp=True)
    chain_series('C', 'C564', '18pF', 462.28, 60.96, 'L:HF4', 'L:HF3')
    shunt('C', 'C565', '1.2pF', 485.14, 45.72, 'L:HF3')
    chain_series('L', 'L516', '1.1nH', 497.84, 38.1, 'L:HF3', 'L:RF_ANT_HF', mpn='LQW15AN1N1C00D')
    shunt('C', 'C566', '2.0pF', 510.54, 45.72, 'L:RF_ANT_HF')
    shunt('L', 'L517', 'DNP', 520.7, 45.72, 'L:RF_ANT_HF', dnp=True)
    S.part('Connector:Conn_Coaxial', 'J501', 'U.FL 2.4 GHz', 535.94, 38.1, 0,
           nets={'1': 'L:RF_ANT_HF', '2': 'P:GND'}, fp='Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical',
           mpn='U.FL-R-SMT-1(10)')
    S.text('Semtech e788v01a EVK 2.4 GHz network, values unchanged (EVK refs in brackets): VR_PA choke L512 [L7],\n'
           'RFO_HF L513 [L8] - C560 [C13] - C561 shunt [C14] - L514||C562 [L9||C15]; RFI_HF L515 [L6] - C563 DNP [C11]\n'
           '- C564 [C12]; common node C565 [C19] - L516 [L10] - C566 [C20], L517 DNP [L15]. Switchless direct tie:\n'
           'TX and RX share J501. +12 dBm max, no PA, LNA or filter; 2390-2450 MHz is amateur, 2.4-2.4835 GHz ISM.\n'
           'Leave J501 empty and the HF path idle in firmware if it is not needed.', 416.56 + 2.54, 66.04)
    return S.items


def walk_xy(e, fx):
    if not isinstance(e, list) or not e:
        return
    if e[0] in ('at', 'xy', 'start', 'end') and len(e) >= 3:
        e[1], e[2] = (num(v) for v in fx(float(e[1]), float(e[2])))
    for k in e[1:]:
        walk_xy(k, fx)


def anchor(e):
    if e[0] in ('wire',):
        return tuple(float(v) for v in get(e, 'pts')[1][1:3])
    if e[0] == 'rectangle':
        return tuple(float(v) for v in get(e, 'start')[1:3])
    return at_of(e)


# (x1, y1, x2, y2) of each block as drawn by build_rf, and the shift that spreads them on A2.
SHIFTS = [((154.0, 65.0, 410.0, 166.0), 0, 12.7),
          ((12.0, 166.0, 204.0, 290.0), 0, 35.56),
          ((204.0, 166.0, 410.0, 230.0), 0, 15.24),
          ((204.0, 230.0, 410.0, 290.0), 0, 17.78)]


def spread(items):
    for e in items:
        x, y = anchor(e)
        for (x1, y1, x2, y2), dx, dy in SHIFTS:
            if x1 <= x < x2 and y1 <= y < y2:
                walk_xy(e, lambda a, b: (a + dx, b + dy))
                break


def rf_notes_block():
    S.text('PA_PWR_EN = RF1_TX_EN (MCU PA2) AND RF_TOT_OK (U511) -> U503 PA supply, so the PA is biased\n'
           'before the LR2021 starts TX. PA_EN = PA_PWR_EN terms AND RF_LR_TX (LR2021 DIO8, high only in\n'
           'tx_lf) (U509) -> T/R switch CTRL and detector enables.\n'
           'Time-out: R539 1M x C551 10uF charges while RF1_TX_EN is high; U510 trips at ~2.19 V and\n'
           're-arms at ~1.99 V (R544 1M hysteresis) after ~10 s of continuous TX_EN, dropping both enables\n'
           '(PA off, switch to RX). D501 + R540 10k discharge C551 when TX_EN falls (<= 0.3 mA into PA2).\n'
           'Firmware reads RF_TOT_OK on PD13. All enables default low (R537/R538 100k, R12 on root).',
           12.7 + 2.54, 167.64)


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
        for px, py, _ in lib_pins(lid).values():
            pts.add(pin_xy(x, y, rot, px, py))
    return pts

def edit_root(t, sheet_uuid):
    drop = {'U3', 'C7', 'R11'} | {'TP%d' % i for i in range(1, 8)}
    gone_pins = set()
    keep = []
    for e in t:
        if isinstance(e, list) and e[0] == 'symbol' and ref_of(e) in drop:
            x, y = at_of(e); rot = float(get(e, 'at')[3])
            for px, py, _ in lib_pins(unq(get(e, 'lib_id')[1])).values():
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
    mcu_pins = lib_pins('MCU_ST_STM32U5:STM32U575VITx')
    R_ = Sheet('/' + root_uuid)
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
    sheet = ['sheet', ['at', '200.66', '115.57'], ['size', '50.8', '25.4'], ['exclude_from_sim', 'no'],
             ['in_bom', 'yes'], ['on_board', 'yes'], ['dnp', 'no'], ['fields_autoplaced', 'yes'],
             ['stroke', ['width', '0.1524'], ['type', 'solid']], ['fill', ['color', '0', '0', '0', '0.0000']],
             ['uuid', q(sheet_uuid)],
             ['property', '"Sheetname"', '"RF"', ['at', '200.66', '114.8584', '0'],
              ['effects', ['font', ['size', '1.27', '1.27']], ['justify', 'left', 'bottom']]],
             ['property', '"Sheetfile"', '"rf.kicad_sch"', ['at', '200.66', '141.5546', '0'],
              ['effects', ['font', ['size', '1.27', '1.27']], ['justify', 'left', 'top']]],
             ['instances', ['project', q(PROJECT), ['path', q('/' + root_uuid), ['page', '"2"']]]]]
    R_.items.append(sheet)
    R_.text('LR2021 + discrete 30 dBm front end on sheet 2 (RF).\n'
            'Global labels in: SPI1_*, SPI1_CS0, RF1_RST, RF1_IO0 (BUSY), RF1_IO1 (IRQ),\n'
            'RF1_IO2, RF1_TX_EN, RF_VCC, +3V3. Out: RF_ANT (to J2), RF_FWD_DET (PD11),\n'
            'RF_REF_DET (PD12), RF_TOT_OK (PD13), PA_TEMP (PA3, was RF1_RX_EN: the LR2021 now switches the LNA).',
            200.66, 146.05)
    for e in find(t, 'text'):
        s = unq(e[1])
        if s.startswith('6  RADIO'):
            e[1] = q('6  RADIO (RF SHEET: LR2021 + 30 dBm FRONT END) AND ANTENNA (J2)')
        elif s.startswith('SPI1 + BUSY'):
            e[1] = q('R12 holds TX_EN low (PA off) until firmware drives it.\\n'
                     'R14/R15 BUSY/IRQ pull-ups stay DNP. L2 120 nH = ESD/DC shunt at J2.')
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


def main():
    sheet_uuid = str(uuid.uuid4())
    rf_uuid = str(uuid.uuid4())
    items = build_rf('/%s/%s' % (root_uuid, sheet_uuid))
    spread(S.items[:N_SPREAD])
    rf_notes_block()
    rf = ['kicad_sch', ['version', '20260306'], ['generator', '"eeschema"'], ['generator_version', '"10.0"'],
          ['uuid', q(rf_uuid)], ['paper', '"A2"'],
          ['title_block', ['title', '"PROVES Radio Stick V4: RF"'], ['date', '"2026-10-31"'], ['rev', '"4.0"'],
           ['company', '"PROVES Kit / Open Source Space Foundation"'],
           ['comment', '1', '"LR2021 + discrete 1 W chain; OreSat C3 used as reference only (no files copied)"']],
          rf_libsyms] + S.items + [['embedded_fonts', 'no']]
    open(RF, 'w').write(dump(rf) + '\n')
    edit_root(root, sheet_uuid)
    open(ROOT, 'w').write(dump(root) + '\n')
    print('wrote', RF, 'and', ROOT)


if __name__ == '__main__':
    main()
