import os

import pytest

from ibgenp import ota
from ibgenp.ota import Image, OtaError, Plan, Reporter, UploadCut
from ibgenp.protocol import FirmwareVersion

from fake_esp import FakeEsp
from fakes import FakeTcpGenerator, GeneratorModel

KEY = "clave-de-prueba"
NEW = FirmwareVersion("b7d8af0", "2026-12-10T11:50:35", "-", "-")


def image(size=5000):
    return Image(path=None, data=os.urandom(size), version=NEW)


def send(esp, img):
    """Sends `img` to the fake board with short waits; returns the progress seen."""
    sent = []
    ota.send_image("127.0.0.1", KEY, img, progress=lambda s, t: sent.append((s, t)),
                   board_port=esp.port, pc_port=0, invitation_tries=2, invitation_wait=0.3,
                   accept_wait=1.0, chunk_wait=1.0, result_wait=1.0)
    return sent


@pytest.fixture
def esp_factory():
    made = []

    def make(**kw):
        e = FakeEsp(KEY, **kw)
        made.append(e)
        return e
    yield make
    for e in made:
        e.close()


def test_the_whole_image_arrives(esp_factory):
    esp = esp_factory()
    img = image(5000)
    progress = send(esp, img)
    assert esp.received == img.data and esp.md5_ok
    assert progress[0] == (0, 5000) and progress[-1] == (5000, 5000)
    assert [s for s, _ in progress] == sorted(s for s, _ in progress)


def test_the_key_never_travels(esp_factory, monkeypatch):
    sent = []
    real = ota.socket.socket.sendto

    def spy(self, data, address):
        sent.append(data)
        return real(self, data, address)
    monkeypatch.setattr(ota.socket.socket, "sendto", spy)
    esp = esp_factory()
    send(esp, image(100))
    assert sent and all(KEY.encode() not in d for d in sent)


def test_a_wrong_key_is_explained(esp_factory):
    esp = esp_factory()
    with pytest.raises(OtaError, match="La clave no vale"):
        ota.send_image("127.0.0.1", "otra-clave-mala", image(100), board_port=esp.port, pc_port=0,
                       invitation_tries=2, invitation_wait=0.3)
    assert esp.received == b""


def test_a_board_that_does_not_answer(esp_factory):
    esp = esp_factory(answer_invitation=False)
    with pytest.raises(OtaError, match="no contesta a la invitación") as e:
        send(esp, image(100))
    assert not isinstance(e.value, UploadCut)
    assert esp.invitations == 2


def test_a_board_that_does_not_come_for_the_image(esp_factory):
    esp = esp_factory(come_for_image=False)
    with pytest.raises(UploadCut, match="no vino a por la imagen"):
        send(esp, image(100))


def test_an_upload_cut_halfway_is_worth_another_try(esp_factory):
    esp = esp_factory(cut_after=3000)
    with pytest.raises(UploadCut):
        send(esp, image(8000))


def test_an_image_the_board_refuses(esp_factory):
    esp = esp_factory(say_ok=False)
    with pytest.raises(OtaError, match="no aceptó la imagen: Update Error: MD5 Check Failed"):
        send(esp, image(2000))


def test_cancelling_stops_the_upload(esp_factory):
    esp = esp_factory()
    calls = []

    def cancelled():
        calls.append(1)
        return len(calls) > 3
    with pytest.raises(ota.Cancelled):
        ota.send_image("127.0.0.1", KEY, image(20000), board_port=esp.port, pc_port=0,
                       invitation_wait=0.3, accept_wait=1, chunk_wait=1, cancelled=cancelled)
    assert 0 < len(esp.received) < 20000


# --- the key file ---

def test_the_key_file(tmp_path):
    env = tmp_path / "wifi.env"
    env.write_text('WIFI_SSID="red"\nOTA_PASSWORD="una clave larga"\n# comentario\n')
    env.chmod(0o600)
    assert ota.read_key(env) == "una clave larga"
    env.chmod(0o644)
    with pytest.raises(OtaError, match="chmod 600"):
        ota.read_key(env)
    env.chmod(0o600)
    env.write_text("OTA_PASSWORD=corta\n")
    with pytest.raises(OtaError) as e:
        ota.read_key(env)
    assert "corta" not in str(e.value)        # the message never carries the key
    with pytest.raises(OtaError, match="No existe"):
        ota.read_key(tmp_path / "no.env")


def test_the_built_image(tmp_path):
    folder = ota.build_dir(tmp_path)
    with pytest.raises(OtaError, match="No hay firmware compilado"):
        ota.load_image(tmp_path)
    folder.mkdir(parents=True)
    (folder / "firmware.bin").write_bytes(b"\xe9" + bytes(99))
    (folder / "firmware_version.txt").write_text("FW=b7d8af0 BUILT=2026-12-10T11:50:35\n")
    img = ota.load_image(tmp_path)
    assert img.version.same_build(NEW) and len(img.data) == 100


# --- after sending: the board comes back and accepts the image ---

class Versions:
    """A generator whose VERSION goes through a list (the last one stays)."""

    def __init__(self, *lines):
        self.lines = list(lines)
        self.model = GeneratorModel()

    def __call__(self, line):
        if line == "VERSION":
            return self.lines.pop(0) if len(self.lines) > 1 else self.lines[0]
        return self.model(line)


def board(*lines, clients=20):
    return FakeTcpGenerator(Versions(*lines), clients=clients)


def test_waiting_for_the_board_to_accept_the_image():
    g = board("VERSION FW=b7d8af0 BUILT=2026-12-10T11:50:35 SLOT=app1 CHECK=PENDING",
              "VERSION FW=b7d8af0 BUILT=2026-12-10T11:50:35 SLOT=app1 CHECK=PENDING",
              "VERSION FW=b7d8af0 BUILT=2026-12-10T11:50:35 SLOT=app1 CHECK=OK")
    try:
        back = ota.wait_return("127.0.0.1", NEW, g.port, timeout=2, first_wait=0)
        assert back.check == "PENDING"
        done = ota.wait_confirmation("127.0.0.1", NEW, g.port, timeout=3, every=0.05)
        assert (done.slot, done.check) == ("app1", "OK")
    finally:
        g.close()


def test_a_board_that_went_back_to_the_old_image():
    g = board("VERSION FW=b7d8af0 BUILT=2026-12-10T11:50:35 SLOT=app1 CHECK=PENDING",
              "VERSION FW=3670e1d BUILT=2026-12-09T10:00:00 SLOT=app0 CHECK=OK")
    try:
        with pytest.raises(OtaError, match="ha vuelto a la imagen anterior"):
            ota.wait_confirmation("127.0.0.1", NEW, g.port, timeout=3, every=0.05)
    finally:
        g.close()


def test_a_board_that_runs_another_image():
    g = board("VERSION FW=3670e1d BUILT=2026-12-09T10:00:00 SLOT=app0 CHECK=OK")
    try:
        with pytest.raises(OtaError, match="No corre la imagen que se mandó"):
            ota.wait_return("127.0.0.1", NEW, g.port, timeout=2, first_wait=0)
    finally:
        g.close()


def test_looking_at_the_board_before_sending():
    def wifi(ota_state, mode="STOPPED"):
        def reply(line):
            if line == "WIFI STATUS":
                return f"WIFI STA=JOINED IP=127.0.0.1 AP=OFF OTA={ota_state} SSID=x"
            if line == "VERSION":
                return "VERSION FW=a BUILT=b SLOT=app0 CHECK=OK"
            m = GeneratorModel()
            m.mode = mode
            return m(line)
        return reply
    for reply, problem in ((wifi("NOKEY"), "no tiene clave"), (wifi("ON", "BURST"), "ráfaga"),
                           (wifi("OFF"), "no escucha"), (lambda l: "PONG" if l == "PING" else "ERR UNKNOWN VERSION",
                                                         "anterior")):
        g = FakeTcpGenerator(reply)
        try:
            with pytest.raises(OtaError, match=problem):
                ota.look_at_board("127.0.0.1", g.port)
        finally:
            g.close()
    g = FakeTcpGenerator(wifi("ON", "CONTINUOUS"))
    try:
        state = ota.look_at_board("127.0.0.1", g.port)
        assert state.version.firmware == "a"
    finally:
        g.close()


# --- the whole job ---

class Notes(Reporter):
    def __init__(self):
        self.steps, self.lines, self.progresses = [], [], []

    def step(self, index, state, text=""):
        self.steps.append((index, state))

    def progress(self, done):
        self.progresses.append(done)

    def log(self, line):
        self.lines.append(line)


def test_the_whole_job_with_retries(tmp_path, monkeypatch):
    folder = ota.build_dir(tmp_path)
    folder.mkdir(parents=True)
    (folder / "firmware.bin").write_bytes(bytes(3000))
    (folder / "firmware_version.txt").write_text("FW=b7d8af0 BUILT=2026-12-10T11:50:35")
    env = tmp_path / "wifi.env"
    env.write_text(f"OTA_PASSWORD={KEY}\n")
    env.chmod(0o600)
    g = board("VERSION FW=old BUILT=2026-12-01T00:00:00 SLOT=app0 CHECK=OK",
              "VERSION FW=old BUILT=2026-12-01T00:00:00 SLOT=app0 CHECK=OK",
              "VERSION FW=b7d8af0 BUILT=2026-12-10T11:50:35 SLOT=app1 CHECK=PENDING",
              "VERSION FW=b7d8af0 BUILT=2026-12-10T11:50:35 SLOT=app1 CHECK=OK")
    tries = []

    def flaky_send(host, key, image, progress, cancelled):
        tries.append(key == KEY)
        if len(tries) == 1:
            raise UploadCut("cortada")
        progress(len(image.data), len(image.data))
    monkeypatch.setattr(ota, "RETURN_S", 3)
    real_wait_return, real_confirm = ota.wait_return, ota.wait_confirmation
    monkeypatch.setattr(ota, "wait_return", lambda *a, **k: real_wait_return(*a, first_wait=0, **k))
    monkeypatch.setattr(ota, "wait_confirmation", lambda *a, **k: real_confirm(*a, every=0.05, **k))
    notes = Notes()
    try:
        version = ota.run(Plan("127.0.0.1", tmp_path, compile_first=False, env_file=env, port=g.port),
                          notes, send=flaky_send)
    finally:
        g.close()
    assert version.check == "OK"
    assert tries == [True, True]
    assert (0, "skipped") in notes.steps and (4, "done") in notes.steps
    assert not any(state == "failed" for _, state in notes.steps)
    assert any("cortada" in line for line in notes.lines)
    assert all(KEY not in line for line in notes.lines)
