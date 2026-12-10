"""The update over WiFi, from the window: the steps of ota.run with their
state, a progress bar, the details and a way to cancel."""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QObject, QSettings, Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
    QProgressBar, QVBoxLayout,
)

from . import ota
from . import style as st
from .controller import Controller
from .ota import Plan, Reporter
from .texts import LAB_HOST, Target
from .widgets import button, detail

MARKS = {
    "pending": ("○", st.DIM),
    "running": ("◐", st.CYAN),
    "done": ("✓", st.GREEN),
    "skipped": ("–", st.DIM),
    "failed": ("✕", st.RED),
}


class _Signals(QObject):
    step = Signal(int, str, str)
    progress = Signal(object)
    log = Signal(str)
    finished = Signal(object, str)     # the final FirmwareVersion or None, and the error


class _QtReporter(Reporter):
    """Brings the job's reports into the window's thread."""

    def __init__(self, signals: _Signals):
        self.signals = signals

    def step(self, index, state, text=""):
        self.signals.step.emit(index, state, text)

    def progress(self, done):
        self.signals.progress.emit(done)

    def log(self, line):
        self.signals.log.emit(line)


def default_host(controller: Controller) -> str:
    """Where the window finds the generator, or its IP if it is on the USB."""
    place, snapshot = controller.place, controller.snapshot
    if place.target is not Target.USB and place.where:
        return place.where
    wifi = snapshot.wifi
    if wifi is not None and wifi.joined and wifi.ip not in ("", "-"):
        return wifi.ip
    return LAB_HOST


class OtaDialog(QDialog):
    def __init__(self, parent, controller: Controller, settings: QSettings):
        super().__init__(parent)
        self.controller = controller
        self.settings = settings
        self._thread: threading.Thread | None = None
        self._cancel = threading.Event()
        self.setWindowTitle("Actualizar el firmware por WiFi")
        self.setModal(True)
        self.setMinimumWidth(620)

        self.signals = _Signals()
        self.signals.step.connect(self._step)
        self.signals.progress.connect(self._progress)
        self.signals.log.connect(self._log)
        self.signals.finished.connect(self._finished)

        col = QVBoxLayout(self)
        col.setContentsMargins(18, 16, 18, 14)
        col.setSpacing(10)
        title = QLabel("Actualizar el firmware por WiFi")
        title.setStyleSheet(st.big(18, st.CYAN))
        col.addWidget(title)
        col.addWidget(detail(
            "Compila el firmware, lo manda a la placa por la WiFi y espera a que lo dé por bueno. Si la imagen "
            "nueva no consigue red en 2 minutos, la placa vuelve sola a la anterior. Mientras tanto la salida "
            "se para y la app suelta el generador. La clave sale de "
            f"{ota.ENV_FILE.as_posix().replace(str(Path.home()), '~')} y no se muestra nunca."))

        form = QGridLayout()
        form.setHorizontalSpacing(10)
        form.addWidget(self._caption("Placa"), 0, 0)
        self.host = QLineEdit(default_host(controller))
        form.addWidget(self.host, 0, 1, 1, 2)
        form.addWidget(self._caption("Firmware"), 1, 0)
        saved = str(settings.value("firmware_dir", "") or "")
        guess = ota.firmware_dir_guess()
        self.firmware_dir = QLineEdit(saved or (str(guess) if guess else ""))
        self.firmware_dir.setPlaceholderText("la carpeta firmware/ del repositorio")
        form.addWidget(self.firmware_dir, 1, 1)
        form.addWidget(button("Cambiar…", slot=self._choose_dir), 1, 2)
        self.compile_first = QCheckBox("Compilar antes de mandar (si no, se manda lo último compilado)")
        self.compile_first.setChecked(str(settings.value("compile_first", "true")) == "true")
        form.addWidget(self.compile_first, 2, 1, 1, 2)
        col.addLayout(form)

        steps = QGridLayout()
        steps.setHorizontalSpacing(10)
        steps.setVerticalSpacing(4)
        self.marks, self.notes = [], []
        for i, name in enumerate(ota.STEPS):
            mark = QLabel()
            mark.setFixedWidth(18)
            label = QLabel(name)
            note = QLabel()
            note.setWordWrap(True)
            note.setStyleSheet(f"color: {st.MUTED}; font-size: 9.5pt;")
            steps.addWidget(mark, i, 0)
            steps.addWidget(label, i, 1)
            steps.addWidget(note, i, 2)
            self.marks.append(mark)
            self.notes.append(note)
        steps.setColumnStretch(2, 1)
        col.addLayout(steps)

        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.bar.setFormat("%p %")
        col.addWidget(self.bar)

        self.result = QLabel()
        self.result.setWordWrap(True)
        self.result.hide()
        col.addWidget(self.result)

        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setMaximumBlockCount(2000)
        self.details.setMinimumHeight(150)
        self.details.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.details.hide()

        actions = QHBoxLayout()
        self.details_button = button("Ver detalles", slot=self._toggle_details)
        actions.addWidget(self.details_button)
        actions.addStretch()
        self.close_button = button("Cerrar", slot=self._close_or_cancel)
        self.go = button("Actualizar", "primary", self._start)
        actions.addWidget(self.close_button)
        actions.addWidget(self.go)
        col.addWidget(self.details, 1)
        col.addLayout(actions)
        self._reset_steps()

    @staticmethod
    def _caption(text: str) -> QLabel:
        label = QLabel(text)
        label.setStyleSheet(f"color: {st.MUTED};")
        return label

    def _reset_steps(self) -> None:
        for i in range(len(ota.STEPS)):
            self._step(i, "pending", "")
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.result.hide()

    def _choose_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Carpeta del firmware", self.firmware_dir.text())
        if chosen:
            self.firmware_dir.setText(chosen)

    def _toggle_details(self) -> None:
        shown = not self.details.isVisible()
        self.details.setVisible(shown)
        self.details_button.setText("Ocultar detalles" if shown else "Ver detalles")
        self.adjustSize()

    # --- running ---
    def _start(self) -> None:
        host = self.host.text().strip()
        folder = Path(self.firmware_dir.text().strip()).expanduser()
        if not host:
            return self._show_result("Escribe la dirección de la placa.", ok=False)
        if not (folder / "platformio.ini").exists():
            return self._show_result("En esa carpeta no está el firmware (falta platformio.ini).", ok=False)
        self.settings.setValue("firmware_dir", str(folder))
        self.settings.setValue("compile_first", "true" if self.compile_first.isChecked() else "false")
        self._reset_steps()
        self.details.clear()
        for widget in (self.host, self.firmware_dir, self.compile_first, self.go):
            widget.setEnabled(False)
        self.close_button.setText("Cancelar")
        self._cancel.clear()
        self.controller.hold("Actualizando el firmware por WiFi: la app suelta el generador hasta que acabe.")
        plan = Plan(host, folder, self.compile_first.isChecked(), env_file=ota.ENV_FILE)
        self._thread = threading.Thread(target=self._job, args=(plan,), name="ibgenp-ota", daemon=True)
        self._thread.start()

    def _job(self, plan: Plan) -> None:
        try:
            version = ota.run(plan, _QtReporter(self.signals), cancelled=self._cancel.is_set)
            self.signals.finished.emit(version, "")
        except ota.OtaError as e:
            self.signals.finished.emit(None, str(e))
        except Exception as e:   # a bug: said, not hidden
            self.signals.finished.emit(None, f"Fallo inesperado: {e!r}")

    def _step(self, index: int, state: str, text: str) -> None:
        mark, colour = MARKS[state]
        self.marks[index].setText(mark)
        self.marks[index].setStyleSheet(f"color: {colour}; font-weight: 700; font-size: 12pt;")
        if text or state in ("pending", "running", "done"):
            self.notes[index].setText(text)

    def _progress(self, done) -> None:
        if done is None:
            self.bar.setRange(0, 0)          # busy, without a percentage
        else:
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(done * 1000))

    def _log(self, line: str) -> None:
        self.details.appendPlainText(line)

    def _finished(self, version, error: str) -> None:
        self._thread = None
        self.controller.release()
        for widget in (self.host, self.firmware_dir, self.compile_first, self.go):
            widget.setEnabled(True)
        self.close_button.setText("Cerrar")
        self.close_button.setEnabled(True)
        self.bar.setRange(0, 1000)
        if version is not None:
            self.bar.setValue(1000)
            self._show_result(f"Actualizada y confirmada: corre {version.firmware} ({version.built.replace('T', ' ')}).",
                              ok=True)
        elif self._cancel.is_set():
            self._show_result("Cancelada. Si la imagen ya había llegado, la placa sigue sola: la da por buena "
                              "si consigue red, o vuelve a la anterior.", ok=False)
        else:
            self._show_result(error, ok=False)

    def _show_result(self, text: str, ok: bool) -> None:
        colour, background = (st.GREEN, st.GREEN_DARK) if ok else (st.RED, st.RED_DARK)
        self.result.setStyleSheet(f"color: {colour}; background-color: {background}; border: 1px solid {colour}; "
                                  f"border-radius: 8px; padding: 8px 12px; font-weight: 600;")
        self.result.setText(text)
        self.result.show()

    def _close_or_cancel(self) -> None:
        if self._thread is not None:
            self._cancel.set()
            self.close_button.setText("Cancelando…")
            self.close_button.setEnabled(False)
            return
        self.accept()

    def done(self, result: int) -> None:   # Esc and the window's ✕ too
        if self._thread is not None:
            self._close_or_cancel()
            return
        super().done(result)
