"""The profiles panel, docked on the right and foldable, as KiBarra's: the
built-in profiles and the person's, «Arrancar» for each, and the editor with
the flow meter calculator (the phone's ProfilesScreen)."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QRadioButton, QScrollArea,
    QVBoxLayout, QWidget,
)

from . import formatting as fmt
from . import profiles as pr
from . import style as st
from .profiles import Profile, ProfileBook
from .protocol import OutputStatus
from .widgets import SelectAllLineEdit, button, detail

PANEL_WIDTH = 400


class ProfileRow(QFrame):
    def __init__(self, profile: Profile, on_start: Callable, on_delete: Callable):
        super().__init__()
        self.profile = profile
        self.setObjectName("row")
        self.setStyleSheet(f"#row {{ background-color: {st.SURFACE}; border: 1px solid {st.LINE}; "
                           f"border-radius: 10px; }} #row QLabel {{ background: transparent; }}")
        col = QVBoxLayout(self)
        col.setContentsMargins(12, 10, 12, 10)
        col.setSpacing(4)
        top = QHBoxLayout()
        name = QLabel(profile.name)
        name.setWordWrap(True)
        name.setStyleSheet(f"color: {st.TEXT}; font-weight: 700; font-size: 11pt;")
        top.addWidget(name, 1)
        if profile.built_in:
            chip = QLabel("De serie")
            chip.setStyleSheet(f"color: {st.MUTED}; border: 1px solid {st.MUTED}; border-radius: 9px; "
                               f"padding: 1px 8px; font-size: 8.5pt; font-weight: 700;")
            top.addWidget(chip, 0, Qt.AlignTop)
        col.addLayout(top)
        bottom = QHBoxLayout()
        what = QLabel(profile.description())
        what.setWordWrap(True)
        what.setStyleSheet(f"color: {st.MUTED}; font-size: 9.5pt;")
        bottom.addWidget(what, 1)
        if not profile.built_in:
            bottom.addWidget(button("Borrar", "danger", lambda: on_delete(profile)))
        self.start = button("Arrancar", "primary", lambda: on_start(profile))
        bottom.addWidget(self.start)
        col.addLayout(bottom)


class ProfileEditor(QFrame):
    """A new profile, with the flow meter calculator."""

    saved = Signal(object)        # Profile
    cancelled = Signal()
    message = Signal(str)

    def __init__(self, current_output: Callable[[], OutputStatus | None]):
        super().__init__()
        self.current_output = current_output
        self.setObjectName("editor")
        self.setStyleSheet(f"#editor {{ background-color: {st.SURFACE}; border: 1px solid {st.CYAN}; "
                           f"border-radius: 10px; }} #editor QLabel, #editor QRadioButton {{ background: transparent; }} "
                           f"#editor QLineEdit {{ background-color: {st.FIELD}; }}")
        col = QVBoxLayout(self)
        col.setContentsMargins(12, 12, 12, 12)
        col.setSpacing(6)

        def field(text, edit):
            label = QLabel(text)
            label.setStyleSheet(f"color: {st.MUTED}; font-size: 9.5pt;")
            col.addWidget(label)
            col.addWidget(edit)
            return label

        self.name = SelectAllLineEdit()
        self.name.setPlaceholderText("por ejemplo YF-S201 a 5 L/min")
        field("Nombre", self.name)

        kinds = QHBoxLayout()
        self.continuous = QRadioButton("Continua")
        self.burst = QRadioButton("Ráfaga")
        self.continuous.setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.continuous)
        group.addButton(self.burst)
        kinds.addWidget(self.continuous)
        kinds.addSpacing(16)
        kinds.addWidget(self.burst)
        kinds.addStretch()
        col.addLayout(kinds)

        self.frequency = SelectAllLineEdit()
        self.frequency.setPlaceholderText("de 0,1 a 40.000")
        field("Frecuencia (Hz)", self.frequency)
        self.duty = SelectAllLineEdit("50")
        field("Ciclo de trabajo (%)", self.duty)
        self.pulses = SelectAllLineEdit()
        self.pulses.setPlaceholderText("por ejemplo 450")
        self.pulses_caption = field("Pulsos", self.pulses)
        self.burst.toggled.connect(self._kind_changed)
        self._kind_changed(False)

        now = button("Copiar lo que sale ahora", slot=self._copy_current)
        now.setToolTip("Rellena la frecuencia y el ciclo de trabajo con lo que da ahora el generador")
        col.addWidget(now)
        col.addWidget(self._separator())

        # From a flow to a frequency, and from litres to pulses, with the flow
        # meter's factor K (7,5 Hz por L/min for the YF-S201).
        title = QLabel("Calculadora de caudalímetro")
        title.setStyleSheet(f"color: {st.TEXT}; font-weight: 700;")
        col.addWidget(title)
        col.addWidget(detail("K es lo que da el sensor por cada L/min: 7,5 Hz en el YF-S201, según su hoja de "
                             "datos. Cada sensor real se aparta algo: si lo has calibrado, pon el tuyo."))
        self.factor = SelectAllLineEdit(fmt.plain(pr.YF_S201_HZ_PER_LPM))
        field("K (Hz por L/min)", self.factor)
        self.flow = SelectAllLineEdit()
        field("Caudal (L/min)", self.flow)
        self.flow_result, self.flow_use = self._result_row(col, self._use_flow)
        self.litres = SelectAllLineEdit()
        field("Litros", self.litres)
        self.litres_result, self.litres_use = self._result_row(col, self._use_litres)
        for edit in (self.factor, self.flow, self.litres):
            edit.textChanged.connect(self._calculate)
        self._calculate()

        col.addWidget(self._separator())
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(button("Cancelar", slot=self.cancelled.emit))
        actions.addWidget(button("Guardar", "primary", self._save))
        col.addLayout(actions)

    @staticmethod
    def _separator() -> QFrame:
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background-color: {st.LINE};")
        return line

    @staticmethod
    def _result_row(col: QVBoxLayout, slot) -> tuple[QLabel, object]:
        row = QHBoxLayout()
        result = QLabel()
        result.setWordWrap(True)
        result.setStyleSheet(st.big(14, st.CYAN))
        use = button("Usar", slot=slot)
        row.addWidget(result, 1)
        row.addWidget(use)
        col.addLayout(row)
        return result, use

    def reset(self) -> None:
        self.name.clear()
        self.continuous.setChecked(True)
        self.frequency.clear()
        self.duty.setText("50")
        self.pulses.clear()
        self.flow.clear()
        self.litres.clear()

    def _kind_changed(self, burst: bool) -> None:
        self.pulses_caption.setVisible(burst)
        self.pulses.setVisible(burst)

    def _factor(self) -> float | None:
        k = fmt.parse_number(self.factor.text())
        return k if k is not None and k > 0 else None

    def _calculate(self) -> None:
        k = self._factor()
        flow = fmt.parse_number(self.flow.text())
        if k is not None and flow is not None and flow > 0:
            self._flow_hz = pr.flow_frequency_hz(flow, k)
            self.flow_result.setText(f"= {fmt.frequency(self._flow_hz)}")
        else:
            self._flow_hz = None
            self.flow_result.setText("")
        self.flow_use.setEnabled(self._flow_hz is not None)
        litres = fmt.parse_number(self.litres.text())
        if k is not None and litres is not None and litres > 0:
            self._litre_pulses = pr.flow_pulses(litres, k)
            per_litre = fmt.plain(pr.pulses_per_litre(k), 2)
            self.litres_result.setText(f"= {fmt.grouped(self._litre_pulses)} pulsos ({per_litre} por litro)")
        else:
            self._litre_pulses = None
            self.litres_result.setText("")
        self.litres_use.setEnabled(self._litre_pulses is not None)

    def _use_flow(self) -> None:
        if self._flow_hz is not None:
            self.frequency.setText(fmt.plain(self._flow_hz))

    def _use_litres(self) -> None:
        if self._litre_pulses is not None:
            self.pulses.setText(str(self._litre_pulses))
            self.burst.setChecked(True)

    def _copy_current(self) -> None:
        output = self.current_output()
        if output is None:
            self.message.emit("No hay datos del generador que copiar.")
            return
        self.frequency.setText(fmt.plain(output.frequency_hz))
        self.duty.setText(fmt.plain(output.duty_percent, 3))

    def _save(self) -> None:
        name = self.name.text().strip()
        hz = fmt.parse_number(self.frequency.text())
        pct = fmt.parse_number(self.duty.text())
        is_burst = self.burst.isChecked()
        pulses = fmt.parse_count(self.pulses.text()) if is_burst else None
        if not name:
            return self.message.emit("Ponle un nombre al perfil.")
        if hz is None:
            return self.message.emit("Escribe la frecuencia en Hz.")
        if pct is None:
            return self.message.emit("Escribe el ciclo de trabajo en %.")
        if is_burst and pulses is None:
            return self.message.emit("Escribe cuántos pulsos lleva la ráfaga.")
        profile = Profile(name, hz, pct, pulses)
        problem = profile.problem()
        if problem is not None:
            return self.message.emit(problem)
        self.saved.emit(profile)


class ProfilesPanel(QFrame):
    """A side panel inside the window's frame (a QDockWidget would sit outside
    the own title bar of a frameless window)."""

    start_requested = Signal(object)    # Profile
    message = Signal(str)
    closed = Signal()
    changed = Signal()                  # the person saved or deleted one

    def __init__(self, book: ProfileBook, current_output: Callable[[], OutputStatus | None]):
        super().__init__()
        self.book = book
        self.setObjectName("profiles")
        self.setFixedWidth(PANEL_WIDTH)
        self.setStyleSheet(f"#profiles {{ border-left: 1px solid {st.LINE}; }}")
        self._active = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 0, 0, 0)     # leaves the left line visible
        outer.setSpacing(0)
        head = QHBoxLayout()
        head.setContentsMargins(14, 10, 8, 4)
        title = QLabel("Perfiles")
        title.setStyleSheet(f"color: {st.TEXT}; font-weight: 700; font-size: 12pt;")
        head.addWidget(title)
        head.addStretch()
        close = QPushButton("✕")
        close.setFixedSize(30, 28)
        close.setToolTip("Plegar el panel")
        close.setStyleSheet(f"QPushButton {{ background: transparent; border: none; color: {st.MUTED}; }}"
                            f"QPushButton:hover {{ background-color: {st.LINE}; color: {st.TEXT}; }}")
        close.clicked.connect(self.closed.emit)
        head.addWidget(close)
        outer.addLayout(head)

        body = QWidget()
        col = QVBoxLayout(body)
        col.setContentsMargins(12, 6, 12, 12)
        col.setSpacing(8)
        col.addWidget(detail("«Arrancar» detiene la salida y la vuelve a poner en marcha con el perfil: "
                             "continua, o la ráfaga entera."))
        self.new_button = button("Nuevo perfil", "primary", self._open_editor)
        col.addWidget(self.new_button)
        self.editor = ProfileEditor(current_output)
        self.editor.saved.connect(self._save)
        self.editor.cancelled.connect(self._close_editor)
        self.editor.message.connect(self.message)
        self.editor.hide()
        col.addWidget(self.editor)
        self.rows = QVBoxLayout()
        self.rows.setSpacing(8)
        col.addLayout(self.rows)
        col.addStretch()
        path = str(book.store.path).replace(str(Path.home()), "~", 1)
        where = QLabel(f"Tus perfiles se comparten con el móvil a través de la placa. Copia en {path}")
        where.setWordWrap(True)
        where.setTextInteractionFlags(Qt.TextSelectableByMouse)
        where.setStyleSheet(f"color: {st.DIM}; font-size: 8.5pt;")
        col.addWidget(where)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.addWidget(scroll, 1)
        self._fill()

    def refresh(self) -> None:
        """The profiles changed from outside: the phone's, through the board."""
        self._fill()

    def set_active(self, active: bool) -> None:
        """«Arrancar» only with a generator connected."""
        self._active = active
        for row in self._row_widgets():
            row.start.setEnabled(active)

    def _row_widgets(self) -> list[ProfileRow]:
        return [self.rows.itemAt(i).widget() for i in range(self.rows.count())]

    def _fill(self) -> None:
        for row in self._row_widgets():
            row.deleteLater()
        while self.rows.count():
            self.rows.takeAt(0)
        for profile in self.book.all:
            row = ProfileRow(profile, self.start_requested.emit, self._delete)
            row.start.setEnabled(self._active)
            self.rows.addWidget(row)

    def _open_editor(self) -> None:
        self.editor.reset()
        self.editor.show()
        self.new_button.hide()
        self.editor.name.setFocus()

    def _close_editor(self) -> None:
        self.editor.hide()
        self.new_button.show()

    def _save(self, profile: Profile) -> None:
        try:
            self.message.emit(self.book.save(profile))
        except ValueError as e:
            self.message.emit(str(e))
            return
        except OSError as e:
            self.message.emit(f"No se pudo guardar el perfil: {e}")
            return
        self._close_editor()
        self._fill()
        self.changed.emit()

    def _delete(self, profile: Profile) -> None:
        answer = QMessageBox.question(self, "Borrar perfil",
                                      f"¿Borrar «{profile.name}»?\n\nSe borra también del móvil. No se puede deshacer.")
        if answer != QMessageBox.Yes:
            return
        try:
            self.book.delete(profile.name)
        except OSError as e:
            self.message.emit(f"No se pudo borrar el perfil: {e}")
            return
        self._fill()
        self.changed.emit()
