"""One fixed load mixture; only reused validation selects the empirical threshold."""
import json

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_training.wm_data import logical_hash, write_archive
from .runtime import ROOT
from .sensor_temporal_study import training_data
from .sensor_temporal_model import load as load_temporal
from .sensor_speed_variant import SpeedVariant
from .sensor_load_mixture import prepared_load_data, fit, save, load
from .sensor_height_selection import MODEL, BASE, calibrate, impairment
from .sensor_repair_study import qualify
from .study_tools import Budget, begin, seal, sha, write

D = ROOT/'docs/phase-11/sensor-load-repair-evidence'
VALIDATION = ROOT/'docs/phase-11/sensor-fresh-qualification-evidence'
OLD = ROOT/'docs/phase-11/sensor-repair-evidence'
PROTOCOL = 'docs/adr/0101-bounded-load-mixture-repair.md'


def forecast(model,prepared,budget):
    keys = ('observation','disagreement','input_usable','expected_errors','mixture_weights','load_proposals'); parts = {k:[] for k in keys}
    for start in range(0,len(prepared['features']),512):
        budget.check(); pred = model.predict_prepared({k:v[start:start+512] for k,v in prepared.items()})
        for key in keys: parts[key].append(pred[key])
    return {k:np.concatenate(v) for k,v in parts.items()}


def baselines(data,prepared):
    reference = dict(observation=prepared['reference'],input_usable=prepared['input_usable'],disagreement=prepared['disagreement'],expected_errors=prepared['expected_errors'])
    persistence = dict(observation=data['observation'].copy(),input_usable=prepared['input_usable']); persistence['observation'][:,13] += .1
    return reference,persistence


def load_metrics(target,pred,mask):
    errors = abs(target-pred); selected = errors[mask]
    return dict(rows=int(mask.sum()),mae_kg=float(selected.mean()),above_50kg=int((selected>50).sum()),high_error_fraction=float((selected>50).mean()))


def execute():
    configure_cpu(7,threads=1); budget = Budget(180,updates=2250,physical_queries=0,policy_queries=0)
    inputs = [OLD/n for n in ('train.npz','validation.npz','evaluation.npz','report.json')]+[VALIDATION/n for n in ('prospective.npz','report.json','files.json')]+[MODEL,BASE]
    for path,digest in json.loads((VALIDATION/'files.json').read_bytes()).items():
        if sha((ROOT/path).read_bytes()) != digest: raise ValueError('reused validation artefact changed')
    paths = ['training/kessel_lab/'+n+'.py' for n in ('sensor_load_mixture','sensor_load_study','sensor_temporal_study','sensor_temporal_model','sensor_temporal_geometry',
        'sensor_speed_variant','sensor_height_variant','sensor_height_selection','sensor_repair_model','sensor_model','sensor_repair_study','sensor_study')]
    plan = begin(D,PROTOCOL,paths,dict(kind='bounded-load-mixture-repair-v1',inputs={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in inputs},
        temporal_checkpoint_sha256=sha(MODEL.read_bytes()),base_checkpoint_sha256=sha(BASE.read_bytes()),validation_reused=True,final_forecasts=0,field_recordings=False,artifact_cap_bytes=32*1024**2))
    r = dict(plan=plan,complete=False,errors=[],budget_stop=None,runtime_admitted=False,privileged_inputs=False,datasets={},training={},validation={})
    try:
        data,meta = training_data(); validation_report = json.loads((VALIDATION/'report.json').read_bytes()); vm = validation_report['datasets']['prospective']['episodes']
        if len(meta) != 222 or {e['seed'] for e in meta}&{e['seed'] for e in vm}: raise ValueError('fixed training cohort or validation disjointness differs')
        r['datasets']['train'] = dict(rows=len(data['action']),episodes=meta,logical_sha256=logical_hash(data,meta))
        temporal,_ = load_temporal(MODEL,BASE); frozen = SpeedVariant(temporal,'blend50'); prepared,indices = prepared_load_data(data,frozen,budget)
        write_archive(D/'train-windows.npz',dict(indices=indices)); model,training = fit(prepared,data['next_observation'],data['recording_id'],meta,budget,frozen)
        training.update(training_dataset_sha256=logical_hash(data,meta),temporal_checkpoint_sha256=plan['temporal_checkpoint_sha256'],base_checkpoint_sha256=plan['base_checkpoint_sha256'])
        save(D/'load.pt',model,training); write(D/'training.json',training); model,_ = load(D/'load.pt',MODEL,BASE)
        pred = forecast(model,prepared,budget); write_archive(D/'train-loads.npz',dict(load=pred['observation'][:,8],reference_load=prepared['reference'][:,8],proposals=prepared['proposals'],weights=pred['mixture_weights']))
        for name,mask in (('fitted',data['recording_id']%5!=0),('reserved_training_fold',data['recording_id']%5==0)):
            r['training'][name] = dict(repaired=load_metrics(data['next_observation'][:,8],pred['observation'][:,8],mask),frozen=load_metrics(data['next_observation'][:,8],prepared['reference'][:,8],mask))
        del data,prepared,pred
        with np.load(VALIDATION/'prospective.npz',allow_pickle=False) as a: data = {k:a[k] for k in a.files}
        r['datasets']['validation'] = dict(rows=len(data['action']),episodes=vm,logical_sha256=logical_hash(data,vm))
        prepared,indices = prepared_load_data(data,model.frozen,budget); write_archive(D/'validation-windows.npz',dict(indices=indices))
        pred = forecast(model,prepared,budget); reference,persistence = baselines(data,prepared); calibration = calibrate(data,vm,pred,reference,persistence)
        chosen = calibration['chosen']; threshold = chosen['threshold'] if chosen else None
        decision = dict(chosen='load_mixture' if chosen else None,threshold=threshold,checkpoint_sha256=sha((D/'load.pt').read_bytes()),
            temporal_checkpoint_sha256=plan['temporal_checkpoint_sha256'],base_checkpoint_sha256=plan['base_checkpoint_sha256'],validation_dataset_sha256=logical_hash(data,vm))
        write(D/'selection.json',decision); r['selection'] = decision
        mask = pred['input_usable']&(pred['disagreement']<=threshold) if threshold is not None else np.zeros(len(data['action']),dtype=bool)
        r['validation'] = dict(calibration=calibration,result=qualify(data,vm,pred,mask,persistence,reference),regimes=impairment(data,pred))
        for name,p in (('mixture',pred),('frozen',reference),('persistence',persistence)): write_archive(D/f'validation-{name}.npz',p)
        budget.check()
        if sum(p.stat().st_size for p in D.rglob('*') if p.is_file()) > plan['artifact_cap_bytes']: raise TimeoutError('artifact_cap')
        r['complete'] = True
    except TimeoutError as e: r['budget_stop'] = str(e)
    except Exception as e: r['errors'].append(type(e).__name__+': '+str(e))
    r['cost'] = budget.report(); seal(D,r)
    print('load repair',r['complete'],r.get('selection'),r['errors'],r['cost'],flush=True)
    if not r['complete']: raise SystemExit(1)


if __name__ == '__main__': execute()
