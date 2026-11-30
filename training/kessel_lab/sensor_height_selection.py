"""Select a frozen height variant on validation; do not predict the audit holdout."""
import json

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_training.wm_data import write_archive
from .runtime import ROOT
from .sensor_temporal_model import load
from .sensor_temporal_study import prepared_data
from .sensor_height_variant import HeightVariant, MODES
from .sensor_repair_study import qualify
from .sensor_study import measurements, metric
from .sensor_recording_cohorts import D as COHORT
from .study_tools import Budget, begin, seal, sha, write

MODEL = ROOT/'docs/phase-11/sensor-temporal-evidence/sensor.pt'
BASE = ROOT/'docs/phase-11/sensor-repair-evidence/sensor.pt'
D = ROOT/'docs/phase-11/sensor-height-selection-evidence'


def verify_cohort():
    r = json.loads((COHORT/'report.json').read_text())
    for path,digest in json.loads((COHORT/'files.json').read_text()).items():
        if sha((ROOT/path).read_bytes()) != digest: raise ValueError('cohort artifact changed')
    if not r['complete'] or r['errors'] or r['budget_stop'] or not all(v['passed'] for v in r['coverage'].values()): raise ValueError('complete coverage audit required')
    if any(r['cost']['counts'].values()): raise ValueError('structural audit must not query a model')
    return r


def forecast(variant,prepared,budget):
    parts = {k:[] for k in ('observation','disagreement','input_usable','expected_errors')}
    for start in range(0,len(prepared['base']),512):
        budget.check(); p = variant.predict_prepared({k:v[start:start+512] for k,v in prepared.items()})
        for key in parts: parts[key].append(p[key])
    return {k:np.concatenate(v) for k,v in parts.items()}


def baselines(data,prepared,usable):
    geometric = dict(observation=prepared['base'].copy(),input_usable=usable); geometric['observation'][:,15:40] = prepared['nearest']
    persistence = dict(observation=data['observation'].copy(),input_usable=usable); persistence['observation'][:,13] += .1
    return geometric,persistence


def calibrate(data,meta,pred,geometric,persistence):
    usable = pred['input_usable']; trades = []
    for q in (10,25,50,75,90,100):
        threshold = float(np.percentile(pred['disagreement'][usable],q)); accepted = usable&(pred['disagreement']<=threshold)
        result = qualify(data,meta,pred,accepted,persistence,geometric)
        trades.append(dict(percentile=q,threshold=threshold,accepted=int(accepted.sum()),coverage=result['usable_coverage'],high_error=result['accepted']['high_mean'],result=result))
    passing = [t for t in trades if t['result']['gate_passed']]
    selected = max(passing,key=lambda t:t['accepted'],default=None)
    return dict(tradeoffs=trades,chosen=selected)


def impairment(data,pred):
    x = data['observation']; previous = data['previous_observation']; y = data['next_observation']; errors = measurements(data,pred)
    count = x[:,40:65].sum(axis=1)
    masks = dict(full_visibility=count==25,sparse_visibility=(count>=5)&(count<25),current_unavailable=count<5,
        after_stale=data['history_present']&(previous[:,12]==0)&(x[:,12]==1),
        newly_visible_target_diagnostic=((x[:,40:65]==0)&(y[:,40:65]==1)).any(axis=1),
        loading_target_diagnostic=y[:,8]-x[:,8]>10,unloading_target_diagnostic=y[:,8]-x[:,8]<-10)
    return {name:dict(metric=metric(data,pred,mask),components={k:int((mask&(errors[k]>limit)).sum()) for k,limit in (('position',.05),('speed',.05),('carried',50),('height',.05))}) for name,mask in masks.items()}


def execute():
    configure_cpu(7,threads=1); budget = Budget(180,updates=0,physical_queries=0,policy_queries=0)
    cohort = verify_cohort()
    paths = ['training/kessel_lab/'+n+'.py' for n in ('sensor_height_variant','sensor_height_selection','sensor_temporal_model','sensor_temporal_geometry','sensor_temporal_study','sensor_repair_study','sensor_study')]
    plan = begin(D,'docs/adr/0096-recording-coverage-and-height-comparison.md',paths,dict(kind='frozen-height-selection-v1',cohort_report_sha256=sha((COHORT/'report.json').read_bytes()),
        checkpoint_sha256=sha(MODEL.read_bytes()),base_checkpoint_sha256=sha(BASE.read_bytes()),evaluation_predictions=0,variants=list(MODES)))
    r = dict(plan=plan,complete=False,errors=[],budget_stop=None,runtime_admitted=False,methods={},consumed_diagnosis={})
    try:
        # No fitting or selection uses the audited evaluation observations.
        for split,directory in (('validation',ROOT/'docs/phase-11/sensor-temporal-evidence'),('evaluation',ROOT/'docs/phase-11/sensor-temporal-completion-evidence')):
            with np.load(directory/f'{split}.npz',allow_pickle=False) as a: data={k:a[k] for k in a.files}
            with np.load(directory/f'{split}-temporal.npz',allow_pickle=False) as a: learned={k:a[k] for k in a.files}
            with np.load(directory/f'{split}-geometry_baseline.npz',allow_pickle=False) as a: height=a['observation'][:,15:40]
            geometric={k:v.copy() for k,v in learned.items()}; geometric['observation'][:,15:40]=height
            r['consumed_diagnosis'][split] = {name:impairment(data,pred) for name,pred in (('learned',learned),('geometric',geometric))}
        with np.load(COHORT/'validation.npz',allow_pickle=False) as a: data={k:a[k] for k in a.files}
        meta=cohort['datasets']['validation']['episodes']; model,_=load(MODEL,BASE); prepared,indices=prepared_data(data,model.base,budget)
        write_archive(D/'validation-windows.npz',dict(indices=indices)); candidates=[]
        for mode in MODES:
            pred=forecast(HeightVariant(model,mode),prepared,budget); write_archive(D/f'validation-{mode}.npz',pred)
            geometric,persistence=baselines(data,prepared,pred['input_usable']); result=calibrate(data,meta,pred,geometric,persistence)
            r['methods'][mode]=dict(calibration=result,raw=metric(data,pred),impairment=impairment(data,pred))
            if result['chosen']:
                t=result['chosen']; candidates.append((t['accepted'],-t['high_error'],mode=='geometric',mode,t))
            print('height validation',mode,'raw',r['methods'][mode]['raw']['high_mean'],'selected',None if result['chosen'] is None else result['chosen']['percentile'],flush=True)
        for name,pred in (('geometry_baseline',geometric),('persistence',persistence)): write_archive(D/f'validation-{name}.npz',pred)
        chosen=max(candidates,default=None)
        decision=dict(mode=chosen[3] if chosen else None,threshold=chosen[4]['threshold'] if chosen else None,
            checkpoint_sha256=plan['checkpoint_sha256'],base_checkpoint_sha256=plan['base_checkpoint_sha256'],cohort_report_sha256=plan['cohort_report_sha256'],
            validation_dataset_sha256=cohort['datasets']['validation']['logical_sha256'],evaluation_predictions=0)
        write(D/'selection.json',decision); r['selection']=decision
        budget.check()
        if sum(p.stat().st_size for p in D.rglob('*') if p.is_file())>32*1024**2: raise TimeoutError('artifact_cap')
        r['complete']=True
    except TimeoutError as e:r['budget_stop']=str(e)
    except Exception as e:r['errors'].append(type(e).__name__+': '+str(e))
    r['cost']=budget.report();seal(D,r);print('height selection',r['complete'],r.get('selection'),r['errors'],r['cost'],flush=True)
    if not r['complete'] or r['errors'] or r['budget_stop']:raise SystemExit(1)


if __name__=='__main__':execute()
