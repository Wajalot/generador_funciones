"""The whole window against a fake generator, drawn off screen."""

import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from ibgenp import style as st  # noqa: E402
from ibgenp.app import MainWindow  # noqa: E402
from ibgenp.link import TcpLink  # noqa: E402
from ibgenp.profiles import BUILT_IN_PROFILES, Profile, ProfileBook, ProfileStore  # noqa: E402

from fakes import FakeTcpGenerator, GeneratorModel  # noqa: E402


@pytest.fixture(scope="module")
def app():
    a = QApplication.instance() or QApplication([])
    st.load_fonts()
    a.setStyleSheet(st.SHEET)
    return a


def settle(app, condition, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        app.processEvents()
        if condition():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture
def window(app, tmp_path):
    model = GeneratorModel()
    fake = FakeTcpGenerator(model, clients=10)   # one after another: the window may reconnect
    settings = QSettings(str(tmp_path / "ibgenp.conf"), QSettings.IniFormat)
    settings.setValue("target", "OTHER")
    settings.setValue("other_host", "127.0.0.1")
    w = MainWindow(settings, ProfileBook(ProfileStore(tmp_path / "perfiles.json")),
                   link_factory=lambda place: TcpLink(place.where, fake.port, reply_timeout=0.5))
    w.show()
    # The window, not just the worker: its signals reach the window a moment later.
    assert settle(app, lambda: w.state_pill.text() == "Conectado" and w.start.isEnabled()
                  and w.output_block.frequency.text() != "Sin datos")
    yield app, w, model
    w.close()
    fake.close()


def test_it_shows_the_generator(window):
    app, w, _ = window
    assert settle(app, lambda: w.output_block.frequency.text() == "1,00000 kHz")
    assert "PARADA" in w.output_block.label.text()
    assert w.state_pill.text() == "Conectado"
    assert w.input_card.frequency.text() == "Entrada: sin señal"
    assert "firmware test" in w.footer.text()
    assert "secreta" not in w.footer.text()      # the network's name never shows


def test_typing_a_frequency_and_starting(window):
    app, w, model = window
    w.frequency.edit.setText("7,5")
    w.frequency.button.click()
    assert settle(app, lambda: w.output_block.frequency.text() == "7,50000 Hz")
    w.start.click()
    assert settle(app, lambda: "EN MARCHA" in w.output_block.label.text())
    assert model.log == ["FREQ 7.5000", "START"]


def test_a_burst_and_its_duration(window):
    app, w, model = window
    w.pulses.edit.setText("1.000")
    assert w.burst_hint.text() == "A 1,00000 kHz, durará 1 s."
    w.pulses.button.click()
    assert settle(app, lambda: "Ráfaga 0 de 1.000" in w.output_block.detail.text())
    assert model.log == ["BURST 1000"]


def test_wrong_values_are_explained_and_not_sent(window):
    app, w, model = window
    w.frequency.edit.setText("abc")
    w.frequency.button.click()
    assert w.messages.isVisibleTo(w) and "Escribe la frecuencia" in w.messages.text()
    w.duty.edit.setText("120")
    w.duty.button.click()
    assert "de 0 a 100" in w.messages.text()
    time.sleep(0.2)
    assert model.log == []


def test_a_profile_from_the_panel(window):
    app, w, model = window
    w._show_profiles(True)
    [litre] = [p for p in BUILT_IN_PROFILES if p.pulses]
    row = next(r for r in w.profiles._row_widgets() if r.findChild(QLabel, None) and litre.name in
               [label.text() for label in r.findChildren(QLabel)])
    assert row.start.isEnabled()
    row.start.click()
    assert settle(app, lambda: model.log == ["STOP", "FREQ 75.0000", "DUTY 50.0000", "BURST 450"])


def test_a_new_profile_is_saved(window):
    app, w, _ = window
    w._show_profiles(True)
    w.profiles._open_editor()
    e = w.profiles.editor
    e.name.setText("Medio litro")
    e.flow.setText("5")
    e._use_flow()
    e.litres.setText("0,5")
    e._use_litres()
    e._save()
    assert [p.name for p in w.book.user] == ["Medio litro"]
    saved = w.book.user[0]
    assert (saved.frequency_hz, saved.pulses) == (37.5, 225)
    assert "guardado" in w.messages.text()


def test_the_update_dialog_holds_the_generator_and_explains_failures(window, tmp_path, monkeypatch):
    from ibgenp import ota
    from ibgenp.ota_dialog import OtaDialog
    app, w, _ = window
    monkeypatch.setattr(ota, "ENV_FILE", tmp_path / "no.env")     # no key: the job fails at once
    dialog = OtaDialog(w, w.controller, w.settings)
    assert dialog.host.text() == "127.0.0.1"
    firmware = tmp_path / "firmware"
    firmware.mkdir()
    (firmware / "platformio.ini").write_text("")
    dialog.firmware_dir.setText(str(firmware))
    dialog.compile_first.setChecked(False)
    dialog.show()
    dialog.go.click()
    assert settle(app, lambda: dialog.result.isVisible())
    assert "No existe" in dialog.result.text()
    assert dialog.go.isEnabled() and dialog.close_button.text() == "Cerrar"
    # The window let the generator go while it ran, and takes it again after.
    assert settle(app, lambda: w.state_pill.text() == "Conectado")
    dialog.close()


def test_profiles_are_shared_both_ways(window):
    app, w, model = window
    model.put_profile("1000 12.5 30.0 0 0 Del móvil")
    names = lambda: [r.profile.name for r in w.profiles._row_widgets()]
    assert settle(app, lambda: "Del móvil" in names())
    w.profiles._save(Profile("Del PC", 20.0, 50.0))
    assert settle(app, lambda: "Del PC" in model.profiles)
    # Deleted on the phone: it goes from here too.
    model.put_profile(f"{10 ** 14} 12.5 30.0 0 1 Del móvil")
    assert settle(app, lambda: "Del móvil" not in names())
