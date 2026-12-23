"""Simple 2-layer grid A* autorouter with rip-up, for KiCad pcbnew."""
import heapq, math, sys, time
import numpy as np
from scipy.ndimage import distance_transform_edt
import pcbnew

G = 0.2           # grid (mm)
CLR = 0.25        # clearance (mm)
MARGIN = 0.16     # discretisation margin (mm)
VIA_D, VIA_DRILL = 0.8, 0.4
HOLE_GAP = 0.3    # minimum hole-to-hole gap, also inside one net (mm)
VIA_COST = 6.0
LAYER_COST = [1.0, 1.0]
TURN = 0.5
WRONGDIR = 0.25
HW_SIG = 0.15     # half width for a 0.3 mm track
POWER = {'+12V_IN': 0.3, 'VBAT': 0.3, '5V_DCDC': 0.3, '+5V': 0.3, 'GND': 0.3, 'ST1': 0.25, 'COIL_N': 0.25}
EDGE_CLR = 0.5
SQ2 = math.sqrt(2)
DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]


class Router:
    def __init__(self, board, keepouts=()):
        self.b = board
        bb = board.GetBoardEdgesBoundingBox()
        self.W = pcbnew.ToMM(bb.GetWidth()); self.H = pcbnew.ToMM(bb.GetHeight())
        self.nx = int(round(self.W / G)) + 1; self.ny = int(round(self.H / G)) + 1
        self.cu = np.full((2, self.ny, self.nx), -1, np.int32)      # copper: net id, -2 = keep-out copper (NPTH)
        self.static_block = np.zeros((2, self.ny, self.nx), bool)  # track-centreline keep-out (edge, antenna)
        self.nets = {}; self.netname = {}
        self.pads = {}           # net -> list of (cells mask indices, center, layers)
        self.tracks = {}         # net -> list of (layer, [(x,y)...], hw)
        self.vias = {}           # net -> list of (x,y)
        self.trackmask = {}      # net -> bool mask (2,ny,nx)
        self.holes = []          # pad holes: (x, y, radius)
        yy, xx = np.mgrid[0:self.ny, 0:self.nx]
        self.X = xx * G; self.Y = yy * G
        # edge
        for l in range(2):
            pass
        self.edge_dist = np.minimum.reduce([self.X, self.Y, self.W - self.X, self.H - self.Y])
        ko = np.zeros((self.ny, self.nx), bool)
        for (x0, y0, x1, y1) in keepouts:
            ko |= (self.X >= x0) & (self.X <= x1) & (self.Y >= y0) & (self.Y <= y1)
        self.ko_dist = distance_transform_edt(~ko) * G if ko.any() else np.full((self.ny, self.nx), 1e9)
        self._load_pads()

    def nid(self, name):
        if name not in self.nets:
            i = len(self.nets); self.nets[name] = i; self.netname[i] = name
        return self.nets[name]

    def _load_pads(self):
        for fp in self.b.GetFootprints():
            for p in fp.Pads():
                name = p.GetNetname()
                pos = p.GetPosition(); cx, cy = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
                lays = []
                if p.IsOnLayer(pcbnew.F_Cu): lays.append(0)
                if p.IsOnLayer(pcbnew.B_Cu): lays.append(1)
                if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    r = pcbnew.ToMM(p.GetDrillSize().x) / 2
                    m = (self.X - cx) ** 2 + (self.Y - cy) ** 2 <= r * r
                    self.cu[:, m] = -2
                    continue
                if p.GetDrillSize().x > 0:
                    self.holes.append((cx, cy, pcbnew.ToMM(max(p.GetDrillSize().x, p.GetDrillSize().y)) / 2))
                poly = p.GetEffectivePolygon()
                bb = poly.BBox()
                x0, y0 = pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY())
                x1, y1 = pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())
                ix0, ix1 = max(0, int(x0 / G) - 1), min(self.nx - 1, int(x1 / G) + 2)
                iy0, iy1 = max(0, int(y0 / G) - 1), min(self.ny - 1, int(y1 / G) + 2)
                cells = []
                for iy in range(iy0, iy1 + 1):
                    for ix in range(ix0, ix1 + 1):
                        if poly.Contains(pcbnew.VECTOR2I(pcbnew.FromMM(ix * G), pcbnew.FromMM(iy * G))):
                            cells.append((iy, ix))
                if not cells:
                    cells = [(int(round(cy / G)), int(round(cx / G)))]
                if not name:
                    nid = -3   # unconnected pad: obstacle for other nets
                else:
                    nid = self.nid(name)
                for l in lays:
                    for (iy, ix) in cells:
                        self.cu[l, iy, ix] = nid
                if name:
                    self.pads.setdefault(nid, []).append((cells, (cx, cy), lays, fp.GetReference() + '-' + p.GetNumber()))

    # ---------- masks ----------
    def free_mask(self, nid, hw):
        """where the centreline of a track of net nid may go (2,ny,nx)"""
        need = hw + CLR + MARGIN
        out = np.zeros(self.cu.shape, bool)
        for l in range(2):
            other = (self.cu[l] != -1) & (self.cu[l] != nid)
            d = distance_transform_edt(~other) * G
            out[l] = d >= need
        out &= (self.ko_dist >= hw + MARGIN + 0.05)[None]
        out &= (self.edge_dist >= hw + EDGE_CLR)[None]
        return out

    def via_mask(self, nid):
        need = VIA_D / 2 + CLR + MARGIN
        ok = np.ones(self.cu.shape[1:], bool)
        for l in range(2):
            other = (self.cu[l] != -1) & (self.cu[l] != nid)
            ok &= distance_transform_edt(~other) * G >= need
            ok &= self.cu[l] != nid  # do not place a via on a pad/existing track (simplification)
        ok &= self.ko_dist >= VIA_D / 2 + MARGIN + 0.05
        ok &= self.edge_dist >= VIA_D / 2 + EDGE_CLR
        holes = self.holes + [(x, y, VIA_DRILL / 2) for vs in self.vias.values() for x, y in vs]
        for x, y, r in holes:
            d = VIA_DRILL / 2 + r + HOLE_GAP; n = int(d / G) + 1
            ix, iy = int(round(x / G)), int(round(y / G))
            w = np.s_[max(0, iy - n):iy + n + 1, max(0, ix - n):ix + n + 1]
            ok[w] &= (self.X[w] - x) ** 2 + (self.Y[w] - y) ** 2 >= d * d
        return ok

    # ---------- A* ----------
    def astar(self, nid, hw, src_cells, tgt_cells, free, viaok, bbox=None):
        ny, nx = self.ny, self.nx
        N = ny * nx
        if bbox is not None:
            x0, y0, x1, y1 = bbox
            lim = np.zeros((ny, nx), bool)
            lim[max(0, y0):min(ny, y1 + 1), max(0, x0):min(nx, x1 + 1)] = True
            free = free & lim[None]
        freef = free.ravel()
        viaf = viaok.ravel()
        tgt = set(l * N + iy * nx + ix for (l, iy, ix) in tgt_cells)
        tl = [(l, iy, ix) for (l, iy, ix) in tgt_cells]
        txs = np.array([t[2] for t in tl]); tys = np.array([t[1] for t in tl])
        tminx, tmaxx, tminy, tmaxy = txs.min(), txs.max(), tys.min(), tys.max()

        def h(iy, ix):
            dx = 0 if tminx <= ix <= tmaxx else min(abs(ix - tminx), abs(ix - tmaxx))
            dy = 0 if tminy <= iy <= tmaxy else min(abs(iy - tminy), abs(iy - tmaxy))
            return max(dx, dy) + (SQ2 - 1) * min(dx, dy)

        gs = {}
        par = {}
        pdir = {}
        heap = []
        cnt = 0
        for (l, iy, ix) in src_cells:
            k = l * N + iy * nx + ix
            gs[k] = 0.0; par[k] = -1; pdir[k] = -1
            heapq.heappush(heap, (h(iy, ix), cnt, k)); cnt += 1
        closed = set()
        while heap:
            f, _, k = heapq.heappop(heap)
            if k in closed: continue
            closed.add(k)
            if k in tgt:
                path = []
                while k != -1:
                    path.append((k // N, (k % N) // nx, k % nx)); k = par[k]
                return path[::-1]
            l = k // N; r = k % N; iy = r // nx; ix = r % nx
            g0 = gs[k]; d0 = pdir[k]
            for di, (dx, dy) in enumerate(DIRS):
                jx, jy = ix + dx, iy + dy
                if jx < 0 or jy < 0 or jx >= nx or jy >= ny: continue
                j = l * N + jy * nx + jx
                if not freef[j] and j not in tgt: continue
                if dx and dy:
                    if not (freef[l * N + iy * nx + jx] and freef[l * N + jy * nx + ix]): continue
                    c = SQ2
                else:
                    c = 1.0
                    if (l == 0 and dy) or (l == 1 and dx): c += WRONGDIR
                if d0 >= 0 and d0 != di: c += TURN
                c *= LAYER_COST[l]
                ng = g0 + c
                if ng < gs.get(j, 1e18):
                    gs[j] = ng; par[j] = k; pdir[j] = di
                    heapq.heappush(heap, (ng + h(jy, jx), cnt, j)); cnt += 1
            # via
            if viaf[r]:
                j = (1 - l) * N + r
                if freef[j] or j in tgt:
                    ng = g0 + VIA_COST
                    if ng < gs.get(j, 1e18):
                        gs[j] = ng; par[j] = k; pdir[j] = -1
                        heapq.heappush(heap, (ng + h(iy, ix), cnt, j)); cnt += 1
        return None

    # ---------- geometry ----------
    def paint_seg(self, l, a, c, hw, nid, mask):
        (x0, y0), (x1, y1) = a, c
        pad = hw + G
        ix0 = max(0, int((min(x0, x1) - pad) / G)); ix1 = min(self.nx - 1, int((max(x0, x1) + pad) / G) + 1)
        iy0 = max(0, int((min(y0, y1) - pad) / G)); iy1 = min(self.ny - 1, int((max(y0, y1) + pad) / G) + 1)
        X = self.X[iy0:iy1 + 1, ix0:ix1 + 1]; Y = self.Y[iy0:iy1 + 1, ix0:ix1 + 1]
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        if L2 == 0:
            d2 = (X - x0) ** 2 + (Y - y0) ** 2
        else:
            t = np.clip(((X - x0) * dx + (Y - y0) * dy) / L2, 0, 1)
            d2 = (X - x0 - t * dx) ** 2 + (Y - y0 - t * dy) ** 2
        m = d2 <= hw * hw + 1e-9
        sub = self.cu[l, iy0:iy1 + 1, ix0:ix1 + 1]
        sub[m & (sub == -1)] = nid
        mask[l, iy0:iy1 + 1, ix0:ix1 + 1] |= m

    def path_to_geom(self, path):
        """-> list of (layer, [pts]) and via points"""
        runs = []; vias = []
        cur = [path[0]]
        for p in path[1:]:
            if p[0] != cur[-1][0]:
                runs.append(cur); vias.append((p[2] * G, p[1] * G)); cur = [p]
            else:
                cur.append(p)
        runs.append(cur)
        out = []
        for run in runs:
            pts = [(run[0][2], run[0][1])]
            for i in range(1, len(run) - 1):
                a = (run[i][2] - run[i - 1][2], run[i][1] - run[i - 1][1])
                c = (run[i + 1][2] - run[i][2], run[i + 1][1] - run[i][1])
                if a != c: pts.append((run[i][2], run[i][1]))
            if len(run) > 1: pts.append((run[-1][2], run[-1][1]))
            out.append((run[0][0], [(x * G, y * G) for x, y in pts]))
        return out, vias

    def commit(self, nid, hw, path):
        runs, vias = self.path_to_geom(path)
        mask = self.trackmask.setdefault(nid, np.zeros(self.cu.shape, bool))
        for l, pts in runs:
            if len(pts) < 2: continue
            for a, c in zip(pts, pts[1:]):
                self.paint_seg(l, a, c, hw, nid, mask)
            self.tracks.setdefault(nid, []).append((l, pts, hw))
        for (x, y) in vias:
            for l in range(2):
                self.paint_seg(l, (x, y), (x, y), VIA_D / 2, nid, mask)
            self.vias.setdefault(nid, []).append((x, y))

    def ripup(self, nid):
        m = self.trackmask.pop(nid, None)
        if m is not None:
            self.cu[m & (self.cu == nid)] = -1
            for cells, c, lays, _ in self.pads[nid]:
                for l in lays:
                    for (iy, ix) in cells: self.cu[l, iy, ix] = nid
        self.tracks.pop(nid, None); self.vias.pop(nid, None)

    # ---------- net routing ----------
    def close_via(self, path):
        """second via of the first pair in this path whose holes are closer than HOLE_GAP, or None"""
        vias = self.path_to_geom(path)[1]
        for i, u in enumerate(vias):
            for v in vias[i + 1:]:
                if math.hypot(u[0] - v[0], u[1] - v[1]) < VIA_DRILL + HOLE_GAP - 1e-9: return v
        return None

    def route_net(self, nid, verbose=False):
        name = self.netname[nid]
        hw0 = POWER.get(name, HW_SIG)
        pads = self.pads[nid]
        if len(pads) < 2: return True
        connected = [0]
        remaining = list(range(1, len(pads)))
        tree_cells = [(l, iy, ix) for l in pads[0][2] for (iy, ix) in pads[0][0]]
        ok = True
        while remaining:
            # nearest missing pad
            def dist(i):
                cx, cy = pads[i][1]
                return min(math.hypot(cx - pads[j][1][0], cy - pads[j][1][1]) for j in connected)
            remaining.sort(key=dist)
            i = remaining[0]
            tgt_cells = [(l, iy, ix) for l in pads[i][2] for (iy, ix) in pads[i][0]]
            path = None
            for hw in ([hw0, HW_SIG] if hw0 != HW_SIG else [hw0]):
                free = self.free_mask(nid, hw)
                viaok = self.via_mask(nid)
                # existing tracks and pads of the own net are always free
                own = self.cu == nid
                free |= own
                xs = [c[2] for c in tree_cells + tgt_cells]; ys = [c[1] for c in tree_cells + tgt_cells]
                m = int(12 / G)
                bbox = (min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m)
                for _ in range(8):
                    path = self.astar(nid, hw, tree_cells, tgt_cells, free, viaok, bbox)
                    if path is None:
                        path = self.astar(nid, hw, tree_cells, tgt_cells, free, viaok, None)
                    close = self.close_via(path) if path else None
                    if close is None: break
                    # two vias of this path are too close: forbid the second one and try again
                    viaok &= (self.X - close[0]) ** 2 + (self.Y - close[1]) ** 2 > G * G
                    path = None
                if path: break
            if path is None:
                if verbose: print('  FAIL', name, pads[i][3])
                ok = False
                remaining.pop(0)
                self.failed.append((nid, i))
                continue
            self.commit(nid, hw, path)
            tree_cells += [(l, iy, ix) for (l, iy, ix) in path]
            tree_cells += tgt_cells
            connected.append(i); remaining.pop(0)
        return ok

    def blockers(self, nid, i_fail):
        """which nets' tracks are in the way: A* through foreign tracks, with a penalty"""
        pads = self.pads[nid]
        name = self.netname[nid]
        hw = HW_SIG
        # temporarily: only pads and static obstacles
        save = self.cu.copy()
        for k, m in self.trackmask.items():
            if k != nid: self.cu[m & (self.cu == k)] = -1
        free = self.free_mask(nid, hw) | (self.cu == nid)
        viaok = self.via_mask(nid)
        self.cu = save
        src = [(l, iy, ix) for l in pads[0][2] for (iy, ix) in pads[0][0]]
        own = self.cu == nid
        src += [(l, iy, ix) for l, iy, ix in zip(*np.nonzero(own))]
        tgt = [(l, iy, ix) for l in pads[i_fail][2] for (iy, ix) in pads[i_fail][0]]
        path = self.astar(nid, hw, src, tgt, free, viaok, None)
        if not path: return set()
        hit = set()
        need = int(math.ceil((hw + CLR + MARGIN + 0.3) / G))
        for (l, iy, ix) in path:
            sub = self.cu[l, max(0, iy - need):iy + need + 1, max(0, ix - need):ix + need + 1]
            for v in np.unique(sub):
                if v >= 0 and v != nid and v in self.trackmask: hit.add(int(v))
        return hit

    def run(self, order, max_iter=12, verbose=True):
        queue = list(order)
        rip_count = {}
        for it in range(max_iter):
            self.failed = []
            for nid in queue:
                self.route_net(nid, verbose)
            if not self.failed:
                return True
            if verbose: print(f'iter {it}: {len(self.failed)} missing connections')
            # rip-up
            failed_nets = list(dict.fromkeys(n for n, _ in self.failed))
            torip = set()
            for n, i in self.failed:
                torip |= self.blockers(n, i)
            torip -= set(failed_nets)
            for n in failed_nets + list(torip):
                self.ripup(n)
                rip_count[n] = rip_count.get(n, 0) + 1
            queue = failed_nets + sorted(torip, key=lambda n: rip_count[n])
            if verbose: print('   retry:', [self.netname[n] for n in queue])
        return False

    def write(self, board):
        nets = {n.GetNetname(): n for n in board.GetNetsByName().values()} if False else None
        ni = board.GetNetInfo()
        for nid, trs in self.tracks.items():
            net = board.FindNet(self.netname[nid])
            for l, pts, hw in trs:
                for a, c in zip(pts, pts[1:]):
                    t = pcbnew.PCB_TRACK(board)
                    t.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(a[0]), pcbnew.FromMM(a[1])))
                    t.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(c[0]), pcbnew.FromMM(c[1])))
                    t.SetWidth(pcbnew.FromMM(2 * hw)); t.SetLayer(pcbnew.F_Cu if l == 0 else pcbnew.B_Cu)
                    t.SetNet(net); board.Add(t)
        for nid, vs in self.vias.items():
            net = board.FindNet(self.netname[nid])
            for (x, y) in vs:
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
                v.SetWidth(pcbnew.FromMM(VIA_D)); v.SetDrill(pcbnew.FromMM(VIA_DRILL))
                v.SetNet(net); board.Add(v)
