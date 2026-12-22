#!/usr/bin/env python3
"""Routes the adapter's PCB on two layers, on a 0.635 mm grid (a quarter of 2.54), and writes the tracks.

Reads the board written by genera_placa.py (parts placed, nets on the pads) and adds:

  - the tracks of every net but GND, along rows and columns with 45-degree corners, with a cost for every bend
    and for every via, so the result stays tidy; the top layer is preferred, so the bottom one stays a ground plane;
  - a ground pour on both layers, which joins every GND pad.

The search is the classic "negotiated congestion" one (PathFinder): every net is routed on its own, nets may
overlap at first at a price, and the price of the contested spots goes up on each pass until no two nets touch.

Rules, the same as the board's (genera_placa.py): 0.25 mm clearance, 0.3 mm signal tracks, 0.45 mm for +5V and
+3V3, 0.7/0.35 mm vias, 0.5 mm from the edge. On this grid, two signal tracks fit on neighbouring nodes, and one
track fits between two pins 2.54 mm apart. KiCad's DRC has the last word (kicad-cli pcb drc).

    python3 hardware/adaptador/rutas.py ENTRADA.kicad_pcb SALIDA.kicad_pcb [--vista VISTA.png]
"""
import heapq
import math
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import genera_placa as G  # noqa: E402

GRID = 0.635
POWER = {"+5V", "+3V3"}
SKIP = {"GND"}                    # the ground goes to the pours
# A crossing costs a via or a run on the bottom layer, the ground plane. With these two prices, crossings come out
# as short straight runs underneath, from one through-hole pad to another, not long detours; RUTAS_VIA and
# RUTAS_ABAJO change them. A via costs as much as 25 mm of track: at 12 (7.6 mm) the router took vias where a pad
# did the same job, and from 30 to 60 the board comes out the same, without vias.
VIA_COST = float(os.environ.get("RUTAS_VIA", "40"))
BOTTOM = float(os.environ.get("RUTAS_ABAJO", "3"))      # each mm on the bottom costs as 3 on top
BEND45, BEND90 = 0.6, 2.0
DIAG = float(os.environ.get("RUTAS_DIAG", "1.5"))   # a 45-degree step costs DIAG times its length: runs
                                                     # go along rows and columns, 45 degrees only at the corners
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)


def width(net):
    return G.POWER_TRACK if net in POWER else G.TRACK


# --- Geometry ------------------------------------------------------------------------------------------

class Pad:
    def __init__(self, pad):
        self.net = pad.GetNetname()
        p = pad.GetPosition()
        self.x, self.y = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
        s = pad.GetSize()
        self.sx, self.sy = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)
        self.angle = math.radians(pad.GetOrientation().AsDegrees())
        self.shape = pad.GetShape()
        self.ref = pad.GetParentFootprint().GetReference() + "." + pad.GetNumber()

    def dist(self, x, y):
        """Distance from (x, y) to the pad's copper (negative inside)."""
        dx, dy = x - self.x, y - self.y
        c, s = math.cos(self.angle), math.sin(self.angle)
        lx, ly = dx * c - dy * s, dx * s + dy * c       # into the pad's own frame (KiCad turns counter-clockwise)
        hx, hy = self.sx / 2, self.sy / 2
        if self.shape == pcbnew.PAD_SHAPE_CIRCLE:
            return math.hypot(lx, ly) - hx
        if self.shape == pcbnew.PAD_SHAPE_OVAL:
            r = min(hx, hy)
            ax, ay = max(hx - r, 0), max(hy - r, 0)
            qx, qy = max(abs(lx) - ax, 0), max(abs(ly) - ay, 0)
            return math.hypot(qx, qy) - r
        qx, qy = abs(lx) - hx, abs(ly) - hy             # rectangles (rounded ones too: a bit on the safe side)
        return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0)


def inside_board(x, y, margin):
    if x < margin or y < margin or x > G.W - margin or y > G.H - margin:
        return False
    x0, y0, x1, y1 = G.NOTCH
    if x0 - margin < x < x1 + margin and y < y1 + margin:
        return False
    for hx, hy in G.HOLES:
        if math.hypot(x - hx, y - hy) < 1.6 + margin:
            return False
    return True


class Grid:
    def __init__(self, board):
        self.nx = int(G.W / GRID) + 1
        self.ny = int(G.H / GRID) + 1
        # Mounting pads too. In a fixed order: KiCad saves the footprints in the order of their random uuids,
        # and the pad order breaks the router's ties, so without this the tracks change from run to run.
        fps = sorted(board.GetFootprints(), key=lambda f: f.GetReference())
        self.pads = [Pad(p) for fp in fps for p in sorted(fp.Pads(), key=lambda p: (
            p.GetNumber(), p.GetPosition().x, p.GetPosition().y))]
        # For every node, the pads within 2.5 mm: [(pad index, distance)].
        self.near = {}
        for k, pad in enumerate(self.pads):
            r = max(pad.sx, pad.sy) / 2 + 2.5
            for i in range(max(0, int((pad.x - r) / GRID)), min(self.nx, int((pad.x + r) / GRID) + 2)):
                for j in range(max(0, int((pad.y - r) / GRID)), min(self.ny, int((pad.y + r) / GRID) + 2)):
                    d = pad.dist(i * GRID, j * GRID)
                    if d < 2.5:
                        self.near.setdefault((i, j), []).append((k, d))
        self.edge_ok = {}

    def xy(self, n):
        return n[0] * GRID, n[1] * GRID

    def free(self, n, net):
        """Can a track of this net have its centre on node n (both layers: the pads are through-hole)?"""
        key = (n, net)
        if key in self.edge_ok:
            return self.edge_ok[key]
        w = width(net)
        x, y = self.xy(n)
        ok = 0 <= n[0] < self.nx and 0 <= n[1] < self.ny and inside_board(x, y, G.EDGE_CLEARANCE + w / 2)
        if ok:
            for k, d in self.near.get(n, ()):
                pad = self.pads[k]
                if pad.net != net and d < w / 2 + G.CLEARANCE:
                    ok = False
                    break
        self.edge_ok[key] = ok
        return ok

    def seg_free(self, a, b, net):
        """A diagonal step: its middle must also keep clear of other nets' pads."""
        w = width(net)
        mx, my = (a[0] + b[0]) * GRID / 2, (a[1] + b[1]) * GRID / 2
        for k, _ in self.near.get(a, ()):
            pad = self.pads[k]
            if pad.net != net and pad.dist(mx, my) < w / 2 + G.CLEARANCE:
                return False
        return True

    def via_ok(self, n, net):
        x, y = self.xy(n)
        if not inside_board(x, y, G.EDGE_CLEARANCE + G.VIA[0] / 2):
            return False
        for k, d in self.near.get(n, ()):
            if d < G.VIA[0] / 2 + G.CLEARANCE:   # no via in or by any pad, its own included
                return False
        return True

    def pad_nodes(self, pad):
        """Nodes inside the pad's copper, or the nearest one if none is."""
        r = max(pad.sx, pad.sy) / 2 + GRID
        best, nodes = None, []
        for i in range(int((pad.x - r) / GRID), int((pad.x + r) / GRID) + 2):
            for j in range(int((pad.y - r) / GRID), int((pad.y + r) / GRID) + 2):
                d = pad.dist(i * GRID, j * GRID)
                if d <= -0.05 and self.free((i, j), pad.net):
                    nodes.append((i, j))
                if best is None or math.hypot(i * GRID - pad.x, j * GRID - pad.y) < best[0]:
                    best = (math.hypot(i * GRID - pad.x, j * GRID - pad.y), (i, j))
        return nodes or [best[1]]


# --- Search --------------------------------------------------------------------------------------------

def step_resources(a, b, layer):
    """What a step from a to b on a layer takes up: the node it lands on and, if it is diagonal, the two
    nodes beside it (a track 0.45 mm from them: too close for another net's track)."""
    res = [(b, layer)]
    if a[0] != b[0] and a[1] != b[1]:
        res += [((a[0], b[1]), layer), ((b[0], a[1]), layer)]
    return res


def via_resources(n):
    res = []
    for layer in (0, 1):
        res.append((n, layer))
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            res.append(((n[0] + dx, n[1] + dy), layer))
    return res


class Router:
    def __init__(self, board):
        self.board = board
        self.g = Grid(board)
        self.nets = {}
        for k, pad in enumerate(self.g.pads):
            if pad.net and not pad.net.startswith("unconnected") and pad.net not in SKIP:
                self.nets.setdefault(pad.net, []).append(k)
        self.nets = {n: ks for n, ks in self.nets.items() if len(ks) > 1}
        self.usage = {}      # resource -> {net: count}
        self.history = {}    # resource -> extra cost learnt over the passes
        self.routes = {}     # net -> list of paths [(node, layer), ...]

    def congestion(self, res, net, pres):
        users = self.usage.get(res)
        others = sum(c for n, c in users.items() if n != net) if users else 0
        return (1 + self.history.get(res, 0)) * (1 + pres * others) - 1

    def occupy(self, net, path, sign):
        for res in self.path_resources(path):
            u = self.usage.setdefault(res, {})
            u[net] = u.get(net, 0) + sign
            if u[net] <= 0:
                del u[net]

    def path_resources(self, path):
        res = []
        for (a, la), (b, lb) in zip(path, path[1:]):
            if a == b:
                res += via_resources(a)
            else:
                res += step_resources(a, b, la)
        if path:
            res.append(path[0])
        return res

    def astar(self, net, sources, targets, pres):
        """Cheapest path from any source (node, layer) to any target node (pads: either layer)."""
        g = self.g
        tx = [g.xy(t) for t in targets]
        tset = set(targets)

        def h(n):
            x, y = g.xy(n)
            return min(math.hypot(x - a, y - b) for a, b in tx) / GRID

        start = [(h(s), 0.0, s, layer, -1) for s, layer in sources]
        heapq.heapify(start)
        best = {}
        came = {}
        heap = start
        for _, c, n, l, d in heap:
            best[(n, l, d)] = 0.0
            came[(n, l, d)] = None
        while heap:
            f, c, n, l, d = heapq.heappop(heap)
            if c > best.get((n, l, d), 1e18):
                continue
            if n in tset:
                path, key = [], (n, l, d)
                while key is not None:
                    path.append((key[0], key[1]))
                    key = came[key]
                return path[::-1]
            # Moves on the same layer.
            for k, (dx, dy) in enumerate(DIRS):
                if d >= 0:
                    turn = min((k - d) % 8, (d - k) % 8)
                    if turn > 2:
                        continue
                    bend = (0, BEND45, BEND90)[turn]
                else:
                    bend = 0
                m = (n[0] + dx, n[1] + dy)
                if not g.free(m, net):
                    continue
                diag = dx and dy
                if diag and not g.seg_free(n, m, net):
                    continue
                step = (math.sqrt(2) * DIAG if diag else 1.0) * (BOTTOM if l else 1.0) + bend
                step += sum(self.congestion(r, net, pres) for r in step_resources(n, m, l))
                nc = c + step
                key = (m, l, k)
                if nc < best.get(key, 1e18):
                    best[key] = nc
                    came[key] = (n, l, d)
                    heapq.heappush(heap, (nc + h(m), nc, m, l, k))
            # A via.
            if g.via_ok(n, net):
                nc = c + VIA_COST + sum(self.congestion(r, net, pres) for r in via_resources(n))
                key = (n, 1 - l, -1)
                if nc < best.get(key, 1e18):
                    best[key] = nc
                    came[key] = (n, l, d)
                    heapq.heappush(heap, (nc + h(n), nc, n, 1 - l, -1))
        return None

    def route_net(self, net, pres):
        pads = self.nets[net]
        nodes = {k: self.g.pad_nodes(self.g.pads[k]) for k in pads}
        # Grow a tree from the pad nearest the others, joining the nearest pad each time.
        order = sorted(pads, key=lambda k: sum(math.hypot(self.g.pads[k].x - self.g.pads[j].x,
                                                          self.g.pads[k].y - self.g.pads[j].y) for j in pads))
        def both(ns):
            return {(n, layer) for n in ns for layer in (0, 1)}   # through-hole pads: either layer

        tree = both(nodes[order[0]])
        left = set(pads) - {order[0]}
        paths = []
        while left:
            targets = [n for k in left for n in nodes[k]]
            path = self.astar(net, sorted(tree), targets, pres)
            if path is None:
                return None
            paths.append(path)
            end = path[-1][0]
            hit = next(k for k in left if end in nodes[k])
            left.discard(hit)
            tree |= set(path) | both(nodes[hit])
        return paths

    def conflicts(self):
        return {r: u for r, u in self.usage.items() if len(u) > 1}

    def run(self, passes=40, log=print):
        # Long nets first: they have the fewest ways to go.
        order = sorted(self.nets, key=lambda n: -self.span(n))
        pres = 0.5
        for it in range(passes):
            for net in order:
                for p in self.routes.get(net, []):
                    self.occupy(net, p, -1)
                paths = self.route_net(net, pres)
                if paths is None:
                    log(f"  sin camino: {net}")
                    paths = []
                self.routes[net] = paths
                for p in paths:
                    self.occupy(net, p, +1)
            bad = self.conflicts()
            log(f"pasada {it + 1}: {len(bad)} sitios disputados")
            if not bad:
                return True
            for r in bad:
                self.history[r] = self.history.get(r, 0) + 0.6
            pres *= 1.6
        return False

    def span(self, net):
        xs = [self.g.pads[k].x for k in self.nets[net]]
        ys = [self.g.pads[k].y for k in self.nets[net]]
        return (max(xs) - min(xs)) + (max(ys) - min(ys))


# --- Output --------------------------------------------------------------------------------------------

def simplify(path):
    """Merge steps in one direction into straight segments; return [(a, b, layer)] and the via nodes."""
    segs, vias = [], []
    i = 0
    while i < len(path) - 1:
        (a, la), (b, lb) = path[i], path[i + 1]
        if a == b:
            vias.append(a)
            i += 1
            continue
        d = (b[0] - a[0], b[1] - a[1])
        j = i + 1
        while j < len(path) - 1:
            (c, lc), (e, le) = path[j], path[j + 1]
            if c == e or (e[0] - c[0], e[1] - c[1]) != d:
                break
            j += 1
        segs.append((a, path[j][0], la))
        i = j
    return segs, vias


def write(router, out):
    board = router.board
    g = router.g
    for net, paths in router.routes.items():
        ni = board.FindNet(net)
        w = pcbnew.FromMM(width(net))
        for path in paths:
            segs, vias = simplify(path)
            for a, b, layer in segs:
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(G.pt(*g.xy(a)))
                t.SetEnd(G.pt(*g.xy(b)))
                t.SetWidth(w)
                t.SetLayer(LAYERS[layer])
                t.SetNet(ni)
                board.Add(t)
            for n in vias:
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(G.pt(*g.xy(n)))
                v.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(G.VIA[0]))
                v.SetDrill(pcbnew.FromMM(G.VIA[1]))
                v.SetNet(ni)
                board.Add(v)
        # Stubs from off-grid pad centres to the node the path starts or ends on.
        for path in paths:
            for node, layer in (path[0], path[-1]):
                x, y = g.xy(node)
                for k in router.nets[net]:
                    pad = g.pads[k]
                    if pad.dist(x, y) > -0.05 and math.hypot(pad.x - x, pad.y - y) < GRID * 1.5:
                        t = pcbnew.PCB_TRACK(board)
                        t.SetStart(G.pt(pad.x, pad.y))
                        t.SetEnd(G.pt(x, y))
                        t.SetWidth(w)
                        t.SetLayer(LAYERS[layer])
                        t.SetNet(ni)
                        board.Add(t)
    gnd = board.FindNet("GND")
    x0, y0, x1, y1 = G.NOTCH
    for layer in LAYERS:
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(gnd)
        z.SetLocalClearance(pcbnew.FromMM(0.3))
        z.SetMinThickness(pcbnew.FromMM(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(pcbnew.FromMM(0.4))
        z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.5))
        ol = z.Outline()
        ol.NewOutline()
        for x, y in [(0, 0), (x0, 0), (x0, y1), (x1, y1), (x1, 0), (G.W, 0), (G.W, G.H), (0, G.H)]:
            ol.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
        board.Add(z)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(out)


def stats(router):
    """Vias, millimetres of track, straight pieces (one more for every bend), and millimetres on the bottom."""
    vias = length = pieces = bottom = 0
    for net, paths in router.routes.items():
        for path in paths:
            segs, vs = simplify(path)
            vias += len(vs)
            pieces += len(segs)
            for a, b, layer in segs:
                d = math.dist(router.g.xy(a), router.g.xy(b))
                length += d
                bottom += d if layer else 0
    return vias, length, pieces, bottom


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    board = pcbnew.LoadBoard(sys.argv[1])
    pcbnew.KIID.SeedGenerator(2)      # the uuids of the new tracks, the same on every run: no churn in git
    r = Router(board)
    ok = r.run()
    vias, length, pieces, bottom = stats(r)
    state = "Todo enrutado" if ok else "QUEDAN CONFLICTOS"
    print(f"{state}: {len(r.routes)} redes, {vias} vías, {length:.0f} mm de pista en {pieces} tramos "
          f"({bottom:.0f} mm por abajo).")
    write(r, sys.argv[2])
    print("Escrita", sys.argv[2])
    if "--vista" in sys.argv:
        view(r.board, sys.argv[sys.argv.index("--vista") + 1], f"{vias} vías, {length:.0f} mm de pista en {pieces} tramos ({bottom:.0f} mm por abajo)")
    return 0 if ok else 1


def net_colours(names):
    """A colour for each net: +5V red, +3V3 orange, GND dark grey, the rest from two qualitative palettes."""
    import matplotlib.pyplot as plt
    pool = [plt.get_cmap("tab20")(i) for i in range(20)] + [plt.get_cmap("Dark2")(i) for i in range(8)]
    pool = [c for c in pool if not (c[0] > 0.8 and c[1] < 0.5)]       # no reds or oranges: they are the supplies
    rest = sorted(n for n in names if n not in ("+5V", "+3V3", "GND"))
    colour = {n: pool[i % len(pool)] for i, n in enumerate(rest)}
    colour.update({"+5V": (0.85, 0.05, 0.05, 1), "+3V3": (1.0, 0.55, 0.0, 1), "GND": (0.25, 0.25, 0.25, 1)})
    return colour


def view(board, path, title=""):
    """The routed board, from above, each net in its colour: top tracks solid, bottom ones dashed."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Circle, Polygon

    fig, ax = plt.subplots(figsize=(14, 12))
    x0, y0, x1, y1 = G.NOTCH
    ax.add_patch(Polygon([(0, 0), (x0, 0), (x0, y1), (x1, y1), (x1, 0), (G.W, 0), (G.W, G.H), (0, G.H)],
                         closed=True, facecolor="#f4f4ec", edgecolor="black"))
    names = {p.GetNetname() for fp in board.GetFootprints() for p in fp.Pads()
             if p.GetNetname() and not p.GetNetname().startswith("unconnected")}
    colour = net_colours(names)
    for fp in board.GetFootprints():
        fp.BuildCourtyardCaches()          # a board read from a file has them empty
        c = fp.GetCourtyard(pcbnew.F_CrtYd)
        if c.OutlineCount():
            pts = [(pcbnew.ToMM(v.x), pcbnew.ToMM(v.y)) for v in c.COutline(0).CPoints()]
            ax.add_patch(Polygon(pts, closed=True, fill=False, edgecolor="#9999bb", linewidth=0.5))
            if fp.GetReference() != "J1":
                bb = c.BBox()
                ax.text(pcbnew.ToMM(bb.GetCenter().x), pcbnew.ToMM(bb.GetCenter().y), fp.GetReference(),
                        ha="center", va="center", fontsize=6, color="#555577", zorder=6)
    for t in board.GetTracks():
        col = colour.get(t.GetNetname(), (0.5, 0.5, 0.5, 1))
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition()
            ax.add_patch(Circle((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)), G.VIA[0] / 2 + 0.3, facecolor="white",
                                edgecolor=col, linewidth=2, zorder=7))
            continue
        a, b = t.GetStart(), t.GetEnd()
        top = t.GetLayer() == pcbnew.F_Cu
        ax.plot([pcbnew.ToMM(a.x), pcbnew.ToMM(b.x)], [pcbnew.ToMM(a.y), pcbnew.ToMM(b.y)], color=col,
                linewidth=pcbnew.ToMM(t.GetWidth()) * (5.0 if top else 4.0), linestyle="-" if top else (0, (2, 1.2)),
                solid_capstyle="round", zorder=4 if top else 3)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            p = pad.GetPosition()
            r = pcbnew.ToMM(min(pad.GetSize().x, pad.GetSize().y)) / 2
            ax.add_patch(Circle((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)), r, zorder=4.5,
                                color=colour.get(pad.GetNetname(), (0.8, 0.8, 0.8, 1))))
    handles = [Line2D([], [], color=colour[n], linewidth=3, label=n.lstrip("/"))
               for n in ["+5V", "+3V3", "GND"] + sorted(set(colour) - {"+5V", "+3V3", "GND"})]
    handles += [Line2D([], [], color="black", linewidth=2, label="cara de arriba"),
                Line2D([], [], color="black", linewidth=2, linestyle=(0, (2, 1.2)), label="cara de abajo")]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=7, frameon=False)
    ax.set_xlim(-2, G.W + 6)
    ax.set_ylim(G.H + 2, -2)
    ax.set_aspect("equal")
    ax.set_title(title)
    ax.set_xticks(range(0, int(G.W) + 1, 10))
    ax.set_yticks(range(0, int(G.H) + 1, 10))
    ax.grid(True, linewidth=0.2)
    fig.savefig(path, dpi=100, bbox_inches="tight")


if __name__ == "__main__":
    sys.exit(main())
