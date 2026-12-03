"""Complete matched-toggle regression using consumed immutable controller traces."""
import gzip
import json
import os
import subprocess
import sys
import time
import zipfile

import numpy as np

from kessel_training.policy import configure_cpu
from .runtime import ROOT
from .harvest_admission import load_admission
from .qualified_sensor_admission import EVIDENCE,load_qualification,load_model
from .qualified_sensor_runtime import QualifiedSensorRun
from .qualified_sensor_runtime_gate import D,SOURCES,runtime_hash
from .study_tools import Budget,begin,retain,seal,sha,write

RECORDED = ROOT/'docs/phase-11/sensor-noise-recording-evidence'
LEGACY = ROOT/'docs/phase-11/sensor-live-evidence'
CONTROL_KEYS = ('state','next_state','action','observation','actual_observation','supervision','fault','clearance','transfer','reward','phase','wheel_angles_rad')


def jobs():
    r = json.loads((RECORDED/'report.json').read_bytes()); result = []
    for c in r['cases']:
        result.append(dict(source='learned_linear',family=c['family'],pattern=None,seed=c['seed'],archive=str((RECORDED/'traces.zip').relative_to(ROOT)),
            member=c['trace'],sha256=c['sha256'],baseline_kind='controller_recording',expected_decisions=c['outcome']['decisions']))
    old = json.loads((LEGACY/'report.json').read_bytes())
    selected = [('reference','nominal',None),('learned_linear','prepared_no_progress',None)]+[('learned_linear','nominal',p) for p in ('recovery','carry_loss','stale_clearance','old_clearance','missing_clearance')]
    for source,family,pattern in selected:
        c, = [c for c in old['cases'] if (c['source'],c['family'],c['pattern'])==(source,family,pattern)]
        result.append(dict(source=source,family=family,pattern=pattern,seed=19020,archive=str((LEGACY/'traces.zip').relative_to(ROOT)),
            member=c['trace'],sha256=c['sha256'],baseline_kind='runtime_recording',expected_decisions=c['decisions']))
    if len(result)!=20: raise ValueError('fixed twenty-case regression differs')
    return result


def compare_control(run,baseline,job):
    frames = baseline['frames']; expected = job['expected_decisions']
    if not run.finished or run.decisions!=expected or len(frames)!=expected+1: raise AssertionError('complete controller episode differs')
    for f,g in zip(run.records,frames[:-1]):
        for key in CONTROL_KEYS:
            if f[key]!=g[key]: raise AssertionError('controller '+key+' differs')
    if run.frame()['state']!=frames[-1]['state'] or run.frame()['observation']!=frames[-1]['observation']: raise AssertionError('final controller snapshot differs')
    outcome = run.outcome()
    for k,v in outcome.items():
        if v!=baseline['outcome'][k]: raise AssertionError('controller outcome '+k+' differs')
    expected_evaluation = baseline.get('scenario_evaluation',baseline.get('evaluation')); evaluation = run.evaluation()
    keys = tuple(evaluation) if job['baseline_kind']=='runtime_recording' else ('criterion','passed','stop','override_decisions','resumed','fault_trigger_s')
    for k in keys:
        if evaluation[k]!=expected_evaluation[k]: raise AssertionError('controller evaluation '+k+' differs')
    if not evaluation['passed']: raise AssertionError('complete control outcome failed')


def offline_parity(run,job,data,meta,pred):
    if job['baseline_kind']!='controller_recording': return 0
    e, = [e for e in meta if e['family']==job['family'] and e['seed']==job['seed']]; checked = 0
    for j,f in enumerate(run.records[:e['stop']-e['start']]):
        i = e['start']+j; forecast = f['forecast']; usable = bool(pred['input_usable'][i])
        if forecast['available']!=usable: raise AssertionError('streaming availability differs')
        if not usable: continue
        o = forecast['observation']; q = np.r_[o['proprio'],np.asarray(o['local_height_m']).ravel(),np.asarray(o['range_valid_probability']).ravel()]
        np.testing.assert_allclose(q,pred['observation'][i],rtol=1e-5,atol=1e-5)
        np.testing.assert_allclose(forecast['disagreement'],pred['disagreement'][i],rtol=1e-5,atol=1e-5)
        if forecast['accepted']!=bool(pred['disagreement'][i]<=run.sensor_receipt['threshold']): raise AssertionError('streaming gate differs')
        checked += 1
    return checked


def execute():
    configure_cpu(7,threads=1); budget = Budget(172,environment=16000); tasks = jobs()
    names = set(SOURCES)|{'training/kessel_lab/'+n+'.py' for n in ('harvest_runtime','harvest_runtime_gate','harvest_admission','sensor_runtime','start_progress','start_rollout','sensor_noise_model','sensor_load_mixture','sensor_temporal_model','sensor_temporal_geometry','sensor_records','observations','bootstrap_runtime','server')}
    plan = begin(D,'docs/adr/0105-qualified-sensor-runtime-and-inspection.md',names,dict(kind='qualified-sensor-control-equivalence-v1',jobs=tasks,
        sensor_report_sha256=sha((EVIDENCE/'report.json').read_bytes()),runtime_sha256=runtime_hash(),
        source_archives={j['archive']:sha((ROOT/j['archive']).read_bytes()) for j in tasks},browsers_started=0,sockets_bound=0,
        expected_physical_decisions=2*sum(j['expected_decisions'] for j in tasks),artifact_cap_bytes=64*1024**2,regression_not_fresh_qualification=True))
    r = dict(plan=plan,complete=False,errors=[],budget_stop=None,cases=[],sensor_model_gate_passed=True,model_assisted_actions=0,machine_commands=False,
        physical_replays=0,training_updates=0,model_calls=0,offline_parity_rows=0)
    try:
        admission = load_admission(); receipt = load_qualification(); model = load_model(receipt)
        qualified = json.loads((EVIDENCE/'report.json').read_bytes()); meta = qualified['dataset']['episodes']
        with np.load(EVIDENCE/'evaluation.npz',allow_pickle=False) as a: data = {k:a[k] for k in a.files}
        with np.load(EVIDENCE/'evaluation-mixture.npz',allow_pickle=False) as a: pred = {k:a[k] for k in a.files}
        for index,job in enumerate(tasks):
            with zipfile.ZipFile(ROOT/job['archive']) as z: raw = z.read(job['member'])
            if sha(raw)!=job['sha256']: raise ValueError('saved controller trace changed')
            baseline = json.loads(gzip.decompress(raw)); case = dict(job=job,runs={}); off_records = None
            for enabled,label in ((False,'off'),(True,'on')):
                budget.check(); r['active_job'] = dict(index=index,enabled=enabled); write(D/'report.json',{**r,'cost':budget.report()})
                run = QualifiedSensorRun(job['family'],job['seed'],job['source'],job['pattern'],admission,plan['runtime_sha256'],receipt,model,forecasts_enabled=enabled)
                while not run.finished: budget.charge('environment'); run.step()
                compare_control(run,baseline,job)
                if enabled:
                    for f,g in zip(run.records,off_records):
                        for key in CONTROL_KEYS:
                            if f[key]!=g[key]: raise AssertionError('forecast toggle changed '+key)
                    parity = offline_parity(run,job,data,meta,pred); r['offline_parity_rows'] += parity
                else: off_records = run.records; parity = 0
                context = bool(job['source']=='learned_linear' and job['pattern'] is None and job['family'] in receipt['supported_families'] and run.initial_certificate['supported'])
                if (not enabled or not context) and run.sensor_stream.model_calls!=0: raise AssertionError('disabled/out-of-scope model queried')
                for f in run.records:
                    if f['forecast']['influences_action'] or f['forecast']['privileged_inputs']: raise AssertionError('model crossed control boundary')
                with zipfile.ZipFile(D/'traces.zip','a',compression=zipfile.ZIP_STORED) as z: saved = retain(z,f'{index:02}-{label}.json.gz',run.export_trace())
                case['runs'][label] = dict(**saved,decisions=run.decisions,model_calls=run.sensor_stream.model_calls,offline_parity_rows=parity,
                    available=sum(f['forecast']['available'] for f in run.records),accepted=sum(f['forecast']['accepted'] for f in run.records))
                r['model_calls'] += run.sensor_stream.model_calls
                print('qualified sensor equivalence',index,label,job['family'],job['pattern'],run.decisions,flush=True)
            case.update(equivalent_to_saved_control=True,toggles_equivalent=True,outcome=run.outcome(),evaluation=run.evaluation())
            r['cases'].append(case); r.pop('active_job'); write(D/'report.json',{**r,'cost':budget.report()})
        if budget.counts['environment']!=plan['expected_physical_decisions']: raise AssertionError('physical decision count differs')
        if len(r['cases'])!=20 or r['offline_parity_rows']!=int(pred['input_usable'].sum()): raise AssertionError('complete equivalence/parity coverage required')
        budget.check()
        if sum(p.stat().st_size for p in D.rglob('*') if p.is_file())>plan['artifact_cap_bytes']: raise TimeoutError('artifact_cap')
        r['complete'] = True
    except TimeoutError as e: r['budget_stop'] = str(e)
    except Exception as e: r['errors'].append(type(e).__name__+': '+str(e))
    r['cost'] = budget.report(); seal(D,r); print('qualified sensor runtime',r['complete'],r['errors'],r['cost'],flush=True)
    if not r['complete']: raise SystemExit(1)


def main():
    if D.exists(): raise FileExistsError('runtime equivalence receipt already exists')
    started = time.monotonic(); env = dict(os.environ); env.update(OMP_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1',TMPDIR=str(ROOT/'.local/test-tmp'))
    try:
        result = subprocess.run([sys.executable,'-m','kessel_lab.qualified_sensor_runtime_check','--worker'],cwd=ROOT,env=env,timeout=180)
        if result.returncode: raise RuntimeError('runtime equivalence worker failed')
    except Exception as e:
        if D.exists():
            r = json.loads((D/'report.json').read_bytes()) if (D/'report.json').exists() else dict(complete=False,errors=[])
            r['complete'] = False; r['errors'].append(type(e).__name__+': '+str(e)); r['parent_wall_s'] = time.monotonic()-started; seal(D,r)
        raise
    r = json.loads((D/'report.json').read_bytes()); r['parent_wall_s'] = time.monotonic()-started; seal(D,r)


if __name__=='__main__': execute() if '--worker' in sys.argv else main()
