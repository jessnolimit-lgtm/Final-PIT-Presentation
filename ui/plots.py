"""Detailed Matplotlib plots for response analysis and verification."""

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.ticker import AutoMinorLocator, MaxNLocator


class ResponsePlot(FigureCanvasQTAgg):
    SERIES = {
        "Charge q(t)": ("charge", "Charge $q(t)$ (C)"),
        "Current i(t)": ("current", "Current $i(t)$ (A)"),
        "Current components": ("current", "Current $i(t)$ (A)"),
        "Capacitor voltage": ("capacitor_voltage", "Capacitor voltage $v_C(t)$ (V)"),
        "Inductor voltage": ("inductor_voltage", "Inductor voltage $v_L(t)$ (V)"),
        "Resistor voltage": ("resistor_voltage", "Resistor voltage $v_R(t)$ (V)"),
        "Transient current": ("transient_current", "Transient current $i_h(t)$ (A)"),
        "Steady-state current": ("steady_current", "Steady-state current $i_p(t)$ (A)"),
        "Complete current response": ("current", "Complete current $i(t)$ (A)"),
    }

    COLORS = {
        "complete": "#1769c2",
        "steady": "#d17a00",
        "transient": "#626e7b",
        "reference": "#c43b3a",
    }

    def __init__(self, parent=None):
        self.figure = Figure(figsize=(8, 4), dpi=100, facecolor="white")
        self.axes = self.figure.add_subplot(111)
        super().__init__(self.figure)
        self.setParent(parent)
        self._marker = None
        self._cursor = None
        self._readout = None
        self._data = None
        self._quantity = None
        self._unit = ""
        self._window_span = None
        self._duration = None
        self._follow_window = False

    def draw_response(self, data, quantity: str, frequency=None, view_mode="Full duration"):
        self.axes.clear()
        self._data = data
        self._quantity = quantity
        self._duration = float(data.time[-1])
        _, ylabel = self.SERIES[quantity]
        self._unit = ylabel.rsplit("(", 1)[-1].rstrip(")")

        if quantity == "Current components":
            values = data.current
            self.axes.plot(data.time, data.current, color=self.COLORS["complete"],
                           linewidth=2.0, label="Complete current $i(t)$", zorder=3)
            self.axes.plot(data.time, data.steady_current, color=self.COLORS["steady"],
                           linewidth=1.5, linestyle="--", label="Steady-state $i_p(t)$", zorder=2)
            self.axes.plot(data.time, data.transient_current, color=self.COLORS["transient"],
                           linewidth=1.4, linestyle=":", label="Transient $i_h(t)$", zorder=1)
            title = "Transient, Steady-State, and Complete Current"
        else:
            attribute, ylabel = self.SERIES[quantity]
            values = getattr(data, attribute)
            self.axes.plot(data.time, values, color=self.COLORS["complete"],
                           linewidth=1.9, label=quantity, zorder=3,
                           solid_capstyle="round", antialiased=True)
            title = f"{ylabel.split(' (')[0]} vs Time"

        self.axes.set_title(title, fontsize=12, fontweight="bold", pad=10)
        self.axes.set_xlabel("Time $t$ (s)", labelpad=7)
        self.axes.set_ylabel(ylabel, labelpad=8)
        self.axes.set_facecolor("white")
        self.axes.spines["top"].set_visible(False)
        self.axes.spines["right"].set_visible(False)
        self.axes.spines["left"].set_color("#89919a")
        self.axes.spines["bottom"].set_color("#89919a")
        if view_mode == "Auto detail" and frequency and frequency > 0:
            self._window_span = min(self._duration, 8 * 2 * np.pi / frequency)
            self._follow_window = self._window_span < self._duration
        else:
            self._window_span = self._duration
            self._follow_window = False
        self.axes.set_xlim(float(data.time[0]), float(data.time[0]) + self._window_span)
        self.axes.xaxis.set_major_locator(MaxNLocator(nbins=6, steps=[1, 2, 2.5, 5, 10], min_n_ticks=4))
        self.axes.yaxis.set_major_locator(MaxNLocator(nbins=7, min_n_ticks=4))
        self.axes.xaxis.set_minor_locator(AutoMinorLocator(2))
        self.axes.yaxis.set_minor_locator(AutoMinorLocator(2))
        self.axes.grid(which="major", color="#d5dbe2", linewidth=0.75)
        self.axes.grid(which="minor", color="#edf0f3", linewidth=0.45)
        self.axes.tick_params(axis="both", which="major", labelsize=9, colors="#343a40")
        self.axes.tick_params(axis="both", which="minor", length=2.5, color="#9ba3ad")
        self.axes.margins(x=0.015, y=0.12)
        if np.nanmin(values) <= 0 <= np.nanmax(values):
            self.axes.axhline(0, color="#9299a1", linewidth=0.8, zorder=0)

        peak = float(np.nanmax(np.abs(values)))
        rms = float(np.sqrt(np.nanmean(np.square(values))))
        unit = self._unit
        self.axes.text(
            0.015, 0.975,
            f"Peak (full run): {peak:.4g} {unit}    RMS: {rms:.4g} {unit}    N={len(data.time):,}",
            transform=self.axes.transAxes, va="top", ha="left", fontsize=8.5,
            color="#3d454e", bbox={"boxstyle": "square,pad=0.28", "facecolor": "white",
                                     "edgecolor": "#d7dce1", "alpha": 0.92},
        )
        self.axes.legend(loc="best", frameon=True, framealpha=0.95,
                         edgecolor="#c5cbd3", fontsize=8.5)
        self._cursor = self.axes.axvline(0.0, color="#8c939b", linestyle="--",
                                         linewidth=0.9, alpha=0.8, zorder=4)
        self._marker, = self.axes.plot([], [], "o", color=self.COLORS["reference"],
                                       markeredgecolor="white", markeredgewidth=0.8,
                                       markersize=7, zorder=5)
        self._readout = self.axes.text(
            0.52, 0.975, "", transform=self.axes.transAxes, va="top", ha="center",
            fontsize=8.5, color="#30363d",
            bbox={"boxstyle": "square,pad=0.28", "facecolor": "white",
                  "edgecolor": "#d7dce1", "alpha": 0.92},
        )
        self.figure.subplots_adjust(left=0.12, right=0.98, top=0.89, bottom=0.19)
        self.draw_idle()

    def set_animation_time(self, time: float, y_value: float):
        if self._marker is None:
            return
        self._marker.set_data([time], [y_value])
        if self._follow_window and time > self.axes.get_xlim()[1]:
            right = min(time + 0.15 * self._window_span, self._duration)
            left = max(0.0, right - self._window_span)
            self.axes.set_xlim(left, right)
        if self._cursor is not None:
            self._cursor.set_xdata([time, time])
        if self._readout is not None:
            self._readout.set_text(f"t = {time:.4g} s\ny = {y_value:.5g} {self._unit}")
        self.draw_idle()

    def show_verification(self, data, times, values, quantity="Steady-state current", frequency=None):
        self.draw_response(data, quantity, frequency=frequency, view_mode="Full duration")
        self.axes.scatter(times, values, color=self.COLORS["reference"], marker="x", s=54,
                          linewidths=1.8, label="Hand-calculated points", zorder=6)
        self.axes.legend(loc="best", frameon=True, framealpha=0.95,
                         edgecolor="#c5cbd3", fontsize=8.5)
        self.draw_idle()
