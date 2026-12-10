"""One frozen complete-episode imitation trial with conditional final queries."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/phase-11/experimental-realism/cycle-imitation'


def worker():
    sys.path.insert(0,str(ROOT/'training'))
    import random
    import numpy as np
    import torch
    from kessel_training.environment import LoaderEnv,SceneConfig
    from kessel_training.wm_state import pack
    from kessel_experimental.budget import Budget
    from kessel_experimental.cycle_imitation import load_archived_training,action_audit,fit,aggregate_episode
    from kessel_experimental.learning_study import evaluate,persist_case,metric_rank,weight_hash,observation_vector
    from kessel_experimental.qualification import validate_plan
    from kessel_experimental.recurrent import RecurrentPolicy
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    plan=json.loads((OUT/'plan.json').read_bytes());checked=validate_plan(plan,ROOT)
    if (OUT/'report.json').exists():raise RuntimeError('trial already consumed; choose a new method/plan, not a rerun')
    budget=Budget(plan['budget']);events=[];audit=json.loads((OUT/'data-audit.json').read_bytes())
    result=dict(kind='complete_cycle_observed_imitation_v1',complete=False,plan_sha256=checked['plan_sha256'],
        field_validation=False,admitted=False,method='imitation with learned recurrent memory; no phase input or evaluation teacher',
        data_audit_sha256=hashlib.sha256((OUT/'data-audit.json').read_bytes()).hexdigest(),
        rounds=[],final_cases=[],events=events,new_teacher_queries=0)
    def event(kind,**extra):events.append(dict(index=len(events),kind=kind,**extra))
    try:
        archived,loaded=load_archived_training(ROOT)
        if loaded['episodes']!=audit['episodes'] or loaded['compatibility']!=audit['compatibility']:
            raise ValueError('archived training data changed')
        if audit['largest_episode_decisions']!=524:raise ValueError('neural worst-case allocation assumption changed')
        torch.manual_seed(7);policy=RecurrentPolicy();optimiser=torch.optim.Adam(policy.parameters(),lr=.001)
        rng=random.Random(7);aggregate=[]
        result['initial_teacher_forced']=action_audit(policy,archived,budget)
        prior=RecurrentPolicy();checkpoint=torch.load(ROOT/'docs/phase-11/experimental-realism/learning-study/imitation.pt',map_location='cpu',weights_only=True)
        prior.load_state_dict(checkpoint['weights'])
        result['previous_four_update_teacher_forced']=action_audit(prior,archived,budget)
        validation_seed=plan['hyperparameters']['validation_seed']
        reference=evaluate(None,validation_seed,SceneConfig(randomise=True),budget,kind='conventional',retain_frames=True)
        result['reference_validation']=persist_case(reference,OUT,'reference-validation')
        result['reference_policy_queries']=reference['decisions']
        candidates={}
        for round_index in range(4):
            collection=None
            if round_index:
                seed=plan['hyperparameters']['aggregation_seeds'][round_index-1]
                beta=plan['hyperparameters']['teacher_probabilities'][round_index-1]
                new_data,collection=aggregate_episode(policy,seed,beta,budget);aggregate.append(new_data)
                path=OUT/f'collection-{round_index}.json.gz'
                path.write_bytes(gzip.compress(json.dumps(collection,sort_keys=True,separators=(',',':')).encode(),mtime=0))
                collection=dict(collection,frames=[],trace=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
                event('training_collection',round=round_index,seed=seed,teacher_queries=collection['teacher_queries'])
            updates=plan['hyperparameters']['updates'][round_index]
            def progress(curve,model,opt,sampling):
                value=dict(round=round_index,curve=curve,cost=budget.report())
                (OUT/'progress.json').write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')
                if len(curve)%16==0:
                    torch.save(dict(plan_sha256=checked['plan_sha256'],weights=model.state_dict(),optimiser=opt.state_dict(),
                        sampling_state=sampling.getstate(),progress=value),OUT/'partial.pt')
            curve=fit(policy,optimiser,archived,aggregate,updates,rng,budget,progress)
            name=f'round-{round_index}.pt'
            torch.save(dict(plan_sha256=checked['plan_sha256'],round=round_index,weights=policy.state_dict(),
                optimiser=optimiser.state_dict(),sampling_state=rng.getstate(),neural_policy_sha256=weight_hash(policy)),OUT/name)
            case=evaluate(policy,validation_seed,SceneConfig(randomise=True),budget,kind='observed_recurrent_imitation',retain_frames=True)
            case.update(learner_only=True,teacher_queries=0)
            case=persist_case(case,OUT,f'round-{round_index}-validation')
            record=dict(round=round_index,updates=updates,curve=curve,collection=collection,validation=case,
                        checkpoint=name,checkpoint_sha256=hashlib.sha256((OUT/name).read_bytes()).hexdigest())
            result['rounds'].append(record);candidates[round_index]=name
            event('validation',round=round_index,success=case['success'],teacher_queries=0)
        selected=max(result['rounds'],key=lambda r:(*metric_rank(r['validation']),-r['round']))
        passed=bool(reference['success'] and selected['validation']['success'] and not selected['validation']['collision'])
        selection=dict(round=selected['round'],checkpoint=selected['checkpoint'],checkpoint_sha256=selected['checkpoint_sha256'],
                       validation_passed=passed,teacher_queries_at_evaluation=0)
        (OUT/'selection.json').write_text(json.dumps(selection,sort_keys=True,indent=2)+'\n');event('selection_frozen',round=selected['round'])
        result['selection']=selection
        if passed:
            payload=torch.load(OUT/selection['checkpoint'],map_location='cpu',weights_only=True);policy.load_state_dict(payload['weights'])
            for seed in plan['hyperparameters']['final_seeds']:
                event('final_started',seed=seed)
                case=evaluate(policy,seed,SceneConfig(randomise=True),budget,kind='observed_recurrent_imitation',retain_frames=True)
                case.update(learner_only=True,teacher_queries=0)
                replay=LoaderEnv(1,seed=seed,scene=SceneConfig(randomise=True));valid=replay.scenario_identity()[0]==case['scenario_sha256']
                for frame in case['frames']:
                    valid &= pack(replay)[0].tolist()==frame['state']
                    budget.charge(decisions=1);replay.step(np.array([frame['action']]))
                    valid &= pack(replay)[0].tolist()==frame['next_state'] and observation_vector(replay.observe())==frame['next_observation']
                case['independent_replay']=bool(valid)
                result['final_cases'].append(persist_case(case,OUT,f'final-{seed}'))
        result['final_status']='queried_after_validation_gate' if passed else 'withheld_unneeded_final_cases_remain_unused'
        result['new_teacher_queries']=budget.counts['teacher_queries']
        result['complete']=True;result['nominal_cycle_demonstrated']=passed and bool(result['final_cases']) and all(c['success'] and not c['collision'] for c in result['final_cases'])
        result['broader_qualification']=False
    except Exception as error:
        result['error']=f'{type(error).__name__}: {error}'
        result['final_status']='incomplete_no_admission'
    result['cost']=budget.report()
    raw=json.dumps(result,sort_keys=True,indent=2,allow_nan=False).encode()
    total=sum(p.stat().st_size for p in OUT.iterdir() if p.is_file())+len(raw)
    if total>plan['budget']['evidence_bytes']:raise RuntimeError('retained evidence byte cap exceeded')
    (OUT/'report.json').write_bytes(raw+b'\n')
    print(json.dumps(dict(complete=result['complete'],cost=result['cost'],final_status=result['final_status'],
                         nominal_cycle_demonstrated=result.get('nominal_cycle_demonstrated',False),retained_bytes=total)))
    return 0 if result['complete'] else 1


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--worker',action='store_true');args=p.parse_args()
    if args.worker:return worker()
    status=OUT/'parent-status.json'
    if status.exists():raise RuntimeError('trial status exists; no repeat on consumed validation data')
    plan=json.loads((OUT/'plan.json').read_bytes());deadline=plan['budget']['wall_s']+15;start=time.monotonic()
    environment=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1',
                     PYTHONPATH=str(ROOT/'training'),TMPDIR=str(ROOT/'.local'))
    try:
        with (OUT/'worker.log').open('w') as log:
            proc=subprocess.run([str(ROOT/'training/.venv/bin/python'),str(Path(__file__).resolve()),'--worker'],cwd=ROOT,
                env=environment,stdout=log,stderr=subprocess.STDOUT,timeout=deadline)
        result=dict(complete=proc.returncode==0,returncode=proc.returncode,parent_wall_s=time.monotonic()-start,deadline_s=deadline)
    except subprocess.TimeoutExpired:
        result=dict(complete=False,returncode=None,parent_wall_s=time.monotonic()-start,deadline_s=deadline,error='deadline; partial evidence retained')
    status.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    paths={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.iterdir()) if p.is_file() and p.name not in ('files.json','README.md')}
    (OUT/'files.json').write_text(json.dumps(paths,sort_keys=True,indent=2)+'\n');print(json.dumps(result))
    return 0 if result['complete'] else 1


if __name__=='__main__':raise SystemExit(main())
