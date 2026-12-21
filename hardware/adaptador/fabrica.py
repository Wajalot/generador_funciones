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
"""
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
DELIVERED = ["adaptador_jlcpcb.zip", "adaptador_1a1.pdf", "render_arriba.png", "render_abajo.png", "vista.png"]
PROJECT_FILES = ["adaptador.kicad_sch", "adaptador.kicad_pro", "adaptador.kicad_dru", "fp-lib-table"]
GERBER_LAYERS = "F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,Edge.Cuts"
PRINT_LAYERS = "F.Mask,F.SilkS,F.Fab,Edge.Cuts"     # the mask openings are the pads, without the pour
PRINT_DPI = 600
PRINT_SIZE = 106.0           # mm of the page plotted from its corner: the board and the switch levers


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
        "--generate-map", "--map-format", "gerberx2", "-o", folder + os.sep, board, stdout=subprocess.DEVNULL)
    zpath = os.path.join(out, "adaptador_jlcpcb.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(os.listdir(folder)):
            z.write(os.path.join(folder, name), name)
    print(f"{zpath}: {len(os.listdir(folder))} ficheros")


def printout(board, out):
    """KiCad plots the board at the corner of its page, where a printer would cut it: rasterise it and put it in
    the middle of an A4 sheet, at 1:1, with a 50 mm bar to check the scale of the print."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from PIL import Image

    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "placa.pdf")
        run("kicad-cli", "pcb", "export", "pdf", "--layers", PRINT_LAYERS, "--mode-single", "--black-and-white",
            "--drill-shape-opt", "2", "-o", pdf, board, stdout=subprocess.DEVNULL)
        px = round(PRINT_SIZE / 25.4 * PRINT_DPI)
        run("pdftoppm", "-png", "-r", PRINT_DPI, "-x", 0, "-y", 0, "-W", px, "-H", px, "-singlefile", pdf,
            os.path.join(tmp, "placa"))
        image = Image.open(os.path.join(tmp, "placa.png")).convert("L")
    a4w, a4h = 210.0, 297.0
    fig = plt.figure(figsize=(a4w / 25.4, a4h / 25.4))
    left, top = (a4w - PRINT_SIZE) / 2, 40.0
    ax = fig.add_axes([left / a4w, 1 - (top + PRINT_SIZE) / a4h, PRINT_SIZE / a4w, PRINT_SIZE / a4h])
    ax.imshow(image, cmap="gray", extent=(0, PRINT_SIZE, PRINT_SIZE, 0), interpolation="nearest")
    ax.axis("off")
    bar = fig.add_axes([left / a4w, 1 - (top + PRINT_SIZE + 15) / a4h, 50 / a4w, 4 / a4h])
    bar.plot([0, 50], [0, 0], color="black", linewidth=1.5)
    bar.plot([0, 0], [-1, 1], color="black", linewidth=1.5)
    bar.plot([50, 50], [-1, 1], color="black", linewidth=1.5)
    bar.set_xlim(0, 50)
    bar.set_ylim(-1.2, 1.2)
    bar.axis("off")
    fig.text(left / a4w, 1 - (top + PRINT_SIZE + 22) / a4h,
             "Esta raya mide 50 mm si la hoja sale a tamaño real (imprimir al 100 %, sin ajustar a la página).",
             fontsize=8)
    fig.text(left / a4w, 1 - 25 / a4h, "Adaptador del generador de pulsos: la placa a tamaño real, vista desde "
             "arriba", fontsize=10)
    fig.savefig(os.path.join(out, "adaptador_1a1.pdf"))
    print(os.path.join(out, "adaptador_1a1.pdf"))


def renders(board, out):
    for side, name in (("top", "render_arriba.png"), ("bottom", "render_abajo.png")):
        run("kicad-cli", "pcb", "render", "--side", side, "--width", 1600, "--height", 1600, "--quality", "high",
            "-o", os.path.join(out, name), board, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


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
        shutil.copy(board, os.path.join(HERE, "adaptador.kicad_pcb"))
        print("Escrita", os.path.join(HERE, "adaptador.kicad_pcb"))
        folder = os.path.join(HERE, "fabricacion")
        os.makedirs(folder, exist_ok=True)
        for name in DELIVERED:
            shutil.copy(os.path.join(out, name), folder)
        print("Copiado a", folder + ":", ", ".join(DELIVERED))
    return 0


if __name__ == "__main__":
    sys.exit(main())
