"""Consumed-data load/noise diagnosis. Privileged labels never enter inference."""
import gzip
import json
import math
import zipfile

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_training.wm_data import write_archive
from .runtime import ROOT
from .sensor_temporal_study import training_data
from .sensor_load_study import D as MIXTURE
from .sensor_load_evaluation import D as FINAL
from .sensor_records import packet, flat
from .observations import adapt
from .study_tools import Budget, begin, seal, sha

D = ROOT/'docs/phase-11/sensor-noise-diagnosis-evidence'
METHODS = ('mixture','frozen','current','mean','trend')
ABORTED = ROOT/'docs/phase-11/sensor-noise-diagnosis-aborted'


def canonical(observation,header):
    raw = packet(observation,0,header)
    result,_ = adapt(raw,clock=header['clock'],calibration=header['calibration'],use_time_s=observation['proprio'][13])
    return flat(result)


def cdf(value): return .5*math.erfc(-value/math.sqrt(2))


def oracle_tail(payload,sigma):
    """Minimum >50 kg risk for clipped Gaussian, even knowing future latent load."""
    if sigma == 0: return 0.
    centres = (max(50,min(3450,payload)),50.,3450.)
    mass = []
    for centre in centres:
        lower,upper = centre-50,centre+50
        left = 0. if lower <= 0 else cdf((lower-payload)/sigma)
        right = 1. if upper >= 3500 else cdf((upper-payload)/sigma)
        mass.append(right-left)
    return max(0.,1-max(mass))


def headers():
    result = {}
    for directory in ('sensor-forecast-v2-evidence','sensor-repair-evidence'):
        r = json.loads((ROOT/'docs/phase-11'/directory/'report.json').read_bytes())
        for c in r['recordings']:
            h = c['header']; identity = h['recording_id']
            if identity in result and result[identity] != h: raise ValueError('ambiguous recording source')
            result[identity] = h
    return result


def physical_labels(data,meta,lookup,budget):
    physical = np.zeros((len(data['action']),2)); noise = np.zeros(len(physical)); bias = np.zeros(len(physical)); sources = []; archives = {}
    try:
        for e in meta:
            budget.check(); h = lookup[e['recording_id']]
            if h['source_case'] != {k:e[k] for k in ('seed','family','pattern')}: raise ValueError('source case differs')
            path = h['source_archive']
            if path not in archives: archives[path] = zipfile.ZipFile(ROOT/path)
            raw = archives[path].read(h['source_member'])
            if sha(raw) != h['source_sha256']: raise ValueError('physical diagnostic source changed')
            episode = json.loads(gzip.decompress(raw)); frames = [f for f in episode['frames'] if 'observation' in f]
            by_time = {f['observation']['proprio'][13]:f for f in frames}
            if len(by_time) != len(frames): raise ValueError('duplicate source clock')
            scene = episode['scenario']['scene']; scale = scene['sensor_noise']; offset = scene['load_bias_fraction']
            for i in range(e['start'],e['stop']):
                current = by_time[float(data['observation'][i,13])]; following = by_time[float(data['next_observation'][i,13])]
                if not np.array_equal(canonical(current['observation'],h),data['observation'][i]) or not np.array_equal(canonical(following['observation'],h),data['next_observation'][i]) or current['action'] != data['action'][i].tolist():
                    raise ValueError('recorded sensor/action pair differs from physical source')
                if len(current['state']) != 102 or len(following['state']) != 102: raise ValueError('physical diagnostic schema differs')
                physical[i] = current['state'][7],following['state'][7]; noise[i] = scale; bias[i] = offset
            sources.append(dict(recording_id=e['recording_id'],header=h,rows=e['stop']-e['start']))
    finally:
        for z in archives.values(): z.close()
    return physical,noise,bias,sources


def arrays(data,meta,lookup,forecasts,accepted,budget):
    physical,scale,bias,sources = physical_labels(data,meta,lookup,budget)
    delta = physical[:,1]-physical[:,0]; phase = np.where(delta>1,1,np.where(delta < -1,-1,0))
    floor = np.array([oracle_tail(p,20*s) if b==0 else -1 for p,s,b in zip(physical[:,1],scale,bias)])
    return dict(current_load=data['observation'][:,8],target_load=data['next_observation'][:,8],physical_load=physical,
        noise_scale=scale,bias_fraction=bias,phase=phase,recording_id=data['recording_id'],usable=(data['observation'][:,12]==1)&(data['observation'][:,11]<=.2+1e-9)&(data['observation'][:,40:65].sum(axis=1)>=5),
        accepted=accepted,forecasts=forecasts,oracle_tail=floor),sources


def summary(a,mask):
    n = int(mask.sum()); result = dict(rows=n,usable_rows=int((mask&a['usable']).sum()))
    result['forecasts'] = {}
    for j,name in enumerate(METHODS):
        p = a['forecasts'][:,j]; observed = abs(p-a['target_load']); latent = abs(p-a['physical_load'][:,1]); high = observed>50
        result['forecasts'][name] = dict(mae_kg=float(observed[mask].mean()) if n else None,high_errors=int((mask&high).sum()),
            physical_error_above_50kg=int((mask&(latent>50)).sum()),noise_assisted_crossings=int((mask&high&(latent<=50)).sum()))
    innovation = a['target_load']-a['physical_load'][:,1]; inside = mask&(a['physical_load'][:,1]>=100)&(a['physical_load'][:,1]<=3400)
    oracle = mask&(a['oracle_tail']>=0)
    result['noise'] = dict(innovation_only_above_50kg=int((mask&(abs(innovation)>50)).sum()),interior_rows=int(inside.sum()),
        interior_mean_kg=float(innovation[inside].mean()) if inside.any() else None,interior_std_kg=float(innovation[inside].std()) if inside.any() else None,
        oracle_supported_rows=int(oracle.sum()),oracle_minimum_tail_probability_mean=float(a['oracle_tail'][oracle].mean()) if oracle.any() else None)
    return result


def describe(a,meta):
    masks = dict(all=np.ones(len(a['phase']),dtype=bool),accepted=a['accepted'],fitted_fold=a['recording_id']%5!=0,reserved_fold=a['recording_id']%5==0)
    for name,value in (('steady',0),('loading',1),('unloading',-1)):
        masks[name] = a['phase']==value; masks['accepted_'+name] = a['accepted']&masks[name]
    for scale in np.unique(a['noise_scale']):
        masks['noise_'+str(float(scale))] = a['noise_scale']==scale
        for name,value in (('steady',0),('loading',1),('unloading',-1)): masks['noise_'+str(float(scale))+'_'+name] = (a['noise_scale']==scale)&(a['phase']==value)
    for family in sorted({e['family'] for e in meta}):
        ids = [e['id'] for e in meta if e['family']==family]; group = np.isin(a['recording_id'],ids)
        masks['family_'+family] = group; masks['accepted_family_'+family] = group&a['accepted']
    return {name:summary(a,mask) for name,mask in masks.items()}


def execute():
    configure_cpu(7,threads=1); budget = Budget(88,updates=0,physical_queries=0,policy_queries=0,model_queries=0)
    failed = json.loads((ABORTED/'report.json').read_bytes())
    if failed['complete'] or any(failed['cost']['counts'].values()) or failed['cost']['wall_s']>=1: raise ValueError('zero-query first attempt within one second required')
    names = ['training/kessel_lab/sensor_noise_diagnosis.py','training/kessel_lab/sensor_temporal_study.py','training/kessel_training/environment.py','training/kessel_lab/sensor_records.py','training/kessel_lab/observations.py','docs/adr/0102-noisy-load-diagnosis-and-coverage.md']
    inputs = [MIXTURE/'report.json',MIXTURE/'train-loads.npz',FINAL/'report.json',FINAL/'evaluation.npz',FINAL/'evaluation-mixture.npz']
    inputs += [ROOT/'docs/phase-11'/d/'report.json' for d in ('sensor-forecast-v2-evidence','sensor-repair-evidence')]
    plan = begin(D,'docs/adr/0103-diagnostic-sensor-alignment-erratum.md',names,dict(kind='consumed-load-noise-diagnosis-v1',inputs={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in inputs},
        preceding_wall_s=failed['cost']['wall_s'],aborted_report_sha256=sha((ABORTED/'report.json').read_bytes()),
        methods=METHODS,privileged_diagnostic_labels=True,inference_or_training_uses_privileged_labels=False,field_recordings=False,artifact_cap_bytes=16*1024**2))
    r = dict(plan=plan,complete=False,errors=[],budget_stop=None,splits={},runtime_admitted=False)
    try:
        lookup = headers(); data,meta = training_data()
        with np.load(MIXTURE/'train-loads.npz',allow_pickle=False) as p: predictions = np.column_stack((p['load'],p['reference_load'],p['proposals'][:,1:]))
        a,sources = arrays(data,meta,lookup,predictions,np.zeros(len(data['action']),dtype=bool),budget)
        write_archive(D/'train-diagnostics.npz',a); r['splits']['train'] = dict(episodes=meta,sources=sources,groups=describe(a,meta))
        final = json.loads((FINAL/'report.json').read_bytes()); meta = final['dataset']['episodes']; lookup = {c['header']['recording_id']:c['header'] for c in final['recordings']}
        with np.load(FINAL/'evaluation.npz',allow_pickle=False) as p: data = {k:p[k] for k in p.files}
        with np.load(FINAL/'evaluation-mixture.npz',allow_pickle=False) as p:
            predictions = np.column_stack((p['observation'][:,8],p['load_proposals'])); accepted = p['input_usable']&(p['disagreement']<=final['plan']['selection']['threshold'])
        a,sources = arrays(data,meta,lookup,predictions,accepted,budget); write_archive(D/'evaluation-diagnostics.npz',a)
        r['splits']['evaluation'] = dict(episodes=meta,sources=sources,groups=describe(a,meta))
        budget.check()
        if sum(p.stat().st_size for p in D.rglob('*') if p.is_file())>plan['artifact_cap_bytes']: raise TimeoutError('artifact_cap')
        r['complete'] = True
    except TimeoutError as e: r['budget_stop'] = str(e)
    except Exception as e: r['errors'].append(type(e).__name__+': '+str(e))
    r['cost'] = budget.report(); seal(D,r); print('noise diagnosis',r['complete'],r['errors'],r['cost'],flush=True)
    if not r['complete']: raise SystemExit(1)


if __name__=='__main__': execute()
