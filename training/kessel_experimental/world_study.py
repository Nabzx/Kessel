"""Observed residual dynamics and matched one/three-step diagnostic evaluation."""

import copy
import math
import random

import numpy as np
import torch
from torch import nn

from .recurrent import ObservedDynamics
from .recordings import saved_recordings
from .scoring import canonical_observation

SCALE=torch.tensor([12,4.2,1,1,2,0.6,1.1,1,3500,20,6,5,1,60,1]+[1.5]*25+[1]*25)
DELTA=torch.tensor([.05,.05,.05,.05,.05,.02,.02,.02,50,.05,.05,.1,1,.1,.05]+[.05]*25)


class SequenceDynamics(nn.Module):
    """Learned observed residuals with explicit bounds, clock and heading priors."""
    def __init__(self):
        super().__init__();self.model=ObservedDynamics(32)

    def forward(self,history,previous,known,reset,proposed,hidden=None):
        prediction=self.model((history/SCALE).clamp(-5,5),previous,known,reset,proposed,hidden)
        raw=history[...,:40]+prediction['numeric_mean']*DELTA
        direction=raw[...,2:4]
        direction=direction/torch.linalg.vector_norm(direction,dim=-1,keepdim=True).clamp_min(1e-8)
        # Bounds are declared priors, not learned collision/material dynamics.
        low=raw.new_tensor([-1.5,-.6,-.1,-.7,0])
        high=raw.new_tensor([2,.6,1.1,1,3500])
        bounded=raw[...,4:9].clamp(low,high)
        numeric=torch.cat((raw[...,:2],direction,bounded,raw[...,9:11],raw[...,11:12].clamp_min(0),
            prediction['freshness_logit'].sigmoid()[...,None],history[...,13:14]+.1,
            raw[...,14:15].clamp(0,1),raw[...,15:40].clamp_min(0)),dim=-1)
        return dict(prediction,numeric_mean=numeric,
                    numeric_log_std=prediction['numeric_log_std']+DELTA.log())


def mean_observation(prediction):
    return torch.cat((prediction['numeric_mean'],prediction['range_logits'].sigmoid()),dim=-1)


def dataset(directory):
    partitions={p:[] for p in ('train','validation','test')};trajectories=[]
    for entry,trace in saved_recordings(directory):
        if entry['forecasts_enabled']:continue # Paired on/off states are duplicates.
        seed=entry['case']['seed']
        partition={207419:'train',207422:'validation',19020:'test'}[seed]
        obs=[];actions=[]
        for frame in trace['frames']:
            p,h,m=canonical_observation(frame['observation']);obs.append(p+h+m)
            if 'action' in frame:actions.append(frame['action'])
        observations=torch.tensor(obs,dtype=torch.float32);commands=torch.tensor(actions,dtype=torch.float32)
        trajectories.append(dict(partition=partition,id=entry['id'],source_sha256=entry['sha256'],
            scenario_id=trace['scenario']['initial_state_sha256'],seed=seed,family=trace['family'],
            pattern=trace['pattern'],observations=observations,actions=commands,
            times=[f['t_s'] for f in trace['frames']],frames=trace['frames']))
        partitions[partition].append(dict(trajectory_id=entry['id'],scenario_id=trace['scenario']['initial_state_sha256'],
            seed=seed,source_sha256=entry['sha256'],prior_use='consumed'))
    return trajectories,partitions


def indices(trajectories,partition):
    result=[]
    for j,t in enumerate(trajectories):
        if t['partition']!=partition:continue
        for i in range(5,len(t['actions'])-2):
            if all(abs(t['times'][k+1]-t['times'][k]-.1)<1e-7 for k in range(i-5,i+3)):
                result.append((j,i))
    return result


def batch(trajectories,items):
    histories=[];previous=[];proposals=[];targets=[]
    for j,i in items:
        t=trajectories[j];histories.append(t['observations'][i-5:i+1]);proposals.append(t['actions'][i-5:i+3])
        previous.append(torch.cat((torch.zeros((1,4)),t['actions']))[i-5:i+1])
        targets.append(t['observations'][i+1:i+4])
    history=torch.stack(histories,dim=1);prior=torch.stack(previous,dim=1)
    proposed=torch.stack(proposals,dim=1);target=torch.stack(targets,dim=1)
    known=torch.ones(history.shape[:2],dtype=torch.bool);reset=torch.zeros_like(known)
    for column,(_,i) in enumerate(items):
        if i==5:known[0,column]=False;reset[0,column]=True
    return history,prior,known,reset,proposed,target


def rollout(model,data,*,teacher_forced):
    history,prior,known,reset,proposed,target=data
    prediction=model(history,prior,known,reset,proposed[:6]);outputs=[{k:v[-1:] if isinstance(v,torch.Tensor) and k!='hidden' else v for k,v in prediction.items()}]
    hidden=prediction['hidden']
    for step in range(1,3):
        current=target[step-1:step] if teacher_forced else mean_observation(outputs[-1])
        prediction=model(current,proposed[4+step:5+step],torch.ones_like(known[:1]),
            torch.zeros_like(reset[:1]),proposed[5+step:6+step],hidden)
        outputs.append(prediction);hidden=prediction['hidden']
    return outputs


def fit_models(trajectories,plan,budget,progress=None):
    items=indices(trajectories,'train');models={};curves={}
    steps=plan['hyperparameters']['updates_per_member'];size=plan['hyperparameters']['batch_size']
    for objective in ('one_step','multi_step'):
        models[objective]=[];curves[objective]=[]
        for seed in plan['hyperparameters']['ensemble_seeds']:
            torch.manual_seed(seed);model=SequenceDynamics();optimiser=torch.optim.Adam(model.parameters(),lr=0.0003)
            rng=random.Random(seed);curve=[]
            for update in range(steps):
                selected=[rng.choice(items) for _ in range(size)];data=batch(trajectories,selected)
                # Both arms pay for identical full rollouts. The one-step arm
                # discards later losses rather than receiving a larger batch.
                budget.charge(updates=1,model_rows=8*size)
                outputs=rollout(model,data,teacher_forced=False)
                losses=[ObservedDynamics.loss(p,data[-1][i:i+1])['loss'] for i,p in enumerate(outputs)]
                loss=losses[0] if objective=='one_step' else sum(losses)/3
                optimiser.zero_grad(set_to_none=True);loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(),1,error_if_nonfinite=True);optimiser.step()
                curve.append(dict(update=update,loss=float(loss.detach()),horizon_losses=[float(v.detach()) for v in losses]))
                if progress is not None:progress(objective,seed,curve,model)
            model.eval();models[objective].append(model);curves[objective].append(dict(seed=seed,curve=curve))
    return models,curves


def numeric_error(pred,target):
    diff=pred-target
    mask=target[...,40:65]>0.5;heights=(diff[...,15:40].abs()*mask).sum(-1)/mask.sum(-1).clamp_min(1)
    high=(torch.linalg.vector_norm(diff[...,:2],dim=-1)>.05)|(diff[...,4].abs()>.05)|(diff[...,8].abs()>50)
    high|=(mask.any(-1)&(heights>.05))
    return dict(position_m=torch.linalg.vector_norm(diff[...,:2],dim=-1),speed_m_s=diff[...,4].abs(),
        carried_kg=diff[...,8].abs(),height_mae_m=heights,high_error=high)


@torch.no_grad()
def evaluate(models,trajectories,partition,budget,*,stride=4):
    # Fixed traversal/stride, not selected by success or prediction quality.
    items=indices(trajectories,partition)[::stride];rows=[]
    for start in range(0,len(items),32):
        subset=items[start:start+32];data=batch(trajectories,subset)
        for objective,members in models.items():
            for forcing in (True,False):
                budget.charge(model_rows=len(members)*8*len(subset))
                predictions=[rollout(m,data,teacher_forced=forcing) for m in members]
                for horizon in range(3):
                    numeric=torch.stack([p[horizon]['numeric_mean'][0] for p in predictions])
                    mean=numeric.mean(0);target=data[-1][horizon]
                    standard=torch.stack([p[horizon]['numeric_log_std'][0].exp() for p in predictions])
                    variance=(standard.square()+numeric.square()).mean(0)-mean.square()
                    interval_std=variance.clamp_min(0).sqrt()
                    disagreement=numeric[...,8].std(0,unbiased=False)
                    mask=data[-1][horizon,:,40:]
                    predicted_mask=torch.stack([p[horizon]['range_logits'][0].sigmoid() for p in predictions]).mean(0)
                    predicted_fresh=torch.stack([p[horizon]['freshness_logit'][0].sigmoid() for p in predictions]).mean(0)
                    prediction=torch.cat((mean,mask),dim=-1);errors=numeric_error(prediction,data[-1][horizon])
                    for column,(j,i) in enumerate(subset):
                        trajectory=trajectories[j]
                        current=trajectory['frames'][i];following=trajectory['frames'][i+horizon+1]
                        transfer=following['state'][7]-current['state'][7]
                        rows.append(dict(objective=objective,teacher_forced=forcing,horizon=horizon+1,
                            trajectory=trajectory['id'],decision=i,seed=trajectory['seed'],family=trajectory['family'],
                            pattern=trajectory['pattern'],source_sha256=trajectory['source_sha256'],
                            input_usable=bool(data[0][-1,column,40:].any()) and float(data[0][-1,column,11])<=.2,
                            load_disagreement=float(disagreement[column]),
                            validity_brier=float((predicted_mask[column]-mask[column]).square().mean()),
                            freshness_brier=float((predicted_fresh[column]-data[-1][horizon,column,12]).square()),
                            interval_load_width_kg=float(3.92*interval_std[column,8]),
                            interval_load_covered=bool(abs(mean[column,8]-target[column,8])<=1.96*interval_std[column,8]),
                            interval_kind='uncalibrated Gaussian-mixture moment interval; not a calibrated probability',
                            transfer_event=abs(transfer)>5,stopping_event=abs(following['state'][3])<.03,
                            slip_event=following['state'][14]>.1,missing_range_event=not bool(mask[column].any()),
                            errors={k:bool(v[column]) if k=='high_error' else float(v[column]) for k,v in errors.items()}))
    return rows


def calibrate(rows,minimum_coverage=0.5,maximum_error=0.1):
    selected=[r for r in rows if r['objective']=='multi_step' and not r['teacher_forced'] and r['horizon']==1]
    scores=sorted({r['load_disagreement'] for r in selected});tradeoffs=[]
    for threshold in scores:
        accepted=[r for r in selected if r['load_disagreement']<=threshold]
        risk=sum(r['errors']['high_error'] for r in accepted)/len(accepted)
        tradeoffs.append(dict(threshold=threshold,coverage=len(accepted)/len(selected),accepted=len(accepted),high_error_fraction=risk))
    feasible=[t for t in tradeoffs if t['coverage']>=minimum_coverage and t['high_error_fraction']<=maximum_error]
    chosen=max(feasible,key=lambda t:t['coverage'],default=None)
    return dict(threshold=chosen['threshold'] if chosen else None,passed=chosen is not None,
        minimum_coverage=minimum_coverage,maximum_error=maximum_error,validation_rows=len(selected),
        tradeoffs=tradeoffs,score_kind='empirical ensemble load disagreement, not probability')
