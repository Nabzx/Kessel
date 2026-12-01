"""Noise-balanced load mixtures with strictly causal stability features."""
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from kessel_training import checkpoints
from .sensor_load_mixture import LoadMixture, prepare_load
from .sensor_speed_variant import SpeedVariant
from .sensor_temporal_geometry import gather, window_indices
from .sensor_temporal_model import validate, load as load_temporal
from .study_tools import sha

SEEDS = (907,1009,1103)


def stability(history,present):
    loads = history[:,:,8]; count = present.sum(axis=1); mean = (loads*present).sum(axis=1)/count
    times = -.1*np.arange(6); tm = (present*times).sum(axis=1)/count; centred = times[None,:]-tm[:,None]
    slope = (centred*(loads-mean[:,None])*present).sum(axis=1)/np.maximum((centred**2*present).sum(axis=1),1e-12)
    std = np.sqrt(((loads-mean[:,None])**2*present).sum(axis=1)/count)
    residual = loads-(mean[:,None]+slope[:,None]*centred); rms = np.sqrt((residual**2*present).sum(axis=1)/count)
    pairs = present[:,:-1]&present[:,1:]; increments = loads[:,:-1]-loads[:,1:]; denominator = np.maximum(pairs.sum(axis=1),1)
    return np.column_stack((std/50,rms/20,np.where(present[:,1],increments[:,0],0)/50,slope*.1/50,
        ((increments>5)&pairs).sum(axis=1)/denominator,((increments < -5)&pairs).sum(axis=1)/denominator,count/6,(loads[:,0]-mean)/50)).astype(np.float32)


def prepare_noise(history,actions,present,frozen):
    p = prepare_load(history,actions,present,frozen); p['features'] = np.column_stack((p['features'],stability(history,present))).astype(np.float32)
    return p


def prepared_noise_data(data,frozen,budget):
    indices = window_indices(data); parts = {k:[] for k in ('features','proposals','reference','disagreement','input_usable','expected_errors')}
    for start in range(0,len(indices),512):
        budget.check(); h,a,p = gather(data,indices[start:start+512]); result = prepare_noise(h,a,p,frozen)
        for k in parts: parts[k].append(result[k])
    return {k:np.concatenate(v) for k,v in parts.items()},indices


class NoiseMixture(LoadMixture):
    def __init__(self,frozen):
        nn.Module.__init__(self); self.frozen = frozen; self.members = nn.ModuleList()
        for p in frozen.model.parameters(): p.requires_grad_(False)
        for seed in SEEDS:
            torch.manual_seed(seed); head = nn.Sequential(nn.Linear(179,64),nn.SiLU(),nn.Linear(64,32),nn.SiLU(),nn.Linear(32,4))
            nn.init.zeros_(head[-1].weight); nn.init.zeros_(head[-1].bias); self.members.append(head)

    def predict_prepared(self,prepared):
        result = super().predict_prepared(prepared); result['source'] = 'noise_balanced_causal_stability_load_mixture'
        result['known_priors'] = [*result['known_priors'],'past-only stability statistics']; return result

    def predict(self,history,actions,present):
        history,actions,present = validate(history,actions,present)
        return self.predict_prepared(prepare_noise(history,actions,present,self.frozen))


def fit(prepared,target,recording_ids,episodes,noisy,budget,frozen):
    model = NoiseMixture(frozen); main = [e for e in episodes if e['id']%5!=0]; strata = {}
    for name,flag in (('noisy',True),('clean',False)):
        strata[name] = [e for e in main if bool(noisy[e['start']])==flag]
        if not strata[name]: raise ValueError('both fixed training strata required')
    for e in episodes:
        if not np.all(noisy[e['start']:e['stop']]==noisy[e['start']]): raise ValueError('noise stratum changes inside recording')
    x = torch.as_tensor(prepared['features']); proposals = torch.as_tensor(prepared['proposals'],dtype=torch.float32); y = torch.as_tensor(target[:,8],dtype=torch.float32); histories = []
    for member,seed in zip(model.members,SEEDS):
        rng = np.random.default_rng(seed); pools = {}; draws = {}
        for name,es in strata.items():
            chosen = rng.integers(0,len(es),len(es)); draws[name] = [es[i]['id'] for i in chosen]
            pools[name] = np.concatenate([np.arange(es[i]['start'],es[i]['stop']) for i in chosen])
            if np.any(recording_ids[pools[name]]%5==0) or not np.all(noisy[pools[name]]==(name=='noisy')): raise AssertionError('sampler stratum/fold differs')
        optimiser = torch.optim.Adam(member.parameters(),lr=.001); history = []
        for step in range(750):
            budget.charge('updates'); rows = np.r_[rng.choice(pools['noisy'],128,replace=True),rng.choice(pools['clean'],128,replace=True)]
            prediction = (F.softmax(member(x[rows]),dim=1)*proposals[rows]).sum(dim=1); loss = F.mse_loss(prediction/50,y[rows]/50)
            if not torch.isfinite(loss): raise FloatingPointError('nonfinite balanced load loss')
            optimiser.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(member.parameters(),1.,error_if_nonfinite=True); optimiser.step()
            history.append(dict(update=step+1,loss=float(loss.detach())))
        histories.append(dict(seed=seed,episode_draws=draws,noisy_rows=750*128,clean_rows=750*128,history=history))
    model.eval()
    return model,dict(kind='sensor_noise_load_mixture_v1',input_dimension=179,updates=2250,
        main_episode_ids=[e['id'] for e in main],reserved_episode_ids=[e['id'] for e in episodes if e['id']%5==0],
        strata_episode_ids={k:[e['id'] for e in v] for k,v in strata.items()},members=histories,
        observed_targets_unchanged=True,physical_training_labels=False,noise_metadata_only_for_training_sampler=True,physical_queries=0,policy_queries=0)


def save(path,model,metadata): return checkpoints.save(path,dict(kind='sensor_noise_load_mixture_v1',weights=model.state_dict(),metadata=metadata))


def load(path,temporal_path,base_path):
    payload = checkpoints.load(path)
    if payload['kind']!='sensor_noise_load_mixture_v1': raise ValueError('noise mixture checkpoint kind differs')
    meta = payload['metadata']
    if sha(temporal_path.read_bytes())!=meta['temporal_checkpoint_sha256'] or sha(base_path.read_bytes())!=meta['base_checkpoint_sha256']: raise ValueError('frozen source checkpoints differ')
    temporal,_ = load_temporal(temporal_path,base_path); model = NoiseMixture(SpeedVariant(temporal,'blend50')); model.load_state_dict(payload['weights']); model.eval()
    if not all(torch.isfinite(p).all() for p in model.parameters()): raise ValueError('nonfinite noise mixture weights')
    return model,meta
