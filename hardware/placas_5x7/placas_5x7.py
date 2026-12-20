#!/usr/bin/env python3
"""Plan C: el adaptador en placas de 5 x 7 cm apiladas, dos o tres (Joseba, 20/12/2026).

Las placas son de prototipos, de doble cara y con los agujeros metalizados: 24 x 18 agujeros (letras A-X a lo largo,
números 1-18 a lo ancho). Se unen con tiras de pines, que además las sujetan: con dos placas, hembra en cada una,
enfrentadas, y una tira macho-macho en medio (unos 17 mm entre placas, según lo midió Joseba). Cada pin es una columna
que baja por todas las placas: un bus vertical. Con tres, la del medio no puede llevar hembra por las dos caras en los
mismos agujeros: lleva pines largos que la atraviesan y entran arriba y abajo en las hembras de las otras dos.

  - Arriba (placa 1, piezas hacia arriba): la ideaspark atravesada, sobre tira hembra, pegada al lado izquierdo, con el
    USB en un borde largo y la antena fuera de la placa por el otro. En la franja de la derecha, lo que se toca: las
    bornas de 3 vías (J2, J3, J4) en el borde corto, las de 2 (J5, J6) en el borde del USB y los dos interruptores
    deslizantes (los antiguos JP1 y JP2) en el borde de la antena, lejos de ella. Debajo de la ideaspark solo van una
    de las tiras y piezas finas tumbadas (resistencias, 1N5819 y 1N4148).
  - Las dos filas de pines de la ideaspark son dos paredes que solo dejan salir por el extremo del USB, así que la tira
    de debajo de la ideaspark (L) lleva lo suyo (5V, 3V3, GND, GPIO22, GPIO27 y la entrada hacia GPIO35) y la de la
    franja (R), lo demás. El GND va por las dos.
  - El reparto de las piezas entre las placas también lo decide la búsqueda; los chips y los IRL510, siempre
    debajo. Se parte de este: arriba F3, R11, C4, R1, R2 y R13; con dos placas, lo demás abajo; con tres, en la del
    medio los chips y las salidas de 3,3 y 5 V, y en la de abajo el colector abierto y la entrada. Las tiras llevan las
    redes que pasan de una placa a otra, y se ponen al día solas cuando una pieza cambia de placa.
  - Cada placa de debajo puede ir con las piezas hacia arriba (miden como mucho unos 14 mm: los IRL510, tumbados) o, la
    última, hacia abajo, con su cara de soldadura mirando a la de encima (los IRL510 pueden ir de pie).
  - Las de debajo también pueden ser de 4 x 6 (20 x 14 agujeros) o de 3 x 7 (24 x 10), en cualquier sitio bajo la de
    arriba (busca.py, TAMAÑOS); los pines de las tiras que caen fuera de una placa no llegan a ella ni a las de más
    abajo. Pero una placa pequeña nunca sale mejor trazada que una de 5 x 7, que la lleva dentro, y las existencias no
    importan (Joseba, 20/12/2026): por omisión, todas de 5 x 7. La de 2 x 8 no entra: con 6 filas no cabe un IRL510
    tumbado, y sobresale 1 cm de la de arriba.

Todo lo decide una búsqueda (busca.py) con el trazador de hardware/montaje/montaje.py: dónde va cada pieza y en qué
sentido, qué señal va por cada pin de las tiras y cómo va cada placa. Se mide con los cruces (los que queden se
resuelven pasando un hilo por la otra cara), los hilos por encima de isletas de otra red, la longitud y, un poco, las
patillas vecinas de redes distintas y las piezas de pie. Las placas se dibujan con BEST:

    python3 hardware/placas_5x7/placas_5x7.py
"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "montaje"))
import montaje as M  # noqa: E402

W, H = 24, 18           # agujeros a lo largo (A-X) y a lo ancho (1-18)

# --- Las redes: las del esquema, con los interruptores en lugar de los jumpers ---
NETS = {name: [p.replace("JP1.", "SW1.").replace("JP2.", "SW2.") for p in pins.split()]
        for name, pins in M.EXPECTED.items()}

TOP = ["J1", "J2", "J3", "J4", "J5", "J6", "SW1", "SW2", "R11", "C4", "F3", "R1", "R2", "R13"]
CHIPS = ["U1", "U2", "C1", "C2", "C3", "D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "R3", "R4", "R5", "R6"]
POWER_IN = ["Q1", "Q2", "R7", "R8", "R9", "R10", "F1", "F2", "D9", "D10", "R12", "D11", "D12"]
ARCHS = {2: [TOP, CHIPS + POWER_IN], 3: [TOP, CHIPS, POWER_IN]}
SIZES = {"5x7": (24, 18), "4x6": (20, 14), "3x7": (24, 10)}     # agujeros a lo largo y a lo ancho
FIXED_TOP = {"J1", "J2", "J3", "J4", "J5", "J6", "SW1", "SW2"}
MOVABLE = [r for refs in ARCHS[3] for r in refs if r not in FIXED_TOP]
TOP_OK = {r for r in MOVABLE if not r.startswith(("U", "Q"))}          # las que pueden ir en la placa de arriba
# Las que pueden ir debajo de la ideaspark, tumbadas: las finas (el P6KE, los condensadores y los fusibles, no).
UNDER_OK = {f"R{k}" for k in range(1, 14)} | {f"D{k}" for k in (1, 2, 3, 4, 5, 6, 7, 8, 11, 12)}
LINK_L = ["+5V", "+3V3", "GND", "A (GPIO22)", "B (GPIO27)", "Entrada, hacia GPIO35"]


class Arch:
    """Cuántas placas y de qué tamaño."""

    def __init__(self, n, sizes=None):
        self.n = n
        self.sizes = tuple(sizes or ["5x7"] * (n - 1))
        assert len(self.sizes) == n - 1
        self.dims = [(W, H)] + [SIZES[s] for s in self.sizes]

    def default_board(self):
        """El reparto de partida."""
        return {ref: b for b, refs in enumerate(ARCHS[self.n], 1) for ref in refs if ref not in FIXED_TOP}


ARCH = Arch(2)


def set_arch(n, sizes=None):
    global ARCH
    ARCH = Arch(n, sizes)


# --- Huellas: (patillas {n: agujero}, cuerpo {agujeros}) ---
DIRS = [(1, 0), (0, 1), (-1, 0), (0, -1)]          # E, N, O, S
SPAN = {"R": 4, "D9": 5, "D10": 5, "D11": 3, "D12": 3, "F": 2, "C": 2, "C2": 1}
STANDABLE = {f"R{k}" for k in range(1, 14)} | {f"D{k}" for k in range(1, 13)}     # pueden ir de pie (dos agujeros)


def span_of(ref):
    if ref in SPAN:
        return SPAN[ref]
    if ref.startswith("D"):
        return 4                                    # 1N5819
    return SPAN[ref[0]]


def fp_axial(ref, x, y, o, standing):
    d = DIRS[o]
    s = 1 if standing else span_of(ref)
    a, b = (x, y), (x + d[0] * s, y + d[1] * s)
    return {1: a, 2: b}, M.hole_row(a, b)


def fp_dip(x, y, o):
    """DIP-14 con su caja de 4 x 7 (o 7 x 4) agujeros abajo a la izquierda en (x, y); o: hacia dónde mira la muesca."""
    if o == 1:      # muesca al N
        pins = {k: (x, y + 7 - k) for k in range(1, 8)} | {k: (x + 3, y + k - 8) for k in range(8, 15)}
        box = {(x + i, y + j) for i in range(4) for j in range(7)}
    elif o == 3:    # al S
        pins = {k: (x + 3, y + k - 1) for k in range(1, 8)} | {k: (x, y + 14 - k) for k in range(8, 15)}
        box = {(x + i, y + j) for i in range(4) for j in range(7)}
    elif o == 0:    # al E
        pins = {k: (x + 7 - k, y + 3) for k in range(1, 8)} | {k: (x + k - 8, y) for k in range(8, 15)}
        box = {(x + i, y + j) for i in range(7) for j in range(4)}
    else:           # al O
        pins = {k: (x + k - 1, y) for k in range(1, 8)} | {k: (x + 14 - k, y + 3) for k in range(8, 15)}
        box = {(x + i, y + j) for i in range(7) for j in range(4)}
    return pins, box - set(pins.values())


def fp_to220(x, y, o, s, standing):
    """IRL510: las tres patillas en fila desde (x, y) y el cuerpo hacia DIRS[o]. Tumbado, el cuerpo (10 x 16 mm, con la
    aleta) ocupa 5 x 6 agujeros, más la fila donde doblan las patillas; de pie, 3 x 2. s: el orden de las patillas."""
    d = DIRS[o]
    p = (-d[1], d[0]) if s == 0 else (d[1], -d[0])
    pins = {k + 1: (x + p[0] * k, y + p[1] * k) for k in range(3)}
    rows, cols = (range(1, 3), range(0, 3)) if standing else (range(1, 8), range(-1, 4))
    body = {(x + p[0] * j + d[0] * i, y + p[1] * j + d[1] * i) for i in rows for j in cols}
    return pins, body - set(pins.values())


def fp_terminal_v(x, y0, n, rev):
    """Borna en la columna x (el borde), de abajo arriba; rev: la patilla 1 arriba."""
    ys = [y0 + 2 * k for k in range(n)]
    if rev:
        ys = ys[::-1]
    pins = {k + 1: (x, yy) for k, yy in enumerate(ys)}
    body = {(xx, yy) for xx in (x - 1, x) for yy in range(y0 - 1, y0 + 2 * n - 1)}
    return pins, body - set(pins.values())


def fp_terminal_h(x0, e, n, rev):
    """Borna en la fila e (un borde largo), de izquierda a derecha; rev: la patilla 1 a la derecha."""
    s = 1 if e == 1 else -1
    xs = [x0 + 2 * k for k in range(n)]
    if rev:
        xs = xs[::-1]
    pins = {k + 1: (xx, e) for k, xx in enumerate(xs)}
    body = {(xx, yy) for xx in range(x0 - 1, x0 + 2 * n - 1) for yy in (e, e + s)}
    return pins, body - set(pins.values())


def fp_switch(x0, e, flip):
    """Interruptor deslizante de tres patillas en fila, en la fila e: 1 es la del medio (común) y 2, una de las de
    los lados; la otra no se usa (se suelda, pero no lleva nada)."""
    pins = {1: (x0 + 1, e), 2: (x0 + 2 * flip, e)}
    return pins, {(x0 + 2 - 2 * flip, e)}


def board_of(pin, p):
    ref = pin.split(".")[0]
    return 1 if ref in FIXED_TOP or ref == "J1" else p["board"][ref]


def on_board(p, b):
    return [r for r in MOVABLE if p["board"][r] == b]


def linked(p):
    """Las redes que pasan de una placa a otra."""
    return sorted(name for name, pins in NETS.items() if len({board_of(x, p) for x in pins}) > 1)


def sync_bus(p, rng):
    """Pone las tiras al día con el reparto. Quita las redes que ya no pasan de una placa a otra y añade las nuevas:
    las de la ideaspark, a la tira de debajo de ella (L); las demás que tocan la placa de arriba, a la de la franja
    (R); las que no la tocan, a cualquiera de las dos. El GND va por las dos."""
    need = set(linked(p)) | {"GND"}
    on_top = {name for name in need if any(board_of(x, p) == 1 for x in NETS[name])}
    p["assignL"] = [x for x in p["assignL"] if x in need and (x in LINK_L or x not in on_top)]
    p["assignR"] = [x for x in p["assignR"] if x in need and x not in LINK_L]
    have = set(p["assignL"]) | set(p["assignR"])
    for name in sorted(need - have):
        if name in LINK_L:
            key = "assignL"
        elif name in on_top:
            key = "assignR"
        else:
            key = rng.choice(["assignL", "assignR"])
        p[key].insert(rng.randrange(len(p[key]) + 1), name)
    if "GND" not in p["assignR"]:
        p["assignR"].insert(rng.randrange(len(p["assignR"]) + 1), "GND")
    p["cnL"]["n"], p["cnR"]["n"] = len(p["assignL"]), len(p["assignR"])


def normalize(p):
    """Una colocación de antes de que el reparto se buscara: con el de partida, y R1, R2 y R13 tumbadas."""
    if "board" not in p:
        p["board"] = Arch(p["arch"]).default_board()
        for ref in ("R1", "R2", "R13"):
            p["parts"][ref][3] = 0
    return p


def link_rows(p):
    """Agujeros de las dos tiras, en la placa de arriba: la de debajo de la ideaspark (L) y la de la franja (R)."""
    rows = []
    for key in ("cnL", "cnR"):
        c = p[key]
        if c["o"] == "v":
            rows.append([(c["x"], c["y"] + k) for k in range(c["n"])])
        else:
            rows.append([(c["x"] + k, c["y"]) for k in range(c["n"])])
    return rows


def below(h, lower, dims):
    """Agujero de una placa de debajo, vista desde su cara de piezas, que queda justo debajo del agujero h de la de
    arriba, o None si cae fuera. lower: su desplazamiento (ox, oy) y si va boca abajo (mirror)."""
    w, hh = dims
    x, y = h[0] - lower["ox"], h[1] - lower["oy"]
    if lower["mirror"] == "x":
        x = w + 1 - x
    elif lower["mirror"] == "y":
        y = hh + 1 - y
    return (x, y) if 1 <= x <= w and 1 <= y <= hh else None


def bus(p):
    """Dónde cae cada pin de las tiras en cada placa: [{pin: agujero}]. Un pin que cae fuera de una placa no llega a
    ella ni a las de más abajo."""
    flat = [h for r in link_rows(p) for h in r]
    out = [{k + 1: h for k, h in enumerate(flat)}]
    for b in range(2, ARCH.n + 1):
        prev = out[-1]
        mine = {}
        for k, h in enumerate(flat):
            if k + 1 in prev:
                pos = below(h, p["lower"][b - 2], ARCH.dims[b - 1])
                if pos:
                    mine[k + 1] = pos
        out.append(mine)
    return out


# --- La ideaspark ---
def esp(rot):
    """Patillas (J1) y los 30 agujeros de las tiras hembra. rot 0: USB abajo (fila 1), VIN en la columna A; rot 1:
    girada 180°, USB arriba y VIN en la columna L. El GND del lado de VIN queda unido al otro por dentro."""
    base = {"J1.1": (1, 4), "J1.2": (12, 4), "J1.3": (12, 5), "J1.4": (12, 17), "J1.5": (1, 9), "J1.6": (1, 14)}
    other = (1, 5)
    holes = {(x, y) for x in (1, 12) for y in range(4, 19)}
    if rot:
        f = lambda h: (13 - h[0], H + 1 - h[1])  # noqa: E731
        base = {k: f(h) for k, h in base.items()}
        other = f(other)
        holes = {f(h) for h in holes}
    return base, other, holes


UNDER_ESP = {(x, y) for x in range(1, 13) for y in range(1, H + 1)}


def edges(rot):
    """Fila del borde del USB y del de la antena."""
    return (1, H) if rot == 0 else (H, 1)


def standing_ok(ref, b, p):
    """Un IRL510 de pie mide unos 19 mm: solo cabe en la última placa, y si va con las piezas hacia abajo."""
    return b == ARCH.n and b > 1 and p["lower"][-1]["mirror"] != "none"


def geometry(p, only=None):
    """Huellas de cada placa ([{ref: huella}]), o None si algo se pisa, se sale o cae donde no debe. only: las piezas
    que se mueven que se tienen en cuenta (para ir colocándolas de una en una)."""
    rot = p["rot"]
    usb_e, ant_e = edges(rot)
    boards = [{} for _ in range(ARCH.n)]
    top = boards[0]
    for k, ref in enumerate(p["jorder"]):
        top[ref] = fp_terminal_v(W, 2 + 6 * k, 3, p["jrev"])
    for k, ref in enumerate(p["j56"]["order"]):
        top[ref] = fp_terminal_h(p["j56"]["x0"] + 4 * k, usb_e, 2, p["j56"]["rev"])
    top["SW1"] = fp_switch(p["sw"]["x1"], ant_e, p["sw"]["f1"])
    top["SW2"] = fp_switch(p["sw"]["x2"], ant_e, p["sw"]["f2"])
    for b, pins in enumerate(bus(p)):
        for key, mine in (("CN-L", {k: h for k, h in pins.items() if k <= p["cnL"]["n"]}),
                          ("CN-R", {k: h for k, h in pins.items() if k > p["cnL"]["n"]})):
            if mine:
                boards[b][key] = (mine, set())
    low = {"CN-L", "CN-R"}          # lo que puede ir debajo de la ideaspark
    for ref in MOVABLE:
        if only is not None and ref not in only:
            continue
        b = p["board"][ref]
        if b == 1 and ref not in TOP_OK:
            return None
        x, y, o, s = p["parts"][ref]
        if ref.startswith("U"):
            fp = fp_dip(x, y, o)
        elif ref.startswith("Q"):
            fp = fp_to220(x, y, o, s & 1, bool(s & 2) and standing_ok(ref, b, p))
        else:
            standing = bool(s) and ref in STANDABLE
            fp = fp_axial(ref, x, y, o, standing)
            if ref in UNDER_OK and not standing:
                low.add(ref)
        boards[b - 1][ref] = fp
    _, _, esp_holes = esp(rot)
    # Debajo de la ideaspark, solo lo fino y tumbado; y nada en las dos columnas junto a la antena.
    near_ant = {(x, y) for x in (13, 14) for y in ((H - 2, H - 1, H) if ant_e == H else (1, 2, 3))}
    for b, parts in enumerate(boards):
        taken = set(esp_holes) if b == 0 else set()
        w, hh = ARCH.dims[b]
        for ref, (pins, body) in parts.items():
            for h in list(pins.values()) + list(body):
                if not (1 <= h[0] <= w and 1 <= h[1] <= hh) or h in taken:
                    return None
                if b == 0 and (h in near_ant or (h in UNDER_ESP and ref not in low)):
                    return None
                taken.add(h)
    return boards


def build(p):
    """Cada placa como (piezas, redes, ideaspark o None), o None si algo se pisa o se sale."""
    boards = geometry(p)
    if boards is None:
        return None
    jpins, other_gnd, esp_holes = esp(p["rot"])
    links = set(linked(p))
    link_of = {}
    for k, name in enumerate(p["assignL"] + p["assignR"]):
        link_of.setdefault(name, []).append(k + 1)
    out = []
    for b, parts in enumerate(boards, 1):
        cn = {k: h for key in ("CN-L", "CN-R") if key in parts for k, h in parts[key][0].items()}
        nets = {}
        for name, pins in NETS.items():
            mine = {}
            for pin in pins:
                if board_of(pin, p) != b:
                    continue
                ref, n = pin.split(".")
                mine[pin] = jpins[pin] if ref == "J1" else parts[ref][0][int(n)]
            if mine and name in links:
                reach = [k for k in link_of.get(name, []) if k in cn]
                if not reach:
                    return None             # la red no llega a esta placa
                for k in reach:
                    mine[f"CN.{k}"] = cn[k]
            if mine:
                nets[name] = mine
        out.append((parts, nets, (jpins, other_gnd, esp_holes) if b == 1 else None))
    return out


# --- Trazado de una placa con montaje.py ---
class _Zero(dict):
    def __missing__(self, key):
        return 0


def setup(parts, esp_info, rot=0, dims=(W, H)):
    M.COLS, M.ROWS = dims
    M.PARTS.clear()
    M.PARTS.update(parts)
    M.STRAIGHT_NETS = set()
    M.BARE_DONE = set()
    M.BLOCKED = {}
    M.DONE = {}
    M.DIRS8 = M.DIRS
    M.PAD = 1e5
    M.KEEP_OUT = set()
    M.ESP_BODY = set()
    M.ZONES = [("todo", [])]
    M.ZONE_OF = _Zero()
    M.FIXED[:] = []
    if esp_info:
        jpins, other, holes = esp_info
        M.ESP.clear()
        M.ESP.update(jpins)
        M.ESP_PINS = set(holes)
        M.ESP_OTHER_GND = other
        M.TAPS0 = {other: (jpins["J1.3"], "GND")}
        y_usb = -0.33 if rot == 0 else H + 1.33
        y_ant = H + 4.72 if rot == 0 else -3.72
        M.ESP_OUTLINE = (0.21, min(y_usb, y_ant), 12.79, max(y_usb, y_ant))
        M.ESP_LABEL_AT = (6.5, H / 2)
        M.USB_AT = (6.5, 1.3 if rot == 0 else H - 0.3)
    else:
        M.ESP.clear()
        M.ESP_PINS = set()
        M.TAPS0 = {}
        M.ESP_OUTLINE = None


def route_all_soft(all_nets, wires, nets_order, net_at, any_pin, reserved):
    """Como montaje.route_all, pero si una unión no encuentra camino la deja y sigue con la siguiente red. Devuelve
    cuántas uniones quedaron sin hacer."""
    over, edges_ = {}, {}
    fails = 0

    def mark(name, path):
        for h in path:
            over.setdefault(h, set()).add(name)
        for i in range(len(path) - 1):
            edges_.setdefault(frozenset({path[i], path[i + 1]}), set()).add(name)
    for name in nets_order:
        pins = all_nets[name]
        present = set(pins.values())
        while True:
            parent = {}

            def find(h):
                parent.setdefault(h, h)
                while parent[h] != h:
                    parent[h] = parent[parent[h]]
                    h = parent[h]
                return h
            for w in wires:
                if w[2] == name:
                    p = M.PATHS[w]
                    for h in p[1:]:
                        parent[find(h)] = find(p[0])
            for tap, (on, n) in M.TAPS.items():
                if n == name:
                    parent[find(tap)] = find(on)
            groups = {}
            for h in present:
                groups.setdefault(find(h), set())
            if len(groups) <= 1:
                break
            for h in list(parent) + list(present):
                r = find(h)
                if r in groups:
                    groups[r].add(h)
            ref = pins.get(M.POWER_REF.get(name, ""))
            root = find(ref) if ref in present else max(groups, key=lambda r: (len(groups[r]), min(groups[r])))
            crossing = {h for h, ns in over.items() if ns - {name}}
            xedge = {e for e, ns in edges_.items() if ns - {name}}
            sources = groups[root] - crossing
            targets = set().union(*(g for r, g in groups.items() if r != root)) - crossing
            block = {h for h, n in reserved.items() if n != name}
            block |= {h for h in pins.values() if h not in sources and h not in targets}
            pads = {h for h in any_pin if net_at.get(h) != name}
            block |= {h for h in pads if h in over}
            path = M.shortest(sources, targets, block, crossing | pads, set(), xedge, {h: M.PAD for h in pads})
            if path is None:
                fails += len(groups) - 1
                break
            for end in (path[0], path[-1]):
                M.split_at(wires, name, end)
            w = (path[0], path[-1], name)
            wires.append(w)
            M.PATHS[w] = path
            M.WIRE_ZONE[w] = 0
            mark(name, path)
    return fails


def route(all_nets, orders, seed=1):
    """Prueba varios órdenes de las redes y se queda con el mejor. Devuelve (hilos, uniones sin hacer)."""
    net_at = {h: n for n, pins in all_nets.items() for h in pins.values()}
    any_pin = {h for pins, _ in M.PARTS.values() for h in pins.values()} | M.ESP_PINS
    claims = {}
    for n, pins in all_nets.items():
        for h in pins.values():
            free = [nb for nb in ((h[0] + dx, h[1] + dy) for dx, dy in M.DIRS)
                    if 1 <= nb[0] <= M.COLS and 1 <= nb[1] <= M.ROWS and nb not in any_pin]
            if len(free) == 1:
                claims.setdefault(free[0], set()).add(n)
    reserved = {h: ns.pop() for h, ns in claims.items() if len(ns) == 1}
    names = sorted(all_nets)
    rng = random.Random(seed)
    best = None
    for attempt in range(orders):
        order = names[:]
        if attempt:
            rng.shuffle(order)
        else:
            order.sort(key=lambda n: -len(all_nets[n]))
        wires = []
        M.PATHS.clear()
        M.WIRE_ZONE.clear()
        M.TAPS.clear()
        M.TAPS.update(M.TAPS0)
        fails = route_all_soft(all_nets, wires, order, net_at, any_pin, reserved)
        cost = (20 * fails + len(M.crossings()) + 3 * len(M.over_pads(all_nets)),
                sum(M.path_len(M.PATHS[w]) for w in wires if w in M.PATHS))
        if best is None or cost < best[0]:
            best = (cost, list(wires), dict(M.PATHS), dict(M.WIRE_ZONE), dict(M.TAPS), fails)
    for dst, src in zip((M.PATHS, M.WIRE_ZONE, M.TAPS), best[2:5]):
        dst.clear()
        dst.update(src)
    return best[1], best[5]


def neighbours(nets):
    owner = {h: n for n, pins in nets.items() for h in pins.values()}
    return sum(1 for h, n in owner.items() for d in ((1, 0), (0, 1))
               if owner.get((h[0] + d[0], h[1] + d[1])) not in (None, n))


def score_board(parts, nets, esp_info, rot, dims, orders):
    """(cruces, pasos por encima de isletas, longitud, vecinas, uniones sin hacer) de una placa."""
    setup(parts, esp_info, rot, dims)
    wires, fails = route(nets, orders)
    return (len(M.crossings()), len(M.over_pads(nets)), sum(M.path_len(M.path_of(w)) for w in wires),
            neighbours(nets), fails)


def cost_of(scores, p):
    standing = sum(1 for ref in STANDABLE if p["parts"][ref][3]) + \
        sum(1 for q in ("Q1", "Q2") if p["parts"][q][3] & 2 and standing_ok(q, p["board"][q], p))
    c = 0.0
    for cr, op, length, nb, fails in scores:
        c += cr + 3 * op + length / 400 + nb * 0.03 + 20 * fails
    return c + 0.15 * standing


def evaluate(p, orders=3, cache=None):
    """(coste, [puntuación de cada placa]) o None. cache: {placa: puntuación} de las que no han cambiado."""
    boards = build(p)
    if boards is None:
        return None
    scores = []
    for b, (parts, nets, esp_info) in enumerate(boards, 1):
        if cache and b in cache:
            scores.append(cache[b])
        else:
            scores.append(score_board(parts, nets, esp_info, p["rot"], ARCH.dims[b - 1], orders))
    return cost_of(scores, p), scores


# --- Colocación inicial al azar ---
def random_p(rng, tries=400):
    while True:
        p = {"arch": ARCH.n, "sizes": list(ARCH.sizes), "rot": rng.randint(0, 1),
             "lower": [{"ox": rng.randint(0, W - w), "oy": rng.randint(0, H - h), "mirror": "none"}
                       for w, h in ARCH.dims[1:]],
             "jorder": rng.sample(["J2", "J3", "J4"], 3), "jrev": rng.randint(0, 1),
             "j56": {"x0": rng.randint(14, 18), "order": rng.sample(["J5", "J6"], 2), "rev": rng.randint(0, 1)},
             "sw": {"x1": 15, "x2": 19, "f1": rng.randint(0, 1), "f2": rng.randint(0, 1)},
             "parts": {}, "board": ARCH.default_board(), "assignL": [], "assignR": [],
             "cnL": {"n": 0}, "cnR": {"n": 0}}
        sync_bus(p, rng)
        nl, nr = p["cnL"]["n"], p["cnR"]["n"]
        if rng.random() < 0.5 or nl > 10:
            p["cnL"] = {"o": "v", "n": nl, "x": rng.randint(3, 10), "y": rng.randint(1, H + 1 - nl)}
        else:
            p["cnL"] = {"o": "h", "n": nl, "x": rng.randint(2, 12 - nl), "y": rng.randint(2, H - 1)}
        if rng.random() < 0.5 or nr > 10:
            p["cnR"] = {"o": "v", "n": nr, "x": rng.randint(15, 21), "y": rng.randint(3, H - 1 - nr)}
        else:
            p["cnR"] = {"o": "h", "n": nr, "x": rng.randint(13, 23 - nr), "y": rng.randint(4, H - 3)}
        p["lower"][-1]["mirror"] = rng.choice(["none", "x", "y"])
        if place_randomly(p, rng, tries) and build(p) is not None:
            return p


def place_randomly(p, rng, tries):
    """Va poniendo las piezas que se mueven, de una en una y al azar, donde quepan."""
    placed = []
    for ref in MOVABLE:
        if not place_one(p, ref, rng, tries, placed + [ref]):
            return False
        placed.append(ref)
    return True


def place_one(p, ref, rng, tries, only=None):
    """Pone una pieza al azar en su placa, donde quepa."""
    w, hh = ARCH.dims[p["board"][ref] - 1]
    for _ in range(tries):
        s = rng.randint(0, 3) if ref.startswith("Q") else (1 if ref in STANDABLE and rng.random() < 0.15 else 0)
        p["parts"][ref] = [rng.randint(1, w), rng.randint(1, hh), rng.randrange(4), s]
        if geometry(p, only) is not None:
            return True
    return False


# --- Dibujo ---
# La mejor de la búsqueda del 20/12/2026 (unas tres horas en 23 procesos): tres placas, las tres con las piezas hacia
# arriba; 3 cruces arriba, 16 en la del medio y 0 en la de abajo. La mejor de dos placas se quedó en 23 cruces, con
# 29 piezas y 88 hilos en la de abajo.
BEST = {'arch': 3,
         'sizes': ['5x7', '5x7'],
         'rot': 1,
         'lower': [{'ox': 0, 'oy': 0, 'mirror': 'none'}, {'ox': 0, 'oy': 0, 'mirror': 'none'}],
         'jorder': ['J3', 'J4', 'J2'],
         'jrev': 0,
         'j56': {'x0': 15, 'order': ['J6', 'J5'], 'rev': 0},
         'sw': {'x1': 15, 'x2': 19, 'f1': 0, 'f2': 0},
         'parts': {'R11': [14, 10, 1, 0],
                   'C4': [17, 5, 2, 0],
                   'F3': [13, 16, 0, 0],
                   'R1': [3, 3, 0, 0],
                   'R2': [11, 12, 2, 0],
                   'R13': [9, 4, 1, 0],
                   'U1': [14, 8, 1, 1],
                   'U2': [5, 7, 1, 0],
                   'C1': [4, 2, 0, 1],
                   'C2': [15, 15, 0, 1],
                   'C3': [3, 3, 0, 1],
                   'D1': [1, 16, 0, 0],
                   'D2': [3, 11, 3, 0],
                   'D3': [10, 13, 3, 0],
                   'D4': [9, 5, 2, 0],
                   'D5': [15, 16, 2, 1],
                   'D6': [13, 16, 3, 1],
                   'D7': [17, 2, 1, 0],
                   'D8': [18, 8, 1, 0],
                   'R3': [18, 18, 3, 0],
                   'R4': [10, 5, 3, 0],
                   'R5': [12, 6, 0, 0],
                   'R6': [18, 5, 0, 1],
                   'Q1': [5, 11, 1, 3],
                   'Q2': [11, 6, 1, 3],
                   'R7': [2, 7, 1, 0],
                   'R8': [5, 9, 0, 0],
                   'R9': [15, 9, 1, 0],
                   'R10': [15, 14, 2, 0],
                   'F1': [23, 13, 1, 0],
                   'F2': [22, 14, 2, 1],
                   'D9': [1, 13, 3, 0],
                   'D10': [20, 16, 2, 0],
                   'R12': [22, 1, 2, 0],
                   'D11': [16, 4, 3, 0],
                   'D12': [18, 6, 2, 0]},
         'cnL': {'o': 'h', 'n': 7, 'x': 2, 'y': 6},
         'cnR': {'o': 'v', 'n': 10, 'x': 21, 'y': 4},
         'assignL': ['A (GPIO22)', '+3V3', '+5V', 'GND', 'Entrada, hacia GPIO35', 'B (GPIO27)', 'A·OC, salida de U1'],
         'assignR': ['IN, nodo de los diodos', 'A·5V, borna', 'B·5V, borna', 'IN, borna', 'GND', 'A·OC, borna',
                     'B·OC, salida de U1', 'B·OC, borna', 'A·3V3, borna', 'B·3V3, borna'],
         'board': {'R11': 1,
                   'C4': 1,
                   'F3': 1,
                   'R1': 1,
                   'R2': 1,
                   'R13': 1,
                   'U1': 2,
                   'U2': 2,
                   'C1': 2,
                   'C2': 2,
                   'C3': 2,
                   'D1': 2,
                   'D2': 2,
                   'D3': 2,
                   'D4': 2,
                   'D5': 2,
                   'D6': 2,
                   'D7': 2,
                   'D8': 2,
                   'R3': 2,
                   'R4': 2,
                   'R5': 2,
                   'R6': 2,
                   'Q1': 3,
                   'Q2': 3,
                   'R7': 3,
                   'R8': 3,
                   'R9': 3,
                   'R10': 3,
                   'F1': 3,
                   'F2': 3,
                   'D9': 3,
                   'D10': 3,
                   'R12': 3,
                   'D11': 3,
                   'D12': 3}}


def draw_all(p, orders=60):
    set_arch(p["arch"], p.get("sizes"))
    normalize(p)
    M.CLEAR_DRAWING = True
    boards = build(p)
    assert boards, "BEST no cabe"
    names = ["placa_arriba", "placa_medio", "placa_abajo"] if ARCH.n == 3 else ["placa_arriba", "placa_abajo"]
    total = []
    for (parts, nets, esp_info), fname, dims in zip(boards, names, ARCH.dims):
        setup(parts, esp_info, p["rot"], dims)
        wires, fails = route(nets, orders)
        errors, warnings = M.check(nets, wires)
        if fails:
            errors.append(f"{fails} uniones sin camino")
        total.append((fname, len(nets), len(wires), errors, warnings, sum(M.path_len(M.path_of(w)) for w in wires)))
        M.draw(nets, wires, os.path.join(HERE, f"{fname}.png"))
        M.draw(nets, wires, os.path.join(HERE, f"{fname}_soldadura.png"), mirror=True)
        M.draw(nets, wires, os.path.join(HERE, f"{fname}_piezas.png"), step="piezas")
    return total


def main():
    p = BEST
    if len(sys.argv) > 1:
        p = json.load(open(sys.argv[1]))["p"]
    if p is None:
        print("Falta BEST: lanza antes busca.py")
        return 1
    bad = 0
    for fname, n, nw, errors, warnings, length in draw_all(p):
        print(f"{fname}: {n} redes, {nw} hilos, {length:.0f} agujeros de hilo")
        for w in warnings:
            print("  aviso:", w)
        for e in errors:
            print("  MAL:", e)
        bad += len(errors)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
