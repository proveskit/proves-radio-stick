"""Footprint positions from a .kicad_pcb, in kicad-cli `pcb export pos --format csv --units mm` form."""
import csv, sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from sexp import parse, find, get, unq

def footprints(path):
    pcb = parse(open(path).read())
    out = []
    for fp in find(pcb, 'footprint'):
        at = get(fp, 'at'); layer = unq(get(fp, 'layer')[1])
        props = {unq(p[1]): unq(p[2]) for p in find(fp, 'property')}
        attr = get(fp, 'attr') or []
        out.append(dict(Ref=props.get('Reference'), Val=props.get('Value'),
                        Package=unq(fp[1]).split(':')[-1], PosX=float(at[1]), PosY=-float(at[2]),
                        Rot=float(at[3]) if len(at) > 3 else 0.0,
                        Side='top' if layer == 'F.Cu' else 'bottom', attr=attr[1:], fp=fp))
    return out

if __name__ == '__main__':
    w = csv.writer(sys.stdout)
    for r in footprints(sys.argv[1]):
        w.writerow([r['Ref'], r['Val'], r['Package'], r['PosX'], r['PosY'], r['Rot'], r['Side'], ' '.join(r['attr'])])
