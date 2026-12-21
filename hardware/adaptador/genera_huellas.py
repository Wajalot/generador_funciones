#!/usr/bin/env python3
"""Writes the project's own footprints into Generador.pretty (the library "Generador" of fp-lib-table).

Two parts have no footprint in the KiCad library:

  - Fuse_Bourns_MF-R010: the resettable fuse. Bourns MF-R datasheet, MF-R010 row: leads 5.1 mm apart
    (±0.7), 0.51 mm thick; body at most 7.4 mm wide (A), 3.1 mm thick (E) and 12.7 mm tall (B).
  - ideaspark_ESP32_1.14in: the ideaspark board, plugged into two 15-way female headers. The pin rows are
    27.94 mm apart (11 holes of 2.54 mm: that is how it went into the perfboard, soldered, on 18/12/2026).
    The outline, the USB and the antenna come from the constants below, measured with a caliper.

Pin numbers of the ideaspark: odd, the left row; even, the right row; from the USB end, seen from the
screen side with the USB at the bottom (as J1 in genera_esquema.py). The footprint's origin is pin 1 (VIN).

    python3 hardware/adaptador/genera_huellas.py
"""
import os
import re
import uuid

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "Generador.pretty")

PITCH = 2.54
ROW_GAP = 11 * PITCH            # 27.94 mm between the two rows (checked on the perfboard)
PINS = 15

# Ideaspark outline, in mm, measured by Joseba on 21/12/2026: the board is 31.5 x 60 mm, the USB sticks out 1 mm,
# pin 1 is 11 mm from the USB end, and the WROOM-32's antenna takes the last 7 mm (it does not stick out).
MEASURED = True
BOARD_L = 60.0          # board length, without the USB
BOARD_W = 31.5          # board width, the rows centred on it
BOARD_USB = 11.0        # from the board edge at the USB end to the centre of pin 1
BOARD_ANT = BOARD_L - BOARD_USB - (PINS - 1) * PITCH    # from the centre of pin 29 to the antenna end: 13.44 mm
USB_OUT = 1.0           # how far the USB connector sticks out past the board edge
USB_W = 9.0             # width of the USB-C connector
ANTENNA = 7.0           # from the antenna end of the board: the module's antenna


def mm(v):
    return pcbnew.FromMM(v)


def pt(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def rect(fp, x0, y0, x1, y1, layer, width):
    s = pcbnew.PCB_SHAPE(fp, pcbnew.SHAPE_T_RECT)
    s.SetStart(pt(x0, y0))
    s.SetEnd(pt(x1, y1))
    s.SetLayer(layer)
    s.SetWidth(mm(width))
    fp.Add(s)


def line(fp, x0, y0, x1, y1, layer, width):
    s = pcbnew.PCB_SHAPE(fp, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pt(x0, y0))
    s.SetEnd(pt(x1, y1))
    s.SetLayer(layer)
    s.SetWidth(mm(width))
    fp.Add(s)


def text(fp, s, x, y, layer, size=1.0, angle=0):
    t = pcbnew.PCB_TEXT(fp)
    t.SetText(s)
    t.SetTextAngleDegrees(angle)
    t.SetPosition(pt(x, y))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(size * 0.15))
    fp.Add(t)


def pad(fp, name, x, y, size, drill, square=False):
    p = pcbnew.PAD(fp)
    p.SetNumber(name)
    p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
    p.SetShape(pcbnew.PAD_SHAPE_RECT if square else pcbnew.PAD_SHAPE_CIRCLE)
    p.SetSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    p.SetDrillSize(pcbnew.VECTOR2I(mm(drill), mm(drill)))
    p.SetLayerSet(p.PTHMask())
    p.SetPosition(pt(x, y))
    fp.Add(p)


def fields(fp, ref_xy, val_xy):
    fp.Reference().SetPosition(pt(*ref_xy))
    fp.Reference().SetLayer(pcbnew.F_SilkS)
    fp.Value().SetPosition(pt(*val_xy))
    fp.Value().SetLayer(pcbnew.F_Fab)


def fuse():
    fp = pcbnew.FOOTPRINT(None)
    fp.SetFPID(pcbnew.LIB_ID("Generador", "Fuse_Bourns_MF-R010"))
    fp.SetLibDescription("Bourns MF-R010 resettable fuse, radial, leads 5.1 mm apart, body 7.4 x 3.1 mm "
                         "(https://www.bourns.com/docs/Product-Datasheets/mfr.pdf)")
    fp.SetKeywords("PTC polyfuse Bourns MF-R")
    fp.SetAttributes(pcbnew.FP_THROUGH_HOLE)
    cx = 2.54
    for n, x in (("1", 0.0), ("2", 5.08)):
        pad(fp, n, x, 0, 1.6, 0.9)
    rect(fp, cx - 3.7, -1.55, cx + 3.7, 1.55, pcbnew.F_Fab, 0.1)
    rect(fp, cx - 3.82, -1.67, cx + 3.82, 1.67, pcbnew.F_SilkS, 0.12)
    rect(fp, cx - 4.0, -1.85, cx + 4.0, 1.85, pcbnew.F_CrtYd, 0.05)
    fields(fp, (cx, -2.8), (cx, 2.8))
    return fp


def ideaspark():
    fp = pcbnew.FOOTPRINT(None)
    fp.SetFPID(pcbnew.LIB_ID("Generador", "ideaspark_ESP32_1.14in"))
    fp.SetLibDescription("ideaspark ESP32 with 1.14 in TFT, on two 1x15 female headers, rows 27.94 mm apart. "
                         + ("Outline measured." if MEASURED else "Outline PROVISIONAL, not measured yet."))
    fp.SetKeywords("ESP32 ideaspark devkit socket")
    fp.SetAttributes(pcbnew.FP_THROUGH_HOLE)
    for i in range(PINS):
        y = -i * PITCH
        pad(fp, str(2 * i + 1), 0.0, y, 1.7, 1.0, square=(i == 0))
        pad(fp, str(2 * i + 2), ROW_GAP, y, 1.7, 1.0)
    top = -(PINS - 1) * PITCH - BOARD_ANT             # antenna end of the board
    bottom = BOARD_USB                                # USB end
    cx = ROW_GAP / 2
    x0, x1 = cx - BOARD_W / 2, cx + BOARD_W / 2
    rect(fp, x0, top, x1, bottom, pcbnew.F_Fab, 0.1)
    rect(fp, cx - USB_W / 2, bottom - 4, cx + USB_W / 2, bottom + USB_OUT, pcbnew.F_Fab, 0.1)
    rect(fp, x0, top, x1, top + ANTENNA, pcbnew.F_Fab, 0.1)
    text(fp, "ANTENA", cx, top + ANTENNA / 2, pcbnew.F_Fab)
    text(fp, "USB", cx, bottom - 2, pcbnew.F_Fab)
    # Silkscreen: the board outline outside the pads, open at the antenna end (it hangs over the cut-out, where
    # nothing prints), and the two female headers. Between the rows, under the board once it is in: which way up.
    end = top + ANTENNA + 1.0
    line(fp, x0 - 0.12, end, x0 - 0.12, bottom + 0.12, pcbnew.F_SilkS, 0.12)
    line(fp, x0 - 0.12, bottom + 0.12, x1 + 0.12, bottom + 0.12, pcbnew.F_SilkS, 0.12)
    line(fp, x1 + 0.12, bottom + 0.12, x1 + 0.12, end, pcbnew.F_SilkS, 0.12)
    text(fp, "ideaspark: pantalla hacia arriba", cx + 1.5, -14.5, pcbnew.F_SilkS, angle=90)
    for x in (0.0, ROW_GAP):
        rect(fp, x - 1.27, -(PINS - 1) * PITCH - 1.27, x + 1.27, 1.27, pcbnew.F_SilkS, 0.12)
    rect(fp, x0 - 0.5, top - 0.5, x1 + 0.5, bottom + USB_OUT + 0.5, pcbnew.F_CrtYd, 0.05)
    # Nothing on copper under the antenna, on either side.
    z = pcbnew.ZONE(fp)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(True)
    z.SetDoNotAllowCopperPour(True)
    z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    z.SetZoneName("antena")
    outline = z.Outline()
    outline.NewOutline()
    for x, y in ((x0, top), (x1, top), (x1, top + ANTENNA), (x0, top + ANTENNA)):
        outline.Append(mm(x), mm(y))
    fp.Add(z)
    fields(fp, (cx - 1.5, -14.5), (cx, top - 1.5))
    fp.Reference().SetTextAngleDegrees(90)
    return fp


def steady_uuids(path, name):
    """KiCad gives every item a random uuid; derive them from the name instead, so a rerun changes nothing."""
    text = open(path).read()
    count = iter(range(10 ** 6))
    text = re.sub(r'\(uuid "[0-9a-f-]+"\)',
                  lambda m: f'(uuid "{uuid.uuid5(uuid.NAMESPACE_URL, f"generador/{name}/{next(count)}")}")', text)
    open(path, "w").write(text)


def main():
    os.makedirs(LIB, exist_ok=True)
    io = pcbnew.PCB_IO_MGR.PluginFind(pcbnew.PCB_IO_MGR.KICAD_SEXP)
    for fp in (fuse(), ideaspark()):
        io.FootprintSave(LIB, fp)
        name = fp.GetFPID().GetLibItemName().wx_str()
        steady_uuids(os.path.join(LIB, name + ".kicad_mod"), name)
        print("Escrita", name)
    if not MEASURED:
        print("Ojo: el contorno de la ideaspark es PROVISIONAL (sin medir).")


if __name__ == "__main__":
    main()
