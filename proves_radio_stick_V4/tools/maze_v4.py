#!/usr/bin/env python3
"""V4 maze router: maze_v3 with the RF section's rules (route_v4.py close drives it).

Differences from maze_v3: other-net RF copper is kept 0.55 mm away (the pour
keep-back plus margin), F.Cu steps inside the RF section cost 3x so digital and
detector lines take B.Cu (review R22), vias are 0.46/0.2, and the board is V4's.
A connection whose end already carries a hand-routed escape starts from that
escape's via, and the nets in FIRST are routed before the rest.

Close single connections the autorouter leaves open with a small grid maze router.

  python3 maze_v3.py <net> <x0> <y0> <F|B|*> <x1> <y1> <F|B|*> [width] [--ignore NET] [--dry]
  python3 maze_v3.py --from-drc <drc.json>   close every unconnected pad/track pair DRC lists

Searches a 0.1 mm grid on F.Cu and B.Cu (vias allowed) around the two points,
keeping the netclass clearance from every other net's tracks, vias and pads,
then adds the path to ../proves_radio_stick_V3.kicad_pcb and refills zones.
'*' means the endpoint is a through-hole pad and either layer will do.
"""
import heapq, math, os, sys
import pcbnew
import v4_zones

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, '..', 'proves_radio_stick_V4.kicad_pcb')
RF_CLR = 0.55
RF_SECTION = (151.0, 84.0, 212.6, 118.0)
F_COST = 3.0
CLASS_CLR = {'RF': RF_CLR, 'PWR5V': 0.21, 'PWR5V_PA': 0.21}
EDGE_CLR = 0.25
NO_B = v4_zones.PA_SQUARE           # PA thermal square: no B.Cu tracks (R14)
MM = 1e6
G = 0.1                      # grid pitch, mm
CLR = 0.16                   # clearance kept to other nets, mm (rule is 0.15)
VIA_D, VIA_DRILL = 0.46, 0.2           # the hand-route via; 0.6/0.3 does not fit the U1/U501 fans
HOLE2HOLE = 0.5
LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)

def P(x, y): return pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))

PLANES = {'GND': pcbnew.In1_Cu, '+3V3': pcbnew.In3_Cu}
# Wider than the netclass: VR_PA per review R4, SIMO switch nodes, PA bias feed.
WIDTH = {'/RF/LR_VR_PA': 0.4, '/RF/LR_LXA': 0.3, '/RF/LR_LXB': 0.3, '/RF/PA_VCC': 0.4,
         '/RF/LR_VDCC': 0.4, '/RF/LR_VPAX': 0.4}
# LR-11: the SIMO outputs run on In2 (its GND fill refills round them) instead of long thin
# B.Cu, and keep 1 mm from the 32 MHz reference on F.Cu.
NET_LAYERS = {'/RF/LR_VDCC': (pcbnew.F_Cu, pcbnew.In2_Cu), '/RF/LR_VPAX': (pcbnew.F_Cu, pcbnew.In2_Cu)}
QUIET = {'/RF/TCXO_OUT': 1.0, '/RF/LR_XTA': 1.0}
# LR2-01: a signal that falls back to In2 stays out of In2 (tracks and vias) under the LR2021, its
# TCXO and the MCU crystals, courtyard + 1 mm, unless it ends there. The crystal box is also a
# KiCad rule area (v4_zones.py), so DRC holds every other route to it.
IN2_AVOID = ('U501', 'Y501', 'Y101', 'Y102')
FALLBACK = set()

def in2_avoid(b, ends):
    boxes = []
    for ref in IN2_AVOID:
        f = b.FindFootprintByReference(ref)
        c = f.GetCourtyard(pcbnew.F_CrtYd if f.GetLayer() == pcbnew.F_Cu else pcbnew.B_CrtYd).BBox()
        box = (c.GetLeft() / MM - 1, c.GetTop() / MM - 1, c.GetRight() / MM + 1, c.GetBottom() / MM + 1)
        if not any(box[0] <= x <= box[2] and box[1] <= y <= box[3] for x, y in ends):
            boxes.append(box)
    return boxes

def route(b, net, a, z, width, ignore=()):
    """Path from a to z, or from a to a via onto net's plane when z is None."""
    to_plane = z is None
    layers = NET_LAYERS.get(net, LAYERS)
    if to_plane:
        z = (a[0], a[1], '*')
    (ax, ay, al), (zx, zy, zl) = a, z
    m = 5 if to_plane else 3          # search margin around the end points, mm
    G = 0.05 if max(abs(ax - zx), abs(ay - zy)) < 6 or net in FIRST else 0.1   # fine grid for short hops
    x0, x1 = round((min(ax, zx) - m) / 0.05) * 0.05, max(ax, zx) + m
    y0, y1 = round((min(ay, zy) - m) / 0.05) * 0.05, max(ay, zy) + m
    if not to_plane:
        # The board is 33 mm tall: search its full height, so a run can detour round
        # the B.Cu PA_VCC wall (x 194.2) and the F.Cu RF loop (y 94.5 to 108).
        bb = b.GetBoardEdgesBoundingBox()
        y0, y1 = round(bb.GetTop() / MM / 0.05) * 0.05, bb.GetBottom() / MM
    box = pcbnew.BOX2I(P(x0 - 2, y0 - 2), P(x1 - x0 + 4, y1 - y0 + 4))
    others = []
    for t in b.GetTracks():
        if t.GetNetname() not in (net,) + tuple(ignore) and t.GetBoundingBox().Intersects(box):
            others.append(t)
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() != net and p.GetBoundingBox().Intersects(box):
                others.append(p)
    near_items = [t for t in b.GetTracks() if t.GetBoundingBox().Intersects(box)] + \
        [p for f in b.GetFootprints() for p in f.Pads() if p.GetBoundingBox().Intersects(box)]
    # Hole spacing applies to every net; SMD pads of every net keep vias out (no via-in-pad).
    holes = [(t.GetX() / MM, t.GetY() / MM, t.GetDrill() / MM) for t in near_items if t.Type() == pcbnew.PCB_VIA_T]
    holes += [(p.GetX() / MM, p.GetY() / MM, p.GetDrillSize().x / MM) for p in near_items
              if p.Type() == pcbnew.PCB_PAD_T and p.GetDrillSize().x > 0]
    smd = [p for p in near_items if p.Type() == pcbnew.PCB_PAD_T and p.GetDrillSize().x == 0]
    edge = b.GetBoardEdgesBoundingBox()

    # Spatial index: 1 mm buckets of (item, layers, expanded bbox, extra clearance).
    ex0, ey0 = edge.GetLeft() / MM, edge.GetTop() / MM
    ex1, ey1 = edge.GetRight() / MM, edge.GetBottom() / MM
    cu = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu)
    grid = {}
    own = CLASS_CLR.get(b.FindNet(net).GetNetClassName(), CLR)
    pad = 1.0                       # largest r + extra used below
    for o in others:
        extra = max(CLASS_CLR.get(o.GetNetClassName(), CLR), own) - CLR
        if net in NET_LAYERS and o.GetNetname() in QUIET:
            extra = QUIET[o.GetNetname()] - CLR
        bb = o.GetBoundingBox()
        bx0, by0 = bb.GetLeft() / MM - pad - extra, bb.GetTop() / MM - pad - extra
        bx1, by1 = bb.GetRight() / MM + pad + extra, bb.GetBottom() / MM + pad + extra
        entry = (o, {l for l in cu if o.IsOnLayer(l)}, extra)
        for gi in range(int(math.floor(bx0)), int(math.floor(bx1)) + 1):
            for gj in range(int(math.floor(by0)), int(math.floor(by1)) + 1):
                grid.setdefault((gi, gj), []).append(entry)

    keepouts = [zn for zn in list(b.Zones()) + [zn for f in b.GetFootprints() for zn in f.Zones()]
                if zn.GetIsRuleArea() and (zn.GetDoNotAllowTracks() or zn.GetDoNotAllowVias())]

    def kept_out(x, y, layer, r, vias):
        pt = P(x, y)
        return any(zn.IsOnLayer(layer) and (zn.GetDoNotAllowVias() if vias else zn.GetDoNotAllowTracks())
                   and zn.Outline().Collide(pt, int(r * MM)) for zn in keepouts)

    avoid = in2_avoid(b, (a[:2], z[:2])) if net in FALLBACK else []
    def in_avoid(x, y, r):
        return any(bx0 - r < x < bx1 + r and by0 - r < y < by1 + r for bx0, by0, bx1, by1 in avoid)

    def hit(x, y, layer, r, vias=False):
        if kept_out(x, y, layer, r, vias):
            return True
        if (layer == pcbnew.In2_Cu or vias) and in_avoid(x, y, r):
            return True
        m = r + EDGE_CLR - CLR
        if not (ex0 + m < x < ex1 - m and ey0 + m < y < ey1 - m):
            return True
        if layer == pcbnew.B_Cu and NO_B[0] - r < x < NO_B[2] + r and NO_B[1] - r < y < NO_B[3] + r:
            return True
        if vias and net != 'GND' and any(wx0 - r < x < wx1 + r and wy0 - r < y < wy1 + r
                                         for wx0, wy0, wx1, wy1 in v4_zones.GND_VIA_ONLY):
            return True
        pt = P(x, y)
        for o, layers, extra in grid.get((int(math.floor(x)), int(math.floor(y))), ()):
            if layer in layers and o.HitTest(pt, int((r + extra) * MM)):
                return True
        return False

    nx, ny = int((x1 - x0) / G) + 1, int((y1 - y0) / G) + 1
    free = {}
    def track_ok(i, j, li):
        k = (i, j, li)
        if k not in free:
            free[k] = not hit(x0 + i * G, y0 + j * G, layers[li], width / 2 + CLR)
        return free[k]
    vfree = {}
    def via_ok(i, j):
        if (i, j) not in vfree:
            x, y = x0 + i * G, y0 + j * G
            vfree[(i, j)] = all(not hit(x, y, l, VIA_D / 2 + CLR, True) for l in
                                (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu)) and \
                all(math.hypot(x - hx, y - hy) >= (VIA_DRILL + hd) / 2 + HOLE2HOLE for hx, hy, hd in holes) and \
                not any(p.HitTest(P(x, y), int(VIA_D / 2 * MM)) for p in smd)
        return vfree[(i, j)]

    plane = [zn for zn in b.Zones() if to_plane and zn.GetNetname() == net and zn.GetLayer() == PLANES[net]]
    def on_plane(i, j):
        x, y = x0 + i * G, y0 + j * G
        return any(zn.HitTestFilledArea(zn.GetLayer(), P(x + dx, y + dy)) for zn in plane
                   for dx, dy in ((0, 0), (0.5, 0), (-0.5, 0), (0, 0.5), (0, -0.5)))

    def cell(x, y): return int(round((x - x0) / G)), int(round((y - y0) / G))
    si, sj = cell(ax, ay); gi, gj = cell(zx, zy)
    side = {'F': pcbnew.F_Cu, 'B': pcbnew.B_Cu}
    on = lambda c: list(range(len(layers))) if c == '*' else [k for k, l in enumerate(layers) if l == side[c]]
    starts, goals = on(al), set(on(zl))
    # Cells inside the end pads themselves skip the clearance test (the pad is ours).
    def end_pad(x, y):
        return [p for f in b.GetFootprints() for p in f.Pads()
                if p.GetNetname() == net and p.HitTest(P(x, y), 0)]
    pads_a, pads_z = end_pad(ax, ay), end_pad(zx, zy)
    def in_pads(pads, i, j):
        pt = P(x0 + i * G, y0 + j * G)
        return any(p.HitTest(pt, 0) for p in pads)
    def near(i, j, ci, cj):
        pads = pads_a if (ci, cj) == (si, sj) else pads_z
        if pads:
            return in_pads(pads, i, j)
        return abs(i - ci) <= 1 and abs(j - cj) <= 1     # a track end: just the end cell
    h = (lambda i, j: 0.0) if to_plane else (lambda i, j: math.hypot(i - gi, j - gj))
    pq = [(h(si, sj), 0.0, si, sj, l) for l in starts]
    prev = {(si, sj, l): None for l in starts}
    cost = {(si, sj, l): 0.0 for l in starts}
    steps = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.42), (1, -1, 1.42), (-1, 1, 1.42), (-1, -1, 1.42)]
    end = None
    while pq:
        _, c, i, j, l = heapq.heappop(pq)
        if to_plane:
            if not (al != '*' and near(i, j, si, sj)) and via_ok(i, j) and on_plane(i, j):
                end = (i, j, l)
                break
        elif (i, j) == (gi, gj) and l in goals:
            end = (i, j, l)
            break
        if c > cost[(i, j, l)]:
            continue
        fx = x0 + i * G
        fy = y0 + j * G
        k = F_COST if l == 0 and net not in PLANES and RF_SECTION[0] <= fx <= RF_SECTION[2] and \
            RF_SECTION[1] <= fy <= RF_SECTION[3] else 1.0
        nbrs = [(i + di, j + dj, l, w * k) for di, dj, w in steps]
        nbrs += [(i, j, nl, 12.0) for nl in range(len(layers)) if nl != l]
        for ni, nj, nl, w in nbrs:
            if not (0 <= ni < nx and 0 <= nj < ny):
                continue
            if nl != l:
                # No via inside an SMD end pad (only through-hole ends, '*', may take one).
                if not via_ok(i, j) or (near(i, j, si, sj) and al != '*') or (near(i, j, gi, gj) and zl != '*'):
                    continue
            elif not (near(ni, nj, si, sj) or near(ni, nj, gi, gj) or track_ok(ni, nj, nl)):
                continue
            nc = c + w
            if nc < cost.get((ni, nj, nl), 1e18):
                cost[(ni, nj, nl)] = nc
                prev[(ni, nj, nl)] = (i, j, l)
                heapq.heappush(pq, (nc + h(ni, nj), nc, ni, nj, nl))
    if end is None:
        return None
    path = []
    k = end
    while k is not None:
        path.append(k)
        k = prev[k]
    path.reverse()
    pts = [(x0 + i * G, y0 + j * G, l) for i, j, l in path]
    if to_plane:
        x, y, l = pts[-1]
        pts.append((x, y, (l + 1) % len(layers)))     # the via onto the plane
    return pts

def commit(b, net, path, width, made=None):
    ni = b.FindNet(net)
    layers = NET_LAYERS.get(net, LAYERS)
    made = [] if made is None else made
    # Collapse runs that keep the same direction and layer into single segments.
    pts = [path[0]]
    for k in range(1, len(path) - 1):
        (xa, ya, la), (xb, yb, lb), (xc, yc, lc) = pts[-1], path[k], path[k + 1]
        same_dir = la == lb == lc and abs((xb - xa) * (yc - yb) - (yb - ya) * (xc - xb)) < 1e-9
        if not same_dir:
            pts.append(path[k])
    pts.append(path[-1])
    for (xa, ya, la), (xb, yb, lb) in zip(pts, pts[1:]):
        if la != lb:
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(P(xa, ya)); v.SetWidth(int(VIA_D * MM)); v.SetDrill(int(VIA_DRILL * MM))
            v.SetNet(ni); b.Add(v); made.append(v)
        elif (xa, ya) != (xb, yb):
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(P(xa, ya)); t.SetEnd(P(xb, yb)); t.SetWidth(int(width * MM))
            t.SetLayer(layers[la]); t.SetNet(ni); b.Add(t); made.append(t)
    return pts

def end_of(item):
    """(x, y, layer) for a DRC unconnected item, or None for zones."""
    d = item['description']
    if d.startswith('Zone'):
        return None
    x, y = item['pos']['x'], item['pos']['y']
    if d.startswith('PTH pad') or d.startswith('Via'):
        return x, y, '*'
    if ' on F.Cu' in d:
        return x, y, 'F'
    if ' on B.Cu' in d:
        return x, y, 'B'
    return None

def drop_dangling(b, drc_path):
    """Delete the tracks and vias DRC calls dangling (left over from rip-ups)."""
    import json
    stale = {i['uuid'] for v in json.load(open(drc_path))['violations']
             if v['type'] in ('track_dangling', 'via_dangling') for i in v['items']}
    for t in list(b.GetTracks()):
        if t.m_Uuid.AsString() in stale:
            b.Delete(t)
    return len(stale)

RIP, TRIES = 1.5, 2      # rip-up radius round a failed connection's ends (grows per try), tries

# Long runs that need the free channels before the short hops take them.
FIRST = ('/RF/LR_VR_PA', 'SPI1_MISO', 'SPI1_SCK', 'SPI1_CS0', 'SPI1_MOSI', 'RF1_IO2', 'RF_PWR_EN', '/RF/LNA_SD',
         '/RF/SW_CTRL', 'RF1_IO0', '/RF/LR_VDCC', '/RF/LR_VPAX', 'RF_FWD_DET', 'RF_REF_DET', 'VBUS', 'PA_TEMP')

def escape_ends(b, net, e):
    """e plus every via and track end joined to it by copper of net (a hand-routed escape)."""
    if not e:
        return []
    ends = [e]
    pads = [p for f in b.GetFootprints() for p in f.Pads()
            if p.GetNetname() == net and p.HitTest(P(e[0], e[1]), 0)]
    tracks = [t for t in b.GetTracks() if t.GetNetname() == net]
    pts = {(round(e[0], 3), round(e[1], 3))}
    def touches(q):
        return (round(q.x / MM, 3), round(q.y / MM, 3)) in pts or any(p.HitTest(q, 0) for p in pads)
    grew = True
    while grew:
        grew = False
        for t in list(tracks):
            ps = [t.GetPosition()] if t.Type() == pcbnew.PCB_VIA_T else [t.GetStart(), t.GetEnd()]
            if any(touches(q) for q in ps):
                tracks.remove(t)
                grew = True
                for q in ps:
                    pts.add((round(q.x / MM, 3), round(q.y / MM, 3)))
                    if t.Type() == pcbnew.PCB_VIA_T:
                        ends.append((q.x / MM, q.y / MM, '*'))
                    else:
                        ends.append((q.x / MM, q.y / MM, 'F' if t.GetLayer() == pcbnew.F_Cu else 'B'))
    return ends

def close_from_drc(path):
    import json
    sys.stdout.reconfigure(line_buffering=True)
    b = pcbnew.LoadBoard(PCB)
    print('dropped dangling', drop_dangling(b, path))
    b.BuildConnectivity()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())     # plane ties test the In1/In3 fill
    widths = {nc: b.GetDesignSettings().m_NetSettings.GetNetClassByName(nc).GetTrackWidth() / MM
              for nc in ('Default', 'PWR3V3', 'PWR5V', 'USB', 'PWR5V_PA')}
    jobs = []
    for u in json.load(open(path))['unconnected_items']:
        a, z = (end_of(i) for i in u['items'])
        net = u['items'][0]['description'].split('[')[1].split(']')[0]
        if net not in PLANES and a and z:
            # Start from the hand escapes' far ends, the pair closest together.
            ends = lambda e: [x for x in escape_ends(b, net, e) if net not in NET_LAYERS or x[2] != 'B'
                              or pcbnew.B_Cu in NET_LAYERS[net]] or [e]
            a, z = min(((p, q) for p in ends(a) for q in ends(z)),
                       key=lambda pq: ((pq[0][2] != '*') + (pq[1][2] != '*'),
                                      math.hypot(pq[0][0] - pq[1][0], pq[0][1] - pq[1][1])))
        d = math.hypot(a[0] - z[0], a[1] - z[1]) if a and z else 0
        jobs.append((net in PLANES, FIRST.index(net) if net in FIRST else len(FIRST), d, net, a, z))
    # FIRST nets, then signals shortest first; plane nets last, each pad tied to its own plane via.
    # A signal that finds no path rips up the signals this run placed within RIP mm of its
    # ends, routes first, and requeues them (rip-up and reroute, at most TRIES per connection).
    done_ties = set()
    queue = sorted(jobs, key=lambda j: j[:3])
    placed = {}
    tries, ripped = {}, {}     # failed attempts per connection, times each was ripped up
    while queue:
        job = queue.pop(0)
        plane, _, _, net, a, z = job
        nc = b.FindNet(net).GetNetClassName()
        w = WIDTH.get(net, widths.get(nc, 0.2))
        if plane:
            found = True
            for e in (a, z):
                if not e or e[2] == '*' or (net, e[:2]) in done_ties:
                    continue
                f = route(b, net, e, None, w)
                if f:
                    commit(b, net, f, w)
                    done_ties.add((net, e[:2]))
                found = found and bool(f)
            print(net, 'tied' if found else 'NO TIE', a, z)
            continue
        if not a or not z:
            print('skip', net, '(zone)')
            continue
        found = route(b, net, a, z, w)
        if found:
            placed[job] = []
            commit(b, net, found, w, placed[job])
            print(net, 'closed', a, z)
            continue
        tries[job] = tries.get(job, 0) + 1
        rip = RIP * tries[job]
        victims = [j for j, items in placed.items() if j[3] != net and ripped.get(j, 0) < TRIES and any(
            any(it.HitTest(P(e[0], e[1]), int(rip * MM)) for e in (a, z)) for it in items)]
        if tries[job] > TRIES or not victims:
            # Last resort for a signal the outer layers cannot take: In2 as a third layer (inside
            # its GND fill, which refills round it), as the SIMO outputs use it.
            NET_LAYERS[net] = (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In2_Cu)
            FALLBACK.add(net)
            found = route(b, net, a, z, w)
            FALLBACK.discard(net)
            if found:
                placed[job] = []
                commit(b, net, found, w, placed[job])
                print(net, 'closed on In2', a, z, flush=True)
            else:
                del NET_LAYERS[net]
                print(net, 'NO PATH', a, z, flush=True)
            continue
        for j in victims:
            ripped[j] = ripped.get(j, 0) + 1
            for it in placed.pop(j):
                b.Remove(it)
        print(net, 'rip-up', sorted({j[3] for j in victims}), flush=True)
        queue = [job] + sorted(victims, key=lambda j: j[:3]) + queue
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(PCB, b)

if __name__ == '__main__':
    if sys.argv[1] == '--from-drc':
        close_from_drc(sys.argv[2])
        sys.exit(0)
    args = sys.argv[1:]
    dry = '--dry' in args
    if '--in2' in args:
        NET_LAYERS[args[0]] = (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In2_Cu)
        args.remove('--in2')
    ignore = [args[k + 1] for k, v in enumerate(args) if v == '--ignore']
    args = [v for k, v in enumerate(args) if v not in ('--dry', '--ignore') and (k == 0 or args[k - 1] != '--ignore')]
    net = args[0]
    a = (float(args[1]), float(args[2]), args[3])
    z = (float(args[4]), float(args[5]), args[6])
    width = float(args[7]) if len(args) > 7 else 0.2
    b = pcbnew.LoadBoard(PCB)
    path = route(b, net, a, z, width, ignore)
    if not path:
        sys.exit('no path for %s' % net)
    pts = commit(b, net, path, width)
    print(net, 'path', [(round(x, 2), round(y, 2), 'FBI'[l]) for x, y, l in pts])
    if dry:
        sys.exit(0)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(PCB, b)
