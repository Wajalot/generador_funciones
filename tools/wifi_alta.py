#!/usr/bin/env python3
"""Da de alta el generador en la WiFi del laboratorio, por USB.

Lee las credenciales de ~/.config/generador-funciones/wifi.env (modo 600,
fuera de git), con líneas CLAVE=valor:

    WIFI_SSID=...       red del laboratorio
    WIFI_PASSWORD=...   su clave (vacía solo si la red es abierta)
    AP_PASSWORD=...     clave de la red propia de respaldo del generador
    OTA_PASSWORD=...    clave de las actualizaciones por WiFi (tools/ota.py);
                        opcional: sin ella, la placa no las acepta

Las manda a la placa con los comandos WIFI del protocolo, le pide que se
conecte, espera a que coja IP y prueba el protocolo por TCP (puerto 5025).

Nunca escribe una clave: ni en pantalla ni en los mensajes de error.

    tools/wifi_alta.py                  todo: respaldo, red del laboratorio y prueba TCP
    tools/wifi_alta.py --solo-respaldo  solo la clave de la red de respaldo (y la de OTA, si está)
    tools/wifi_alta.py --solo-ota       solo la clave de OTA: no toca la WiFi
    tools/wifi_alta.py --estado         solo mira: WIFI STATUS y prueba TCP
"""

import argparse
import os
import socket
import string
import sys
import time

from verify_signal import Board

ENV_DEFAULT = os.path.expanduser("~/.config/generador-funciones/wifi.env")
PORT_TCP = 5025
IP_ESPERADA = "10.50.0.11"   # reserva DHCP de la red del laboratorio
ESPERA_UNION_S = 45


def leer_env(path):
    if not os.path.exists(path):
        sys.exit(f"No existe {path}")
    if os.stat(path).st_mode & 0o077:
        sys.exit(f"{path} lo pueden leer otros usuarios: chmod 600 {path}")
    valores = {}
    with open(path, encoding="utf-8") as f:
        for linea in f:
            linea = linea.rstrip("\n")
            if not linea.strip() or linea.lstrip().startswith("#") or "=" not in linea:
                continue
            clave, valor = linea.split("=", 1)
            valor = valor.strip()
            if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
                valor = valor[1:-1]
            valores[clave.strip()] = valor
    return valores


def imprimible(texto):
    return all(c in string.printable and c not in "\t\n\r\x0b\x0c" for c in texto)


def comprobar(nombre, valor, minimo, maximo, hex64=False):
    """Mismas reglas que el firmware. El mensaje nombra la clave, nunca su valor."""
    largo = len(valor.encode())
    if not imprimible(valor):
        sys.exit(f"{nombre}: tiene caracteres no imprimibles o no ASCII")
    if hex64 and largo == 64 and all(c in string.hexdigits for c in valor):
        return
    if not minimo <= largo <= maximo:
        sys.exit(f"{nombre}: tiene {largo} caracteres; tienen que ser de {minimo} a {maximo}")


def enviar(board, linea, espera, etiqueta):
    """Manda una línea que puede llevar una clave. Solo se muestra la etiqueta."""
    board.ser.reset_input_buffer()
    board.ser.write((linea + "\n").encode())
    limite = time.time() + 3
    while time.time() < limite:
        respuesta = board._readline()
        if respuesta == espera:
            print(f"  {etiqueta}: OK")
            return
        if respuesta.startswith("ERR"):
            # Las respuestas del firmware nunca repiten el texto recibido.
            sys.exit(f"  {etiqueta}: {respuesta}")
    sys.exit(f"  {etiqueta}: la placa no contesta")


def estado(board):
    board.ser.reset_input_buffer()
    board.ser.write(b"WIFI STATUS\n")
    limite = time.time() + 2
    while time.time() < limite:
        respuesta = board._readline()
        if respuesta.startswith("WIFI "):
            campos = {}
            resto = respuesta[len("WIFI "):]
            # SSID va al final y puede llevar espacios.
            antes, _, ssid = resto.partition(" SSID=")
            for campo in antes.split():
                clave, _, valor = campo.partition("=")
                campos[clave] = valor
            campos["SSID"] = ssid
            return respuesta, campos
    sys.exit("La placa no contesta a WIFI STATUS")


def probar_tcp(ip):
    print(f"Prueba por TCP en {ip}:{PORT_TCP}:")
    try:
        with socket.create_connection((ip, PORT_TCP), timeout=5) as s:
            f = s.makefile("rwb", buffering=0)
            for orden, espera in (("PING", "PONG"), ("STATUS", "STATUS "), ("WIFI STATUS", "WIFI ")):
                t0 = time.perf_counter()
                f.write((orden + "\n").encode())
                respuesta = f.readline().decode(errors="replace").strip()
                ms = (time.perf_counter() - t0) * 1000
                ok = respuesta.startswith(espera)
                print(f"  {orden:<12} -> {respuesta}   ({ms:.0f} ms){'' if ok else '   <-- inesperado'}")
                if not ok:
                    return False
        return True
    except OSError as e:
        print(f"  no conecta: {e}")
        return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--puerto", default="/dev/ttyUSB0")
    ap.add_argument("--env", default=ENV_DEFAULT)
    modo = ap.add_mutually_exclusive_group()
    modo.add_argument("--solo-respaldo", action="store_true", help="solo la clave de la red de respaldo")
    modo.add_argument("--solo-ota", action="store_true", help="solo la clave de las actualizaciones por WiFi")
    modo.add_argument("--estado", action="store_true", help="no cambia nada: estado y prueba TCP")
    ap.add_argument("--red-abierta", action="store_true",
                    help="la red del laboratorio no tiene clave (WIFI_PASSWORD vacía a propósito)")
    args = ap.parse_args()

    board = Board(args.puerto)

    if not args.estado:
        env = leer_env(args.env)
        clave_ota = env.get("OTA_PASSWORD", "")
        if clave_ota:
            comprobar("OTA_PASSWORD", clave_ota, 8, 63)
        if args.solo_ota:
            if not clave_ota:
                sys.exit(f"Falta OTA_PASSWORD en {args.env}")
            print("Ajustes a la placa:")
            enviar(board, f"WIFI OTAPASS {clave_ota}", "OK WIFI OTAPASS", "clave de las actualizaciones por WiFi")
            linea, _ = estado(board)
            print(linea)
            return

        clave_ap = env.get("AP_PASSWORD", "")
        if not clave_ap:
            sys.exit(f"Falta AP_PASSWORD en {args.env}")
        comprobar("AP_PASSWORD", clave_ap, 8, 63)

        if not args.solo_respaldo:
            ssid = env.get("WIFI_SSID", "")
            clave = env.get("WIFI_PASSWORD", "")
            if not ssid:
                sys.exit(f"Falta WIFI_SSID en {args.env}")
            comprobar("WIFI_SSID", ssid, 1, 32)
            if not clave and not args.red_abierta:
                sys.exit(f"WIFI_PASSWORD está vacía en {args.env}: rellénala "
                         "(o usa --red-abierta si la red no tiene clave)")
            if clave:
                comprobar("WIFI_PASSWORD", clave, 8, 63, hex64=True)

        print("Ajustes a la placa:")
        enviar(board, f"WIFI APPASS {clave_ap}", "OK WIFI APPASS", "clave de la red de respaldo")
        if clave_ota:
            enviar(board, f"WIFI OTAPASS {clave_ota}", "OK WIFI OTAPASS", "clave de las actualizaciones por WiFi")
        if not args.solo_respaldo:
            enviar(board, f"WIFI SSID {ssid}", "OK WIFI SSID", f"red del laboratorio ({ssid})")
            enviar(board, f"WIFI PASS {clave}", "OK WIFI PASS", "clave de la red del laboratorio")
            enviar(board, "WIFI CONNECT", "OK WIFI CONNECT", "conectar")

    if args.solo_respaldo:
        time.sleep(1)   # la placa espera un momento antes de rehacer la red de respaldo
        linea, _ = estado(board)
        print(linea)
        return

    if not args.estado:
        print(f"Esperando a que entre en la red (hasta {ESPERA_UNION_S} s)...")
        limite = time.time() + ESPERA_UNION_S
        while True:
            time.sleep(1)
            linea, campos = estado(board)
            if campos.get("STA") == "JOINED" or time.time() > limite:
                break
    linea, campos = estado(board)
    print(linea)
    if campos.get("STA") != "JOINED":
        sys.exit("No ha entrado en la red del laboratorio. Mira la clave, y que la red sea de 2,4 GHz.")
    ip = campos.get("IP", "-")
    if ip != IP_ESPERADA:
        print(f"Aviso: tiene la IP {ip}, no la {IP_ESPERADA} reservada (¿la reserva usa otra MAC?)")
    sys.exit(0 if probar_tcp(ip) else 1)


if __name__ == "__main__":
    main()
