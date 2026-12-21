#!/usr/bin/env python3
"""Plano de montaje del adaptador en la placa perforada de 10 x 15 cm (37 columnas x 55 filas).

Coloca las piezas en los agujeros, deduce los hilos y puentes que hacen falta (el GND, con un
árbol de mínima longitud de hilos rectos; lo demás, con caminos de agujero en agujero) y
comprueba, contra la lista de conexiones del esquema (hardware/adaptador/comprueba_red.py), que
no falta ni sobra ninguna conexión, que ningún agujero junta redes distintas y que no hay piezas
encima de otras. Dibuja la placa en montaje.png. Las coordenadas son (columna, fila): la columna 1 es la de la izquierda y la
fila 1, la de abajo (los números impresos en la placa suben hacia arriba).

    python3 hardware/montaje/montaje.py
"""
import itertools
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "adaptador"))
from comprueba_red import EXPECTED_PERFORADA as EXPECTED  # noqa: E402  (J1 as the 6-pin header)

COLS, ROWS = 37, 55


def col_name(x):
    """Letra impresa de la columna x. La placa recorre A-Z y vuelve a empezar en A (supuesto: la
    primera letra es la A de la columna 1); en la segunda vuelta se pone una tilde."""
    return chr(64 + x) if x <= 26 else chr(64 + x - 26) + "'"


def hole_name(h):
    return f"{col_name(h[0])}-{h[1]}"


# --- La ideaspark, con sus patillas en las columnas 4 y 15 (D y O) y la fila 4 en el extremo del USB ---
# Es donde quedó soldada el 18/12/2026 (el primer plano la ponía en C y N, desde la fila 3).
ESP_LEFT, ESP_RIGHT, ESP_Y0 = 4, 15, 4
ESP = {  # J1 del esquema: patilla -> agujero
    "J1.1": (ESP_LEFT, ESP_Y0),          # VIN
    "J1.2": (ESP_RIGHT, ESP_Y0),         # 3V3
    "J1.3": (ESP_RIGHT, ESP_Y0 + 1),     # GND
    "J1.4": (ESP_RIGHT, ESP_Y0 + 13),    # GPIO22
    "J1.5": (ESP_LEFT, ESP_Y0 + 5),      # GPIO27
    "J1.6": (ESP_LEFT, ESP_Y0 + 10),     # GPIO35
}
ESP_BODY = {(x, y) for x in range(ESP_LEFT, ESP_RIGHT + 1) for y in range(ESP_Y0, ESP_Y0 + 15)}
ESP_OTHER_GND = (ESP_LEFT, ESP_Y0 + 1)     # el otro GND de la placa, que el esquema no usa
# Para el dibujo: el contorno de la placa (32 x 60 mm, en agujeros: 11 mm por el USB y 12 por la antena) y los rótulos.
ESP_OUTLINE = (ESP_LEFT - 0.55, ESP_Y0 - 4.3, ESP_RIGHT + 0.55, ESP_Y0 + 14 + 4.7)
ESP_LABEL_AT = ((ESP_LEFT + ESP_RIGHT) / 2, ESP_Y0 + 11)
USB_AT = ((ESP_LEFT + ESP_RIGHT) / 2, ESP_Y0 - 3.4)
KEEP_OUT = {(x, y) for x in range(1, ESP_RIGHT + 3) for y in range(ESP_Y0 + 15, ESP_Y0 + 22)}   # antena


def hole_row(a, b):
    """Agujeros entre a y b (sin ellos), en línea recta."""
    (x1, y1), (x2, y2) = a, b
    n = max(abs(x2 - x1), abs(y2 - y1))
    return {(x1 + (x2 - x1) * i // n, y1 + (y2 - y1) * i // n) for i in range(1, n)}


PARTS = {}   # ref -> (patillas {n: agujero}, cuerpo {agujeros})


def axial(ref, a, b):
    PARTS[ref] = ({1: a, 2: b}, hole_row(a, b))


def dip(ref, x, ytop):
    pins = {k: (x, ytop - (k - 1)) for k in range(1, 8)}
    pins.update({14 - j: (x + 3, ytop - j) for j in range(7)})
    body = {(x + i, ytop - j) for i in range(4) for j in range(7)} - set(pins.values())
    PARTS[ref] = (pins, body)


def to220(ref, x, y):
    PARTS[ref] = ({1: (x, y), 2: (x + 1, y), 3: (x + 2, y)}, {(x + i, y + j) for i in range(3) for j in (1, 2)})


def terminal(ref, x, y0, n):
    """Borna con las patillas en la columna x. El cuerpo sale a los dos lados de las patillas: hacia dentro tapa la
    columna de al lado, y hacia fuera, el borde de la placa (por eso van en la última columna)."""
    pins = {k + 1: (x, y0 + 2 * k) for k in range(n)}
    PARTS[ref] = (pins, {(xx, yy) for xx in (x - 1, x) for yy in range(y0 - 1, y0 + 2 * n - 1)} - set(pins.values()))


def header2(ref, a, b, park):
    """Dos pines para un jumper. Quitado, el jumper se queda colgado de un pin y su otra mitad ocupa el agujero park,
    que tiene que estar libre."""
    PARTS[ref] = ({1: a, 2: b}, {park})


# ----------------------------------------------------------------------------------------------
# Colocación. Cada fila de salida lógica ocupa 2 filas, como las bornas (paso de 5,08 mm).
# ----------------------------------------------------------------------------------------------
G, V = 18, 19          # columnas de masa y de alimentación de las tiras de salida
# Entre el grupo de un canal y el del otro queda una fila vacía: así ningún nodo del A queda junto a uno del B.
for (d_hi, d_lo, r, r0, hi_y) in (("D1", "D2", "R3", 3, "+3V3"), ("D3", "D4", "R4", 6, "+3V3"),
                                  ("D5", "D6", "R5", 9, "+5V"), ("D7", "D8", "R6", 12, "+5V")):
    axial(d_hi, (V, r0), (V + 4, r0))               # cátodo (1) a la alimentación, ánodo (2) al nodo
    axial(d_lo, (V + 4, r0 + 1), (G, r0 + 1))       # cátodo (1) al nodo, ánodo (2) a masa
    axial(r, (V + 5, r0 + 1), (V + 9, r0 + 1))      # 1 al nodo, 2 a la borna

dip("U2", 22, 23)
dip("U1", 28, 23)

terminal("J2", COLS, 5, 3)
terminal("J3", COLS, 11, 3)
terminal("J6", COLS, 17, 2)
terminal("J4", COLS, 35, 3)
terminal("J5", COLS, 27, 2)



# --- Resto de piezas ---
axial("R1", (ESP_RIGHT + 1, ESP_Y0 + 13), (ESP_RIGHT + 1, ESP_Y0 + 9))   # 100 k: GPIO22 a masa, pegada a su pin
axial("R2", (ESP_LEFT - 1, ESP_Y0 + 5), (ESP_LEFT - 1, ESP_Y0 + 1))     # 100 k: GPIO27 a masa, pegada a su pin
axial("R13", (22, 15), (18, 15))     # 330: salida del contador (U2.12) hacia GPIO35, bajo U2
axial("C3", (26, 23), (26, 21))      # 100 nF junto a U2 (patas a 5,08 mm)
axial("C1", (31, 25), (28, 25))      # 100 nF junto a U1
axial("C2", (32, 23), (32, 22))      # 10 uF: el + (1) hacia U1.14
axial("F3", (33, 17), (35, 17))      # fusible de la borna de 5 V

# Colector abierto A y B: R7/R9 (330), R8/R10 (100 k), Q, F, D (TVS)
# F2 quedó soldado con un agujero más de separación que F1 (E'-47 en lugar de D'-47; Joseba, 19/12/2026).
for q, rs, rp, f, d, ox, yb, fo in (("Q1", "R7", "R8", "F1", "D9", 22, 40, 8),
                                    ("Q2", "R9", "R10", "F2", "D10", 22, 48, 9)):
    axial(rs, (ox, yb), (ox + 4, yb))
    to220(q, ox + 5, yb)
    axial(rp, (ox + 4, yb - 1), (ox + 4, yb - 5))     # 1 junto a R7.2 (puerta), no junto al drenador
    axial(f, (ox + fo, yb - 1), (ox + 6, yb - 1))      # 1 hacia la borna, 2 al drenador
    axial(d, (ox + 6, yb - 2), (ox + 11, yb - 2))      # cátodo (1) al drenador, ánodo (2) a masa

# Entrada del contador
axial("R12", (24, 29), (20, 29))     # 10 k: 1 hacia la borna, 2 al nodo de los diodos
axial("D11", (19, 33), (19, 29))     # cátodo a +3V3, ánodo al nodo
axial("D12", (19, 28), (19, 24))     # cátodo al nodo, ánodo a masa
header2("JP1", (24, 30), (24, 31), (24, 32))   # PULL-UP: 1 a la entrada, 2 hacia R11; quitado, colgado de 2
axial("R11", (25, 31), (29, 31))     # 10 k: 1 hacia JP1, 2 a +3V3
header2("JP2", (18, 29), (17, 29), (16, 29))   # FILTRO: 1 al nodo, 2 al condensador; quitado, colgado de 2
axial("C4", (17, 28), (17, 26))      # 100 nF a masa


# ----------------------------------------------------------------------------------------------
# Redes, comprobaciones, hilos y dibujo
# ----------------------------------------------------------------------------------------------
def pin_hole(ref, pin):
    return ESP[f"{ref}.{pin}"] if ref == "J1" else PARTS[ref][0][int(pin)]


def nets():
    out = {}
    for name, pins in EXPECTED.items():
        out[name] = {p: pin_hole(*p.split(".")) for p in pins.split()}
    return out


def kind(name):
    if name == "GND":
        return "gnd"
    if name == "+5V":
        return "p5"
    if name == "+3V3":
        return "p3"
    return "sig"


def spanning_tree(holes):
    """Árbol de mínima longitud entre los agujeros de una red (Kruskal)."""
    pts = sorted(set(holes))
    edges = sorted((math.dist(a, b), a, b) for a, b in itertools.combinations(pts, 2))
    parent = {p: p for p in pts}

    def find(p):
        while parent[p] != p:
            parent[p] = parent[parent[p]]
            p = parent[p]
        return p
    tree = []
    for d, a, b in edges:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
            tree.append((a, b))
    return tree


def check(all_nets, wires):
    errors, warnings = [], []
    owner = {}
    for name, pins in all_nets.items():
        for pin, h in pins.items():
            if h in owner and owner[h] != name:
                errors.append(f"El agujero {hole_name(h)} junta {owner[h]} y {name} ({pin})")
            owner[h] = name
            if not (1 <= h[0] <= COLS and 1 <= h[1] <= ROWS):
                errors.append(f"{pin} se sale de la placa: {h}")
            if h in ESP_BODY and not pin.startswith("J1."):
                errors.append(f"{pin} cae debajo de la ideaspark: {hole_name(h)}")
            if h in KEEP_OUT:
                errors.append(f"{pin} está en la zona de la antena: {hole_name(h)}")
    bodies = {}
    for ref, (pins, body) in PARTS.items():
        for h in body:
            if h in ESP_BODY or h in KEEP_OUT:
                errors.append(f"El cuerpo de {ref} cae en la ideaspark o la antena: {hole_name(h)}")
            if h in owner:
                errors.append(f"El cuerpo de {ref} tapa el agujero {hole_name(h)} ({owner[h]})")
            if h in bodies:
                errors.append(f"Los cuerpos de {ref} y {bodies[h]} se pisan en {hole_name(h)}")
            bodies[h] = ref
    # Ningún hilo por la zona de la antena (se mira la recta entre sus dos agujeros).
    for w in wires:
        a, b, name = w
        if w in PATHS:
            pts = PATHS[w]
        else:
            n = 4 * max(abs(b[0] - a[0]), abs(b[1] - a[1]))
            pts = [(round(a[0] + (b[0] - a[0]) * i / n), round(a[1] + (b[1] - a[1]) * i / n)) for i in range(n + 1)]
        if any(h in KEEP_OUT for h in pts):
            errors.append(f"El hilo {hole_name(a)} – {hole_name(b)} ({name}) pasa por la zona de la antena")
    # Los hilos de filas y columnas: nunca por una patilla de otra red ni por un agujero tapado; se cuentan los cruces.
    net_at = {h: n for n, pins in all_nets.items() for h in pins.values()}
    any_pin = {h for pins, _ in PARTS.values() for h in pins.values()} | ESP_PINS
    for w, path in PATHS.items():
        if w[2] not in STRAIGHT_NETS and any(h in BLOCKED for h in path):
            errors.append(f"El hilo {hole_name(w[0])} – {hole_name(w[1])} ({w[2]}) pasa por un agujero tapado")
    op = over_pads(all_nets)
    warnings.append(f"{len(op)} pasos de un hilo aislado por encima de una isleta de otra red"
                    + (": " + ", ".join(f"{hole_name(h)} ({w[2]})" for w, h in op) if op else ""))
    cross = sorted(crossings())
    warnings.append(f"{len(cross)} cruces entre hilos nuevos de redes distintas"
                    + (": " + ", ".join(hole_name(h) for h in cross) if cross else ""))
    # Las redes reconstruidas con los hilos tienen que ser las del esquema.
    parent = {}

    def find(h):
        parent.setdefault(h, h)
        while parent[h] != h:
            parent[h] = parent[parent[h]]
            h = parent[h]
        return h
    for pins in all_nets.values():
        for h in pins.values():
            find(h)
    for a, b, _ in wires:
        parent[find(a)] = find(b)
    for tap, (on, _) in TAPS.items():
        parent[find(tap)] = find(on)
    groups = {}
    for pins in all_nets.values():
        for p, h in pins.items():
            groups.setdefault(find(h), set()).add(p)
    want = {frozenset(p.keys()) for p in all_nets.values()}
    got = {frozenset(g) for g in groups.values()}
    for g in want - got:
        errors.append(f"Falta unir: {' '.join(sorted(g))}")
    for g in got - want:
        errors.append(f"Sobra una unión: {' '.join(sorted(g))}")
    # Agujeros vecinos de redes distintas: solo un aviso, para soldar con cuidado.
    near = 0
    for h, n in owner.items():
        for d in ((1, 0), (0, 1)):
            o = owner.get((h[0] + d[0], h[1] + d[1]))
            if o is not None and o != n:
                near += 1
    warnings.append(f"{near} pares de patillas vecinas de redes distintas (cuidado al soldar)")
    return errors, warnings


def corners(path):
    """Agujeros donde el camino dobla."""
    return [path[i] for i in range(1, len(path) - 1)
            if (path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]) !=
               (path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1])]


def bare_ok(all_nets, w):
    """Si un hilo se puede hacer con una patilla sobrante, sin aislar: solo pasa por agujeros sin patilla (o con una
    de su misma red) y por los que no pasa ningún hilo de otra red. Los rectos del primer plano, además, tienen que ir
    por una fila o una columna; los de filas y columnas, como mucho con una esquina y sin pasar de BARE_MAX agujeros."""
    a, b, name = w
    path = path_of(w)
    if len(path) == 2 and abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1:
        return False                      # puente
    if any(not (1 <= h[0] <= COLS and 1 <= h[1] <= ROWS) for h in path):
        return False
    if w in PATHS:
        if len(corners(path)) > 1 or len(path) - 1 > BARE_MAX:
            return False
    elif a[0] != b[0] and a[1] != b[1]:
        return False
    net_at = {h: n for n, pins in all_nets.items() for h in pins.values()}
    net_at.setdefault(ESP_OTHER_GND, "GND")       # el otro GND de la ideaspark, sin usar en el esquema
    others = {h for ow, p in PATHS.items() if ow[2] != name for h in p}
    for h in path[1:-1]:
        if h in net_at:
            if net_at[h] != name:
                return False
        elif h in ESP_PINS or h in others or h in BLOCKED:
            return False
    return True


# Zonas de la placa. Se sueldan primero todas las piezas; después, cada red de alimentación se tira por tramos (uno por
# zona, y se mide al acabar cada uno) y las señales por tandas (una por zona, cada una con su prueba).
ZONES = [
    ("chips e ideaspark", ["J1", "U1", "U2", "C1", "C2", "C3", "R1", "R2"]),
    ("salidas de 3,3 y 5 V", ["D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "R3", "R4", "R5", "R6", "J2", "J3"]),
    ("entrada y 5 V del sensor", ["R11", "R12", "R13", "D11", "D12", "C4", "JP1", "JP2", "J5", "F3", "J6"]),
    ("colector abierto", ["Q1", "Q2", "R7", "R8", "R9", "R10", "F1", "F2", "D9", "D10", "J4"]),
]
ZONE_OF = {ref: k for k, (_, refs) in enumerate(ZONES) for ref in refs}
SOLDERED = {r for _, refs in ZONES for r in refs}   # todas, soldadas el 18/12/2026
POWER = ["GND", "+5V", "+3V3"]
POWER_REF = {"GND": "J1.3", "+5V": "J1.1", "+3V3": "J1.2"}   # donde se deja fija una punta del polímetro
POWER_LABEL = {"GND": "el GND de la ideaspark", "+5V": "el VIN de la ideaspark", "+3V3": "el 3V3 de la ideaspark"}
WIRE_ZONE = {}   # (a, b, red) -> zona (tramo o tanda) en la que se suelda

# Uniones decididas en la placa, que el plan respeta en vez de calcularlas: (a, b, red, zona, nota).
FIXED = [
    ((18, 4), (18, 7), "GND", 0, "hecho el 18/12/2026"),
    ((18, 7), (18, 10), "GND", 0, "hecho el 18/12/2026"),
    ((18, 10), (18, 13), "GND", 0, "hecho el 18/12/2026"),
    ((16, 13), (18, 13), "GND", 0, "hecho el 18/12/2026"),
    # Joseba, 19/12/2026: la ideaspark va a la patilla de la columna R por la fila 5, en lugar de a P-13.
    ((15, 5), (18, 5), "GND", 0, "en R-5, soldado sobre la patilla de la columna R; ojo con S-5, al lado, por donde "
                                 "pasa la patilla desnuda del +3V3"),
    # Joseba, 19/12/2026: de J5 a J4 por fuera de las bornas, junto al borde, en lugar de G'-38 – K'-29.
    ((37, 29), (37, 39), "GND", 3, "por fuera de las bornas, entre ellas y el borde de la placa"),
    ((19, 3), (19, 6), "+3V3", 1, "hecho el 18/12/2026"),
    ((19, 9), (19, 12), "+5V", 1, "hecho el 18/12/2026"),
]
FIXED_NOTE = {(a, b, n): note for a, b, n, _, note in FIXED}
FIXED_PATH = {((37, 29), (37, 39), "GND"): [(37, 29), (38, 29), (38, 39), (37, 39)]}
# Redes ya tiradas y comprobadas en la placa: red -> fecha.
DONE = {"GND": "19/12/2026"}
# Redes que se tiraron con el primer plano (árbol de longitud mínima, hilos rectos). Las demás van por filas y
# columnas (route).
STRAIGHT_NETS = {"GND"}
# Agujeros sin patilla donde un hilo se suelda sobre la patilla sobrante de otro: agujero -> (punta de ese otro, red).
TAPS0 = {(18, 5): ((18, 4), "GND")}
TAPS = dict(TAPS0)
# Patillas desnudas ya soldadas: los agujeros por los que pasan quedan ocupados. Los demás hilos del GND son
# negros, aislados (foto del 19/12/2026): se puede pasar por encima.
BARE_DONE = {((18, 4), (18, 7), "GND"), ((18, 7), (18, 10), "GND"), ((18, 10), (18, 13), "GND"),
             ((16, 13), (18, 13), "GND"), ((15, 5), (18, 5), "GND"), ((28, 23), (28, 25), "GND"),
             ((19, 3), (19, 6), "+3V3"), ((19, 9), (19, 12), "+5V")}
# Agujeros por los que no puede pasar ningún hilo nuevo.
BLOCKED = {(29, 46): "una gota de estaño suelta, que no toca nada (19/12/2026)"}
PATHS = {}   # (a, b, red) -> agujeros por los que pasa el hilo, de a a b (los rectos no lo llevan)
ESP_PINS = {(x, y) for x in (ESP_LEFT, ESP_RIGHT) for y in range(ESP_Y0, ESP_Y0 + 15)}
STEP, BEND, CROSS = 1.0, 0.3, 5.0    # coste de un paso (en diagonal, x1,41), de una esquina y de un cruce
ORDERS = 60                          # órdenes de redes que se prueban; se queda el de menos cruces
PAD = 30.0                           # coste de pasar, aislado, por encima de una isleta ya soldada de otra red
BARE_MAX = 10                        # agujeros que da de sí una patilla sobrante, más o menos


def path_of(w):
    """Agujeros por los que pasa un hilo, de punta a punta."""
    if w in PATHS:
        return PATHS[w]
    a, b, _ = w
    return [a] + sorted(hole_row(a, b), key=lambda h: math.dist(a, h)) + [b]


def plan():
    """Hilos por zonas: en cada red, el tramo de una zona une sus patillas con lo de las zonas anteriores. Así cada
    tramo se puede medir en cuanto está soldado. El GND, con un árbol de longitud mínima (Kruskal) de hilos rectos,
    que es como se soldó; las demás redes, por filas y columnas (route)."""
    all_nets = nets()
    wires = []
    WIRE_ZONE.clear()
    PATHS.clear()
    TAPS.clear()
    TAPS.update(TAPS0)
    for a, b, n, k, _ in FIXED:
        wires.append((a, b, n))
        WIRE_ZONE[(a, b, n)] = k
        if (a, b, n) in FIXED_PATH:
            PATHS[(a, b, n)] = FIXED_PATH[(a, b, n)]
    for name, pins in all_nets.items():
        if name not in STRAIGHT_NETS:
            continue
        parent = {}

        def find(h):
            parent.setdefault(h, h)
            while parent[h] != h:
                parent[h] = parent[parent[h]]
                h = parent[h]
            return h
        for a, b, n in wires:
            if n == name:
                parent[find(a)] = find(b)
        for tap, (on, n) in TAPS.items():
            if n == name:
                parent[find(tap)] = find(on)
        present = set()
        for k in range(len(ZONES)):
            present |= {h for p, h in pins.items() if ZONE_OF[p.split(".")[0]] == k}
            pts = sorted(present)
            for d, a, b in sorted((math.dist(a, b), a, b) for a, b in itertools.combinations(pts, 2)):
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent[ra] = rb
                    wires.append((a, b, name))
                    WIRE_ZONE[(a, b, name)] = k
    route(all_nets, wires)
    return all_nets, wires


DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))
DIRS8 = DIRS + ((1, 1), (1, -1), (-1, 1), (-1, -1))


def route(all_nets, wires):
    """Tira los hilos de las redes que no son de STRAIGHT_NETS de agujero en agujero (en fila, en columna o en
    diagonal), solo por agujeros sin patilla, y con los menos cruces posibles con los hilos de otras redes. Va red a
    red y, en cada red, zona a zona: une las patillas de la zona con lo ya tirado por el camino más barato (Dijkstra;
    cuentan la longitud, las esquinas y, mucho más, los cruces). Un hilo puede acabar a mitad de otro de su red: ahí
    se parte en dos. Prueba ORDERS órdenes de redes y se queda con el de menos cruces (y, a igualdad, el más corto)."""
    import random
    net_at = {h: n for n, pins in all_nets.items() for h in pins.values()}
    any_pin = {h for pins, _ in PARTS.values() for h in pins.values()} | ESP_PINS
    lead = {h: w[2] for w in BARE_DONE for h in path_of(w)[1:-1]}   # agujero -> red de la patilla desnuda
    lead_edges = {frozenset({p[i], p[i + 1]}) for p in map(path_of, BARE_DONE) for i in range(len(p) - 1)}
    # Una patilla con un solo agujero libre al lado se queda ese agujero para su red: si no, otro hilo la encierra.
    claims = {}
    for n, pins in all_nets.items():
        for h in pins.values():
            free = [nb for nb in ((h[0] + dx, h[1] + dy) for dx, dy in DIRS8)
                    if 1 <= nb[0] <= COLS and 1 <= nb[1] <= ROWS and nb not in any_pin and nb not in KEEP_OUT
                    and nb not in BLOCKED and nb not in lead]
            if len(free) == 1:
                claims.setdefault(free[0], set()).add(n)
    reserved = {h: ns.pop() for h, ns in claims.items() if len(ns) == 1}

    def spread(name):
        hs = list(all_nets[name].values())
        return max(h[0] for h in hs) - min(h[0] for h in hs) + max(h[1] for h in hs) - min(h[1] for h in hs)
    power = [n for n in POWER if n not in STRAIGHT_NETS]
    signals = sorted((n for n in all_nets if n not in POWER and n not in STRAIGHT_NETS), key=spread)
    rng = random.Random(1)
    base = (list(wires), dict(PATHS), dict(WIRE_ZONE), dict(TAPS))
    best = None
    for attempt in range(ORDERS):
        order = power + signals
        if attempt:
            sig = signals[:]
            rng.shuffle(sig)
            order = power + sig
        wires[:] = base[0]
        for dst, src in zip((PATHS, WIRE_ZONE, TAPS), base[1:]):
            dst.clear()
            dst.update(src)
        if not route_all(all_nets, wires, order, net_at, any_pin, lead, lead_edges, reserved):
            continue
        cost = (len(crossings()) + len(over_pads(all_nets)), sum(path_len(PATHS[w]) for w in wires if w in PATHS))
        if best is None or cost < best[0]:
            best = (cost, list(wires), dict(PATHS), dict(WIRE_ZONE), dict(TAPS))
    if best is None:
        raise SystemExit("No hay camino para todas las redes")
    wires[:] = best[1]
    for dst, src in zip((PATHS, WIRE_ZONE, TAPS), best[2:]):
        dst.clear()
        dst.update(src)


def path_len(p):
    return sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))


def diag_edge(a, b):
    """La diagonal que se cruza con el paso en diagonal de a a b."""
    return frozenset({(b[0], a[1]), (a[0], b[1])})


def crossing_wires():
    """Cada cruce, como (agujero que lo nombra, punto donde se dibuja, hilos que pasan por él)."""
    at, diag = {}, {}
    for w, p in PATHS.items():
        if w[2] in STRAIGHT_NETS:
            continue
        for h in p:
            at.setdefault(h, set()).add(w)
        for i in range(len(p) - 1):
            if p[i][0] != p[i + 1][0] and p[i][1] != p[i + 1][1]:
                diag.setdefault(frozenset({p[i], p[i + 1]}), set()).add(w)
    out = [(h, h, ws) for h, ws in at.items() if len({w[2] for w in ws}) > 1]
    for e, ws in diag.items():
        a, b = sorted(e)
        other = diag.get(diag_edge(a, b), set())
        if {w[2] for w in other} - {w[2] for w in ws} and a < min(diag_edge(a, b)):
            out.append((a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), ws | other))
    return out


def crossings():
    """Cruces entre hilos de filas y columnas de redes distintas: en un agujero, o en aspa entre cuatro agujeros."""
    return [h for h, _, _ in crossing_wires()]


def over_pads(all_nets):
    """(hilo, agujero) de cada isleta de otra red (o patilla desnuda ya soldada) por encima de la que pasa un hilo."""
    net_at = {h: n for n, pins in all_nets.items() for h in pins.values()}
    any_pin = {h for pins, _ in PARTS.values() for h in pins.values()} | ESP_PINS
    lead = {h: w[2] for w in BARE_DONE for h in path_of(w)[1:-1]}
    return [(w, h) for w, p in PATHS.items() if w[2] not in STRAIGHT_NETS for h in p[1:-1]
            if (h in any_pin and net_at.get(h) != w[2]) or (h in lead and lead[h] != w[2])]


def route_all(all_nets, wires, nets_order, net_at, any_pin, lead, lead_edges, reserved):
    """Tira las redes en este orden. Devuelve False si alguna no encuentra camino."""
    over, diag, edges = {}, {}, {}

    def mark(name, path):
        for h in path:
            over.setdefault(h, set()).add(name)
        for i in range(len(path) - 1):
            edges.setdefault(frozenset({path[i], path[i + 1]}), set()).add(name)
        for i in range(len(path) - 1):
            if path[i][0] != path[i + 1][0] and path[i][1] != path[i + 1][1]:
                diag.setdefault(frozenset({path[i], path[i + 1]}), set()).add(name)
    for w in wires:
        if w in PATHS and w[2] not in STRAIGHT_NETS:
            mark(w[2], PATHS[w])
    for name, k in [(n, k) for n in nets_order for k in range(len(ZONES))]:
        pins = all_nets[name]
        present = {h for p, h in pins.items() if ZONE_OF[p.split(".")[0]] <= k}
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
                    p = path_of(w)
                    for h in p[1:]:
                        parent[find(h)] = find(p[0])
            for tap, (on, n) in TAPS.items():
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
            ref = pins.get(POWER_REF.get(name, ""))
            tree_root = find(ref) if ref in present else max(groups, key=lambda r: (len(groups[r]), min(groups[r])))
            crossing = {h for h, ns in over.items() if ns - {name}}
            xdiag = {e for e, ns in diag.items() if ns - {name}}
            xedge = {e for e, ns in edges.items() if ns - {name}}
            sources = groups[tree_root] - crossing
            targets = set().union(*(g for r, g in groups.items() if r != tree_root)) - crossing
            block = set(KEEP_OUT) | set(BLOCKED)
            block |= {h for h, n in reserved.items() if n != name}
            block |= {h for h in pins.values() if h not in sources and h not in targets}
            # Lo de la red que aún no entra en esta zona (una patilla desnuda ya soldada): ni se pasa por encima.
            block |= {h for w in wires if w[2] == name for h in path_of(w)} - sources - targets
            pads = {h for h in any_pin if net_at.get(h) != name} | {h for h, n in lead.items() if n != name}
            block |= {h for h in pads if h in over}       # por encima de una isleta, como mucho un hilo
            path = shortest(sources, targets, block, crossing | pads, xdiag, xedge | lead_edges,
                            {h: PAD for h in pads})
            if path is None:
                return False
            for end in (path[0], path[-1]):
                split_at(wires, name, end)
            w = (path[0], path[-1], name)
            wires.append(w)
            PATHS[w] = path
            WIRE_ZONE[w] = k
            mark(name, path)
    return True


def shortest(sources, targets, block, crossing, xdiag, xedge, extra=None):
    """Camino más barato de agujero en agujero (fila, columna o diagonal) desde sources hasta targets. Un cruce con
    otro hilo se pasa recto, sin doblar en él, y nunca se va montado encima de otro hilo (xedge: sus tramos)."""
    import heapq
    heap = [(0.0, s, -1) for s in sorted(sources)]
    heapq.heapify(heap)
    best, prev = {}, {}
    for s in sources:
        best[(s, -1)] = 0.0
    while heap:
        d, h, dr = heapq.heappop(heap)
        if best.get((h, dr), math.inf) < d:
            continue
        if h in targets:
            path, state = [h], (h, dr)
            while state in prev:
                state = prev[state]
                path.append(state[0])
            return path[::-1]
        for nd, (dx, dy) in enumerate(DIRS8):
            if h in crossing and dr not in (-1, nd):
                continue
            nh = (h[0] + dx, h[1] + dy)
            if not (1 <= nh[0] <= COLS and 1 <= nh[1] <= ROWS) or nh in block or nh in sources:
                continue
            if frozenset({h, nh}) in xedge:
                continue
            c = d + STEP * (1.414 if dx and dy else 1.0) + (BEND if dr not in (-1, nd) else 0)
            if nh in crossing:
                c += extra.get(nh, CROSS) if extra else CROSS
            if dx and dy and diag_edge(h, nh) in xdiag:
                c += CROSS
            if c < best.get((nh, nd), math.inf):
                best[(nh, nd)] = c
                prev[(nh, nd)] = (h, dr)
                heapq.heappush(heap, (c, nh, nd))
    return None


def split_at(wires, name, hole):
    """Si hole está a mitad de un hilo de la red, lo parte ahí en dos (los dos trozos se sueldan en hole); si está a
    mitad de una patilla desnuda ya soldada, el hilo nuevo se suelda encima (TAPS)."""
    for w in list(wires):
        if w[2] != name or hole in (w[0], w[1]):
            continue
        p = path_of(w)
        if hole not in p:
            continue
        if w not in PATHS:                 # recto y ya soldado: se suelda encima
            TAPS[hole] = (w[0], name)
            return
        i = p.index(hole)
        k = WIRE_ZONE.pop(w)
        del PATHS[w]
        wires.remove(w)
        for part in (p[:i + 1], p[i:]):
            nw = (part[0], part[-1], name)
            wires.append(nw)
            PATHS[nw] = part
            WIRE_ZONE[nw] = k
        return


# Pasos de las líneas: las tres redes de alimentación y las cuatro tandas de señales.
STEPS = [("lineas_gnd", "GND"), ("lineas_5v", "+5V"), ("lineas_3v3", "+3V3")] + \
        [(f"senales_{k + 1}", f"señales, tanda {k + 1} ({title})") for k, (title, _) in enumerate(ZONES)]


def step_of(wire):
    """Paso en que se suelda un hilo: 0-2, las redes de alimentación; 3-6, las tandas de señales."""
    name = wire[2]
    return POWER.index(name) if name in POWER else len(POWER) + WIRE_ZONE[wire]


def power_test():
    def h(ref, pin):
        return hole_name(PARTS[ref][0][pin])
    return f"""Con el USB conectado y el polímetro:

1. 5 V entre las patillas 14 y 7 de U1 ({h("U1", 14)} y {h("U1", 7)}), y 3,3 V entre las de U2 ({h("U2", 14)} y
   {h("U2", 7)}). Si un chip recibiera la tensión del otro no se rompería, pero no se sigue hasta corregirlo.
2. 5 V entre las patillas 1 y 2 de J6 ({h("J6", 1)} y {h("J6", 2)}), la borna que alimenta el sensor (pasa por F3).
"""


def tanda_tests():
    """La prueba de cada tanda de señales, con los agujeros donde se mide."""
    def h(ref, pin):
        return hole_name(PARTS[ref][0][pin])
    before = "Antes de enchufar, que GND, +5V y +3V3 siguen sin corto entre sí."
    return [
        f"""**Prueba de la tanda 1**

1. {before}
2. Con la salida a 1 kHz y el 50 %, con el ADALM2000 (1+ en el punto, 1− y la masa a GND): en la patilla 4 de U2
   ({h("U2", 4)}), una cuadrada de 0 a 3,3 V; en las patillas 3 y 6 de U1 ({h("U1", 3)} y {h("U1", 6)}), de 0 a
   5 V. El canal B (GPIO27) todavía no lo usa el programa: sus salidas (patilla 8 de U2, 8 y 11 de U1) se quedan
   quietas.

Hasta la tanda 3, la patilla 11 de U2 (la entrada) queda al aire: en pruebas cortas no pasa nada.
""",
        f"""**Prueba de la tanda 2**

1. {before}
2. Con la salida a 1 kHz, con el ADALM2000 contra la patilla 3 de cada borna (GND): en la 1 de J2 ({h("J2", 1)},
   A·3V3), una cuadrada de 0 a 3,3 V; en la 1 de J3 ({h("J3", 1)}, A·5V), de 0 a 5 V. Las patillas 2 (el canal B),
   quietas en 0 V.
""",
        f"""**Prueba de la tanda 3**

1. {before} Sin jumpers en JP1 ni JP2.
2. Un cable de la patilla 1 de J2 (A·3V3) a la 1 de J5 ({h("J5", 1)}, IN). Con la salida a 1 kHz, la entrada de
   iBGenP mide 1000 Hz. Después, `tools/verify_counter.py` y `tools/verify_bursts.py --lazo` deben dar OK.
""",
        f"""**Prueba de la tanda 4**

1. {before}
2. Una resistencia de 4,7 kΩ de la patilla 1 de J4 ({h("J4", 1)}, A·OC) a la 1 de J6 (5 V).
3. Con la salida a 1 kHz y el 30 %, con el ADALM2000 en la patilla 1 de J4: una cuadrada de 0 a 5 V con el ciclo
   invertido (un 70 %).
4. Lazo: sin la resistencia, un cable de la patilla 1 de J4 a la 1 de J5 y el jumper PULL-UP (JP1) puesto: la
   entrada mide 1000 Hz.

Con las cuatro tandas hechas, las pruebas de cortocircuito de «Cómo se probará» en [`adaptador.md`](adaptador.md).
""",
    ]


# Colores de las señales en los dibujos, solo para distinguir las redes (el cable es otra cosa). En el plano entero, uno
# por grupo; en cada tanda, uno por red, del mismo orden que el texto.
SIGNAL_GROUPS = [("GPIO22", (0, 215, 255), lambda n: n == "A (GPIO22)"),
                 ("GPIO27", (180, 100, 255), lambda n: n == "B (GPIO27)"),
                 ("salidas A", (170, 255, 60), lambda n: n.startswith("A·")),
                 ("salidas B", (255, 110, 185), lambda n: n.startswith("B·")),
                 ("entrada", (60, 120, 255), lambda n: n.startswith(("IN", "Entrada", "CNT", "FILTRO", "PULL-UP"))),
                 ("5 V del sensor", (255, 140, 140), lambda n: n == "5 V para el sensor")]
PALETTE = [(0, 215, 255), (180, 100, 255), (170, 255, 60), (255, 110, 185), (60, 120, 255), (255, 235, 60),
           (255, 140, 140), (60, 255, 190)]
MARK_CROSSINGS = True   # rodear de blanco los cruces (en cada tanda, los que aparecen al soldarla)
# El dibujo del plan C (hardware/placas_5x7): un color por red también en el plano entero (hay pocas redes por placa),
# el nombre de una pieza al lado si en su sitio taparía una patilla, y los cruces con un borde oscuro, para que se vean
# también encima de un cuerpo blanco. Apagado, los dibujos de la placa A no cambian.
CLEAR_DRAWING = False
PALETTE_LONG = PALETTE + [(255, 0, 255), (150, 200, 255), (200, 170, 0), (0, 150, 150), (120, 50, 200),
                          (190, 190, 190), (255, 200, 150), (0, 255, 0)]       # con CLEAR_DRAWING


def label_on_pin(pins):
    """Si el nombre de la pieza, en el punto medio de sus patillas, caería encima de una patilla (de cualquier
    pieza)."""
    hs = list(pins.values())
    xm, ym = sum(h[0] for h in hs) / len(hs), sum(h[1] for h in hs) / len(hs)
    every = {h for ps, _ in PARTS.values() for h in ps.values()}
    return any(abs(h[0] - xm) < 0.75 and abs(h[1] - ym) < 0.75 for h in every)


def net_palette(all_nets, wires, names):
    """Un color por red, en el orden de names. Si hay más redes que colores, solo se repite entre redes lejanas (a
    más de dos agujeros una de otra), para que en la placa no se confundan."""
    holes = {n: set(all_nets[n].values()) | {h for w in wires if w[2] == n for h in path_of(w)} for n in names}

    def near(a, b):
        return any(abs(p[0] - q[0]) <= 2 and abs(p[1] - q[1]) <= 2 for p in holes[a] for q in holes[b])
    out = {}
    for n in names:
        used_near = {out[m] for m in out if near(n, m)}
        out[n] = next((c for c in PALETTE_LONG if c not in out.values()), None) or \
            next((c for c in PALETTE_LONG if c not in used_near), PALETTE_LONG[0])
    return out


def draw(all_nets, wires, path, mirror=False, step=None):
    """Dibuja la placa con todas las piezas. step: None, todos los hilos; "piezas", ninguno; un número (0, 1...), los
    hilos de ese paso en color (los de una red de alimentación, con el número de su tramo) y los de antes, en gris."""
    from PIL import Image, ImageDraw, ImageFont
    S, L, T = 24, 44, 30
    ymax = max(ROWS + 1, math.ceil(ESP_OUTLINE[3] + 0.5)) if ESP_OUTLINE else ROWS + 1    # que no pise la leyenda
    W = L + COLS * S + 30
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
        fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 11)
    except OSError:
        f = fb = ImageFont.load_default()
    signals = [n for n in all_nets if n not in POWER]
    if (step is None or step == "piezas") and CLEAR_DRAWING:
        net_colour = net_palette(all_nets, wires if step is None else [], sorted(signals))
        legend = list(net_colour.items())
    elif step is None or step == "piezas":
        net_colour = {n: next(c for _, c, match in SIGNAL_GROUPS if match(n))
                      for n in signals if any(match(n) for _, _, match in SIGNAL_GROUPS)}
        legend = [(name, c) for name, c, _ in SIGNAL_GROUPS]
    elif step >= len(POWER):
        names = [n for n in signals if any(nn == n and step_of((a, b, nn)) == step for a, b, nn in wires)]
        net_colour = {n: PALETTE[i % len(PALETTE)] for i, n in enumerate(names)}
        legend = [(n, net_colour[n]) for n in names]
    else:
        net_colour, legend = {}, []
    marks = []
    if MARK_CROSSINGS and step != "piezas":
        marks = [at for _, at, ws in crossing_wires() if step is None or max(map(step_of, ws)) == step]
        if marks:
            legend.append(("círculo blanco: cruce (dos hilos aislados, uno encima del otro)", (255, 255, 255)))
    lines, x = [[]], 0
    for text, c in legend:
        width = fb.getlength(text) + 14
        if x + width > W - L and lines[-1]:
            lines.append([])
            x = 0
        lines[-1].append((text, c))
        x += width
    T += 13 * (len(lines) - 1)
    H = T + ymax * S + 30
    im = Image.new("RGB", (W, H), (20, 90, 60))
    d = ImageDraw.Draw(im)

    def P(h):
        x = (COLS + 1 - h[0]) if mirror else h[0]
        return (L + (x - 0.5) * S, T + (ymax - h[1] - 0.5) * S)

    for x in range(1, COLS + 1):
        for y in range(1, ROWS + 1):
            cx, cy = P((x, y))
            d.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=(190, 150, 90))
            d.ellipse((cx - 2.5, cy - 2.5, cx + 2.5, cy + 2.5), fill=(20, 40, 30))
    for x in range(1, COLS + 1):
        d.text((P((x, 0))[0] - 6, T + ymax * S - 4), col_name(x), fill=(255, 255, 255), font=f)
    title = []
    if step == "piezas":
        title.append("TODAS LAS PIEZAS (las líneas van después)")
    elif step is not None:
        label = STEPS[step][1]
        extra = ", con el número de tramo en magenta" if step < len(POWER) else ""
        title.append(f"LÍNEAS: {label.upper()}{extra} (en gris, lo soldado antes)")
    if mirror:
        title.append("VISTA DESDE LA CARA DE SOLDADURA (las letras van al revés)")
    if title:
        d.text((L, 6), " · ".join(title), fill=(255, 255, 255), font=fb)
    for y in range(1, ROWS + 1):
        if y % 5 == 0 or y == 1:
            d.text((4, P((1, y))[1] - 6), str(y), fill=(255, 255, 255), font=f)
    # antena y la ideaspark
    if KEEP_OUT:
        kx, ky = [h[0] for h in KEEP_OUT], [h[1] for h in KEEP_OUT]
        x0, y0 = P((min(kx), max(ky)))
        x1, y1 = P((max(kx), min(ky)))
        d.rectangle((min(x0, x1) - S / 2, min(y0, y1) - S / 2, max(x0, x1) + S / 2, max(y0, y1) + S / 2),
                    outline=(255, 120, 120), width=2)
        d.text((min(x0, x1) - S / 2 + 3, min(y0, y1) - S / 2 + 2), "antena: nada aquí", fill=(255, 160, 160), font=f)
    if ESP_OUTLINE:
        a, b = P(ESP_OUTLINE[:2]), P(ESP_OUTLINE[2:])
        d.rectangle((min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])), outline=(255, 255, 255),
                    width=2)
        for text, at in (("ideaspark", ESP_LABEL_AT), ("USB", USB_AT)):
            cx, cy = P(at)
            d.text((cx - 3.5 * len(text), cy - 6), text, fill=(255, 255, 255), font=fb)
    col = {"gnd": (0, 0, 0), "p5": (220, 30, 30), "p3": (255, 150, 0), "sig": (40, 90, 255)}

    def colour(name):
        return net_colour.get(name, col[kind(name)])

    for i, line in enumerate(lines):
        x = L
        for text, c in line:
            d.text((x, 19 + 13 * i), text, fill=c, font=fb)
            x += fb.getlength(text) + 14
    # cuerpos
    for ref, (pins, body) in PARTS.items():
        for h in (set() if mirror else body):
            cx, cy = P(h)
            d.rectangle((cx - 9, cy - 9, cx + 9, cy + 9), fill=(235, 235, 235))
        if not (CLEAR_DRAWING and label_on_pin(pins)):
            hs = list(pins.values())
            xm = sum(h[0] for h in hs) / len(hs)
            ym = sum(h[1] for h in hs) / len(hs)
            cx, cy = P((xm, ym))
            d.text((cx - 8, cy - 6), ref, fill=(0, 0, 0), font=fb)
    labels = []
    if step != "piezas":
        for w in wires:
            a, b, name = w
            k = step_of(w)
            pts = [P(h) for h in (PATHS[w] if w in PATHS else [a, b])]
            if step is None or k == step:
                d.line([c for pt in pts for c in pt], fill=colour(name), width=3, joint="curve")
                if step is not None and name in POWER:
                    if w in PATHS:
                        mid = P(PATHS[w][len(PATHS[w]) // 2])
                        if len(PATHS[w]) % 2 == 0:
                            mid2 = P(PATHS[w][len(PATHS[w]) // 2 - 1])
                            mid = ((mid[0] + mid2[0]) / 2, (mid[1] + mid2[1]) / 2)
                    else:
                        mid = ((P(a)[0] + P(b)[0]) / 2, (P(a)[1] + P(b)[1]) / 2)
                    labels.append((mid[0], mid[1], WIRE_ZONE[w] + 1))
            elif k < step:
                d.line([c for pt in pts for c in pt], fill=(120, 130, 125), width=2, joint="curve")
    for name, pins in all_nets.items():
        for pin, h in pins.items():
            cx, cy = P(h)
            d.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), outline=colour(name), width=3, fill=(250, 250, 160))
    for h in BLOCKED:
        cx, cy = P(h)
        d.line((cx - 6, cy - 6, cx + 6, cy + 6), fill=(255, 60, 60), width=2)
        d.line((cx - 6, cy + 6, cx + 6, cy - 6), fill=(255, 60, 60), width=2)
    if step != "piezas":
        for tap, (_, name) in TAPS.items():
            cx, cy = P(tap)
            d.ellipse((cx - 4, cy - 4, cx + 4, cy + 4), fill=colour(name))
    for at in marks:
        cx, cy = P(at)
        if CLEAR_DRAWING:
            d.ellipse((cx - 12, cy - 12, cx + 12, cy + 12), outline=(0, 0, 0), width=2)
        d.ellipse((cx - 10, cy - 10, cx + 10, cy + 10), outline=(255, 255, 255), width=2)
    for ref, (pins, body) in PARTS.items():
        for n, h in pins.items():
            if ref.startswith(("U", "J", "Q", "CN", "SW")):
                cx, cy = P(h)
                d.text((cx - 4, cy - 6), str(n), fill=(0, 0, 0), font=f)
    for cx, cy, n in labels:
        d.rectangle((cx - 7, cy - 7, cx + 7, cy + 7), fill=(230, 0, 200), outline=(255, 255, 255), width=1)
        d.text((cx - 3, cy - 6), str(n), fill=(255, 255, 255), font=fb)
    # Las piezas cuyo nombre taparía una patilla (de pie, las tiras, las bornas): en un agujero libre al lado.
    used = {h for pins, body in PARTS.values() for h in list(pins.values()) + list(body)} | set(ESP_PINS)
    if step != "piezas":
        used |= {h for w in wires for h in path_of(w)}
    for ref, (pins, body) in PARTS.items():
        if not pins or not CLEAR_DRAWING or not label_on_pin(pins):
            continue
        hs = list(pins.values())
        xm = sum(h[0] for h in hs) / len(hs)
        ym = sum(h[1] for h in hs) / len(hs)
        free = [(h[0] + dx, h[1] + dy) for h in hs for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
        free = [h for h in free if h not in used and 1 <= h[0] <= COLS and 1 <= h[1] <= ROWS]
        at = min(free, key=lambda h: ((h[0] - xm) ** 2 + (h[1] - ym) ** 2, h)) if free else (xm, ym)
        used.add(at)
        cx, cy = P(at)
        width = fb.getlength(ref)
        d.rectangle((cx - width / 2 - 2, cy - 7, cx + width / 2 + 2, cy + 7), fill=(255, 255, 255))
        d.text((cx - width / 2, cy - 6), ref, fill=(0, 0, 0), font=fb)
    im.save(path)


VALUES = {}
for r in ("R3", "R4", "R5", "R6", "R7", "R9", "R13"):
    VALUES[r] = "resistencia 330 Ω"
for r in ("R11", "R12"):
    VALUES[r] = "resistencia 10 kΩ"
for r in ("R1", "R2", "R8", "R10"):
    VALUES[r] = "resistencia 100 kΩ"
for r in ("C1", "C3", "C4"):
    VALUES[r] = "cerámico 100 nF"
VALUES["C2"] = "electrolítico 10 µF"
for r in ("D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8"):
    VALUES[r] = "diodo 1N5819"
for r in ("D9", "D10"):
    VALUES[r] = "TVS P6KE33A"
for r in ("D11", "D12"):
    VALUES[r] = "diodo 1N4148"
for r in ("F1", "F2", "F3"):
    VALUES[r] = "fusible rearmable MF-R010"
VALUES.update({"Q1": "IRL510", "Q2": "IRL510", "U1": "74AHCT125", "U2": "74HC14",
               "J2": "borna de 3 vías", "J3": "borna de 3 vías", "J4": "borna de 3 vías",
               "J5": "borna de 2 vías", "J6": "borna de 2 vías", "JP1": "2 pines + jumper", "JP2": "2 pines + jumper"})
NETNAME = {"J2": ("A·3V3", "B·3V3", "GND"), "J3": ("A·5V", "B·5V", "GND"), "J4": ("A·OC", "B·OC", "GND"),
           "J5": ("IN", "GND"), "J6": ("5 V", "GND")}


def part_note(ref):
    pins, body = PARTS[ref]
    if ref.startswith("D"):
        return f"franja (cátodo) hacia {hole_name(pins[1])}"
    if ref == "C2":
        return f"patilla larga (+) en {hole_name(pins[1])}"
    if ref.startswith("U"):
        return f"muesca hacia arriba (fila alta); patilla 1 en {hole_name(pins[1])}"
    if ref.startswith("Q"):
        return "patillas G, D, S de izquierda a derecha con las letras mirando hacia la fila 1; la aleta, hacia arriba"
    if ref in NETNAME:
        return "patillas " + ", ".join(f"{k}={n}" for k, n in enumerate(NETNAME[ref], 1)) + " (de abajo arriba); la entrada de los cables, hacia el borde"
    if ref.startswith("JP"):
        return (f"puesto en los dos pines, activo; quitado, colgado solo de {hole_name(pins[2])}, con su otra mitad "
                f"sobre {hole_name(next(iter(body)))}, que queda libre")
    return ""


def natural(ref):
    import re
    m = re.match(r"([A-Z]+)(\d+)", ref)
    return (m.group(1), int(m.group(2)))


def informe(all_nets, wires):
    out = []
    out.append(f"""# Montaje del adaptador en la placa perforada

**Estado: descartada el 20/12/2026.** Llegó a tener todas las piezas soldadas y el GND tirado y comprobado
(18–19/12/2026), sin el +5V, el +3V3 ni las señales. El 21/12/2026 se le
sacaron la ideaspark, los diodos y los IRL510, para aprovecharlos. Lo siguiente
(Joseba, 20/12/2026): **una placa de circuito impreso encargada a JLCPCB**. Esta placa y los planes B y C quedan
como ensayo y de referencia.

El plano lo genera [`hardware/montaje/montaje.py`](../hardware/montaje/montaje.py),
que además comprueba que las uniones son exactamente las del esquema
([`docs/adaptador.md`](adaptador.md)) y que ninguna pieza pisa a otra. No lo edites a mano: cambia la colocación en el
script y vuelve a lanzarlo.

![Plano visto desde arriba, con las piezas](../hardware/montaje/montaje.png)

## La placa

- Perforada de **10 × 15 cm**, de puntos sueltos y paso de 2,54 mm: **37 columnas** (letras, de izquierda a derecha) y
  **55 filas** (números, que suben hacia arriba). Cada agujero se escribe «letra-número» (por ejemplo, **C-3**), para no confundirlo con una pieza como el C3.
- Las letras recorren la A–Z y **vuelven a empezar en la A**. Las de la segunda vuelta llevan aquí una tilde (**A'–K'**)
  para no confundirlas, pero en la placa no la llevan: son las 11 últimas columnas, las de la derecha.
- La primera letra de la izquierda es la A (comprobado en las fotos de la placa el 18/12/2026).
- El plano está visto **desde la cara de las piezas**, con el USB abajo. Los hilos van por la cara de soldadura: están
  dibujados igual, y [la vista desde atrás](../hardware/montaje/montaje_soldadura.png) los enseña como los verás al
  soldar (las letras van al revés).
- Los colores de las señales en los dibujos sirven solo para distinguir las redes, no son los del cable. En el plano
  entero va un color por grupo (GPIO22, GPIO27, salidas A, salidas B, entrada y 5 V del sensor); en cada tanda, uno
  por red, con la leyenda arriba en el mismo orden que el texto. Un círculo blanco es un cruce: dos hilos aislados, uno
  encima del otro. Una esquina sin círculo es el mismo hilo que dobla.

## La ideaspark

- Se monta con el **USB abajo** y en las columnas **{col_name(ESP_LEFT)}** y **{col_name(ESP_RIGHT)}**, desde la fila {ESP_Y0} hasta la
  {ESP_Y0 + 14} (15 pines por lado), donde quedó soldada el 18/12/2026.
  Orden de los pines, leído en las fotos de la cara de atrás el 12/12/2026 (es el de una DEVKIT V1):

| Fila | Columna {col_name(ESP_LEFT)} | Columna {col_name(ESP_RIGHT)} |
|---|---|---|""")
    left = ["VIN", "GND", "D13", "D12", "D14", "D27", "D26", "D33", "D25", "D32", "D35", "D34", "VN", "VP", "EN"]
    right = ["3V3", "GND", "D15", "D2", "D4", "RX2", "TX2", "D5", "D18", "D19", "D21", "RX0", "TX0", "D22", "D23"]
    used = {"VIN", "GND", "D27", "D35", "3V3", "D22"}
    for k in range(15):
        a = f"**{left[k]}**" if left[k] in used and left[k] != "GND" else left[k]
        b = f"**{right[k]}**" if right[k] in used else right[k]
        out.append(f"| {ESP_Y0 + k} | {a} | {b} |")
    out.append(f"""
  Se usan seis: VIN ({hole_name(ESP['J1.1'])}), 3V3 ({hole_name(ESP['J1.2'])}), GND ({hole_name(ESP['J1.3'])}), GPIO22
  ({hole_name(ESP['J1.4'])}), GPIO27 ({hole_name(ESP['J1.5'])}) y GPIO35 ({hole_name(ESP['J1.6'])}). Las otras
  quedan sin cable. (El orden de D25 y D33 no importa: no se usan.)
- **Medidas, de las fotos:** la placa sobresale unos 11 mm por el lado del USB y unos 12 mm por el de la antena, más
  allá de la última fila de pines. Con la primera fila en la {ESP_Y0}, el USB queda a unos 4 mm del borde de la perforada.
- **La antena** está en el extremo de arriba. Se deja libre el recuadro rojo del plano (columnas A–{col_name(ESP_RIGHT + 2)}, filas {ESP_Y0 + 15}–{ESP_Y0 + 21}): ni
  piezas ni hilos.
- **Soldada directamente, sin zócalo** (decisión de Joseba, 17/12/2026). Pinchada en la perforada sin soldar, cojea
  un poco: el conector JST de su cara de atrás es algo más alto que el plástico de los pines. Se suelda con un calce
  provisional bajo el plástico de los pines del extremo de la antena, que se quita al acabar; si se quiere, después se
  refuerza con silicona termofusible en el borde, lejos de los pines (el calor de soldar la ablanda y, si se cuela en
  un agujero, la soldadura sale mala) y nunca debajo de la antena. Queda fija: para cambiarla habría que desoldar sus
  30 pines. Se sigue actualizando por USB o por WiFi sin sacarla.

## Piezas y agujeros

Los agujeros van en el orden de las patillas (1, 2, 3...).

| Ref. | Pieza | Agujeros | Nota |
|---|---|---|---|""")
    for ref in sorted(PARTS, key=natural):
        pins, _ = PARTS[ref]
        holes = " ".join(hole_name(pins[k]) for k in sorted(pins)) if len(pins) <= 3 else \
            f"patilla 1 en {hole_name(pins[1])}, hasta la {max(pins)} en {hole_name(pins[max(pins)])}"
        out.append(f"| {ref} | {VALUES[ref]} | {holes} | {part_note(ref)} |")
    out.append("""
## Montaje

Primero **todas las piezas**; después las líneas, **por redes y por tramos**: GND, luego +5V y luego +3V3, midiendo
cada tramo en cuanto está soldado; y al final **las señales, por tandas**, cada una con su prueba (decidido por Joseba
el 18/12/2026, en lugar de montar y probar por fases).

- **Puente** une dos agujeros vecinos. Lo mejor es doblar la patilla sobrante de una de las dos piezas sobre la
  isleta de al lado, plana contra el cobre, y soldarla (así los hace Joseba); vale también un trozo de patilla
  cortada, o una gota de estaño. Solo con las dos piezas ya puestas: una patilla doblada sobre un agujero vacío le
  tapa el sitio a la pieza que va ahí.
- **Hilo** es cable aislado por la cara de soldadura, de un agujero a otro (los que cruzan por debajo de la ideaspark
  están permitidos; por la zona de la antena, ninguno). Los hilos se sueldan a la isleta de la patilla, y ninguna
  patilla se mete en otro agujero.
- **Desde el +5V, cada hilo tiene su camino** (decidido por Joseba el 19/12/2026, para pintarlo antes de soldar): va de
  agujero en agujero, en fila, en columna o en diagonal, y solo por agujeros sin patilla. «Doblando en» da las
  esquinas, y el dibujo de cada paso, el camino entero. Lo busca el script, con los menos cruces posibles entre hilos
  de redes distintas; donde no hay más remedio, un hilo pasa, aislado, por encima de una isleta de otra red (el
  aviso del final lo dice). Un hilo puede acabar a mitad de otro de su red: ahí se sueldan los dos en esa isleta.
  Los hilos negros del GND no siguen un camino fijo: los nuevos los cruzan por encima donde haga falta.
- Los hilos que solo pasan por agujeros libres, sin cruzarse con otro y con una esquina como mucho, llevan la marca
  «vale una patilla sobrante»: se pueden hacer con un trozo de patilla cortada, sin aislar. Los demás, con cable
  aislado.
- Las piezas van antes que las líneas porque un hilo soldado en el agujero de una patilla lo llena de estaño, y la
  patilla ya no entra.
- **Los tramos y las tandas siguen las zonas de la placa:** """ + "; ".join(
        f"{k + 1}, {title}" for k, (title, _) in enumerate(ZONES)) + """. Cada tramo une su zona con lo ya soldado:
  si un punto no pita, el fallo está en ese tramo.
""" + "".join(f"- **{hole_name(h)}:** {why}; ningún hilo pasa por ahí (en el dibujo, un aspa roja).\n"
              for h, why in BLOCKED.items()) + """- **Las medidas de los tramos, sin el USB**, con el polímetro. Con la ideaspark puesta, entre dos redes de
  alimentación la lectura sube poco a poco (se cargan sus condensadores): eso no es un corto. Un corto da casi 0 Ω y
  se queda ahí.
""")
    out.append("### 1. Las piezas\n")
    out.append("Dibujo: [todas las piezas](../hardware/montaje/piezas.png).\n")
    pending = [(k, title, [r for r in sorted(refs, key=natural) if r not in SOLDERED])
               for k, (title, refs) in enumerate(ZONES)]
    if not any(todo for _, _, todo in pending):
        out.append("Todas soldadas el 18/12/2026.\n")
    else:
        out.append("Ya soldadas: la ideaspark, " + ", ".join(
            r for r in sorted(SOLDERED, key=natural) if r != "J1") + ". Faltan, por zonas (agujeros y notas, en la "
                   "tabla de arriba):\n")
        for k, title, todo in pending:
            if todo:
                out.append(f"- **Zona {k + 1}, {title}:** " + ", ".join(f"{r} ({VALUES[r]})" for r in todo) + ".")
        out.append("\nMejor de las más bajas a las más altas: resistencias y diodos; luego los cerámicos y los pines; y "
                   "al final los IRL510, los fusibles y las bornas. Así la placa se apoya plana al darle la vuelta.\n")

    def joins(ws, name):
        lines = []
        for a, b in ws:
            w = (a, b, name)
            path = path_of(w)
            adjacent = len(path) == 2 and abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1
            via = corners(path) if w in PATHS else []
            route_txt = (", doblando en " + ", ".join(hole_name(h) for h in via)) if via else ""
            notes = (["vale una patilla sobrante"] if bare_ok(all_nets, w) else []) + \
                ([FIXED_NOTE[w]] if w in FIXED_NOTE else [])
            extra = f" ({'; '.join(notes)})" if notes else ""
            lines.append(f"- {'puente' if adjacent else 'hilo'} {hole_name(a)} – {hole_name(b)}{route_txt}{extra}")
        return lines

    def reached(name, kmax):
        """Patillas de una red unidas a su punto de medida con los tramos hasta kmax."""
        parent = {}

        def find(x):
            parent.setdefault(x, x)
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for a, b, nn in wires:
            if nn == name and WIRE_ZONE[(a, b, nn)] <= kmax:
                parent[find(a)] = find(b)
        for tap, (on, nn) in TAPS.items():
            if nn == name:
                parent[find(tap)] = find(on)
        root = find(all_nets[name][POWER_REF[name]])
        return {p for p, hh in all_nets[name].items() if find(hh) == root}

    def h(pin):
        return hole_name(pin_hole(*pin.split(".")))
    n = 2
    for name, (fname, _) in zip(POWER, STEPS):
        out.append(f"### {n}. {name}\n")
        if name in DONE:
            out.append(f"**Hecho y comprobado el {DONE[name]}.**\n")
        out.append(f"Dibujos: [desde la cara de las piezas](../hardware/montaje/{fname}.png) y "
                   f"[desde la de soldadura](../hardware/montaje/{fname}_soldadura.png). El número de cada hilo es "
                   "su tramo.\n")
        ref = POWER_REF[name]
        for k, (title, refs) in enumerate(ZONES):
            ws = [(a, b) for a, b, nn in wires if nn == name and WIRE_ZONE[(a, b, nn)] == k]
            if not ws:
                continue
            out.append(f"**Tramo {k + 1} ({title})**\n")
            out.extend(joins(ws, name))
            pts = reached(name, k) - (reached(name, k - 1) if k else {ref})
            holes = sorted({h(p) for p in pts}, key=lambda s: (len(s.split("-")[0]), s.split("-")[0],
                                                                int(s.split("-")[1])))
            check_txt = (f"\nAl acabarlo, sin el USB: con una punta en {h(ref)} ({POWER_LABEL[name]}), tienen que pitar "
                         + ", ".join(holes) + ".")
            if name == "+5V":
                check_txt += f" Y entre {h(ref)} y {h(POWER_REF['GND'])} (GND), la lectura no se queda en 0."
            if name == "+3V3":
                check_txt += (f" Y entre {h(ref)} y {h(POWER_REF['GND'])} (GND), y entre {h(ref)} y "
                              f"{h(POWER_REF['+5V'])} (+5V), la lectura no se queda en 0.")
            out.append(check_txt + "\n")
        n += 1
    out.append(f"### {n}. Prueba de la alimentación\n")
    out.append(power_test())
    n += 1
    order = [nn for nn in all_nets if nn not in POWER]
    tests = tanda_tests()
    for k, (title, refs) in enumerate(ZONES):
        fname = STEPS[len(POWER) + k][0]
        out.append(f"### {n}. Señales, tanda {k + 1}: {title}\n")
        out.append(f"Dibujos: [desde la cara de las piezas](../hardware/montaje/{fname}.png) y "
                   f"[desde la de soldadura](../hardware/montaje/{fname}_soldadura.png).\n")
        for name in order:
            ws = [(a, b) for a, b, nn in wires if nn == name and WIRE_ZONE[(a, b, nn)] == k]
            if ws:
                out.append(f"**{name}**\n")
                out.extend(joins(ws, name))
                out.append("")
        out.append(tests[k])
        n += 1
    br = sum(1 for a, b, _ in wires if abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1)
    out.append(f"En total: {br} puentes y {len(wires) - br} hilos.\n")
    out.append("""## Lo que está por confirmar

- Con las piezas en la mano, que cada una entra en sus agujeros
  (sobre todo los 330 Ω y 100 kΩ, que se han puesto a 4 agujeros, y los diodos P6KE33A y los 1N5819 de 5).
- Lo que no está soldado se puede mover todavía: se cambia en el script, se vuelve a lanzar y se rehace todo.
""")
    out.append(PLAN_B)
    out.append(PLAN_C)
    return "\n".join(out)


PLAN_B = """## Plan B: una placa nueva de 10 × 15 cm

Otra placa perforada de las mismas medidas, hecha desde cero y pensada desde el principio para los hilos
(boceto del 20/12/2026, sin pasar por KiCad). Lo genera
[`hardware/placa_nueva/placa_nueva.py`](../hardware/placa_nueva/placa_nueva.py), con las funciones de `montaje.py`:

- la ideaspark tumbada abajo a la izquierda, con el USB en el borde;
- la alimentación de las salidas por dos columnas a la derecha (la E', con el 3V3 abajo y el 5V arriba, y la F', con
  el GND), y cada bloque de salida igual: los diodos del nodo a su columna y la resistencia por encima, hasta la borna;
- las bornas en fila en el borde derecho;
- solo hilos rectos (en fila o en columna): 15 cruces, 7 de ellos con el GND, ninguno por encima de una isleta, y
  674 agujeros de hilo (esta placa: 22 cruces sin contar el GND, 2 por encima de isletas y 577 agujeros).

Dibujos, con cada grupo de señales de su color y los cruces en un círculo blanco:
[cara de las piezas](../hardware/placa_nueva/placa_nueva.png),
[cara de soldadura](../hardware/placa_nueva/placa_nueva_soldadura.png) y
[solo las piezas](../hardware/placa_nueva/placa_nueva_piezas.png).

Está hecha para la ideaspark: con otra placa (una DevKit V1 y un LCD de 20×4, por ejemplo) habría que rehacerla.
Cambia el orden de las bornas y la pantalla queda girada 90° (una línea del firmware).
"""

PLAN_C = """## Plan C: tres placas pequeñas apiladas

Idea de Joseba (20/12/2026): repartir el adaptador en placas de prototipos pequeñas, apiladas y unidas por tiras de
pines, dentro de una caja impresa de unos 6 × 8 cm. Lo dibuja
[`hardware/placas_5x7/placas_5x7.py`](../hardware/placas_5x7/placas_5x7.py), que, como `montaje.py`, comprueba que
las uniones son las del esquema. La colocación la buscó
[`hardware/placas_5x7/busca.py`](../hardware/placas_5x7/busca.py): unas tres horas en 23 procesos, probando dos y
tres placas, cada pieza en cualquier placa y placas de otros tamaños. Es la mejor que encontró, pero no está
demostrado que no haya otra mejor.

### Las placas

- De **5 × 7 cm**, de doble cara y con los agujeros metalizados: **24 columnas** (letras **A–X**, a lo largo de los
  7 cm) y **18 filas** (números **1–18**, a lo largo de los 5 cm).
- **Tres, apiladas, las tres con las piezas hacia arriba.** Arriba va lo que se toca:
  - **arriba:**
    - la ideaspark, atravesada sobre tira hembra en las columnas A y L, filas 1–15, con el USB al ras del borde de
      la fila 18 y la antena saliendo unos 8,6 mm por el de la fila 1;
    - las bornas de 3 (J3, J4 y J2) en la columna X, y las de 2 (J6 y J5) en el borde del USB;
    - dos interruptores deslizantes, SW1 y SW2, en lugar de los jumpers JP1 y JP2, en el borde de la antena
      (columnas O–T), lejos de ella;
    - F3, R11 y C4 en la franja libre, y R1, R2 y R13 tumbadas debajo de la ideaspark;
  - **en medio:** U1, U2, C1–C3, D1–D8 y R3–R6 (R6, D5 y D6, de pie);
  - **abajo:** Q1 y Q2 tumbados, F1, F2, D9–D12, R7–R10 y R12.
- Con dos placas también cabe, pero quedan 23 cruces y la de abajo se lleva 29 piezas y 88 hilos: demasiado apretada
  para soldarla y repararla.

| Placa | Redes | Hilos | Agujeros de hilo | Cruces |
|---|---|---|---|---|
| Arriba | 18 | 40 | 216 | 3 (S-17, W-9 y W-11; los dos últimos, bajo la borna J4) |
| En medio | 20 | 64 | 336 | 16 |
| Abajo | 12 | 30 | 168 | 0 |

Ningún hilo pasa por encima de una isleta de otra red.

### La unión entre placas

Dos tiras de pines bajan por las tres placas, en forma de L. Son a la vez la unión eléctrica y la sujeción:

- **CN-L**, de 7 pines, en la fila 6 (columnas B–H), debajo de la ideaspark: A (GPIO22), +3V3, +5V, GND, la entrada
  hacia GPIO35, B (GPIO27) y la salida A·OC de U1;
- **CN-R**, de 10 pines, en la columna U (filas 4–13): el nodo de los diodos de la entrada, las bornas A·5V, B·5V,
  IN, A·OC, B·OC, A·3V3 y B·3V3, GND y la salida B·OC de U1.

La de arriba lleva tira hembra por debajo, y la de abajo, por encima. La del medio lleva **pines largos soldados**
que la atraviesan y entran en las dos hembras.

### Condicionantes

1. **Separación entre placas: unos 14 mm.** Lo piden las piezas más altas: los fusibles F1 y F2 (abajo), de hasta
   12,7 mm, y C2 (en medio), de 11 mm.
2. **Largo de los pines del medio: entre 23 y 27 mm** en total, sin comprobar. Con la hembra de 7,2 mm quedan a la
   vista 6,8 mm por encima y otros tantos por debajo; a eso se suman los 1,6 mm de la placa y lo que entre en cada
   hembra (de 4 a 6 mm). Si los pines se quedan cortos, se baja la separación de abajo doblando F1 y F2.
3. **Los IRL510 van tumbados con el plástico hacia la placa**, o con cinta Kapton debajo: la aleta metálica es el
   drenador, y apoyada tocaría las isletas que tiene debajo.
4. **Los hilos que pasan bajo un cuerpo** (la borna J4, los IRL510, los chips) **van por la cara de soldadura** y
   aislados. Un cruce son dos hilos aislados, uno encima del otro.
5. **Debajo de la ideaspark**, antes de soldar R1, R2 y R13: ver dónde quedan el conector blanco y el interruptor de
   la parte de atrás, por si chocan.
6. **Los interruptores quedan a unos 6 mm de la antena.** Con los cortes de la WiFi todavía sin resolver, si
   empeoran, se mueven.
7. **Caja:** unos 6 × 8 cm de planta y, a ojo, 5–6 cm de alto. Sin medir.
8. **Falta comprar:** los dos interruptores deslizantes (de 3 patillas a 2,54 mm). Para los hilos: el GND, el +5V y
   el +3V3, en rígido de cable UTP (comprobar que es cobre y no CCA); las señales, en wire-wrap de 30 AWG.

### Los dibujos

Cada red, de su color; los cruces, en un círculo blanco con borde negro.

| Placa | Piezas | Plano entero | Cara de soldadura |
|---|---|---|---|
| Arriba | [piezas](../hardware/placas_5x7/placa_arriba_piezas.png) | [plano](../hardware/placas_5x7/placa_arriba.png) | [soldadura](../hardware/placas_5x7/placa_arriba_soldadura.png) |
| En medio | [piezas](../hardware/placas_5x7/placa_medio_piezas.png) | [plano](../hardware/placas_5x7/placa_medio.png) | [soldadura](../hardware/placas_5x7/placa_medio_soldadura.png) |
| Abajo | [piezas](../hardware/placas_5x7/placa_abajo_piezas.png) | [plano](../hardware/placas_5x7/placa_abajo.png) | [soldadura](../hardware/placas_5x7/placa_abajo_soldadura.png) |

Falta la guía de montaje por tandas, como la de esta placa. Se escribe si se elige este plan.
"""


def main():
    all_nets, wires = plan()
    errors, warnings = check(all_nets, wires)
    bridges = sum(1 for a, b, _ in wires if abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1)
    length = sum(sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1)) for p in map(path_of, wires))
    print(f"{len(all_nets)} redes, {len(wires)} uniones ({bridges} puentes de estaño y {len(wires) - bridges} hilos, "
          f"{length:.0f} agujeros de hilo en total).")
    for w in warnings:
        print("aviso:", w)
    for e in errors:
        print("MAL:", e)
    draw(all_nets, wires, os.path.join(HERE, "montaje.png"))
    draw(all_nets, wires, os.path.join(HERE, "montaje_soldadura.png"), mirror=True)
    draw(all_nets, wires, os.path.join(HERE, "piezas.png"), step="piezas")
    for k, (fname, _) in enumerate(STEPS):
        draw(all_nets, wires, os.path.join(HERE, f"{fname}.png"), step=k)
        draw(all_nets, wires, os.path.join(HERE, f"{fname}_soldadura.png"), mirror=True, step=k)
    if not errors:
        with open(os.path.join(HERE, "..", "..", "docs", "montaje.md"), "w", encoding="utf-8") as f:
            f.write(informe(all_nets, wires))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
