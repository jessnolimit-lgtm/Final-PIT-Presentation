"""Analytical response of a series RLC circuit to an optional sinusoidal source."""

import cmath
import math

from core.circuits import SeriesRLC


class RLCSolver:
    """Solve L q'' + R q' + q/C = E(t).

    A driven circuit uses E(t) = E_m cos(omega t + phase).  The steady-state
    solution is obtained from the complex impedance; the homogeneous constants
    are then chosen so the complete solution satisfies q(0) and i(0).
    With no source parameters this retains the original source-free behavior.
    """

    def __init__(self, circuit: SeriesRLC):
        self.circuit = circuit
        self.R, self.L, self.C = circuit.resistance, circuit.inductance, circuit.capacitance
        self.q0, self.i0 = circuit.initial_charge, circuit.initial_current
        self.discriminant = self.R**2 - 4 * self.L / self.C
        self.damping_type = self._classify_damping()
        self.roots = self._calculate_roots()
        self._steady_charge_phasor = self._calculate_steady_phasor()
        self.constants = self._calculate_constants()

    def _classify_damping(self):
        tolerance = 1e-12 * max(self.R**2, abs(4 * self.L / self.C), 1.0)
        if self.discriminant > tolerance:
            return "Overdamped"
        if self.discriminant < -tolerance:
            return "Underdamped"
        return "Critically Damped"

    def _calculate_roots(self):
        delta = self.discriminant
        if self.damping_type == "Overdamped":
            root = math.sqrt(max(delta, 0.0))
        elif self.damping_type == "Underdamped":
            root = cmath.sqrt(delta)
        else:
            root = 0.0
        return ((-self.R + root) / (2 * self.L), (-self.R - root) / (2 * self.L))

    def _calculate_steady_phasor(self):
        if not self.circuit.is_driven or self.circuit.angular_frequency == 0:
            return complex(0.0, 0.0)
        omega = self.circuit.angular_frequency
        voltage = self.circuit.source_amplitude * cmath.exp(1j * self.circuit.source_phase)
        return voltage / (1 / self.C - self.L * omega**2 + 1j * self.R * omega)

    def steady_charge(self, time: float) -> float:
        """Particular/steady-state charge q_p(t), in coulombs."""
        if self.circuit.is_driven and self.circuit.angular_frequency == 0:
            return self.C * self.circuit.source_voltage(time)
        omega = self.circuit.angular_frequency or 0.0
        return (self._steady_charge_phasor * cmath.exp(1j * omega * time)).real

    def steady_current(self, time: float) -> float:
        """Particular/steady-state current i_p(t), in amperes."""
        omega = self.circuit.angular_frequency or 0.0
        if omega == 0:
            return 0.0
        return (1j * omega * self._steady_charge_phasor * cmath.exp(1j * omega * time)).real

    def _calculate_constants(self):
        # Subtract the particular response at t=0 so total initial conditions hold.
        q_h0 = self.q0 - self.steady_charge(0.0)
        i_h0 = self.i0 - self.steady_current(0.0)
        if self.damping_type == "Overdamped":
            r1, r2 = self.roots
            c1 = (i_h0 - r2 * q_h0) / (r1 - r2)
            c2 = (r1 * q_h0 - i_h0) / (r1 - r2)
            return {"c1": c1, "c2": c2}
        alpha = self.R / (2 * self.L)
        if self.damping_type == "Critically Damped":
            return {"A": q_h0, "B": i_h0 + alpha * q_h0}
        omega_d = math.sqrt(max(0.0, 1 / (self.L * self.C) - alpha**2))
        return {"A": q_h0, "B": (i_h0 + alpha * q_h0) / omega_d,
                "alpha": alpha, "omega_d": omega_d}

    def transient_charge(self, time: float) -> float:
        c = self.constants
        if self.damping_type == "Overdamped":
            return c["c1"] * math.exp(self.roots[0] * time) + c["c2"] * math.exp(self.roots[1] * time)
        alpha = self.R / (2 * self.L)
        if self.damping_type == "Critically Damped":
            return math.exp(-alpha * time) * (c["A"] + c["B"] * time)
        return math.exp(-c["alpha"] * time) * (c["A"] * math.cos(c["omega_d"] * time) + c["B"] * math.sin(c["omega_d"] * time))

    def transient_current(self, time: float) -> float:
        c = self.constants
        if self.damping_type == "Overdamped":
            return c["c1"] * self.roots[0] * math.exp(self.roots[0] * time) + c["c2"] * self.roots[1] * math.exp(self.roots[1] * time)
        alpha = self.R / (2 * self.L)
        if self.damping_type == "Critically Damped":
            return math.exp(-alpha * time) * (c["B"] - alpha * (c["A"] + c["B"] * time))
        phase = c["omega_d"] * time
        base = c["A"] * math.cos(phase) + c["B"] * math.sin(phase)
        slope = -c["A"] * c["omega_d"] * math.sin(phase) + c["B"] * c["omega_d"] * math.cos(phase)
        return math.exp(-alpha * time) * (slope - alpha * base)

    def charge(self, time: float) -> float:
        return self.transient_charge(time) + self.steady_charge(time)

    def current(self, time: float) -> float:
        return self.transient_current(time) + self.steady_current(time)

    def inductor_voltage(self, time: float) -> float:
        """Return v_L(t) = L q''(t), in volts, from Kirchhoff's law."""
        return self.circuit.source_voltage(time) - self.R * self.current(time) - self.charge(time) / self.C

    def capacitor_voltage(self, time: float) -> float:
        return self.charge(time) / self.C

    def resistor_voltage(self, time: float) -> float:
        return self.R * self.current(time)

    def get_solution_parts(self):
        """Readable decomposition of homogeneous + particular response."""
        if self.damping_type == "Overdamped":
            c = self.constants
            transient = f"{c['c1']:.6g}e^({self.roots[0]:.6g}t) + {c['c2']:.6g}e^({self.roots[1]:.6g}t)"
        elif self.damping_type == "Critically Damped":
            c = self.constants
            transient = f"e^(-{self.R/(2*self.L):.6g}t)({c['A']:.6g} + {c['B']:.6g}t)"
        else:
            c = self.constants
            transient = f"e^(-{c['alpha']:.6g}t)({c['A']:.6g}cos({c['omega_d']:.6g}t) + {c['B']:.6g}sin({c['omega_d']:.6g}t))"
        particular = self._format_steady_solution()
        return {"homogeneous": f"q_h(t) = {transient}",
                "particular": f"q_p(t) = {particular}",
                "complete": f"q(t) = q_h(t) + q_p(t)"}

    def get_solution(self):
        """Return a concise textual complete-solution expression (legacy API)."""
        parts = self.get_solution_parts()
        if not self.circuit.is_driven:
            return parts["homogeneous"].replace("q_h", "q")
        return f"{parts['homogeneous']} + {parts['particular']}"

    def get_current_solution_parts(self):
        """Return transient, steady-state, and complete current expressions."""
        if self.damping_type == "Overdamped":
            c1, c2 = self.constants["c1"], self.constants["c2"]
            transient = (f"i_h(t) = ({c1:.6g})({self.roots[0]:.6g})e^({self.roots[0]:.6g}t) + "
                         f"({c2:.6g})({self.roots[1]:.6g})e^({self.roots[1]:.6g}t)")
        else:
            transient = "i_h(t) = d q_h(t)/dt; see q_h(t) above"
        steady = f"i_p(t) = {self.get_current_solution()}"
        return {"transient": transient, "steady": steady,
                "complete": f"i(t) = i_h(t) + i_p(t)"}

    def _format_steady_solution(self):
        if not self.circuit.is_driven:
            return "0 (source-free circuit)"
        if self.circuit.angular_frequency == 0:
            return f"{self.C * self.circuit.source_voltage(0):.6g} (constant)"
        qhat = self._steady_charge_phasor
        amplitude, phase = abs(qhat), cmath.phase(qhat)
        return f"{amplitude:.6g} cos({self.circuit.angular_frequency:.6g}t + {phase:.6g})"

    def get_current_solution(self):
        if not self.circuit.is_driven or self.circuit.angular_frequency == 0:
            steady = "0 A"
        else:
            qhat = self._steady_charge_phasor
            amplitude = self.circuit.angular_frequency * abs(qhat)
            phase = cmath.phase(qhat) + math.pi / 2
            steady = f"{amplitude:.6g} cos({self.circuit.angular_frequency:.6g}t + {phase:.6g}) A"
        return steady
