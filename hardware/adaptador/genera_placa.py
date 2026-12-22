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

    python3 hardware/adaptador/genera_placa.py SALIDA.kicad_pcb [--vista VISTA.png] [--colocacion JSON[:N]]

--vista draws the placement with each net in its colour and the connections still to route (the "ratsnest").
--colocacion takes the placement from busca_placa.py's results instead of PLACE (N: which one, 0 is the best).
"""
import json
import math
import os
import re
import subprocess
import sys
import tempfile

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import genera_huellas as HU  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SCH = os.path.join(HERE, "adaptador.kicad_sch")
SYS_FP = "/usr/share/kicad/footprints"
PROJECT_LIBS = {"Generador": os.path.join(HERE, "Generador.pretty")}

# --- The board -------------------------------------------------------------------------------------
W, H = 100.0, 100.0
# M3, 3.2 mm. The top-left corner is under the ideaspark: that hole goes just below it, on the left edge.
HOLES = [(96.5, 3.5), (3.5, 96.5), (96.5, 96.5), (3.5, 38.0)]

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
    # Terminal blocks along the front edge, wires coming in from the front (1.3 mm in, so their outline prints).
    "J4": (10.16, 93.98, 0),     # A·OC, B·OC, GND
    "J3": (33.02, 93.98, 0),     # A·5V, B·5V, GND
    "J2": (55.88, 93.98, 0),     # A·3V3, B·3V3, GND
    "J6": (72.39, 93.98, 0),     # 5 V for a sensor, GND
    "J5": (83.82, 93.98, 0),     # IN, GND
    # Logic, in a row under the ideaspark: the 5 V buffer over the open collector and the 5 V outputs, the 3.3 V
    # Schmitt trigger over the 3.3 V outputs and towards the input, with room between them. Decoupling next to
    # each supply pin; the bulk capacitor where +5V comes in from the ideaspark; the pull-downs of A and B between
    # the chips, A's right under the pin it comes down from.
    "C2": (11.43, 40.64, 90),
    "U1": (22.86, 50.8, 90),
    "C1": (22.86, 39.37, 0),
    "R13": (48.26, 36.83, 180),
    "R1": (44.45, 40.64, 270),
    "R2": (49.53, 40.64, 270),
    "C3": (53.34, 43.18, 270),
    "U2": (58.42, 50.8, 90),
    # Open collector, over J4: gate resistor and pull-down over each transistor, TVS beside it, the fuse right above
    # its terminal. The transistors face backwards: the metal tab (the drain, up to 24 V) looks at the TVS, which
    # is on the drain too, and not at the gate resistors.
    "Q1": (8.89, 62.23, 180),
    "Q2": (20.32, 62.23, 180),
    "R7": (3.81, 46.99, 270),
    "R8": (7.62, 57.15, 90),
    "R9": (12.7, 46.99, 270),
    "R10": (16.51, 57.15, 90),
    "D9": (3.81, 67.31, 270),
    "D10": (20.32, 67.31, 270),
    "F1": (10.16, 83.82, 90),
    "F2": (15.24, 83.82, 90),
    # 5 V outputs, over J3: the series resistor right above its terminal, the clamp to GND beside it on the same
    # row, the clamp to +5V above that.
    "D5": (29.21, 59.69, 270),
    "D6": (29.21, 73.66, 270),
    "R5": (33.02, 73.66, 270),
    "R6": (38.1, 73.66, 270),
    "D7": (41.91, 59.69, 270),
    "D8": (41.91, 73.66, 270),
    # 3.3 V outputs, over J2, the same.
    "D1": (52.07, 59.69, 270),
    "D2": (52.07, 73.66, 270),
    "R3": (55.88, 73.66, 270),
    "R4": (60.96, 73.66, 270),
    "D3": (64.77, 59.69, 270),
    "D4": (64.77, 73.66, 270),
    # 5 V for the sensor, over J6.
    "F3": (72.39, 78.74, 270),
    # The input, over J5, with the switches on the right edge and a strip left of them for their labels.
    "D11": (80.01, 50.8, 270),
    "D12": (83.82, 58.42, 270),
    "R12": (83.82, 83.82, 90),
    "R11": (87.63, 83.82, 90),
    "C4": (87.63, 71.12, 90),
    "SW1": (97.6, 84.0, 90),
    "SW2": (97.6, 70.0, 90),
}


def antenna_notch(margin=0.5):
    """Cut-out under the ideaspark's antenna (x0, y0, x1, y1), open to the back edge, from its footprint's sizes.
    The ideaspark lies with the USB to the left (rotation 270): its pins run to the right from pin 1."""
    x, y, rot = PLACE["J1"]
    assert rot == 270
    left = x - HU.BOARD_USB
    right = left + HU.BOARD_L
    bottom = y + HU.ROW_GAP + (HU.BOARD_W - HU.ROW_GAP) / 2
    return (right - HU.ANTENNA - margin, 0.0, right + margin, bottom + margin)


NOTCH = antenna_notch()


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


# --- Silkscreen ----------------------------------------------------------------------------------------------
# JLCPCB: text 1 mm tall with 0.15 mm strokes is the smallest that reads well. The figures come from
# docs/adaptador.md: if one changes there, it changes here.
TEXT, STROKE = 1.0, 0.15
LABELS = {"J4": ["A·OC", "B·OC", "GND"], "J3": ["A·5V", "B·5V", "GND"], "J2": ["A·3V3", "B·3V3", "GND"],
          "J6": ["5V", "GND"], "J5": ["IN", "GND"]}
SWITCHES = {"SW1": "PULL-UP", "SW2": "FILTRO"}
# Checked against the C&K OS series datasheet (page I-42, 22/12/2026): position 1, with the slider at the pin 1
# end, joins pin 1 to the common (pin 2), and pin 1 carries the function (R11, C4). So ON is the pin 1 end.
ON_AT_PIN1 = True
NO_REFERENCE = ("J", "SW", "H")      # terminals and switches carry their labels instead; holes, nothing
# Two blocks of text. In the free corner right of the antenna, what each terminal and switch is, for use; between
# the ideaspark's rows, under it, the value of every part, for assembly (the ideaspark goes in last).
TITLE_AT = (63.0, 6.6)
PANEL_AT = (63.0, 10.6)              # first line; a second column at +11.5 mm
PANEL = [
    ("A·OC B·OC", "colector abierto,"),
    ("", "hasta 24 V y 100 mA"),
    ("A·5V B·5V", "330 Ω en serie"),
    ("A·3V3 B·3V3", "330 Ω en serie"),
    ("IN", "de 3,3 a 24 V (±30 V)"),
    ("", "nunca 24 V de alterna"),
    ("5V", "sensor, hasta 100 mA"),
    ("PULL-UP", "10 kΩ de IN a 3,3 V"),
    ("FILTRO", "10 kΩ + 100 nF, 160 Hz"),
    ("En reposo", "PULL-UP ON, FILTRO OFF"),
]
VALUES_AT = [(3.0, 21.0), (30.0, 21.0)]   # two columns, the values 13.5 mm right of the references
VALUES = [
    ("R1 R2 R8 R10", "100k"), ("R3-R7 R9 R13", "330"), ("R11 R12", "10k"), ("C1 C3 C4", "100n"),
    ("C2", "10µ"), ("U1", "74(A)HCT125"),
    ("D1-D8", "1N5819"), ("D9 D10", "P6KE33A"), ("D11 D12", "1N4148"), ("F1-F3", "MF-R010"),
    ("Q1 Q2", "IRL510"), ("U2", "74HC14"),
]


def text(board, s, x, y, size=TEXT, angle=0, align="center", layer=pcbnew.F_SilkS):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(STROKE if size < 1.5 else 0.25))
    t.SetTextAngleDegrees(angle)
    t.SetHorizJustify({"left": pcbnew.GR_TEXT_H_ALIGN_LEFT, "center": pcbnew.GR_TEXT_H_ALIGN_CENTER,
                       "right": pcbnew.GR_TEXT_H_ALIGN_RIGHT}[align])
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    t.SetPosition(pt(x, y))
    board.Add(t)
    return t


def silk_box(fp):
    """Bounding box of a footprint's own silkscreen drawing (x0, y0, x1, y1), on the board."""
    boxes = [item.GetBoundingBox() for item in fp.GraphicalItems()
             if isinstance(item, pcbnew.PCB_SHAPE) and item.GetLayer() == pcbnew.F_SilkS]
    if not boxes:
        return None
    return (min(pcbnew.ToMM(b.GetLeft()) for b in boxes), min(pcbnew.ToMM(b.GetTop()) for b in boxes),
            max(pcbnew.ToMM(b.GetRight()) for b in boxes), max(pcbnew.ToMM(b.GetBottom()) for b in boxes))


def references(board):
    """Each reference inside its part's outline, along its long side; hidden where a label says more."""
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        field = fp.Reference()
        field.SetTextSize(pcbnew.VECTOR2I(mm(TEXT), mm(TEXT)))
        field.SetTextThickness(mm(STROKE))
        if ref == "J1":
            continue                      # its footprint places it
        if ref.rstrip("0123456789") in NO_REFERENCE:
            field.SetVisible(False)
            continue
        box = silk_box(fp)
        x0, y0, x1, y1 = box
        upright = (y1 - y0) > (x1 - x0)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if fp.GetFPID().GetLibItemName().wx_str().startswith("D_DO-35"):
            cx = x0 - 1.0                 # too thin for text: beside it
        if ref == "C2":
            cx, cy, upright = x1 + 1.6, cy, True
        if ref.startswith("Q"):              # in the middle cell of the strip that marks the tab
            cy, upright = (y1 - 0.75 if PLACE[ref][2] == 180 else y0 + 0.75), False
        field.SetTextAngleDegrees(90 if upright else 0)
        field.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
        field.SetPosition(pt(cx, cy))


def silkscreen(board):
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    references(board)
    # The name of every terminal, right behind it.
    for ref, names in LABELS.items():
        x, y, _ = PLACE[ref]
        for k, name in enumerate(names):
            text(board, name, x + k * 5.08, y - 6.6)
    # The switches: their name along them, and which way is ON.
    for ref, name in SWITCHES.items():
        x, y, rot = PLACE[ref]
        assert rot == 90                  # pins 1, 2, 3 upwards from (x, y)
        text(board, name, x - 4.1, y - 2.0, angle=90)
        on, off = (y + 1.9, y - 5.9) if ON_AT_PIN1 else (y - 5.9, y + 1.9)
        text(board, "ON", x - 5.0, on, align="right")
        text(board, "OFF", x - 5.0, off, align="right")
    # The USB end of the ideaspark.
    x, y, _ = PLACE["J1"]
    text(board, "USB", 2.2, y + HU.ROW_GAP / 2, angle=90)
    # The blocks of text.
    text(board, "GENERADOR DE PULSOS", *TITLE_AT, size=1.5, align="left")
    text(board, "Adaptador · v1 · 12/2026", TITLE_AT[0], TITLE_AT[1] + 2.2, align="left")
    px, py = PANEL_AT
    for k, (name, what) in enumerate(PANEL):
        y = py + 2.0 + k * 1.6
        if name:
            text(board, name, px, y, align="left")
        text(board, what, px + 11.5, y, align="left")
    for k, (refs, value) in enumerate(VALUES):
        x, y = VALUES_AT[k // 6]
        y += (k % 6) * 1.6
        text(board, refs, x, y, align="left")
        text(board, value, x + 13.5, y, align="left")
    # Underneath, what the board is. No "JLCJLCJLCJLC" for the order number: in December 2026 JLCPCB leaves it out
    # for free ("Eliminar marca"), and the text would then be printed as it is.
    text(board, "Generador de pulsos · adaptador v1", 50.0, 97.5, layer=pcbnew.B_SilkS)
    return fps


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
    pcbnew.KIID.SeedGenerator(1)      # the same uuids on every run, so a rebuild only changes what changed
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
    silkscreen(board)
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
    if "--colocacion" in sys.argv:
        path, _, n = sys.argv[sys.argv.index("--colocacion") + 1].partition(":")
        found = json.load(open(path))[int(n or 0)]["colocacion"]
        PLACE.update({ref: tuple(v) for ref, v in found.items()})
    board = build(sys.argv[1])
    for a, b in overlaps(board):
        print(f"se pisan: {a} y {b}")
    if "--vista" in sys.argv:
        view(board, sys.argv[sys.argv.index("--vista") + 1])
    print("Escrita", sys.argv[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
