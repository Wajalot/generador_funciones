"""The window's pieces: the title bar of a frameless window (as KiBarra's), the
pills, the output block in the board's colours, the counter card and the
number fields."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QFontMetrics, QPixmap
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from . import style as st
from .protocol import CounterStatus, OutputMode, OutputStatus
from .texts import describe_input, describe_output


def button(text: str, kind: str = "", slot=None) -> QPushButton:
    """kind: primary, go, stop, danger or "" (secondary); see style.SHEET."""
    b = QPushButton(text)
    if kind:
        b.setProperty("kind", kind)
    b.setCursor(Qt.PointingHandCursor)
    if slot is not None:
        b.clicked.connect(slot)
    return b


def detail(text: str) -> QLabel:
    """A muted explanation, wrapped."""
    label = QLabel(text)
    label.setWordWrap(True)
    label.setStyleSheet(f"color: {st.MUTED}; font-size: 9.5pt;")
    return label


class TitleBar(QWidget):
    """Own title bar for the frameless window: drag, minimise, maximise, close."""

    def __init__(self, window: QMainWindow, version: str):
        super().__init__()
        self.window_ = window
        self.setFixedHeight(42)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"TitleBar {{ background-color: {st.FIELD}; border-bottom: 1px solid {st.LINE}; }}")
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 0, 6, 0)
        emblem = QLabel()
        emblem.setPixmap(QPixmap(str(st.ASSETS / "emblem.png")).scaled(
            28, 28, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        row.addWidget(emblem)
        row.addSpacing(8)
        name = QLabel(f"<span style='color:{st.MAGENTA}'>i</span><span style='color:{st.CYAN}'>BGenP</span>")
        name.setStyleSheet(st.big(17, st.CYAN))
        row.addWidget(name)
        row.addSpacing(10)
        subtitle = QLabel(f"Generador de pulsos · v{version}")
        subtitle.setStyleSheet(f"color: {st.DIM}; font-size: 9pt;")
        row.addWidget(subtitle)
        row.addStretch()
        sheet = (f"QPushButton {{ background: transparent; border: none; color: {st.MUTED}; "
                 f"font-size: 12pt; padding: 0; }}"
                 f"QPushButton:hover {{ background-color: {st.LINE}; border-radius: 4px; color: {st.TEXT}; }}")
        for text, slot, tip in (("—", window.showMinimized, "Minimizar"),
                                ("□", self._toggle_maximised, "Maximizar"),
                                ("✕", window.close, "Cerrar")):
            b = QPushButton(text)
            b.setFixedSize(36, 30)
            b.setStyleSheet(sheet)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            row.addWidget(b)

    def _toggle_maximised(self):
        if self.window_.isMaximized():
            self.window_.showNormal()
        else:
            self.window_.showMaximized()

    def mousePressEvent(self, event):
        # Wayland does not let an app move its own window (move() does nothing):
        # the compositor is asked to drag it. Works on X11 too.
        if event.button() == Qt.LeftButton and self.window_.windowHandle() is not None:
            self.window_.windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, event):
        self._toggle_maximised()


class ResizeFrame(QWidget):
    """The window's outer frame: a thin border that resizes it, through the
    compositor as the title bar moves it (Wayland and X11)."""

    BORDER = 5

    def __init__(self, window: QMainWindow):
        super().__init__()
        self.window_ = window
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setObjectName("frame")
        self.setStyleSheet(f"#frame {{ background-color: {st.NIGHT}; border: 1px solid {st.LINE}; }}")

    def _edges(self, pos: QPoint) -> Qt.Edges:
        b = self.BORDER
        edges = Qt.Edges()
        if pos.x() < b:
            edges |= Qt.LeftEdge
        if pos.x() >= self.width() - b:
            edges |= Qt.RightEdge
        if pos.y() < b:
            edges |= Qt.TopEdge
        if pos.y() >= self.height() - b:
            edges |= Qt.BottomEdge
        return edges

    def mouseMoveEvent(self, event):
        e = self._edges(event.position().toPoint())
        diagonal_a = (Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.BottomEdge)
        diagonal_b = (Qt.RightEdge | Qt.TopEdge, Qt.LeftEdge | Qt.BottomEdge)
        if e in diagonal_a:
            self.setCursor(Qt.SizeFDiagCursor)
        elif e in diagonal_b:
            self.setCursor(Qt.SizeBDiagCursor)
        elif e & (Qt.LeftEdge | Qt.RightEdge):
            self.setCursor(Qt.SizeHorCursor)
        elif e & (Qt.TopEdge | Qt.BottomEdge):
            self.setCursor(Qt.SizeVerCursor)
        else:
            self.unsetCursor()

    def mousePressEvent(self, event):
        e = self._edges(event.position().toPoint())
        if event.button() == Qt.LeftButton and e and self.window_.windowHandle() is not None:
            self.window_.windowHandle().startSystemResize(e)


class FitLabel(QLabel):
    """A big number on one line that shrinks to fit its width, as the phone's
    FitText: "Entrada 1,00000 kHz" does not fit a narrow card at full size."""

    def __init__(self, max_pt: float, colour: str, min_pt: float = 10.0):
        super().__init__()
        self.max_pt, self.min_pt, self.colour = max_pt, min_pt, colour
        self._pt = None
        # The layout gives the width; the text does not ask for more (no resize loop).
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(40)
        self._apply(max_pt)

    def setText(self, text: str) -> None:   # noqa: N802 (Qt's name)
        super().setText(text)
        self._fit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        available = self.contentsRect().width() - 2
        size = self.max_pt
        font = QFont(st.condensed_family)
        font.setBold(True)
        while size > self.min_pt:
            font.setPointSizeF(size)
            if QFontMetrics(font).horizontalAdvance(self.text()) <= available:
                break
            size -= 1.0
        self._apply(max(size, self.min_pt))

    def _apply(self, size: float) -> None:
        if size != self._pt:
            self._pt = size
            self.setStyleSheet(st.big(size, self.colour))


class Pill(QLabel):
    """A small rounded label with a line, as the phone's chips."""

    def __init__(self, text: str = ""):
        super().__init__(text)
        self.setAlignment(Qt.AlignCenter)
        self.set(text, st.MUTED, st.SURFACE)

    def set(self, text: str, colour: str, background: str) -> None:
        self.setText(text)
        self.setStyleSheet(f"color: {colour}; background-color: {background}; border: 1px solid {colour}; "
                           f"border-radius: 11px; padding: 3px 12px; font-weight: 700; font-size: 9.5pt;")


class OutputBlock(QFrame):
    """What GPIO22 puts out, as on the board: green while it runs, red when stopped."""

    def __init__(self):
        super().__init__()
        self.setObjectName("output")
        self.setMinimumHeight(170)
        col = QVBoxLayout(self)
        col.setContentsMargins(20, 14, 20, 16)
        col.setSpacing(2)
        self.label = QLabel()
        self.label.setWordWrap(True)      # «SALIDA (GPIO22) · RÁFAGA EN MARCHA», in a narrow window
        self.label.setStyleSheet("color: white; font-size: 10pt; font-weight: 700; letter-spacing: 1px;")
        self.frequency = FitLabel(44, "white")
        self.detail = FitLabel(19, "white")
        col.addWidget(self.label)
        col.addWidget(self.frequency)
        col.addWidget(self.detail)
        col.addStretch()
        self.set_output(None)

    def set_output(self, output: OutputStatus | None) -> None:
        if output is None:
            colour = st.OFFLINE_GREY
            self.label.setText("SALIDA (GPIO22)")
            self.frequency.setText("Sin datos")
            self.detail.setText("del generador")
        else:
            colour = st.OUTPUT_RED if output.mode is OutputMode.STOPPED else st.OUTPUT_GREEN
            t = describe_output(output)
            self.label.setText(f"SALIDA (GPIO22) · {t.state.upper()}")
            self.frequency.setText(t.frequency)
            self.detail.setText(t.detail)
        self.setStyleSheet(f"#output {{ background-color: {colour}; border-radius: 14px; }}")


class InputCard(QFrame):
    """What the counter reads on GPIO35."""

    clear_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("input")
        self.setStyleSheet(f"#input {{ background-color: {st.SURFACE}; border: 1px solid {st.LINE}; "
                           f"border-radius: 14px; }} #input QLabel {{ background: transparent; }}")
        self.setMinimumHeight(170)
        col = QVBoxLayout(self)
        col.setContentsMargins(18, 14, 18, 14)
        col.setSpacing(2)
        head = QLabel("ENTRADA (GPIO35) · MEDIDO")
        head.setStyleSheet(f"color: {st.MUTED}; font-size: 10pt; font-weight: 700; letter-spacing: 1px;")
        self.frequency = FitLabel(26, st.CYAN)
        self.duty = QLabel()
        self.total = QLabel()
        for label in (self.duty, self.total):
            label.setStyleSheet(f"color: {st.TEXT}; font-size: 12pt;")
        self.level = QLabel()
        self.level.setStyleSheet(f"color: {st.MUTED}; font-size: 9.5pt;")
        self.clear = button("Total a cero", slot=self.clear_requested.emit)
        self.clear.setToolTip("Pone a cero el total de pulsos contados")
        bottom = QHBoxLayout()
        bottom.addWidget(self.level, 1)
        bottom.addWidget(self.clear)
        col.addWidget(head)
        col.addWidget(self.frequency)
        col.addWidget(self.duty)
        col.addWidget(self.total)
        col.addStretch()
        col.addLayout(bottom)
        self.set_counter(None)

    def set_counter(self, counter: CounterStatus | None) -> None:
        if counter is None:
            self.frequency.setText("Sin datos")
            self.duty.setText("")
            self.total.setText("")
            self.level.setText("")
            self.clear.setEnabled(False)
            return
        t = describe_input(counter)
        self.frequency.setText(t.frequency)
        self.duty.setText(t.duty)
        self.duty.setVisible(bool(t.duty))
        self.total.setText(t.total)
        self.level.setText(t.level)
        self.clear.setEnabled(True)


class SelectAllLineEdit(QLineEdit):
    """Selects its text on entering, to type over the number without deleting it first."""

    def focusInEvent(self, event):
        super().focusInEvent(event)
        QTimer.singleShot(0, self.selectAll)


class NumberField(QWidget):
    """A label, a text field and its button; Enter does the same as the button."""

    submitted = Signal(str)

    def __init__(self, label: str, placeholder: str, button_text: str, kind: str = "primary"):
        super().__init__()
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(4)
        caption = QLabel(label)
        caption.setStyleSheet(f"color: {st.MUTED}; font-size: 9.5pt;")
        row = QHBoxLayout()
        self.edit = SelectAllLineEdit()
        self.edit.setPlaceholderText(placeholder)
        self.edit.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.button = button(button_text, kind, lambda: self.submitted.emit(self.edit.text()))
        self.edit.returnPressed.connect(self.button.click)
        row.addWidget(self.edit, 1)
        row.addWidget(self.button)
        col.addWidget(caption)
        col.addLayout(row)

    def text(self) -> str:
        return self.edit.text()

    def set_active(self, active: bool) -> None:
        """Without a generator the button is off; the field can still be filled in."""
        self.button.setEnabled(active)


class MessageBar(QLabel):
    """The last notice for the person (an error, something refused), for a while."""

    def __init__(self):
        super().__init__()
        self.setWordWrap(True)
        self.setStyleSheet(f"color: {st.AMBER}; background-color: {st.AMBER_DARK}; border: 1px solid {st.AMBER}; "
                           f"border-radius: 8px; padding: 8px 12px; font-weight: 600;")
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self.hide()

    def show_message(self, text: str, seconds: float = 8.0) -> None:
        self.setText(text)
        self.show()
        self._timer.start(int(seconds * 1000))

    def mousePressEvent(self, event):
        self.hide()
