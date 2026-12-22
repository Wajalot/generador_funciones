#!/usr/bin/env python3
"""Builds the adapter's PCB from the schematic, checks it, and writes everything JLCPCB needs.

    python3 hardware/adaptador/fabrica.py SALIDA [--proyecto]

SALIDA is a folder (made if missing) that ends up as a copy of the KiCad project, with:

  adaptador.kicad_pcb        the board: parts placed by genera_placa.py, tracks by rutas.py
  drc.rpt                    KiCad's DRC with the check against the schematic; anything but zero stops here
  vista.png                  the board with each net in its colour (bottom-layer tracks dashed)
  gerber/                    Gerbers and drill files, as JLCPCB asks for them
  adaptador_jlcpcb.zip       the same, zipped: the file to upload
  adaptador_1a1.pdf          the board at real size, to print and lay the parts on before ordering
  render_arriba.png, render_abajo.png   KiCad's 3D view

--proyecto also copies the board to hardware/adaptador/adaptador.kicad_pcb (KiCad must be closed), and what is
handed over (the zip, the 1:1 PDF, the renders and the view) to hardware/adaptador/fabricacion/, which is in git.
It copies only what has changed, so that git shows a change only when there is one: the build is the same on every
run, except for the dates KiCad stamps in the Gerbers and the drill files, which are left out of the comparison,
and the noise of the 3D ray tracer, so the renders are copied when the board changes (or when they are missing:
delete them to make them again).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
DELIVERED = ["adaptador_jlcpcb.zip", "adaptador_1a1.pdf", "render_arriba.png", "render_abajo.png", "vista.png"]
PROJECT_FILES = ["adaptador.kicad_sch", "adaptador.kicad_pro", "adaptador.kicad_dru", "fp-lib-table"]
GERBER_LAYERS = "F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,Edge.Cuts"
# The mask openings are the pads, without the pour; Dwgs.User carries the title and the 50 mm line.
PRINT_LAYERS = "F.Mask,F.SilkS,F.Fab,Edge.Cuts,Dwgs.User"
PRINT_AT = (53.0, 45.0)      # mm: where the board's corner goes on the A4, so that the board and levers are centred


def run(*cmd, **kw):
    return subprocess.run([str(c) for c in cmd], check=True, **kw)


def copy_project(out):
    os.makedirs(out, exist_ok=True)
    for name in PROJECT_FILES:
        shutil.copy(os.path.join(HERE, name), out)
    lib = os.path.join(out, "Generador.pretty")
    shutil.rmtree(lib, ignore_errors=True)
    shutil.copytree(os.path.join(HERE, "Generador.pretty"), lib)


def build(out):
    board = os.path.join(out, "adaptador.kicad_pcb")
    with tempfile.TemporaryDirectory() as tmp:
        bare = os.path.join(tmp, "sin_pistas.kicad_pcb")
        run(sys.executable, os.path.join(HERE, "genera_placa.py"), bare)
        run(sys.executable, os.path.join(HERE, "rutas.py"), bare, board, "--vista", os.path.join(out, "vista.png"))
    return board


def drc(board, out):
    report = os.path.join(out, "drc.rpt")
    run("kicad-cli", "pcb", "drc", "--schematic-parity", "-o", report, board, stdout=subprocess.DEVNULL)
    text = open(report).read()
    found = [line for line in text.splitlines() if line.startswith("** Found")]
    print("\n".join(found))
    if any(not line.startswith("** Found 0 ") for line in found):
        sys.exit(f"El DRC no sale limpio: mira {report}")


def gerbers(board, out):
    folder = os.path.join(out, "gerber")
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    run("kicad-cli", "pcb", "export", "gerbers", "--layers", GERBER_LAYERS, "--subtract-soldermask",
        "--no-x2", "--no-netlist", "-o", folder + os.sep, board, stdout=subprocess.DEVNULL)
    run("kicad-cli", "pcb", "export", "drill", "--format", "excellon", "--excellon-units", "mm",
        "--excellon-zeros-format", "decimal", "--excellon-oval-format", "alternate", "--excellon-separate-th",
        "-o", folder + os.sep, board, stdout=subprocess.DEVNULL)
    # No drill maps: JLCPCB's viewer took them for one more layer, with the legend overprinted under the board.
    zpath = os.path.join(out, "adaptador_jlcpcb.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(os.listdir(folder)):
            z.write(os.path.join(folder, name), name)
    print(f"{zpath}: {len(os.listdir(folder))} ficheros")


def printout(board, out):
    """The board at 1:1 in the middle of a portrait A4, with a 50 mm line to check the scale of the print. KiCad
    plots a board where it sits on its page, which for this one is the corner, where a printer would cut it, so a
    copy is moved to the middle first. The PDF stays vector: sharp at any zoom and on paper."""
    import pcbnew
    mm = pcbnew.FromMM
    sheet = pcbnew.LoadBoard(board)
    dx, dy = PRINT_AT
    shift = pcbnew.VECTOR2I(mm(dx), mm(dy))
    for items in (sheet.GetFootprints(), sheet.GetTracks(), sheet.GetDrawings(), sheet.Zones()):
        for item in items:
            item.Move(shift)
    layer = sheet.GetLayerID("Dwgs.User")

    def text(words, x, y, size):
        t = pcbnew.PCB_TEXT(sheet)
        t.SetText(words)
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(size * 0.14))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        t.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        sheet.Add(t)

    text("Adaptador del generador de pulsos: la placa a tamaño real, vista desde arriba", dx, dy - 20, 2.2)
    y = dy + 115
    line = pcbnew.PCB_SHAPE(sheet)
    line.SetShape(pcbnew.SHAPE_T_SEGMENT)
    line.SetLayer(layer)
    width = 0.5
    line.SetWidth(mm(width))
    # KiCad ends a line with round caps that stick out half its width: start and end that much inside, so that
    # the line measures 50 mm end to end.
    line.SetStart(pcbnew.VECTOR2I(mm(dx + width / 2), mm(y)))
    line.SetEnd(pcbnew.VECTOR2I(mm(dx + 50 - width / 2), mm(y)))
    sheet.Add(line)
    text("Esta raya mide 50 mm de punta a punta si la hoja sale a tamaño real", dx, y + 5, 1.8)
    text("(imprimir al 100 %, sin ajustar a la página).", dx, y + 8, 1.8)
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "a4.kicad_pcb")
        sheet.Save(path)
        with open(path) as f:
            content, n = re.subn(r'\(paper "A4"\)', '(paper "A4" portrait)', f.read())
        if n != 1:
            sys.exit("No encuentro el tamaño de página en la copia de la placa")
        with open(path, "w") as f:
            f.write(content)
        pdf = os.path.join(out, "adaptador_1a1.pdf")
        run("kicad-cli", "pcb", "export", "pdf", "--layers", PRINT_LAYERS, "--mode-single", "--black-and-white",
            "--drill-shape-opt", "2", "-o", pdf, path, stdout=subprocess.DEVNULL)
    print(pdf)


def renders(board, out):
    for side, name in (("top", "render_arriba.png"), ("bottom", "render_abajo.png")):
        run("kicad-cli", "pcb", "render", "--side", side, "--width", 1600, "--height", 1600, "--quality", "high",
            "-o", os.path.join(out, name), board, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


STAMP = re.compile(rb"^.*(CreationDate|KiCad.* date ).*$", re.M)    # the time of the export


def unstamped_zip(path):
    """The files in a zip, without the lines where KiCad writes the time of the export."""
    with zipfile.ZipFile(path) as z:
        return {name: STAMP.sub(b"", z.read(name)) for name in z.namelist()}


def changed(new, old, board_changed):
    if not os.path.exists(old):
        return True
    name = os.path.basename(new)
    if name.startswith("render_"):
        return board_changed
    if name.endswith(".zip"):
        return unstamped_zip(new) != unstamped_zip(old)
    with open(new, "rb") as a, open(old, "rb") as b:
        if name.endswith(".pdf"):
            return STAMP.sub(b"", a.read()) != STAMP.sub(b"", b.read())
        return a.read() != b.read()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    out = os.path.abspath(args[0])
    if os.path.realpath(out) == os.path.realpath(HERE):
        sys.exit("SALIDA tiene que ser otra carpeta: para la del proyecto, --proyecto")
    copy_project(out)
    board = build(out)
    drc(board, out)
    gerbers(board, out)
    printout(board, out)
    renders(board, out)
    if "--proyecto" in sys.argv:
        locks = [n for n in os.listdir(HERE) if n.endswith(".lck")]
        if locks:
            sys.exit(f"KiCad tiene abierto el proyecto ({', '.join(locks)}): ciérralo y repite")
        mine = os.path.join(HERE, "adaptador.kicad_pcb")
        board_changed = changed(board, mine, True)
        if board_changed:
            shutil.copy(board, mine)
            print("Escrita", mine)
        folder = os.path.join(HERE, "fabricacion")
        os.makedirs(folder, exist_ok=True)
        new = [name for name in DELIVERED
               if changed(os.path.join(out, name), os.path.join(folder, name), board_changed)]
        for name in new:
            shutil.copy(os.path.join(out, name), folder)
        if not board_changed and not new:
            print("Nada cambia en el proyecto")
        elif new:
            print("Copiado a", folder + ":", ", ".join(new))
    return 0


if __name__ == "__main__":
    sys.exit(main())
