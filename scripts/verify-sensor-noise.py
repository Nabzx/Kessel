"""Independently reconstruct phase coverage and clipped-normal noise diagnostics."""
import gzip
import importlib.util
import json
import math
from pathlib import Path
import statistics
import zipfile

ROOT = Path(__file__).resolve().parents[1]
D = ROOT/'docs/phase-11/sensor-noise-diagnosis-evidence'
A = ROOT/'docs/phase-11/sensor-noise-diagnosis-aborted'


def module(name,path):
    spec = importlib.util.spec_from_file_location(name,ROOT/path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


load = module('noise_load_check','scripts/verify-sensor-load.py'); base = load.base; numeric = load.numeric; repair = load.repair
KEYS = ('current_load','target_load','physical_load','noise_scale','bias_fraction','phase','recording_id','usable','accepted','forecasts','oracle_tail')
METHODS = ('mixture','frozen','current','mean','trend')


def tail(payload,sigma):
    if sigma==0: return 0.
    normal = statistics.NormalDist(payload,sigma); masses = []
    for centre in (50.,3450.,min(3450.,max(50.,payload))):
        lo,hi = centre-50,centre+50
        masses.append((1 if hi>=3500 else normal.cdf(hi))-(0 if lo<=0 else normal.cdf(lo)))
    return max(0.,1-max(masses))


def canonical(obs):
    p = obs['proprio'].copy(); age = p[13]-(p[13]-p[11]); mask = [v if age<=.2 else 0 for row in obs['range_valid'] for v in row]
    p[11] = age; p[12] = float(age<=.2 and any(mask)); heights = [v*m for v,m in zip([v for row in obs['local_height_m'] for v in row],mask)]
    return p+heights+mask


def check_sources(data,meta,a,sources):
    assert len(sources)==len(meta); archives = {}
    try:
        for e,source in zip(meta,sources):
            h = source['header']; assert source['recording_id']==h['recording_id']==e['recording_id'] and source['rows']==e['stop']-e['start']
            assert h['source_case']=={k:e[k] for k in ('seed','family','pattern')}
            path = h['source_archive']
            if path not in archives: archives[path] = zipfile.ZipFile(ROOT/path)
            raw = archives[path].read(h['source_member']); assert base.sha(raw)==h['source_sha256']
            ep = json.loads(gzip.decompress(raw)); frames = [f for f in ep['frames'] if 'observation' in f]; by_time = {f['observation']['proprio'][13]:f for f in frames}
            assert len(by_time)==len(frames)
            for i in range(e['start'],e['stop']):
                x,y = data['observation'][i],data['next_observation'][i]; current,following = by_time[x[13]],by_time[y[13]]
                assert canonical(current['observation'])==x and canonical(following['observation'])==y and current['action']==data['action'][i]
                physical = [current['state'][7],following['state'][7]]; delta = physical[1]-physical[0]
                assert a['physical_load'][i]==physical and a['current_load'][i]==x[8] and a['target_load'][i]==y[8]
                assert a['phase'][i]==(1 if delta>1 else -1 if delta < -1 else 0) and a['recording_id'][i]==data['recording_id'][i]
                scale,bias = ep['scenario']['scene']['sensor_noise'],ep['scenario']['scene']['load_bias_fraction']
                assert a['noise_scale'][i]==scale and a['bias_fraction'][i]==bias
                assert math.isclose(a['oracle_tail'][i],tail(physical[1],20*scale) if bias==0 else -1,abs_tol=1e-12,rel_tol=1e-12)
                assert a['usable'][i]==bool(x[12]==1 and x[11]<=.2+1e-9 and sum(x[40:65])>=5)
    finally:
        for z in archives.values(): z.close()


def summary(a,indices):
    forecasts = {}; n = len(indices)
    for j,name in enumerate(METHODS):
        errors = [abs(a['forecasts'][i][j]-a['target_load'][i]) for i in indices]
        latent = [abs(a['forecasts'][i][j]-a['physical_load'][i][1]) for i in indices]
        forecasts[name] = dict(mae_kg=sum(errors)/n if n else None,high_errors=sum(v>50 for v in errors),physical_error_above_50kg=sum(v>50 for v in latent),noise_assisted_crossings=sum(e>50 and p<=50 for e,p in zip(errors,latent)))
    interior = [i for i in indices if 100<=a['physical_load'][i][1]<=3400]; innovation = [a['target_load'][i]-a['physical_load'][i][1] for i in interior]
    oracle = [a['oracle_tail'][i] for i in indices if a['oracle_tail'][i]>=0]
    noise = dict(innovation_only_above_50kg=sum(abs(a['target_load'][i]-a['physical_load'][i][1])>50 for i in indices),interior_rows=len(interior),
        interior_mean_kg=statistics.mean(innovation) if innovation else None,interior_std_kg=statistics.pstdev(innovation) if innovation else None,
        oracle_supported_rows=len(oracle),oracle_minimum_tail_probability_mean=statistics.mean(oracle) if oracle else None)
    return dict(rows=n,usable_rows=sum(a['usable'][i] for i in indices),forecasts=forecasts,noise=noise)


def groups(a,meta):
    ids = list(range(len(a['phase']))); masks = dict(all=ids,accepted=[i for i in ids if a['accepted'][i]],fitted_fold=[i for i in ids if a['recording_id'][i]%5!=0],reserved_fold=[i for i in ids if a['recording_id'][i]%5==0])
    for name,phase in (('steady',0),('loading',1),('unloading',-1)):
        masks[name] = [i for i in ids if a['phase'][i]==phase]; masks['accepted_'+name] = [i for i in masks[name] if a['accepted'][i]]
    for scale in sorted(set(a['noise_scale'])):
        key = 'noise_'+str(float(scale)); masks[key] = [i for i in ids if a['noise_scale'][i]==scale]
        for name,phase in (('steady',0),('loading',1),('unloading',-1)): masks[key+'_'+name] = [i for i in masks[key] if a['phase'][i]==phase]
    for family in sorted({e['family'] for e in meta}):
        es = {e['id'] for e in meta if e['family']==family}; group = [i for i in ids if a['recording_id'][i] in es]
        masks['family_'+family] = group; masks['accepted_family_'+family] = [i for i in group if a['accepted'][i]]
    return {k:summary(a,v) for k,v in masks.items()}


def verify():
    r = base.capsule(D,current=True); assert not r['runtime_admitted']
    assert r['plan']['privileged_diagnostic_labels'] and not r['plan']['inference_or_training_uses_privileged_labels']
    for p,h in r['plan']['inputs'].items(): assert base.sha((ROOT/p).read_bytes())==h
    failed = json.loads((A/'report.json').read_text()); assert not failed['complete'] and failed['errors'] and not any(failed['cost']['counts'].values())
    assert r['plan']['aborted_report_sha256']==base.sha((A/'report.json').read_bytes()) and r['plan']['preceding_wall_s']==failed['cost']['wall_s']
    for p,h in json.loads((A/'files.json').read_text()).items(): assert base.sha((A/Path(p).name).read_bytes())==h
    with zipfile.ZipFile(A/'source.zip') as z:
        assert set(z.namelist())==set(failed['plan']['files'])
        for p,h in failed['plan']['files'].items(): assert base.sha(z.read(p))==h
    assert r['cost']['counts']==dict(updates=0,physical_queries=0,policy_queries=0,model_queries=0) and r['cost']['wall_s']+r['plan']['preceding_wall_s']<=90
    train_report = json.loads((load.D/'report.json').read_text()); data,meta = load.training(train_report)
    for split in ('train','evaluation'):
        if split=='evaluation':
            final = json.loads((load.E/'report.json').read_text()); data = numeric.npz(load.E/'evaluation.npz',repair.KEYS); meta = final['dataset']['episodes']
            p = numeric.npz(load.E/'evaluation-mixture.npz',load.PRED_KEYS); expected = [[obs[8],*proposals] for obs,proposals in zip(p['observation'],p['load_proposals'])]
            accepted = load.height.selected(p,final['plan']['selection']['threshold'])
        else:
            p = numeric.npz(load.D/'train-loads.npz',('load','reference_load','proposals','weights')); expected = [[v,f,*proposals[1:]] for v,f,proposals in zip(p['load'],p['reference_load'],p['proposals'])]; accepted = [False]*len(data['action'])
        a = numeric.npz(D/f'{split}-diagnostics.npz',KEYS); assert a['forecasts']==expected and a['accepted']==accepted
        assert r['splits'][split]['episodes']==meta; check_sources(data,meta,a,r['splits'][split]['sources'])
        repair.compare_nested(groups(a,meta),r['splits'][split]['groups'])
    assert math.isclose(tail(1200,20),math.erfc(2.5/math.sqrt(2)),abs_tol=1e-14)
    print('Noise diagnosis: raw sensor/physical lineage, phase/fold coverage and optimal clipped-normal tail bound verified; zero model/physics queries')
    return r


if __name__=='__main__': verify()
