"""Falstad-inspired painted schematic for the driven series RLC circuit."""

import math

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget


class CircuitView(QWidget):
    """Draw a compact circuit-editor style RLC schematic with live details."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumHeight(150)
        self.setMaximumHeight(175)
        self.setAccessibleName("Animated series RLC circuit schematic")
        self.setToolTip("Hover over a component for live values.")
        self.solver = None
        self.time = 0.0
        self.current = 0.0
        self._hovered = None

    def _geometry(self):
        left, right = 36.0, self.width() - 34.0
        top, bottom = 34.0, self.height() - 28.0
        mid = (top + bottom) / 2
        rx1, rx2 = left + (right - left) * 0.30, left + (right - left) * 0.52
        coil_top, coil_bottom = top + (bottom - top) * 0.28, top + (bottom - top) * 0.68
        cx = left + (right - left) * 0.52
        return left, right, top, bottom, mid, rx1, rx2, coil_top, coil_bottom, cx

    def _component_regions(self):
        left, right, top, bottom, mid, rx1, rx2, coil_top, coil_bottom, cx = self._geometry()
        return {
            "source": QRectF(left - 21, mid - 21, 42, 42),
            "resistor": QRectF(rx1 - 7, top - 17, rx2 - rx1 + 14, 34),
            "inductor": QRectF(right - 19, coil_top - 5, 38, coil_bottom - coil_top + 10),
            "capacitor": QRectF(cx - 24, bottom - 16, 48, 32),
        }

    def set_solution(self, solver):
        self.solver = solver
        self.time = 0.0
        self.current = solver.current(0.0)
        self.update()

    def set_animation_state(self, time, current):
        self.time, self.current = float(time), float(current)
        self.update()

    def mouseMoveEvent(self, event):
        hovered = next((name for name, area in self._component_regions().items()
                        if area.contains(event.position())), None)
        if hovered != self._hovered:
            self._hovered = hovered
            self.setCursor(Qt.CursorShape.PointingHandCursor if hovered else Qt.CursorShape.ArrowCursor)
            self.update()
        self.setToolTip(self._component_details(hovered))
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._hovered = None
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.setToolTip("Hover over a component for live values.")
        self.update()
        super().leaveEvent(event)

    def _component_details(self, component):
        if component is None:
            return "Hover over the source, resistor, inductor, or capacitor for live values."
        if self.solver is None:
            return f"{component.title()} — analyze the circuit to see live values."
        s, t = self.solver, self.time
        current = s.current(t)
        if component == "source":
            return f"Source E(t)\nE(t) = {s.circuit.source_voltage(t):.5g} V\nt = {t:.4g} s"
        if component == "resistor":
            return (f"Resistor R = {s.R:g} Ω\ni(t) = {current:.5g} A\n"
                    f"v_R(t) = {s.resistor_voltage(t):.5g} V\nP_R(t) = {s.R * current**2:.5g} W")
        if component == "inductor":
            return (f"Inductor L = {s.L:g} H\ni(t) = {current:.5g} A\n"
                    f"v_L(t) = {s.inductor_voltage(t):.5g} V\n"
                    f"W_L(t) = {0.5 * s.L * current**2:.5g} J")
        charge = s.charge(t)
        voltage = s.capacitor_voltage(t)
        return (f"Capacitor C = {s.C:g} F\nq(t) = {charge:.5g} C\n"
                f"v_C(t) = {voltage:.5g} V\nW_C(t) = {0.5 * s.C * voltage**2:.5g} J")

    def _loop_point(self, fraction):
        left, right, top, bottom, *_ = self._geometry()
        path = [(left + 20, top), (right - 10, top), (right, bottom - 5),
                (left, bottom), (left, top + 20), (left + 20, top)]
        lengths = [math.dist(a, b) for a, b in zip(path, path[1:])]
        distance = (fraction % 1.0) * sum(lengths)
        for a, b, length in zip(path, path[1:], lengths):
            if distance <= length:
                ratio = distance / max(length, 1e-9)
                return a[0] + (b[0] - a[0]) * ratio, a[1] + (b[1] - a[1]) * ratio
            distance -= length
        return path[0]

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#f8fafc"))
        painter.setPen(QPen(QColor("#e2e8f0"), 1))
        painter.setBrush(QColor("white"))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 10, 10)
        left, right, top, bottom, mid, rx1, rx2, coil_top, coil_bottom, cx = self._geometry()
        regions = self._component_regions()
        if self._hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#eff6ff"))
            painter.drawRoundedRect(regions[self._hovered].adjusted(-4, -3, 4, 3), 8, 8)

        wire = QColor("#2553a4")
        part = QColor("#334155")
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(wire, 2.6, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        # Loop wires with gaps where the four circuit elements are placed.
        for a, b in [((left, top), (rx1 - 10, top)), ((rx2 + 10, top), (right, top)),
                     ((right, top), (right, coil_top)), ((right, coil_bottom), (right, bottom)),
                     ((right, bottom), (cx + 12, bottom)), ((cx - 12, bottom), (left, bottom)),
                     ((left, bottom), (left, mid + 19)), ((left, mid - 19), (left, top))]:
            painter.drawLine(int(a[0]), int(a[1]), int(b[0]), int(b[1]))

        # AC source with a sine wave inside.
        painter.setPen(QPen(part, 2.2))
        painter.setBrush(QColor("white"))
        painter.drawEllipse(QRectF(left - 19, mid - 19, 38, 38))
        sine = QPainterPath()
        for i in range(33):
            x = left - 10 + i * 20 / 32
            y = mid - 6 * math.sin(i * 2 * math.pi / 32)
            (sine.moveTo if i == 0 else sine.lineTo)(x, y)
        painter.setPen(QPen(QColor("#2563eb"), 1.8))
        painter.drawPath(sine)

        # Standard zig-zag resistor.
        painter.setPen(QPen(part, 2.2, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        points = [(rx1 - 10, top), (rx1, top)]
        for i in range(1, 9):
            points.append((rx1 + (rx2 - rx1) * i / 9, top + (8 if i % 2 else -8)))
        points.extend([(rx2, top), (rx2 + 10, top)])
        for a, b in zip(points, points[1:]):
            painter.drawLine(int(a[0]), int(a[1]), int(b[0]), int(b[1]))

        # Four smooth inductor turns, starting at the wire endpoint so the
        # painter never connects the coil to the canvas origin.
        coil = QPainterPath()
        step = (coil_bottom - coil_top) / 4
        coil.moveTo(right, coil_top)
        for i in range(4):
            y0 = coil_top + i * step
            y1 = y0 + step
            coil.cubicTo(right - 20, y0 + step * 0.25,
                         right - 20, y0 + step * 0.75,
                         right, y1)
        painter.drawPath(coil)
        # Parallel capacitor plates.
        painter.drawLine(int(cx - 12), int(bottom - 12), int(cx - 12), int(bottom + 12))
        painter.drawLine(int(cx + 12), int(bottom - 12), int(cx + 12), int(bottom + 12))

        painter.setPen(QColor("#0f172a"))
        painter.drawText(int(rx1 - 2), int(top - 8), "R")
        painter.drawText(int(right + 8), int((coil_top + coil_bottom) / 2 + 4), "L")
        painter.drawText(int(cx - 4), int(bottom + 23), "C")
        painter.drawText(int(left - 3), int(top - 10), "i(t) →")
        painter.drawText(int(left - 8), int(mid + 34), "E(t)")
        if self.solver:
            s = self.solver
            painter.setPen(QColor("#64748b"))
            painter.drawText(int(rx1 - 8), int(top + 22), f"{s.R:g} Ω")
            painter.drawText(int(right + 8), int(coil_bottom + 17), f"{s.L:g} H")
            painter.drawText(int(cx - 16), int(bottom - 17), f"{s.C:g} F")

        # Moving dots follow the conventional current direction and reverse with its sign.
        if self.solver is not None and abs(self.current) > 1e-8:
            path = [(left + 20, top), (right - 10, top), (right, bottom - 5),
                    (left, bottom), (left, top + 20), (left + 20, top)]
            perimeter = sum(math.dist(a, b) for a, b in zip(path, path[1:]))
            speed = min(150.0, max(35.0, abs(self.current) * 80.0))
            direction = 1 if self.current >= 0 else -1
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#16a36a"))
            for i in range(6):
                phase = self.time * speed * direction / perimeter + i / 6
                x, y = self._loop_point(phase)
                painter.drawEllipse(int(x - 3), int(y - 3), 6, 6)
        painter.end()
