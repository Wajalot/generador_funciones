#!/usr/bin/env python3
"""Plan B: el adaptador en una placa perforada nueva, por si la de ahora no sale (Joseba, 19/12/2026).

Mismo esquema y mismas piezas; cambia la colocación, pensada desde el principio para los hilos:

  - la ideaspark tumbada abajo a la izquierda, con el USB en el borde izquierdo y la antena hacia dentro: la fila de
    VIN, GND, GPIO27 y GPIO35 mira a la placa, y la del 3V3, GND y GPIO22, a una franja libre por debajo;
  - la alimentación de las salidas sube por dos columnas, a la derecha: la E' lleva el 3V3 abajo y el 5V arriba (como
    la columna S de la placa de ahora) y la F', el GND. Cada bloque tiene su nodo a la izquierda de ellas, sus diodos
    van del nodo a la columna que toca y su resistencia salta por encima de las dos hasta la borna: las señales llegan
    por la izquierda sin cruzar la alimentación, y el GND de las bornas, por la derecha, tampoco;
  - el 3V3 y el GND de esas columnas llegan por una franja por debajo de la ideaspark; el GPIO22 la rodea por el lado
    del USB;
  - los hilos, solo en fila o en columna (rectos), con los menos cruces posibles.

La colocación de los chips y de los bloques sale de place(p), con los parámetros de BEST (los encontró una búsqueda
con el trazador de montaje.py, probando miles de colocaciones). Usa las funciones de hardware/montaje/montaje.py
(comprobaciones, caminos y dibujo). Dibuja placa_nueva.png (cara de las piezas), placa_nueva_soldadura.png (cara de
soldadura) y placa_nueva_piezas.png.

    python3 hardware/placa_nueva/placa_nueva.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "montaje"))
import montaje as M  # noqa: E402

X0, Y0 = 5, 8          # primer pin de la ideaspark (el del lado del USB, en la fila de abajo)
EDGE = M.COLS          # columna de las bornas
VC, GN = 31, 32        # columna de la alimentación de las salidas (3V3 abajo, 5V arriba) y la del GND

# En el dibujo, cada grupo de señales con su color, para que se vea qué hilos son de la misma red y cuáles se cruzan
GROUPS = [("GPIO22", (0, 215, 255), lambda n: n == "A (GPIO22)"),
          ("GPIO27", (180, 100, 255), lambda n: n == "B (GPIO27)"),
          ("salidas A", (170, 255, 60), lambda n: n.startswith("A·")),
          ("salidas B", (255, 110, 185), lambda n: n.startswith("B·")),
          ("entrada", (40, 90, 255), lambda n: n.startswith(("IN", "Entrada", "CNT", "FILTRO", "PULL-UP"))),
          ("5 V del sensor", (255, 140, 140), lambda n: n == "5 V para el sensor")]
M.LEGEND = [(name, c) for name, c, _ in GROUPS]
M.MARK_CROSSINGS = True


def colour_nets(all_nets):
    for n in all_nets:
        for _, c, match in GROUPS:
            if match(n):
                M.NET_COLOR[n] = c


def chip(ref, o, x, y):
    """DIP-14 con su caja de agujeros abajo a la izquierda en (x, y). o: hacia dónde mira la muesca (N, S, E, W)."""
    if o == "N":
        pins = {k: (x, y + 7 - k) for k in range(1, 8)} | {k: (x + 3, y + k - 8) for k in range(8, 15)}
        box = {(x + i, y + j) for i in range(4) for j in range(7)}
    elif o == "S":
        pins = {k: (x + 3, y + k - 1) for k in range(1, 8)} | {k: (x, y + 14 - k) for k in range(8, 15)}
        box = {(x + i, y + j) for i in range(4) for j in range(7)}
    elif o == "E":
        pins = {k: (x + 7 - k, y + 3) for k in range(1, 8)} | {k: (x + k - 8, y) for k in range(8, 15)}
        box = {(x + i, y + j) for i in range(7) for j in range(4)}
    else:
        pins = {k: (x + k - 1, y) for k in range(1, 8)} | {k: (x + 14 - k, y + 3) for k in range(8, 15)}
        box = {(x + i, y + j) for i in range(7) for j in range(4)}
    M.PARTS[ref] = (pins, box - set(pins.values()))
    return pins, box


def hang(ref, h, d, span):
    """Pieza axial con la patilla 1 junto a h (en la dirección d) y la 2, span agujeros más allá."""
    M.axial(ref, (h[0] + d[0], h[1] + d[1]), (h[0] + d[0] * (span + 1), h[1] + d[1] * (span + 1)))


FIX_LIST = []   # (red, camino, zona, nota) de los hilos decididos de antemano; place() los parte y los pasa a M.FIXED


def wire(name, *corners, zone=1, note=""):
    FIX_LIST.append((name, path(*corners), zone, note))


def stages(refs, nets, j):
    """Dos salidas lógicas (A abajo, en la fila j; B arriba, en la j + 4) con su borna. Por canal: el nodo en la
    columna 27, el 1N5819 de arriba hasta la columna de la alimentación, el de abajo hasta la del GND, y la
    resistencia por encima de las dos, hasta la 35, junto a la borna. El GND de la borna llega por encima del
    bloque, para no cruzar la salida B, que baja por la columna 36."""
    (dha, dla, ra), (dhb, dlb, rb), jref = refs
    for dh, dl, r, y in ((dha, dla, ra, j), (dhb, dlb, rb, j + 4)):
        M.axial(dl, (27, y - 1), (GN, y - 1))
        M.axial(dh, (VC, y + 1), (27, y + 1))
        M.axial(r, (27, y), (35, y))
    M.terminal(jref, EDGE, j, 3)
    wire(nets[0], (35, j), (EDGE, j))
    wire(nets[1], (35, j + 4), (36, j + 4), (36, j + 2), (EDGE, j + 2))
    wire("GND", (GN, j + 6), (EDGE, j + 6), (EDGE, j + 4))


def entrance(y, below):
    """Entrada, junto a la antena: el nodo de los diodos en la columna 28 (fila y), al que se llega desde arriba;
    R12 por encima de las columnas hasta la borna; JP1 y R11 junto a la borna (R11 vuelve por encima a la columna del
    3V3); JP2 y C4, a la izquierda del nodo o debajo (below), con C4 saltando hasta la columna del GND."""
    M.axial("D12", (28, y - 1), (GN, y - 1))
    M.axial("D11", (VC, y + 1), (28, y + 1))
    M.axial("R12", (35, y), (28, y))
    M.header2("JP1", (35, y + 1), (34, y + 1), (33, y + 1))
    M.axial("R11", (34, y + 2), (30, y + 2))
    if below:
        M.header2("JP2", (28, y - 2), (28, y - 3), (28, y - 4))
        M.axial("C4", (29, y - 3), (GN, y - 3))
    else:
        M.header2("JP2", (27, y - 1), (27, y - 2), (27, y - 3))
        M.axial("C4", (28, y - 2), (GN, y - 2))
    M.terminal("J5", EDGE, y, 2)
    wire("IN, borna", (35, y), (EDGE, y))
    wire("GND", (GN, y + 3), (EDGE, y + 3), (EDGE, y + 2))


def to220_down(ref, x, y):
    """TO-220 con el cuerpo hacia abajo."""
    M.PARTS[ref] = ({1: (x, y), 2: (x + 1, y), 3: (x + 2, y)}, {(x + i, y - j) for i in range(3) for j in (1, 2)})


def open_collector(yb):
    """Colector abierto: el canal A en la fila yb, con el MOSFET mirando arriba, y el B en la yb + 5, mirando abajo
    (los dos cuerpos quedan juntos, en medio). Por canal: R7/R9 de la salida de U1 a la puerta, R8/R10 de la puerta a
    masa (debajo de R7/R9), el fusible del drenador hacia la borna y el TVS del drenador a masa. Cada canal tiene su
    fila de GND por fuera, y las dos fuentes se unen por debajo de los MOSFET."""
    ox = 23
    for q, rs, rp, f, d, y, s in (("Q1", "R7", "R8", "F1", "D9", yb, -1), ("Q2", "R9", "R10", "F2", "D10", yb + 5, 1)):
        M.axial(rs, (ox, y), (ox + 4, y))
        (M.to220 if s < 0 else to220_down)(q, ox + 5, y)
        M.axial(rp, (ox + 4, y + s), (ox, y + s))
        M.axial(f, (ox + 8, y + s), (ox + 6, y + s))
        M.axial(d, (ox + 6, y + 2 * s), (ox + 11, y + 2 * s))
        g = y + 3 * s                                   # fila del GND del canal
        wire("GND", (ox, g), (ox + 11, g))
        wire("GND", (ox, y + s), (ox, g))
        wire("GND", (ox + 7, y), (ox + 7, g))
        wire("GND", (ox + 11, y + 2 * s), (ox + 11, g))
    M.terminal("J4", EDGE, yb - 1, 3)
    wire("A·OC, borna", (ox + 8, yb - 1), (EDGE, yb - 1))
    wire("B·OC, borna", (ox + 8, yb + 6), (36, yb + 6), (36, yb + 1), (EDGE, yb + 1))
    wire("GND", (ox + 11, yb + 8), (EDGE, yb + 8), (EDGE, yb + 3))
    wire("GND", (ox + 7, yb + 5), (ox + 7, yb))


def sensor5v(j):
    M.axial("F3", (VC, j), (GN + 1, j))
    M.terminal("J6", EDGE, j, 2)
    wire("5 V para el sensor", (GN + 1, j), (EDGE, j))
    wire("GND", (GN, j + 2), (EDGE, j + 2))


def path(*corners):
    """Agujeros de un camino recto entre esquinas."""
    out = [corners[0]]
    for b in corners[1:]:
        a = out[-1]
        while a != b:
            a = (a[0] + (b[0] > a[0]) - (b[0] < a[0]), a[1] + (b[1] > a[1]) - (b[1] < a[1]))
            out.append(a)
    return out


def finish_fixed():
    """Pasa FIX_LIST a M.FIXED, partiendo cada camino en las patillas de su red y donde acaba otro de su red."""
    all_nets = M.nets()
    for name, p, zone, note in FIX_LIST:
        pins = set(all_nets[name].values()) | ({M.ESP_OTHER_GND} if name == "GND" else set())
        ends = {q[0] for n, q, _, _ in FIX_LIST if n == name and q is not p} | \
               {q[-1] for n, q, _, _ in FIX_LIST if n == name and q is not p}
        cut = [0] + [i for i in range(1, len(p) - 1) if p[i] in pins or p[i] in ends] + [len(p) - 1]
        for i, j in zip(cut, cut[1:]):
            w = (p[i], p[j], name)
            M.FIXED.append((p[i], p[j], name, zone, note))
            M.FIXED_PATH[w] = p[i:j + 1]
            M.FIXED_NOTE[w] = note


def place(p):
    """Coloca todas las piezas y los hilos fijos según los parámetros p. Devuelve False si algo se sale."""
    M.PARTS.clear()
    M.FIXED[:] = []
    M.FIXED_NOTE.clear()
    M.FIXED_PATH.clear()
    FIX_LIST.clear()
    # La ideaspark tumbada: fila de abajo 3V3, GND, ..., GPIO22; fila de arriba VIN, GND, ..., GPIO27, ..., GPIO35.
    # Los chips toman el GND de la fila de arriba (junto a VIN) y la columna del GND, el de la de abajo: la ideaspark
    # une sus dos GND por dentro.
    M.ESP.clear()
    M.ESP.update({"J1.1": (X0, Y0 + 11), "J1.2": (X0, Y0), "J1.3": (X0 + 1, Y0 + 11), "J1.4": (X0 + 13, Y0),
                  "J1.5": (X0 + 5, Y0 + 11), "J1.6": (X0 + 10, Y0 + 11)})
    M.ESP_PINS = {(X0 + i, y) for i in range(15) for y in (Y0, Y0 + 11)}
    M.ESP_OTHER_GND = (X0 + 1, Y0)
    M.ESP_BODY = {(x, y) for x in range(1, X0 + 19) for y in range(Y0, Y0 + 12)}
    M.KEEP_OUT = {(x, y) for x in range(X0 + 15, X0 + 22) for y in range(Y0 - 2, Y0 + 14)}
    M.ESP_OUTLINE = (X0 - 4.3, Y0 - 0.55, X0 + 14 + 4.7, Y0 + 11 + 0.55)
    M.ESP_LABEL_AT = (X0 + 7, Y0 + 5.5)
    M.USB_AT = (X0 - 2.4, Y0 + 5.5)
    M.TAPS0 = {M.ESP_OTHER_GND: (M.ESP["J1.3"], "GND")}
    east = p.get("a", "west") == "east"
    # Bloques del borde derecho: la entrada junto a la antena; encima, las salidas de 3,3 V, las de 5 V, el 5 V del
    # sensor y el colector abierto.
    yi, j3, j5, j6, yb = p["yi"], p["j3"], p["j5"], p["j6"], p["yb"]
    entrance(yi, east)
    stages((("D1", "D2", "R3"), ("D3", "D4", "R4"), "J2"), ("A·3V3, borna", "B·3V3, borna"), j3)
    stages((("D5", "D6", "R5"), ("D7", "D8", "R6"), "J3"), ("A·5V, borna", "B·5V, borna"), j5)
    sensor5v(j6)
    open_collector(yb)
    # Chips, con los condensadores colgados de su patilla de alimentación.
    u2, _ = chip("U2", *p["u2"])
    u1, _ = chip("U1", *p["u1"])
    hang("C3", u2[14], p["c3"], 2)
    hang("C2", u1[14], p["c2"], 1)
    hang("C1", u1[14], p["c1"], 3)
    # Resistencias de las señales.
    hang("R1", u2[1] if p["r1"][0] == 2 else u1[2], p["r1"][1], 4)
    if p["r13"] == "esp":
        M.axial("R13", (X0 + 10, Y0 + 16), (X0 + 10, Y0 + 12))
    else:
        hang("R13", u2[12], p["r13"], 4)
    if p["r2"] == "esp":
        M.axial("R2", (X0 + 5, Y0 + 12), (X0 + 5, Y0 + 16))
    else:
        hang("R2", u2[5] if p["r2"][0] == 2 else u1[9], p["r2"][1], 4)
    if not all(1 <= h[0] <= M.COLS and 1 <= h[1] <= M.ROWS
               for pins, body in M.PARTS.values() for h in list(pins.values()) + list(body)):
        return False
    # Hilos fijos: la franja de abajo, el GPIO22 y las columnas de la derecha.
    wire("+3V3", (X0, Y0), (X0, 2), (VC, 2), (VC, j3 + 5), zone=0, note="por la franja de abajo y la columna E'")
    wire("GND", (X0 + 1, Y0), (X0 + 1, 1), (GN, 1), (GN, yb - 3), zone=0, note="por la franja de abajo y la columna F'")
    if east:
        wire("A (GPIO22)", (X0 + 13, Y0), (X0 + 13, 3), (27, 3), (27, Y0 + 14), zone=0,
             note="por la franja de abajo y junto a la antena")
    else:
        wire("A (GPIO22)", (X0 + 13, Y0), (X0 + 13, Y0 + 1), (3, Y0 + 1), (3, Y0 + 12), zone=0,
             note="por debajo de la ideaspark y por el lado del USB")
    wire("+5V", (VC, j5 + 1), (VC, j6), note="columna E'")
    finish_fixed()
    return True


# Nada está soldado: todo va por caminos rectos (solo fila y columna).
M.STRAIGHT_NETS = set()
M.BARE_DONE = set()
M.BLOCKED = {}
M.DONE = {}
M.DIRS8 = M.DIRS
M.PAD = 1e5           # en una placa nueva, ningún hilo pasa por encima de una isleta de otra red



def route_any(all_nets, wires):
    """Como montaje.route, pero el orden de las redes se baraja entero (también el de las de alimentación): en una
    placa nueva no hay nada tirado de antes, y a veces sale mejor tirar una señal antes que el GND."""
    import random
    net_at = {h: n for n, pins in all_nets.items() for h in pins.values()}
    any_pin = {h for pins, _ in M.PARTS.values() for h in pins.values()} | M.ESP_PINS
    claims = {}
    for n, pins in all_nets.items():
        for h in pins.values():
            free = [nb for nb in ((h[0] + dx, h[1] + dy) for dx, dy in M.DIRS)
                    if 1 <= nb[0] <= M.COLS and 1 <= nb[1] <= M.ROWS and nb not in any_pin and nb not in M.KEEP_OUT]
            if len(free) == 1:
                claims.setdefault(free[0], set()).add(n)
    reserved = {h: ns.pop() for h, ns in claims.items() if len(ns) == 1}
    names = sorted(all_nets)
    rng = random.Random(ROUTE_SEED)
    base = (list(wires), dict(M.PATHS), dict(M.WIRE_ZONE), dict(M.TAPS))
    best = None
    for attempt in range(M.ORDERS):
        order = [n for n in M.POWER] + [n for n in names if n not in M.POWER]
        if attempt:
            order = names[:]
            rng.shuffle(order)
        wires[:] = base[0]
        for dst, src in zip((M.PATHS, M.WIRE_ZONE, M.TAPS), base[1:]):
            dst.clear()
            dst.update(src)
        if not M.route_all(all_nets, wires, order, net_at, any_pin, {}, set(), reserved):
            continue
        cost = (len(M.crossings()) + len(M.over_pads(all_nets)),
                sum(M.path_len(M.PATHS[w]) for w in wires if w in M.PATHS))
        if best is None or cost < best[0]:
            best = (cost, list(wires), dict(M.PATHS), dict(M.WIRE_ZONE), dict(M.TAPS), order)
    if best is None:
        raise SystemExit("No hay camino para todas las redes")
    wires[:] = best[1]
    for dst, src in zip((M.PATHS, M.WIRE_ZONE, M.TAPS), best[2:5]):
        dst.clear()
        dst.update(src)


ROUTE_SEED = 1
M.route = route_any

BEST = {"a": "east", "yi": 17, "u2": ("W", 20, 25), "u1": ("W", 13, 44), "r13": "esp", "r2": "esp",
        "r1": (1, (0, -1)), "j3": 24, "j5": 33, "j6": 40, "yb": 46, "c1": (-1, 0), "c2": (0, 1), "c3": (-1, 0)}
# lo mejor que encontró la búsqueda (20/12/2026): 15 cruces, 7 de ellos con el GND, y ningún hilo por encima de
# una isleta de otra red


def evaluate(p, orders=3):
    """(coste, cruces, pasos por encima de isletas, longitud) de una colocación, o None si no vale."""
    if not place(p):
        return None
    M.ORDERS = orders
    try:
        all_nets, wires = M.plan()
    except SystemExit:
        return None
    errors, _ = M.check(all_nets, wires)
    if errors:
        return None
    cross = len(M.crossings())
    pads = len(M.over_pads(all_nets))
    length = sum(M.path_len(M.path_of(w)) for w in wires)
    return (cross + 3 * pads + length / 500, cross, pads, length)


def main():
    place(BEST)
    M.ORDERS = 60
    all_nets, wires = M.plan()
    errors, warnings = M.check(all_nets, wires)
    bridges = sum(1 for w in wires if len(M.path_of(w)) == 2 and M.math.dist(w[0], w[1]) == 1)
    length = sum(M.path_len(M.path_of(w)) for w in wires)
    print(f"{len(all_nets)} redes, {len(wires)} uniones ({bridges} puentes y {len(wires) - bridges} hilos, "
          f"{length:.0f} agujeros de hilo).")
    for w in warnings:
        print("aviso:", w)
    for e in errors:
        print("MAL:", e)
    colour_nets(all_nets)
    M.draw(all_nets, wires, os.path.join(HERE, "placa_nueva.png"))
    M.draw(all_nets, wires, os.path.join(HERE, "placa_nueva_soldadura.png"), mirror=True)
    M.draw(all_nets, wires, os.path.join(HERE, "placa_nueva_piezas.png"), step="piezas")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
