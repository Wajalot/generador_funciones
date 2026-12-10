#!/usr/bin/env python3
"""Actualiza el firmware de la placa por WiFi (OTA), sin cable.

Compila el firmware (pio run -e ideaspark), mira la placa por TCP (puerto
5025) y le manda la imagen con el protocolo espota de ArduinoOTA: la
invitación va por UDP al puerto 3232 de la placa, y la placa recoge la imagen
del PC por TCP en el puerto 3233. El cortafuegos del laboratorio tiene que
dejar pasar las dos cosas.

La clave es OTA_PASSWORD de ~/.config/generador-funciones/wifi.env (la carga
en la placa tools/wifi_alta.py --solo-ota) y nunca se escribe ni viaja: la
placa manda un reto y espota contesta con un MD5.

Después espera a que la placa vuelva, comprueba con VERSION que corre la
imagen nueva y espera a que la dé por buena (CHECK=OK). Si la imagen nueva no
consigue red en 2 minutos, la placa vuelve sola a la anterior.

    tools/ota.py                   compila y actualiza la 10.50.0.11
    tools/ota.py --sin-compilar    manda lo último compilado
    tools/ota.py --ip 192.168.4.1  otra dirección (la red propia, por ejemplo)
"""

import argparse
import logging
import os
import shutil
import socket
import subprocess
import sys
import time

from wifi_alta import ENV_DEFAULT, comprobar, leer_env

FIRMWARE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "firmware")
BUILD_DIR = os.path.join(FIRMWARE_DIR, ".pio", "build", "ideaspark")
ESPOTA = os.path.expanduser("~/.platformio/packages/framework-arduinoespressif32/tools")
IP_DEFAULT = "10.50.0.11"
PORT_TCP = 5025
PORT_OTA = 3232       # UDP, en la placa
PORT_PC = 3233        # TCP, en el PC: la placa viene a por la imagen
VUELTA_S = 60         # lo que puede tardar en volver a contestar tras reiniciarse
CONFIRMACION_S = 150  # la acepta a los 30 s con red; si no, a los 120 s vuelve a la anterior
INTENTOS = 3          # la WiFi hasta la placa pierde paquetes a ratos: una subida se puede cortar


class Placa:
    """Una conexión TCP con el protocolo de texto (una orden, una respuesta)."""

    def __init__(self, ip, timeout=10):
        self.sock = socket.create_connection((ip, PORT_TCP), timeout=timeout)
        self.f = self.sock.makefile("rwb", buffering=0)

    def orden(self, linea):
        self.f.write((linea + "\n").encode())
        return self.f.readline().decode(errors="replace").strip()

    def cerrar(self):
        self.sock.close()


def campos(respuesta):
    """KEY=valor de una respuesta, por nombre (SSID, si está, va al final y puede llevar espacios)."""
    antes, _, ssid = respuesta.partition(" SSID=")
    out = dict(c.partition("=")[::2] for c in antes.split()[1:] if "=" in c)
    if ssid:
        out["SSID"] = ssid
    return out


def compilar():
    pio = os.path.join(os.path.dirname(sys.executable), "pio")
    if not os.path.exists(pio):
        pio = shutil.which("pio") or sys.exit("No encuentro pio (el de ~/.local/venvs/platformio)")
    print("Compilando...")
    r = subprocess.run([pio, "run", "-e", "ideaspark"], cwd=FIRMWARE_DIR, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-3000:], r.stderr[-2000:], sep="\n")
        sys.exit("No compila: no se manda nada")
    for linea in r.stdout.splitlines():
        if linea.startswith(("RAM:", "Flash:")):
            print(" ", linea)


def mirar_placa(ip):
    """Lo que hay que saber antes de mandar nada. Devuelve el VERSION de ahora."""
    try:
        placa = Placa(ip)
    except OSError as e:
        sys.exit(f"No conecta con {ip}:{PORT_TCP}: {e}")
    try:
        if placa.orden("PING") != "PONG":
            sys.exit("La placa no contesta PONG a PING")
        version = placa.orden("VERSION")
        if not version.startswith("VERSION "):
            sys.exit("La placa no conoce VERSION: su firmware es anterior a la OTA. Grábalo por USB una vez.")
        estado = campos(placa.orden("STATUS"))
        wifi = campos(placa.orden("WIFI STATUS"))
    finally:
        placa.cerrar()
    ota = wifi.get("OTA", "")
    if ota == "NOKEY":
        sys.exit("La placa no tiene clave de OTA: cárgala por USB con tools/wifi_alta.py --solo-ota")
    if estado.get("MODE") == "BURST" or ota == "BUSY":
        sys.exit("Hay una ráfaga en marcha y la placa no acepta actualizaciones durante una: "
                 "espera a que acabe o párala (STOP)")
    if ota != "ON":
        sys.exit(f"La placa no escucha actualizaciones (OTA={ota or '?'})")
    if estado.get("MODE") == "CONTINUOUS":
        print("Aviso: la salida está en marcha; la actualización la para.")
    return version


ESPERA_TROZO_S = 30   # lo que espota espera la respuesta a cada trozo (él pone 10)


class ConexionPaciente:
    """La conexión por la que va la imagen, con más paciencia que la de espota.

    espota espera 10 s la respuesta a cada trozo de 1 KB. La WiFi hasta la placa
    pierde paquetes a rachas, y TCP reintenta doblando la espera cada vez
    (0,6 s, 1,1 s, 2,3 s... visto con tcpdump el 10/12/2026): con cuatro o
    cinco pérdidas seguidas, pasa de 10 s y la subida se cortaba."""

    def __init__(self, conexion):
        self._c = conexion

    def settimeout(self, segundos):
        self._c.settimeout(None if segundos is None else max(segundos, ESPERA_TROZO_S))

    # espota se traga los errores («Error Uploading»): aquí se apunta cuál fue.
    def sendall(self, datos):
        try:
            return self._c.sendall(datos)
        except OSError as e:
            logging.error("al mandar: %s", e or type(e).__name__)
            raise

    def recv(self, n):
        try:
            return self._c.recv(n)
        except OSError as e:
            logging.error("esperando a la placa: %s", e or type(e).__name__)
            raise

    def __getattr__(self, nombre):
        return getattr(self._c, nombre)


class Escucha(socket.socket):
    """El puerto 3233: con SO_REUSEADDR, y sus conexiones, pacientes."""

    def accept(self):
        conexion, direccion = super().accept()
        return ConexionPaciente(conexion), direccion


class SocketsParaEspota:
    """El módulo socket que ve espota. Dos arreglos:
    - abre el TCP 3233 sin SO_REUSEADDR: justo después de otra actualización
      el puerto sigue en TIME_WAIT (un minuto) y la siguiente fallaba con
      «Listen Failed» (visto el 10/12/2026);
    - la espera de cada trozo (ConexionPaciente)."""

    def __getattr__(self, nombre):
        return getattr(socket, nombre)

    @staticmethod
    def socket(family=socket.AF_INET, type=socket.SOCK_STREAM, *resto):
        if type != socket.SOCK_STREAM:
            return socket.socket(family, type, *resto)
        s = Escucha(family, type, *resto)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        return s


class Recuerdo(logging.Handler):
    """Guarda los mensajes de espota para explicar un fallo."""

    def __init__(self):
        super().__init__()
        self.mensajes = []

    def emit(self, record):
        self.mensajes.append(record.getMessage())


def preparar_espota():
    sys.path.insert(0, ESPOTA)
    try:
        import espota
    except ImportError:
        sys.exit(f"No encuentro espota.py en {ESPOTA}")
    espota.TIMEOUT = 3     # por invitación; espota lo intenta 10 veces
    espota.socket = SocketsParaEspota()
    espota.PROGRESS = True
    recuerdo = Recuerdo()
    logging.basicConfig(level=logging.INFO, format="  %(message)s")
    logging.getLogger().addHandler(recuerdo)
    return espota, recuerdo


def mandar(espota, recuerdo, ip, clave, imagen):
    """True si la imagen llegó entera. False si la subida se cortó y vale la
    pena reintentar; los demás fallos acaban aquí, explicados."""
    recuerdo.mensajes.clear()
    print(f"Mandando {os.path.getsize(imagen)} bytes a {ip}:")
    try:
        rc = espota.serve(ip, "0.0.0.0", PORT_OTA, PORT_PC, clave, imagen, espota.FLASH)
    except SystemExit:  # espota sale así si la clave no vale
        rc = 1
    print()
    if rc == 0:
        return True
    texto = " ".join(recuerdo.mensajes)
    if "Listen Failed" in texto:
        sys.exit(f"El PC no puede abrir su puerto TCP {PORT_PC}: ¿lo usa otro programa?")
    if "No response from the ESP" in texto:
        sys.exit(f"La placa no contesta a la invitación (UDP {PORT_OTA}): ¿deja pasar el cortafuegos "
                 f"el UDP {PORT_OTA} del PC a {ip}?")
    if "Authentication Failed" in texto:
        sys.exit("La clave no vale: la de la placa no es OTA_PASSWORD (cárgala con tools/wifi_alta.py --solo-ota)")
    if "No response from device" in texto:
        print(f"  La placa aceptó, pero no vino a por la imagen (TCP {PORT_PC} del PC). Si se repite, mira "
              f"que el cortafuegos deje pasar las conexiones de {ip} al PC, puerto {PORT_PC}.")
    else:
        print("  La subida se ha cortado.")
    return False


def esperar_que_conteste(ip):
    """Tras una subida cortada, la placa puede seguir un rato esperando el resto."""
    limite = time.time() + VUELTA_S
    while time.time() < limite:
        try:
            placa = Placa(ip, timeout=5)
            try:
                if placa.orden("PING") == "PONG":
                    return
            finally:
                placa.cerrar()
        except OSError:
            pass
        time.sleep(2)
    sys.exit(f"La placa no contesta desde hace {VUELTA_S} s: mírala por USB")


def esperar_vuelta(ip, esperado):
    """Espera a que la placa conteste otra vez y comprueba la versión. Devuelve el VERSION."""
    print("Esperando a que la placa se reinicie y vuelva...")
    time.sleep(3)
    limite = time.time() + VUELTA_S
    while True:
        try:
            placa = Placa(ip, timeout=3)
            try:
                version = placa.orden("VERSION")
            finally:
                placa.cerrar()
            break
        except OSError:
            if time.time() > limite:
                sys.exit(f"La placa no ha vuelto en {VUELTA_S} s: mírala por USB")
            time.sleep(2)
    print(f"  ahora: {version}")
    if not es_la_mandada(version, esperado):
        sys.exit("No corre la imagen que se mandó (la placa sigue con otra): mírala por USB")
    return version


def es_la_mandada(version, esperado):
    v = campos(version)
    return (v.get("FW"), v.get("BUILT")) == (esperado.get("FW"), esperado.get("BUILT"))


def esperar_confirmacion(ip, esperado):
    """True si la placa acepta la imagen mandada. Ojo: si vuelve atrás, la
    anterior también dice CHECK=OK; por eso se compara FW y BUILT."""
    print("Esperando a que la placa dé por buena la imagen nueva (CHECK=OK; unos 30 s con red)...")
    limite = time.time() + CONFIRMACION_S
    ultimo = ""
    while time.time() < limite:
        time.sleep(5)
        try:
            placa = Placa(ip, timeout=3)
            try:
                version = placa.orden("VERSION")
            finally:
                placa.cerrar()
        except OSError:
            continue  # quizá se está reiniciando
        if version != ultimo:
            print(f"  {version}")
        ultimo = version
        if not es_la_mandada(ultimo, esperado):
            sys.exit("La placa ha vuelto a la imagen anterior: la nueva no consiguió red a tiempo, "
                     "o se reinició antes de aceptarla.")
        check = campos(ultimo).get("CHECK")
        if check == "OK":
            return True
        if check != "PENDING":
            break
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ip", default=IP_DEFAULT)
    ap.add_argument("--env", default=ENV_DEFAULT)
    ap.add_argument("--sin-compilar", action="store_true", help="manda lo último compilado")
    args = ap.parse_args()
    # espota writes to stderr: line by line, so both come out in order
    sys.stdout.reconfigure(line_buffering=True)

    clave = leer_env(args.env).get("OTA_PASSWORD", "")
    if not clave:
        sys.exit(f"Falta OTA_PASSWORD en {args.env}")
    comprobar("OTA_PASSWORD", clave, 8, 63)

    if not args.sin_compilar:
        compilar()
    imagen = os.path.join(BUILD_DIR, "firmware.bin")
    fichero_version = os.path.join(BUILD_DIR, "firmware_version.txt")
    if not (os.path.exists(imagen) and os.path.exists(fichero_version)):
        sys.exit("No hay firmware compilado: quita --sin-compilar")
    with open(fichero_version, encoding="utf-8") as f:
        linea = f.read().strip()
    esperado = campos("X " + linea)
    print(f"Imagen: {linea}")

    print(f"Antes:  {mirar_placa(args.ip)}")
    espota, recuerdo = preparar_espota()
    for intento in range(1, INTENTOS + 1):
        if intento > 1:
            print(f"Intento {intento} de {INTENTOS}, cuando la placa vuelva a contestar...")
            esperar_que_conteste(args.ip)
        if mandar(espota, recuerdo, args.ip, clave, imagen):
            break
    else:
        sys.exit(f"La subida se ha cortado {INTENTOS} veces: la WiFi hasta la placa pierde demasiados paquetes "
                 "ahora mismo. La placa sigue con el firmware de antes.")
    esperar_vuelta(args.ip, esperado)
    if esperar_confirmacion(args.ip, esperado):
        print("Actualizada y confirmada.")
        return
    sys.exit(f"La placa no ha confirmado la imagen nueva en {CONFIRMACION_S} s: mira VERSION.")


if __name__ == "__main__":
    main()
