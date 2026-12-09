"""Strict SI parameter provenance for isolated mechanical experiments."""

from dataclasses import dataclass, fields
import math


def number(value, name="number"):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return value


@dataclass(frozen=True)
class Parameter:
    value: float
    unit: str
    frame: str
    origin: str
    calibration_id: str | None = None

    def __post_init__(self):
        number(self.value)
        if self.unit not in {"kg", "m", "s", "N", "W", "rad", "1", "m/s2"}:
            raise ValueError("unknown SI parameter unit")
        if self.frame not in {"scalar", "body", "world"}:
            raise ValueError("unknown parameter frame")
        if self.origin not in {"engineering_assumption", "calibrated_measurement"}:
            raise ValueError("parameter origin required")
        if self.calibration_id is not None and (
            not isinstance(self.calibration_id, str) or not self.calibration_id.strip()
        ):
            raise ValueError("invalid calibration identity")
        if (self.origin == "calibrated_measurement") != bool(self.calibration_id):
            raise ValueError("measurement requires calibration; assumptions cannot claim it")


@dataclass(frozen=True)
class Machine:
    """Illustrative test-bed constants, never a calibrated machine specification."""

    empty_kg: float = 10500.0
    capacity_kg: float = 3500.0
    gravity_m_s2: float = 9.81
    drive_force_n: float = 22000.0
    drive_power_w: float = 28000.0
    rolling_fraction: float = 0.02
    wheelbase_m: float = 3.4
    track_m: float = 1.5
    empty_cg_height_m: float = 1.0

    def __post_init__(self):
        for field in fields(self):
            value = number(getattr(self, field.name), field.name)
            if value <= 0:
                raise ValueError("machine parameters must be positive")
        if self.rolling_fraction >= 1:
            raise ValueError("rolling fraction must be below one")

    def manifest(self):
        units = {"empty_kg": "kg", "capacity_kg": "kg", "gravity_m_s2": "m/s2",
                 "drive_force_n": "N", "drive_power_w": "W", "rolling_fraction": "1",
                 "wheelbase_m": "m", "track_m": "m", "empty_cg_height_m": "m"}
        return {"version": "experimental-machine-1", "calibrated": False,
                "parameters": {f.name: Parameter(getattr(self, f.name), units[f.name],
                    "body" if f.name.endswith("_m") else "scalar", "engineering_assumption").__dict__
                    for f in fields(self)}}


def payload(value, machine):
    number(value, "payload")
    if not 0 <= value <= machine.capacity_kg:
        raise ValueError("payload outside rated experimental envelope")


def command(value):
    number(value, "command")
    if abs(value) > 1:
        raise ValueError("command outside [-1,1]")
    return value


def positive(value, name):
    if number(value, name) <= 0:
        raise ValueError(f"{name} must be positive")
    return value
