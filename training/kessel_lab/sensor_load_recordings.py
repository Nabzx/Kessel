"""Single bounded acquisition after freezing the load repair and calibration."""
import gzip
import json
import os
import subprocess
import sys
import time
import zipfile

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_training.wm_state import pack
from .harvest_admission import FEEDBACK
from .harvest_contract import certificate
from .harvest_scenarios import environment
from .linear_feedback import load
from .runtime import ROOT, FAMILIES
from .sensor_fresh_audit import audit
from .sensor_fresh_recordings import RESERVATION, ORIGINAL, D as PREVIOUS, same_metadata
from .sensor_load_study import D as REPAIR, PROTOCOL
from .start_rollout import run
from .study_tools import Budget, begin, encode, retain, seal, sha, write

D = ROOT/'docs/phase-11/sensor-load-recording-evidence'
SEEDS = tuple(range(207428,207432))


def verify_receipt(directory):
    for name,digest in json.loads((directory/'files.json').read_bytes()).items():
        if sha((ROOT/name).read_bytes()) != digest: raise ValueError('retained receipt changed: '+name)
    r = json.loads((directory/'report.json').read_bytes())
    if not r['complete'] or r['errors'] or r['budget_stop']: raise ValueError('complete source receipt required')
    return r


def preparation(budget):
    repaired = verify_receipt(REPAIR); previous = verify_receipt(PREVIOUS)
    selection = json.loads((REPAIR/'selection.json').read_bytes())
    if repaired['selection'] != selection or not selection['chosen'] or not repaired['validation']['result']['gate_passed']:
        raise ValueError('passing frozen calibration required before acquisition')
    if sha((REPAIR/'load.pt').read_bytes()) != selection['checkpoint_sha256']: raise ValueError('load weights changed')
    reservation = json.loads(RESERVATION.read_bytes()); original = json.loads(ORIGINAL.read_bytes())
    if not reservation['verified'] or reservation['hits'] or reservation['errors'] or sha(RESERVATION.read_bytes()) != original['plan']['reservation_sha256']:
        raise ValueError('original verified reservation required')
    for path,digest in reservation['audit_files'].items():
        if sha((ROOT/path).read_bytes()) != digest: raise ValueError('initial reservation source changed')
    used = {j[3] for j in original['plan']['jobs']}|{c['seed'] for c in previous['cases']}
    if used&set(SEEDS): raise ValueError('final seed was already rolled out')
    screening = json.loads((PREVIOUS/'screening.json').read_bytes())
    for row in screening['identities']:
        old, = [v for v in reservation['identities'] if v['family']==row['family'] and v['seed']==row['seed']]
        if set(row) != {'split','family','seed','certificate','fingerprints','first_pile_cell','scenario'}: raise ValueError('old screening contains unexpected data')
        if any(row[k] != old[k] for k in ('certificate','fingerprints','scenario')): raise ValueError('old screening is not initial-state-only')
    allowed = dict(previous['plan']['allowed_declarations'])
    allowed[sha((PREVIOUS/'screening.json').read_bytes())] = 'verified prior initial-state-only screening; no selected rollout uses final seeds'
    identities = []; jobs = []
    for family in FAMILIES:
        selected = None
        for seed in SEEDS:
            budget.check(); env,scenario = environment(family,seed); state = pack(env)[0]
            old, = [v for v in reservation['identities'] if v['family']==family and v['seed']==seed]
            proof = certificate(state); fingerprints = {kind+dt:sha(a.astype(dt).tobytes()) for dt in ('<f8','<f4') for kind,a in (('state',state),('pile',state[15:79]))}
            if proof != old['certificate'] or fingerprints != old['fingerprints'] or not same_metadata(scenario,old['scenario']): raise ValueError('reserved initial case changed')
            row = dict(family=family,seed=seed,certificate=proof,fingerprints=fingerprints,first_pile_cell=float(state[15]),scenario=scenario)
            identities.append(row)
            if selected is None and proof['supported']: selected = row
        if selected is None: raise ValueError('fixed pool has no feasible '+family)
        jobs.append({k:selected[k] for k in ('family','seed','certificate','fingerprints')})
    return repaired,previous,reservation,allowed,identities,jobs


def execute():
    configure_cpu(7,threads=1); budget = Budget(172,environment=8000,teacher=8000,replay=0)
    previous = json.loads((PREVIOUS/'report.json').read_bytes())
    paths = set(previous['plan']['files'])|{'training/kessel_lab/sensor_load_recordings.py','training/kessel_lab/sensor_load_mixture.py','training/kessel_lab/sensor_load_study.py'}
    selection = json.loads((REPAIR/'selection.json').read_bytes())
    plan = begin(D,PROTOCOL,paths,dict(kind='load-repair-fresh-recordings-v1',seeds=SEEDS,selection=selection,
        selection_sha256=sha((REPAIR/'selection.json').read_bytes()),repair_report_sha256=sha((REPAIR/'report.json').read_bytes()),
        previous_report_sha256=sha((PREVIOUS/'report.json').read_bytes()),reservation_sha256=sha(RESERVATION.read_bytes()),
        feedback_sha256=sha(FEEDBACK.read_bytes()),max_recordings=13,max_physical_decisions=8000,parent_wall_cap_s=180,artifact_cap_bytes=32*1024**2,
        controller='learned_linear_progress_task',field_recordings=False,pattern=None))
    r = dict(plan=plan,complete=False,errors=[],budget_stop=None,cases=[],runtime_admitted=False,weight_updates=0,physical_replays=0,
        planner_counter='teacher counts supervisor/planner decisions, not imitation labels')
    try:
        repaired,previous,reservation,allowed,identities,jobs = preparation(budget)
        write(D/'screening.json',dict(identities=identities,jobs=jobs,allowed_declarations=allowed))
        # Traverse every ZIP. The old audit predates gzip JSONL and cannot certify
        # that format merely because the containing ZIP hash was seen before.
        reusable = {**reservation,'inventory':{h:v for h,v in reservation['inventory'].items() if v['format']!='.zip'}}
        result = audit(reusable,identities,budget,D,allowed); (D/'audit.json.gz').write_bytes(gzip.compress(encode(result),mtime=0))
        if not result['verified']: raise ValueError('fresh final audit rejected')
        r.update(jobs=jobs,audit_verified=True,audit_elapsed_s=budget.elapsed)
        for index,job in enumerate(jobs):
            budget.check(); r['active_job'] = job; write(D/'report.json',{**r,'cost':budget.report()})
            model,_ = load(FEEDBACK); value = run(job['family'],job['seed'],budget,replay=False,actuator=model.action)
            if sha(np.asarray(value['frames'][0]['state'],dtype='<f8').tobytes()) != job['fingerprints']['state<f8']: raise ValueError('rollout initial identity changed')
            calls = sum(f['supervision']['proposal_source']=='learned_linear_feedback' and not f['supervision']['override'] for f in value['frames'][:-1])
            if calls != model.calls: raise AssertionError('actuator call count differs')
            value.update(neural_queries=calls,action_replay_queries=0,checkpoint_sha256=plan['feedback_sha256'])
            with zipfile.ZipFile(D/'traces.zip','a',compression=zipfile.ZIP_STORED) as z: saved = retain(z,f'{index:02}-{job["family"]}-{job["seed"]}.json.gz',value)
            r['cases'].append(dict(**job,**saved,outcome=value['outcome'],evaluation=value['evaluation'],neural_queries=calls)); r.pop('active_job')
            write(D/'report.json',{**r,'cost':budget.report()}); print('load final recording',job['family'],job['seed'],value['outcome']['decisions'],value['evaluation']['passed'],flush=True)
        if len(r['cases']) != 13: raise ValueError('incomplete fixed final cohort')
        budget.check()
        if sum(p.stat().st_size for p in D.rglob('*') if p.is_file()) > plan['artifact_cap_bytes']: raise TimeoutError('artifact_cap')
        r['complete'] = True
    except TimeoutError as e: r['budget_stop'] = str(e)
    except Exception as e: r['errors'].append(type(e).__name__+': '+str(e))
    r['cost'] = budget.report(); seal(D,r); print('load acquisition',r['complete'],r['errors'],r['cost'],flush=True)
    if not r['complete']: raise SystemExit(1)


def main():
    if D.exists(): raise FileExistsError('fresh acquisition receipt already exists')
    started = time.monotonic(); env = dict(os.environ); env.update(OMP_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1',TMPDIR=str(ROOT/'.local/test-tmp'))
    try:
        result = subprocess.run([sys.executable,'-m','kessel_lab.sensor_load_recordings','--worker'],cwd=ROOT,env=env,timeout=180)
        if result.returncode: raise RuntimeError('acquisition worker failed')
    except Exception as e:
        if D.exists():
            r = json.loads((D/'report.json').read_bytes()) if (D/'report.json').exists() else dict(complete=False,errors=[])
            r['complete'] = False; r['errors'].append(type(e).__name__+': '+str(e)); r['parent_wall_s'] = time.monotonic()-started; seal(D,r)
        raise
    r = json.loads((D/'report.json').read_bytes()); r['parent_wall_s'] = time.monotonic()-started; seal(D,r)


if __name__ == '__main__': execute() if '--worker' in sys.argv else main()
