"""One speed-only repair with reused validation and independently fixed final recordings."""
import gzip
import json
import zipfile

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_training.wm_data import logical_hash,write_archive
from .runtime import ROOT,FAMILIES
from .sensor_recording_cohorts import consumed,available_frames,row_hash,D as COHORT
from .sensor_records import from_episode,parse,pairs
from .sensor_height_selection import MODEL,BASE,forecast,baselines,calibrate,impairment,verify_cohort
from .sensor_speed_variant import SpeedVariant,MODES,prepared_speed_data
from .sensor_temporal_model import load
from .sensor_repair_study import qualify
from .sensor_study import metric
from .study_tools import Budget,begin,seal,sha,write

D=ROOT/'docs/phase-11/sensor-speed-qualification-evidence'


def final_jobs():
    damped=ROOT/'docs/phase-11/damped-reference-evidence';clearance=ROOT/'docs/phase-11/clearance-latched-evidence'
    report=json.loads((damped/'report.json').read_text());jobs=[]
    for c in report['cases']:jobs.append(dict(archive=str((damped/'traces.zip').relative_to(ROOT)),trace=c['trace'],sha256=c['sha256'],family=c['family'],seed=19014,legacy=False))
    report=json.loads((clearance/'report.json').read_text())
    for c in report['cases']:
        if c['source']=='phase_memory-7' and c['kind']=='blocked' and c['seed'] in (19000,19001):
            jobs.append(dict(archive=str((clearance/'traces.zip').relative_to(ROOT)),trace=c['trace'],sha256=c['sha256'],family='blocked',seed=c['seed'],legacy=True,scene=c['scene']))
    if len(jobs)!=15 or {c['seed'] for c in jobs}!={19000,19001,19014}:raise ValueError('fixed final cohort differs')
    return jobs


def final_data(jobs,cohort,budget):
    used_bases,used_traces=consumed();used_bases|={e['seed'] for d in cohort['datasets'].values() for e in d['episodes']}
    used_traces|={c['header']['source_sha256'] for c in cohort['recordings']};recordings=[];records=[];seen=set()
    with zipfile.ZipFile(D/'recordings.zip','w',compression=zipfile.ZIP_STORED) as out:
        for job in jobs:
            budget.check()
            if job['seed'] in used_bases or job['sha256'] in used_traces|seen:raise ValueError('final recordings overlap consumed data')
            seen.add(job['sha256'])
            with zipfile.ZipFile(ROOT/job['archive']) as z:raw=z.read(job['trace'])
            if sha(raw)!=job['sha256']:raise ValueError('final trace changed')
            original=json.loads(gzip.decompress(raw));episode,missing=available_frames(original)
            if job['legacy']:
                if original.get('seed')!=job['seed'] or original.get('kind')!='blocked' or original.get('scene')!=job['scene'] or not job['scene']['obstacles']:raise ValueError('legacy blocked provenance differs')
                episode={**episode,'scenario':dict(seed=job['seed'],family='blocked',scene=job['scene'])}
            if episode['scenario']['seed']!=job['seed'] or episode['scenario']['family']!=job['family']:raise ValueError('final scenario identity differs')
            converted=from_episode(episode,archive=job['archive'],member=job['trace'],source_sha256=job['sha256']);h,rows,stats=parse(converted)
            recordings.append((h,rows));name=h['recording_id']+'.jsonl.gz';out.writestr(name,converted)
            records.append(dict(member=name,sha256=sha(converted),header=h,stats=stats,legacy_identity_from_metadata=job['legacy'],
                omitted_missing_terminal_observations=missing,omitted_partial_terminal_snapshots=len(episode['frames'])-len(rows)))
    data,meta,skipped=pairs(recordings);usable=(data['observation'][:,12]==1)&(data['observation'][:,11]<=.2+1e-9)&(data['observation'][:,40:65].sum(axis=1)>=5)
    rows=[]
    for family in FAMILIES:
        selected=[e for e in meta if e['family']==family];ids={e['id'] for e in selected};hashes=set();count=0
        for i in range(len(data['action'])):
            if not usable[i] or data['recording_id'][i] not in ids:continue
            digest=row_hash(data['observation'][i],data['action'][i],data['next_observation'][i])
            if digest in hashes:raise ValueError('duplicate usable final rows')
            hashes.add(digest);count+=1
        minimum=60 if family=='blocked' else 20;passed=count==0 if family=='range_dropout' else count>=minimum
        rows.append(dict(family=family,usable_rows=count,unique_usable_rows=len(hashes),bases=sorted({e['seed'] for e in selected}),passed=passed))
    if not all(r['passed'] for r in rows):raise ValueError('new final cohort lacks usable coverage')
    return data,meta,skipped,records,rows


def execute():
    configure_cpu(7,threads=1);budget=Budget(180,updates=0,physical_queries=0,policy_queries=0)
    cohort=verify_cohort();jobs=final_jobs();paths=['training/kessel_lab/'+n+'.py' for n in ('sensor_speed_variant','sensor_speed_qualification','sensor_height_variant','sensor_height_selection','sensor_recording_cohorts','sensor_temporal_model','sensor_temporal_geometry','sensor_repair_study','sensor_study','sensor_records')]
    plan=begin(D,'docs/adr/0097-targeted-speed-repair-and-final-recordings.md',paths,dict(kind='speed-only-recorded-qualification-v1',jobs=jobs,
        source_archives={p:sha((ROOT/p).read_bytes()) for p in {j['archive'] for j in jobs}},validation_cohort_report_sha256=sha((COHORT/'report.json').read_bytes()),
        checkpoint_sha256=sha(MODEL.read_bytes()),base_checkpoint_sha256=sha(BASE.read_bytes()),historical_not_globally_fresh=True,field_recordings=False))
    r=dict(plan=plan,complete=False,errors=[],budget_stop=None,validation={},evaluation={},recordings=[],runtime_admitted=False,privileged_inputs=False)
    try:
        model,_=load(MODEL,BASE)
        with np.load(COHORT/'validation.npz',allow_pickle=False) as a:data={k:a[k] for k in a.files}
        meta=cohort['datasets']['validation']['episodes'];prepared,indices=prepared_speed_data(data,model.base,budget)
        write_archive(D/'validation-windows.npz',dict(indices=indices));candidates=[]
        for mode in MODES:
            pred=forecast(SpeedVariant(model,mode),prepared,budget);write_archive(D/f'validation-{mode}.npz',pred)
            geom,persist=baselines(data,prepared,pred['input_usable']);result=calibrate(data,meta,pred,geom,persist)
            r['validation'][mode]=dict(calibration=result,raw=metric(data,pred),impairment=impairment(data,pred))
            if result['chosen']:
                t=result['chosen'];candidates.append((t['accepted'],-t['high_error'],mode=='blend50',mode,t))
            print('speed validation',mode,'raw',r['validation'][mode]['raw']['high_mean'],'chosen',None if result['chosen'] is None else result['chosen']['percentile'],flush=True)
        for n,p in (('geometry_baseline',geom),('persistence',persist)):write_archive(D/f'validation-{n}.npz',p)
        chosen=max(candidates,default=None);decision=dict(mode=chosen[3] if chosen else None,threshold=chosen[4]['threshold'] if chosen else None,
            checkpoint_sha256=plan['checkpoint_sha256'],base_checkpoint_sha256=plan['base_checkpoint_sha256'],validation_dataset_sha256=cohort['datasets']['validation']['logical_sha256'])
        write(D/'selection.json',decision);r['selection']=decision
        data,meta,skipped,records,coverage=final_data(jobs,cohort,budget);r['recordings']=records;r['coverage']=coverage
        r['dataset']=dict(rows=len(data['action']),episodes=meta,skipped_intervals=skipped,logical_sha256=logical_hash(data,meta));write_archive(D/'evaluation.npz',data)
        prepared,indices=prepared_speed_data(data,model.base,budget);write_archive(D/'evaluation-windows.npz',dict(indices=indices))
        for mode in MODES:
            pred=forecast(SpeedVariant(model,mode),prepared,budget);write_archive(D/f'evaluation-{mode}.npz',pred)
            geom,persist=baselines(data,prepared,pred['input_usable']);threshold=decision['threshold'];mask=pred['input_usable']&(pred['disagreement']<=threshold) if threshold is not None else np.zeros(len(data['action']),dtype=bool)
            result=qualify(data,meta,pred,mask,persist,geom);result['all_regimes']=impairment(data,pred)
            r['evaluation'][mode]=result;print('speed evaluation',mode,'accepted',result['accepted']['rows'],'high',result['accepted']['high_mean'],'gate',result['gate_passed'],flush=True)
        for n,p in (('geometry_baseline',geom),('persistence',persist)):write_archive(D/f'evaluation-{n}.npz',p)
        mode=decision['mode'];r['gate_passed']=bool(mode and r['evaluation'][mode]['gate_passed'])
        r['supported_families']=[f['family'] for f in r['evaluation'][mode]['families'] if f['supported']] if r['gate_passed'] else []
        r['selection_before_evaluation']=True;budget.check()
        if sum(p.stat().st_size for p in D.rglob('*') if p.is_file())>32*1024**2:raise TimeoutError('artifact_cap')
        r['complete']=True
    except TimeoutError as e:r['budget_stop']=str(e)
    except Exception as e:r['errors'].append(type(e).__name__+': '+str(e))
    r['cost']=budget.report();seal(D,r);print('speed qualification',r['complete'],r.get('gate_passed'),r['errors'],r['cost'],flush=True)
    if not r['complete'] or r['errors'] or r['budget_stop']:raise SystemExit(1)


if __name__=='__main__':execute()
