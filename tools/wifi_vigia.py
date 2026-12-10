#!/usr/bin/env python3
"""Vigila la WiFi del generador desde el USB, que no depende de la WiFi (tarea #246).

Cada 2 s pide WIFI STATUS por el puerto serie y apunta, con la hora del PC:

- cuando la placa sale de la red del laboratorio y cuando vuelve;
- cuando cambia de punto de acceso (BSSID) o de canal;
- cada desconexión nueva (DROPS) y cada intento fallido (FAILS), con el motivo
  que da el driver del ESP32 y lo que tardó en volver a tener IP.

A la vez hace ping a la placa cada segundo y apunta los ratos sin respuesta.
Así se ve si un corte es una desconexión de verdad o la placa sigue en la red
y no le llega nada. Cada 5 min apunta una línea de estado (punto de acceso,
canal y señal).

No escribe nunca el nombre de la red: corta la respuesta antes de SSID=.
Tampoco reinicia la placa si no contesta, para no borrar sus contadores.

    ~/.local/venvs/platformio/bin/python tools/wifi_vigia.py [--horas 3] [--log fichero]

Lo que apunta va a la pantalla y, con --log, también a un fichero.
"""

import argparse
import subprocess
import sys
import threading
import time

import serial

IP_DEFAULT = "10.50.0.11"
PERIODO_S = 2.0
LATIDO_S = 300
PING_HUECO_S = 3.0   # a partir de cuántos segundos sin respuesta al ping se apunta

# wifi_err_reason_t de ESP-IDF 4.4 (esp_wifi_types.h): los que pueden salir aquí.
MOTIVOS = {
    1: "UNSPECIFIED", 2: "AUTH_EXPIRE", 3: "AUTH_LEAVE", 4: "ASSOC_EXPIRE (inactividad)",
    5: "ASSOC_TOOMANY (el AP está lleno)", 6: "NOT_AUTHED", 7: "NOT_ASSOCED", 8: "ASSOC_LEAVE (la placa se fue)",
    9: "ASSOC_NOT_AUTHED", 12: "BSS_TRANSITION_DISASSOC (el AP la manda a otro)", 14: "MIC_FAILURE",
    15: "4WAY_HANDSHAKE_TIMEOUT", 16: "GROUP_KEY_UPDATE_TIMEOUT (cambio de clave de grupo)",
    23: "802_1X_AUTH_FAILED", 34: "MISSING_ACKS", 39: "TIMEOUT", 46: "PEER_INITIATED", 47: "AP_INITIATED",
    200: "BEACON_TIMEOUT (dejó de oír al AP)", 201: "NO_AP_FOUND", 202: "AUTH_FAIL", 203: "ASSOC_FAIL",
    204: "HANDSHAKE_TIMEOUT", 205: "CONNECTION_FAIL", 206: "AP_TSF_RESET", 207: "ROAMING",
    208: "ASSOC_COMEBACK_TIME_TOO_LONG", 209: "SA_QUERY_TIMEOUT",
}


def motivo(codigo):
    if codigo in ("-", None):
        return "-"
    try:
        n = int(codigo)
    except ValueError:
        return codigo
    return f"{n} {MOTIVOS.get(n, '')}".strip()


class Registro:
    def __init__(self, fichero):
        self.f = open(fichero, "a", buffering=1) if fichero else None
        self.lock = threading.Lock()

    def __call__(self, texto):
        linea = f"{time.strftime('%H:%M:%S')}  {texto}"
        with self.lock:
            print(linea, flush=True)
            if self.f:
                self.f.write(linea + "\n")


def campos(respuesta):
    """Los campos CLAVE=valor de WIFI STATUS, sin el SSID (que va el último)."""
    antes, _, _ssid = respuesta.partition(" SSID=")
    return dict(c.partition("=")[::2] for c in antes.split()[1:] if "=" in c)


def vigilar_ping(ip, apunta, parar):
    sin_respuesta_desde = None
    while not parar.is_set():
        inicio = time.time()
        ok = subprocess.run(["ping", "-c", "1", "-W", "1", ip], stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL).returncode == 0
        ahora = time.time()
        if not ok and sin_respuesta_desde is None:
            sin_respuesta_desde = inicio
        elif ok and sin_respuesta_desde is not None:
            hueco = ahora - sin_respuesta_desde
            if hueco >= PING_HUECO_S:
                desde = time.strftime("%H:%M:%S", time.localtime(sin_respuesta_desde))
                apunta(f"PING  sin respuesta {hueco:.0f} s (desde las {desde})")
            sin_respuesta_desde = None
        parar.wait(max(0.0, 1.0 - (time.time() - inicio)))


def pedir_estado(ser):
    ser.reset_input_buffer()
    ser.write(b"WIFI STATUS\n")
    fin = time.time() + 1.5
    while time.time() < fin:
        linea = ser.readline().decode(errors="replace").strip()
        if linea.startswith("WIFI "):
            return linea
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--puerto", default="/dev/ttyUSB0")
    ap.add_argument("--ip", default=IP_DEFAULT)
    ap.add_argument("--horas", type=float, default=3.0, help="cuánto tiempo vigilar (por defecto, 3 h)")
    ap.add_argument("--log", help="fichero donde apuntar también")
    args = ap.parse_args()

    apunta = Registro(args.log)
    ser = serial.Serial(args.puerto, 115200, timeout=0.5)   # DTR y RTS en alto: no reinicia la placa
    parar = threading.Event()
    threading.Thread(target=vigilar_ping, args=(args.ip, apunta, parar), daemon=True).start()

    antes = None
    mudo_desde = None
    fallos_seguidos = 0
    ultimo_latido = 0.0
    fin = time.time() + args.horas * 3600
    apunta(f"Vigilando {args.puerto} y el ping a {args.ip} durante {args.horas:g} h")
    try:
        while time.time() < fin:
            inicio = time.time()
            linea = pedir_estado(ser)
            if linea is None:
                fallos_seguidos += 1
                if mudo_desde is None:
                    mudo_desde = inicio
                if fallos_seguidos == 2:   # una sola respuesta perdida no es nada
                    apunta("USB   la placa no contesta (¿una actualización en curso?)")
            else:
                if fallos_seguidos >= 2:
                    apunta(f"USB   vuelve a contestar tras {inicio - mudo_desde:.0f} s")
                fallos_seguidos = 0
                mudo_desde = None
                c = campos(linea)
                if antes is None:
                    apunta(f"Estado: STA={c.get('STA')} BSSID={c.get('BSSID')} CH={c.get('CH')} "
                           f"RSSI={c.get('RSSI')} DROPS={c.get('DROPS')} FAILS={c.get('FAILS')}")
                else:
                    informar(antes, c, apunta)
                if time.time() - ultimo_latido >= LATIDO_S:
                    ultimo_latido = time.time()
                    if antes is not None:
                        apunta(f"...   STA={c.get('STA')} BSSID={c.get('BSSID')} CH={c.get('CH')} "
                               f"RSSI={c.get('RSSI')} DROPS={c.get('DROPS')} FAILS={c.get('FAILS')}")
                antes = c
            time.sleep(max(0.0, PERIODO_S - (time.time() - inicio)))
    except KeyboardInterrupt:
        pass
    finally:
        parar.set()
        apunta("Fin de la vigilancia")


def informar(antes, c, apunta):
    if c.get("STA") != antes.get("STA"):
        if c.get("STA") == "JOINED":
            apunta(f"RED   vuelve: BSSID={c.get('BSSID')} CH={c.get('CH')} RSSI={c.get('RSSI')}")
        else:
            apunta(f"RED   fuera de la red ({c.get('STA')}); estaba en BSSID={antes.get('BSSID')} "
                   f"CH={antes.get('CH')} RSSI={antes.get('RSSI')}")
    elif c.get("STA") == "JOINED" and (c.get("BSSID"), c.get("CH")) != (antes.get("BSSID"), antes.get("CH")):
        apunta(f"AP    cambia de {antes.get('BSSID')} (canal {antes.get('CH')}) "
               f"a {c.get('BSSID')} (canal {c.get('CH')}), RSSI={c.get('RSSI')}")
    if c.get("DROPS") != antes.get("DROPS"):
        texto = f"CORTE n.º {c.get('DROPS')}: motivo {motivo(c.get('DROPREASON'))}, hace {c.get('DROPAGO')} s"
        if c.get("STA") == "JOINED" and c.get("DOWNTIME") != antes.get("DOWNTIME"):
            texto += f"; ya ha vuelto, tras {c.get('DOWNTIME')} ms sin red"
        apunta(texto)
    elif c.get("DOWNTIME") != antes.get("DOWNTIME"):
        apunta(f"VUELTA tras el corte n.º {c.get('DROPS')}: {c.get('DOWNTIME')} ms sin red")
    if c.get("FAILS") != antes.get("FAILS"):
        apunta(f"FALLO al entrar (n.º {c.get('FAILS')}): motivo {motivo(c.get('FAILREASON'))}")
    if c.get("AP") != antes.get("AP"):
        apunta(f"RESPALDO red propia: {c.get('AP')}")


if __name__ == "__main__":
    sys.exit(main())
