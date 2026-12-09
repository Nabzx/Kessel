import copy
import math
from pathlib import Path

import pytest

from kessel_experimental.recordings import mechanical_audit, strict_json
from kessel_experimental.scoring import observation_errors, summary


def observation():
    return {'proprio':[0,0,0,1,0,0,0,0,0,0,0,0,1,0,0],
            'local_height_m':[[0.0]*5 for _ in range(5)],
            'range_valid':[[1]*5 for _ in range(5)]}


def test_mask_and_partial_horizon_never_fabricate_an_error():
    p,t = observation(),observation()
    t['range_valid'] = [[0]*5 for _ in range(5)]
    p['local_height_m'][0][0] = 100
    result = observation_errors(p,t,interval_s=0.1)
    assert result['valid_height_mae_m'] is None and result['target_valid_cells'] == 0
    assert observation_errors(p,t,interval_s=0.04) is None
    with pytest.raises(ValueError): observation_errors(p,t,interval_s=0.2)
    with pytest.raises(ValueError): observation_errors(p,t,interval_s=-0.1)


def test_observation_scoring_uses_valid_target_cells_and_wrapped_heading():
    p,t = observation(),observation()
    p['proprio'][2:4] = [math.sin(math.pi-0.01),math.cos(math.pi-0.01)]
    t['proprio'][2:4] = [math.sin(-math.pi+0.01),math.cos(-math.pi+0.01)]
    t['proprio'][0:2] = [3,4]
    t['range_valid'] = [[0]*5 for _ in range(5)]
    t['range_valid'][1][1] = 1
    p['local_height_m'][0][0] = 100
    p['local_height_m'][1][1] = 0.3
    result = observation_errors(p,t,interval_s=0.1)
    assert result['position_m'] == 5
    assert result['heading_rad'] == pytest.approx(0.02)
    assert result['valid_height_mae_m'] == 0.3
    t['proprio'][11] = 0.3
    assert observation_errors(p,t,interval_s=0.1)['valid_height_mae_m'] is None


@pytest.mark.parametrize('raw',['{"x":1,"x":2}','{"x":NaN}','{"x":1e999}'])
def test_json_rejects_ambiguous_or_nonfinite_records(raw):
    with pytest.raises(ValueError): strict_json(raw)


def test_empty_statistics_remain_unavailable():
    assert summary([])['mean'] is None
    assert summary([1,2,3])['mean'] == 2
    assert summary([None])['count'] == 0


def test_mechanical_audit_exposes_corrupted_mass_and_limits():
    state = [0.0]*102
    state[81],state[82] = 1700,0
    trace = {'frames':[{'state':state}]}
    assert sum(mechanical_audit(trace)['violations'].values()) == 0
    broken = copy.deepcopy(trace)
    broken['frames'][0]['state'][7] = 4000
    broken['frames'][0]['state'][3] = 5
    report = mechanical_audit(broken)
    assert report['violations']['mass_balance'] == 1
    assert report['violations']['capacity_excess'] == 1
    assert report['violations']['speed_envelope'] == 1
    assert report['worst_mass_frame']['frame'] == 0
