#!/usr/bin/env python3
"""Comprueba que las conexiones del esquema son las del diseño (docs/adaptador.md).

Saca la lista de conexiones (netlist) de adaptador.kicad_sch con kicad-cli y la compara,
red a red, con la lista de abajo, escrita a mano a partir del documento. Sirve para que
un cable mal dibujado no pase desapercibido: el ERC de KiCad no lo ve si todo queda
conectado a algo.

    python3 hardware/adaptador/comprueba_red.py
"""

import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

# Every net of the design, as "reference.pin". Power symbols (#PWR, #FLG) are left out. J1 is the ideaspark
# (odd pins, the left row; even pins, the right row; from the USB end): 1 VIN, 2 3V3, 3 and 4 GND, 11 GPIO27,
# 21 GPIO35, 28 GPIO22. SW1 and SW2 are the slide switches, with the common on pin 2.
EXPECTED = {
    "+5V": "J1.1 C1.1 C2.1 U1.14 D5.1 D7.1 F3.1",
    "+3V3": "J1.2 C3.1 U2.14 D1.1 D3.1 D11.1 R11.2",
    "GND": "J1.3 J1.4 C1.2 C2.2 C3.2 C4.2 R1.2 R2.2 R8.2 R10.2 U1.7 U2.7 U1.1 U1.4 U1.10 U1.13 "
           "D2.2 D4.2 D6.2 D8.2 D9.2 D10.2 D12.2 Q1.3 Q2.3 J2.3 J3.3 J4.3 J5.2 J6.2",
    "A (GPIO22)": "J1.28 R1.1 U2.1 U1.2 U1.5",
    "B (GPIO27)": "J1.11 R2.1 U2.5 U1.9 U1.12",
    "CNT (GPIO35)": "J1.21 R13.2",
    "A·3V3, entre inversores": "U2.2 U2.3",
    "A·3V3, nodo de los diodos": "U2.4 D1.2 D2.1 R3.1",
    "A·3V3, borna": "R3.2 J2.1",
    "B·3V3, entre inversores": "U2.6 U2.9",
    "B·3V3, nodo de los diodos": "U2.8 D3.2 D4.1 R4.1",
    "B·3V3, borna": "R4.2 J2.2",
    "A·5V, nodo de los diodos": "U1.3 D5.2 D6.1 R5.1",
    "A·5V, borna": "R5.2 J3.1",
    "B·5V, nodo de los diodos": "U1.8 D7.2 D8.1 R6.1",
    "B·5V, borna": "R6.2 J3.2",
    "A·OC, salida de U1": "U1.6 R7.1",
    "A·OC, puerta de Q1": "R7.2 R8.1 Q1.1",
    "A·OC, drenador de Q1": "Q1.2 F1.2 D9.1",
    "A·OC, borna": "F1.1 J4.1",
    "B·OC, salida de U1": "U1.11 R9.1",
    "B·OC, puerta de Q2": "R9.2 R10.1 Q2.1",
    "B·OC, drenador de Q2": "Q2.2 F2.2 D10.1",
    "B·OC, borna": "F2.1 J4.2",
    "IN, borna": "J5.1 R12.1 SW1.2",
    "IN, nodo de los diodos": "R12.2 D11.2 D12.1 U2.11 SW2.2",
    "Entrada, entre inversores": "U2.10 U2.13",
    "Entrada, hacia GPIO35": "U2.12 R13.1",
    "FILTRO": "SW2.1 C4.1",
    "PULL-UP": "SW1.1 R11.1",
    "5 V para el sensor": "F3.2 J6.1",
}

# The same nets as they were on the perfboard (plans A, B and C), where J1 was a 6-pin header to the board
# (1 VIN, 2 3V3, 3 GND, 4 GPIO22, 5 GPIO27, 6 GPIO35) and JP1, JP2 were jumpers. montaje.py and the scripts
# built on it use this one, so their drawings stay as they were.
_PERFBOARD = {"J1.4": None, "J1.28": "J1.4", "J1.11": "J1.5", "J1.21": "J1.6",
              "SW1.2": "JP1.1", "SW1.1": "JP1.2", "SW2.2": "JP2.1", "SW2.1": "JP2.2"}
EXPECTED_PERFORADA = {
    name: " ".join(_PERFBOARD.get(p, p) for p in pins.split() if _PERFBOARD.get(p, p))
    for name, pins in EXPECTED.items()}


def netlist():
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "adaptador.net")
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", out,
                        os.path.join(HERE, "adaptador.kicad_sch")], check=True, capture_output=True)
        text = open(out).read()
    nets = {}
    for block in re.split(r"\(net\s+\(code", text)[1:]:
        name = re.search(r'\(name "([^"]*)"\)', block).group(1)
        nodes = {f"{ref}.{pin}" for ref, pin in re.findall(r'\(node\s+\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', block)
                 if not ref.startswith("#")}
        if nodes and not name.startswith("unconnected-"):   # pins marked as not connected
            nets[name] = frozenset(nodes)
    return nets


def main():
    got = netlist()
    want = {name: frozenset(pins.split()) for name, pins in EXPECTED.items()}
    found = set(got.values())
    ok = True
    for name, pins in want.items():
        if pins not in found:
            ok = False
            print(f"MAL  {name}: debería unir {' '.join(sorted(pins))}")
            for net, have in got.items():
                if have & pins:
                    print(f"       en el esquema, {net}: {' '.join(sorted(have))}")
    for net, have in got.items():
        if have not in want.values():
            ok = False
            print(f"SOBRA {net}: {' '.join(sorted(have))}")
    pins = sum(len(p) for p in want.values())
    print(f"{len(want)} redes y {pins} patillas esperadas; {len(got)} redes en el esquema.")
    print("Conexiones correctas." if ok else "Hay diferencias.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
