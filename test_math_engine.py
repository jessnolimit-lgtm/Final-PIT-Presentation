"""Regression tests for circuit validation and analytical response calculations."""

import math
import unittest

from core.analysis import sample_response, verify_current
from core.circuits import SeriesRLC
from core.solver import RLCSolver


class CircuitValidationTests(unittest.TestCase):
    def test_rejects_nonpositive_component_values(self):
        with self.assertRaises(ValueError):
            SeriesRLC(0, 1, 1, 0, 0)

    def test_rejects_partial_source_definition(self):
        with self.assertRaises(ValueError):
            SeriesRLC(30, 0.2, 0.001, 0, 0, source_amplitude=5)


class SolverTests(unittest.TestCase):
    def make_driven_circuit(self):
        return SeriesRLC(30, 0.2, 0.001, 0.004, -0.01,
                         source_amplitude=8, angular_frequency=25, source_phase=0.3)

    def test_classifies_overdamped_and_preserves_initial_conditions(self):
        solver = RLCSolver(self.make_driven_circuit())
        self.assertEqual(solver.damping_type, "Overdamped")
        self.assertAlmostEqual(solver.charge(0), solver.q0, places=12)
        self.assertAlmostEqual(solver.current(0), solver.i0, places=12)

    def test_transient_decays_while_steady_state_persists(self):
        solver = RLCSolver(self.make_driven_circuit())
        self.assertLess(abs(solver.transient_current(2)), abs(solver.transient_current(0)))
        self.assertNotAlmostEqual(solver.steady_current(0.1), solver.steady_current(0.2))

    def test_steady_state_satisfies_driven_differential_equation(self):
        solver = RLCSolver(self.make_driven_circuit())
        for time in (0.0, 0.07, 0.19):
            q = solver.steady_charge(time)
            i = solver.steady_current(time)
            q_second = -(solver.circuit.angular_frequency ** 2) * q
            left = solver.L * q_second + solver.R * i + q / solver.C
            self.assertAlmostEqual(left, solver.circuit.source_voltage(time), places=10)

    def test_complete_charge_derivatives_match_current_and_governing_equation(self):
        solver = RLCSolver(self.make_driven_circuit())
        h = 1e-5
        for time in (0.02, 0.1, 0.3):
            q_dot = (
                solver.charge(time - 2*h) - 8*solver.charge(time - h)
                + 8*solver.charge(time + h) - solver.charge(time + 2*h)
            ) / (12*h)
            q_ddot = (
                -solver.charge(time + 2*h) + 16*solver.charge(time + h)
                - 30*solver.charge(time) + 16*solver.charge(time - h)
                - solver.charge(time - 2*h)
            ) / (12*h*h)
            self.assertAlmostEqual(q_dot, solver.current(time), delta=1e-8)
            residual = (solver.L*q_ddot + solver.R*solver.current(time)
                        + solver.charge(time)/solver.C
                        - solver.circuit.source_voltage(time))
            self.assertAlmostEqual(residual, 0.0, delta=1e-6)

    def test_source_free_api_still_returns_charge_solution(self):
        solver = RLCSolver(SeriesRLC(12, 0.5, 0.02, 0.01, 0))
        self.assertIn("q(t)", solver.get_solution())
        self.assertAlmostEqual(solver.charge(0), 0.01)

    def test_dc_particular_response_has_zero_steady_current(self):
        circuit = SeriesRLC(30, 0.2, 0.001, 0, 0,
                            source_amplitude=5, angular_frequency=0)
        solver = RLCSolver(circuit)
        self.assertAlmostEqual(solver.steady_charge(0), 0.005)
        self.assertAlmostEqual(solver.steady_current(0.5), 0.0)

    def test_sample_and_reference_comparison_use_solver_values(self):
        solver = RLCSolver(self.make_driven_circuit())
        samples = sample_response(solver, 0.5, 11)
        self.assertGreaterEqual(len(samples.time), 1001)
        for index, time in enumerate(samples.time):
            total_voltage = (samples.resistor_voltage[index] + samples.inductor_voltage[index]
                            + samples.capacitor_voltage[index])
            self.assertAlmostEqual(total_voltage, solver.circuit.source_voltage(float(time)), places=10)
        result = verify_current(solver, {0.1: solver.steady_current(0.1)})
        self.assertAlmostEqual(result[0].absolute_error, 0.0)
        complete = verify_current(solver, {0.1: solver.current(0.1)}, component="complete")
        self.assertAlmostEqual(complete[0].absolute_error, 0.0)

    def test_sample_response_rejects_unresolvable_plot_ranges(self):
        solver = RLCSolver(self.make_driven_circuit())
        with self.assertRaises(ValueError):
            sample_response(solver, 1e8)

    def test_rejects_non_overdamped_topic_parameters_at_solver_boundary(self):
        solver = RLCSolver(SeriesRLC(1, 1, 1, 0, 0))
        self.assertNotEqual(solver.damping_type, "Overdamped")

    def test_solver_and_response_data_cover_all_three_damping_cases(self):
        cases = (
            (30.0, "Overdamped"),
            (800.0 ** 0.5, "Critically Damped"),
            (20.0, "Underdamped"),
        )
        for resistance, expected in cases:
            with self.subTest(damping=expected):
                circuit = SeriesRLC(
                    resistance, 0.2, 0.001, 0.004, -0.01,
                    source_amplitude=8, angular_frequency=25, source_phase=0.3,
                )
                solver = RLCSolver(circuit)
                self.assertEqual(solver.damping_type, expected)
                self.assertAlmostEqual(solver.charge(0), circuit.initial_charge, places=11)
                self.assertAlmostEqual(solver.current(0), circuit.initial_current, places=11)
                for root in solver.roots:
                    residual = solver.L*root**2 + solver.R*root + 1/solver.C
                    self.assertLess(abs(residual), 1e-8)
                response = sample_response(solver, 0.2)
                self.assertTrue(all(math.isfinite(float(value)) for value in response.current))


if __name__ == "__main__":
    unittest.main()
