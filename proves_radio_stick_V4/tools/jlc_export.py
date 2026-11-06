#!/usr/bin/env python3
"""Write the JLCPCB order files for V4 into ../jlcpcb/ (run inside the KiCad 10 container).

  gerber/            Gerbers + Excellon drills, and GERBER-proves_radio_stick_V4.zip
  production_files/  BOM-proves_radio_stick_V4.csv     (Comment,Designator,Footprint,LCSC,Quantity)
                     CPL-proves_radio_stick_V4.csv     (Designator,Val,Package,Mid X,Mid Y,Rotation,Layer)
                     CONSIGN-proves_radio_stick_V4.csv (the BOM lines with no LCSC number)

Every fitted part is in the BOM and the CPL. Consigned parts have an empty LCSC cell, so JLC's
BOM step matches them to your consigned stock. CPL rotations get JLC's offsets from
LCSC_ROTATION (per part and side) or ROTATION_OFFSET (per package, top side). Check the parts
the script prints in JLC's placement preview before you confirm the order.
"""
import csv, math, os, re, subprocess, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.join(HERE, '..')
NAME = 'proves_radio_stick_V4'
OUT = os.path.join(PRJ, 'jlcpcb')
GERB = os.path.join(OUT, 'gerber')
PROD = os.path.join(OUT, 'production_files')
PCB = os.path.join(PRJ, NAME + '.kicad_pcb')
SCH = os.path.join(PRJ, NAME + '.kicad_sch')

# Top-side offsets from the JLCKicadTools table (jlc_kicad_tools/cpl_rotations_db.csv, which
# kicad-jlcpcb-tools also seeds from). JLC's EasyEDA footprints for these packages put pin 1
# bottom-left with the first row along the bottom: KiCad's footprint turned 90 degrees clockwise.
ROTATION_OFFSET = [
    (r'^LQFP-', 270),
    (r'^SOT-23', 270),
    (r'^SOT-353', 180),
    (r'^SOT-363', 180),
    (r'^QFN-(16|20|24|28|32|40|48)-', 270),
    (r'^Qorvo_DFN-', 270),
    (r'^USB_C_Receptacle_HRO_TYPE-C-31-M-12', 180),
]

# Per LCSC part and side, from JLC's own placement preview of the V3 order (2026-11-03, same
# positions as V4): U4 C7519 on top at KiCad -90 sat 90 degrees off at offset 0, U19 C131941 on
# the bottom at 90 sat 180 degrees off. C131941 on top (U503) is inferred from the bottom result
# through kicad-jlcpcb-tools' bottom rule (180 - rotation - offset), so it is unconfirmed.
LCSC_ROTATION = {
    ('C7519', 'top'): 270,
    ('C131941', 'bottom'): 180,
    ('C131941', 'top'): 180,
}

# Parts with a pin 1 or polarity to confirm by eye in JLC's placement preview.
PIN1_CHECK = r'^(U|Q|D|Y|J|FL)\d'

# Footprints whose KiCad origin is pin 1, not the body centre JLC places by: offset to the
# pad centre in the footprint's own frame (x right, y down, before rotation).
CENTRE_OFFSET = [
    (r'^TerminalBlock_Phoenix_MPT-0,5-10-2.54_', (11.43, 0.0)),
    (r'^PinHeader_2x07_P1.27mm_', (0.635, 3.81)),
]

# Probe pads with no part on them: in no BOM, CPL or consign list.
NO_PART = r'^TestPoint_'


def run(*args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL)


def kicad_pos(pcb):
    tmp = '/tmp/pos.csv'
    run('kicad-cli', 'pcb', 'export', 'pos', '--format', 'csv', '--units', 'mm', '--side', 'both',
        '--exclude-dnp', '-o', tmp, pcb)
    return list(csv.DictReader(open(tmp)))


def gerbers():
    os.makedirs(GERB, exist_ok=True)
    layers = 'F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts'
    run('kicad-cli', 'pcb', 'export', 'gerbers', '--layers', layers, '--subtract-soldermask',
        '-o', GERB + '/', PCB)
    run('kicad-cli', 'pcb', 'export', 'drill', '--format', 'excellon', '--excellon-separate-th',
        '--generate-map', '--map-format', 'pdf', '-o', GERB + '/', PCB)
    z = os.path.join(PROD, 'GERBER-%s.zip' % NAME)
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(os.listdir(GERB)):
            if not f.endswith('.pdf'):
                zf.write(os.path.join(GERB, f), f)


def bom():
    tmp = '/tmp/bom.csv'
    run('kicad-cli', 'sch', 'export', 'bom', '--fields', 'Value,Reference,Footprint,LCSC Part,${QUANTITY}',
        '--labels', 'Comment,Designator,Footprint,LCSC,Quantity', '--group-by', 'Value,Footprint,LCSC Part',
        '--ref-range-delimiter', '', '--exclude-dnp', '-o', tmp, SCH)
    rows = []
    for r in csv.DictReader(open(tmp)):
        r['Footprint'] = r['Footprint'].split(':')[-1]
        if not re.match(NO_PART, r['Footprint']):
            rows.append(r)
    return rows


def write_bom(rows):
    cols = ['Comment', 'Designator', 'Footprint', 'LCSC', 'Quantity']
    with open(os.path.join(PROD, 'BOM-%s.csv' % NAME), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows([r[c] for c in cols] for r in rows)
    with open(os.path.join(PROD, 'CONSIGN-%s.csv' % NAME), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Comment', 'Designator', 'Footprint', 'Quantity'])
        w.writerows([r['Comment'], r['Designator'], r['Footprint'], r['Quantity']] for r in rows if not r['LCSC'])


def centre(r):
    """CPL Mid X/Y: KiCad's position plus CENTRE_OFFSET rotated with the footprint (pos files are y-up)."""
    x, y = float(r['PosX']), float(r['PosY'])
    off = next((o for pat, o in CENTRE_OFFSET if re.match(pat, r['Package'])), None)
    if off is None:
        return x, y
    dx, dy = off[0] * (-1 if r['Side'] == 'bottom' else 1), off[1]
    a = math.radians(float(r['Rot']))
    return x + dx * math.cos(a) + dy * math.sin(a), y - (-dx * math.sin(a) + dy * math.cos(a))


def offset(pkg, lcsc, side):
    if (lcsc, side) in LCSC_ROTATION:
        return LCSC_ROTATION[(lcsc, side)]
    if side == 'top':
        return next((o for pat, o in ROTATION_OFFSET if re.match(pat, pkg)), 0)
    return 0


def cpl(bom_rows, pos_rows):
    """Write a CPL row for every BOM part; return the designators to check in JLC's preview."""
    lcsc = {d: r['LCSC'] for r in bom_rows for d in r['Designator'].split(',')}
    unplaced = sorted(set(lcsc) - {r['Ref'] for r in pos_rows})
    if unplaced:
        raise SystemExit('BOM parts with no position: ' + ' '.join(unplaced))
    check = []
    with open(os.path.join(PROD, 'CPL-%s.csv' % NAME), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Designator', 'Val', 'Package', 'Mid X', 'Mid Y', 'Rotation', 'Layer'])
        for r in pos_rows:
            if r['Ref'] not in lcsc:
                continue
            x, y = centre(r)
            rot = (float(r['Rot']) + offset(r['Package'], lcsc[r['Ref']], r['Side'])) % 360
            w.writerow([r['Ref'], r['Val'], r['Package'], '%.6f' % x, '%.6f' % y, '%.6f' % rot, r['Side']])
            if re.match(PIN1_CHECK, r['Ref']):
                check.append(r['Ref'])
    return check


if __name__ == '__main__':
    os.makedirs(PROD, exist_ok=True)
    gerbers()
    rows = bom()
    write_bom(rows)
    check = cpl(rows, kicad_pos(PCB))
    print('BOM lines', len(rows), '| consigned (no LCSC):', ' '.join(r['Designator'] for r in rows if not r['LCSC']) or 'none')
    print('Check pin 1 in JLC preview:', ' '.join(check))
