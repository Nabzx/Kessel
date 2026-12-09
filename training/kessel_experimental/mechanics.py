"""Analytic experimental components; no loader runtime or task controller."""

import math
import random
from dataclasses import dataclass

from .contracts import Machine, command, number, payload, positive


def traction(speed_m_s, drive, load_kg, friction, grade_rad, *, machine=None,
             resistance_n=0.0):
    machine = machine or Machine()
    payload(load_kg, machine)
    number(speed_m_s); command(drive); positive(friction, "friction")
    number(grade_rad); number(resistance_n)
    if abs(grade_rad) >= math.pi/2 or resistance_n < 0:
        raise ValueError("invalid grade or resistance")
    mass = machine.empty_kg+load_kg
    normal = mass*machine.gravity_m_s2*math.cos(grade_rad)
    requested = drive*min(machine.drive_force_n,
                          machine.drive_power_w/max(abs(speed_m_s), 0.5))
    applied = max(-friction*normal, min(friction*normal, requested))
    gravity = mass*machine.gravity_m_s2*math.sin(grade_rad)
    free = applied-gravity
    drag = machine.rolling_fraction*normal+resistance_n
    if abs(speed_m_s) < 1e-12:
        net = math.copysign(max(0.0, abs(free)-drag), free)
    else:
        net = free-math.copysign(drag, speed_m_s)
    return {"acceleration_m_s2": net/mass, "drive_n": applied,
            "requested_n": requested, "normal_n": normal, "gravity_n": gravity,
            "resistance_n": drag, "mass_kg": mass,
            "slip_fraction": max(0, abs(requested)-abs(applied))/max(abs(requested), 1)}


@dataclass
class Actuator:
    """Exact first-order command response. The state is explicitly serialisable."""

    tau_s: float = 0.2
    deadband: float = 0.03
    achieved: float = 0.0

    def __post_init__(self):
        if number(self.tau_s) < 0 or not 0 <= number(self.deadband) < 1:
            raise ValueError("invalid actuator configuration")
        command(self.achieved)

    def step(self, requested, dt_s):
        command(requested); positive(dt_s, "dt")
        target = 0.0 if abs(requested) <= self.deadband else math.copysign(
            (abs(requested)-self.deadband)/(1-self.deadband), requested)
        alpha = 1.0 if self.tau_s == 0 else -math.expm1(-dt_s/self.tau_s)
        self.achieved += alpha*(target-self.achieved)
        return self.achieved


def hydraulic_rates(boom_command, bucket_command, *, boom_max_rad_s=0.25,
                    bucket_max_rad_s=0.5, available_fraction=1.0,
                    boom_torque_nm=12000.0, bucket_torque_nm=9000.0,
                    available_power_w=4000.0):
    command(boom_command); command(bucket_command)
    positive(boom_max_rad_s, "boom rate"); positive(bucket_max_rad_s, "bucket rate")
    positive(boom_torque_nm, "boom torque"); positive(bucket_torque_nm, "bucket torque")
    positive(available_power_w, "power cap")
    if not 0 <= number(available_fraction) <= 1:
        raise ValueError("invalid hydraulic capacity")
    demand = abs(boom_command)+abs(bucket_command)
    power = abs(boom_command)*boom_max_rad_s*boom_torque_nm+abs(bucket_command)*bucket_max_rad_s*bucket_torque_nm
    scale = min(1.0,available_fraction/demand,available_power_w/power) if demand else 1.0
    return {"boom_rad_s": boom_command*boom_max_rad_s*scale,
            "bucket_rad_s": bucket_command*bucket_max_rad_s*scale,
            "requested_fraction": demand, "used_fraction": demand*scale,
            "assumed_mechanical_power_w":power*scale,
            "model": "shared flow and constant joint torque assumptions; not measured hydraulics"}


@dataclass(frozen=True)
class Patch:
    x_min_m: float
    x_max_m: float
    friction: float
    resistance_n: float

    def __post_init__(self):
        for value in self.__dict__.values(): number(value)
        if self.x_min_m >= self.x_max_m or self.friction <= 0 or self.resistance_n < 0:
            raise ValueError("invalid spatial patch")


def spatial_patches(seed, *, count=4, length_m=20.0):
    if type(seed) is not int or type(count) is not int or not 1 <= count <= 100:
        raise ValueError("integer seed and bounded patch count required")
    positive(length_m, "length")
    rng = random.Random(seed)
    return tuple(Patch(i*length_m/count, (i+1)*length_m/count,
                       rng.uniform(0.15, 0.8), rng.uniform(0, 12000)) for i in range(count))


def patch_at(patches, x_m):
    number(x_m)
    hits = [p for p in patches if p.x_min_m <= x_m < p.x_max_m]
    if len(hits) != 1:
        raise ValueError("position must have exactly one patch; no silent extrapolation")
    return hits[0]


def relax_pile(heights, *, cell_m=0.5, repose_rad=0.6, tolerance_m=1e-8, max_sweeps=200):
    """Conservative four-neighbour relaxation, not a granular particle simulator."""
    positive(cell_m, "cell size"); positive(tolerance_m, "tolerance")
    if not 0 < number(repose_rad) < math.pi/2:
        raise ValueError("invalid repose angle")
    if type(max_sweeps) is not int or not 1 <= max_sweeps <= 10000:
        raise ValueError("invalid relaxation cap")
    if not isinstance(heights, (list, tuple)) or not heights or len(heights) > 64:
        raise ValueError("bounded rectangular height grid required")
    rows = [list(row) for row in heights]
    width = len(rows[0])
    if not 1 <= width <= 64 or any(len(row) != width for row in rows):
        raise ValueError("rectangular grid required")
    if any(number(h) < 0 for row in rows for h in row):
        raise ValueError("negative height")
    initial = math.fsum(h for row in rows for h in row)*cell_m**2
    limit = cell_m*math.tan(repose_rad)
    edges = [(i,j,k,l) for i in range(len(rows)) for j in range(width)
             for k,l in ((i+1,j),(i,j+1)) if k < len(rows) and l < width]
    converged = False
    for sweep in range(1, max_sweeps+1):
        for i,j,k,l in edges:
            delta = rows[i][j]-rows[k][l]
            excess = max(0.0, abs(delta)-limit)/2
            flow = math.copysign(excess, delta)
            rows[i][j] -= flow; rows[k][l] += flow
        residual = max((max(0, abs(rows[i][j]-rows[k][l])-limit) for i,j,k,l in edges), default=0)
        if residual <= tolerance_m:
            converged = True
            break
    final = math.fsum(h for row in rows for h in row)*cell_m**2
    return {"heights_m": rows, "sweeps": sweep, "converged": converged,
            "volume_residual_m3": final-initial, "slope_excess_m": residual,
            "boundary": "closed; no material loss"}


def static_stability(load_kg, payload_x_m, payload_y_m, payload_height_m,
                     grade_rad=0.0, cross_slope_rad=0.0, *, machine=None):
    machine = machine or Machine(); payload(load_kg, machine)
    for value in (payload_x_m,payload_y_m,payload_height_m,grade_rad,cross_slope_rad): number(value)
    if payload_height_m < 0 or max(abs(grade_rad),abs(cross_slope_rad)) >= math.pi/2:
        raise ValueError("invalid height or slope")
    mass = machine.empty_kg+load_kg
    z = (machine.empty_kg*machine.empty_cg_height_m+load_kg*payload_height_m)/mass
    x = load_kg*payload_x_m/mass-z*math.tan(grade_rad)
    y = load_kg*payload_y_m/mass-z*math.tan(cross_slope_rad)
    margin = min(machine.wheelbase_m/2-abs(x), machine.track_m/2-abs(y))
    return {"projected_cg_m": [x,y], "minimum_static_margin_m": margin,
            "inside_assumed_support": margin >= 0, "dynamic_stability_supported": False,
            "calibrated": False}


def longitudinal_run(commands, *, dt_s=0.02, decision_s=0.1, tau_s=0.2,
                     load_kg=0.0, friction=0.6, grade_rad=0.0):
    """Bounded analytic probe, semi-implicit Euler, not a full delivery episode."""
    positive(dt_s, "substep"); positive(decision_s, "decision interval")
    commands = list(commands)
    if not 1 <= len(commands) <= 1000:
        raise ValueError("bounded command sequence required")
    steps = math.ceil(decision_s/dt_s)
    if steps*len(commands) > 100000:
        raise ValueError("substep budget exceeded")
    h = decision_s/steps
    actuator = Actuator(tau_s=tau_s, deadband=0)
    x = speed = 0.0
    for requested in commands:
        command(requested)
        for _ in range(steps):
            applied = actuator.step(requested,h)
            force = traction(speed,applied,load_kg,friction,grade_rad)
            next_speed = speed+force["acceleration_m_s2"]*h
            # Resistive drag cannot by itself reverse the direction of travel.
            free = force['drive_n']-force['gravity_n']
            if speed*next_speed < 0 and abs(free) <= force['resistance_n']:
                next_speed = 0.0
            speed = next_speed
            x += speed*h
    return {"x_m": x, "speed_m_s": speed, "actuator": actuator.__dict__,
            "physical_substeps": steps*len(commands), "duration_s": decision_s*len(commands)}
