"""Independent saved-control, streaming, measurement and resource verification."""
import gzip
import importlib.util
import json
import math
from pathlib import Path
import struct
import zipfile

ROOT = Path(__file__).resolve().parents[1]
D = ROOT/'docs/phase-11/qualified-sensor-live-evidence'
Q = ROOT/'docs/phase-11/sensor-noise-evaluation-evidence'
R = ROOT/'docs/phase-11/sensor-noise-recording-evidence'
LEGACY = ROOT/'docs/phase-11/sensor-live-evidence'
SOURCE = 'noise_balanced_causal_stability_load_mixture'
CONTROL_KEYS = ('state','next_state','action','observation','actual_observation','supervision','fault','clearance','transfer','reward','phase','wheel_angles_rad')
RUNTIME_FILES = tuple('training/kessel_lab/'+n+'.py' for n in ('qualified_sensor_admission','qualified_sensor_stream','qualified_sensor_runtime','qualified_sensor_runtime_gate','qualified_sensor_runtime_check'))


def module(name,path):
    spec = importlib.util.spec_from_file_location(name,ROOT/path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


model = module('runtime_model_evidence','scripts/verify-sensor-noise-repair.py')
base = model.base; numeric = model.numeric


def canonical(obs):
    p = obs['proprio'].copy(); age = p[13]-(p[13]-p[11]); mask = [v if age<=.2 else 0 for row in obs['range_valid'] for v in row]
    p[11] = age; p[12] = float(age<=.2 and any(mask)); height = [v*m for v,m in zip([v for row in obs['local_height_m'] for v in row],mask)]
    return p+height+mask


def expected_jobs():
    recorded = json.loads((R/'report.json').read_text()); tasks = []
    for c in recorded['cases']:
        tasks.append(dict(source='learned_linear',family=c['family'],pattern=None,seed=c['seed'],archive=str((R/'traces.zip').relative_to(ROOT)),member=c['trace'],sha256=c['sha256'],baseline_kind='controller_recording',expected_decisions=c['outcome']['decisions']))
    old = json.loads((LEGACY/'report.json').read_text())
    selected = [('reference','nominal',None),('learned_linear','prepared_no_progress',None)]+[('learned_linear','nominal',p) for p in ('recovery','carry_loss','stale_clearance','old_clearance','missing_clearance')]
    for source,family,pattern in selected:
        c, = [c for c in old['cases'] if (c['source'],c['family'],c['pattern'])==(source,family,pattern)]
        tasks.append(dict(source=source,family=family,pattern=pattern,seed=19020,archive=str((LEGACY/'traces.zip').relative_to(ROOT)),member=c['trace'],sha256=c['sha256'],baseline_kind='runtime_recording',expected_decisions=c['decisions']))
    return tasks


def measurements(forecast,target):
    q = forecast['observation']; p = q['proprio']; y = canonical(target); mask = y[40:65]; count = sum(mask)
    heights = sum(q['local_height_m'],[]); probabilities = sum(q['range_valid_probability'],[])
    position = math.dist(p[:2],y[:2]); speed = abs(p[4]-y[4]); load = abs(p[8]-y[8])
    height = sum(abs(a-b)*m for a,b,m in zip(heights,y[15:40],mask))/count if count else None
    return dict(position_m=position,speed_m_s=speed,carried_kg=load,valid_height_mae_m=height,target_valid_cells=count,
        validity_brier=sum((a-b)**2 for a,b in zip(probabilities,mask))/25,freshness_brier=(p[12]-y[12])**2,
        within_recorded_error_limits=bool(position<=.05 and speed<=.05 and load<=50 and (height is None or height<=.05)))


def verify_forecasts(value,enabled,receipt,job,pred,meta):
    frames = value['frames']; calls = available = accepted = parity = partial = 0
    context = bool(job['source']=='learned_linear' and job['pattern'] is None and job['family'] in receipt['supported_families'] and value['initial_admission']['supported'])
    episode = next((e for e in meta if e['family']==job['family'] and e['seed']==job['seed']),None) if job['baseline_kind']=='controller_recording' else None
    assert value['forecasts_enabled']==enabled and value['forecast_source']==SOURCE and value['sensor_model_gate_passed'] and not value['forecast_influences_action'] and not value['applied_machine_commands']
    assert value['forecast_qualification']=='passed_recorded_scope' and value['sensor_study_sha256']==base.sha((Q/'report.json').read_bytes())
    assert value['forecast_checkpoint_sha256']==receipt['plan']['selection']['checkpoint_sha256']
    assert value['sensor_runtime_receipt_sha256'] is None and value['in_process_verification_only']
    assert value['sensor_model_scope']==dict(controller='learned_linear',patterns=[None],families=receipt['supported_families'],initial_feasibility_required=True)
    for i,(f,following) in enumerate(zip(frames,frames[1:])):
        forecast = f['forecast']; current = canonical(f['observation']); target = following['observation']; usable = bool(current[12]==1 and current[11]<=.2+1e-9 and sum(current[40:65])>=5)
        assert f['next_observation']==target and forecast['source']==SOURCE and not forecast['privileged_inputs'] and not forecast['influences_action']
        assert forecast['enabled']==enabled and forecast['model_gate_passed'] and forecast['produced_at_s']==f['t_s']==current[13] and forecast['for_decision']==i
        assert forecast['history_times_s']==[frames[j]['observation']['proprio'][13] for j in range(i,max(-1,i-6),-1)] and forecast['history_samples']==min(i+1,6) and forecast['history_reset'] is None
        assert forecast['input_usable']==usable and forecast['context_supported']==context and forecast['threshold']==receipt['plan']['selection']['threshold']
        expected_available = enabled and usable and context
        assert forecast['available']==expected_available; available += expected_available; calls += expected_available
        interval = target['proprio'][13]-current[13]; assert math.isclose(forecast['actual_interval_s'],interval,abs_tol=1e-9)
        if not expected_available:
            reason = 'disabled' if not enabled else 'range_unavailable' if not usable else 'outside_recorded_scope'
            assert forecast['refusal_reason']==reason and not forecast['accepted'] and forecast['observation'] is None and forecast['render_pose'] is None and forecast['disagreement'] is None and forecast['measured_error'] is None
            assert forecast['comparison_scope']=='forecast_unavailable'; continue
        o = forecast['observation']; p = o['proprio']; q = p+sum(o['local_height_m'],[])+sum(o['range_valid_probability'],[])
        assert len(q)==65 and all(math.isfinite(v) for v in q) and -1.5<=p[4]<=2 and 0<=p[8]<=3500 and min(q[15:40])>=0 and all(0<=v<=1 for v in q[40:65])
        assert len(forecast['original_model_error_scores'])==4 and all(math.isfinite(v) and v>=0 for v in forecast['original_model_error_scores'])
        score = forecast['disagreement']; assert math.isfinite(score) and score>=0
        chosen = score<=forecast['threshold']; assert forecast['accepted']==chosen and forecast['refusal_reason']==(None if chosen else 'score_above_threshold'); accepted += chosen
        pose = [p[0],p[1],math.atan2(p[2],p[3]),*p[4:8]]
        for a,b in zip(pose,forecast['render_pose']): assert math.isclose(a,b,abs_tol=1e-9)
        assert abs(p[13]-(current[13]+.1))<=1e-7
        if abs(interval-.1)>1e-7:
            partial += 1; assert forecast['measured_error'] is None and forecast['comparison_scope']=='partial_interval_outside_sensor_horizon'
        else:
            assert forecast['comparison_scope']=='next_received_numeric_observation'; model.repair.compare_nested(measurements(forecast,target),forecast['measured_error'])
        if episode is not None and i<episode['stop']-episode['start']:
            j = episode['start']+i; assert pred['input_usable'][j]
            for a,b in zip(q,pred['observation'][j]): assert math.isclose(a,b,rel_tol=1e-5,abs_tol=1e-5)
            assert math.isclose(score,pred['disagreement'][j],rel_tol=1e-5,abs_tol=1e-5) and chosen==(pred['disagreement'][j]<=forecast['threshold']); parity += 1
    assert value['model_calls']==calls
    return dict(model_calls=calls,available=available,accepted=accepted,offline_parity_rows=parity),partial


def verify():
    r = base.capsule(D,current=True); p = r['plan']; tasks = expected_jobs()
    assert p['kind']=='qualified-sensor-control-equivalence-v1' and p['jobs']==tasks and len(r['cases'])==20
    assert p['browsers_started']==p['sockets_bound']==r['model_assisted_actions']==r['physical_replays']==r['training_updates']==0 and not r['machine_commands'] and p['regression_not_fresh_qualification']
    assert r['sensor_model_gate_passed'] and r['parent_wall_s']<=180 and r['cost']['wall_s']<=172 and r['cost']['limits']==dict(environment=16000)
    for path,digest in p['source_archives'].items(): assert base.sha((ROOT/path).read_bytes())==digest
    hashes = {path:base.sha((ROOT/path).read_bytes()) for path in RUNTIME_FILES}
    expected_hash = base.sha(json.dumps(hashes,sort_keys=True,separators=(',',':')).encode()); assert p['runtime_sha256']==expected_hash
    assert p['sensor_report_sha256']==base.sha((Q/'report.json').read_bytes())
    receipt = json.loads((Q/'report.json').read_text()); assert receipt['complete'] and receipt['gate_passed']
    pred = numeric.npz(Q/'evaluation-mixture.npz',model.previous.PRED_KEYS); meta = receipt['dataset']['episodes']
    decisions = calls = parity = partial = 0
    with zipfile.ZipFile(D/'traces.zip') as z:
        assert set(z.namelist())=={v['trace'] for c in r['cases'] for v in c['runs'].values()}
        for case,job in zip(r['cases'],tasks):
            assert case['job']==job and case['equivalent_to_saved_control'] and case['toggles_equivalent'] and case['evaluation']['passed'] and set(case['runs'])=={'off','on'}
            with zipfile.ZipFile(ROOT/job['archive']) as source: original = source.read(job['member'])
            assert base.sha(original)==job['sha256']; baseline = json.loads(gzip.decompress(original)); off = None
            for label in ('off','on'):
                row = case['runs'][label]; raw = z.read(row['trace']); assert base.sha(raw)==row['sha256']; value = json.loads(gzip.decompress(raw)); frames = value['frames']
                assert len(frames)==job['expected_decisions']+1 and row['decisions']==job['expected_decisions'] and value['runtime_sha256']==expected_hash
                assert value['outcome']==case['outcome'] and value['scenario_evaluation']==case['evaluation'] and value['scenario']['seed']==job['seed'] and value['source']==job['source']
                for i,f in enumerate(frames):
                    s = f['state']; assert len(s)==102 and all(math.isfinite(v) for v in s) and abs(sum(s[15:79])*.25*s[81]+sum(s[7:10])-s[82])<1e-7
                    assert f['state']==baseline['frames'][i]['state'] and f['observation']==baseline['frames'][i]['observation']
                    if i==len(frames)-1: continue
                    assert f['next_state']==frames[i+1]['state'] and f['step_index']==i
                    for key in CONTROL_KEYS:
                        assert f[key]==baseline['frames'][i][key],key
                        if off is not None: assert f[key]==off[i][key]
                if label=='off': off = frames
                expected_eval = baseline.get('scenario_evaluation',baseline.get('evaluation'))
                keys = tuple(case['evaluation']) if job['baseline_kind']=='runtime_recording' else ('criterion','passed','stop','override_decisions','resumed','fault_trigger_s')
                for key in keys: assert case['evaluation'][key]==expected_eval[key]
                for key,v in case['outcome'].items(): assert baseline['outcome'][key]==v
                totals,npartial = verify_forecasts(value,label=='on',receipt,job,pred,meta)
                for key,v in totals.items(): assert row[key]==v
                decisions += row['decisions']; calls += totals['model_calls']; parity += totals['offline_parity_rows']; partial += npartial
    assert r['cost']['counts']==dict(environment=decisions) and decisions==p['expected_physical_decisions']==2*sum(j['expected_decisions'] for j in tasks)<=16000
    assert r['model_calls']==calls and r['offline_parity_rows']==parity==sum(pred['input_usable'])
    print('Qualified sensor runtime: forty complete toggled runs match saved control; current-only acceptance and received errors verified;',partial,'partial comparisons withheld')
    return r


if __name__=='__main__': verify()
