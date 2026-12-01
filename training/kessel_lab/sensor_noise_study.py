"""One fixed noise-balanced repair; reused validation precedes fresh acquisition."""
import json

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_training.wm_data import logical_hash, write_archive
from .runtime import ROOT
from .sensor_temporal_study import training_data
from .sensor_temporal_model import load as load_temporal
from .sensor_speed_variant import SpeedVariant
from .sensor_noise_model import fit, save, load, prepared_noise_data
from .sensor_noise_diagnosis import D as DIAGNOSIS
from .sensor_load_study import VALIDATION, OLD, MODEL, BASE, forecast, baselines, load_metrics
from .sensor_height_selection import calibrate, impairment
from .sensor_repair_study import qualify
from .study_tools import Budget, begin, seal, sha, write

D = ROOT/'docs/phase-11/sensor-noise-repair-evidence'
PROTOCOL = 'docs/adr/0104-noise-balanced-stability-load-repair.md'


def sampling(data):
    # Lazy archive reads whitelist metadata. Physical payload/phase arrays are
    # deliberately never accessed by training or the inference API.
    with np.load(DIAGNOSIS/'train-diagnostics.npz',allow_pickle=False) as a:
        scales = a['noise_scale']; ids = a['recording_id']
    if not np.array_equal(ids,data['recording_id']) or scales.shape!=(len(ids),) or not np.isfinite(scales).all() or (scales<0).any(): raise ValueError('training stratum alignment differs')
    return scales,scales>0


def execute():
    configure_cpu(7,threads=1); budget = Budget(180,updates=2250,physical_queries=0,policy_queries=0)
    inputs = [OLD/n for n in ('train.npz','validation.npz','evaluation.npz','report.json')]+[VALIDATION/n for n in ('prospective.npz','report.json')]+[DIAGNOSIS/'train-diagnostics.npz',DIAGNOSIS/'report.json',MODEL,BASE]
    names = ['training/kessel_lab/'+n+'.py' for n in ('sensor_noise_model','sensor_noise_study','sensor_load_mixture','sensor_load_study','sensor_temporal_study','sensor_temporal_model',
        'sensor_temporal_geometry','sensor_speed_variant','sensor_height_variant','sensor_height_selection','sensor_repair_model','sensor_model','sensor_repair_study','sensor_study')]
    plan = begin(D,PROTOCOL,names,dict(kind='noise-balanced-stability-repair-v1',inputs={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in inputs},
        diagnostic_keys_read=['noise_scale','recording_id'],temporal_checkpoint_sha256=sha(MODEL.read_bytes()),base_checkpoint_sha256=sha(BASE.read_bytes()),
        validation_reused=True,final_forecasts=0,privileged_training_labels=False,artifact_cap_bytes=32*1024**2,field_recordings=False))
    r = dict(plan=plan,complete=False,errors=[],budget_stop=None,runtime_admitted=False,privileged_inputs=False,datasets={},training={},validation={})
    try:
        data,meta = training_data(); vm = json.loads((VALIDATION/'report.json').read_bytes())['datasets']['prospective']['episodes']
        if len(meta)!=222 or {e['seed'] for e in meta}&{e['seed'] for e in vm}: raise ValueError('fixed training/validation identity differs')
        scales,noisy = sampling(data); write_archive(D/'sampling.npz',dict(noise_scale=scales,noisy=noisy,recording_id=data['recording_id']))
        r['datasets']['train'] = dict(rows=len(data['action']),episodes=meta,logical_sha256=logical_hash(data,meta))
        temporal,_ = load_temporal(MODEL,BASE); frozen = SpeedVariant(temporal,'blend50'); prepared,indices = prepared_noise_data(data,frozen,budget)
        write_archive(D/'train-windows.npz',dict(indices=indices)); model,training = fit(prepared,data['next_observation'],data['recording_id'],meta,noisy,budget,frozen)
        training.update(training_dataset_sha256=logical_hash(data,meta),temporal_checkpoint_sha256=plan['temporal_checkpoint_sha256'],base_checkpoint_sha256=plan['base_checkpoint_sha256'])
        save(D/'load.pt',model,training); write(D/'training.json',training); model,_ = load(D/'load.pt',MODEL,BASE)
        pred = forecast(model,prepared,budget); write_archive(D/'train-loads.npz',dict(load=pred['observation'][:,8],reference_load=prepared['reference'][:,8],proposals=prepared['proposals'],weights=pred['mixture_weights']))
        for name,mask in (('fitted',data['recording_id']%5!=0),('reserved_training_fold',data['recording_id']%5==0),('noisy',noisy),('clean',~noisy)):
            r['training'][name] = dict(repaired=load_metrics(data['next_observation'][:,8],pred['observation'][:,8],mask),frozen=load_metrics(data['next_observation'][:,8],prepared['reference'][:,8],mask))
        del data,prepared,pred
        with np.load(VALIDATION/'prospective.npz',allow_pickle=False) as a: data = {k:a[k] for k in a.files}
        r['datasets']['validation'] = dict(rows=len(data['action']),episodes=vm,logical_sha256=logical_hash(data,vm))
        prepared,indices = prepared_noise_data(data,model.frozen,budget); write_archive(D/'validation-windows.npz',dict(indices=indices))
        pred = forecast(model,prepared,budget); reference,persistence = baselines(data,prepared); calibration = calibrate(data,vm,pred,reference,persistence); chosen = calibration['chosen']
        threshold = chosen['threshold'] if chosen else None; decision = dict(chosen='noise_mixture' if chosen else None,threshold=threshold,checkpoint_sha256=sha((D/'load.pt').read_bytes()),
            temporal_checkpoint_sha256=plan['temporal_checkpoint_sha256'],base_checkpoint_sha256=plan['base_checkpoint_sha256'],validation_dataset_sha256=logical_hash(data,vm))
        write(D/'selection.json',decision); r['selection'] = decision; accepted = pred['input_usable']&(pred['disagreement']<=threshold) if threshold is not None else np.zeros(len(data['action']),dtype=bool)
        r['validation'] = dict(calibration=calibration,result=qualify(data,vm,pred,accepted,persistence,reference),regimes=impairment(data,pred))
        for name,p in (('mixture',pred),('frozen',reference),('persistence',persistence)): write_archive(D/f'validation-{name}.npz',p)
        budget.check()
        if sum(p.stat().st_size for p in D.rglob('*') if p.is_file())>plan['artifact_cap_bytes']: raise TimeoutError('artifact_cap')
        r['complete'] = True
    except TimeoutError as e: r['budget_stop'] = str(e)
    except Exception as e: r['errors'].append(type(e).__name__+': '+str(e))
    r['cost'] = budget.report(); seal(D,r); print('noise repair',r['complete'],r.get('selection'),r['errors'],r['cost'],flush=True)
    if not r['complete']: raise SystemExit(1)


if __name__=='__main__': execute()
