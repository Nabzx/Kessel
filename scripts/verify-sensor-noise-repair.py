"""Verify balanced sampling, frozen calibration and untouched recorded qualification."""
import gzip
import importlib.util
import json
import math
from pathlib import Path
import struct
import zipfile

ROOT = Path(__file__).resolve().parents[1]
D = ROOT/'docs/phase-11/sensor-noise-repair-evidence'
R = ROOT/'docs/phase-11/sensor-noise-recording-evidence'
E = ROOT/'docs/phase-11/sensor-noise-evaluation-evidence'
V = ROOT/'docs/phase-11/sensor-fresh-qualification-evidence'


def module(name,path):
    spec = importlib.util.spec_from_file_location(name,ROOT/path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


previous = module('balanced_previous_check','scripts/verify-sensor-load.py')
base = previous.base; numeric = previous.numeric; repair = previous.repair; height = previous.height; temporal = previous.temporal; sensor = previous.sensor
FAMILIES = previous.FAMILIES
predictions = previous.predictions


def training(r):
    old = json.loads((previous.D/'report.json').read_text()); data,meta = previous.training(old)
    assert r['datasets']['train']==dict(rows=len(data['action']),episodes=meta,logical_sha256=previous.logical(data,meta))
    safe = numeric.npz(D/'sampling.npz',('noise_scale','noisy','recording_id'))
    diagnostic = numeric.npz(ROOT/'docs/phase-11/sensor-noise-diagnosis-evidence/train-diagnostics.npz',('noise_scale','recording_id'))
    assert safe['noise_scale']==diagnostic['noise_scale'] and safe['recording_id']==diagnostic['recording_id']==data['recording_id']
    assert safe['noisy']==[v>0 for v in safe['noise_scale']]
    with zipfile.ZipFile(D/'sampling.npz') as z: assert set(z.namelist())=={'noise_scale.npy','noisy.npy','recording_id.npy'}
    main = {e['id'] for e in meta if e['id']%5!=0}; reserved = set(range(222))-main
    strata = {k:{e['id'] for e in meta if e['id'] in main and safe['noisy'][e['start']]==flag} for k,flag in (('noisy',True),('clean',False))}
    for e in meta: assert len(set(safe['noisy'][e['start']:e['stop']]))==1
    t = json.loads((D/'training.json').read_text())
    assert t['kind']=='sensor_noise_load_mixture_v1' and t['input_dimension']==179 and t['updates']==2250
    assert t['observed_targets_unchanged'] and not t['physical_training_labels'] and t['noise_metadata_only_for_training_sampler']
    assert t['physical_queries']==t['policy_queries']==0
    assert set(t['main_episode_ids'])==main and set(t['reserved_episode_ids'])==reserved and len(main)==177 and len(reserved)==45
    assert {k:set(v) for k,v in t['strata_episode_ids'].items()}==strata and strata['noisy']|strata['clean']==main and not strata['noisy']&strata['clean']
    assert [m['seed'] for m in t['members']]==[907,1009,1103]
    for m in t['members']:
        assert m['noisy_rows']==m['clean_rows']==96000
        for k,ids in strata.items(): assert len(m['episode_draws'][k])==len(ids) and set(m['episode_draws'][k])<=ids
        assert [h['update'] for h in m['history']]==list(range(1,751)) and all(math.isfinite(h['loss']) and h['loss']>=0 for h in m['history'])
    indices = numeric.npz(D/'train-windows.npz',('indices',))['indices']; temporal.check_windows(data,indices)
    p = numeric.npz(D/'train-loads.npz',('load','reference_load','proposals','weights')); expected = previous.proposals(data,indices,p['reference_load'])
    for a,b in zip(p['proposals'],expected):
        for x,y in zip(a,b): numeric.close(x,y)
    previous.mixture(p['load'],p['weights'],p['proposals']); target = [v[8] for v in data['next_observation']]
    masks = dict(fitted=[i in main for i in data['recording_id']],reserved_training_fold=[i in reserved for i in data['recording_id']],noisy=safe['noisy'],clean=[not v for v in safe['noisy']])
    for k,mask in masks.items():
        repair.compare_nested(dict(repaired=previous.load_metric(target,p['load'],mask),frozen=previous.load_metric(target,p['reference_load'],mask)),r['training'][k])
    assert t['training_dataset_sha256']==r['datasets']['train']['logical_sha256']
    for key in ('temporal_checkpoint_sha256','base_checkpoint_sha256'): assert t[key]==r['plan'][key]
    return data,meta


def calibration(r,train_meta):
    data = numeric.npz(V/'prospective.npz',repair.KEYS); vm = json.loads((V/'report.json').read_text())['datasets']['prospective']['episodes']
    assert not {e['seed'] for e in train_meta}&{e['seed'] for e in vm}
    assert r['datasets']['validation']==dict(rows=len(data['action']),episodes=vm,logical_sha256=repair.logical(V/'prospective.npz',vm))
    p,f,per = predictions(D,'validation',data); old = numeric.npz(V/'prospective-blend50.npz',('observation','disagreement','input_usable','expected_errors'))
    for key in f: assert f[key]==old[key]
    trades = []
    for q in (10,25,50,75,90,100):
        threshold = sensor.percentile([s for s,u in zip(p['disagreement'],p['input_usable']) if u],q); mask = height.selected(p,threshold)
        m = repair.qualification(data,vm,p,mask,per,f)
        trades.append(dict(percentile=q,threshold=threshold,accepted=sum(mask),coverage=m['usable_coverage'],high_error=m['accepted']['high_mean'],result=m))
    chosen = max((t for t in trades if t['result']['gate_passed']),key=lambda t:t['accepted'],default=None)
    repair.compare_nested(dict(tradeoffs=trades,chosen=chosen),r['validation']['calibration'])
    selection = json.loads((D/'selection.json').read_text()); assert r['selection']==selection
    assert selection['chosen']==('noise_mixture' if chosen else None)
    if chosen: numeric.close(selection['threshold'],chosen['threshold'])
    else: assert selection['threshold'] is None
    assert selection['checkpoint_sha256']==base.sha((D/'load.pt').read_bytes()) and selection['validation_dataset_sha256']==r['datasets']['validation']['logical_sha256']
    mask = height.selected(p,selection['threshold']); repair.compare_nested(repair.qualification(data,vm,p,mask,per,f),r['validation']['result'])
    repair.compare_nested(height.impairment(data,p),r['validation']['regimes'])
    return data,vm,selection

def acquisition(selection):
    old_selection = json.loads((previous.D/'selection.json').read_text()); old = previous.acquisition(old_selection)
    r = base.capsule(R,current=True); p = r['plan']; first = json.loads((previous.P/'report.json').read_text())
    original_dir = ROOT/'docs/phase-11/harvest-qualification-evidence'
    reservation = json.loads((original_dir/'reservation.json').read_text()); original = json.loads((original_dir/'fresh/report.json').read_text())
    assert p['selection']==selection and p['selection_sha256']==base.sha((D/'selection.json').read_bytes())
    assert p['repair_report_sha256']==base.sha((D/'report.json').read_bytes())
    assert p['previous_report_sha256']==base.sha((previous.R/'report.json').read_bytes()) and p['first_report_sha256']==base.sha((previous.P/'report.json').read_bytes())
    assert p['reservation_sha256']==base.sha((original_dir/'reservation.json').read_bytes())
    assert p['seeds']==[207419,207421,207422,207423,207424,207426] and p['max_recordings']==len(r['cases'])==13
    used = {j[3] for j in original['plan']['jobs']}|{c['seed'] for s in (first,old) for c in s['cases']}
    assert not used&set(p['seeds'])
    assert r['parent_wall_s']<=180 and r['cost']['wall_s']<=172 and not r['runtime_admitted'] and r['weight_updates']==r['physical_replays']==0
    screening = json.loads((R/'screening.json').read_text()); audit = json.loads(gzip.decompress((R/'audit.json.gz').read_bytes())); jobs = []
    assert len(screening['identities'])==78
    for family in FAMILIES:
        rows = [v for v in screening['identities'] if v['family']==family]; assert [v['seed'] for v in rows]==p['seeds']
        for v in rows:
            old_row, = [x for x in reservation['identities'] if x['seed']==v['seed'] and x['family']==family]
            for k in ('certificate','fingerprints','scenario'): assert v[k]==old_row[k]
        selected = next(v for v in rows if v['certificate']['supported']); jobs.append({k:selected[k] for k in ('family','seed','certificate','fingerprints')})
    assert r['jobs']==screening['jobs']==jobs and r['audit_verified'] and audit['verified'] and not audit['errors'] and not audit['hits']
    allowed = json.loads((previous.R/'screening.json').read_text())['allowed_declarations']
    assert screening['allowed_declarations']==audit['allowed_declarations']==allowed
    assert audit['new_policy_queries']==audit['new_transition_queries']==0
    for v in audit['declaration_locations']: assert allowed[v['sha256']]==v['reason']
    reused = 0
    for h,v in audit['inventory'].items():
        if v['reused_reservation']:
            assert v['format']!='.zip' and reservation['inventory'][h]['format']==v['format']; reused += 1
    assert audit['reused_raw_blobs']==reused
    assert p['feedback_sha256']==base.sha((ROOT/'docs/phase-11/linear-feedback-evidence/feedback.pt').read_bytes())
    decisions = 0
    with zipfile.ZipFile(R/'traces.zip') as z:
        assert set(z.namelist())=={c['trace'] for c in r['cases']}
        for job,c in zip(jobs,r['cases']):
            assert all(c[k]==v for k,v in job.items()); raw = z.read(c['trace']); assert base.sha(raw)==c['sha256']
            ep = json.loads(gzip.decompress(raw)); frames = ep['frames']; assert ep['source']==p['controller']=='learned_linear_progress_task' and ep['pattern'] is None and not ep['applied_machine_commands']
            assert ep['scenario']['family']==c['family'] and ep['scenario']['seed']==c['seed']
            assert ep['outcome']==c['outcome'] and ep['evaluation']==c['evaluation'] and ep['action_replay_queries']==0 and ep['checkpoint_sha256']==p['feedback_sha256']
            assert len(frames)==c['outcome']['decisions']+1 and base.sha(struct.pack('<102d',*frames[0]['state']))==c['fingerprints']['state<f8']
            for i,f in enumerate(frames):
                s = f['state']; assert len(s)==102 and all(math.isfinite(v) for v in s) and f['observation']['proprio'][13]==s[10]==f['t_s']
                assert abs(sum(s[15:79])*.25*s[81]+sum(s[7:10])-s[82])<1e-7
                if i<len(frames)-1: assert f['next_state']==frames[i+1]['state'] and len(f['action'])==4 and all(abs(v)<=1 for v in f['action'])
            calls = sum(f['supervision']['proposal_source']=='learned_linear_feedback' and not f['supervision']['override'] for f in frames[:-1])
            assert ep['neural_queries']==c['neural_queries']==calls; decisions += c['outcome']['decisions']
    assert r['cost']['counts']==dict(environment=decisions,teacher=decisions,replay=0) and decisions<=p['max_physical_decisions']==8000
    return r


def lineage(r,recorded,validation,vm):
    data = numeric.npz(E/'evaluation.npz',repair.KEYS); meta = r['dataset']['episodes']; offset = skipped = 0
    with zipfile.ZipFile(E/'recordings.zip') as converted,zipfile.ZipFile(R/'traces.zip') as source:
        assert len(r['recordings'])==len(meta)==13 and set(converted.namelist())=={c['member'] for c in r['recordings']}
        for i,(c,e,job) in enumerate(zip(r['recordings'],meta,recorded['cases'])):
            raw = converted.read(c['member']); assert base.sha(raw)==c['sha256']; h,*rows = [json.loads(line) for line in gzip.decompress(raw).splitlines()]
            assert h==c['header'] and h['source_kind']=='recorded_synthetic' and h['source_case']==dict(family=job['family'],seed=job['seed'],pattern=None)
            assert h['source_member']==job['trace'] and h['source_archive']==str((R/'traces.zip').relative_to(ROOT)) and h['source_sha256']==job['sha256']
            original = source.read(job['trace']); assert base.sha(original)==job['sha256']; frames = json.loads(gzip.decompress(original))['frames']
            assert all('observation' in f for f in frames) and c['omitted_missing_terminal_observations']==0
            partial = int(frames[-1]['t_s']-frames[-2]['t_s']<.09); assert c['omitted_partial_terminal_snapshots']==partial and len(rows)==len(frames)-partial
            values = [sensor.observation(row,h) for row in rows]; assert e['id']==i and e['start']==offset and e['family']==job['family'] and e['seed']==job['seed']
            for j,row in enumerate(rows):
                packet = row['observation_packet']; assert packet['sequence']==j and row['applied_action']==frames[j].get('action')
                for name in packet['channels']: assert packet['channels'][name]['values']==frames[j]['observation'][name]
                if j==len(rows)-1: continue
                contiguous = .09<=rows[j+1]['use_time_s']-row['use_time_s']<=.11
                if not contiguous or row['applied_action'] is None: skipped += 1; continue
                past = j>0 and .09<=row['use_time_s']-rows[j-1]['use_time_s']<=.11 and rows[j-1]['applied_action'] is not None
                expected = dict(observation=values[j],action=row['applied_action'],previous_observation=values[j-1] if past else [0]*65,
                    previous_action=rows[j-1]['applied_action'] if past else [0]*4,history_present=past,next_observation=values[j+1],recording_id=i)
                for k,v in expected.items(): assert data[k][offset]==v
                offset += 1
            assert e['stop']==offset
    assert offset==r['dataset']['rows']==len(data['action']) and skipped==r['dataset']['skipped_intervals']
    assert repair.logical(E/'evaluation.npz',meta)==r['dataset']['logical_sha256'] and not {e['seed'] for e in meta}&{e['seed'] for e in vm}
    coverage = []
    for family in FAMILIES:
        prior = next(e for e in vm if e['family']==family); hashes = {base.sha(struct.pack('<134d',*(validation['observation'][i]+validation['action'][i]+validation['next_observation'][i]))) for i in range(prior['start'],prior['stop'])}
        e, = [v for v in meta if v['family']==family]; count = 0
        for i in range(e['start'],e['stop']):
            x = data['observation'][i]
            if not(x[12]==1 and x[11]<=.2+1e-9 and sum(x[40:65])>=5): continue
            digest = base.sha(struct.pack('<134d',*(x+data['action'][i]+data['next_observation'][i]))); assert digest not in hashes; hashes.add(digest); count += 1
        coverage.append(dict(family=family,usable_rows=count,unique_usable_rows=count,bases=[e['seed']],passed=count==0 if family=='range_dropout' else count>=(60 if family=='blocked' else 20)))
    assert coverage==r['coverage'] and all(v['passed'] for v in coverage)
    return data,meta

def verify():
    fitted = base.capsule(D,current=True)
    assert fitted['cost']['counts']==dict(updates=2250,physical_queries=0,policy_queries=0) and fitted['cost']['wall_s']<=180
    assert fitted['plan']['final_forecasts']==0 and fitted['plan']['validation_reused'] and not fitted['runtime_admitted'] and not fitted['privileged_inputs']
    assert not fitted['plan']['privileged_training_labels'] and fitted['plan']['diagnostic_keys_read']==['noise_scale','recording_id']
    for path,digest in fitted['plan']['inputs'].items(): assert base.sha((ROOT/path).read_bytes())==digest
    train,tm = training(fitted); validation,vm,selection = calibration(fitted,tm); recorded = acquisition(selection)
    result = base.capsule(E,current=True); p = result['plan']
    assert not result['runtime_admitted'] and not result['privileged_inputs'] and not result['historical_failures_superseded'] and result['selection_before_acquisition']
    assert p['selection']==selection and p['selection_sha256']==base.sha((D/'selection.json').read_bytes()) and p['calibration_queries']==0
    assert p['repair_report_sha256']==base.sha((D/'report.json').read_bytes()) and p['acquisition_report_sha256']==base.sha((R/'report.json').read_bytes())
    assert result['cost']['counts']==dict(updates=0,physical_queries=0,policy_queries=0) and result['cost']['wall_s']<=180
    data,meta = lineage(result,recorded,validation,vm); assert not {e['seed'] for e in meta}&{e['seed'] for e in tm}
    pred,frozen,persistence = predictions(E,'evaluation',data); mask = height.selected(pred,selection['threshold'])
    measured = repair.qualification(data,meta,pred,mask,persistence,frozen); repair.compare_nested(measured,result['result']); repair.compare_nested(height.impairment(data,pred),result['regimes'])
    assert result['gate_passed']==measured['gate_passed'] and result['supported_families']==([f['family'] for f in measured['families'] if f['supported']] if measured['gate_passed'] else [])
    for name in ('sensor-load-evaluation-evidence','sensor-fresh-qualification-evidence','sensor-height-qualification-evidence','sensor-speed-qualification-evidence'):
        assert not json.loads((ROOT/'docs/phase-11'/name/'report.json').read_text())['gate_passed']
    print('Noise-balanced repair: 177/45 fold boundary, half-noisy batches, frozen non-load outputs and score, 13 globally unused final cases')
    print('Recorded gate',result['gate_passed'],'accepted',sum(mask),'high errors',measured['accepted']['high_mean'])
    return result


if __name__=='__main__': verify()
