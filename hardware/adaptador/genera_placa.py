#!/usr/bin/env python3
"""Writes the adapter's PCB (for JLCPCB) from the schematic: parts placed, nets assigned, outline and holes.

Takes the parts, their footprints and the nets from adaptador.kicad_sch (through kicad-cli), places each footprint
where PLACE says, and writes a KiCad 9 board with:

  - the outline (Edge.Cuts), with a cut-out under the ideaspark's antenna: neither copper nor board under it;
  - four M3 mounting holes;
  - every pad on its net, and each footprint linked to its symbol, so that KiCad's DRC can check the board
    against the schematic (the same as "Update PCB from schematic", without the dialog);
  - the JLCPCB-friendly design rules below.

The tracks are not here: rutas.py routes them on the board this script writes.

    python3 hardware/adaptador/genera_placa.py SALIDA.kicad_pcb [--vista VISTA.png]

--vista draws the placement with each net in its colour and the connections still to route (the "ratsnest").
"""
import math
import os
import re
import subprocess
import sys
import tempfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
SCH = os.path.join(HERE, "adaptador.kicad_sch")
SYS_FP = "/usr/share/kicad/footprints"
PROJECT_LIBS = {"Generador": os.path.join(HERE, "Generador.pretty")}

# --- The board -------------------------------------------------------------------------------------
W, H = 100.0, 100.0
# Cut-out under the antenna (x0, y0, x1, y1), open to the back edge. PROVISIONAL, like the ideaspark outline.
NOTCH = (50.3, 0.0, 59.7, 34.3)
HOLES = [(96.5, 3.5), (3.5, 96.5), (96.5, 96.5)]   # M3, 3.2 mm (the fourth, still to place)

# JLCPCB, two layers, 1.6 mm: 0.127 mm track and gap at the limit; we stay well above it.
CLEARANCE = 0.25
TRACK = 0.3           # signals
POWER_TRACK = 0.45    # +5V and +3V3 (a few tens of mA; the 0.635 mm routing grid fits it)
VIA = (0.7, 0.35)     # diameter, drill
EDGE_CLEARANCE = 0.5

# --- Placement: reference -> (x, y, rotation), x to the right and y down, in mm, pad 1 at (x, y) ----------------
# Rotation as in KiCad (counter-clockwise on screen). Two-pin axial parts at 270 have pad 1 on top, at 90 below.
PLACE = {
    # The ideaspark, USB to the left (it sticks out of the left edge), screen up, antenna over the cut-out.
    "J1": (11.43, 3.81, 270),
    # Terminal blocks along the front edge, wires coming in from the front.
    "J4": (10.16, 95.25, 0),     # A·OC, B·OC, GND
    "J3": (33.02, 95.25, 0),     # A·5V, B·5V, GND
    "J2": (55.88, 95.25, 0),     # A·3V3, B·3V3, GND
    "J6": (72.39, 95.25, 0),     # 5 V for a sensor, GND
    "J5": (83.82, 95.25, 0),     # IN, GND
    # Chips, in a row under the ideaspark.
    "U1": (20.32, 46.99, 90),
    "U2": (50.8, 46.99, 90),
    "C1": (13.97, 38.1, 270),
    "C2": (8.89, 38.1, 270),
    "C3": (45.72, 41.91, 270),
    "R1": (44.45, 36.195, 180),
    "R2": (20.32, 35.56, 0),
    # 5 V outputs, over J3: the series resistor right above its pin, the diodes beside it.
    "R5": (33.02, 77.47, 270),
    "R6": (38.1, 77.47, 270),
    "D6": (29.21, 77.47, 270),
    "D5": (29.21, 63.5, 270),
    "D8": (41.91, 77.47, 270),
    "D7": (41.91, 63.5, 270),
    # 3.3 V outputs, over J2, the same.
    "R3": (55.88, 77.47, 270),
    "R4": (60.96, 77.47, 270),
    "D2": (52.07, 77.47, 270),
    "D1": (52.07, 63.5, 270),
    "D4": (64.77, 77.47, 270),
    "D3": (64.77, 63.5, 270),
    # Open collector, over J4.
    "Q1": (3.81, 62.23, 0),
    "Q2": (15.24, 62.23, 0),
    "R7": (3.81, 45.72, 270),
    "R8": (7.62, 55.88, 90),
    "R9": (15.24, 46.99, 270),
    "R10": (19.05, 52.07, 0),
    "F1": (10.16, 87.63, 90),
    "F2": (15.24, 87.63, 90),
    "D9": (5.08, 69.85, 270),
    "D10": (21.59, 69.85, 270),
    # 5 V for the sensor, over J6.
    "F3": (72.39, 82.55, 270),
    # The input, over J5, with the switches on the right edge.
    "R12": (83.82, 87.63, 90),
    "D11": (80.01, 63.5, 270),
    "D12": (80.01, 73.66, 270),
    "R11": (90.17, 58.42, 270),
    "C4": (90.17, 46.99, 270),
    "R13": (69.85, 36.83, 0),
    "SW1": (97.6, 84.0, 90),
    "SW2": (97.6, 70.0, 90),
}


def mm(v):
    return pcbnew.FromMM(v)


def pt(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


# --- The schematic, through kicad-cli --------------------------------------------------------------------

def read_netlist():
    """Parts {ref: (value, footprint, symbol uuid)} and nets {name: [(ref, pin), ...]} of the schematic."""
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "a.net")
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", out, SCH],
                       check=True, capture_output=True)
        text = open(out).read()
    parts = {}
    comps = text[text.index("(components"):text.index("(libparts")]
    for block in re.split(r"\(comp\s+\(ref", comps)[1:]:
        ref = re.match(r'\s*"([^"]+)"', block).group(1)
        value = re.search(r'\(value "([^"]*)"\)', block).group(1)
        fp = re.search(r'\(footprint "([^"]*)"\)', block).group(1)
        stamp = re.search(r'\(tstamps "([^"]*)"\)', block).group(1)
        parts[ref] = (value, fp, stamp)
    nets = {}
    for block in re.split(r"\(net\s+\(code", text)[1:]:
        name = re.search(r'\(name "([^"]*)"\)', block).group(1)
        nets[name] = re.findall(r'\(node\s+\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', block)
    return parts, nets


def load_footprint(fpid):
    lib, name = fpid.split(":")
    path = PROJECT_LIBS.get(lib) or os.path.join(SYS_FP, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        sys.exit(f"No encuentro la huella {fpid}")
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


# --- The board -------------------------------------------------------------------------------------------

def segment(board, a, b, layer=pcbnew.Edge_Cuts, width=0.1):
    s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pt(*a))
    s.SetEnd(pt(*b))
    s.SetLayer(layer)
    s.SetWidth(mm(width))
    board.Add(s)


def outline(board):
    x0, y0, x1, y1 = NOTCH
    pts = [(0, 0), (x0, 0), (x0, y1), (x1, y1), (x1, 0), (W, 0), (W, H), (0, H)]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        segment(board, a, b)


def rules(board):
    ds = board.GetDesignSettings()
    ds.m_MinClearance = mm(CLEARANCE)
    ds.m_TrackMinWidth = mm(0.2)
    ds.m_ViasMinSize = mm(0.6)
    ds.m_MinThroughDrill = mm(0.3)
    ds.m_CopperEdgeClearance = mm(EDGE_CLEARANCE)
    ds.SetCopperLayerCount(2)
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(mm(CLEARANCE))
    nc.SetTrackWidth(mm(TRACK))
    nc.SetViaDiameter(mm(VIA[0]))
    nc.SetViaDrill(mm(VIA[1]))


def build(out):
    parts, nets = read_netlist()
    missing = sorted(set(parts) - set(PLACE))
    if missing:
        sys.exit("Sin sitio en PLACE: " + ", ".join(missing))
    board = pcbnew.BOARD()
    rules(board)
    netinfo = {}
    for name in nets:
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        netinfo[name] = ni
    pin_net = {(ref, pin): name for name, nodes in nets.items() for ref, pin in nodes}
    for ref, (value, fpid, stamp) in sorted(parts.items()):
        fp = load_footprint(fpid)
        fp.SetReference(ref)
        fp.SetValue(value)
        fp.SetPath(pcbnew.KIID_PATH("/" + stamp))
        x, y, rot = PLACE[ref]
        fp.SetPosition(pt(x, y))
        fp.SetOrientationDegrees(rot)
        board.Add(fp)
        for pad in fp.Pads():
            name = pin_net.get((ref, pad.GetNumber()))
            if name:
                pad.SetNet(netinfo[name])
    for i, (x, y) in enumerate(HOLES, start=1):
        fp = load_footprint("MountingHole:MountingHole_3.2mm_M3")
        fp.SetReference(f"H{i}")
        fp.SetValue("M3")
        fp.SetBoardOnly(True)
        fp.SetExcludedFromBOM(True)
        fp.SetPosition(pt(x, y))
        board.Add(fp)
    outline(board)
    board.Save(out)
    return board


# --- A quick look ------------------------------------------------------------------------------------------

def overlaps(board):
    """Pairs of footprints whose courtyards overlap (the ideaspark's is left out: parts may go under it)."""
    boxes = []
    for fp in board.GetFootprints():
        c = fp.GetCourtyard(pcbnew.F_CrtYd)
        if c.OutlineCount():
            boxes.append((fp.GetReference(), c))
    found = []
    for i, (ra, a) in enumerate(boxes):
        for rb, b in boxes[i + 1:]:
            if "J1" in (ra, rb):
                continue
            if a.Collide(b):
                found.append((ra, rb))
    return found


def view(board, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Polygon, Rectangle

    fig, ax = plt.subplots(figsize=(11, 11))
    x0, y0, x1, y1 = NOTCH
    ax.add_patch(Polygon([(0, 0), (x0, 0), (x0, y1), (x1, y1), (x1, 0), (W, 0), (W, H), (0, H)],
                         closed=True, facecolor="#e8f0e0", edgecolor="black"))
    names = sorted({p.GetNetname() for fp in board.GetFootprints() for p in fp.Pads() if p.GetNetname()})
    cmap = plt.get_cmap("tab20")
    colour = {n: cmap(i % 20) for i, n in enumerate(n for n in names if not n.startswith("unconnected"))}
    colour.update({"GND": (0.2, 0.2, 0.2, 1), "+5V": (0.85, 0.1, 0.1, 1), "+3V3": (0.95, 0.5, 0.0, 1)})
    for fp in board.GetFootprints():
        c = fp.GetCourtyard(pcbnew.F_CrtYd)
        if c.OutlineCount():
            pts = [(pcbnew.ToMM(v.x), pcbnew.ToMM(v.y)) for v in c.COutline(0).CPoints()]
            ax.add_patch(Polygon(pts, closed=True, fill=False, edgecolor="#8888aa", linewidth=0.6))
        for pad in fp.Pads():
            p = pad.GetPosition()
            r = pcbnew.ToMM(max(pad.GetSize().x, pad.GetSize().y)) / 2
            n = pad.GetNetname()
            ax.add_patch(Circle((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)), r,
                                color=colour.get(n, (0.8, 0.8, 0.8, 1)), zorder=3))
        bb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox() if c.OutlineCount() else None
        if bb is not None and fp.GetReference() != "J1":
            ax.text(pcbnew.ToMM(bb.GetCenter().x), pcbnew.ToMM(bb.GetCenter().y), fp.GetReference(),
                    ha="center", va="center", fontsize=6, zorder=5)
    # Ratsnest: a minimum spanning tree per net (GND left out: it goes to the copper pour).
    by_net = {}
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            n = pad.GetNetname()
            if n and not n.startswith("unconnected") and n != "GND":
                p = pad.GetPosition()
                by_net.setdefault(n, []).append((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)))
    for n, pts in by_net.items():
        done, rest = [pts[0]], pts[1:]
        while rest:
            a, b = min(((a, b) for a in done for b in rest), key=lambda ab: math.dist(*ab))
            ax.plot([a[0], b[0]], [a[1], b[1]], color=colour[n], linewidth=0.9, zorder=4)
            done.append(b)
            rest.remove(b)
    for x, y in HOLES:
        ax.add_patch(Circle((x, y), 1.6, fill=False, edgecolor="black"))
    ax.set_xlim(-3, W + 8)
    ax.set_ylim(H + 3, -3)
    ax.set_aspect("equal")
    ax.set_xticks(range(0, int(W) + 1, 10))
    ax.set_yticks(range(0, int(H) + 1, 10))
    ax.grid(True, linewidth=0.3)
    fig.savefig(path, dpi=110, bbox_inches="tight")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    board = build(sys.argv[1])
    for a, b in overlaps(board):
        print(f"se pisan: {a} y {b}")
    if "--vista" in sys.argv:
        view(board, sys.argv[sys.argv.index("--vista") + 1])
    print("Escrita", sys.argv[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
