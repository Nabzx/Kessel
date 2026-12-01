"""Load-only learned mixtures of frozen and explicitly conventional proposals."""
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from kessel_training import checkpoints
from .sensor_speed_variant import SpeedVariant, prepare_speed
from .sensor_temporal_geometry import gather, window_indices, load_trend
from .sensor_temporal_model import validate, load as load_temporal
from .study_tools import sha

SEEDS = (607,709,811)


def prepare_load(history,actions,present,frozen):
    p = prepare_speed(history,actions,present,frozen.model.base)
    reference = frozen.predict_prepared(p)
    mean = (history[:,:,8]*present).sum(axis=1)/present.sum(axis=1)
    proposals = np.clip(np.column_stack((reference['observation'][:,8],history[:,0,8],mean,load_trend(history,present))),0,3500)
    return dict(features=p['load'],proposals=proposals,reference=reference['observation'],
        disagreement=reference['disagreement'],input_usable=reference['input_usable'],expected_errors=reference['expected_errors'])


def prepared_load_data(data,frozen,budget):
    indices = window_indices(data); parts = {k:[] for k in ('features','proposals','reference','disagreement','input_usable','expected_errors')}
    for start in range(0,len(indices),512):
        budget.check(); h,a,p = gather(data,indices[start:start+512]); prepared = prepare_load(h,a,p,frozen)
        for key in parts: parts[key].append(prepared[key])
    return {k:np.concatenate(v) for k,v in parts.items()},indices


class LoadMixture(nn.Module):
    def __init__(self,frozen):
        super().__init__(); self.frozen = frozen; self.members = nn.ModuleList()
        for p in frozen.model.parameters(): p.requires_grad_(False)
        for seed in SEEDS:
            torch.manual_seed(seed)
            head = nn.Sequential(nn.Linear(171,32),nn.SiLU(),nn.Linear(32,32),nn.SiLU(),nn.Linear(32,4))
            nn.init.zeros_(head[-1].weight); nn.init.zeros_(head[-1].bias); self.members.append(head)

    @torch.no_grad()
    def predict_prepared(self,prepared):
        x = torch.as_tensor(prepared['features']); weights = torch.stack([F.softmax(m(x),dim=1) for m in self.members]).mean(dim=0).numpy().astype(float)
        observation = prepared['reference'].copy(); observation[:,8] = np.clip((weights*prepared['proposals']).sum(axis=1),0,3500)
        return dict(observation=observation,disagreement=prepared['disagreement'],input_usable=prepared['input_usable'],
            expected_errors=prepared['expected_errors'],mixture_weights=weights,load_proposals=prepared['proposals'],
            source='sensor_load_mixture_over_frozen_speed_blend',privileged_inputs=False,
            score_source='unchanged original-model empirical score; recalibrated on reused validation for this load variant',
            known_priors=['frozen sensor forecast','current measured load','mean of available six contiguous loads','six-sample least-squares load trend','rated load bounds'])

    def predict(self,history,actions,present):
        history,actions,present = validate(history,actions,present)
        return self.predict_prepared(prepare_load(history,actions,present,self.frozen))


def fit(prepared,target,recording_ids,episodes,budget,frozen):
    model = LoadMixture(frozen); main = [e for e in episodes if e['id']%5 != 0]; reserved = [e for e in episodes if e['id']%5 == 0]
    x = torch.as_tensor(prepared['features']); proposals = torch.as_tensor(prepared['proposals'],dtype=torch.float32)
    y = torch.as_tensor(target[:,8],dtype=torch.float32); histories = []
    for member,seed in zip(model.members,SEEDS):
        rng = np.random.default_rng(seed); draws = rng.integers(0,len(main),len(main))
        pool = np.concatenate([np.arange(main[i]['start'],main[i]['stop']) for i in draws]); optimiser = torch.optim.Adam(member.parameters(),lr=.001); history = []
        if np.any(recording_ids[pool]%5 == 0): raise AssertionError('reserved training-fold labels entered fitting')
        for step in range(750):
            budget.charge('updates'); rows = rng.choice(pool,256,replace=True)
            prediction = (F.softmax(member(x[rows]),dim=1)*proposals[rows]).sum(dim=1)
            loss = F.mse_loss(prediction/50,y[rows]/50)
            if not torch.isfinite(loss): raise FloatingPointError('nonfinite load mixture loss')
            optimiser.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(member.parameters(),1.,error_if_nonfinite=True); optimiser.step()
            history.append(dict(update=step+1,loss=float(loss.detach())))
        histories.append(dict(seed=seed,episode_draws=[main[i]['id'] for i in draws],history=history))
    model.eval()
    return model,dict(kind='sensor_load_mixture_v1',updates=2250,input_dimension=171,proposal_names=['frozen','current','history_mean','history_trend'],
        main_episode_ids=[e['id'] for e in main],reserved_episode_ids=[e['id'] for e in reserved],members=histories,
        target='next received observed load, not denoised or privileged payload',physical_queries=0,policy_queries=0)


def save(path,model,metadata):
    return checkpoints.save(path,dict(kind='sensor_load_mixture_v1',weights=model.state_dict(),metadata=metadata))


def load(path,temporal_path,base_path):
    payload = checkpoints.load(path)
    if payload['kind'] != 'sensor_load_mixture_v1': raise ValueError('load mixture checkpoint kind differs')
    meta = payload['metadata']
    if sha(temporal_path.read_bytes()) != meta['temporal_checkpoint_sha256'] or sha(base_path.read_bytes()) != meta['base_checkpoint_sha256']:
        raise ValueError('frozen source checkpoints differ')
    temporal,_ = load_temporal(temporal_path,base_path); model = LoadMixture(SpeedVariant(temporal,'blend50'))
    model.load_state_dict(payload['weights']); model.eval()
    if not all(torch.isfinite(p).all() for p in model.parameters()): raise ValueError('nonfinite load mixture weights')
    return model,meta
