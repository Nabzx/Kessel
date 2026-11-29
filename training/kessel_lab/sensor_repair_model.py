"""Causal observed-motion prior with separately trained residual corrections."""
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from kessel_training import checkpoints
from .sensor_model import Member, FLOORS, flatten, features


def causal_prior(current,previous,present):
    current = np.asarray(current,dtype=float); previous = np.asarray(previous,dtype=float); present = np.asarray(present,dtype=bool)
    if current.ndim != 2 or current.shape[1] != 65 or previous.shape != current.shape or present.shape != (len(current),): raise ValueError("causal sensor prior shape differs")
    result = current.copy(); result[:,:2] += .1*current[:,4,None]*current[:,[3,2]]
    result[:,4] = np.clip(current[:,4]+np.where(present,current[:,4]-previous[:,4],0),-1.5,2)
    result[:,8] = np.clip(current[:,8]+np.where(present,current[:,8]-previous[:,8],0),0,3500)
    result[:,13] += .1
    return result


def inputs(observation,action,previous_observation,previous_action,history_present):
    current = flatten(observation); n = len(current)
    previous = np.zeros_like(current) if previous_observation is None else flatten(previous_observation)
    present = np.full(n,previous_observation is not None) if history_present is None else np.asarray(history_present,dtype=bool)
    if present.any() and previous_observation is None: raise ValueError("history requires an actual previous observation")
    if previous_observation is not None and present.any():
        dt = current[:,13]-previous[:,13]
        if np.any(present & ((dt < .09)|(dt > .11))): raise ValueError("history must be the previous contiguous sensor sample")
    past_action = np.zeros((n,4)) if previous_action is None else np.asarray(previous_action,dtype=float)
    encoded = features(current,action,previous,past_action,present)
    return current,previous,present,encoded


def prior_predict(observation,action,previous_observation=None,previous_action=None,history_present=None):
    current,previous,present,_ = inputs(observation,action,previous_observation,previous_action,history_present)
    usable = (current[:,12] == 1)&(current[:,11] <= .2+1e-9)&(current[:,40:65].sum(axis=1) >= 5)
    return {"observation":causal_prior(current,previous,present),"disagreement":np.zeros(len(current)),"input_usable":usable,
        "source":"conventional_causal_sensor_prior","privileged_inputs":False,
        "known_priors":["observed finite-difference speed and load","observed-heading position integration","local-height persistence","rated bounds","0.1-second scheduled clock"]}


class SensorRepair(nn.Module):
    def __init__(self,proprio_scale,height_scale):
        super().__init__(); self.members = nn.ModuleList()
        for seed in (101,211,307): torch.manual_seed(seed); self.members.append(Member())
        self.register_buffer("proprio_scale",torch.as_tensor(proprio_scale,dtype=torch.float64))
        self.register_buffer("height_scale",torch.as_tensor(height_scale,dtype=torch.float64))

    @torch.no_grad()
    def predict(self,observation,action,previous_observation=None,previous_action=None,history_present=None):
        current,previous,present,encoded = inputs(observation,action,previous_observation,previous_action,history_present)
        prior = causal_prior(current,previous,present); x = torch.as_tensor(encoded); outputs = []
        for member in self.members:
            raw = member(x).numpy().astype(float); p = prior[:,:15]+raw[:,:15]*self.proprio_scale.numpy()
            p[:,2:4] /= np.maximum(np.linalg.norm(p[:,2:4],axis=1),1e-8)[:,None]
            p[:,4] = np.clip(p[:,4],-1.5,2); p[:,8] = np.clip(p[:,8],0,3500); p[:,11] = np.maximum(0,p[:,11])
            p[:,12] = torch.sigmoid(torch.as_tensor(raw[:,12])).numpy(); p[:,13] = current[:,13]+.1; p[:,14] = np.clip(p[:,14],0,1)
            height = np.maximum(0,prior[:,15:40]+raw[:,15:40]*self.height_scale.numpy())
            valid = torch.sigmoid(torch.as_tensor(raw[:,40:65])).numpy()
            outputs.append(np.column_stack((p,height,valid)))
        stack = np.stack(outputs); mean = stack.mean(axis=0)
        mean[:,2:4] /= np.maximum(np.linalg.norm(mean[:,2:4],axis=1),1e-8)[:,None]
        uncertainty = stack.std(axis=0); mask = current[:,40:65]
        squares = (uncertainty[:,0]/.05)**2+(uncertainty[:,1]/.05)**2+(uncertainty[:,4]/.05)**2+(uncertainty[:,8]/50)**2
        squares += ((uncertainty[:,15:40]/.05)**2*mask).sum(axis=1)
        usable = (current[:,12] == 1)&(current[:,11] <= .2+1e-9)&(mask.sum(axis=1) >= 5)
        return {"observation":mean,"disagreement":np.sqrt(squares/(4+mask.sum(axis=1))),"input_usable":usable,
            "source":"sensor_causal_residual_ensemble","privileged_inputs":False,
            "known_priors":["observed finite-difference speed and load","observed-heading position integration","local-height persistence","unit heading","rated bounds","0.1-second scheduled clock"]}


def fit(data,episodes,budget):
    current = data["observation"]; target = data["next_observation"]
    prior = causal_prior(current,data["previous_observation"],data["history_present"])
    delta = target[:,:15]-prior[:,:15]; pscale = np.maximum(delta.std(axis=0),FLOORS); pscale[12:14] = 1
    hscale = np.maximum((target[:,15:40]-prior[:,15:40]).std(axis=0),.01)
    model = SensorRepair(pscale,hscale)
    x = torch.as_tensor(features(current,data["action"],data["previous_observation"],data["previous_action"],data["history_present"]))
    y = torch.as_tensor(delta/pscale,dtype=torch.float32)
    heights = torch.as_tensor((target[:,15:40]-prior[:,15:40])/hscale,dtype=torch.float32)
    masks = torch.as_tensor(target[:,40:65],dtype=torch.float32); fresh = torch.as_tensor(target[:,12],dtype=torch.float32)
    pids = [i for i in range(15) if i not in (12,13)]; histories = []
    for member,seed in zip(model.members,(101,211,307)):
        rng = np.random.default_rng(seed); drawn = rng.integers(0,len(episodes),len(episodes))
        pool = np.concatenate([np.arange(episodes[i]["start"],episodes[i]["stop"]) for i in drawn if episodes[i]["stop"] > episodes[i]["start"]])
        optimiser = torch.optim.Adam(member.parameters(),lr=.001); history = []
        for step in range(1500):
            budget.charge("updates"); rows = rng.choice(pool,256,replace=True); raw = member(x[rows])
            ploss = F.mse_loss(raw[:,pids],y[rows][:,pids])
            hloss = ((raw[:,15:40]-heights[rows]).square()*masks[rows]).sum()/masks[rows].sum().clamp_min(1)
            vloss = F.binary_cross_entropy_with_logits(raw[:,40:65],masks[rows]); floss = F.binary_cross_entropy_with_logits(raw[:,12],fresh[rows])
            loss = ploss+hloss+.25*vloss+.1*floss
            if not torch.isfinite(loss): raise FloatingPointError("nonfinite sensor repair loss")
            optimiser.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(member.parameters(),1.,error_if_nonfinite=True); optimiser.step()
            history.append({"update":step+1,"proprio":float(ploss.detach()),"height":float(hloss.detach()),"validity":float(vloss.detach()),"freshness":float(floss.detach())})
        histories.append({"seed":seed,"episode_draws":drawn.tolist(),"history":history})
    model.eval()
    return model,{"kind":"sensor_causal_residual_v1","input_dimension":139,"target_dimension":65,"proprio_scale":pscale.tolist(),"height_scale":hscale.tolist(),
        "normalisation":"training residuals against declared causal prior only","updates":4500,"members":histories,"privileged_inputs":False,"simulator_queries":0}


def save(path,model,metadata): return checkpoints.save(path,{"kind":"sensor_causal_residual_v1","weights":model.state_dict(),"metadata":metadata})


def load(path):
    payload = checkpoints.load(path)
    if payload["kind"] != "sensor_causal_residual_v1": raise ValueError("sensor repair checkpoint kind differs")
    meta = payload["metadata"]; model = SensorRepair(meta["proprio_scale"],meta["height_scale"])
    model.load_state_dict(payload["weights"]); model.eval()
    if not all(torch.isfinite(p).all() for p in model.parameters()): raise ValueError("nonfinite sensor repair weights")
    return model,meta
