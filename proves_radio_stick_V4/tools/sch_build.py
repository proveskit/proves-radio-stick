"""Wire-first schematic builder used by gen_v4_schematic.py for the RF sheet.

A Block holds symbols, wires, labels, no-connect flags and notes in block-local
millimetres; blocks are drawn on their own and then shifted into place. Every
symbol carries the net each pin is meant to be on, and `emit` checks the drawn
geometry against that intent before writing anything: a wire touching the wrong
pin, a net split in two or a missing name raises.

Net specs on a symbol pin:
  'NAME'    intent only: the caller draws the wires (and the net's name label)
  'NC'      no-connect flag on the pin
  'P:GND'   power symbol, ground pointing down and rails up (a stub turns a sideways pin)
  'L:NAME'  2.54 mm stub and a local label (nets that leave the block)
  'G:NAME'  2.54 mm stub and a global label (nets that leave the sheet)
"""
import math
import uuid

from sexp import q
from sch_geom import xform, outward, lib_pins, body_bbox, pin_segments, text_bbox, CHAR_W

FS = 1.27            # field and label font size
REF_OFF = 3.2         # label point to its inter-sheet ref: shape ends plus a gap
DROP = 2.54          # wire from a ladder row down to a shunt part (or up to a feed part)
NS = uuid.UUID('6f1c5f8e-4b7a-4c55-9a43-0c3b7e5d2a10')
DIR_ANGLE = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}
NATURAL = {'GND': (0, 1)}   # every other power net points up


def num(v):
    return ('%.4f' % v).rstrip('0').rstrip('.')


def snap(v, g=1.27):
    return round(round(v / g + 1e-9) * g, 4)


def csnap(v, g=1.27):
    return round(math.ceil(v / g - 1e-6) * g, 4)


def tw(s, size=FS):
    return len(s) * CHAR_W * size


def font(size=FS):
    return ['font', ['size', num(size), num(size)]]


class Sym:
    def __init__(self, lib_id, libsym, ref, value, x, y, rot, nets, props, dnp, show_val):
        self.lib_id, self.libsym, self.ref, self.value = lib_id, libsym, ref, value
        self.x, self.y, self.rot = snap(x), snap(y), rot
        self.nets = dict(nets)
        self.props = props
        self.dnp = dnp
        self.power = ref.startswith('#')
        self.fields = {}   # name -> [x, y, hjust or None, hidden]
        self.show_val = show_val

    def pins(self):
        out = {}
        for n, (px, py, pa, _) in lib_pins(self.libsym).items():
            out[n] = (xform(self.x, self.y, self.rot, px, py), outward(self.rot, pa))
        return out

    def body(self):
        return body_bbox(self.libsym, self.x, self.y, self.rot)

    def shift(self, dx, dy):
        self.x, self.y = round(self.x + dx, 4), round(self.y + dy, 4)
        for f in self.fields.values():
            f[0], f[1] = round(f[0] + dx, 4), round(f[1] + dy, 4)

    def field_boxes(self):
        out = []
        for name, (fx, fy, just, hide) in self.fields.items():
            if hide:
                continue
            s = self.ref if name == 'Reference' else self.value
            out.append(text_bbox(s, fx, fy, FS, 0, just or 'center', 'center'))
        return out


class Block:
    def __init__(self, libs, title=''):
        self.libs = libs
        self.title = title
        self.syms, self.wires, self.labels, self.ncs, self.texts = [], [], [], [], []
        self.frame = None

    # -- primitives ---------------------------------------------------------------
    def sym(self, lib_id, ref, value, x, y, rot=0, nets=None, f='right', show_val=True, dnp=False, **props):
        s = Sym(lib_id, self.libs[lib_id], ref, value, x, y, rot, {}, props, dnp, show_val)
        self.syms.append(s)
        self.place_fields(s, f)
        pins = s.pins()
        for n, spec in (nets or {}).items():
            assert n in pins, (ref, n)
            (px, py), d = pins[n]
            if spec is None:
                s.nets[n] = None
                continue
            if spec == 'NC':
                s.nets[n] = None
                self.ncs.append((px, py))
                continue
            kind, name = spec.split(':', 1) if ':' in spec[:2] else ('', spec)
            s.nets[n] = name
            if kind == 'P':
                want = NATURAL.get(name, (0, -1))
                if d != want:
                    assert d != (-want[0], -want[1]), '%s pin %s points against %s' % (ref, n, name)
                    self.wire((px, py), (px + d[0] * 2.54, py + d[1] * 2.54))
                    px, py = px + d[0] * 2.54, py + d[1] * 2.54
                self.power(name, px, py)
            elif kind in ('L', 'G'):
                ex, ey = px + d[0] * 2.54, py + d[1] * 2.54
                self.wire((px, py), (ex, ey))
                self.label(name, ex, ey, DIR_ANGLE[d], glob=(kind == 'G'))
        missing = set(pins) - set(s.nets)
        assert not missing or not nets, '%s: pins without a net spec: %s' % (ref, sorted(missing))
        return s

    def place_fields(self, s, f):
        """f: 'right' (vertical part), 'series' (ref above, value below), 'above' (both above),
        'left', 'none', or {'Reference': (dx, dy, just), 'Value': (...)} relative to the symbol."""
        x, y = s.x, s.y
        rh = s.power
        if isinstance(f, dict):
            for k, (dx, dy, just) in f.items():
                s.fields[k] = [x + dx, y + dy, just, False]
        elif f == 'right':
            s.fields['Reference'] = [x + 2.54, y - 1.27, 'left', rh]
            s.fields['Value'] = [x + 2.54, y + 1.27, 'left', False]
        elif f == 'left':
            s.fields['Reference'] = [x - 2.54, y - 1.27, 'right', rh]
            s.fields['Value'] = [x - 2.54, y + 1.27, 'right', False]
        elif f == 'series':
            bb = s.body()
            off = max(3.175, (bb[3] - bb[1]) / 2 + 1.27)
            s.fields['Reference'] = [x, y - off, None, rh]
            s.fields['Value'] = [x, y + off, None, False]
        elif f == 'above':
            wr, wv = tw(s.ref), tw(s.value)
            bb = s.body()
            off = max(2.794, (bb[3] - bb[1]) / 2 + 1.0)
            s.fields['Reference'] = [x - 0.6 - wr / 2, y - off, None, rh]
            s.fields['Value'] = [x + 0.6 + wv / 2, y - off, None, False]
        elif f == 'none':
            s.fields['Reference'] = [x, y, None, True]
            s.fields['Value'] = [x, y, None, True]
        else:
            raise ValueError(f)
        s.fields.setdefault('Reference', [x, y, None, True])
        s.fields.setdefault('Value', [x, y, None, True])
        if not s.show_val:
            s.fields['Value'][3] = True

    def pin(self, ref, n):
        return next(s for s in self.syms if s.ref == ref).pins()[n][0]

    def wire(self, *pts):
        pts = [(snap(x), snap(y)) for x, y in pts]
        for a, b in zip(pts, pts[1:]):
            if a != b:
                assert a[0] == b[0] or a[1] == b[1], 'diagonal wire %s-%s' % (a, b)
                self.wires.append((a, b))

    def label(self, name, x, y, ang=0, glob=False):
        self.labels.append([name, snap(x), snap(y), ang, glob])

    def power(self, net, x, y):
        x, y = snap(x), snap(y)
        if any(o.power and o.nets.get('1') == net and (o.x, o.y) == (x, y) for o in self.syms):
            return
        s = Sym('power:' + net, self.libs['power:' + net], '#PWR?', net, x, y, 0, {'1': net}, {}, False,
                net != 'GND')
        s.fields['Reference'] = [s.x, s.y, None, True]
        s.fields['Value'] = [s.x, s.y - 3.556, None, net == 'GND']
        self.syms.append(s)

    def flag(self, x, y, net):
        s = Sym('power:PWR_FLAG', self.libs['power:PWR_FLAG'], '#FLG?', 'PWR_FLAG', x, y, 0, {'1': net}, {},
                False, False)
        s.fields['Reference'] = [s.x, s.y, None, True]
        s.fields['Value'] = [s.x, s.y, None, True]
        self.syms.append(s)

    def nc(self, x, y):
        self.ncs.append((snap(x), snap(y)))

    def text(self, s, x, y, size=FS):
        self.texts.append([s, snap(x), snap(y), size])

    # -- block operations ---------------------------------------------------------------
    def shift(self, dx, dy):
        for s in self.syms:
            s.shift(dx, dy)
        self.wires = [((a[0] + dx, a[1] + dy), (b[0] + dx, b[1] + dy)) for a, b in self.wires]
        self.wires = [((round(a[0], 4), round(a[1], 4)), (round(b[0], 4), round(b[1], 4))) for a, b in self.wires]
        for l in self.labels:
            l[1], l[2] = round(l[1] + dx, 4), round(l[2] + dy, 4)
        self.ncs = [(round(x + dx, 4), round(y + dy, 4)) for x, y in self.ncs]
        for t in self.texts:
            t[1], t[2] = round(t[1] + dx, 4), round(t[2] + dy, 4)
        if self.frame:
            x1, y1, x2, y2 = self.frame
            self.frame = (x1 + dx, y1 + dy, x2 + dx, y2 + dy)

    def merge(self, other):
        self.syms += other.syms
        self.wires += other.wires
        self.labels += other.labels
        self.ncs += other.ncs
        self.texts += other.texts

    def label_box(self, name, x, y, ang, glob):
        w = tw(name) + (REF_OFF + tw('2') if glob else 0.4)   # a global label's box holds its sheet ref
        h = FS * 1.4
        if ang == 0:
            return (x, y - h, x + w, y + (h / 2 if glob else 0))
        if ang == 180:
            return (x - w, y - h, x, y + (h / 2 if glob else 0))
        if ang == 90:
            return (x - h, y - w, x + (h / 2 if glob else 0), y)
        return (x - h, y, x + (h / 2 if glob else 0), y + w)

    def bbox(self):
        boxes = []
        for s in self.syms:
            b = s.body()
            if b:
                boxes.append(b)
            for _, a, c in pin_segments(s.libsym, s.x, s.y, s.rot):
                boxes.append((min(a[0], c[0]), min(a[1], c[1]), max(a[0], c[0]), max(a[1], c[1])))
            boxes += s.field_boxes()
        for a, b in self.wires:
            boxes.append((min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))
        for name, x, y, ang, glob in self.labels:
            boxes.append(self.label_box(name, x, y, ang, glob))
        for s, x, y, size in self.texts:
            boxes.append(text_bbox(s, x, y, size, 0, 'left', 'top'))
        return (min(b[0] for b in boxes), min(b[1] for b in boxes),
                max(b[2] for b in boxes), max(b[3] for b in boxes))


# ------------------------------------------------------------------------------- ladder

def ladder(b, x, y, items):
    """Draw a left-to-right RF ladder on row y, starting at (x, y).

    Items:
      ('net', NAME, mode)  start a node. mode: 'label' (name on the wire, default), 'in' (local
                           label at the start, text to the left), 'out' (label at the end),
                           'gin'/'gout' (global labels), None (named elsewhere)
      ('ser', part)        series part, pin 1 on the left
      ('sh', part)         shunt part hanging below the row to GND
      ('tp', part, note)   2-pole probe pad hanging below the row, with a level note
      ('tp1', part)        1-pad test point standing on the row
      ('up', part, top)    vertical part above the row; top: 'P:+3V3', 'L:NAME' or 'M:key' (record)
      ('par', main, branch) main part in the row, branch part on a loop above it
      ('flag',)            PWR_FLAG on the row
      ('pwr', NET)         power symbol at the current point
      ('mark', key)        record a point where a wire drops down from the row
      ('markup', key)      record a point where a wire rises from the row
      ('gap', mm)          extra wire
    part = dict(lib, ref, value, props..., dnp) from gen_v4_schematic's part helpers.
    Returns (end x, {key: (x, y)}, clear x: right edge of everything the ladder drew).
    """
    st = dict(x=snap(x), net=None, node=snap(x), clear_up=snap(x), clear_dn=snap(x), mode=None,
              pending=[])
    marks = {}

    def run_to(nx):
        nx = snap(nx)
        assert nx >= st['x'] - 1e-6, (nx, st['x'])
        if nx > st['x']:
            b.wire((st['x'], y), (nx, y))
            st['x'] = nx

    def next_x(*clears):
        return csnap(max([st['x'] + 2.54] + list(clears)))

    def place(part, px, py, rot, nets, f):
        kw = dict(part)
        lib, ref, value = kw.pop('lib'), kw.pop('ref'), kw.pop('value')
        return b.sym(lib, ref, value, px, py, rot, nets=nets, f=f, **kw)

    def text_w(part):
        return max(tw(part['ref']), tw(part['value']) if part.get('show_val', True) else 0)

    for i, it in enumerate(items):
        k = it[0]
        if k == 'net':
            mode = it[2] if len(it) > 2 else 'label'
            st.update(net=it[1], node=st['x'], mode=mode)
            for p in st['pending']:
                p.nets['2'] = it[1]
            st['pending'] = []
            if mode == 'label':
                # A ladder that opens on its net label ends at the label: no loose wire end.
                lx = st['x'] if i == 0 else csnap(max(st['x'] + 1.27, st['clear_up'] + 0.6))
                b.label(it[1], lx, y, 0)
                st['clear_up'] = lx + tw(it[1]) + 1.27
                st['label_at'] = lx
            elif mode in ('in', 'gin'):
                b.label(it[1], st['x'], y, 180, glob=(mode == 'gin'))
            continue
        if k == 'pwr':
            b.power(it[1], st['x'], y)
            st['clear_up'] = max(st['clear_up'], st['x'] + 2.54)
            continue
        if k == 'gap':
            run_to(st['x'] + it[1])
            continue
        if k == 'sh' or k == 'tp':
            part = it[1]
            tx = next_x(st['clear_dn'])
            run_to(tx)
            if k == 'sh':
                place(part, tx, y + DROP + 3.81, 0, {'1': st['net'], '2': 'P:GND'}, 'right')
                st['clear_dn'] = tx + 2.54 + text_w(part) + 2.54
            else:
                s = place(part, tx, y + DROP + 5.08, 270, {'1': st['net'], '2': 'P:GND'},
                          {'Reference': (2.54 + tw(part['ref']) / 2, -1.27, None)})
                s.fields['Value'][3] = True
                b.text(it[2], tx + 2.54, y + DROP + 5.08 + 0.635)
                st['clear_dn'] = tx + 2.54 + max(tw(part['ref']), tw(it[2])) + 2.54
            b.wire((tx, y), (tx, y + DROP))
        elif k == 'tp1':
            part = it[1]
            tx = next_x(st['clear_up'])
            run_to(tx)
            s = place(part, tx, y, 0, {'1': st['net']}, {'Reference': (1.27 + tw(part['ref']) / 2 + 0.6, -3.81, None)})
            s.fields['Value'][3] = True
            st['clear_up'] = tx + 2.54 + tw(part['ref']) + 1.27
        elif k == 'up':
            part, top = it[1], it[2]
            tx = next_x(st['clear_up'])
            run_to(tx)
            top_y = y - DROP - 7.62
            tkind, tname = top.split(':', 1)
            nets = {'2': st['net'], '1': tname if tkind in ('M', 'W') else top}
            if tkind == 'M':
                nets['1'] = part.get('_topnet')
            place({k2: v for k2, v in part.items() if k2 != '_topnet'}, tx, y - DROP - 3.81, 0, nets, 'right')
            b.wire((tx, y), (tx, y - DROP))
            if tkind == 'M':
                marks[tname] = (tx, top_y)
            st['clear_up'] = tx + 2.54 + text_w(part) + 1.27
        elif k == 'ser':
            part = it[1]
            hr, hv = tw(part['ref']) / 2 + 0.6, tw(part['value']) / 2 + 0.6
            p1 = next_x(st['clear_up'] - 3.81 + hr, st['clear_dn'] - 3.81 + hv)
            run_to(p1)
            place(part, p1 + 3.81, y, 90, {'1': st['net'], '2': None}, 'series')
            st['x'] = snap(p1 + 7.62)
            st['clear_up'] = max(st['x'], p1 + 3.81 + hr)
            st['clear_dn'] = max(st['x'], p1 + 3.81 + hv)
            st['pending'] = [b.syms[-1]]
        elif k == 'par':
            main, branch = it[1], it[2]
            a = next_x(st['clear_up'], st['clear_dn'])
            run_to(a)
            p1 = a + 2.54
            yb = y - 10.16
            place(main, p1 + 3.81, y, 90, {'1': st['net'], '2': None}, 'series')
            place(branch, p1 + 3.81, yb, 90, {'1': st['net'], '2': None}, 'series')
            bx = p1 + 7.62 + 2.54
            b.wire((a, y), (p1, y))
            b.wire((a, y), (a, yb), (p1, yb))
            b.wire((p1 + 7.62, yb), (bx, yb), (bx, y))
            b.wire((p1 + 7.62, y), (bx, y))
            st['x'] = snap(bx)
            st['clear_up'] = st['clear_dn'] = st['x']
            st['pending'] = [b.syms[-2], b.syms[-1]]
        elif k == 'flag':
            tx = next_x(st['clear_up'])
            run_to(tx)
            b.flag(tx, y, st['net'])
            st['clear_up'] = tx + 2.54
        elif k in ('mark', 'markup'):
            tx = st['x'] if len(it) > 2 and it[2] == 0 else next_x(st['clear_dn'] if k == 'mark' else st['clear_up'])
            run_to(tx)
            marks[it[1]] = (st['x'], y)
            if k == 'mark':
                st['clear_dn'] = st['x'] + 3.81
            else:
                st['clear_up'] = st['x'] + 1.27
        else:
            raise ValueError(k)
    assert not st['pending'], 'ladder ends on a series part without naming its node'
    if st['mode'] in ('out', 'gout'):
        run_to(max(st['x'] + 2.54, st['clear_up'] - 1.27))
        b.label(st['net'], st['x'], y, 0, glob=(st['mode'] == 'gout'))
        st['clear_up'] = st['x'] + tw(st['net']) + 3
    return st['x'], marks, max(st['x'], st['clear_up'], st['clear_dn'])




# ------------------------------------------------------------------------------- checks

def _on_seg(p, a, b):
    return (min(a[0], b[0]) - 1e-4 <= p[0] <= max(a[0], b[0]) + 1e-4 and
            min(a[1], b[1]) - 1e-4 <= p[1] <= max(a[1], b[1]) + 1e-4 and
            abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) < 1e-4)


def connectivity(syms, wires, labels, ncs):
    """Union points the way KiCad connects them; return (find, points of interest)."""
    parent = {}

    def find(p):
        parent.setdefault(p, p)
        while parent[p] != p:
            parent[p] = parent[parent[p]]
            p = parent[p]
        return p

    def union(a, b):
        parent[find(a)] = find(b)
    poi = set()
    for a, b in wires:
        poi |= {a, b}
        union(a, b)
    for s in syms:
        for p, _ in s.pins().values():
            poi.add(p)
            find(p)
    for name, x, y, ang, glob in labels:
        poi.add((x, y))
    for p in poi:
        for a, b in wires:
            if p not in (a, b) and _on_seg(p, a, b):
                union(p, a)
    return find, poi


def check(syms, wires, labels, ncs):
    """Raise unless the drawing connects exactly the nets the symbols ask for."""
    find, poi = connectivity(syms, wires, labels, ncs)
    names = {}
    for name, x, y, ang, glob in labels:
        names.setdefault(find((x, y)), set()).add(name)
    for s in syms:
        if s.power:
            names.setdefault(find(s.pins()['1'][0]), set()).add(s.nets['1'])
    by_name = {}
    for comp, ns in names.items():
        assert len(ns) == 1, 'one net carries two names: %s' % sorted(ns)
        by_name.setdefault(next(iter(ns)), set()).add(comp)
    errors = []
    for s in syms:
        if s.power:
            continue
        for n, (p, _) in s.pins().items():
            want = s.nets.get(n, 'unspecified')
            if want is None:
                if p not in ncs:
                    errors.append('%s pin %s: no net and no NC flag' % (s.ref, n))
                touching = [w for w in wires if p in w or _on_seg(p, *w)]
                if touching:
                    errors.append('%s pin %s is NC but a wire touches it' % (s.ref, n))
                continue
            got = names.get(find(p))
            if got != {want}:
                errors.append('%s pin %s: wants %s, drawn on %s' % (s.ref, n, want, sorted(got or ['(unnamed)'])))
    assert not errors, '\n'.join(errors)


def crossings(wires, find):
    n = 0
    for i, (a, b) in enumerate(wires):
        for c, d in wires[i + 1:]:
            if find(a) == find(c):
                continue
            if a[1] == b[1] and c[0] == d[0]:
                h, v = (a, b), (c, d)
            elif a[0] == b[0] and c[1] == d[1]:
                h, v = (c, d), (a, b)
            else:
                continue
            x, y = v[0][0], h[0][1]
            if min(h[0][0], h[1][0]) < x < max(h[0][0], h[1][0]) and min(v[0][1], v[1][1]) < y < max(v[0][1], v[1][1]):
                n += 1
    return n


# ------------------------------------------------------------------------------- emission

def field_angle(rot):
    """Field text angle that reads horizontally on a symbol rotated by rot (stored relative)."""
    return (360 - rot) % 360


class Emitter:
    def __init__(self, project, path, seed):
        self.project, self.path, self.seed, self.n = project, path, seed, 0

    def uid(self, key=None):
        self.n += 1
        return q(str(uuid.uuid5(NS, '%s/%s' % (self.seed, key if key else self.n))))

    def symbol(self, s):
        fx = []
        for name in ('Reference', 'Value'):
            x, y, just, hide = s.fields[name]
            eff = ['effects', font()]
            if just:
                eff.append(['justify', just])
            if hide:
                eff.append(['hide', 'yes'])
            fx.append(['property', q(name), q(s.ref if name == 'Reference' else s.value),
                       ['at', num(x), num(y), str(field_angle(s.rot))], eff])
        hid = ['effects', font(), ['hide', 'yes']]
        for name in ('Footprint', 'Datasheet', 'MPN', 'LCSC Part', 'BOM Note'):
            v = s.props.get(name, '~' if name == 'Datasheet' else ('' if name == 'Footprint' else None))
            if v is None or (v == '' and name not in ('Footprint',)):
                continue
            fx.append(['property', q(name), q(v), ['at', num(s.x), num(s.y), '0'], hid])
        out = ['symbol', ['lib_id', q(s.lib_id)], ['at', num(s.x), num(s.y), str(s.rot)], ['unit', '1'],
               ['exclude_from_sim', 'no'], ['in_bom', 'no' if (s.power or s.dnp) else 'yes'],
               ['on_board', 'no' if s.power else 'yes'], ['dnp', 'yes' if s.dnp else 'no'],
               ['uuid', self.uid('sym:' + s.ref)]] + fx
        for n in lib_pins(s.libsym):
            out.append(['pin', q(n), ['uuid', self.uid('pin:%s:%s' % (s.ref, n))]])
        out.append(['instances', ['project', q(self.project), ['path', q(self.path), ['reference', q(s.ref)],
                                                                 ['unit', '1']]]])
        return out

    def wire(self, a, b):
        return ['wire', ['pts', ['xy', num(a[0]), num(a[1])], ['xy', num(b[0]), num(b[1])]],
                ['stroke', ['width', '0'], ['type', 'default']], ['uuid', self.uid()]]

    def label(self, name, x, y, ang, glob):
        just = 'left' if ang in (0, 90) else 'right'
        if glob:
            return ['global_label', q(name), ['shape', 'bidirectional'], ['at', num(x), num(y), str(ang)],
                    ['fields_autoplaced', 'yes'], ['effects', font(), ['justify', just]], ['uuid', self.uid()],
                    self.ref_field(name, x, y, ang)]
        return ['label', q(name), ['at', num(x), num(y), str(ang)], ['effects', font(), ['justify', just, 'bottom']],
                ['uuid', self.uid()]]

    def ref_field(self, name, x, y, ang):
        """Inter-sheet ref just past the far end of the label shape, reading away from it."""
        d = tw(name) + REF_OFF
        dx, dy = {0: (d, 0), 180: (-d, 0), 90: (0, -d), 270: (0, d)}[ang]
        return ['property', '"Intersheetrefs"', '"${INTERSHEET_REFS}"',
                ['at', num(x + dx), num(y + dy), '90' if ang in (90, 270) else '0'],
                ['effects', font(), ['justify', 'left' if ang in (0, 90) else 'right'], ['hide', 'yes']]]

    def text(self, s, x, y, size):
        return ['text', q(s.replace('\n', '\\n')), ['exclude_from_sim', 'no'], ['at', num(x), num(y), '0'],
                ['effects', font(size), ['justify', 'left', 'top']], ['uuid', self.uid()]]

    def rect(self, r):
        return ['rectangle', ['start', num(r[0]), num(r[1])], ['end', num(r[2]), num(r[3])],
                ['stroke', ['width', '0'], ['type', 'dash']], ['fill', ['type', 'none']], ['uuid', self.uid()]]


def emit(blocks, project, path, seed, first_pwr=501):
    """Check and serialise blocks into sheet items (wires split at every tee, junctions added)."""
    syms = [s for b in blocks for s in b.syms]
    wires = [w for b in blocks for w in b.wires]
    labels = [l for b in blocks for l in b.labels]
    ncs = [p for b in blocks for p in b.ncs]
    check(syms, wires, labels, ncs)
    find, poi = connectivity(syms, wires, labels, ncs)
    npwr, nflg = first_pwr, 1
    for s in syms:
        if s.ref == '#PWR?':
            s.ref = '#PWR%04d' % npwr
            npwr += 1
        elif s.ref == '#FLG?':
            s.ref = '#FLG%03d' % (500 + nflg)
            nflg += 1
    split = []
    for a, b in wires:
        cuts = sorted([p for p in poi if p not in (a, b) and _on_seg(p, a, b)],
                      key=lambda p: abs(p[0] - a[0]) + abs(p[1] - a[1]))
        pts = [a] + cuts + [b]
        split += list(zip(pts, pts[1:]))
    deg = {}
    for a, b in split:
        for p in (a, b):
            deg[p] = deg.get(p, 0) + 1
    for s in syms:
        for p, _ in s.pins().values():
            if p in deg:
                deg[p] += 1
    E = Emitter(project, path, seed)
    items = []
    for b in blocks:
        if b.frame:
            items.append(E.rect(b.frame))
            items.append(E.text(b.title, b.frame[0] + 1.27, b.frame[1] + 1.27, 2.0))
    items += [E.symbol(s) for s in syms]
    items += [E.wire(a, b) for a, b in split]
    items += [['junction', ['at', num(p[0]), num(p[1])], ['diameter', '0'], ['color', '0', '0', '0', '0'],
               ['uuid', E.uid()]] for p in sorted(deg) if deg[p] >= 3]
    items += [['no_connect', ['at', num(x), num(y)], ['uuid', E.uid()]] for x, y in ncs]
    items += [E.label(*l) for l in labels]
    items += [E.text(s, x, y, size) for b in blocks for s, x, y, size in b.texts]
    return items, crossings(split, find)
