"""Prospective checks of a previously frozen predictor on new sensor recordings."""
import gzip
import json
import zipfile

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_training.wm_data import logical_hash, write_archive
from .runtime import ROOT, FAMILIES
from .sensor_fresh_recordings import D as RECORDS, SELECTION
from .sensor_records import from_episode, parse, pairs
from .sensor_recording_cohorts import available_frames, row_hash
from .sensor_height_selection import MODEL, BASE, forecast, baselines, impairment
from .sensor_speed_variant import SpeedVariant, prepared_speed_data
from .sensor_temporal_model import load
from .sensor_repair_study import qualify
from .study_tools import Budget, begin, seal, sha, write

D = ROOT/'docs/phase-11/sensor-fresh-qualification-evidence'


def acquisition():
    for name,digest in json.loads((RECORDS/'files.json').read_bytes()).items():
        if sha((ROOT/name).read_bytes()) != digest: raise ValueError('acquisition artefact changed')
    r = json.loads((RECORDS/'report.json').read_bytes())
    if not r['complete'] or r['errors'] or r['budget_stop'] or not r['audit_verified'] or len(r['cases']) != 26:
        raise ValueError('complete audited acquisition required')
    if r['parent_wall_s']+r['plan']['preceding_wall_s'] > 180 or r['cost']['counts']['environment'] > 16000:
        raise ValueError('acquisition exceeds authorised caps')
    if sha(SELECTION.read_bytes()) != r['plan']['selection_sha256']: raise ValueError('selection changed after acquisition')
    for name,digest in r['plan']['files'].items():
        if sha((ROOT/name).read_bytes()) != digest: raise ValueError('acquisition source changed')
    return r


def convert(r, budget):
    results = {}; recordings = []; seen = set(); family_hashes = {f:set() for f in FAMILIES}
    with zipfile.ZipFile(RECORDS/'traces.zip') as source, zipfile.ZipFile(D/'recordings.zip','w',compression=zipfile.ZIP_STORED) as out:
        for split in ('prospective','evaluation'):
            converted = []
            for c in r['cases']:
                if c['split'] != split: continue
                budget.check(); raw = source.read(c['trace'])
                if sha(raw) != c['sha256']: raise ValueError('trace hash changed')
                original = json.loads(gzip.decompress(raw)); episode,missing = available_frames(original)
                if original['scenario']['family'] != c['family'] or original['scenario']['seed'] != c['seed'] or original['pattern'] is not None:
                    raise ValueError('trace identity differs')
                packet = from_episode(episode,archive=str((RECORDS/'traces.zip').relative_to(ROOT)),member=c['trace'],source_sha256=c['sha256'])
                h,rows,stats = parse(packet)
                if h['recording_id'] in seen: raise ValueError('recording ID overlap')
                seen.add(h['recording_id']); converted.append((h,rows)); name = split+'-'+h['recording_id']+'.jsonl.gz'; out.writestr(name,packet)
                recordings.append(dict(split=split,member=name,sha256=sha(packet),header=h,stats=stats,
                    omitted_missing_terminal_observations=missing,omitted_partial_terminal_snapshots=len(episode['frames'])-len(rows)))
            data,meta,skipped = pairs(converted)
            usable = (data['observation'][:,12]==1)&(data['observation'][:,11]<=.2+1e-9)&(data['observation'][:,40:65].sum(axis=1)>=5)
            coverage = []
            for family in FAMILIES:
                es = [e for e in meta if e['family']==family]; ids = {e['id'] for e in es}; count = 0
                if len(es) != 1: raise ValueError('one recording per family and split required')
                for i in range(len(data['action'])):
                    if not usable[i] or data['recording_id'][i] not in ids: continue
                    digest = row_hash(data['observation'][i],data['action'][i],data['next_observation'][i])
                    if digest in family_hashes[family]: raise ValueError('duplicated usable pair within family or across splits')
                    family_hashes[family].add(digest); count += 1
                passed = count==0 if family=='range_dropout' else count >= (60 if family=='blocked' else 20)
                coverage.append(dict(family=family,usable_rows=count,unique_usable_rows=count,bases=[es[0]['seed']],passed=passed))
            results[split] = dict(data=data,metadata=meta,skipped=skipped,coverage=coverage)
    return results,recordings


def execute():
    configure_cpu(7,threads=1); budget = Budget(180,updates=0,physical_queries=0,policy_queries=0)
    raw = acquisition(); selection = raw['plan']['selection']
    if sha(MODEL.read_bytes()) != selection['checkpoint_sha256'] or sha(BASE.read_bytes()) != selection['base_checkpoint_sha256']:
        raise ValueError('predictor weights differ from frozen selection')
    names = ['training/kessel_lab/'+n+'.py' for n in ('sensor_fresh_qualification','sensor_fresh_recordings','sensor_records','observations','sensor_recording_cohorts',
        'sensor_speed_variant','sensor_height_variant','sensor_height_selection','sensor_temporal_model','sensor_temporal_geometry','sensor_repair_study','sensor_study','sensor_model','sensor_repair_model')]
    names += ['training/kessel_training/wm_data.py','docs/adr/0098-bounded-fresh-sensor-recordings.md','docs/adr/0099-reserved-metadata-comparison-erratum.md']
    plan = begin(D,'docs/adr/0100-zero-query-reservation-declarations.md',names,dict(kind='frozen-fresh-sensor-qualification-v1',
        acquisition_report_sha256=sha((RECORDS/'report.json').read_bytes()), selection=selection,
        selection_sha256=sha(SELECTION.read_bytes()), calibration_queries=0, field_recordings=False, artifact_cap_bytes=32*1024**2))
    r = dict(plan=plan,complete=False,errors=[],budget_stop=None,datasets={},methods={},recordings=[],runtime_admitted=False,
        privileged_inputs=False,selection_before_acquisition=True,historical_failures_superseded=False)
    try:
        datasets,recordings = convert(raw,budget); r['recordings'] = recordings
        # Freeze both strict, structurally checked datasets before any predictor query.
        for split,item in datasets.items():
            data = item['data']; meta = item['metadata']; write_archive(D/f'{split}.npz',data)
            r['datasets'][split] = dict(rows=len(data['action']),episodes=meta,skipped_intervals=item['skipped'],
                logical_sha256=logical_hash(data,meta),coverage=item['coverage'])
        write(D/'datasets.json',r['datasets'])
        if not all(c['passed'] for v in r['datasets'].values() for c in v['coverage']): raise ValueError('fixed fresh cohort lacks usable coverage')
        model,_ = load(MODEL,BASE); variant = SpeedVariant(model,selection['mode'])
        for split,item in datasets.items():
            data = item['data']; meta = item['metadata']; prepared,indices = prepared_speed_data(data,model.base,budget)
            write_archive(D/f'{split}-windows.npz',dict(indices=indices))
            pred = forecast(variant,prepared,budget); geometric,persistence = baselines(data,prepared,pred['input_usable'])
            for name,p in (('blend50',pred),('geometry_baseline',geometric),('persistence',persistence)): write_archive(D/f'{split}-{name}.npz',p)
            accepted = pred['input_usable']&(pred['disagreement']<=selection['threshold'])
            result = qualify(data,meta,pred,accepted,persistence,geometric); result['all_regimes'] = impairment(data,pred)
            r['methods'][split] = result
            print('fresh sensor score',split,'accepted',result['accepted']['rows'],'high',result['accepted']['high_mean'],'gate',result['gate_passed'],flush=True)
        r['gate_passed'] = all(m['gate_passed'] for m in r['methods'].values())
        r['supported_families'] = [f['family'] for f in r['methods']['evaluation']['families'] if f['supported']] if r['gate_passed'] else []
        budget.check()
        if sum(p.stat().st_size for p in D.rglob('*') if p.is_file()) > plan['artifact_cap_bytes']: raise TimeoutError('artifact_cap')
        r['complete'] = True
    except TimeoutError as e: r['budget_stop'] = str(e)
    except Exception as e: r['errors'].append(type(e).__name__+': '+str(e))
    r['cost'] = budget.report(); seal(D,r)
    print('fresh qualification',r['complete'],r.get('gate_passed'),r['errors'],r['cost'],flush=True)
    if not r['complete']: raise SystemExit(1)


if __name__ == '__main__': execute()
