"""Scrollable, typeset mathematical solution panel."""

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtWidgets import QFrame, QScrollArea, QVBoxLayout, QWidget


class EquationView(QWidget):
    """Render equations as mathematics rather than exposing TeX source text."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.figure = Figure(figsize=(8.5, 4), dpi=100, facecolor="white")
        self.axes = self.figure.add_subplot(111)
        self.canvas = FigureCanvasQTAgg(self.figure)
        # Keep equations readable; the scroll area provides horizontal access
        # to exceptionally long expressions instead of shrinking the text.
        self.canvas.setMinimumWidth(780)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidget(self.canvas)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.scroll)
        self.setStyleSheet("background:#fff;")
        self.set_equations([("text", "Enter circuit and source values, then analyze the circuit.")])

    def set_equations(self, items):
        self.axes.clear()
        self.axes.set_axis_off()
        count = max(len(items), 1)
        row_heights = [0.42 if kind == "heading" else 0.52 if kind == "answer" else 0.38
                       for kind, _ in items]
        height = max(2.0, sum(row_heights) + 0.35)
        self.figure.set_size_inches(8.5, height, forward=True)
        self.canvas.setFixedHeight(int(height * self.figure.dpi))
        self.figure.subplots_adjust(left=0.035, right=0.97, top=0.975, bottom=0.025)
        y_top = 0.97
        for (kind, value), row_height in zip(items, row_heights):
            y = y_top - (row_height / height) / 2
            if kind == "heading":
                self.axes.text(0.0, y, value, transform=self.axes.transAxes,
                               fontsize=9.5, fontweight="bold", color="#30343a",
                               va="center", ha="left")
            elif kind == "math":
                self.axes.text(0.005, y, value, transform=self.axes.transAxes,
                               fontsize=11.5, color="#15191e", va="center", ha="left")
            elif kind == "answer":
                self.axes.text(
                    0.02, y, value, transform=self.axes.transAxes,
                    fontsize=12, fontweight="bold", color="#123b68",
                    va="center", ha="left",
                    bbox={"boxstyle": "round,pad=0.42", "facecolor": "#eff6ff",
                          "edgecolor": "#3182ce", "linewidth": 1.5},
                )
            else:
                self.axes.text(0.005, y, value, transform=self.axes.transAxes,
                               fontsize=10, color="#30343a", va="center", ha="left")
            y_top -= row_height / height
        self.canvas.draw_idle()
