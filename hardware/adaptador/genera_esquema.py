#!/usr/bin/env python3
"""Genera el esquema de KiCad del adaptador de salida y entrada (docs/adaptador.md).

Escribe adaptador.kicad_sch y adaptador.kicad_pro en esta carpeta, con los símbolos
de las bibliotecas de KiCad 9 instaladas en el sistema. Se usó una vez para crear
el esquema: si se edita a mano en KiCad, este script ya no vale (lo sobrescribiría).

    python3 hardware/adaptador/genera_esquema.py

Después, para comprobarlo:

    kicad-cli sch erc hardware/adaptador/adaptador.kicad_sch
    kicad-cli sch export pdf -o hardware/adaptador/adaptador.pdf hardware/adaptador/adaptador.kicad_sch
    python3 hardware/adaptador/comprueba_red.py
"""

import os
import re
import uuid

LIBS = "/usr/share/kicad/symbols"
HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = "adaptador"
NS = uuid.UUID("6f1c2a52-6a8e-4a43-9f1e-2a9d0c4b7e11")   # fixed: same UUIDs on every run
ROOT = str(uuid.uuid5(NS, "root"))
STUB = 2.54


def uid(key):
    return str(uuid.uuid5(NS, key))


# --- S-expressions --------------------------------------------------------------

def tokenize(text):
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in "()":
            yield c
            i += 1
        elif c.isspace():
            i += 1
        elif c == '"':
            j = i + 1
            while text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            yield text[i:j + 1]
            i = j + 1
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in '()"':
                j += 1
            yield text[i:j]
            i = j


def parse(text):
    stack = [[]]
    for tok in tokenize(text):
        if tok == "(":
            stack.append([])
        elif tok == ")":
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(tok)
    return stack[0]


def unq(s):
    return s[1:-1] if s.startswith('"') else s


def raw_symbol(lib, name):
    """The symbol's text, as it is in the library file."""
    text = open(os.path.join(LIBS, lib + ".kicad_sym")).read()
    i = text.index(f'(symbol "{name}"')
    depth = 0
    in_str = False
    j = i
    while True:
        c = text[j]
        if in_str:
            if c == "\\":
                j += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[i:j + 1]
        j += 1


class LibSymbol:
    def __init__(self, lib_id):
        self.lib_id = lib_id
        lib, name = lib_id.split(":")
        self.raw = raw_symbol(lib, name)
        assert "(extends" not in self.raw[:400], lib_id
        tree = parse(self.raw)[0]
        self.pins = {}   # number -> (unit, x, y, angle)
        for item in tree:
            if isinstance(item, list) and item and item[0] == "symbol":
                unit = int(re.match(r".*_(\d+)_(\d+)$", unq(item[1])).group(1))
                for sub in item:
                    if isinstance(sub, list) and sub and sub[0] == "pin":
                        at = next(x for x in sub if isinstance(x, list) and x[0] == "at")
                        num = next(x for x in sub if isinstance(x, list) and x[0] == "number")
                        self.pins[unq(num[1])] = (unit, float(at[1]), float(at[2]), int(float(at[3])))

    def embedded(self):
        name = self.lib_id.split(":")[1]
        return self.raw.replace(f'(symbol "{name}"', f'(symbol "{self.lib_id}"', 1)

    def unit_pins(self, unit):
        return {n: p for n, p in self.pins.items() if p[0] in (0, unit)}


# --- Geometry -----------------------------------------------------------------
# Library coordinates are y-up; the schematic is y-down. Rotations are KiCad's
# (counter-clockwise on screen): 0: (x, -y); 90: (-y, -x); 180: (-x, y); 270: (y, x).

def xform(x, y, rot):
    return {0: (x, -y), 90: (-y, -x), 180: (-x, y), 270: (y, x)}[rot]


DIRS = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}   # library angle -> vector (y-up)


def r(v):
    return round(v, 2)


# --- The schematic -------------------------------------------------------------

class Schematic:
    def __init__(self):
        self.libs = {}
        self.items = []
        self.power_count = 0
        self.flag_count = 0

    def lib(self, lib_id):
        if lib_id not in self.libs:
            self.libs[lib_id] = LibSymbol(lib_id)
        return self.libs[lib_id]

    def symbol(self, ref, lib_id, value, x, y, rot=0, unit=1, footprint="", fields=True, extra=None, side="right",
               at=None):
        """at: where to put the reference and the value, ((x, y), (x, y)), left-justified (default: automatic)."""
        lib = self.lib(lib_id)
        pins = lib.unit_pins(unit)
        key = f"{ref}:{unit}"
        props = []
        hide_val = ref.startswith("#")
        # Field angles are stored relative to the symbol: rot keeps the text horizontal on screen.
        fang = rot if rot in (90, 270) else 0
        if not fields:
            ref_at, val_at, just = (x, y), (x, y), "left"
        elif at:
            (ref_at, val_at), just = at, "left"
        elif len(lib.pins) == 2:                  # resistors, capacitors, diodes, fuses, jumpers
            (a, b) = [xform(p[1], p[2], rot) for p in pins.values()]
            if abs(a[1] - b[1]) < 0.01:          # horizontal on screen: text above and below
                ref_at, val_at, just = (x, r(y - 2.54)), (x, r(y + 2.54)), None
            else:                                 # vertical on screen: text beside it
                dx = 2.54 if side == "right" else -2.54
                ref_at, val_at = (r(x + dx), r(y - 1.27)), (r(x + dx), r(y + 1.27))
                just = "left" if side == "right" else "right"
        else:
            ref_at, val_at, just = (r(x + 3.81), r(y - 3.81)), (r(x + 3.81), r(y + 3.81)), "left"
        if just and rot in (180, 270):            # KiCad mirrors justification on these rotations
            just = {"left": "right", "right": "left"}[just]
        js = f" (justify {just})" if just else ""
        props.append(f'(property "Reference" "{ref}" (at {ref_at[0]} {ref_at[1]} {fang}) '
                     f'(effects (font (size 1.27 1.27)){js}{" (hide yes)" if hide_val else ""}))')
        props.append(f'(property "Value" "{value}" (at {val_at[0]} {val_at[1]} {fang}) '
                     f'(effects (font (size 1.27 1.27)){js}))')
        props.append(f'(property "Footprint" "{footprint}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (hide yes)))')
        props.append(f'(property "Datasheet" "~" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (hide yes)))')
        for name, val in (extra or {}).items():
            props.append(f'(property "{name}" "{val}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (hide yes)))')
        pin_lines = " ".join(f'(pin "{n}" (uuid "{uid(key + ":pin:" + n)}"))' for n in sorted(pins))
        self.items.append(
            f'(symbol (lib_id "{lib_id}") (at {x} {y} {rot}) (unit {unit}) (exclude_from_sim no) '
            f'(in_bom {"no" if ref.startswith("#") else "yes"}) (on_board {"no" if ref.startswith("#") else "yes"}) '
            f'(dnp no) (uuid "{uid(key)}") {" ".join(props)} {pin_lines} '
            f'(instances (project "{PROJECT}" (path "/{ROOT}" (reference "{ref}") (unit {unit})))))')
        return Placed(self, lib, x, y, rot, unit)

    def wire(self, *pts):
        for a, b in zip(pts, pts[1:]):
            self.items.append(f'(wire (pts (xy {r(a[0])} {r(a[1])}) (xy {r(b[0])} {r(b[1])})) '
                              f'(stroke (width 0) (type default)) (uuid "{uid("w" + str(a) + str(b))}"))')

    def no_connect(self, p):
        self.items.append(f'(no_connect (at {r(p[0])} {r(p[1])}) (uuid "{uid("nc" + str(p))}"))')

    def junction(self, p):
        self.items.append(f'(junction (at {r(p[0])} {r(p[1])}) (diameter 0) (color 0 0 0 0) (uuid "{uid("j" + str(p))}"))')

    def label(self, name, p, d):
        """A local label at p, its text running in direction d (a unit vector on screen)."""
        angle = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[d]
        just = "left bottom" if angle in (0, 90) else "right bottom"
        self.items.append(f'(label "{name}" (at {r(p[0])} {r(p[1])} {angle}) (fields_autoplaced yes) '
                          f'(effects (font (size 1.27 1.27)) (justify {just})) (uuid "{uid("l" + name + str(p))}"))')

    def power(self, kind, p, d=None):
        """A power symbol (GND, +5V, +3V3) at p, pointing along d."""
        self.power_count += 1
        up_symbol = kind != "GND"
        d = d or ((0, -1) if up_symbol else (0, 1))
        # Rotation that turns the symbol's natural direction (up for rails, down for GND) into d.
        natural = (0, -1) if up_symbol else (0, 1)
        rot = next(a for a in (0, 90, 180, 270) if rot_vec(natural, a) == d)
        self.symbol(f"#PWR{self.power_count:02d}", f"power:{kind}", kind, r(p[0]), r(p[1]), rot, fields=False)

    def flag(self, p, d=(0, -1)):
        self.flag_count += 1
        rot = next(a for a in (0, 90, 180, 270) if rot_vec((0, -1), a) == d)
        self.symbol(f"#FLG{self.flag_count:02d}", "power:PWR_FLAG", "PWR_FLAG", r(p[0]), r(p[1]), rot, fields=False)

    def text(self, s, p, size=1.5, bold=False):
        s = s.replace('"', '\\"').replace("\n", "\\n")
        self.items.append(f'(text "{s}" (exclude_from_sim no) (at {p[0]} {p[1]} 0) '
                          f'(effects (font (size {size} {size}){" (bold yes)" if bold else ""}) (justify left bottom)) '
                          f'(uuid "{uid("t" + s + str(p))}"))')

    def write(self, path, title_block):
        libs = "\n".join(l.embedded() for l in self.libs.values())
        body = "\n".join(self.items)
        out = (f'(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0")\n'
               f'(uuid "{ROOT}")\n(paper "A3")\n{title_block}\n(lib_symbols\n{libs}\n)\n{body}\n'
               f'(sheet_instances (path "/" (page "1")))\n(embedded_fonts no)\n)\n')
        open(path, "w").write(out)


def rot_vec(v, rot):
    """Turn a screen vector the way a symbol rotation turns it (counter-clockwise on screen)."""
    x, y = v
    for _ in range(rot // 90):
        x, y = y, -x
    return (x, y)


class Placed:
    def __init__(self, sch, lib, x, y, rot, unit):
        self.sch, self.lib, self.x, self.y, self.rot, self.unit = sch, lib, x, y, rot, unit

    def pin(self, n):
        unit, px, py, _ = self.lib.pins[n]
        dx, dy = xform(px, py, self.rot)
        return (r(self.x + dx), r(self.y + dy))

    def out(self, n):
        """Direction, on screen, pointing away from the body at pin n."""
        _, _, _, angle = self.lib.pins[n]
        bx, by = DIRS[angle]
        dx, dy = xform(-bx, -by, self.rot)
        return (int(round(dx)), int(round(dy)))

    def stub(self, n, length=STUB):
        p = self.pin(n)
        d = self.out(n)
        e = (r(p[0] + d[0] * length), r(p[1] + d[1] * length))
        self.sch.wire(p, e)
        return e, d

    def to_label(self, n, name, length=STUB):
        e, d = self.stub(n, length)
        self.sch.label(name, e, d)

    def to_power(self, n, kind, length=STUB):
        e, d = self.stub(n, length)
        self.sch.power(kind, e, d)


# --- Parts ----------------------------------------------------------------------

FP_R = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"
FP_C = "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"
FP_CP = "Capacitor_THT:CP_Radial_D6.3mm_P2.50mm"
FP_DIP = "Package_DIP:DIP-14_W7.62mm"   # soldered, no socket
FP_TO220 = "Package_TO_SOT_THT:TO-220-3_Vertical"
FP_1N5819 = "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal"
FP_1N4148 = "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal"
FP_TVS = "Diode_THT:D_DO-15_P12.70mm_Horizontal"   # DO-15 body is 7.6 mm: room to bend the leads
FP_PTC = "Generador:Fuse_Bourns_MF-R010"   # project library: leads 5.1 mm apart, in line (Bourns datasheet)
FP_T2 = "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal"
FP_T3 = "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal"
FP_SW = "Button_Switch_THT:SW_Slide_SPDT_Angled_CK_OS102011MA1Q"   # C&K OS102011MA1QN1, at the board edge
FP_ESP = "Generador:ideaspark_ESP32_1.14in"   # project library: the board on two 15-way female headers

# The ideaspark on J1 (a 2 x 15 connector): odd pins are the left row, even pins the right row, both counted
# from the USB end, seen from the screen side with the USB at the bottom (the pin order of a DEVKIT V1).
ESP_LEFT = ["VIN", "GND", "D13", "D12", "D14", "D27", "D26", "D33", "D25", "D32", "D35", "D34", "VN", "VP", "EN"]
ESP_RIGHT = ["3V3", "GND", "D15", "D2", "D4", "RX2", "TX2", "D5", "D18", "D19", "D21", "RX0", "TX0", "D22", "D23"]


def build():
    s = Schematic()

    # ---------------------------------------------------------------- 1. To the board, power
    s.text("1. A la placa y alimentación", (20.32, 27.94), 2.5, True)
    j1 = s.symbol("J1", "Connector_Generic:Conn_02x15_Odd_Even", "ideaspark", 50.8, 53.34, footprint=FP_ESP,
                  at=((45.72, 32.385), (49.53, 32.385)))
    used = {"D22": "A", "D27": "B", "D35": "CNT"}
    for row, names in ((1, ESP_LEFT), (2, ESP_RIGHT)):
        for i, name in enumerate(names):
            n = str(2 * i + row)
            if i < 2:
                continue                      # the power pins, below
            if name in used:
                j1.to_label(n, used[name])
            else:
                s.no_connect(j1.pin(n))
    # Power: the rail goes out further and up, the ground nearer and down, so they never cross.
    for n, kind, x in (("1", "+5V", 38.1), ("3", "GND", 40.64), ("2", "+3V3", 63.5), ("4", "GND", 60.96)):
        p = j1.pin(n)
        end = (x, r(p[1] + (2 * STUB if kind == "GND" else -STUB)))
        s.wire(p, (x, p[1]), end)
        s.power(kind, end)
    s.text("J1: la ideaspark, vista desde la pantalla,\npines contados desde el extremo del USB.\n"
           "Fila izquierda (impares): 1 VIN (4,65 V\nmedidos con USB), 3 GND, 11 GPIO27 (B),\n"
           "21 GPIO35 (contador).\nFila derecha (pares): 2 3V3, 4 GND,\n28 GPIO22 (A).", (71.12, 63.5), 1.27)

    # Power flags: the rails come in through a connector.
    for i, kind in enumerate(("+5V", "+3V3", "GND")):
        x = 27.94 + i * 12.7
        p, q = (x, 76.2), (x, 81.28)
        s.power(kind, p) if kind != "GND" else s.power(kind, q)
        s.wire(p, q)
        if kind == "GND":
            s.flag(p, (0, -1))
        else:
            s.flag(q, (0, 1))

    # Decoupling and the pull-downs that keep A and B low while the ESP32 boots.
    c1 = s.symbol("C1", "Device:C", "100n", 27.94, 101.6, footprint=FP_C)
    c2 = s.symbol("C2", "Device:C_Polarized", "10µ", 40.64, 101.6, footprint=FP_CP)
    c3 = s.symbol("C3", "Device:C", "100n", 53.34, 101.6, footprint=FP_C)
    for c, rail in ((c1, "+5V"), (c2, "+5V"), (c3, "+3V3")):
        c.to_power("1", rail)
        c.to_power("2", "GND")
    s.text("C1 y C2 junto a U1;\nC3 junto a U2", (60.96, 99.06), 1.27)
    r1 = s.symbol("R1", "Device:R", "100k", 27.94, 127.0, footprint=FP_R)
    r2 = s.symbol("R2", "Device:R", "100k", 40.64, 127.0, footprint=FP_R)
    r1.to_label("1", "A")
    r1.to_power("2", "GND")
    r2.to_label("1", "B")
    r2.to_power("2", "GND")
    s.text("Bajan A y B mientras\nel ESP32 arranca", (48.26, 127.0), 1.27)

    # The chips' power units.
    u1p = s.symbol("U1", "74xx:74LS125", "74AHCT125", 30.48, 162.56, unit=5, footprint=FP_DIP)
    u1p.to_power("14", "+5V")
    u1p.to_power("7", "GND")
    u2p = s.symbol("U2", "74xx:74HC14", "74HC14", 55.88, 162.56, unit=7, footprint=FP_DIP)
    u2p.to_power("14", "+3V3")
    u2p.to_power("7", "GND")
    s.text("U1: 74AHCT125 a 5 V\nU2: 74HC14 a 3,3 V\nSoldados, sin zócalo", (66.04, 160.02), 1.27)

    # ---------------------------------------------------------------- 2. 3.3 V logic outputs
    s.text("2. Salidas lógicas de 3,3 V", (124.46, 27.94), 2.5, True)
    clamp_chain(s, "U2", "74xx:74HC14", (1, 2), "A", "OUT_A3V3", "+3V3", "R3", "D1", "D2", 50.8)
    clamp_chain(s, "U2", "74xx:74HC14", (3, 4), "B", "OUT_B3V3", "+3V3", "R4", "D3", "D4", 76.2)
    s.text("330 Ω: cortocircuito permanente sin daño (≈9 mA).\n"
           "Los 1N5819 sujetan la patilla entre 0 y 3,3 V si entra tensión de fuera (hasta ±12 V).",
           (124.46, 91.44), 1.27)

    # ---------------------------------------------------------------- 3. 5 V logic outputs
    s.text("3. Salidas lógicas de 5 V", (124.46, 106.68), 2.5, True)
    clamp_chain(s, "U1", "74xx:74LS125", (1,), "A", "OUT_A5V", "+5V", "R5", "D5", "D6", 129.54, oe="1")
    clamp_chain(s, "U1", "74xx:74LS125", (3,), "B", "OUT_B5V", "+5V", "R6", "D7", "D8", 157.48, oe="10")
    s.text("74AHCT125: entradas TTL, entiende los 3,3 V del ESP32 y saca 5 V. OE a GND (activo en bajo).",
           (124.46, 175.26), 1.27)

    # ---------------------------------------------------------------- 4. Open drain
    s.text("4. Colector abierto (hasta 24 V y 100 mA)", (243.84, 27.94), 2.5, True)
    open_drain(s, 2, "A", "OUT_AOC", "R7", "R8", "Q1", "F1", "D9", 63.5, oe="4")
    open_drain(s, 4, "B", "OUT_BOC", "R9", "R10", "Q2", "F2", "D10", 116.84, oe="13")
    s.text("Va al revés que las salidas lógicas: con A en alto, A·OC está a masa.\n"
           "El pull-up lo pone el circuito. F: fusible rearmable; D9/D10: TVS de 33 V.\n"
           "La aleta del IRL510 es el drenador.", (243.84, 144.78), 1.27)

    # ---------------------------------------------------------------- 5. Counter input
    s.text("5. Entrada del contador (3,3 a 24 V; aguanta ±30 V; nunca 24 VAC)", (124.46, 198.12), 2.5, True)
    y = 223.52
    s.label("IN", (129.54, y), (-1, 0))
    r12 = s.symbol("R12", "Device:R", "10k", 139.7, y, rot=90, footprint=FP_R)
    s.wire((129.54, y), r12.pin("1"))
    node = (149.86, y)
    s.wire(r12.pin("2"), node)
    d11 = s.symbol("D11", "Device:D", "1N4148", node[0], r(y - 3.81), rot=270, footprint=FP_1N4148)
    d12 = s.symbol("D12", "Device:D", "1N4148", node[0], r(y + 3.81), rot=270, footprint=FP_1N4148)
    d11.to_power("1", "+3V3")
    d12.to_power("2", "GND")
    u5 = s.symbol("U2", "74xx:74HC14", "74HC14", 172.72, y, unit=5, footprint=FP_DIP)
    u6 = s.symbol("U2", "74xx:74HC14", "74HC14", 195.58, y, unit=6, footprint=FP_DIP)
    tap = (162.56, y)   # the filter's branch, clear of D12 below the node
    s.wire(node, tap)
    s.wire(tap, u5.pin("11"))
    s.junction(node)
    s.junction(tap)
    s.wire(u5.pin("10"), u6.pin("13"))
    r13 = s.symbol("R13", "Device:R", "330", 210.82, y, rot=90, footprint=FP_R)
    s.wire(u6.pin("12"), r13.pin("1"))
    r13.to_label("2", "CNT")
    # The filter hangs from the node through its jumper.
    sw2 = s.symbol("SW2", "Switch:SW_SPDT", "FILTRO", 170.18, 241.3, footprint=FP_SW,
                   at=((165.1, 236.22), (170.18, 236.22)))
    s.wire(tap, (tap[0], 241.3), sw2.pin("2"))
    s.no_connect(sw2.pin("3"))
    c4 = s.symbol("C4", "Device:C", "100n", 180.34, 243.84, footprint=FP_C)
    s.wire(sw2.pin("1"), (180.34, 238.76), c4.pin("1"))
    c4.to_power("2", "GND")
    # The pull-up, at the terminal side.
    sw1 = s.symbol("SW1", "Switch:SW_SPDT", "PULL-UP", 137.16, 208.28, footprint=FP_SW,
                   at=((132.08, 202.565), (137.16, 202.565)))
    sw1.to_label("2", "IN")
    s.no_connect(sw1.pin("3"))
    r11 = s.symbol("R11", "Device:R", "10k", 152.4, 205.74, rot=90, footprint=FP_R)
    s.wire(sw1.pin("1"), r11.pin("1"))
    p = r11.pin("2")
    s.wire(p, (r(p[0] + 3.81), p[1]))
    s.power("+3V3", (r(p[0] + 3.81), p[1]))
    s.text("Un solo rango: R12 y los 1N4148 dejan la entrada de U2 en unos 3,9 V como mucho (≈2,6 mA con 30 V); el Schmitt limpia los flancos.\n"
           "PULL-UP: para sensores de colector abierto y contactos. FILTRO: para contactos que rebotan (≈100-200 Hz).",
           (124.46, 259.08), 1.27)

    # ---------------------------------------------------------------- 6. Terminals and the sensor's 5 V
    s.text("6. Bornas", (243.84, 160.02), 2.5, True)
    terminals = [
        ("J2", "Connector:Screw_Terminal_01x03", "Salidas 3,3 V", ("OUT_A3V3", "OUT_B3V3", "GND"), FP_T3),
        ("J3", "Connector:Screw_Terminal_01x03", "Salidas 5 V", ("OUT_A5V", "OUT_B5V", "GND"), FP_T3),
        ("J4", "Connector:Screw_Terminal_01x03", "Colector abierto", ("OUT_AOC", "OUT_BOC", "GND"), FP_T3),
        ("J5", "Connector:Screw_Terminal_01x02", "Entrada", ("IN", "GND"), FP_T2),
        ("J6", "Connector:Screw_Terminal_01x02", "5 V para sensor", ("OUT_5V", "GND"), FP_T2),
    ]
    for i, (ref, lib_id, value, nets, fp) in enumerate(terminals):
        j = s.symbol(ref, lib_id, value, 276.86, 175.26 + i * 15.24, footprint=fp)
        for n, net in enumerate(nets, start=1):
            if net == "GND":
                e, _ = j.stub(str(n))
                down = (e[0], r(e[1] + STUB))
                s.wire(e, down)
                s.power("GND", down)
            else:
                j.to_label(str(n), net)
    s.text("A·3V3, B·3V3, GND", (289.56, 175.26), 1.27)
    s.text("A·5V, B·5V, GND", (289.56, 190.5), 1.27)
    s.text("A·OC, B·OC, GND", (289.56, 205.74), 1.27)
    s.text("IN, GND", (289.56, 220.98), 1.27)
    s.text("5V, GND (hasta 100 mA)", (289.56, 236.22), 1.27)

    f3 = s.symbol("F3", "Device:Polyfuse", "MF-R010", 335.28, 182.88, footprint=FP_PTC)
    f3.to_power("1", "+5V")
    f3.to_label("2", "OUT_5V")
    s.text("5 V para un sensor\n(el YF-S201 gasta ≈15 mA)", (345.44, 182.88), 1.27)

    title = ('(title_block (title "Adaptador de salida y entrada del generador de pulsos") (date "2026-12-10") '
             '(rev "3 (sin montar)") (company "github.com/Wajalot/generador_funciones") '
             '(comment 1 "Detalle, piezas y motivos: docs/adaptador.md") '
             '(comment 2 "Para placa perforada: las huellas son orientativas") '
             '(comment 3 "Generado con hardware/adaptador/genera_esquema.py"))')
    s.write(os.path.join(HERE, PROJECT + ".kicad_sch"), title)


def clamp_chain(s, ref, lib_id, units, net_in, net_out, rail, rref, dtop, dbot, y, oe=None):
    """One logic output: buffer (one or two gates), clamp diodes, series 330 Ω, label."""
    x = 147.32
    gates = []
    for k, unit in enumerate(units):
        gates.append(s.symbol(ref, lib_id, "74HC14" if "HC14" in lib_id else "74AHCT125",
                              r(x + k * 22.86), y, unit=unit, footprint=FP_DIP))
    pins = {  # unit -> (in, out)
        "74xx:74HC14": {1: ("1", "2"), 2: ("3", "4"), 3: ("5", "6"), 4: ("9", "8")},
        "74xx:74LS125": {1: ("2", "3"), 2: ("5", "6"), 3: ("9", "8"), 4: ("12", "11")},
    }[lib_id]
    first_in = pins[units[0]][0]
    gates[0].to_label(first_in, net_in)
    for a, b, ua, ub in zip(gates, gates[1:], units, units[1:]):
        s.wire(a.pin(pins[ua][1]), b.pin(pins[ub][0]))
    if oe:
        gates[0].to_power(oe, "GND")
    out = gates[-1].pin(pins[units[-1]][1])
    node = (r(out[0] + (15.24 if len(units) > 1 else 20.32)), y)
    s.wire(out, node)
    s.junction(node)
    top = s.symbol(dtop, "Device:D_Schottky", "1N5819", node[0], r(y - 3.81), rot=270, footprint=FP_1N5819,
                   side="left")
    bot = s.symbol(dbot, "Device:D_Schottky", "1N5819", node[0], r(y + 3.81), rot=270, footprint=FP_1N5819,
                   side="left")
    top.to_power("1", rail)
    bot.to_power("2", "GND")
    res = s.symbol(rref, "Device:R", "330", r(node[0] + 10.16), y, rot=90, footprint=FP_R)
    s.wire(node, res.pin("1"))
    res.to_label("2", net_out)


def open_drain(s, unit, net_in, net_out, rgate, rpull, qref, fref, tref, y, oe):
    pins = {2: ("5", "6"), 4: ("12", "11")}[unit]
    g = s.symbol("U1", "74xx:74LS125", "74AHCT125", 254.0, y, unit=unit, footprint=FP_DIP)
    g.to_label(pins[0], net_in)
    g.to_power(oe, "GND")
    rg = s.symbol(rgate, "Device:R", "330", 274.32, y, rot=90, footprint=FP_R)
    s.wire(g.pin(pins[1]), rg.pin("1"))
    gate = (284.48, y)
    s.wire(rg.pin("2"), gate)
    s.junction(gate)
    rp = s.symbol(rpull, "Device:R", "100k", gate[0], r(y + 8.89), footprint=FP_R)
    s.wire(gate, rp.pin("1"))
    rp.to_power("2", "GND")
    q = s.symbol(qref, "Transistor_FET:Q_NMOS_GDS", "IRL510", 297.18, y, footprint=FP_TO220)
    s.wire(gate, q.pin("1"))
    q.to_power("3", "GND")
    drain_node = (q.pin("2")[0], r(q.pin("2")[1] - 7.62))
    s.wire(q.pin("2"), drain_node)
    s.junction(drain_node)
    f = s.symbol(fref, "Device:Polyfuse", "MF-R010", drain_node[0], r(drain_node[1] - 3.81), footprint=FP_PTC)
    s.wire(f.pin("2"), drain_node) if f.pin("2") != drain_node else None
    f.to_label("1", net_out)
    tvs_x = r(drain_node[0] + 12.7)
    tvs = s.symbol(tref, "Device:D_Zener", "P6KE33A", tvs_x, r(drain_node[1] + 3.81), rot=270, footprint=FP_TVS)
    s.wire(drain_node, tvs.pin("1"))
    tvs.to_power("2", "GND")


def write_project():
    path = os.path.join(HERE, PROJECT + ".kicad_pro")
    if not os.path.exists(path):
        open(path, "w").write('{\n  "meta": {"filename": "%s.kicad_pro", "version": 3},\n'
                              '  "sheets": [["%s", "Root"]]\n}\n' % (PROJECT, ROOT))


if __name__ == "__main__":
    build()
    write_project()
    print("Escrito", os.path.join(HERE, PROJECT + ".kicad_sch"))
