"""Observed recurrent PPO, explicit final-state bootstrap and sequence burn-in."""

import copy
from dataclasses import asdict

import numpy as np
import torch

from kessel_training.checkpoints import environment_state,restore_environment
from kessel_training.ppo import PPOConfig,advantages
from .recurrent import log_probability

SCALES=torch.tensor([12,4.2,1,1,2,0.6,1.1,1,3500,20,6,5,1,60,1],dtype=torch.float32)


def features(observation):
    if set(observation)!={'proprio','local_height_m','range_valid'}:raise ValueError('observed channels only')
    p,h,m=(torch.as_tensor(observation[k],dtype=torch.float32) for k in ('proprio','local_height_m','range_valid'))
    if p.ndim!=2 or p.shape[1]!=15 or h.shape!=(len(p),5,5) or m.shape!=h.shape:
        raise ValueError('observed feature shape differs')
    if not all(torch.isfinite(v).all() for v in (p,h,m)) or not ((m==0)|(m==1)).all():
        raise ValueError('finite observations and binary masks required')
    return torch.cat((p/SCALES,(h*m).flatten(1)/1.5,m.flatten(1)),dim=-1).clamp(-5,5)


class Collector:
    def __init__(self,env,policy,generator):
        self.env,self.policy,self.generator=env,policy,generator
        self.hidden=torch.zeros((1,env.num_envs,policy.encoder.hidden))
        self.previous=torch.zeros((env.num_envs,4))
        self.known=torch.zeros(env.num_envs,dtype=torch.bool)
        self.reset=torch.ones(env.num_envs,dtype=torch.bool)
        self.decisions=0

    @torch.no_grad()
    def collect(self,steps):
        if type(steps) is not int or not 1<=steps<=64:raise ValueError('bounded rollout length required')
        initial=self.hidden.clone();columns={k:[] for k in ('observations','previous_actions','known','reset',
            'latent','log_probability','values','next_values','rewards','raw_rewards','terminated','truncated')}
        episodes=[];raw_terms={};neural_rows=0
        for _ in range(steps):
            observed=features(self.env.observe())
            prediction=self.policy(observed[None],self.previous[None],self.known[None],self.reset[None],self.hidden)
            sample=self.policy.sample(prediction,generator=self.generator)
            action=sample['action'][0]
            next_observation,reward,term,trunc,info=self.env.step(action.numpy())
            final=self.policy(features(next_observation)[None],action[None],
                torch.ones_like(self.known)[None],torch.zeros_like(self.reset)[None],prediction['hidden'])
            neural_rows+=2*self.env.num_envs
            raw=info.get('training_reward',{}).get('raw_delivery_reward',reward)
            row=dict(observations=observed,previous_actions=self.previous,known=self.known,reset=self.reset,
                latent=sample['latent'][0],log_probability=sample['log_probability'][0],values=prediction['value'][0],
                next_values=final['value'][0],rewards=torch.as_tensor(reward,dtype=torch.float32),
                raw_rewards=torch.as_tensor(raw,dtype=torch.float32),terminated=torch.as_tensor(term),truncated=torch.as_tensor(trunc))
            for key,value in row.items():columns[key].append(value.clone())
            for key,value in info['reward_terms'].items():raw_terms[key]=raw_terms.get(key,0)+float(value.sum())
            done=term|trunc
            for slot in np.flatnonzero(done):
                episodes.append({k:v[slot].item() for k,v in info['metrics'].items()})
            self.hidden=prediction['hidden'].clone()
            self.previous=action.clone();self.known=torch.ones_like(self.known);self.reset=torch.as_tensor(done.copy())
            if done.any():
                self.env.reset(mask=done)
                self.previous[done]=0;self.known[done]=False
            self.decisions+=self.env.num_envs
        return dict(**{k:torch.stack(v) for k,v in columns.items()},initial_hidden=initial,
                    episodes=episodes,raw_terms=raw_terms,neural_rows=neural_rows)

    def state_dict(self):
        return copy.deepcopy(dict(version='observed-recurrent-collector-1',environment=environment_state(self.env),
            hidden=self.hidden,previous=self.previous,known=self.known,reset=self.reset,
            decisions=self.decisions,generator=self.generator.get_state()))

    def restore(self,saved):
        if saved['version']!='observed-recurrent-collector-1':raise ValueError('collector version differs')
        if saved['hidden'].shape!=self.hidden.shape or saved['previous'].shape!=self.previous.shape:
            raise ValueError('collector shape differs')
        restore_environment(self.env,saved['environment'])
        for key in ('hidden','previous','known','reset','decisions'):setattr(self,key,copy.deepcopy(saved[key]))
        self.generator.set_state(saved['generator'])


class RecurrentPPO:
    def __init__(self,policy,config=None,*,burn_in=4,minibatch_envs=4):
        self.policy=policy;self.config=config or PPOConfig(epochs=2)
        if type(burn_in) is not int or not 0<=burn_in<64 or type(minibatch_envs) is not int or minibatch_envs<1:
            raise ValueError('bounded burn-in and sequence minibatch required')
        self.burn_in,self.minibatch_envs=burn_in,minibatch_envs
        self.optimiser=torch.optim.Adam(policy.parameters(),lr=self.config.learning_rate,eps=1e-5)

    def update(self,rollout,generator):
        snapshot=copy.deepcopy(self.policy.state_dict());opt=copy.deepcopy(self.optimiser.state_dict());rng=generator.get_state().clone()
        try:return self._update(rollout,generator)
        except (ValueError,RuntimeError,FloatingPointError):
            self.policy.load_state_dict(snapshot);self.optimiser.load_state_dict(opt);generator.set_state(rng)
            self.optimiser.zero_grad(set_to_none=True);raise

    def _update(self,r,generator):
        cfg=self.config;t,n=r['rewards'].shape;b=self.burn_in
        if b>=t:raise ValueError('burn-in must leave scored rows')
        advantage,returns=advantages(r['rewards'],r['values'],r['next_values'],r['terminated'],r['truncated'],cfg.gamma,cfg.gae_lambda)
        scored=advantage[b:];advantage=(advantage-scored.mean())/(scored.std(unbiased=False)+1e-8)
        records=[];stopped=False;forward_rows=0
        for _ in range(cfg.epochs):
            order=torch.randperm(n,generator=generator)
            for start in range(0,n,self.minibatch_envs):
                slots=order[start:start+self.minibatch_envs];hidden=r['initial_hidden'][:,slots].detach()
                inputs=[r[k][:,slots] for k in ('observations','previous_actions','known','reset')]
                if b:
                    with torch.no_grad():warm=self.policy(*(v[:b] for v in inputs),hidden)
                    hidden=warm['hidden'].detach()
                prediction=self.policy(*(v[b:] for v in inputs),hidden)
                forward_rows+=t*len(slots)
                logp=log_probability(prediction['mean'],prediction['log_std'],r['latent'][b:,slots])
                log_ratio=logp-r['log_probability'][b:,slots];ratio=log_ratio.exp()
                if not torch.isfinite(ratio).all():raise FloatingPointError('non-finite recurrent ratio')
                kl=(ratio-1-log_ratio).mean()
                if kl.detach()>cfg.target_kl:stopped=True;break
                adv=advantage[b:,slots].detach()
                policy_loss=-torch.minimum(adv*ratio,adv*ratio.clamp(1-cfg.clip,1+cfg.clip)).mean()
                value_loss=0.5*(prediction['value']-returns[b:,slots].detach()).square().mean()
                entropy=-self.policy.sample(prediction,generator=generator)['log_probability'].mean()
                loss=policy_loss+cfg.value_weight*value_loss-cfg.entropy_weight*entropy
                if not torch.isfinite(loss):raise FloatingPointError('non-finite recurrent objective')
                self.optimiser.zero_grad(set_to_none=True);loss.backward()
                grad=torch.nn.utils.clip_grad_norm_(self.policy.parameters(),cfg.max_grad_norm,error_if_nonfinite=True)
                self.optimiser.step()
                if not all(torch.isfinite(p).all() for p in self.policy.parameters()):raise FloatingPointError('non-finite recurrent parameters')
                records.append(dict(policy_loss=float(policy_loss.detach()),value_loss=float(value_loss.detach()),
                    kl=float(kl.detach()),entropy=float(entropy.detach()),gradient_norm=float(grad),
                    scored_rows=(t-b)*len(slots),burn_in_rows=b*len(slots)))
            if stopped:break
        return dict(minibatch_updates=len(records),kl_stopped=stopped,neural_rows=forward_rows,
                    configuration=asdict(cfg),burn_in=b,records=records)
