"""iBGenP's main window: where the generator is, what it puts out, what the
counter reads, the commands and the profiles panel."""

from __future__ import annotations

import logging
import sys

from PySide6.QtCore import QObject, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication, QComboBox, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QVBoxLayout, QWidget,
)

from . import VERSION
from . import formatting as fmt
from . import style as st
from .controller import Controller, Phase, Place, Snapshot
from .link import serial_ports
from .profiles import ProfileBook, ProfileStore, burst_seconds
from .profiles_panel import ProfilesPanel
from .protocol import MAX_BURST_PULSES, MAX_FREQUENCY_HZ, MIN_FREQUENCY_HZ, OutputMode
from .texts import DEFAULT_SERIAL, FALLBACK_HOST, FALLBACK_SSID, LAB_HOST, Target
from .widgets import (
    InputCard, MessageBar, NumberField, OutputBlock, Pill, ResizeFrame, TitleBar, button, detail,
)

TARGETS = (
    (Target.LAB, f"Laboratorio ({LAB_HOST})"),
    (Target.FALLBACK, f"Red del generador ({FALLBACK_SSID}, {FALLBACK_HOST})"),
    (Target.OTHER, "Otra dirección"),
    (Target.USB, "USB"),
)
WIDTH = 780


class Bridge(QObject):
    """Brings the worker's callbacks into the window's thread."""
    snapshot = Signal(object)
    message = Signal(str)
    profiles = Signal()


class MainWindow(QMainWindow):
    def __init__(self, settings: QSettings | None = None, book: ProfileBook | None = None,
                 link_factory=None):
        """The arguments are for the tests: by default, the user's settings and
        profiles and the real links."""
        super().__init__()
        self.setWindowTitle(f"iBGenP v{VERSION}")
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setWindowIcon(QIcon(str(st.ASSETS / "ibgenp.png")))
        self.settings = settings or QSettings("ibgenp", "ibgenp")
        place = self._load_place()

        self.bridge = Bridge()
        self.bridge.snapshot.connect(self._show)
        self.bridge.message.connect(self._notify)
        extra = {"link_factory": link_factory} if link_factory else {}
        self.book = book or ProfileBook(ProfileStore())
        self.controller = Controller(place, self.bridge.snapshot.emit, self.bridge.message.emit,
                                     book=self.book, on_profiles=self.bridge.profiles.emit, **extra)

        self._build(place)
        self._show(self.controller.snapshot)
        self.controller.start()

    # --- settings ---
    def _load_place(self) -> Place:
        try:
            target = Target(self.settings.value("target", Target.LAB.value))
        except ValueError:
            target = Target.LAB
        return Place(target, str(self.settings.value("other_host", "")),
                     str(self.settings.value("serial_port", DEFAULT_SERIAL)))

    def _save_place(self, place: Place) -> None:
        self.settings.setValue("target", place.target.value)
        self.settings.setValue("other_host", place.other_host)
        self.settings.setValue("serial_port", place.serial_port)

    # --- building ---
    def _build(self, place: Place) -> None:
        frame = ResizeFrame(self)
        self.setCentralWidget(frame)
        outer = QVBoxLayout(frame)
        outer.setContentsMargins(ResizeFrame.BORDER, ResizeFrame.BORDER, ResizeFrame.BORDER, ResizeFrame.BORDER)
        outer.setSpacing(0)
        outer.addWidget(TitleBar(self, VERSION))

        middle = QHBoxLayout()
        middle.setSpacing(0)
        outer.addLayout(middle, 1)
        body = QWidget()
        col = QVBoxLayout(body)
        col.setContentsMargins(14, 12, 14, 10)
        col.setSpacing(10)
        middle.addWidget(body, 1)

        col.addLayout(self._connection_row(place))
        self.reason = QLabel()
        self.reason.setWordWrap(True)
        self.reason.hide()
        col.addWidget(self.reason)

        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.output_block = OutputBlock()
        self.input_card = InputCard()
        self.input_card.clear_requested.connect(self.controller.clear_count)
        cards.addWidget(self.output_block, 3)
        cards.addWidget(self.input_card, 2)
        col.addLayout(cards)

        col.addWidget(self._output_group())
        col.addWidget(self._burst_group())
        col.addStretch()

        self.messages = MessageBar()
        col.addWidget(self.messages)
        bottom = QHBoxLayout()
        self.footer = QLabel()
        self.footer.setWordWrap(True)
        self.footer.setStyleSheet(f"color: {st.DIM}; font-size: 9pt;")
        bottom.addWidget(self.footer, 1)
        self.update_button = button("Actualizar firmware…", slot=self._open_ota)
        self.update_button.setToolTip("Compila el firmware y lo manda a la placa por la WiFi")
        bottom.addWidget(self.update_button)
        col.addLayout(bottom)

        self.profiles = ProfilesPanel(self.book, lambda: self.controller.snapshot.output)
        self.profiles.start_requested.connect(self.controller.start_profile)
        self.profiles.message.connect(self._notify)
        self.profiles.changed.connect(self.controller.sync_profiles)
        self.bridge.profiles.connect(self.profiles.refresh)
        self.profiles.closed.connect(lambda: self._show_profiles(False))
        self.profiles.hide()
        middle.addWidget(self.profiles)

        self.resize(WIDTH, 720)
        self.setMinimumWidth(640)

    def _connection_row(self, place: Place) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)
        caption = QLabel("Generador:")
        caption.setStyleSheet(f"color: {st.MUTED};")
        row.addWidget(caption)
        self.target = QComboBox()
        for target, text in TARGETS:
            self.target.addItem(text, target)
        self.target.setCurrentIndex([t for t, _ in TARGETS].index(place.target))
        self.target.activated.connect(self._place_edited)
        row.addWidget(self.target)

        self.other_host = QLineEdit(place.other_host)
        self.other_host.setPlaceholderText("IP del generador")
        self.other_host.setMaximumWidth(170)
        self.other_host.editingFinished.connect(self._place_edited)
        row.addWidget(self.other_host)

        self.port = QComboBox()
        self.port.setEditable(True)
        self.port.setMinimumWidth(230)
        self._fill_ports(place.serial_port)
        self.port.activated.connect(self._place_edited)
        self.port.lineEdit().editingFinished.connect(self._place_edited)
        row.addWidget(self.port)
        self.refresh_ports = button("↻", slot=lambda: self._fill_ports(self.port.currentData() or
                                                                     self.port.currentText()))
        self.refresh_ports.setToolTip("Volver a buscar los puertos USB")
        row.addWidget(self.refresh_ports)

        self.state_pill = Pill()
        row.addWidget(self.state_pill)
        row.addStretch()
        self.profiles_button = button("Perfiles ▸")
        self.profiles_button.setCheckable(True)
        self.profiles_button.clicked.connect(self._show_profiles)
        row.addWidget(self.profiles_button)
        self._show_place_fields(place.target)
        return row

    def _output_group(self) -> QGroupBox:
        group = QGroupBox("Salida (GPIO22)")
        col = QVBoxLayout(group)
        col.setSpacing(10)
        fields = QHBoxLayout()
        fields.setSpacing(14)
        self.frequency = NumberField("Frecuencia (Hz)", "de 0,1 a 40.000", "Cambiar")
        self.frequency.submitted.connect(self._send_frequency)
        self.duty = NumberField("Ciclo de trabajo (%)", "de 0 a 100", "Cambiar")
        self.duty.submitted.connect(self._send_duty)
        fields.addWidget(self.frequency)
        fields.addWidget(self.duty)
        col.addLayout(fields)
        run = QHBoxLayout()
        run.setSpacing(10)
        self.start = button("Marcha", "go", self.controller.start_output)
        self.stop = button("Paro", "stop", self.controller.stop_output)
        run.addWidget(self.start)
        run.addWidget(self.stop)
        col.addLayout(run)
        return group

    def _burst_group(self) -> QGroupBox:
        group = QGroupBox("Ráfaga")
        col = QVBoxLayout(group)
        col.addWidget(detail("Un número exacto de pulsos, con la frecuencia y el ciclo de ahora, y se para."))
        self.pulses = NumberField("Pulsos", "por ejemplo 450", "Lanzar")
        self.pulses.submitted.connect(self._send_burst)
        self.pulses.edit.textChanged.connect(self._burst_hint)
        col.addWidget(self.pulses)
        self.burst_hint = detail("")
        self.burst_hint.setStyleSheet(f"color: {st.CYAN}; font-size: 9.5pt;")
        col.addWidget(self.burst_hint)
        return group

    # --- where the generator is ---
    def _show_place_fields(self, target: Target) -> None:
        self.other_host.setVisible(target is Target.OTHER)
        self.port.setVisible(target is Target.USB)
        self.refresh_ports.setVisible(target is Target.USB)

    def _fill_ports(self, keep: str) -> None:
        self.port.clear()
        devices = []
        for p in serial_ports():
            self.port.addItem(f"{p.device} · {p.description}", p.device)
            devices.append(p.device)
        keep = keep.strip()
        if keep and keep not in devices:
            self.port.addItem(keep, keep)
            devices.append(keep)
        if keep:
            self.port.setCurrentIndex(devices.index(keep))

    def _current_place(self) -> Place:
        target = self.target.currentData()
        port = self.port.currentData()
        typed = self.port.currentText().strip()
        if port is None or (typed and not typed.startswith(str(port))):
            port = typed            # typed by hand
        return Place(target, self.other_host.text().strip(), port or DEFAULT_SERIAL)

    def _place_edited(self, *_):
        place = self._current_place()
        self._show_place_fields(place.target)
        if place == self.controller.place:
            return
        self._save_place(place)
        self.controller.set_place(place)

    # --- the generator's state ---
    def _show(self, s: Snapshot) -> None:
        pills = {
            Phase.CONNECTED: ("Conectado", st.GREEN, st.GREEN_DARK),
            Phase.CONNECTING: ("Conectando", st.AMBER, st.AMBER_DARK),
            Phase.FAILED: ("Sin conexión", st.RED, st.RED_DARK),
            Phase.HELD: ("En pausa", st.MUTED, st.SURFACE),
            Phase.IDLE: ("En pausa", st.MUTED, st.SURFACE),
        }
        self.state_pill.set(*pills[s.phase])
        if s.phase in (Phase.FAILED, Phase.HELD) and s.reason:
            colour = st.RED if s.phase is Phase.FAILED else st.MUTED
            self.reason.setStyleSheet(f"color: {colour}; font-size: 10pt;")
            self.reason.setText(s.reason)
            self.reason.show()
        else:
            self.reason.hide()

        self.output_block.set_output(s.output)
        self.input_card.set_counter(s.counter)
        on = s.connected
        for widget in (self.frequency, self.duty, self.pulses):
            widget.set_active(on)
        self.start.setEnabled(on)
        self.stop.setEnabled(on)
        self.profiles.set_active(on)
        self._burst_hint()
        self.footer.setText(self._footer(s))

    @staticmethod
    def _footer(s: Snapshot) -> str:
        parts = []
        if s.where:
            parts.append(f"{'USB' if s.via_usb else 'WiFi'}: {s.where}")
        if s.version is not None:
            built = s.version.built.replace("T", " ")
            parts.append(f"firmware {s.version.firmware} ({built})")
        if s.wifi is not None:
            if s.wifi.joined:
                parts.append(f"WiFi del laboratorio {s.wifi.rssi} dBm")
            elif s.wifi.fallback == "ON":
                parts.append(f"con su red propia ({FALLBACK_SSID})")
        return "   ·   ".join(parts)

    def _open_ota(self) -> None:
        from .ota_dialog import OtaDialog
        dialog = OtaDialog(self, self.controller, self.settings)
        dialog.show()

    def _notify(self, text: str) -> None:
        self.messages.show_message(text)

    # --- commands ---
    def _send_frequency(self, text: str) -> None:
        hz = fmt.parse_number(text)
        if hz is None:
            return self._notify("Escribe la frecuencia en Hz, por ejemplo 7,5 o 1000.")
        if not MIN_FREQUENCY_HZ <= hz <= MAX_FREQUENCY_HZ:
            return self._notify("La frecuencia va de 0,1 Hz a 40 kHz.")
        self.controller.set_frequency(hz)

    def _send_duty(self, text: str) -> None:
        pct = fmt.parse_number(text)
        if pct is None:
            return self._notify("Escribe el ciclo de trabajo en %, por ejemplo 50.")
        if not 0.0 <= pct <= 100.0:
            return self._notify("El ciclo de trabajo va de 0 a 100 %.")
        self.controller.set_duty(pct)

    def _send_burst(self, text: str) -> None:
        n = fmt.parse_count(text)
        output = self.controller.snapshot.output
        if n is None or not 1 <= n <= MAX_BURST_PULSES:
            return self._notify(f"Los pulsos van de 1 a {fmt.grouped(MAX_BURST_PULSES)}.")
        if output is not None and output.mode is OutputMode.BURST:
            return self._notify("Ya hay una ráfaga en marcha: espera a que acabe o párala.")
        self.controller.burst(n)

    def _burst_hint(self) -> None:
        n = fmt.parse_count(self.pulses.text())
        output = self.controller.snapshot.output
        if n and output is not None:
            seconds = burst_seconds(n, output.frequency_hz)
            self.burst_hint.setText(f"A {fmt.frequency(output.frequency_hz)}, durará {fmt.duration(seconds)}.")
            self.burst_hint.show()
        else:
            self.burst_hint.hide()

    # --- the profiles panel grows the window instead of squeezing it (KiBarra) ---
    def _show_profiles(self, visible: bool) -> None:
        self.profiles_button.setChecked(visible)
        self.profiles_button.setText("Perfiles ◂" if visible else "Perfiles ▸")
        if visible == self.profiles.isVisible():
            return
        self.profiles.setVisible(visible)
        if self.isMaximized():
            return
        width = self.profiles.width()
        if visible:
            self.resize(self.width() + width, self.height())
        else:
            self.resize(max(self.width() - width, WIDTH), self.height())

    def closeEvent(self, event):
        self.controller.stop()
        super().closeEvent(event)


def main() -> int:
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(name)s: %(message)s")
    app = QApplication(sys.argv)
    app.setApplicationName("iBGenP")
    app.setDesktopFileName("ibgenp")
    st.load_fonts()
    app.setStyleSheet(st.SHEET)
    app.setWindowIcon(QIcon(str(st.ASSETS / "ibgenp.png")))
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
