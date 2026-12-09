import copy
import hashlib

import pytest

from kessel_experimental.qualification import (paired_bootstrap,validate_plan,
    validate_splits,verify_sources,wilson)
from kessel_experimental.sequences import windows


def partitions():
    return {part:[dict(trajectory_id=part,scenario_id=part,seed=i,
        source_sha256=str(i+1)*64,prior_use='unresolved')]
        for i,part in enumerate(('train','validation','test'))}


def plan(tmp_path):
    source = tmp_path/'source.py'; source.write_text('version = 1\n')
    return dict(schema='experimental-study-1',method='component-test-only',
        sources={'source.py':hashlib.sha256(source.read_bytes()).hexdigest()},
        datasets=partitions(),budget=dict(decisions=100,updates=0,model_rows=0,
            teacher_queries=0,wall_s=2,evidence_bytes=10000,cpu_threads=1),
        hyperparameters={'history':6},metrics=['complete_delivery'],selection_rule='validation only',
        abort_behaviour='stop_and_retain_incomplete_without_replacement',diagnostic_reuse=True)


def test_unknown_is_not_a_verified_unused_partition():
    manifest = partitions()
    with pytest.raises(ValueError,match='verified unused'): validate_splits(manifest)
    assert validate_splits(manifest,diagnostic_reuse=True)['trajectories'] == 3


def test_renaming_and_forged_prior_use_do_not_hide_consumed_sources():
    manifest = partitions()
    manifest['test'][0]['prior_use'] = 'verified_unused'
    sha = manifest['test'][0]['source_sha256']
    with pytest.raises(ValueError,match='renamed consumed'):
        validate_splits(manifest,consumed_sha256=[sha],diagnostic_reuse=True)
    with pytest.raises(ValueError,match='missing independently verified'):
        validate_splits(manifest,diagnostic_reuse=True)


@pytest.mark.parametrize('key',['trajectory_id','scenario_id','seed','source_sha256'])
def test_whole_trajectory_alias_or_seed_overlap_is_rejected(key):
    manifest = partitions()
    manifest['test'][0][key] = manifest['train'][0][key]
    with pytest.raises(ValueError,match='leaks across'):
        validate_splits(manifest,diagnostic_reuse=True)


def test_actual_unused_registry_is_required_for_fresh_test():
    manifest = partitions()
    for rows in manifest.values(): rows[0]['prior_use'] = 'verified_unused'
    verified = [rows[0]['source_sha256'] for rows in manifest.values()]
    assert not validate_splits(manifest,verified_unused_sha256=verified)['diagnostic_reuse']
    with pytest.raises(ValueError): validate_splits(manifest,consumed_sha256=verified,verified_unused_sha256=verified)


def test_plan_requires_exact_sources_and_positive_single_thread_caps(tmp_path):
    p = plan(tmp_path)
    checked = validate_plan(p,tmp_path)
    assert len(checked['plan_sha256']) == 64 and not checked['executable_by_this_validator']
    for key,bad in [('cpu_threads',2),('wall_s',181),('decisions',32769),('wall_s',0),('updates',True)]:
        changed = copy.deepcopy(p); changed['budget'][key] = bad
        with pytest.raises(ValueError): validate_plan(changed,tmp_path)
    changed = copy.deepcopy(p); changed['hyperparameters']['rate'] = float('nan')
    with pytest.raises(ValueError): validate_plan(changed,tmp_path)
    (tmp_path/'source.py').write_text('changed\n')
    with pytest.raises(ValueError,match='hash differs'): validate_plan(p,tmp_path)


def test_source_paths_and_checkpoint_tampering_fail_closed(tmp_path):
    p = plan(tmp_path)
    sha = p['sources']['source.py']
    for name in ('../source.py','/source.py','x\\source.py'):
        with pytest.raises(ValueError): verify_sources({name:sha},tmp_path)
    (tmp_path/'link.py').symlink_to(tmp_path/'source.py')
    with pytest.raises(ValueError): verify_sources({'link.py':sha},tmp_path)


def test_empty_and_small_episode_intervals_remain_honest():
    assert wilson(0,0)['rate'] is None
    assert wilson(0,10)['interval'][0] == pytest.approx(0)
    assert wilson(10,10)['interval'][0] < 1
    assert paired_bootstrap({}, {})['percentile_interval'] is None
    assert paired_bootstrap({'a':1},{'a':2})['percentile_interval'] is None
    with pytest.raises(ValueError): wilson(2,1)
    with pytest.raises(ValueError): paired_bootstrap({'a':1},{'b':1})


def test_paired_bootstrap_is_deterministic_and_uses_pair_differences():
    a = {'episode-a':1,'episode-b':10,'episode-c':100}
    b = {k:v+2 for k,v in a.items()}
    result = paired_bootstrap(a,b,resamples=100)
    assert result == paired_bootstrap(a,b,resamples=100)
    assert result['mean_candidate_minus_reference'] == 2
    assert result['percentile_interval'] == [2,2]
    with pytest.raises(ValueError): paired_bootstrap(a,b,resamples=10001)


def frame(i):
    return {'t_s':i/10,'observation':{'proprio':[i,0,0,1,0,0,0,0,0,0,0,0,1,i/10,0],
        'local_height_m':[[0]*5 for _ in range(5)],'range_valid':[[1]*5 for _ in range(5)]},
        'action':[i/10,0,0,0],'state':['privileged'],'phase':99}


def test_sequences_never_include_future_or_privileged_inputs():
    trace = {'frames':[frame(i) for i in range(8)]}
    result = windows(trace,'a'*64,length=6)
    assert len(result['samples']) == 2 and result['excluded']['warmup'] == 5
    first = result['samples'][0]
    assert set(first['input']) == {'observations','previous_applied_actions','proposed_action'}
    assert first['input']['observations'][-1][0] == 5
    assert first['target']['received_observation'][0] == 6
    assert first['input']['previous_applied_actions'][0] is None
    assert first['input']['previous_applied_actions'][-1] == trace['frames'][4]['action']
    assert first['input']['proposed_action'] == trace['frames'][5]['action']


def test_sequences_withhold_clock_gaps_and_partial_horizons():
    trace = {'frames':[frame(i) for i in range(8)]}
    trace['frames'][-1]['t_s'] = 0.65
    assert windows(trace,'a'*64,length=6)['excluded']['partial_horizon'] == 1
    trace['frames'][2]['t_s'] += 0.01
    assert windows(trace,'a'*64,length=6)['excluded']['clock_gap'] == 2


def test_sequences_do_not_cross_explicit_episode_and_terminal_boundaries():
    trace = {'frames':[frame(i) for i in range(8)]}
    for i,f in enumerate(trace['frames']): f['episode_id'] = 'a' if i<3 else 'b'
    assert not windows(trace,'a'*64,length=6)['samples']
    trace = {'frames':[frame(i) for i in range(8)]}
    trace['frames'][2]['terminated'] = True
    assert not windows(trace,'a'*64,length=6)['samples']
