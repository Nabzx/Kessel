"""Untouched recorded evaluation of the frozen load-only repair."""
import gzip
import json
import zipfile

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_training.wm_data import logical_hash, write_archive
from .runtime import ROOT, FAMILIES
from .sensor_noise_recordings import D as RECORDS
from .sensor_load_recordings import verify_receipt
from .sensor_noise_study import D as REPAIR, VALIDATION, MODEL, BASE, PROTOCOL
from .sensor_load_study import forecast, baselines
from .sensor_noise_model import load, prepared_noise_data
from .sensor_recording_cohorts import available_frames, row_hash
from .sensor_records import from_episode, parse, pairs
from .sensor_repair_study import qualify
from .sensor_height_selection import impairment
from .study_tools import Budget, begin, seal, sha

D = ROOT/'docs/phase-11/sensor-noise-evaluation-evidence'


def convert(recorded,budget):
    packets = []; cases = []; seen = set()
    with np.load(VALIDATION/'prospective.npz',allow_pickle=False) as a: validation = {k:a[k] for k in a.files}
    validation_meta = json.loads((VALIDATION/'report.json').read_bytes())['datasets']['prospective']['episodes']
    hashes = {f:set() for f in FAMILIES}
    for e in validation_meta:
        for i in range(e['start'],e['stop']): hashes[e['family']].add(row_hash(validation['observation'][i],validation['action'][i],validation['next_observation'][i]))
    with zipfile.ZipFile(RECORDS/'traces.zip') as z, zipfile.ZipFile(D/'recordings.zip','w',compression=zipfile.ZIP_STORED) as out:
        for case in recorded['cases']:
            budget.check(); raw = z.read(case['trace'])
            if sha(raw) != case['sha256']: raise ValueError('final trace hash differs')
            original = json.loads(gzip.decompress(raw)); episode,missing = available_frames(original)
            if episode['scenario']['family'] != case['family'] or episode['scenario']['seed'] != case['seed'] or episode['pattern'] is not None: raise ValueError('recording identity differs')
            packet = from_episode(episode,archive=str((RECORDS/'traces.zip').relative_to(ROOT)),member=case['trace'],source_sha256=case['sha256'])
            h,rows,stats = parse(packet)
            if h['recording_id'] in seen: raise ValueError('duplicate final recording')
            seen.add(h['recording_id']); packets.append((h,rows)); name = h['recording_id']+'.jsonl.gz'; out.writestr(name,packet)
            cases.append(dict(member=name,sha256=sha(packet),header=h,stats=stats,omitted_missing_terminal_observations=missing,omitted_partial_terminal_snapshots=len(episode['frames'])-len(rows)))
    data,meta,skipped = pairs(packets); usable = (data['observation'][:,12]==1)&(data['observation'][:,11]<=.2+1e-9)&(data['observation'][:,40:65].sum(axis=1)>=5); coverage = []
    for family in FAMILIES:
        episodes = [e for e in meta if e['family']==family]
        if len(episodes) != 1: raise ValueError('one final recording per family required')
        e = episodes[0]; count = 0
        for i in range(e['start'],e['stop']):
            if not usable[i]: continue
            digest = row_hash(data['observation'][i],data['action'][i],data['next_observation'][i])
            if digest in hashes[family]: raise ValueError('duplicate usable final pair or validation overlap')
            hashes[family].add(digest); count += 1
        coverage.append(dict(family=family,usable_rows=count,unique_usable_rows=count,bases=[e['seed']],passed=count==0 if family=='range_dropout' else count>=(60 if family=='blocked' else 20)))
    return data,meta,skipped,cases,coverage


def execute():
    configure_cpu(7,threads=1); budget = Budget(180,updates=0,physical_queries=0,policy_queries=0)
    recorded = verify_receipt(RECORDS); repair = verify_receipt(REPAIR); selection = repair['selection']
    if not recorded['audit_verified'] or len(recorded['cases']) != 13 or recorded['parent_wall_s']>180 or recorded['cost']['counts']['environment']>8000:
        raise ValueError('complete capped final acquisition required')
    if recorded['plan']['selection'] != selection or sha((REPAIR/'load.pt').read_bytes()) != selection['checkpoint_sha256']: raise ValueError('frozen selection changed')
    paths = ['training/kessel_lab/'+n+'.py' for n in ('sensor_noise_evaluation','sensor_noise_recordings','sensor_noise_study','sensor_noise_model','sensor_load_study','sensor_load_mixture','sensor_records','sensor_recording_cohorts',
        'sensor_speed_variant','sensor_temporal_model','sensor_temporal_geometry','sensor_height_variant','sensor_height_selection','sensor_model','sensor_repair_model','sensor_repair_study','sensor_study')]
    plan = begin(D,PROTOCOL,paths,dict(kind='untouched-noise-balanced-evaluation-v1',acquisition_report_sha256=sha((RECORDS/'report.json').read_bytes()),
        repair_report_sha256=sha((REPAIR/'report.json').read_bytes()),selection=selection,selection_sha256=sha((REPAIR/'selection.json').read_bytes()),
        calibration_queries=0,field_recordings=False,artifact_cap_bytes=32*1024**2))
    r = dict(plan=plan,complete=False,errors=[],budget_stop=None,runtime_admitted=False,privileged_inputs=False,historical_failures_superseded=False)
    try:
        data,meta,skipped,cases,coverage = convert(recorded,budget); r['recordings'] = cases; r['coverage'] = coverage
        r['dataset'] = dict(rows=len(data['action']),episodes=meta,skipped_intervals=skipped,logical_sha256=logical_hash(data,meta)); write_archive(D/'evaluation.npz',data)
        if not all(v['passed'] for v in coverage): raise ValueError('final usable recording coverage insufficient')
        model,_ = load(REPAIR/'load.pt',MODEL,BASE); prepared,indices = prepared_noise_data(data,model.frozen,budget); write_archive(D/'evaluation-windows.npz',dict(indices=indices))
        pred = forecast(model,prepared,budget); reference,persistence = baselines(data,prepared)
        for name,p in (('mixture',pred),('frozen',reference),('persistence',persistence)): write_archive(D/f'evaluation-{name}.npz',p)
        accepted = pred['input_usable']&(pred['disagreement']<=selection['threshold'])
        r['result'] = qualify(data,meta,pred,accepted,persistence,reference); r['regimes'] = impairment(data,pred)
        r['gate_passed'] = r['result']['gate_passed']; r['supported_families'] = [f['family'] for f in r['result']['families'] if f['supported']] if r['gate_passed'] else []
        r['selection_before_acquisition'] = True; budget.check()
        if sum(p.stat().st_size for p in D.rglob('*') if p.is_file()) > plan['artifact_cap_bytes']: raise TimeoutError('artifact_cap')
        r['complete'] = True
    except TimeoutError as e: r['budget_stop'] = str(e)
    except Exception as e: r['errors'].append(type(e).__name__+': '+str(e))
    r['cost'] = budget.report(); seal(D,r); print('noise final evaluation',r['complete'],r.get('gate_passed'),r.get('result',{}).get('accepted'),r['errors'],r['cost'],flush=True)
    if not r['complete']: raise SystemExit(1)


if __name__ == '__main__': execute()
