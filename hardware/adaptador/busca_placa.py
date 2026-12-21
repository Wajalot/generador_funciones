#!/usr/bin/env python3
"""Searches for a tidy placement of the PCB's parts (simulated annealing), to be routed by rutas.py.

The terminal blocks, the ideaspark and the switches stay where genera_placa.py puts them; every other part moves on
the 1.27 mm grid, turns, or swaps places with another part of the same footprint. A placement scores by its
"ratsnest" (the straight lines from each pad to the nearest one of its net, ground left out: it goes to the pours):

  - each crossing of two lines of different nets: a via or a detour on the board;
  - each line that runs over another net's pad: the track has to go round it;
  - how far each line is from a row or a column (the shorter side of its box): tracks go along rows and columns;
  - the length of the lines;
  - each decoupling capacitor further than 5 mm from its chip's supply pin.

No part may overlap another, sit under the ideaspark, over the antenna cut-out or the holes, or leave the board.
The search is cheap (no routing), so it runs many seeds; then rutas.py routes the best ones for real, and they are
ranked by what it gives: vias, then straight pieces of track (every bend is one more), then length.

    python3 hardware/adaptador/busca_placa.py MINUTOS [PROCESOS] [SEMILLA] [--desde JSON[:N]] [--pulir]

--desde starts from a placement in a results file (genera_placa.py's PLACE if not given). --pulir keeps its
layout: parts only shift a little, turn half a turn, or swap places with a twin; nothing jumps or turns sideways.

Writes busca_placa_mejor.json (gitignored): the placements, best first, for genera_placa.py --colocacion.
"""
import json
import math
import multiprocessing as mp
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import genera_placa as G  # noqa: E402
import pcbnew  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "busca_placa_mejor.json")
FIXED = {"J1", "J2", "J3", "J4", "J5", "J6", "SW1", "SW2"}
STEP = 1.27
W_CROSS, W_OVER, W_LEN, W_DIAG = 1.0, 0.6, 0.04, 0.03
DECOUPLING = [(("C1", "1"), ("U1", "14")), (("C3", "1"), ("U2", "14"))]
W_DECOUPLING, NEAR = 0.3, 5.0
ROUTE = 16          # how many of the best placements get routed


def rot(dx, dy, r):
    c, s = round(math.cos(math.radians(r))), round(math.sin(math.radians(r)))
    return dx * c + dy * s, -dx * s + dy * c


class Part:
    def __init__(self, ref, fp, nets):
        self.ref = ref
        self.fpid = fp.GetFPID().GetUniStringLibId()
        self.pads = []      # (dx, dy, net, radius) at rotation 0
        self.numbers = []
        for p in fp.Pads():
            q = p.GetPosition()
            r = pcbnew.ToMM(max(p.GetSize().x, p.GetSize().y)) / 2
            self.pads.append((pcbnew.ToMM(q.x), pcbnew.ToMM(q.y), nets.get((ref, p.GetNumber()), ""), r))
            self.numbers.append(p.GetNumber())
        c = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
        self.box = (pcbnew.ToMM(c.GetLeft()), pcbnew.ToMM(c.GetTop()),
                    pcbnew.ToMM(c.GetRight()), pcbnew.ToMM(c.GetBottom()))

    def pad_at(self, number, x, y, r):
        dx, dy, *_ = self.pads[self.numbers.index(number)]
        a, b = rot(dx, dy, r)
        return x + a, y + b

    def pads_at(self, x, y, r):
        out = []
        for dx, dy, net, rad in self.pads:
            a, b = rot(dx, dy, r)
            out.append((x + a, y + b, net, rad))
        return out

    def box_at(self, x, y, r):
        x0, y0, x1, y1 = self.box
        pts = [rot(px, py, r) for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return (x + min(xs), y + min(ys), x + max(xs), y + max(ys))


def load():
    parts_sch, nets = G.read_netlist()
    pin_net = {(ref, pin): name for name, nodes in nets.items() for ref, pin in nodes}
    parts = {}
    for ref, (_, fpid, _) in parts_sch.items():
        parts[ref] = Part(ref, G.load_footprint(fpid), pin_net)
    return parts


def keepouts():
    """Rectangles no part may touch: the ideaspark's body and the antenna cut-out; and the holes."""
    import genera_huellas as HU
    x, y, _ = G.PLACE["J1"]
    left = x - HU.BOARD_USB
    body = (left, y - (HU.BOARD_W - HU.ROW_GAP) / 2, left + HU.BOARD_L, y + HU.ROW_GAP + (HU.BOARD_W - HU.ROW_GAP) / 2)
    return [body, G.NOTCH], [(hx, hy, 3.45) for hx, hy in G.HOLES]


RECTS, CIRCLES = keepouts()


def overlap(a, b, gap=0.0):
    return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap


def feasible(parts, place, ref, boxes):
    b = boxes[ref]
    if ref not in ("SW1", "SW2") and (b[0] < 0.3 or b[1] < 0.3 or b[2] > G.W - 0.3 or b[3] > G.H - 0.3):
        return False
    if any(overlap(b, k) for k in RECTS):
        return False
    for cx, cy, r in CIRCLES:
        nx, ny = min(max(cx, b[0]), b[2]), min(max(cy, b[1]), b[3])
        if math.hypot(nx - cx, ny - cy) < r:
            return False
    # The ideaspark's courtyard is left out: its body is in RECTS (parts may come up to it, not under it).
    return not any(o != ref and o != "J1" and overlap(b, boxes[o]) for o in boxes)


def segs_cross(p, q, r, s):
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2, d3, d4 = orient(r, s, p), orient(r, s, q), orient(p, q, r), orient(p, q, s)
    return d1 * d2 < 0 and d3 * d4 < 0


def seg_point(a, b, p):
    ax, ay = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / (ax * ax + ay * ay or 1)))
    return math.hypot(a[0] + t * ax - p[0], a[1] + t * ay - p[1])


def score(parts, place):
    pads = []
    for ref, (x, y, r) in place.items():
        pads += parts[ref].pads_at(x, y, r)
    by_net = {}
    for x, y, net, _ in pads:
        if net and net != "GND" and not net.startswith("unconnected"):
            by_net.setdefault(net, []).append((x, y))
    wires = []
    length = diag = 0.0
    for net, pts in by_net.items():
        done, rest = [pts[0]], pts[1:]
        while rest:
            a, b = min(((a, b) for a in done for b in rest), key=lambda ab: math.dist(*ab))
            wires.append((a, b, net))
            length += math.dist(a, b)
            diag += min(abs(a[0] - b[0]), abs(a[1] - b[1]))
            done.append(b)
            rest.remove(b)
    cross = 0
    for i, (a, b, n) in enumerate(wires):
        for c, d, m in wires[i + 1:]:
            if n != m and segs_cross(a, b, c, d):
                cross += 1
    over = 0
    for a, b, n in wires:
        x0, x1 = min(a[0], b[0]) - 2, max(a[0], b[0]) + 2
        y0, y1 = min(a[1], b[1]) - 2, max(a[1], b[1]) + 2
        for x, y, net, rad in pads:
            if net != n and x0 < x < x1 and y0 < y < y1 and seg_point(a, b, (x, y)) < rad + 0.3:
                over += 1
    far = 0.0
    for (c, cp), (u, up) in DECOUPLING:
        d = math.dist(parts[c].pad_at(cp, *place[c]), parts[u].pad_at(up, *place[u]))
        far += max(0.0, d - NEAR)
    cost = W_CROSS * cross + W_OVER * over + W_LEN * length + W_DIAG * diag + W_DECOUPLING * far
    return cost, (cross, over, length)


def anneal(parts, place, minutes, seed, polish=False):
    rng = random.Random(seed)
    movable = sorted(r for r in place if r not in FIXED)
    same = {}
    for r in movable:
        same.setdefault(parts[r].fpid, []).append(r)
    boxes = {r: parts[r].box_at(*place[r]) for r in place}
    # A part that does not fit where it starts (a hole moved, say) goes to the first free spot found at random.
    for r in movable:
        while not feasible(parts, place, r, boxes):
            place[r] = (round(rng.uniform(2, G.W - 2) / STEP) * STEP, round(rng.uniform(36, G.H - 8) / STEP) * STEP,
                        rng.choice((0, 90, 180, 270)))
            boxes[r] = parts[r].box_at(*place[r])
    cost, info = score(parts, place)
    best = (cost, dict(place), info)
    t_end = time.time() + minutes * 60
    t0, t1 = (0.4, 0.02) if polish else (2.0, 0.03)
    it = 0
    while time.time() < t_end:
        frac = 1 - (t_end - time.time()) / (minutes * 60)
        temp = t0 * (t1 / t0) ** frac
        it += 1
        u = rng.random()
        old = {}
        if polish:
            r = rng.choice(movable)
            x, y, a = place[r]
            old[r] = place[r]
            if u < 0.7:
                dx, dy = rng.choice(((1, 0), (-1, 0), (0, 1), (0, -1)))
                k = rng.choice((1, 1, 2))
                place[r] = (round(x + dx * k * STEP, 3), round(y + dy * k * STEP, 3), a)
            elif u < 0.85:
                place[r] = (x, y, (a + 180) % 360)
            else:
                twins = [s for s in same[parts[r].fpid] if s != r and place[s][2] % 180 == a % 180]
                if twins:
                    s = rng.choice(twins)
                    old[s] = place[s]
                    place[r], place[s] = place[s], place[r]
        elif u < 0.55:
            r = rng.choice(movable)
            x, y, a = place[r]
            k = rng.choice((1, 1, 2, 3, 4))
            dx, dy = rng.choice(((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)))
            old[r] = place[r]
            place[r] = (round(x + dx * k * STEP, 3), round(y + dy * k * STEP, 3), a)
        elif u < 0.75:
            r = rng.choice(movable)
            x, y, a = place[r]
            old[r] = place[r]
            place[r] = (x, y, (a + rng.choice((90, 180, 270))) % 360)
        elif u < 0.9:
            group = [g for g in same.values() if len(g) > 1]
            g = rng.choice(group)
            r, s = rng.sample(g, 2)
            old[r], old[s] = place[r], place[s]
            place[r], place[s] = place[s], place[r]
        else:
            r = rng.choice(movable)
            old[r] = place[r]
            place[r] = (round(rng.uniform(2, G.W - 2) / STEP) * STEP, round(rng.uniform(36, G.H - 8) / STEP) * STEP,
                        rng.choice((0, 90, 180, 270)))
        for r in old:
            boxes[r] = parts[r].box_at(*place[r])
        if all(feasible(parts, place, r, boxes) for r in old):
            c, inf = score(parts, place)
            if c <= cost or rng.random() < math.exp((cost - c) / temp):
                cost, info = c, inf
                if c < best[0]:
                    best = (c, dict(place), inf)
                continue
        for r, v in old.items():
            place[r] = v
            boxes[r] = parts[r].box_at(*v)
    return best[0], best[1], best[2], it


def worker(args):
    seed, minutes, start, polish = args
    parts = load()
    cost, place, info, it = anneal(parts, dict(start), minutes, seed, polish)
    return cost, place, info, it, seed


def route(args):
    """Routes one placement with rutas.py's router; returns (vias, length, pieces, bottom, routed)."""
    k, place = args
    import tempfile
    import rutas
    G.PLACE.update({r: tuple(v) for r, v in place.items()})
    with tempfile.TemporaryDirectory() as tmp:
        board = G.build(os.path.join(tmp, f"c{k}.kicad_pcb"))
        r = rutas.Router(board)
        ok = r.run(log=lambda *_: None)
        vias, length, pieces, bottom = rutas.stats(r)
    return vias, length, pieces, bottom, ok


def main():
    args = sys.argv[1:]
    polish = "--pulir" in args
    start = dict(G.PLACE)
    if "--desde" in args:
        path, _, n = args[args.index("--desde") + 1].partition(":")
        start.update({r: tuple(v) for r, v in json.load(open(path))[int(n or 0)]["colocacion"].items()})
        del args[args.index("--desde"):args.index("--desde") + 2]
    nums = [a for a in args if not a.startswith("--")]
    minutes = float(nums[0]) if nums else 5
    procs = int(nums[1]) if len(nums) > 1 else max(1, os.cpu_count() - 1)
    seed0 = int(nums[2]) if len(nums) > 2 else 1
    parts = load()
    c0, info0 = score(parts, dict(start))
    print(f"de partida: coste {c0:.2f} (cruces {info0[0]}, sobre patillas {info0[1]}, {info0[2]:.0f} mm)")
    with mp.Pool(procs) as pool:
        results = pool.map(worker, [(seed0 + k, minutes, start, polish) for k in range(procs)])
    results.sort(key=lambda r: r[0])
    for cost, _, info, it, seed in results[:8]:
        print(f"semilla {seed}: coste {cost:.2f} (cruces {info[0]}, sobre patillas {info[1]}, {info[2]:.0f} mm), "
              f"{it} pasos")
    best = results[:ROUTE]
    print(f"Enrutando las {len(best)} mejores...")
    with mp.Pool(procs) as pool:
        routed = pool.map(route, [(k, r[1]) for k, r in enumerate(best)])
    rows = []
    for (cost, place, info, it, seed), (vias, length, pieces, bottom, ok) in zip(best, routed):
        rows.append({"enrutada": ok, "vias": vias, "tramos": pieces, "mm": round(length), "abajo": round(bottom),
                     "coste": round(cost, 2), "semilla": seed, "colocacion": place})
    rows.sort(key=lambda r: (not r["enrutada"], r["vias"], r["tramos"], r["mm"]))
    for k, r in enumerate(rows):
        state = "" if r["enrutada"] else " SIN ACABAR"
        print(f"{k}: semilla {r['semilla']}: {r['vias']} vías, {r['tramos']} tramos, {r['mm']} mm "
              f"({r['abajo']} por abajo){state}")
    json.dump(rows, open(OUT, "w"), indent=1)
    print("Escrito", OUT)


if __name__ == "__main__":
    main()
