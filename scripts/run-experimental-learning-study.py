"""Run the frozen recurrent learning, comparison and untouched-case gate once."""

from dataclasses import asdict
import gzip
import hashlib
import json
from pathlib import Path
import platform
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'training'))
import numpy as np
import torch

from kessel_training.environment import LoaderEnv,SceneConfig
from kessel_training.wm_state import pack
from kessel_experimental.budget import Budget
from kessel_experimental.learning_study import (assistance,evaluate,metric_rank,persist_case,
    train_imitation,train_rl,weight_hash)
from kessel_experimental.qualification import canonical_digest,validate_plan,wilson,paired_bootstrap
from kessel_experimental.reward_probes import run as reward_probes
from kessel_experimental.world_study import SequenceDynamics

OUT=ROOT/'docs/phase-11/experimental-realism/learning-study'
WORLD=ROOT/'docs/phase-11/experimental-realism/world-study'


def main():
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    if (OUT/'report.json').exists():raise SystemExit('learning study already consumed; do not rerun')
    plan=json.loads((OUT/'plan.json').read_bytes());checked=validate_plan(plan,ROOT)
    reservation=json.loads((OUT.parent/'reservation.json').read_bytes())
    final_seeds=plan['hyperparameters']['qualification_seeds']
    if not reservation['scan_complete'] or not set(final_seeds)<=set(reservation['reserved']):
        raise ValueError('untouched final-case reservation not verified')
    budget=Budget(plan['budget'])
    result=dict(kind='observed_recurrent_learning_study_v1',plan_sha256=checked['plan_sha256'],complete=False,
        field_validation=False,diagnostic_reuse=True,admitted=False,
        execution_environment=dict(python=platform.python_version(),numpy=np.__version__,torch=str(torch.__version__),
                                   cpu_threads=torch.get_num_threads(),machine=platform.machine()))
    def progress(value,policy,collector,algorithm):
        (OUT/'progress.json').write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')
        torch.save(dict(progress=value,weights=policy.state_dict(),collector=collector.state_dict(),
            optimiser=algorithm.optimiser.state_dict()),OUT/'partial.pt')
    try:
        result['reward_probes']=reward_probes(budget)
        runs,policies=train_rl(plan,budget,OUT,progress);result['runs']=runs
        imitation,fit=train_imitation(budget)
        torch.save(dict(weights=imitation.state_dict(),fit=fit),OUT/'imitation.pt')
        result['imitation_fit']=fit
        scene=SceneConfig(randomise=True);comparators=[]
        for label,policy in [('conventional',None),('imitation',imitation)]:
            for split,seed in [('validation',plan['hyperparameters']['validation_seed']),('test',plan['hyperparameters']['test_seed'])]:
                case=evaluate(policy,seed,scene,budget,kind=label,retain_frames=True)
                comparators.append(dict(split=split,**persist_case(case,OUT,label+'-'+split)))
        result['comparators']=comparators
        result['arms']={}
        for arm in ('curriculum_shaping','no_curriculum','no_shaping'):
            selected=[r for r in runs if r['arm']==arm]
            successes=sum(r['test']['success'] for r in selected)
            result['arms'][arm]=dict(training_seeds=3,episodes=3,success=wilson(successes,3),
                seed_level_delivery_kg={str(r['seed']):r['test']['delivered_kg'] for r in selected},
                stopping_refusals=0,collisions=sum(r['test']['collision'] for r in selected),
                spill_kg=sum(r['test']['spilled_kg'] for r in selected),
                note='three training-seed units on one shared consumed test scene; not broad scene generalisation')
        base=result['arms']['curriculum_shaping']['seed_level_delivery_kg']
        result['paired_ablations']={arm:paired_bootstrap(base,result['arms'][arm]['seed_level_delivery_kg'],resamples=1000)
                                    for arm in ('no_curriculum','no_shaping')}
        # Select the assistance policy from validation outcomes only. Ties use
        # the declared training-seed order, never test performance.
        selected=max((r for r in runs if r['arm']=='curriculum_shaping'),key=lambda r:metric_rank(r['final_validation'] if r['selected']=='final' else r['initial_validation']))
        policy=policies[('curriculum_shaping',selected['seed'])]
        result['assistance_policy_seed']=selected['seed']
        world_report=json.loads((WORLD/'report.json').read_bytes());members=[]
        for seed in (7,19,43):
            name=f'multi_step-{seed}.pt';path=WORLD/name
            if hashlib.sha256(path.read_bytes()).hexdigest()!=world_report['checkpoints'][name]:raise ValueError('world checkpoint changed')
            model=SequenceDynamics();model.load_state_dict(torch.load(path,map_location='cpu',weights_only=True)['weights']);model.eval();members.append(model)
        threshold=world_report['calibration']['threshold']
        comparison=assistance(policy,members,threshold,plan,budget)
        for pair in comparison['pairs']:
            for arm in ('shadow','ranked'):pair[arm]=persist_case(pair[arm],OUT,f"assistance-{pair['seed']}-{arm}")
        result['assistance']=comparison
        # No fitting/selection follows these newly reserved final cases.
        qualification=[]
        for seed in final_seeds:
            for family,settings in [('nominal',{}),('range_impaired',dict(dropout=.1,occlusion=.2,sensor_noise=1))]:
                scene=SceneConfig(randomise=True,**settings)
                case=evaluate(policy,seed,scene,budget,world=members,threshold=threshold,retain_frames=True,candidate_count=1)
                replay=LoaderEnv(1,seed=seed,scene=scene);replay_ok=replay.scenario_identity()[0]==case['scenario_sha256']
                for frame in case['frames']:
                    replay_ok &= pack(replay)[0].tolist()==frame['state']
                    budget.charge(decisions=1);replay.step(np.array([frame['action']]))
                    replay_ok &= pack(replay)[0].tolist()==frame['next_state']
                    observed=replay.observe()
                    from kessel_experimental.learning_study import observation_vector
                    replay_ok &= observation_vector(observed)==frame['next_observation']
                case.update(family=family,independent_physical_replay=bool(replay_ok),
                    untouched_scope='not present in complete available-evidence seed reservation; external history unknown')
                qualification.append(persist_case(case,OUT,f'qualification-{seed}-{family}'))
        gates=dict(complete=len(qualification)==4,untouched_available_evidence=all(r['seed'] in reservation['reserved'] for r in qualification),
            independent_replay=all(r['independent_physical_replay'] for r in qualification),
            physics=all(r['max_mass_residual_kg']<=1e-5 for r in qualification),
            full_task=all(r['success'] and not r['collision'] for r in qualification),
            predictive_validation=world_report['calibration']['passed'],
            predictive_coverage=all(r['accepted_complete']>=.5*r['measured_predictions'] and r['measured_predictions']>0 for r in qualification),
            accepted_error=all(r['accepted_complete']>0 and r['accepted_high_errors']/r['accepted_complete']<=.1 for r in qualification))
        result['qualification']=dict(cases=qualification,gates=gates,passed=all(gates.values()),
            method='original uncalibrated loader simulator + observed recurrent policy + observed residual ensemble',
            inherits_old_admission=False,field_validation=False,admitted=False,
            reservation_sha256=hashlib.sha256((OUT.parent/'reservation.json').read_bytes()).hexdigest())
        result['complete']=True
    except Exception as error:
        result['error']=f'{type(error).__name__}: {error}'
        result['qualification']=dict(passed=False,complete=False,admitted=False,reason='incomplete study cannot qualify')
    result['cost']=budget.report()
    raw=json.dumps(result,sort_keys=True,indent=2,allow_nan=False).encode()
    size=sum(p.stat().st_size for p in OUT.iterdir() if p.is_file())+len(raw)
    if size>plan['budget']['evidence_bytes']:
        result=dict(result,complete=False,error='evidence cap exhausted',qualification=dict(passed=False,admitted=False))
        raw=json.dumps(result,sort_keys=True,indent=2,allow_nan=False).encode()
    (OUT/'report.json').write_bytes(raw+b'\n')
    print(json.dumps(dict(complete=result['complete'],cost=result['cost'],qualification=result.get('qualification',{}).get('passed'),evidence_bytes=size)))
    if not result['complete']:raise SystemExit(1)


if __name__=='__main__':main()
