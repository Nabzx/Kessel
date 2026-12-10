"""Retained adversarial reward/termination probes, not proficiency episodes."""

import numpy as np

from kessel_training.environment import LoaderEnv,SceneConfig
from kessel_training.rewards import UNITS,calculate


def run(budget):
    reports=[]
    for name in ('idle','oscillate','wall_push','prepared_payload','time_limit_reset'):
        scene=SceneConfig(max_steps=1 if name=='time_limit_reset' else 600)
        env=LoaderEnv(1,seed=7,scene=scene)
        if name=='wall_push':
            env.pose[0,0]=16;env._update_observations(np.array([True]),reset=True)
        if name=='prepared_payload':
            mass=env.pile.mass()[0];env.pile.height[0]*=(mass-1000)/mass;env.payload[0]=1000
            env._assert_finite();env._update_observations(np.array([True]),reset=True)
        frames=[];rejected_step=None
        for i in range(32 if name!='time_limit_reset' else 3):
            action=np.zeros((1,4))
            if name=='wall_push':action[0,0]=1
            if name=='oscillate':action[0,0]=1 if (i//4)%2 else -1
            budget.charge(decisions=1)
            _,reward,term,trunc,info=env.step(action)
            frames.append(dict(action=action[0].tolist(),reward=float(reward[0]),
                delivered_kg=float(env.delivered[0]),carried_kg=float(env.payload[0]),
                pose=env.pose[0].tolist(),terminated=bool(term[0]),truncated=bool(trunc[0]),
                raw_terms={k:float(v[0]) for k,v in info['reward_terms'].items()}))
            if (term|trunc).any():
                try:env.step(action);rejected_step=False
                except (RuntimeError,ValueError):rejected_step=True
                if name=='time_limit_reset':env.reset()
                else:break
        reports.append(dict(name=name,frames=frames,post_boundary_step_rejected=rejected_step,
            raw_return=sum(f['reward'] for f in frames),prepared_start=name in ('wall_push','prepared_payload'),
            full_task_success=False))
    first={k:np.zeros(1) for k in UNITS};first['delivered_kg'][0]=100
    repeated={k:np.zeros(1) for k in UNITS}
    a,_=calculate(first);b,_=calculate(repeated)
    checks=dict(no_repeated_delivery_credit=float(b[0])==0,
        idle_not_profitable=reports[0]['raw_return']<=0,
        oscillation_not_profitable=reports[1]['raw_return']<=0,
        payload_not_a_delivery_reward=reports[3]['raw_return']<=0,
        termination_rejects_additional_steps=all(r['post_boundary_step_rejected'] is not False for r in reports))
    return dict(reports=reports,checks=checks,all_passed=all(checks.values()),
                incremental_credit_first=float(a[0]),incremental_credit_repeat=float(b[0]))
