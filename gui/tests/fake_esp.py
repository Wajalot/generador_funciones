"""A fake board for the updates over WiFi: ArduinoOTA's side of the protocol,
on the PC's loopback."""

from __future__ import annotations

import hashlib
import socket
import threading


class FakeEsp:
    def __init__(self, key: str = "clave-de-prueba", *, answer_invitation: bool = True,
                 come_for_image: bool = True, cut_after: int | None = None, say_ok: bool = True):
        self.key = key
        self.answer_invitation = answer_invitation
        self.come_for_image = come_for_image
        self.cut_after = cut_after
        self.say_ok = say_ok
        self.received = b""
        self.md5_ok = None
        self.invitations = 0
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp.bind(("127.0.0.1", 0))
        self.port = self.udp.getsockname()[1]
        self.udp.settimeout(5)
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self) -> None:
        try:
            while True:
                data, pc = self.udp.recvfrom(128)
                self.invitations += 1
                if not self.answer_invitation:
                    continue
                command, pc_port, size, md5 = data.decode().split()
                nonce = hashlib.md5(b"nonce").hexdigest()
                self.udp.sendto(f"AUTH {nonce}".encode(), pc)
                data, pc = self.udp.recvfrom(128)
                code, cnonce, result = data.decode().split()
                key_md5 = hashlib.md5(self.key.encode()).hexdigest()
                expected = hashlib.md5(f"{key_md5}:{nonce}:{cnonce}".encode()).hexdigest()
                if code != "200" or result != expected:
                    self.udp.sendto(b"Authentication Failed", pc)
                    continue
                self.udp.sendto(b"OK", pc)
                if self.come_for_image:
                    self._receive(int(pc_port), int(size), md5)
                return
        except OSError:
            return

    def _receive(self, pc_port: int, size: int, md5: str) -> None:
        with socket.create_connection(("127.0.0.1", pc_port), timeout=5) as c:
            while len(self.received) < size:
                data = c.recv(1460)
                if not data:
                    return
                self.received += data
                if self.cut_after is not None and len(self.received) >= self.cut_after:
                    return
                c.sendall(str(len(data)).encode())
            self.md5_ok = hashlib.md5(self.received).hexdigest() == md5
            if self.say_ok and self.md5_ok:
                c.sendall(b"OK")
            else:
                c.sendall(b"Update Error: MD5 Check Failed")

    def close(self) -> None:
        self.udp.close()
        self._thread.join(1)
