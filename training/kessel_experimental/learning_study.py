"""Frozen small recurrent learning study and complete outcome comparisons."""

import copy
from dataclasses import asdict
import hashlib
import gzip
import json
import math
from pathlib import Path

import numpy as np
import torch

from kessel_training.controller import ReferenceController
from kessel_training.curriculum import TrainingEnv
from kessel_training.environment import LoaderEnv,SceneConfig
from kessel_training.ppo import PPOConfig
from kessel_training.wm_state import pack
from .qualification import canonical_digest,wilson,paired_bootstrap
from .recurrent import RecurrentPolicy
from .recurrent_ppo import Collector,RecurrentPPO,features
from .scoring import canonical_observation
from .world_study import SequenceDynamics,mean_observation,numeric_error


class NoShapingEnv(TrainingEnv):
    def step(self,actions):
        observation,reward,term,trunc,info=super().step(actions)
        # Disable the stage bonus as well as potential shaping. Stage reset and
        # advancement semantics stay identical, raw delivery reward stays raw.
        return observation,info['training_reward']['raw_delivery_reward'].copy(),term,trunc,info


def weight_hash(policy):
    digest=hashlib.sha256()
    for key,value in sorted(policy.state_dict().items()):digest.update(key.encode());digest.update(value.detach().numpy().tobytes())
    return digest.hexdigest()


def persist_case(case,output,name):
    path=output/(name+'.json.gz')
    if path.exists():raise ValueError('case evidence already exists')
    raw=gzip.compress(json.dumps(case,sort_keys=True,separators=(',',':'),allow_nan=False).encode(),mtime=0)
    path.write_bytes(raw)
    return dict(case,frames=[],trace=path.name,trace_sha256=hashlib.sha256(raw).hexdigest())


def observation_vector(observation):
    p,h,m=canonical_observation({k:v[0].tolist() for k,v in observation.items()})
    return p+h+m


@torch.no_grad()
def forecast_candidates(models,observations,actions,candidates,budget):
    past=observations[-6:];n=len(candidates);t=len(past)
    history=torch.tensor(past,dtype=torch.float32)[:,None,:].expand(t,n,65)
    previous=[];proposed=[];known=[]
    offset=len(observations)-t
    for index in range(offset,len(observations)):
        previous.append(actions[index-1] if index else [0]*4);known.append(index>0)
        proposed.append(actions[index] if index<len(actions) else candidates[0])
    prior=torch.tensor(previous,dtype=torch.float32)[:,None,:].expand(t,n,4)
    current=torch.tensor(proposed,dtype=torch.float32)[:,None,:].expand(t,n,4).clone()
    current[-1]=torch.tensor(candidates,dtype=torch.float32)
    validity=torch.tensor(known)[:,None].expand(t,n)
    reset=torch.zeros_like(validity)
    if offset==0:reset[0]=True
    budget.charge(model_rows=len(models)*t*n)
    outputs=[m(history,prior,validity,reset,current) for m in models]
    prediction=torch.stack([mean_observation(p)[-1] for p in outputs]).mean(0)
    disagreement=torch.stack([p['numeric_mean'][-1,:,8] for p in outputs]).std(0,unbiased=False)
    return prediction,disagreement


def metric_rank(case):
    # No preference for a quicker failure. Last tie favours zero training cost.
    return (int(case['success']),case['delivered_kg'],-int(case['collision']),-case['spilled_kg'],
            -case['cycle_s'] if case['success'] else 0)


def evaluate(policy,seed,scene,budget,*,kind='rl',world=None,threshold=None,ranking=False,retain_frames=False,candidate_count=5):
    if candidate_count not in (1,5):raise ValueError('one applied forecast or five matched ranking candidates required')
    env=LoaderEnv(1,seed=seed,scene=scene);identity=env.scenario_identity()[0]
    reference=ReferenceController(1) if kind=='conventional' else None
    hidden=None;previous=torch.zeros((1,1,4));known=torch.zeros((1,1),dtype=torch.bool)
    reset=torch.ones((1,1),dtype=torch.bool);observations=[];actions=[];frames=[];changes=0
    measured=[];accepted=[];mass=[];neural_start=budget.counts['model_rows'];prediction_rows=[]
    while True:
        observed=env.observe();vector=observation_vector(observed);observations.append(vector)
        with torch.no_grad():
            if reference is not None:base=reference.act(observed)[0].tolist()
            else:
                budget.charge(model_rows=1)
                proposal=policy(features(observed)[None],previous,known,reset,hidden)
                hidden=proposal['hidden'];base=proposal['mean'][0,0].tanh().tolist()
            action=list(base);recorded_forecast=None
            if world is not None:
                candidates=[base]
                if candidate_count==5:
                    for column in (0,3):
                        for delta in (-0.15,0.15):
                            candidate=list(base);candidate[column]=max(-1,min(1,candidate[column]+delta));candidates.append(candidate)
                prediction,disagreement=forecast_candidates(world,observations,actions,candidates,budget)
                usable=any(vector[40:]) and vector[11]<=.2
                allowed=[usable and threshold is not None and float(d)<=threshold for d in disagreement]
                scores=[float(p[8])-0.01*math.hypot(float(p[9]),float(p[10])) for p in prediction]
                selected=max((i for i,ok in enumerate(allowed) if ok),key=lambda i:scores[i],default=0)
                if ranking and selected and scores[selected]>scores[0]+5:
                    action=list(candidates[selected]);changes+=1
                chosen=candidates.index(action)
                recorded_forecast=dict(prediction=prediction[chosen].tolist(),accepted=allowed[chosen],
                    load_disagreement=float(disagreement[chosen]),candidate_actions=candidates,scores=scores,
                    chosen=chosen,ranking_enabled=ranking)
                prediction_rows.append(recorded_forecast)
        state=pack(env)[0].tolist();budget.charge(decisions=1)
        next_observation,reward,term,trunc,info=env.step(np.array([action]))
        next_vector=observation_vector(next_observation);interval=float(env.elapsed[0])-state[10]
        actual=pack(env)[0].tolist();residual=float(env.pile.mass()[0]+env.payload[0]+env.delivered[0]+env.spilled[0]-env.pile.initial_mass[0])
        mass.append(abs(residual))
        if recorded_forecast is not None and abs(interval-.1)<1e-7:
            error=numeric_error(torch.tensor([recorded_forecast['prediction']]),torch.tensor([next_vector]))
            measured.append({k:bool(v[0]) if k=='high_error' else float(v[0]) for k,v in error.items()})
            if recorded_forecast['accepted']:accepted.append(measured[-1])
            recorded_forecast['received_error']=measured[-1]
        elif recorded_forecast is not None:recorded_forecast['received_error']=None
        if retain_frames:
            frames.append(dict(t_s=state[10],state=state,observation=vector,action=action,next_state=actual,
                next_observation=next_vector,reward=float(reward[0]),forecast=recorded_forecast,
                terminated=bool(term[0]),truncated=bool(trunc[0])))
        actions.append(action);previous=torch.tensor([[action]],dtype=torch.float32);known[:]=True;reset[:]=False
        if (term|trunc).any():break
    reason=str(env.reason[0]);success=reason=='success';collision=bool(env.collision_time[0]>=0)
    # NaN is used for absent collision timestamps in the original kernel.
    collision=reason in ('tunnel_wall','tunnel_roof') or reason.startswith('obstacle_')
    return dict(seed=seed,scenario_sha256=identity,scene=asdict(scene),controller=kind,
        checkpoint_sha256=weight_hash(policy) if policy is not None else None,decisions=len(actions),
        success=success,delivered_kg=float(env.delivered[0]),carried_kg=float(env.payload[0]),
        spilled_kg=float(env.spilled[0]),cycle_s=float(env.elapsed[0]),effort_proxy_j=float(env.effort[0]),
        criterion='delivery',passed=success,collision=collision,truncated=bool(trunc[0]),reason=reason,
        refused_predictions=len(prediction_rows)-len(accepted),accepted_complete=len(accepted),
        accepted_high_errors=sum(e['high_error'] for e in accepted),measured_predictions=len(measured),
        max_mass_residual_kg=max(mass),action_changes=changes,neural_rows=budget.counts['model_rows']-neural_start,
        frames=frames)


def train_rl(plan,budget,output,progress):
    all_runs=[];initials={};policy_objects={};hyper=plan['hyperparameters']
    validation_seed=hyper['validation_seed'];test_seed=hyper['test_seed']
    full_scene=SceneConfig(randomise=True)
    for arm in ('curriculum_shaping','no_curriculum','no_shaping'):
        for seed in (7,19,43):
            torch.manual_seed(seed);policy=RecurrentPolicy();initial=copy.deepcopy(policy.state_dict())
            if seed not in initials:
                initials[seed]=persist_case(evaluate(policy,validation_seed,full_scene,budget,retain_frames=True),output,f'initial-validation-{seed}')
            env_class=NoShapingEnv if arm=='no_shaping' else TrainingEnv
            env=env_class(4,seed=seed,scene=full_scene,curriculum=arm!='no_curriculum',shaping=arm!='no_shaping')
            generator=torch.Generator().manual_seed(seed)
            collector=Collector(env,policy,generator)
            algorithm=RecurrentPPO(policy,PPOConfig(epochs=hyper['ppo_epochs']),burn_in=4,minibatch_envs=4)
            curves=[];episodes=[]
            for update in range(hyper['updates_per_run']):
                budget.charge(decisions=64,model_rows=128)
                rollout=collector.collect(16)
                budget.charge(updates=hyper['ppo_epochs'],model_rows=64*hyper['ppo_epochs'])
                stats=algorithm.update(rollout,generator)
                budget.counts['updates']-=hyper['ppo_epochs']-stats['minibatch_updates']
                budget.counts['model_rows']-=64*hyper['ppo_epochs']-stats['neural_rows']
                episodes.extend(rollout['episodes'])
                stage=env.stage
                event=env.consider_advancement(rollout['episodes'],update)
                if event:
                    collector.reset[:]=True;collector.known[:]=False;collector.previous.zero_()
                curves.append(dict(update=update,decisions=collector.decisions,stage=stage,
                    training_return=float(rollout['rewards'].sum()),raw_return=float(rollout['raw_rewards'].sum()),
                    raw_terms=rollout['raw_terms'],ppo=stats,stage_event=event))
                progress(dict(phase='rl',arm=arm,seed=seed,curves=curves,cost=budget.report()),policy,collector,algorithm)
            final_validation=persist_case(evaluate(policy,validation_seed,full_scene,budget,retain_frames=True),output,f'{arm}-{seed}-validation')
            final_state=copy.deepcopy(policy.state_dict())
            use_final=metric_rank(final_validation)>metric_rank(initials[seed])
            if not use_final:policy.load_state_dict(initial)
            name=f'{arm}-{seed}.pt'
            torch.save(dict(arm=arm,seed=seed,selected_final=use_final,initial=initial,final=final_state,
                selected=policy.state_dict(),optimiser=algorithm.optimiser.state_dict(),collector=collector.state_dict()),output/name)
            all_runs.append(dict(arm=arm,seed=seed,initial_validation=initials[seed],final_validation=final_validation,
                selected='final' if use_final else 'initial',checkpoint=name,curves=curves,training_episodes=episodes,
                training_decisions=64*hyper['updates_per_run'],teacher_queries=0,test=None))
            policy_objects[(arm,seed)]=policy
    # Selection for every seed/arm is already frozen before the first test.
    (output/'selection.json').write_text(__import__('json').dumps([{k:r[k] for k in ('arm','seed','selected','checkpoint')} for r in all_runs],indent=2)+'\n')
    for record in all_runs:
        record['test']=persist_case(evaluate(policy_objects[(record['arm'],record['seed'])],test_seed,full_scene,budget,retain_frames=True),
            output,f"{record['arm']}-{record['seed']}-test")
    return all_runs,policy_objects


def train_imitation(budget):
    torch.manual_seed(7);policy=RecurrentPolicy();env=LoaderEnv(1,seed=7,scene=SceneConfig(randomise=True))
    teacher=ReferenceController(1);xs=[];ys=[];previous=[];known=[];reset=[];last=[0]*4;new=True
    for i in range(256):
        observed=env.observe();budget.charge(decisions=1,teacher_queries=1)
        action=teacher.act(observed)[0]
        xs.append(features(observed)[0]);ys.append(torch.tensor(action,dtype=torch.float32));previous.append(torch.tensor(last,dtype=torch.float32))
        known.append(not new);reset.append(new)
        _,_,term,trunc,_=env.step(action[None]);last=action.tolist();new=False
        if (term|trunc).any():env.reset();teacher.reset(np.array([True]));new=True;last=[0]*4
    def shape(rows):
        value=torch.stack(rows) if isinstance(rows[0],torch.Tensor) else torch.tensor(rows)
        return value.reshape(16,16,*value.shape[1:]).transpose(0,1)
    inputs=[shape(v) for v in (xs,previous,known,reset)];target=shape(ys)
    optimiser=torch.optim.Adam(policy.parameters(),lr=.0003);losses=[]
    for _ in range(4):
        budget.charge(updates=1,model_rows=256)
        prediction=policy(*inputs);loss=(prediction['mean'].tanh()-target).square().mean()
        optimiser.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(policy.parameters(),1);optimiser.step()
        losses.append(float(loss.detach()))
    return policy,dict(teacher_queries=256,training_decisions=256,optimiser_updates=4,losses=losses)


def assistance(policy,world,threshold,plan,budget):
    pairs=[]
    for seed in (plan['hyperparameters']['validation_seed'],plan['hyperparameters']['test_seed']):
        shadow=evaluate(policy,seed,SceneConfig(randomise=True),budget,world=world,threshold=threshold,ranking=False,retain_frames=True)
        ranked=evaluate(policy,seed,SceneConfig(randomise=True),budget,world=world,threshold=threshold,ranking=True,retain_frames=True)
        if shadow['scenario_sha256']!=ranked['scenario_sha256']:raise ValueError('unmatched assistance initial state')
        pairs.append(dict(seed=seed,shadow=shadow,ranked=ranked))
    success=[p for p in pairs if p['shadow']['success'] and p['ranked']['success']]
    reductions=[1-p['ranked']['cycle_s']/p['shadow']['cycle_s'] for p in success]
    median=float(np.median(reductions)) if reductions else None
    passed=bool(success) and median>=.1 and all(int(p['ranked']['success'])>=int(p['shadow']['success']) and not p['ranked']['collision'] for p in pairs)
    return dict(pairs=pairs,paired_successes=len(success),median_cycle_reduction=median,passed=passed,
        criterion='no outcome/collision regression and >=10% median paired successful delivery cycle reduction',
        result='demonstrated benefit' if passed else 'no demonstrated benefit',promoted=False)
