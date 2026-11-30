"""One capped acquisition of previously reserved, unqueried sensor recordings."""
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
from .start_rollout import run
from .study_tools import Budget, begin, encode, retain, seal, sha, write

D = ROOT/'docs/phase-11/sensor-fresh-recording-evidence'
RESERVATION = ROOT/'docs/phase-11/harvest-qualification-evidence/reservation.json'
ORIGINAL = ROOT/'docs/phase-11/harvest-qualification-evidence/fresh/report.json'
SELECTION = ROOT/'docs/phase-11/sensor-speed-qualification-evidence/selection.json'
POOLS = {'prospective': tuple(range(207418,207425)), 'evaluation': tuple(range(207425,207432))}
PROTOCOL = 'docs/adr/0100-zero-query-reservation-declarations.md'
ABORTED = ROOT/'docs/phase-11/sensor-fresh-recording-aborted'
AUDIT_ABORTED = ROOT/'docs/phase-11/sensor-fresh-recording-audit-aborted'


def same_metadata(a,b):
    return encode(a) == encode(b)


def screen(reservation, budget):
    identities = []; jobs = []
    for split,seeds in POOLS.items():
        for family in FAMILIES:
            selected = None
            for seed in seeds:
                budget.check(); env,scenario = environment(family,seed); state = pack(env)[0]
                old, = [r for r in reservation['identities'] if r['seed'] == seed and r['family'] == family]
                proof = certificate(state)
                fingerprints = {kind+dtype:sha(a.astype(dtype).tobytes()) for dtype in ('<f8','<f4') for kind,a in (('state',state),('pile',state[15:79]))}
                if fingerprints != old['fingerprints'] or proof != old['certificate'] or not same_metadata(scenario,old['scenario']):
                    raise ValueError('original reserved initial identity changed')
                row = dict(split=split, family=family, seed=seed, certificate=proof, fingerprints=fingerprints,
                           first_pile_cell=float(state[15]), scenario=scenario)
                identities.append(row)
                if selected is None and proof['supported']: selected = row
            if selected is None: raise ValueError('fixed pool has no eligible '+split+' '+family)
            jobs.append({k:selected[k] for k in ('split','family','seed','certificate','fingerprints')})
    return identities,jobs


def execute():
    configure_cpu(7,threads=1); budget = Budget(132, environment=16000, teacher=16000, replay=0)
    failed = json.loads((ABORTED/'report.json').read_bytes())
    if failed['complete'] or failed['cost']['counts'] != dict(environment=0,teacher=0,replay=0) or failed['parent_wall_s'] >= 3:
        raise ValueError('zero-query first attempt within three seconds required')
    second = json.loads((AUDIT_ABORTED/'report.json').read_bytes())
    preceding = failed['parent_wall_s']+second['parent_wall_s']
    if second['complete'] or second['cases'] or second['cost']['counts'] != dict(environment=0,teacher=0,replay=0) or preceding >= 41:
        raise ValueError('zero-query stopped audit and combined time below 41 seconds required')
    reservation = json.loads(RESERVATION.read_bytes()); original = json.loads(ORIGINAL.read_bytes())
    if not reservation['verified'] or reservation['hits'] or reservation['errors'] or reservation['new_policy_queries'] != 0:
        raise ValueError('verified zero-query reservation required')
    if sha(RESERVATION.read_bytes()) != original['plan']['reservation_sha256']: raise ValueError('original reservation hash differs')
    for name,digest in reservation['audit_files'].items():
        if sha((ROOT/name).read_bytes()) != digest: raise ValueError('reservation source changed: '+name)
    declaration = ROOT/'docs/phase-11/harvest-qualification-evidence/reservation-attempt-1.json'
    old_declaration = json.loads(declaration.read_bytes())
    if old_declaration['new_policy_queries'] != 0 or old_declaration['hits'] or old_declaration['identities'] != reservation['identities']:
        raise ValueError('historical zero-query declaration differs')
    allowed = {sha(RESERVATION.read_bytes()):'original verified zero-query reservation',sha(declaration.read_bytes()):'ADR-0085 zero-query reservation attempt'}
    for p in AUDIT_ABORTED.rglob('*'):
        if p.is_file(): allowed[sha(p.read_bytes())] = 'ADR-0100 retained zero-query audit receipt '+p.name
    names = set(original['plan']['files']) | {'training/kessel_lab/sensor_fresh_audit.py', 'training/kessel_lab/sensor_fresh_recordings.py', 'docs/adr/0098-bounded-fresh-sensor-recordings.md','docs/adr/0099-reserved-metadata-comparison-erratum.md'}
    selection = json.loads(SELECTION.read_bytes())
    if selection['mode'] != 'blend50' or selection['threshold'] != .4660301626559279: raise ValueError('frozen selection differs')
    plan = begin(D, PROTOCOL, names, dict(kind='bounded-fresh-sensor-recordings-v1', pools=POOLS,
        reservation_sha256=sha(RESERVATION.read_bytes()), original_report_sha256=sha(ORIGINAL.read_bytes()),
        selection_sha256=sha(SELECTION.read_bytes()), selection=selection, feedback_sha256=sha(FEEDBACK.read_bytes()),
        max_recordings=26, max_physical_decisions=16000, parent_wall_cap_s=138, artifact_cap_bytes=64*1024**2,
        preceding_wall_s=preceding, aborted_report_sha256=sha((ABORTED/'report.json').read_bytes()),
        stopped_audit_report_sha256=sha((AUDIT_ABORTED/'report.json').read_bytes()),allowed_declarations=allowed,
        controller='learned_linear_progress_task', pattern=None, updates=0, field_recordings=False))
    report = dict(plan=plan, complete=False, errors=[], budget_stop=None, cases=[], runtime_admitted=False,
                  weight_updates=0, physical_replays=0, planner_counter='teacher counts supervisor/planner decisions, not imitation teacher labels')
    try:
        identities,jobs = screen(reservation,budget); write(D/'screening.json',dict(identities=identities,jobs=jobs))
        result = audit(reservation,identities,budget,D,allowed)
        (D/'audit.json.gz').write_bytes(gzip.compress(encode(result),mtime=0))
        if not result['verified']: raise ValueError('incremental unused-case audit rejected')
        report['audit_verified'] = True; report['jobs'] = jobs; report['audit_elapsed_s'] = budget.elapsed
        write(D/'report.json',{**report,'cost':budget.report()})
        for index,job in enumerate(jobs):
            budget.check(); report['active_job'] = job; write(D/'report.json',{**report,'cost':budget.report()})
            model,_ = load(FEEDBACK)
            value = run(job['family'],job['seed'],budget,replay=False,actuator=model.action)
            if sha(np.asarray(value['frames'][0]['state'],dtype='<f8').tobytes()) != job['fingerprints']['state<f8']:
                raise ValueError('recorded initial state differs from reservation')
            calls = sum(f['supervision']['proposal_source'] == 'learned_linear_feedback' and not f['supervision']['override'] for f in value['frames'][:-1])
            if model.calls != calls: raise AssertionError('learned actuator query count differs')
            value.update(neural_queries=calls, action_replay_queries=0, checkpoint_sha256=plan['feedback_sha256'])
            with zipfile.ZipFile(D/'traces.zip','a',compression=zipfile.ZIP_STORED) as archive:
                saved = retain(archive,f'{index:02}-{job["split"]}-{job["family"]}-{job["seed"]}.json.gz',value)
            report['cases'].append(dict(**job,**saved,outcome=value['outcome'],evaluation=value['evaluation'],neural_queries=calls))
            report.pop('active_job'); write(D/'report.json',{**report,'cost':budget.report()})
            print('fresh sensor',job['split'],job['family'],job['seed'],value['outcome']['decisions'],value['evaluation']['passed'],flush=True)
        if len(report['cases']) != 26: raise AssertionError('fixed cohort incomplete')
        if sum(p.stat().st_size for p in D.rglob('*') if p.is_file()) > plan['artifact_cap_bytes']: raise TimeoutError('artifact_cap')
        budget.check(); report['complete'] = True
    except TimeoutError as e: report['budget_stop'] = str(e)
    except Exception as e: report['errors'].append(type(e).__name__+': '+str(e))
    report['cost'] = budget.report(); seal(D,report)
    print('fresh acquisition',report['complete'],report['errors'],report['cost'],flush=True)
    if not report['complete']: raise SystemExit(1)


def main():
    if D.exists(): raise FileExistsError('acquisition receipt already exists')
    started = time.monotonic(); env = dict(os.environ)
    env.update(OMP_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1',TMPDIR=str(ROOT/'.local/test-tmp'))
    try:
        result = subprocess.run([sys.executable,'-m','kessel_lab.sensor_fresh_recordings','--worker'],cwd=ROOT,env=env,timeout=138)
        if result.returncode: raise RuntimeError('acquisition worker failed')
    except Exception as e:
        if D.exists():
            r = json.loads((D/'report.json').read_text()) if (D/'report.json').exists() else dict(complete=False,errors=[])
            r['complete'] = False; r['errors'].append(type(e).__name__+': '+str(e)); r['parent_wall_s'] = time.monotonic()-started
            seal(D,r)
        raise
    r = json.loads((D/'report.json').read_text()); r['parent_wall_s'] = time.monotonic()-started; seal(D,r)


if __name__ == '__main__': execute() if '--worker' in sys.argv else main()
