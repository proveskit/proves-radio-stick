#!/usr/bin/env python3
"""Two-pad RF probe footprint for TP501-TP506 (symbol Connector:TestPoint_2Pole).

Pad 1 is a 1.0 x 1.0 mm signal pad, as in KiCad's TestPoint_Pad_1.0x1.0mm. Pad 2 is
a 1.0 x 1.0 mm GND pad 1.0 mm away (centres 2.0 mm apart), so a probe tip and its
ground spring land on the board together.

Plain python: python3 make_tp_footprint.py   (writes ../proves_rf.pretty)
"""
import os
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'proves_rf.pretty')
NAME = 'TestPoint_RF_1.0x1.0mm_GND'
PITCH = 2.0      # pad centre to pad centre
SIZE = 1.0       # both pads square
NS = uuid.UUID('6f1d4b7e-2c55-4a51-9d0e-3b8f0c7a1e21')


def uid(key):
    return str(uuid.uuid5(NS, key))


def n(v):
    return ('%.3f' % v).rstrip('0').rstrip('.')


def text(kind, name, value, x, y, layer, hide=False):
    head = '(property "%s" "%s"' % (name, value) if kind == 'property' else '(fp_text user "%s"' % value
    return '''	%s
		(at %s %s 0)
		(layer "%s")%s
		(uuid "%s")
		(effects
			(font
				(size 1 1)
				(thickness 0.15)
			)
		)
	)
''' % (head, n(x), n(y), layer, '\n\t\t(hide yes)' if hide else '', uid(kind + name + value))


def rect(layer, x1, y1, x2, y2, width):
    return '''	(fp_rect
		(start %s %s)
		(end %s %s)
		(stroke
			(width %s)
			(type solid)
		)
		(fill no)
		(layer "%s")
		(uuid "%s")
	)
''' % (n(x1), n(y1), n(x2), n(y2), n(width), layer, uid('rect' + layer))


def pad(num, x):
    return '''	(pad "%s" smd rect
		(at %s 0)
		(size %s %s)
		(layers "F.Cu" "F.Mask")
		(uuid "%s")
	)
''' % (num, n(x), n(SIZE), n(SIZE), uid('pad' + num))


def build():
    h, cx = SIZE / 2, PITCH / 2
    s = '''(footprint "%s"
	(version 20260206)
	(generator "pcbnew")
	(generator_version "10.0")
	(layer "F.Cu")
	(descr "RF probe: 1.0 x 1.0 mm signal pad 1 and GND pad 2, %s mm apart")
	(tags "test point RF probe GND")
''' % (NAME, n(PITCH - SIZE))
    s += text('property', 'Reference', 'REF**', cx, -1.45, 'F.SilkS')
    s += text('property', 'Value', NAME, cx, 1.55, 'F.Fab')
    s += text('property', 'Datasheet', '', 0, 0, 'F.Fab', hide=True)
    s += text('property', 'Description', '', 0, 0, 'F.Fab', hide=True)
    s += '\t(attr exclude_from_pos_files exclude_from_bom)\n\t(duplicate_pad_numbers_are_jumpers no)\n'
    s += rect('F.SilkS', -h - 0.2, -h - 0.2, PITCH + h + 0.2, h + 0.2, 0.12)
    s += rect('F.Fab', -h, -h, PITCH + h, h, 0.1)
    s += rect('F.CrtYd', -h - 0.25, -h - 0.25, PITCH + h + 0.25, h + 0.25, 0.05)
    s += text('fp_text', 'ref', '${REFERENCE}', cx, 0, 'F.Fab')
    s += pad('1', 0) + pad('2', PITCH)
    s += '\t(embedded_fonts no)\n)\n'
    with open(os.path.join(OUT, NAME + '.kicad_mod'), 'w') as fh:
        fh.write(s)
    print(NAME)


if __name__ == '__main__':
    build()
