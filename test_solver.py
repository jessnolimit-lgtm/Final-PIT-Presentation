from core.circuits import SeriesRLC
from core.solver import RLCSolver

# Create circuit configuration
circuit = SeriesRLC(
    resistance=12,
    inductance=0.5,
    capacitance=0.02,
    initial_charge=0.01,
    initial_current=0
)

# Initialize mathematical solver
solver = RLCSolver(circuit)

# Display mathematical results
print("SERIES RLC DIFFERENTIAL EQUATION SOLVER")
print("=" * 45)

print(f"Resistance:       {solver.R} ohms")
print(f"Inductance:       {solver.L} H")
print(f"Capacitance:      {solver.C} F")

print("\nCHARACTERISTIC ANALYSIS")
print("-" * 45)

print(f"Discriminant:     {solver.discriminant:.4f}")
print(f"Damping:          {solver.damping_type}")

print("\nCHARACTERISTIC ROOTS")
print("-" * 45)

for index, root in enumerate(solver.roots, start=1):
    print(f"r{index}: {root}")

print("\nINTEGRATION CONSTANTS")
print("-" * 45)

for name, value in solver.constants.items():
    print(f"{name}: {value}")

print("\nGENERAL SOLUTION")
print("-" * 45)

print(solver.get_solution())