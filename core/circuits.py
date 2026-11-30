
from dataclasses import dataclass
import math


@dataclass
class SeriesRLC:
    """
    Circuit parameters for a series RLC circuit.

    Parameters:
        resistance: Resistance in ohms.
        inductance: Inductance in henries (H).
        capacitance: Capacitance in farads (F).
        initial_charge: Initial charge in coulombs (C).
        initial_current: Initial current in amperes (A).
    """

    resistance: float
    inductance: float
    capacitance: float

    initial_charge: float
    initial_current: float
    source_amplitude: float | None = None
    angular_frequency: float | None = None
    source_phase: float = 0.0

    def __post_init__(self):
        # Validate all circuit parameters.
        values = {
            "Resistance": self.resistance,
            "Inductance": self.inductance,
            "Capacitance": self.capacitance,
            "Initial charge": self.initial_charge,
            "Initial current": self.initial_current,
            "Source phase": self.source_phase,
        }
        if self.source_amplitude is not None:
            values["Source amplitude"] = self.source_amplitude
        if self.angular_frequency is not None:
            values["Angular frequency"] = self.angular_frequency

        for name, value in values.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(f"{name} must be a numeric value.")

            if not math.isfinite(value):
                raise ValueError(f"{name} must be finite.")

        # Physical circuit parameters must be positive.
        if self.resistance <= 0:
            raise ValueError("Resistance must be greater than zero.")

        if self.inductance <= 0:
            raise ValueError("Inductance must be greater than zero.")

        if self.capacitance <= 0:
            raise ValueError("Capacitance must be greater than zero.")

        if (self.source_amplitude is None) != (self.angular_frequency is None):
            raise ValueError("Specify both source amplitude and angular frequency, or neither.")
        if self.source_amplitude is not None and self.source_amplitude < 0:
            raise ValueError("Source amplitude must be zero or greater.")
        if self.angular_frequency is not None and self.angular_frequency < 0:
            raise ValueError("Angular frequency must be zero or greater.")

    @property
    def is_driven(self) -> bool:
        return self.source_amplitude is not None

    def source_voltage(self, time: float) -> float:
        """Return E(t) for E(t) = E_m cos(omega t + phase)."""
        if not self.is_driven:
            return 0.0
        return self.source_amplitude * math.cos(self.angular_frequency * time + self.source_phase)
