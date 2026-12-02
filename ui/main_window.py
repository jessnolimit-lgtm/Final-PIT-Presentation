"""Compact engineering desktop workspace for the RLC PIT simulator."""

import cmath
import math

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QFormLayout, QFrame, QGridLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
    QScrollArea, QSplitter, QStackedWidget, QTabBar, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT

from core.analysis import sample_response, verify_current
from core.circuits import SeriesRLC
from core.solver import RLCSolver
from ui.circuit_view import CircuitView
from ui.equation_view import EquationView
from ui.plots import ResponsePlot
from matplotlib import get_data_path
from pathlib import Path


class MainWindow(QMainWindow):
    NAVIGATION = ("Simulator", "Verification", "Theory", "About")
    PLOT_QUANTITIES = tuple(ResponsePlot.SERIES)

    def __init__(self):
        super().__init__()
        self._register_ui_fonts()
        self.setWindowTitle("RLC Circuit Simulator — Differential Equations PIT")
        from PySide6.QtWidgets import QApplication
        screen = QApplication.primaryScreen()
        available = screen.availableGeometry() if screen else None
        if available:
            width = max(700, min(1600, int(available.width() * 0.96)))
            height = max(600, min(980, int(available.height() * 0.94)))
        else:
            width, height = 1400, 850
        self.setMinimumSize(min(1120, width), min(760, height))
        self.resize(width, height)
        self.solver = None
        self.response_data = None
        self.animation_time = 0.0
        self.timer = QTimer(self)
        self.timer.setInterval(30)
        self.timer.timeout.connect(self._advance_animation)
        self._build_menu()
        self._build_workspace()
        self.setStyleSheet("""
            QMainWindow, QWidget { background:#fff; color:#202020; font:10pt 'DejaVu Sans'; }
            QMenuBar, QMenu { background:#f1f1f1; color:#202020; }
            QMenuBar { border-bottom:1px solid #b9bec5; }
            QGroupBox { border:1px solid #b9bec5; margin-top:8px; padding:8px; font-weight:600; }
            QGroupBox::title { subcontrol-origin:margin; left:8px; padding:0 3px; }
            QLineEdit, QComboBox, QTableWidget { border:1px solid #aeb4bc; padding:4px; background:white; }
            QPushButton { padding:5px 12px; border:1px solid #9ea5ad; background:#f1f2f4; }
            QPushButton:hover { background:#e4edf8; }
            QPushButton:checked { background:#d7e8fb; border-color:#1673c9; }
            QTabBar::tab { background:#eceef1; border:1px solid #b9bec5; padding:7px 14px; }
            QTabBar::tab:selected { color:#075eae; background:white; border-bottom:2px solid #1478cf; }
        """)
        self.statusBar().showMessage("Ready — enter your assigned circuit and source values.")

    @staticmethod
    def _register_ui_fonts():
        font_dir = Path(get_data_path()) / "fonts" / "ttf"
        for filename in ("DejaVuSans.ttf", "DejaVuSerif.ttf", "DejaVuSansMono.ttf"):
            QFontDatabase.addApplicationFont(str(font_dir / filename))
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None:
            app.setFont(QFont("DejaVu Sans", 9))

    def _build_menu(self):
        file_menu = self.menuBar().addMenu("File")
        file_menu.addAction("Analyze circuit", self._calculate)
        file_menu.addSeparator()
        file_menu.addAction("Exit", self.close)
        tools = self.menuBar().addMenu("Tools")
        tools.addAction("Verification workspace", lambda: self._show_page(1))
        tools.addAction("Calculate response", self._calculate)
        help_menu = self.menuBar().addMenu("Help")
        help_menu.addAction("Theory", lambda: self._show_page(2))
        help_menu.addAction("About", lambda: self._show_page(3))

    def _build_workspace(self):
        root = QWidget()
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        sidebar = QWidget()
        sidebar.setFixedWidth(180)
        sidebar.setStyleSheet("background:#f1f2f4; border-right:1px solid #b9bec5;")
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(8, 12, 8, 8)
        self.nav_buttons = []
        self.pages = QStackedWidget()
        for index, title in enumerate(self.NAVIGATION):
            button = QPushButton(title)
            button.setCheckable(True)
            button.setStyleSheet("text-align:left; border:0; padding:9px 12px;")
            button.clicked.connect(lambda checked=False, i=index: self._show_page(i))
            side_layout.addWidget(button)
            self.nav_buttons.append(button)
        side_layout.addStretch(1)
        self.pages.addWidget(self._create_simulator_page())
        self.pages.addWidget(self._create_verification_page())
        self.pages.addWidget(self._create_theory_page())
        self.pages.addWidget(self._create_about_page())
        outer.addWidget(sidebar)
        outer.addWidget(self.pages, 1)
        self.setCentralWidget(root)
        self._show_page(0)

    def _create_simulator_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(10, 10, 10, 8)
        layout.setSpacing(7)

        upper = QWidget()
        upper_layout = QHBoxLayout(upper)
        upper_layout.setContentsMargins(0, 0, 0, 0)
        upper_layout.setSpacing(8)
        parameters = QGroupBox("Circuit Parameters")
        # Keep the form readable when the user drags the equation pane wider.
        parameters.setMinimumWidth(410)
        parameters.setMaximumWidth(450)
        parameters_layout = QVBoxLayout(parameters)
        parameters_scroll = QScrollArea(parameters)
        parameters_scroll.setWidgetResizable(True)
        parameters_scroll.setFrameShape(QFrame.Shape.NoFrame)
        parameter_content = QWidget()
        left = QVBoxLayout(parameter_content)
        left.setContentsMargins(0, 0, 0, 0)
        parameters_scroll.setWidget(parameter_content)
        parameters_layout.addWidget(parameters_scroll)
        form = QFormLayout()
        form.setVerticalSpacing(3)
        self.inputs = {}
        fields = (
            ("Resistance (R)", "R", "ohm"),
            ("Inductance (L)", "L", "H"),
            ("Capacitance (C)", "C", "F"),
            ("Initial charge (q₀)", "q0", "C"),
            ("Initial current (i₀)", "i0", "A"),
            ("Source amplitude (Eₘ)", "amplitude", "V"),
            ("Angular frequency (ω)", "omega", "rad/s"),
            ("Source phase (φ)", "phase", "rad"),
        )
        form.addRow("Source waveform", QLabel("E(t) = Eₘ cos(ωt + φ)"))
        for caption, key, unit in fields:
            edit = QLineEdit()
            edit.setMinimumHeight(24)
            edit.setPlaceholderText("Optional: 0" if key == "phase" else "Enter assigned value")
            self.inputs[key] = edit
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.addWidget(edit, 1)
            row_layout.addWidget(QLabel(unit))
            form.addRow(caption, row)
        self.end_time_input = QLineEdit("5")
        self.end_time_input.setMinimumHeight(24)
        form.addRow("Plot duration (s)", self.end_time_input)
        left.addLayout(form)
        analyze = QPushButton("Analyze Circuit")
        analyze.clicked.connect(self._calculate)
        left.addWidget(analyze)

        circuit_group = QGroupBox("Series RLC Circuit")
        circuit_layout = QVBoxLayout(circuit_group)
        circuit_layout.setContentsMargins(6, 8, 6, 6)
        self.circuit_view = CircuitView()
        circuit_layout.addWidget(self.circuit_view)
        left.addWidget(circuit_group)

        animation = QGroupBox("Animation")
        anim_layout = QGridLayout(animation)
        self.play_button = QPushButton("Play")
        self.pause_button = QPushButton("Pause")
        self.reset_button = QPushButton("Reset")
        self.speed_combo = QComboBox()
        self.speed_combo.addItems(("0.5x", "1x", "2x", "5x"))
        self.speed_combo.setCurrentText("1x")
        self.time_label = QLabel("t = — s     i_p(t) = — A")
        self.play_button.clicked.connect(self._play_animation)
        self.pause_button.clicked.connect(self.timer.stop)
        self.reset_button.clicked.connect(self._reset_animation)
        anim_layout.addWidget(self.play_button, 0, 0)
        anim_layout.addWidget(self.pause_button, 0, 1)
        anim_layout.addWidget(self.reset_button, 0, 2)
        anim_layout.addWidget(self.speed_combo, 0, 3)
        anim_layout.addWidget(self.time_label, 1, 0, 1, 4)
        left.addWidget(animation)
        left.addStretch(1)

        math_group = QGroupBox("Mathematical Solution")
        math_layout = QVBoxLayout(math_group)
        self.equation_view = EquationView()
        math_layout.addWidget(self.equation_view)
        vertical_splitter = QSplitter(Qt.Orientation.Vertical)
        upper_splitter = QSplitter(Qt.Orientation.Horizontal)
        upper_splitter.addWidget(parameters)
        upper_splitter.addWidget(math_group)
        upper_splitter.setCollapsible(0, False)
        upper_splitter.setStretchFactor(0, 0)
        upper_splitter.setStretchFactor(1, 1)
        upper_splitter.setSizes([430, 700])
        upper_layout.addWidget(upper_splitter)
        vertical_splitter.addWidget(upper)

        results = QGroupBox("Analysis Results")
        result_layout = QVBoxLayout(results)
        self.plot_tabs = QTabBar()
        self.plot_tabs.setExpanding(False)
        for title in self.PLOT_QUANTITIES:
            self.plot_tabs.addTab(title)
        self.plot_tabs.setCurrentIndex(self.PLOT_QUANTITIES.index("Current components"))
        self.plot_tabs.currentChanged.connect(self._redraw_plot)
        result_layout.addWidget(self.plot_tabs)
        self.plot = ResponsePlot()
        self.plot.setMinimumHeight(250)
        self.plot_toolbar = NavigationToolbar2QT(self.plot, page)
        self.plot_toolbar.addSeparator()
        self.plot_toolbar.addWidget(QLabel("Time span:"))
        self.plot_span_combo = QComboBox()
        self.plot_span_combo.addItems(("Auto detail", "Full duration"))
        self.plot_span_combo.setToolTip(
            "Auto detail shows several source cycles and follows the animation. Full duration shows the entire entered time range."
        )
        self.plot_span_combo.currentTextChanged.connect(self._redraw_plot)
        self.plot_toolbar.addWidget(self.plot_span_combo)
        result_layout.addWidget(self.plot_toolbar)
        result_layout.addWidget(self.plot, 1)
        vertical_splitter.addWidget(results)
        vertical_splitter.setStretchFactor(0, 2)
        vertical_splitter.setStretchFactor(1, 3)
        vertical_splitter.setSizes([390, 560])
        layout.addWidget(vertical_splitter, 1)
        return page

    def _create_verification_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Verification — enter hand-calculated values and compare with generated data"))
        selector = QHBoxLayout()
        selector.addWidget(QLabel("Response to verify:"))
        self.verify_component = QComboBox()
        self.verify_component.addItems((
            "Steady-state current i_p(t)",
            "Transient current i_h(t)",
            "Complete current i(t)",
        ))
        self.verify_component.currentIndexChanged.connect(self._update_verification_headers)
        selector.addWidget(self.verify_component)
        selector.addStretch(1)
        layout.addLayout(selector)
        self.verification_table = QTableWidget(0, 4)
        self.verification_table.setHorizontalHeaderLabels(
            ("Time (s)", "Hand reference i_p (A)", "Program i_p (A)", "Absolute error (A)")
        )
        self.verification_table.horizontalHeader().setStretchLastSection(True)
        self.verification_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.verification_table.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed
        )
        actions = QHBoxLayout()
        add = QPushButton("Add point")
        add.clicked.connect(self._add_verification_row)
        delete = QPushButton("Delete selected")
        delete.setToolTip("Remove the selected verification point row(s).")
        delete.clicked.connect(self._delete_verification_rows)
        compare = QPushButton("Compare and plot")
        compare.clicked.connect(self._verify)
        actions.addWidget(add)
        actions.addWidget(delete)
        actions.addWidget(compare)
        actions.addStretch(1)
        layout.addLayout(actions)
        layout.addWidget(self.verification_table, 1)
        self.verification_plot = ResponsePlot()
        self.verification_toolbar = NavigationToolbar2QT(self.verification_plot, page)
        layout.addWidget(self.verification_toolbar)
        layout.addWidget(self.verification_plot, 2)
        return page

    def _update_verification_headers(self, *_):
        if not hasattr(self, "verification_table"):
            return
        labels = {
            0: ("i_p", "steady-state"),
            1: ("i_h", "transient"),
            2: ("i", "complete"),
        }
        symbol, description = labels[self.verify_component.currentIndex()]
        self.verification_table.setHorizontalHeaderLabels((
            "Time (s)", f"Hand reference {symbol} (A)",
            f"Program {description} {symbol} (A)", "Absolute error (A)"
        ))

    def _create_theory_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        intro = QLabel(
            "Assigned topic: Steady-State Current of an Overdamped Circuit. "
            "The app uses the source model shown below; enter your own group values."
        )
        intro.setWordWrap(True)
        intro.setStyleSheet("padding:12px; font-weight:600;")
        layout.addWidget(intro)
        equations = EquationView()
        equations.set_equations([
            ("heading", "KIRCHHOFF'S VOLTAGE LAW"),
            ("math", r"$L\frac{d^2q}{dt^2}+R\frac{dq}{dt}+\frac{q}{C}=E(t),\qquad i(t)=\frac{dq}{dt}$"),
            ("math", r"$E(t)=E_m\cos(\omega t+\phi)$"),
            ("heading", "CHARACTERISTIC EQUATION AND DAMPING CASES"),
            ("math", r"$Lr^2+Rr+\frac{1}{C}=0,\qquad \Delta=R^2-\frac{4L}{C}$"),
            ("math", r"$\Delta>0:\ \text{overdamped},\quad \Delta=0:\ \text{critical},\quad \Delta<0:\ \text{underdamped}$"),
            ("heading", "SINUSOIDAL PARTICULAR SOLUTION"),
            ("math", r"$Q=\frac{E_m e^{j\phi}}{\frac{1}{C}-L\omega^2+jR\omega}$"),
            ("math", r"$q_p(t)=\operatorname{Re}(Qe^{j\omega t}),\qquad i_p(t)=\operatorname{Re}(j\omega Qe^{j\omega t})$"),
            ("heading", "SOLUTION COMPONENTS"),
            ("math", r"$q(t)=q_h(t)+q_p(t),\qquad i(t)=i_h(t)+i_p(t)$"),
        ])
        layout.addWidget(equations, 1)
        interpretation = QLabel(
            "Overdamped and critically damped transients decay without oscillation; underdamped "
            "transients oscillate with a decaying envelope. For sinusoidal forcing, all three cases "
            "approach the same type of periodic steady-state response after their transients fade. "
            "The assigned PIT topic remains the overdamped steady-state current."
        )
        interpretation.setWordWrap(True)
        interpretation.setStyleSheet("padding:12px;")
        layout.addWidget(interpretation)
        return page

    def _create_about_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        label = QLabel("RLC Circuit Simulator\nDifferential Equations — Final Term PIT\n\nDriven series RLC analytical solver, response plots, animation, and verification.")
        label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        label.setStyleSheet("padding:18px;")
        layout.addWidget(label)
        return page

    def _show_page(self, index):
        self.pages.setCurrentIndex(index)
        for button_index, button in enumerate(self.nav_buttons):
            button.setChecked(button_index == index)

    @staticmethod
    def _number(edit: QLineEdit, name: str, optional=False):
        raw = edit.text().strip()
        if not raw and optional:
            return 0.0
        if not raw:
            raise ValueError(f"{name} is required.")
        try:
            return float(raw)
        except ValueError as error:
            raise ValueError(f"{name} must be numeric.") from error

    def _calculate(self):
        try:
            value = {key: self._number(edit, key, optional=(key == "phase"))
                     for key, edit in self.inputs.items()}
            circuit = SeriesRLC(
                resistance=value["R"], inductance=value["L"], capacitance=value["C"],
                initial_charge=value["q0"], initial_current=value["i0"],
                source_amplitude=value["amplitude"], angular_frequency=value["omega"],
                source_phase=value["phase"],
            )
            solver = RLCSolver(circuit)
            duration = self._number(self.end_time_input, "Plot duration")
            data = sample_response(solver, duration)
            self.solver, self.response_data = solver, data
            self.animation_time = 0.0
            self.circuit_view.set_solution(solver)
            self._update_equations()
            self._redraw_plot()
            self._update_time_display()
            self.statusBar().showMessage(
                f"Analysis complete — {solver.damping_type.lower()} response generated."
            )
        except (ValueError, TypeError, ZeroDivisionError, OverflowError) as error:
            QMessageBox.warning(self, "Cannot analyze circuit", str(error))
            self.statusBar().showMessage("Enter valid circuit, source, and duration values.")

    def _update_equations(self):
        s = self.solver
        c = s.constants
        r1, r2 = s.roots
        omega = s.circuit.angular_frequency
        phase_q = cmath.phase(s._steady_charge_phasor)
        alpha = s.R / (2 * s.L)
        omega_0 = math.sqrt(1 / (s.L * s.C))
        if s.damping_type == "Overdamped":
            q_h = (rf"{c['c1']:.6g}e^{{({r1:.6g})t}}+"
                   rf"{c['c2']:.6g}e^{{({r2:.6g})t}}")
            i_h = (rf"{c['c1']*r1:.6g}e^{{({r1:.6g})t}}+"
                   rf"{c['c2']*r2:.6g}e^{{({r2:.6g})t}}")
            root_expression = rf"r_1={r1:.6g},\quad r_2={r2:.6g}"
            constants = rf"c_1={c['c1']:.6g},\quad c_2={c['c2']:.6g}"
            extra_frequency = ""
        elif s.damping_type == "Critically Damped":
            q_h = rf"e^{{-{alpha:.6g}t}}\left({c['A']:.6g}+{c['B']:.6g}t\right)"
            i_h = rf"e^{{-{alpha:.6g}t}}\left[{c['B']:.6g}-{alpha:.6g}\left({c['A']:.6g}+{c['B']:.6g}t\right)\right]"
            root_expression = rf"r_1=r_2=-\alpha=-{alpha:.6g}"
            constants = rf"A={c['A']:.6g},\quad B={c['B']:.6g}"
            extra_frequency = ""
        else:
            alpha = c["alpha"]
            omega_d = c["omega_d"]
            cos_term = rf"{c['A']:.6g}\cos({omega_d:.6g}t)+{c['B']:.6g}\sin({omega_d:.6g}t)"
            q_h = rf"e^{{-{alpha:.6g}t}}\left({cos_term}\right)"
            i_h = (rf"e^{{-{alpha:.6g}t}}\left[-{alpha:.6g}\left({cos_term}\right)+"
                   rf"{omega_d:.6g}\left(-{c['A']:.6g}\sin({omega_d:.6g}t)+{c['B']:.6g}\cos({omega_d:.6g}t)\right)\right]")
            root_expression = rf"r_{{1,2}}=-\alpha\pm j\omega_d=-{alpha:.6g}\pm j{omega_d:.6g}"
            constants = rf"A={c['A']:.6g},\quad B={c['B']:.6g}"
            extra_frequency = rf",\quad \omega_d={omega_d:.6g}\,\mathrm{{s}}^{{-1}}"
        if omega == 0:
            q_p = rf"{s.steady_charge(0):.6g}"
            i_p = "0"
        else:
            q_p = rf"{abs(s._steady_charge_phasor):.6g}\cos({omega:.6g}t+{phase_q:.6g})"
            i_p = rf"{omega*abs(s._steady_charge_phasor):.6g}\cos({omega:.6g}t+{phase_q+math.pi/2:.6g})"

        delta_relation = {
            "Overdamped": r"\Delta>0",
            "Critically Damped": r"\Delta\approx0",
            "Underdamped": r"\Delta<0",
        }[s.damping_type]
        items = [
            ("heading", "GIVEN"),
            ("math", rf"$R={s.R:.6g}\,\Omega,\quad L={s.L:.6g}\,\mathrm{{H}},\quad C={s.C:.6g}\,\mathrm{{F}}$"),
            ("math", rf"$q_0={s.q0:.6g}\,\mathrm{{C}},\quad i_0={s.i0:.6g}\,\mathrm{{A}}$"),
            ("heading", "GOVERNING DIFFERENTIAL EQUATION — KIRCHHOFF'S VOLTAGE LAW"),
            ("math", r"$L\frac{d^2q}{dt^2}+R\frac{dq}{dt}+\frac{q}{C}=E(t),\qquad i(t)=\frac{dq}{dt}$"),
            ("math", rf"$E(t)={s.circuit.source_amplitude:.6g}\cos({omega:.6g}t+{s.circuit.source_phase:.6g})\,\mathrm{{V}}$"),
            ("heading", "CHARACTERISTIC EQUATION AND DAMPING"),
            ("math", r"$Lr^2+Rr+\frac{1}{C}=0,\qquad \Delta=R^2-\frac{4L}{C}$"),
            ("math", rf"$\Delta={s.discriminant:.9g},\quad {delta_relation}\qquad\Longrightarrow\qquad\text{{{s.damping_type}}}$"),
            ("math", rf"$\alpha=\frac{{R}}{{2L}}={alpha:.6g}\,\mathrm{{s}}^{{-1}},\quad \omega_0=\frac{{1}}{{\sqrt{{LC}}}}={omega_0:.6g}\,\mathrm{{s}}^{{-1}}{extra_frequency}$"),
            ("math", rf"${root_expression}$"),
            ("math", rf"${constants}$"),
            ("heading", "PARTICULAR STEADY-STATE RESPONSE — REQUESTED CURRENT"),
            ("math", rf"$q_p(t)={q_p}$"),
            ("answer", rf"$i_p(t)={i_p}\,\mathrm{{A}}$"),
            ("heading", "HOMOGENEOUS TRANSIENT"),
            ("math", rf"$q_h(t)={q_h}$"),
            ("math", rf"$i_h(t)={i_h}$"),
            ("heading", "COMPLETE RESPONSE: TRANSIENT + STEADY STATE"),
            ("math", rf"$q(t)={q_h}+{q_p}$"),
            ("math", rf"$i(t)={i_h}+{i_p}$"),
            ("math", rf"$q(0)={s.charge(0):.7g}\,\mathrm{{C}}=q_0,\qquad i(0)={s.current(0):.7g}\,\mathrm{{A}}=i_0$"),
        ]
        self.equation_view.set_equations(items)

    def _selected_quantity(self):
        return self.PLOT_QUANTITIES[self.plot_tabs.currentIndex()]

    def _redraw_plot(self, *_):
        if self.response_data is None:
            return
        self.plot.draw_response(
            self.response_data, self._selected_quantity(),
            frequency=self.solver.circuit.angular_frequency,
            view_mode=self.plot_span_combo.currentText(),
        )
        self._update_animation_marker()

    def _play_animation(self):
        if self.solver is None:
            self.statusBar().showMessage("Analyze the circuit before starting the animation.")
            return
        if self.animation_time >= float(self.response_data.time[-1]):
            self.animation_time = 0.0
            self._redraw_plot()
        self.timer.start()

    def _advance_animation(self):
        duration = float(self.response_data.time[-1])
        speed = float(self.speed_combo.currentText().removesuffix("x"))
        self.animation_time = min(duration, self.animation_time + 0.03 * speed * duration / 10.0)
        if self.animation_time >= duration:
            self.timer.stop()
        self._update_time_display()
        self._update_animation_marker()
        self.circuit_view.set_animation_state(
            self.animation_time, self.solver.current(self.animation_time)
        )

    def _update_time_display(self):
        if self.solver is None:
            return
        self.time_label.setText(
            f"t = {self.animation_time:.3f} s     i_p(t) = {self.solver.steady_current(self.animation_time):.6g} A"
        )

    def _selected_value(self):
        name = self._selected_quantity()
        attribute = ResponsePlot.SERIES[name][0]
        if name == "Charge q(t)":
            return self.solver.charge(self.animation_time)
        if name in ("Current i(t)", "Current components", "Complete current response"):
            return self.solver.current(self.animation_time)
        if name == "Transient current":
            return self.solver.transient_current(self.animation_time)
        if name == "Steady-state current":
            return self.solver.steady_current(self.animation_time)
        if name == "Capacitor voltage":
            return self.solver.capacitor_voltage(self.animation_time)
        if name == "Inductor voltage":
            return self.solver.inductor_voltage(self.animation_time)
        if name == "Resistor voltage":
            return self.solver.resistor_voltage(self.animation_time)
        return getattr(self.response_data, attribute)[0]

    def _update_animation_marker(self):
        if self.solver is not None:
            self.plot.set_animation_time(self.animation_time, self._selected_value())

    def _reset_animation(self):
        self.timer.stop()
        self.animation_time = 0.0
        self._redraw_plot()
        self._update_time_display()
        if self.solver is not None:
            self.circuit_view.set_animation_state(0.0, self.solver.current(0.0))

    def _add_verification_row(self):
        row = self.verification_table.rowCount()
        self.verification_table.insertRow(row)
        self.verification_table.setItem(row, 0, QTableWidgetItem(""))
        self.verification_table.setItem(row, 1, QTableWidgetItem(""))

    def _delete_verification_rows(self):
        rows = sorted(
            (index.row() for index in self.verification_table.selectionModel().selectedRows()),
            reverse=True,
        )
        if not rows:
            self.statusBar().showMessage("Select one or more verification rows to delete.")
            return
        for row in rows:
            self.verification_table.removeRow(row)
        self.statusBar().showMessage(f"Deleted {len(rows)} verification point(s).")

    def _verify(self):
        if self.solver is None or self.response_data is None:
            QMessageBox.information(self, "Verification", "Analyze the circuit first.")
            return
        try:
            references = {}
            for row in range(self.verification_table.rowCount()):
                t = self.verification_table.item(row, 0)
                ref = self.verification_table.item(row, 1)
                if t and ref and t.text().strip() and ref.text().strip():
                    references[float(t.text())] = float(ref.text())
            if not references:
                raise ValueError("Add at least one time and hand-calculated current value.")
            component_index = self.verify_component.currentIndex()
            component = ("steady", "transient", "complete")[component_index]
            quantity = ("Steady-state current", "Transient current", "Complete current response")[component_index]
            result = verify_current(self.solver, references, component=component)
            self.verification_table.setRowCount(len(result))
            for row, point in enumerate(result):
                for col, value in enumerate((point.time, point.reference_current,
                                             point.calculated_current, point.absolute_error)):
                    cell = QTableWidgetItem(f"{value:.9g}")
                    if col >= 2:
                        cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    self.verification_table.setItem(row, col, cell)
            self.verification_plot.show_verification(
                self.response_data, [item.time for item in result],
                [item.reference_current for item in result], quantity=quantity,
                frequency=self.solver.circuit.angular_frequency,
            )
            self.statusBar().showMessage(f"Compared {len(result)} hand-calculated {component} current point(s).")
        except (ValueError, TypeError) as error:
            QMessageBox.warning(self, "Verification input", str(error))
