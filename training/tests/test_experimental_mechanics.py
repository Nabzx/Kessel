"""Analytic properties of the isolated test bed, not machine validation."""

import math
from dataclasses import asdict

import pytest

from kessel_experimental.contracts import Machine, Parameter
from kessel_experimental.mechanics import (Actuator, hydraulic_rates, longitudinal_run,
    patch_at, relax_pile, spatial_patches, static_stability, traction)


def test_parameters_cannot_claim_measurement_without_calibration():
    assert not Machine().manifest()['calibrated']
    assert {v['origin'] for v in Machine().manifest()['parameters'].values()} == {'engineering_assumption'}
    for args in ((1,'kg','scalar','calibrated_measurement',None),
                 (1,'kg','scalar','engineering_assumption','pretend'),
                 (1,'tonnes','scalar','engineering_assumption',None)):
        with pytest.raises(ValueError): Parameter(*args)
    assert Parameter(1,'kg','scalar','calibrated_measurement','local-scale-1').calibration_id


@pytest.mark.parametrize('bad', [float('nan'),float('inf'),True,-1,0])
def test_invalid_machine_constants_are_rejected(bad):
    with pytest.raises(ValueError): Machine(empty_kg=bad)


def test_traction_matches_newtons_law_and_loaded_mass():
    machine = Machine()
    empty = traction(0,1,0,0.6,0)
    expected = machine.drive_force_n/machine.empty_kg-machine.rolling_fraction*machine.gravity_m_s2
    assert empty['acceleration_m_s2'] == pytest.approx(expected)
    assert traction(0,1,3500,0.6,0)['acceleration_m_s2'] < empty['acceleration_m_s2']
    uphill = traction(0,1,0,0.6,0.1)
    assert uphill['acceleration_m_s2'] < empty['acceleration_m_s2']


def test_grip_and_motor_power_are_independent_bounds():
    grip = traction(0,1,0,0.01,0)
    assert abs(grip['drive_n']) == pytest.approx(0.01*grip['normal_n'])
    assert grip['slip_fraction'] > 0
    power = traction(4,1,0,0.6,0)
    assert power['drive_n']*4 == pytest.approx(Machine().drive_power_w)


def test_static_drag_does_not_launch_stationary_machine():
    assert traction(0,0,0,0.6,0)['acceleration_m_s2'] == 0
    assert traction(0,0,0,0.6,0.001)['acceleration_m_s2'] == 0
    assert traction(0,0,0,0.6,0.1)['acceleration_m_s2'] < 0
    assert traction(-1,0,0,0.6,0)['acceleration_m_s2'] > 0
    with pytest.raises(ValueError): traction(0,1,3501,0.6,0)
    with pytest.raises(ValueError): traction(0,1,0,0.6,math.pi/2)


def test_actuator_analytic_response_and_exact_resume():
    actuator = Actuator(tau_s=0.2,deadband=0)
    assert actuator.step(1,0.1) == pytest.approx(1-math.exp(-0.5))
    restored = Actuator(**asdict(actuator))
    for command in (1,-0.2,0):
        assert actuator.step(command,0.1) == restored.step(command,0.1)
    assert Actuator(tau_s=0,deadband=0.1).step(0.05,0.1) == 0
    assert Actuator(tau_s=0,deadband=0).step(-1,0.1) == -1


def test_shared_hydraulics_never_exceed_available_flow():
    rates = hydraulic_rates(1,-1,available_fraction=0.6)
    assert rates['boom_rad_s'] == pytest.approx(0.075)
    assert rates['bucket_rad_s'] == pytest.approx(-0.15)
    assert rates['used_fraction'] == pytest.approx(0.6)
    assert hydraulic_rates(0,0)['used_fraction'] == 0
    assert hydraulic_rates(1,1,available_fraction=0)['boom_rad_s'] == 0
    power_limited = hydraulic_rates(1,1,available_power_w=100)
    assert power_limited['assumed_mechanical_power_w'] == pytest.approx(100)
    assert power_limited['used_fraction'] < 1
    with pytest.raises(ValueError): hydraulic_rates(1,1,available_fraction=1.1)


def test_spatial_patches_have_reproducible_half_open_boundaries():
    patches = spatial_patches(7)
    assert patches == spatial_patches(7) and patches != spatial_patches(8)
    assert patch_at(patches,5) == patches[1]
    with pytest.raises(ValueError): patch_at(patches,20)
    with pytest.raises(ValueError): patch_at((patches[0],patches[0]),1)


def test_relaxation_is_nonnegative_conservative_and_reaches_repose():
    original = [[0,0,0],[0,4,0],[0,0,0]]
    report = relax_pile(original)
    assert report['converged']
    assert abs(report['volume_residual_m3']) < 1e-12
    assert min(map(min,report['heights_m'])) >= 0
    assert report['slope_excess_m'] <= 1e-8
    assert original[1][1] == 4
    capped = relax_pile(original,max_sweeps=1)
    assert not capped['converged'] and capped['sweeps'] == 1
    assert relax_pile([[1]])['converged']
    with pytest.raises(ValueError): relax_pile([[1],[-0.1]])
    with pytest.raises(ValueError): relax_pile([[1],[1,2]])


def test_stability_is_symmetric_and_raised_load_reduces_cross_slope_margin():
    assert static_stability(0,0,0,1)['minimum_static_margin_m'] == Machine().track_m/2
    left = static_stability(3500,0,0,1,cross_slope_rad=0.2)
    right = static_stability(3500,0,0,1,cross_slope_rad=-0.2)
    high = static_stability(3500,0,0,3,cross_slope_rad=0.2)
    assert left['minimum_static_margin_m'] == right['minimum_static_margin_m']
    assert high['minimum_static_margin_m'] < left['minimum_static_margin_m']
    assert not high['calibrated'] and not high['dynamic_stability_supported']


def test_three_step_sizes_converge_on_identical_commands():
    commands = [0.6]*30
    runs = [longitudinal_run(commands,dt_s=dt) for dt in (0.02,0.01,0.005)]
    coarse = abs(runs[0]['x_m']-runs[2]['x_m'])
    medium = abs(runs[1]['x_m']-runs[2]['x_m'])
    assert medium < coarse and coarse < 0.05
    assert runs[0]['duration_s'] == runs[2]['duration_s'] == 3
    assert [v['physical_substeps'] for v in runs] == [150,300,600]
    with pytest.raises(ValueError): longitudinal_run([1]*1000,dt_s=1e-9)
