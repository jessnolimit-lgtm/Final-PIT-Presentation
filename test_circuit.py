
from core.circuits import SeriesRLC

circuit = SeriesRLC(
    resistance=12,
    inductance=0.5,
    capacitance=0.001,
    initial_charge=0.01,
    initial_current=0
)

print("RLC Circuit Configuration")
print("-------------------------")
print(f"Resistance:      {circuit.resistance} Ω")
print(f"Inductance:      {circuit.inductance} H")
print(f"Capacitance:     {circuit.capacitance} F")
print(f"Initial Charge:  {circuit.initial_charge} C")
print(f"Initial Current: {circuit.initial_current} A")
