#!/usr/bin/env python3
"""Enseña en la pantalla del PC un código QR para entrar en la red propia de
respaldo del generador desde un móvil o una tablet: con la cámara, o desde
Ajustes › WiFi › el icono del QR.

La clave sale de AP_PASSWORD en ~/.config/generador-funciones/wifi.env (la
misma que carga tools/wifi_alta.py) y nunca se escribe: llega a qrencode por
la entrada estándar, no en la línea de órdenes, y la imagen vive en una carpeta
privada en memoria (XDG_RUNTIME_DIR) que se borra al cerrar la ventana.

Para que la placa levante esa red, no tiene que estar en la del laboratorio
(si no la encuentra, la levanta sola a los 20 s; ver firmware/README.md).

    tools/wifi_qr.py                    red generador-4238
    tools/wifi_qr.py --ssid generador-XXXX
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile

from wifi_alta import ENV_DEFAULT, comprobar, leer_env

SSID_DEFAULT = "generador-4238"   # "generador-" + the last two bytes of the MAC


def escape(text):
    """Escapes a field of the WIFI: QR format (ZXing): \\ ; , : and "."""
    return "".join("\\" + c if c in '\\;,:"' else c for c in text)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ssid", default=SSID_DEFAULT)
    ap.add_argument("--env", default=ENV_DEFAULT)
    args = ap.parse_args()

    for tool in ("qrencode", "display"):
        if not shutil.which(tool):
            sys.exit(f"Falta {tool} (paquetes qrencode e imagemagick)")

    key = leer_env(args.env).get("AP_PASSWORD", "")
    if not key:
        sys.exit(f"Falta AP_PASSWORD en {args.env}")
    comprobar("AP_PASSWORD", key, 8, 63)
    payload = f"WIFI:T:WPA;S:{escape(args.ssid)};P:{escape(key)};;"

    base = os.environ.get("XDG_RUNTIME_DIR") or None   # RAM, private to the user
    with tempfile.TemporaryDirectory(prefix="wifi_qr_", dir=base) as folder:   # mode 700
        image = os.path.join(folder, "qr.png")
        subprocess.run(["qrencode", "-s", "12", "-m", "3", "-o", image], input=payload.encode(), check=True)
        print(f"QR de {args.ssid} en pantalla. Ciérralo cuando el móvil haya entrado: la imagen se borra.")
        subprocess.run(["display", "-title", args.ssid, image], check=False)
    print("QR borrado.")


if __name__ == "__main__":
    main()
