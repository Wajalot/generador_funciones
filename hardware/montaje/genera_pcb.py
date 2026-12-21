#!/usr/bin/env python3
"""Genera hardware/montaje/perforada.kicad_pcb: la placa perforada de 10 x 15 cm para mover piezas en KiCad.

Toma la colocación de montaje.py (cada pata en un agujero de la rejilla de 2,54 mm) y las redes de
comprueba_red.py, y escribe una placa de KiCad 9 con:

  - el contorno de 100 x 150 mm (Edge.Cuts) y los 37 x 55 agujeros dibujados en la capa User.1,
    con los números de fila y las letras de columna en User.2 (como en la placa de verdad);
  - una huella por pieza, con las patas EXACTAMENTE en los agujeros y las redes ya asignadas
    (se ve la ratsnest al moverlas);
  - la ideaspark (J1) con sus 30 patillas (las 6 que usa el esquema, con red) y su contorno.

Las huellas son propias y de rejilla (no las de las bibliotecas de KiCad, que tienen pasos como
5,00 mm que no caen en la rejilla de 2,54 mm). Por eso la placa es independiente del esquema:
NO uses «Actualizar PCB desde el esquema» (F8) en el proyecto: cambiaría estas huellas por las de la
biblioteca y las patas se saldrían de los agujeros. Ejecutar este script SOBRESCRIBE la placa.

Hasta el 21/12/2026 escribía hardware/adaptador/adaptador.kicad_pcb, dentro del proyecto del esquema; ahora
ese sitio es de la PCB de JLCPCB (hardware/adaptador/fabrica.py), y esta placa (plan A, descartado) vive aparte.

    python3 hardware/montaje/genera_pcb.py
"""
import os
import re
import subprocess
import sys
import tempfile
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import montaje as M  # noqa: E402

PITCH = 2.54
BOARD_W, BOARD_H = 100.0, 150.0
LEFT, TOP = 50.0, 30.0                       # esquina superior izquierda de la placa en la hoja
X1 = LEFT + (BOARD_W - (M.COLS - 1) * PITCH) / 2        # agujero (columna 1, fila 1)
Y1 = TOP + BOARD_H - (BOARD_H - (M.ROWS - 1) * PITCH) / 2
OUT = os.path.join(HERE, "perforada.kicad_pcb")

# Etiquetas de la ideaspark, desde el extremo del USB hacia arriba (orden DEVKIT V1).
ESP_LEFT_PINS = ["VIN", "GND", "D13", "D12", "D14", "D27", "D26", "D33", "D25", "D32", "D35", "D34",
                 "VN", "VP", "EN"]
ESP_RIGHT_PINS = ["3V3", "GND", "D15", "D2", "D4", "RX2", "TX2", "D5", "D18", "D19", "D21", "RX0",
                  "TX0", "D22", "D23"]


def pos(h):
    """Posición en mm (hoja de KiCad, y hacia abajo) del agujero (columna, fila)."""
    return round(X1 + (h[0] - 1) * PITCH, 4), round(Y1 - (h[1] - 1) * PITCH, 4)


def uid():
    return str(uuid.uuid4())


def values():
    """Valor de cada pieza, sacado del esquema con kicad-cli."""
    sch = os.path.join(HERE, "..", "adaptador", "adaptador.kicad_sch")
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "a.net")
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", out, sch],
                       check=True, capture_output=True)
        text = open(out).read()
    return dict(re.findall(r'\(comp\s+\(ref "([^"]+)"\)\s+\(value "([^"]*)"\)', text))


def esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


def text_prop(kind, text, x, y, layer, size=1.0, hide=False):
    return (f'(property "{kind}" "{esc(text)}" (at {x:.4f} {y:.4f} 0) (layer "{layer}") '
            f'{"(hide yes) " if hide else ""}(uuid "{uid()}") '
            f'(effects (font (size {size} {size}) (thickness 0.15))))')


def pad(name, dx, dy, net_id, net_name, first=False, drill=1.0, size=1.8):
    shape = "rect" if first else "circle"
    net = f'(net {net_id} "{esc(net_name)}") ' if net_id else ""
    return (f'(pad "{esc(name)}" thru_hole {shape} (at {dx:.4f} {dy:.4f}) (size {size} {size}) '
            f'(drill {drill}) (layers "*.Cu" "*.Mask") (remove_unused_layers no) {net}(uuid "{uid()}"))')


def rect(x0, y0, x1, y1, layer, width=0.12):
    return (f'(fp_rect (start {x0:.4f} {y0:.4f}) (end {x1:.4f} {y1:.4f}) '
            f'(stroke (width {width}) (type default)) (fill no) (layer "{layer}") (uuid "{uid()}"))')


def pad_style(ref):
    if ref.startswith("J") and ref != "J1" and not ref.startswith("JP"):
        return 2.6, 1.3        # bornas
    if ref.startswith("Q"):
        return 2.0, 1.1
    if ref.startswith("U"):
        return 1.6, 0.9
    return 1.8, 1.0


def footprint_part(ref, value, net_of):
    pins, body = M.PARTS[ref]
    holes = sorted(pins.items())
    ox, oy = pos(holes[0][1])
    allh = list(pins.values()) + list(body)
    pts = [pos(h) for h in allh]
    x0, x1 = min(p[0] for p in pts) - 1.2, max(p[0] for p in pts) + 1.2
    y0, y1 = min(p[1] for p in pts) - 1.2, max(p[1] for p in pts) + 1.2
    size, drill = pad_style(ref)
    lines = [f'(footprint "adaptador:{ref}"', '(layer "F.Cu")', f'(uuid "{uid()}")', f'(at {ox:.4f} {oy:.4f})',
             text_prop("Reference", ref, (x0 + x1) / 2 - ox, y0 - 1.0 - oy, "F.SilkS"),
             text_prop("Value", value, (x0 + x1) / 2 - ox, y1 + 1.0 - oy, "F.Fab"),
             '(attr through_hole)',
             rect(x0 - ox, y0 - oy, x1 - ox, y1 - oy, "F.SilkS")]
    for n, h in holes:
        px, py = pos(h)
        net = net_of.get(f"{ref}.{n}")
        lines.append(pad(str(n), px - ox, py - oy, net[0] if net else 0, net[1] if net else "",
                         first=(n == 1), drill=drill, size=size))
    lines.append(")")
    return "\n".join(lines)


def footprint_esp(net_of):
    px = {name: pos(h) for name, h in M.ESP.items()}
    ox, oy = px["J1.1"]
    used = {}     # (lado, índice) -> patilla del esquema
    for name, h in M.ESP.items():
        side = "L" if h[0] == M.ESP_LEFT else "R"
        used[(side, h[1] - M.ESP_Y0)] = name.split(".")[1]
    lines = ['(footprint "adaptador:J1"', '(layer "F.Cu")', f'(uuid "{uid()}")', f'(at {ox:.4f} {oy:.4f})',
             text_prop("Reference", "J1", 0, -3.0, "F.SilkS"),
             text_prop("Value", "ideaspark ESP32", 14, 20, "F.Fab"),
             '(attr through_hole)']
    for side, col, names in (("L", M.ESP_LEFT, ESP_LEFT_PINS), ("R", M.ESP_RIGHT, ESP_RIGHT_PINS)):
        for i, label in enumerate(names):
            x, y = pos((col, M.ESP_Y0 + i))
            num = used.get((side, i))
            net = net_of.get(f"J1.{num}") if num else None
            lines.append(pad(num if num else label, x - ox, y - oy, net[0] if net else 0,
                             net[1] if net else "", first=(num == "1")))
    # Contorno de la placa de 32 x 60 mm: 2,03 mm de sobra a cada lado, 11 mm por el USB, 12 por la antena.
    xl, xr = pos((M.ESP_LEFT, 0))[0] - 2.03, pos((M.ESP_RIGHT, 0))[0] + 2.03
    yb = pos((0, M.ESP_Y0))[1] + 11.0
    yt = pos((0, M.ESP_Y0 + 14))[1] - 12.0
    lines.append(rect(xl - ox, yt - oy, xr - ox, yb - oy, "F.CrtYd", 0.15))
    ya = pos((0, M.ESP_Y0 + 15))[1]
    lines.append(f'(fp_text user "USB" (at {(xl + xr) / 2 - ox:.4f} {yb - 1.5 - oy:.4f} 0) (layer "F.SilkS") '
                 f'(uuid "{uid()}") (effects (font (size 1.2 1.2) (thickness 0.15))))')
    lines.append(f'(fp_text user "ANTENA: nada debajo ni cerca" (at {(xl + xr) / 2 - ox:.4f} {yt + 3 - oy:.4f} 0) '
                 f'(layer "F.SilkS") (uuid "{uid()}") (effects (font (size 1.0 1.0) (thickness 0.15))))')
    lines.append(")")
    return "\n".join(lines), (ya,)


def grid_and_labels():
    out = []
    for c in range(1, M.COLS + 1):
        for r in range(1, M.ROWS + 1):
            x, y = pos((c, r))
            out.append(f'(gr_circle (center {x:.4f} {y:.4f}) (end {x + 0.45:.4f} {y:.4f}) '
                       f'(stroke (width 0.1) (type default)) (fill no) (layer "User.1") (uuid "{uid()}"))')
    for r in range(1, M.ROWS + 1):
        if r % 5 == 0 or r == 1:
            for c in (0, M.COLS + 1):
                x, y = pos((c, r))
                out.append(f'(gr_text "{r}" (at {x:.4f} {y:.4f} 0) (layer "User.2") (uuid "{uid()}") '
                           f'(effects (font (size 1.2 1.2) (thickness 0.15))))')
    for c in range(1, M.COLS + 1):
        for r in (0, M.ROWS + 1):
            x, y = pos((c, r))
            out.append(f'(gr_text "{M.col_name(c)}" (at {x:.4f} {y:.4f} 0) (layer "User.2") (uuid "{uid()}") '
                       f'(effects (font (size 1.2 1.2) (thickness 0.15))))')
    return out


def main():
    all_nets = M.nets()
    ids = {name: i for i, name in enumerate(sorted(all_nets), start=1)}
    net_of = {pin: (ids[name], name) for name, pins in all_nets.items() for pin in pins}
    vals = values()
    refs = sorted((r for r in M.PARTS), key=M.natural)
    parts = [footprint_esp(net_of)[0]] + [footprint_part(r, vals.get(r, ""), net_of) for r in refs]

    head = ['(kicad_pcb (version 20241229) (generator "pcbnew") (generator_version "9.0")',
            '(general (thickness 1.6) (legacy_teardrops no))', '(paper "A3")',
            '(layers (0 "F.Cu" signal) (2 "B.Cu" signal) (9 "F.Adhes" user "F.Adhesive") '
            '(11 "B.Adhes" user "B.Adhesive") (13 "F.Paste" user) (15 "B.Paste" user) '
            '(5 "F.SilkS" user "F.Silkscreen") (7 "B.SilkS" user "B.Silkscreen") (1 "F.Mask" user) '
            '(3 "B.Mask" user) (17 "Dwgs.User" user "User.Drawings") (19 "Cmts.User" user "User.Comments") '
            '(21 "Eco1.User" user "User.Eco1") (23 "Eco2.User" user "User.Eco2") (25 "Edge.Cuts" user) '
            '(27 "Margin" user) (31 "F.CrtYd" user "F.Courtyard") (29 "B.CrtYd" user "B.Courtyard") '
            '(35 "F.Fab" user "F.Fabrication") (33 "B.Fab" user "B.Fabrication") '
            '(39 "User.1" user) (41 "User.2" user))',
            f'(setup (pad_to_mask_clearance 0) (grid_origin {X1:.4f} {Y1:.4f}) '
            f'(pcbplotparams (layerselection 0x00000000_00000000_55555555_5755f5ff) (plot_on_all_layers_selection 0x0)))',
            '(net 0 "")'] + [f'(net {i} "{esc(n)}")' for n, i in ids.items()]
    edge = (f'(gr_rect (start {LEFT} {TOP}) (end {LEFT + BOARD_W} {TOP + BOARD_H}) '
            f'(stroke (width 0.1) (type default)) (fill no) (layer "Edge.Cuts") (uuid "{uid()}"))')
    text = "\n".join(head + [edge] + grid_and_labels() + parts) + "\n)\n"
    with open(OUT, "w") as f:
        f.write(text)
    print(f"{OUT}: {len(parts)} huellas, {len(ids)} redes, {M.COLS}x{M.ROWS} agujeros "
          f"(agujero A-1 en x={X1:.2f} y={Y1:.2f} mm)")


if __name__ == "__main__":
    main()
