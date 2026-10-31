#!/usr/bin/env python3
"""Compare two kicadxml netlists: components (value, footprint, fields) and connectivity.

Connectivity is compared by net name -> set of (ref, pin). Nets KiCad names after an
unconnected pin ("unconnected-(...)") are compared by their pins only, so a pin-name
change does not show up as a rename.

Usage: python3 netlist_diff.py OLD.xml NEW.xml   exit 1 when they differ
"""
import sys
import xml.etree.ElementTree as ET


def load(path):
    root = ET.parse(path).getroot()
    comps = {}
    for c in root.iter('comp'):
        f = {'value': c.findtext('value') or '', 'footprint': c.findtext('footprint') or ''}
        for p in c.iter('field'):
            f[p.get('name')] = p.text or ''
        for p in c.iter('property'):
            if p.get('name') == 'dnp':
                f['dnp'] = 'yes'
        comps[c.get('ref')] = f
    nets, floating = {}, set()
    for n in root.iter('net'):
        pins = frozenset((x.get('ref'), x.get('pin')) for x in n.iter('node'))
        name = n.get('name')
        if name.startswith('unconnected-('):
            floating |= pins
        else:
            nets[name] = pins
    return comps, nets, floating


def main(old, new):
    oc, on, of = load(old)
    nc, nn, nf = load(new)
    out = []
    for ref in sorted(set(oc) | set(nc)):
        if ref not in nc:
            out.append('component removed %s' % ref)
        elif ref not in oc:
            out.append('component added   %s %s' % (ref, nc[ref]))
        else:
            for k in sorted(set(oc[ref]) | set(nc[ref])):
                a, b = oc[ref].get(k), nc[ref].get(k)
                if a != b:
                    out.append('field   %-6s %-12s %r -> %r' % (ref, k, a, b))
    for name in sorted(set(on) | set(nn)):
        a, b = on.get(name, frozenset()), nn.get(name, frozenset())
        if a != b:
            gone = sorted('%s.%s' % p for p in a - b)
            new_ = sorted('%s.%s' % p for p in b - a)
            out.append('net     %-24s -%s +%s' % (name, gone, new_))
    for p in sorted(of ^ nf):
        out.append('unconnected pin %s.%s %s' % (p[0], p[1], 'gone' if p in of else 'new'))
    print('\n'.join(out) if out else 'netlists match')
    return 1 if out else 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:3]))
