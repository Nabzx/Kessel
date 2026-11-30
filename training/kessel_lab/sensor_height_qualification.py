"""One held-out evaluation of the committed frozen height candidate and threshold."""
import json

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_training.wm_data import write_archive
from .runtime import ROOT
from .sensor_recording_cohorts import D as COHORT
from .sensor_height_selection import D as SELECTION, MODEL, BASE, verify_cohort, forecast, baselines, impairment
from .sensor_height_variant import HeightVariant, MODES
from .sensor_temporal_model import load
from .sensor_temporal_study import prepared_data
from .sensor_repair_study import qualify
from .sensor_study import metric
from .study_tools import Budget, begin, seal, sha

D = ROOT/'docs/phase-11/sensor-height-qualification-evidence'


def execute():
    configure_cpu(7,threads=1); budget=Budget(180,updates=0,physical_queries=0,policy_queries=0)
    cohort=verify_cohort(); selection_raw=(SELECTION/'selection.json').read_bytes(); decision=json.loads(selection_raw)
    selection_report=json.loads((SELECTION/'report.json').read_text())
    for path,digest in json.loads((SELECTION/'files.json').read_text()).items():
        if sha((ROOT/path).read_bytes())!=digest:raise ValueError('selection artifact changed')
    if not selection_report['complete'] or selection_report['errors'] or selection_report['budget_stop']:raise ValueError('complete selection required')
    if decision['checkpoint_sha256']!=sha(MODEL.read_bytes()) or decision['base_checkpoint_sha256']!=sha(BASE.read_bytes()):raise ValueError('selected weights changed')
    paths=['training/kessel_lab/'+n+'.py' for n in ('sensor_height_qualification','sensor_height_selection','sensor_height_variant','sensor_temporal_model','sensor_temporal_geometry','sensor_temporal_study','sensor_study','sensor_repair_study')]
    plan=begin(D,'docs/adr/0096-recording-coverage-and-height-comparison.md',paths,dict(kind='frozen-height-qualification-v1',
        selection_sha256=sha(selection_raw),selection_report_sha256=sha((SELECTION/'report.json').read_bytes()),cohort_report_sha256=sha((COHORT/'report.json').read_bytes()),
        evaluation_dataset_sha256=cohort['datasets']['evaluation']['logical_sha256'],checkpoint_sha256=sha(MODEL.read_bytes()),base_checkpoint_sha256=sha(BASE.read_bytes()),
        historical_not_globally_fresh=True,field_recordings=False))
    r=dict(plan=plan,complete=False,errors=[],budget_stop=None,selection=decision,methods={},runtime_admitted=False,privileged_inputs=False)
    try:
        (D/'selection.json').write_bytes(selection_raw)
        # The frozen decision is read and persisted before the first evaluation prediction.
        with np.load(COHORT/'evaluation.npz',allow_pickle=False) as a:data={k:a[k] for k in a.files}
        meta=cohort['datasets']['evaluation']['episodes']; model,_=load(MODEL,BASE); prepared,indices=prepared_data(data,model.base,budget)
        write_archive(D/'evaluation-windows.npz',dict(indices=indices)); predicted={}
        impaired_ids=[e['id'] for e in meta if e['family']=='range_impaired']; impaired=np.isin(data['recording_id'],impaired_ids)
        for mode in MODES:
            pred=forecast(HeightVariant(model,mode),prepared,budget); predicted[mode]=pred; write_archive(D/f'evaluation-{mode}.npz',pred)
            geometric,persistence=baselines(data,prepared,pred['input_usable']); threshold=decision['threshold']
            accepted=pred['input_usable']&(pred['disagreement']<=threshold) if threshold is not None else np.zeros(len(data['action']),dtype=bool)
            result=qualify(data,meta,pred,accepted,persistence,geometric)
            result['all_regimes']=impairment(data,pred)
            result['impaired_range']=impairment({k:v[impaired] for k,v in data.items()},{k:v[impaired] for k,v in pred.items()})
            r['methods'][mode]=result
            print('height evaluation',mode,'accepted',result['accepted']['rows'],'high',result['accepted']['high_mean'],'gate',result['gate_passed'],flush=True)
        for name,pred in (('geometry_baseline',geometric),('persistence',persistence)):write_archive(D/f'evaluation-{name}.npz',pred)
        chosen=decision['mode']; selected=predicted[chosen] if chosen else predicted['geometric']; threshold=decision['threshold']
        common=selected['input_usable']&(selected['disagreement']<=threshold) if threshold is not None else np.zeros(len(data['action']),dtype=bool)
        r['common_rows']={mode:metric(data,pred,common) for mode,pred in predicted.items()}
        r['common_rows'].update(geometry_baseline=metric(data,geometric,common),persistence=metric(data,persistence,common))
        r['gate_passed']=bool(chosen and r['methods'][chosen]['gate_passed'])
        r['supported_families']=[f['family'] for f in r['methods'][chosen]['families'] if f['supported']] if r['gate_passed'] else []
        r['selection_before_evaluation']=True;budget.check()
        if sum(p.stat().st_size for p in D.rglob('*') if p.is_file())>32*1024**2:raise TimeoutError('artifact_cap')
        r['complete']=True
    except TimeoutError as e:r['budget_stop']=str(e)
    except Exception as e:r['errors'].append(type(e).__name__+': '+str(e))
    r['cost']=budget.report();seal(D,r);print('height qualification',r['complete'],r.get('gate_passed'),r['errors'],r['cost'],flush=True)
    if not r['complete'] or r['errors'] or r['budget_stop']:raise SystemExit(1)


if __name__=='__main__':execute()
