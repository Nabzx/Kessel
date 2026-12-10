import copy
import json

import pytest

from kessel_experimental.calibration import fit,import_log
from kessel_experimental.coverage import scorecards,validate_cell
from kessel_experimental.probe import Probe


def pairs():
    return [dict(id=str(i),partition='train',observed=i,reference=2*i+3,
                 unit='kg',frame='scalar',source_sha256='a'*64) for i in range(8)]


def mapping():
    return dict(version='experimental-log-map-1',source_kind='synthetic_fixture',
        clock=dict(capture_field='capture_ms',receive_field='receive_ms',scale_s=0.001,offset_s=0),
        channels={'carried_kg':dict(field='load',unit='kg',frame='scalar',calibration_id='fixture-only',scale=1,offset=0)})


def test_affine_fit_retains_training_identity_residuals_and_uncertainty():
    result = fit(pairs(),channel='carried_kg',unit='kg',frame='scalar')
    assert result['slope']==2 and result['intercept']==3 and result['residual_rmse']==0
    assert result['slope_standard_error']==0 and not result['field_validation']
    for partition in ('validation','test'):
        rows = pairs(); rows[0]['partition'] = partition
        with pytest.raises(ValueError): fit(rows,channel='carried_kg',unit='kg',frame='scalar')
    rows = pairs(); rows[1]['id'] = rows[0]['id']
    with pytest.raises(ValueError): fit(rows,channel='carried_kg',unit='kg',frame='scalar')
    rows = pairs()
    for row in rows: row['observed'] = 1
    with pytest.raises(ValueError): fit(rows,channel='carried_kg',unit='kg',frame='scalar')


def test_importer_requires_calibration_clocks_units_and_keeps_unvalidated_origin(tmp_path):
    path = tmp_path/'trace.jsonl'
    path.write_text('{"capture_ms":100,"receive_ms":120,"load":12}\n')
    result = import_log(path,mapping(),root=tmp_path)
    assert result['records'][0]['capture_s']==0.1 and not result['field_validation']
    assert not result['authenticated_origin']
    for mutate in ('calibration','clock','unit'):
        config = mapping()
        if mutate=='calibration': config['channels']['carried_kg']['calibration_id']=''
        elif mutate=='clock': del config['clock']['scale_s']
        else: config['channels']['carried_kg']['unit']='tonnes'
        with pytest.raises(ValueError): import_log(path,config,root=tmp_path)
    path.write_text('{"capture_ms":200,"receive_ms":120,"load":12}\n')
    with pytest.raises(ValueError): import_log(path,mapping(),root=tmp_path)


def test_snapshot_replays_actuator_queue_noise_rng_and_physical_test_bed_exactly():
    a=Probe(7)
    for _ in range(20): a.step(0.6)
    b=Probe.restore(json.loads(json.dumps(a.state_dict())))
    for i in range(20): assert a.step(0.5 if i%2 else -0.3)==b.step(0.5 if i%2 else -0.3)
    assert a.state_dict()==b.state_dict()


def test_coverage_rejects_unsupported_cells_and_exposes_unobserved_severity():
    cell=dict(id='grip-mild',family='low_grip',severity='mild',feasibility='unknown',
              perturbations={'friction':dict(value=0.4,unit='1')})
    assert validate_cell(cell)==cell
    bad=copy.deepcopy(cell);bad['perturbations']['friction']['unit']='kg'
    with pytest.raises(ValueError): validate_cell(bad)
    bad=copy.deepcopy(cell);bad['perturbations']['mass']=dict(value=1,unit='kg')
    with pytest.raises(ValueError): validate_cell(bad)
    assert scorecards([], [cell])['missing_cells']==['grip-mild']


def test_scorecards_keep_refusal_stop_timeout_incomplete_and_failed_deliveries_separate():
    cells=[dict(id='one',family='nominal',severity='nominal',feasibility='unknown',perturbations={})]
    base=dict(cell='one',family='nominal',passed=True,delivered_kg=0)
    rows=[dict(base,id='stop',criterion='stop'),dict(base,id='refuse',criterion='accepted_refusal'),
          dict(base,id='timeout',criterion='delivery',truncated=True),
          dict(base,id='unfinished',passed=None),dict(base,id='failure',passed=False)]
    summary=scorecards(rows,cells)['families']['nominal']
    assert summary['outcomes']==dict(stopped=1,refused=1,truncated=1,incomplete=1,failed=1)
    assert summary['accepted_high_error_fraction'] is None
