"""Time-series generation and independent-value verification helpers."""

from dataclasses import dataclass
import math

import numpy as np

from core.solver import RLCSolver


@dataclass(frozen=True)
class ResponseData:
    time: np.ndarray
    charge: np.ndarray
    current: np.ndarray
    transient_current: np.ndarray
    steady_current: np.ndarray
    capacitor_voltage: np.ndarray
    inductor_voltage: np.ndarray
    resistor_voltage: np.ndarray


@dataclass(frozen=True)
class VerificationPoint:
    time: float
    reference_current: float
    calculated_current: float
    absolute_error: float


def sample_response(solver: RLCSolver, end_time: float, points: int = 1000) -> ResponseData:
    """Sample the analytical response densely enough to resolve the dynamics.

    The grid uses at least 40 samples per fastest characteristic time and 160
    samples per forcing cycle, subject to a practical 100,000-point limit.
    """
    if not math.isfinite(end_time) or end_time <= 0:
        raise ValueError("End time must be a finite value greater than zero.")
    if isinstance(points, bool) or not isinstance(points, int) or points < 2:
        raise ValueError("At least two sample points are required.")
    if points > 100_000:
        raise ValueError("The requested sample count exceeds the 100,000-point limit.")
    fastest_rate = max(abs(root) for root in solver.roots)
    transient_points = math.ceil(end_time * fastest_rate * 40) + 1
    omega = solver.circuit.angular_frequency or 0.0
    cycle_points = math.ceil(end_time * omega * 160 / (2 * math.pi)) + 1 if omega else 2
    points = max(points, transient_points, cycle_points)
    if points > 100_000:
        raise ValueError(
            "These parameters require more than 100,000 samples to resolve the response. "
            "Reduce plot duration or the circuit/source rates."
        )
    time = np.linspace(0.0, end_time, points)
    charge = np.fromiter((solver.charge(float(t)) for t in time), dtype=float, count=points)
    current = np.fromiter((solver.current(float(t)) for t in time), dtype=float, count=points)
    transient = np.fromiter((solver.transient_current(float(t)) for t in time), dtype=float, count=points)
    steady = np.fromiter((solver.steady_current(float(t)) for t in time), dtype=float, count=points)
    capacitor = np.fromiter((solver.capacitor_voltage(float(t)) for t in time), dtype=float, count=points)
    inductor = np.fromiter((solver.inductor_voltage(float(t)) for t in time), dtype=float, count=points)
    resistor = np.fromiter((solver.resistor_voltage(float(t)) for t in time), dtype=float, count=points)
    if not all(np.all(np.isfinite(values)) for values in
               (charge, current, transient, steady, capacitor, inductor, resistor)):
        raise ValueError("The selected parameters produce non-finite response values.")
    return ResponseData(time, charge, current, transient, steady, capacitor, inductor, resistor)


def verify_current(
    solver: RLCSolver,
    references: dict[float, float],
    component: str = "steady",
) -> list[VerificationPoint]:
    """Compare a response component to user-supplied hand-calculated values.

    ``component`` is ``steady`` (the assigned PIT quantity), ``transient``,
    or ``complete``.
    """
    evaluators = {
        "steady": solver.steady_current,
        "transient": solver.transient_current,
        "complete": solver.current,
    }
    if component not in evaluators:
        raise ValueError("Component must be 'steady', 'transient', or 'complete'.")
    rows = []
    for time, reference in sorted(references.items()):
        if not math.isfinite(time) or time < 0:
            raise ValueError("Verification times must be finite and non-negative.")
        if not math.isfinite(reference):
            raise ValueError("Reference currents must be finite.")
        calculated = evaluators[component](time)
        rows.append(VerificationPoint(time, reference, calculated, abs(reference - calculated)))
    return rows
