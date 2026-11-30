"""Compact painted schematic for the driven series RLC circuit."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget


class CircuitView(QWidget):
    """Draw a clear series RLC loop without requiring an external image."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(150)
        self.setMaximumHeight(175)
        self.setToolTip("Driven series RLC circuit: source, resistance, inductance, capacitance")
        self.setAccessibleName("Series RLC circuit schematic")

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("white"))
        painter.setPen(QPen(QColor("#253858"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))

        w, h = self.width(), self.height()
        left, right = 42.0, w - 40.0
        top, bottom = 30.0, h - 24.0
        mid = (top + bottom) / 2
        # Main wires and the source branch.
        painter.drawLine(int(left), int(top), int(left), int(mid - 19))
        painter.drawEllipse(int(left - 19), int(mid - 19), 38, 38)
        painter.drawLine(int(left), int(mid + 19), int(left), int(bottom))
        painter.drawLine(int(left), int(bottom), int(right), int(bottom))
        painter.drawLine(int(right), int(bottom), int(right), int(top))
        painter.drawLine(int(left), int(top), int(right), int(top))

        # Resistor on the top branch.
        rx1, rx2 = left + (right - left) * 0.28, left + (right - left) * 0.57
        painter.drawLine(int(rx1 - 18), int(top), int(rx1), int(top))
        zigzag = [(rx1, top)]
        for i in range(1, 9):
            zigzag.append((rx1 + (rx2 - rx1) * i / 9, top + (9 if i % 2 else -9)))
        zigzag.append((rx2, top))
        for a, b in zip(zigzag, zigzag[1:]):
            painter.drawLine(int(a[0]), int(a[1]), int(b[0]), int(b[1]))
        painter.drawLine(int(rx2), int(top), int(rx2 + 18), int(top))

        # Inductor on the right branch.
        coil_top, coil_bottom = top + (bottom - top) * 0.29, top + (bottom - top) * 0.57
        painter.drawLine(int(right), int(top), int(right), int(coil_top))
        for i in range(4):
            cy = coil_top + (coil_bottom - coil_top) * (i + 0.5) / 4
            painter.drawArc(int(right - 10), int(cy - 9), 20, 18, 90 * 16, 180 * 16)
        painter.drawLine(int(right), int(coil_bottom), int(right), int(bottom - 18))

        # Capacitor plates on the lower branch.
        cx = left + (right - left) * 0.54
        painter.drawLine(int(left), int(bottom), int(cx - 18), int(bottom))
        painter.drawLine(int(cx - 18), int(bottom - 12), int(cx - 18), int(bottom + 12))
        painter.drawLine(int(cx + 18), int(bottom - 12), int(cx + 18), int(bottom + 12))
        painter.drawLine(int(cx + 18), int(bottom), int(right), int(bottom))

        painter.setPen(QPen(QColor("#1459a6"), 1.8))
        painter.drawText(int(left - 4), int(top + 14), "+")
        painter.drawText(int(left - 4), int(bottom - 4), "−")
        painter.drawText(int(rx1), int(top - 8), "R")
        painter.drawText(int(right + 10), int((coil_top + coil_bottom) / 2 + 4), "L")
        painter.drawText(int(cx - 4), int(bottom + 22), "C")
        painter.drawText(int(left - 8), int(mid + 4), "~")
        painter.drawText(int(left - 4), int(top - 11), "i(t) →")
        painter.drawText(int(left - 8), int(mid + 33), "E(t)")
        painter.end()
