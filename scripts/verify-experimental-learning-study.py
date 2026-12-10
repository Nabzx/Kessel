"""Verify all new learning outcomes and the failed final gate without replay."""

import gzip
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'training'))
from kessel_experimental.qualification import canonical_digest,verify_sources

OUT=ROOT/'docs/phase-11/experimental-realism/learning-study'


def selection_rank(case):
    return (int(case['success']),case['delivered_kg'],-int(case['collision']),-case['spilled_kg'],
            -case['cycle_s'] if case['success'] else 0)


def verify_case(case):
    path=OUT/case['trace']
    if path.parent!=OUT or hashlib.sha256(path.read_bytes()).hexdigest()!=case['trace_sha256']:
        raise ValueError('case trace identity differs')
    with gzip.GzipFile(path) as stream:raw=stream.read(16*1024**2+1)
    if len(raw)>16*1024**2:raise ValueError('decoded case cap')
    value=json.loads(raw)
    if len(value['frames'])!=case['decisions'] or value['scenario_sha256']!=case['scenario_sha256']:
        raise ValueError('case was shortened or changed')
    if value['reason']!=case['reason'] or value['delivered_kg']!=case['delivered_kg'] or value['success']!=case['success']:
        raise ValueError('case outcome changed')
    if any(abs(v)>1 for f in value['frames'] for v in f['action']):raise ValueError('applied command contract differs')
    for previous,current in zip(value['frames'],value['frames'][1:]):
        if previous['next_state']!=current['state'] or previous['next_observation']!=current['observation']:
            raise ValueError('physical/observation continuity differs')
    return value


def verify():
    plan=json.loads((OUT/'plan.json').read_bytes());r=json.loads((OUT/'report.json').read_bytes())
    verify_sources(plan['sources'],ROOT)
    if r['plan_sha256']!=canonical_digest(plan) or r['complete'] is not True or r['admitted'] is not False:
        raise ValueError('completion/source/admission differs')
    receipt=json.loads((OUT/'receipt-files.json').read_bytes())
    for name,digest in receipt.items():
        if Path(name).name!=name or hashlib.sha256((OUT/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('learning artifact hash differs')
    for key in ('decisions','updates','model_rows','teacher_queries','wall_s','cpu_threads'):
        if r['cost'][key]>plan['budget'][key]:raise ValueError('learning resource cap exceeded')
    if len(r['runs'])!=9 or {(x['arm'],x['seed']) for x in r['runs']}!={(a,s) for a in plan['hyperparameters']['arms'] for s in (7,19,43)}:
        raise ValueError('missing failed arm or training seed')
    selections=json.loads((OUT/'selection.json').read_bytes());all_cases=[]
    for run in r['runs']:
        if len(run['curves'])!=8 or run['training_decisions']!=512:raise ValueError('unequal training allocation')
        expected='final' if selection_rank(run['final_validation'])>selection_rank(run['initial_validation']) else 'initial'
        if run['selected']!=expected:raise ValueError('test influenced checkpoint selection')
        match=next(x for x in selections if (x['arm'],x['seed'])==(run['arm'],run['seed']))
        if match['selected']!=expected:raise ValueError('selection changed after test')
        all_cases.extend([run['initial_validation'],run['final_validation'],run['test']])
    all_cases.extend(r['comparators'])
    for pair in r['assistance']['pairs']:
        if pair['shadow']['scenario_sha256']!=pair['ranked']['scenario_sha256']:raise ValueError('assistance case mismatch')
        for arm in ('shadow','ranked'):
            trace=verify_case(pair[arm]);all_cases.append(pair[arm])
            for frame in trace['frames']:
                forecast=frame['forecast']
                if len(forecast['candidate_actions'])!=5:raise ValueError('unequal candidate allocation')
    if r['assistance']['paired_successes']==0 and (r['assistance']['passed'] or r['assistance']['median_cycle_reduction'] is not None):
        raise ValueError('failed assistance gained a benefit claim')
    qualification=r['qualification'];cases=qualification['cases'];gates=qualification['gates']
    expected={(s,f) for s in plan['hyperparameters']['qualification_seeds'] for f in plan['hyperparameters']['qualification_families']}
    if {(c['seed'],c['family']) for c in cases}!=expected or len(cases)!=4:raise ValueError('final case omitted or replaced')
    reservation=json.loads((OUT.parent/'reservation.json').read_bytes())
    if qualification['reservation_sha256']!=hashlib.sha256((OUT.parent/'reservation.json').read_bytes()).hexdigest():raise ValueError('reservation changed')
    world=json.loads((OUT.parent/'world-study/report.json').read_bytes())
    expected_gates=dict(complete=True,untouched_available_evidence=all(c['seed'] in reservation['reserved'] for c in cases),
        independent_replay=all(c['independent_physical_replay'] for c in cases),
        physics=all(c['max_mass_residual_kg']<=1e-5 for c in cases),
        full_task=all(c['success'] and not c['collision'] for c in cases),
        predictive_validation=world['calibration']['passed'],
        predictive_coverage=all(c['accepted_complete']>=.5*c['measured_predictions'] and c['measured_predictions']>0 for c in cases),
        accepted_error=all(c['accepted_complete']>0 and c['accepted_high_errors']/c['accepted_complete']<=.1 for c in cases))
    if gates!=expected_gates or qualification['passed']!=all(expected_gates.values()) or qualification['admitted'] is not False:
        raise ValueError('failed final method gained admission')
    all_cases.extend(cases)
    for case in all_cases:verify_case(case)
    parent=json.loads((OUT/'parent-status.json').read_bytes())
    if not parent['completed_process'] or parent['returncode']!=0 or parent['parent_wall_s']>parent['deadline_s']:
        raise ValueError('study parent did not complete')
    print('Learning receipts: nine equal-budget arms, validation-only selection, four final cases and failed admission verified')


if __name__=='__main__':verify()
