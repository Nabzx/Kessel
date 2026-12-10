"""Complete observed-episode imitation with no conventional phase features."""

import copy
import gzip
import hashlib
import io
import json
from pathlib import Path
import random
import zipfile

import numpy as np
import torch
from torch.nn.utils.rnn import pack_padded_sequence,pad_packed_sequence,pad_sequence

from kessel_training.controller import ReferenceController
from kessel_training.environment import LoaderEnv,SceneConfig
from .recurrent_ppo import features

LEGACY=Path('docs/phase-11/phase-memory-evidence')


def episode(observed,applied,teacher,metadata):
    x=torch.as_tensor(observed,dtype=torch.float32)
    a=torch.as_tensor(applied,dtype=torch.float32);y=torch.as_tensor(teacher,dtype=torch.float32)
    if metadata.get('partition')!='train':raise ValueError('only training trajectories can enter imitation fitting')
    if x.ndim!=2 or not 1<=len(x)<=600 or x.shape[1]!=65 or a.shape!=(len(x),4) or y.shape!=a.shape:
        raise ValueError('complete observed episode requires 65 features and aligned four-command arrays')
    if not all(torch.isfinite(v).all() for v in (x,a,y)) or (a.abs()>1).any() or (y.abs()>1).any():
        raise ValueError('non-finite or unbounded training data')
    previous=torch.cat((torch.zeros((1,4)),a[:-1]))
    known=torch.ones((len(x),1));known[0]=0
    return dict(inputs=torch.cat((x,previous,known),-1),labels=y,metadata=copy.deepcopy(metadata))


def load_archived_training(root):
    root=Path(root);source=root/LEGACY
    names=('environment.py','controller.py','contracts.py','kinematics.py','dynamics.py','pile.py','rewards.py','wm_state.py','phase_memory.py')
    compatibility={}
    with zipfile.ZipFile(source/'source.zip') as z:
        for name in names:
            archived=z.read('kessel_training/'+name);current=(root/'training/kessel_training'/name).read_bytes()
            if archived!=current:raise ValueError('historical teacher kernel incompatible: '+name)
            compatibility[name]=hashlib.sha256(current).hexdigest()
    result=[];audit=[]
    with zipfile.ZipFile(source/'artifacts.zip') as z:
        for seed in range(19000,19032):
            name=f'teacher-{seed}.json.gz';compressed=z.read(name)
            if hashlib.sha256(compressed).hexdigest()!=z.read(name+'.sha256').decode().strip():raise ValueError('teacher member digest differs')
            with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:raw=stream.read(16*1024**2+1)
            if len(raw)>16*1024**2:raise ValueError('teacher decoded cap')
            value=json.loads(raw);data=value['data'];records=value['records'];case=value['case']
            if value['identity']['actor']!='reference_teacher' or case['seed']!=seed or not len(data)==len(records)==case['steps']:
                raise ValueError('teacher episode identity/length differs')
            if case['initial_payload_kg']!=0:raise ValueError('prepared starts cannot masquerade as full-cycle demonstrations')
            if any(d['action']!=r['action'] for d,r in zip(data,records)):raise ValueError('teacher label differs from applied command')
            # Historical clean channels use precisely the same 65-feature scales.
            if any(any(v!=1 for v in d['features'][40:]) for d in data):raise ValueError('legacy masking convention differs')
            digest=hashlib.sha256(compressed).hexdigest()
            result.append(episode([d['features'] for d in data],[r['action'] for r in records],
                [d['action'] for d in data],dict(partition='train',seed=seed,member=name,source_sha256=digest)))
            audit.append(dict(seed=seed,member=name,sha256=digest,decisions=len(data),
                delivered_kg=case['delivered_kg'],full_success=case['full_success'],reason=case['reason'],
                tip_label_rows=sum(d['action'][3]<-.5 for d in data),phase_feature_count=0))
    return result,dict(compatibility=compatibility,episodes=audit,teacher_rows=sum(len(e['labels']) for e in result),
        successful_deliveries=sum(a['full_success'] for a in audit),historical_teacher_queries=sum(len(e['labels']) for e in result),
        current_teacher_queries=0,scope='only teacher-19000..19031 training members; no historical validation or final member read')


def forward_episodes(policy,episodes):
    if not episodes or len(episodes)>16:raise ValueError('bounded complete episode batch required')
    if any(e['metadata']['partition']!='train' for e in episodes):raise ValueError('evaluation data cannot fit imitation')
    lengths=torch.tensor([len(e['inputs']) for e in episodes],dtype=torch.int64)
    inputs=pad_sequence([e['inputs'] for e in episodes]);labels=pad_sequence([e['labels'] for e in episodes])
    packed=pack_padded_sequence(inputs,lengths,enforce_sorted=False)
    encoded,_=policy.encoder.gru(packed)
    hidden,_=pad_packed_sequence(encoded,total_length=len(inputs))
    action=policy.actor(hidden).tanh()
    valid=torch.arange(len(inputs))[:,None]<lengths[None,:]
    return action,labels,valid


def supervised_loss(predicted,target,valid):
    weights=valid.to(predicted.dtype)*(1+3*(target[...,3]<-.5))
    if not bool(valid.any()):raise ValueError('no observed training targets')
    return ((predicted-target).square().mean(-1)*weights).sum()/weights.sum()


@torch.no_grad()
def action_audit(policy,episodes,budget):
    sums=torch.zeros(4,dtype=torch.float64);rows=0
    for start in range(0,len(episodes),2):
        batch=episodes[start:start+2];count=sum(len(e['labels']) for e in batch)
        budget.charge(model_rows=count)
        predicted,target,valid=forward_episodes(policy,batch)
        sums+=(predicted[valid]-target[valid]).double().square().sum(0);rows+=count
    return dict(rows=rows,command_rmse=(sums/rows).sqrt().tolist(),teacher_forced=True,
                qualification=False,complete_training_episodes=True)


def fit(policy,optimiser,archived,aggregate,updates,rng,budget,progress):
    curve=[]
    for step in range(updates):
        selected=[rng.choice(archived),rng.choice(aggregate)] if aggregate else rng.sample(archived,2)
        count=sum(len(e['labels']) for e in selected);budget.charge(updates=1,model_rows=count)
        predicted,target,valid=forward_episodes(policy,selected)
        loss=supervised_loss(predicted,target,valid)
        if not torch.isfinite(loss):raise FloatingPointError('non-finite complete-cycle fit')
        optimiser.zero_grad(set_to_none=True);loss.backward()
        norm=torch.nn.utils.clip_grad_norm_(policy.parameters(),1,error_if_nonfinite=True);optimiser.step()
        if not all(torch.isfinite(p).all() for p in policy.parameters()):raise FloatingPointError('non-finite imitation weights')
        curve.append(dict(update=step,rows=count,loss=float(loss.detach()),gradient_norm=float(norm),
                          training_members=[e['metadata'] for e in selected]))
        progress(curve,policy,optimiser,rng)
    return curve


@torch.no_grad()
def aggregate_episode(policy,seed,beta,budget):
    env=LoaderEnv(1,seed=seed,scene=SceneConfig(randomise=True));teacher=ReferenceController(1)
    hidden=None;previous=torch.zeros((1,1,4));known=torch.zeros((1,1),dtype=torch.bool);reset=torch.ones_like(known)
    rng=random.Random(seed);rows=[];labels=[];applied=[];frames=[];teacher_applied=0
    while True:
        observed=env.observe();encoded=features(observed)
        budget.charge(model_rows=1,teacher_queries=1)
        proposal=policy(encoded[None],previous,known,reset,hidden);hidden=proposal['hidden']
        learner=proposal['mean'][0,0].tanh().numpy();target=teacher.act(observed)[0]
        use_teacher=rng.random()<beta;action=target if use_teacher else learner
        rows.append(encoded[0].tolist());labels.append(target.tolist());applied.append(action.tolist())
        teacher_applied+=int(use_teacher)
        budget.charge(decisions=1);_,reward,term,trunc,_=env.step(action[None])
        frames.append(dict(observed_features=rows[-1],teacher_label=labels[-1],applied_action=applied[-1],
            teacher_applied=use_teacher,reward=float(reward[0]),delivered_kg=float(env.delivered[0])))
        previous=torch.tensor([[action.tolist()]],dtype=torch.float32);known[:]=True;reset[:]=False
        if (term|trunc).any():break
    metadata=dict(partition='train',seed=seed,kind='learner-visited teacher-labelled',beta=beta)
    return episode(rows,applied,labels,metadata),dict(seed=seed,beta=beta,decisions=len(rows),
        teacher_queries=len(rows),teacher_applied_decisions=teacher_applied,learner_only=False,
        success=str(env.reason[0])=='success',reason=str(env.reason[0]),delivered_kg=float(env.delivered[0]),frames=frames)
