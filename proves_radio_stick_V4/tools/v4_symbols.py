"""Project symbols for the V4 RF sheet, written to ../symbols/proves_rf.kicad_sym.

Each part is a plain box: pins on the left/right/top/bottom from a table.
Pin numbers follow each datasheet; see DESIGN_V4.md for the sources.
"""
from sexp import q, dump

LIB = 'proves_rf'
PITCH = 2.54
PLEN = 2.54

# name: (value, datasheet, [(number, pin name, side, electrical type)])
PARTS = {
    'LR2021': ('LR2021IMLTRT', 'https://www.semtech.com/products/wireless-rf/lora-plus/lr2021', [
        ('24', 'NSS', 'L', 'input'), ('23', 'SCK', 'L', 'input'), ('22', 'MOSI', 'L', 'input'),
        ('21', 'MISO', 'L', 'output'), ('20', 'NRESET', 'L', 'input'), ('25', 'BUSY', 'L', 'output'),
        ('19', 'DIO5', 'L', 'bidirectional'), ('18', 'DIO6', 'L', 'bidirectional'),
        ('11', 'DIO7', 'L', 'bidirectional'), ('10', 'DIO8', 'L', 'bidirectional'),
        ('9', 'DIO9', 'L', 'bidirectional'), ('8', 'DIO10', 'L', 'bidirectional'),
        ('7', 'DIO11', 'L', 'bidirectional'),
        ('28', 'RFO_LF1', 'R', 'output'), ('27', 'RFO_LF2', 'R', 'passive'), ('29', 'RFI_LF', 'R', 'input'),
        ('32', 'RFO_HF', 'R', 'output'), ('31', 'RFI_HF', 'R', 'input'),
        ('4', 'XTA', 'R', 'input'), ('5', 'XTB', 'R', 'passive'), ('6', 'VTCXO', 'R', 'power_out'),
        ('3', 'NTC', 'R', 'input'),
        ('17', 'VBAT', 'T', 'power_in'), ('1', 'VR_PA', 'T', 'power_out'), ('2', 'VPAX2', 'T', 'power_out'),
        ('13', 'VPAX1', 'T', 'power_in'), ('26', 'VDCC2', 'T', 'power_out'), ('12', 'VDCC1', 'T', 'power_in'),
        ('16', 'LXA', 'T', 'passive'), ('14', 'LXB', 'T', 'passive'),
        ('15', 'GND_DCC', 'B', 'power_in'), ('30', 'GND', 'B', 'power_in'), ('33', 'EP', 'B', 'power_in')]),
    'TQP7M9106': ('TQP7M9106', 'https://www.qorvo.com/products/p/TQP7M9106', [
        ('4', 'RFIN', 'L', 'input'), ('5', 'RFIN', 'L', 'passive'),
        ('14', 'RFOUT/VCC', 'R', 'output'), ('15', 'RFOUT/VCC', 'R', 'passive'), ('16', 'RFOUT/VCC', 'R', 'passive'),
        ('1', 'VBIAS', 'T', 'power_in'), ('18', 'IREF', 'T', 'input'),
        ('2', 'GND', 'B', 'power_in'), ('3', 'GND', 'B', 'passive'), ('6', 'GND', 'B', 'passive'),
        ('7', 'GND', 'B', 'passive'), ('8', 'GND', 'B', 'passive'), ('9', 'GND', 'B', 'passive'),
        ('10', 'GND', 'B', 'passive'), ('11', 'GND', 'B', 'passive'), ('12', 'GND', 'B', 'passive'),
        ('13', 'GND', 'B', 'passive'), ('17', 'GND', 'B', 'passive'), ('19', 'GND', 'B', 'passive'),
        ('20', 'GND', 'B', 'passive'), ('21', 'GND', 'B', 'passive'), ('22', 'GND', 'B', 'passive'),
        ('23', 'GND', 'B', 'passive'), ('24', 'GND', 'B', 'passive'), ('25', 'EP', 'B', 'passive')]),
    'QPC1022': ('QPC1022', 'https://www.qorvo.com/products/p/QPC1022', [
        ('4', 'RF1', 'L', 'passive'), ('8', 'RF2', 'L', 'passive'), ('5', 'CTRL', 'L', 'input'),
        ('6', 'EN', 'L', 'input'), ('2', 'ANT', 'R', 'passive'), ('7', 'VDD', 'T', 'power_in'),
        ('1', 'GND', 'B', 'power_in'), ('3', 'GND', 'B', 'passive'), ('9', 'GND', 'B', 'passive')]),
    'BDCN-20-13+': ('BDCN-20-13+', 'https://www.minicircuits.com/pdfs/BDCN-20-13+.pdf', [
        ('1', 'IN', 'L', 'passive'), ('4', 'OUT', 'R', 'passive'), ('6', 'FWD', 'T', 'passive'),
        ('3', 'REV', 'T', 'passive'), ('2', 'GND', 'B', 'power_in'), ('5', 'GND', 'B', 'passive')]),
    'LT5534': ('LT5534ESC6', 'https://www.analog.com/media/en/technical-documentation/data-sheets/5534fc.pdf', [
        ('6', 'RF', 'L', 'input'), ('1', 'EN', 'L', 'input'), ('3', 'VOUT', 'R', 'output'),
        ('4', 'VCC', 'T', 'power_in'), ('2', 'GND', 'B', 'power_in'), ('5', 'GND', 'B', 'passive')]),
    'TQP3M9036': ('TQP3M9036', 'https://www.qorvo.com/products/p/TQP3M9036', [
        ('2', 'RFIN', 'L', 'input'), ('6', 'SD', 'L', 'input'), ('7', 'RFOUT/VDD', 'R', 'output'),
        ('1', 'NC', 'T', 'no_connect'), ('3', 'NC', 'T', 'no_connect'), ('4', 'NC', 'T', 'no_connect'),
        ('5', 'NC', 'T', 'no_connect'), ('8', 'NC', 'T', 'no_connect'), ('9', 'EP', 'B', 'power_in')]),
    'TA0692A': ('TA0692A', 'https://prod-parts-data.s3.amazonaws.com/TA0692A/datasheet/1_TA0692A-TST---Tamsan-datasheet-17823512.pdf', [
        ('2', 'IN', 'L', 'passive'), ('5', 'OUT', 'R', 'passive'), ('1', 'GND', 'B', 'power_in'),
        ('3', 'GND', 'B', 'passive'), ('4', 'GND', 'B', 'passive'), ('6', 'GND', 'B', 'passive')]),
    'TCXO_2016': ('32MHz TCXO', '', [
        ('4', 'VCC', 'T', 'power_in'), ('3', 'OUT', 'R', 'output'), ('1', 'NC', 'L', 'no_connect'),
        ('2', 'GND', 'B', 'power_in')]),
}


def _pin(num, name, typ, x, y, ang, hide_num=False):
    """hide_num: a pin stacked under an earlier one keeps its number and name off the drawing."""
    eff = ['effects', ['font', ['size', '1.016', '1.016']]] + ([['hide', 'yes']] if hide_num else [])
    return ['pin', typ, 'line', ['at', '%g' % x, '%g' % y, str(ang)], ['length', '%g' % PLEN],
            ['name', q(name), eff], ['number', q(num), eff]]


def symbol(name):
    value, ds, pins = PARTS[name]
    sides = {s: [p for p in pins if p[2] == s] for s in 'LRTB'}
    rows = max(len(sides['L']), len(sides['R']), 2)
    def nslots(side):
        return len({p[1] if p[1] in ('GND', 'NC') else p[0] for p in sides[side]})
    cols = max(nslots('T'), nslots('B'), 2)
    # Wide enough that top/bottom pin names (drawn vertically) clear the side pin names.
    side_name = max([len(p[1]) for p in sides['L'] + sides['R']] + [0]) * 1.016 + 1.27
    step_tb = 2 * PITCH
    w = max((cols + 1) * PITCH * 2, 15.24, (cols - 1) * step_tb + 2 * (side_name + PITCH))
    h = (rows + 1) * PITCH
    hw, hh = round(w / 2 / 1.27) * 1.27, round(h / 2 / 1.27) * 1.27
    body = ['rectangle', ['start', '%g' % -hw, '%g' % hh], ['end', '%g' % hw, '%g' % -hh],
            ['stroke', ['width', '0.254'], ['type', 'default']], ['fill', ['type', 'background']]]
    out = []
    for i, (n, nm, _, ty) in enumerate(sides['L']):
        out.append(_pin(n, nm, ty, -hw - PLEN, round(hh - PITCH * (i + 1), 2), 0))
    for i, (n, nm, _, ty) in enumerate(sides['R']):
        out.append(_pin(n, nm, ty, hw + PLEN, round(hh - PITCH * (i + 1), 2), 180))
    for side, ang in (('T', 270), ('B', 90)):
        slots = []
        for n, nm, _, ty in sides[side]:
            key = nm if nm in ('GND', 'NC') else n
            if key not in slots:
                slots.append(key)
        step = 2 * PITCH
        x0 = -step * (len(slots) - 1) / 2
        x0 = round(x0 / PITCH) * PITCH
        y = hh + PLEN if side == 'T' else -hh - PLEN
        drawn = set()
        for n, nm, _, ty in sides[side]:
            i = slots.index(nm if nm in ('GND', 'NC') else n)
            out.append(_pin(n, nm, ty, round(x0 + step * i, 2), y, ang, hide_num=i in drawn))
            drawn.add(i)
    def prop(k, v, y, hide=False):
        e = ['effects', ['font', ['size', '1.27', '1.27']]]
        if hide:
            e.append(['hide', 'yes'])
        return ['property', q(k), q(v), ['at', '0', '%g' % y, '0'], e]
    # KiCad draws every number of a stacked pin on top of the others; such symbols show names only.
    stacked = any(len([p for p in sides[sd] if p[1] == nm]) > 1 for sd in 'TB' for nm in ('GND', 'NC'))
    hide = [['pin_numbers', ['hide', 'yes']]] if stacked else []
    return ['symbol', q(name)] + hide + [['exclude_from_sim', 'no'], ['in_bom', 'yes'], ['on_board', 'yes'],
            prop('Reference', 'U', hh + 4), prop('Value', value, -hh - 4),
            prop('Footprint', '', 0, True), prop('Datasheet', ds or '~', 0, True),
            ['symbol', q(name + '_0_1'), body], ['symbol', q(name + '_1_1')] + out]


def library():
    return ['kicad_symbol_lib', ['version', '20260306'], ['generator', q('v4_symbols')],
            ['generator_version', q('10.0')]] + [symbol(n) for n in PARTS]


def write(path):
    open(path, 'w').write(dump(library()) + '\n')
