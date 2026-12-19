#!/usr/bin/env python3
"""Plano de montaje del adaptador en la placa perforada de 10 x 15 cm (37 columnas x 55 filas).

Coloca las piezas en los agujeros, deduce los hilos y puentes que hacen falta (un árbol de
mínima longitud por cada red) y comprueba, contra la lista de conexiones del esquema
(hardware/adaptador/comprueba_red.py), que no falta ni sobra ninguna conexión, que ningún
agujero junta redes distintas y que no hay piezas encima de otras. Dibuja la placa en
montaje.png. Las coordenadas son (columna, fila): la columna 1 es la de la izquierda y la
fila 1, la de abajo (los números impresos en la placa suben hacia arriba).

    python3 hardware/montaje/montaje.py
"""
import itertools
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "adaptador"))
from comprueba_red import EXPECTED  # noqa: E402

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
    for a, b, name in wires:
        n = 4 * max(abs(b[0] - a[0]), abs(b[1] - a[1]))
        for i in range(n + 1):
            if (round(a[0] + (b[0] - a[0]) * i / n), round(a[1] + (b[1] - a[1]) * i / n)) in KEEP_OUT:
                errors.append(f"El hilo {hole_name(a)} – {hole_name(b)} ({name}) pasa por la zona de la antena")
                break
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


def bare_ok(all_nets, a, b, name):
    """Si un hilo se puede hacer con una patilla sobrante, sin aislar: va recto por una fila o una columna y solo pasa
    por agujeros sin patilla (o con una de su misma red)."""
    if (a[0] != b[0] and a[1] != b[1]) or abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1:
        return False
    net_at = {h: n for n, pins in all_nets.items() for h in pins.values()}
    esp_pins = {(x, y) for x in (ESP_LEFT, ESP_RIGHT) for y in range(ESP_Y0, ESP_Y0 + 15)}
    net_at.setdefault((ESP_LEFT, ESP_Y0 + 1), "GND")       # el otro GND de la ideaspark, sin usar en el esquema
    for h in hole_row(a, b):
        if h in net_at:
            if net_at[h] != name:
                return False
        elif h in esp_pins:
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
]
FIXED_NOTE = {(a, b, n): note for a, b, n, _, note in FIXED}
# Redes ya tiradas y comprobadas en la placa: red -> fecha.
DONE = {"GND": "19/12/2026"}
# Agujeros sin patilla donde un hilo se suelda sobre la patilla sobrante de otro: agujero -> (punta de ese otro, red).
TAPS = {(18, 5): ((18, 4), "GND")}


def plan():
    """Hilos por zonas: en cada red, el tramo de una zona une sus patillas con lo de las zonas anteriores (Kruskal con
    lo anterior ya unido). Así cada tramo se puede medir en cuanto está soldado."""
    all_nets = nets()
    wires = []
    WIRE_ZONE.clear()
    for name, pins in all_nets.items():
        parent = {}

        def find(h):
            parent.setdefault(h, h)
            while parent[h] != h:
                parent[h] = parent[parent[h]]
                h = parent[h]
            return h
        for a, b, n, k, _ in FIXED:
            if n == name:
                parent[find(a)] = find(b)
                wires.append((a, b, name))
                WIRE_ZONE[(a, b, name)] = k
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
    return all_nets, wires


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


def draw(all_nets, wires, path, mirror=False, step=None):
    """Dibuja la placa con todas las piezas. step: None, todos los hilos; "piezas", ninguno; un número (0, 1...), los
    hilos de ese paso en color (los de una red de alimentación, con el número de su tramo) y los de antes, en gris."""
    from PIL import Image, ImageDraw, ImageFont
    S, L, T = 24, 44, 30
    ymax = 56
    W, H = L + COLS * S + 30, T + ymax * S + 30
    im = Image.new("RGB", (W, H), (20, 90, 60))
    d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
        fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 11)
    except OSError:
        f = fb = ImageFont.load_default()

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
    x0, y0 = P((KEEP_OUT and 1, ESP_Y0 + 21))
    x1, y1 = P((ESP_RIGHT + 2, ESP_Y0 + 15))
    d.rectangle((min(x0, x1) - S / 2, min(y0, y1) - S / 2, max(x0, x1) + S / 2, max(y0, y1) + S / 2),
                outline=(255, 120, 120), width=2)
    d.text((x0, y0 + 2), "antena: nada aquí", fill=(255, 160, 160), font=f)
    a = P((ESP_LEFT - 0.55, ESP_Y0 + 14 + 4.7))
    b = P((ESP_RIGHT + 0.55, ESP_Y0 - 4.3))
    d.rectangle((min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])), outline=(255, 255, 255), width=2)
    d.text((a[0] + 40, a[1] + 150), "ideaspark", fill=(255, 255, 255), font=fb)
    d.text((a[0] + 40, b[1] - 18), "USB", fill=(255, 255, 255), font=fb)
    col = {"gnd": (0, 0, 0), "p5": (220, 30, 30), "p3": (255, 150, 0), "sig": (40, 90, 255)}
    # cuerpos
    for ref, (pins, body) in PARTS.items():
        for h in (set() if mirror else body):
            cx, cy = P(h)
            d.rectangle((cx - 9, cy - 9, cx + 9, cy + 9), fill=(235, 235, 235))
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
            if step is None or k == step:
                d.line((*P(a), *P(b)), fill=col[kind(name)], width=3)
                if step is not None and name in POWER:
                    labels.append(((P(a)[0] + P(b)[0]) / 2, (P(a)[1] + P(b)[1]) / 2, WIRE_ZONE[w] + 1))
            elif k < step:
                d.line((*P(a), *P(b)), fill=(120, 130, 125), width=2)
    for name, pins in all_nets.items():
        for pin, h in pins.items():
            cx, cy = P(h)
            d.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), outline=col[kind(name)], width=3, fill=(250, 250, 160))
    if step != "piezas":
        for tap, (_, name) in TAPS.items():
            cx, cy = P(tap)
            d.ellipse((cx - 4, cy - 4, cx + 4, cy + 4), fill=col[kind(name)])
    for ref, (pins, body) in PARTS.items():
        for n, h in pins.items():
            if ref.startswith(("U", "J", "Q")):
                cx, cy = P(h)
                d.text((cx - 4, cy - 6), str(n), fill=(0, 0, 0), font=f)
    for cx, cy, n in labels:
        d.rectangle((cx - 7, cy - 7, cx + 7, cy + 7), fill=(230, 0, 200), outline=(255, 255, 255), width=1)
        d.text((cx - 3, cy - 6), str(n), fill=(255, 255, 255), font=fb)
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
    done = [f"el {n}" for n in POWER if n in DONE]
    left = [f"el {n}" for n in POWER if n not in DONE] + ["las señales"]
    progress = "todas las piezas soldadas"
    if done:
        both = len(done) > 1
        progress += "; " + " y ".join(done) + (", tirados y comprobados" if both else ", tirado y comprobado")
    progress += "; faltan " + (", ".join(left[:-1]) + " y " if len(left) > 1 else "") + left[-1]
    out.append(f"""# Montaje del adaptador en la placa perforada

**Estado: en montaje desde el 18/12/2026; {progress}.** Lo genera [`hardware/montaje/montaje.py`](../hardware/montaje/montaje.py),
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
- Los hilos que van rectos por una fila o una columna y solo pasan por agujeros libres llevan la marca «vale una
  patilla sobrante»: se pueden hacer con un trozo de patilla cortada, sin aislar. Los demás, con cable aislado.
- **Hilo** es cable aislado por la cara de soldadura, de un agujero a otro (los que cruzan por debajo de la ideaspark
  están permitidos; por la zona de la antena, ninguno). Los hilos se sueldan a la isleta de la patilla, y ninguna
  patilla se mete en otro agujero.
- Las piezas van antes que las líneas porque un hilo soldado en el agujero de una patilla lo llena de estaño, y la
  patilla ya no entra.
- **Los tramos y las tandas siguen las zonas de la placa:** """ + "; ".join(
        f"{k + 1}, {title}" for k, (title, _) in enumerate(ZONES)) + """. Cada tramo une su zona con lo ya soldado:
  si un punto no pita, el fallo está en ese tramo.
- **Las medidas de los tramos, sin el USB**, con el polímetro. Con la ideaspark puesta, entre dos redes de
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
            adjacent = abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1
            notes = (["vale una patilla sobrante"] if bare_ok(all_nets, a, b, name) else []) + \
                ([FIXED_NOTE[(a, b, name)]] if (a, b, name) in FIXED_NOTE else [])
            extra = f" ({'; '.join(notes)})" if notes else ""
            lines.append(f"- {'puente' if adjacent else 'hilo'} {hole_name(a)} – {hole_name(b)}{extra}")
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
    return "\n".join(out)


def main():
    all_nets, wires = plan()
    errors, warnings = check(all_nets, wires)
    bridges = sum(1 for a, b, _ in wires if abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1)
    length = sum(math.dist(a, b) for a, b, _ in wires)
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
