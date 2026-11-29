"""Frozen observed-motion forecast plus temporal load/height residual heads."""
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from kessel_training import checkpoints
from .sensor_model import flatten, observations, features
from .sensor_repair_model import load as load_base
from .sensor_temporal_geometry import WINDOW, neighbours, load_trend, sample_points


def validate(history,actions,present):
    if set(history) != {"proprio","local_height_m","range_valid"}: raise ValueError("only numeric sensor history is accepted")
    p = np.asarray(history["proprio"],dtype=float); height = np.asarray(history["local_height_m"],dtype=float); mask = np.asarray(history["range_valid"],dtype=float)
    if p.ndim != 3 or p.shape[1:] != (WINDOW,15) or not 0 < len(p) <= 512 or height.shape != (len(p),WINDOW,5,5) or mask.shape != height.shape: raise ValueError("six-sample sensor history shape/batch cap differs")
    present = np.asarray(present); actions = np.asarray(actions,dtype=float)
    if present.shape != p.shape[:2] or not np.isin(present,(0,1)).all() or actions.shape != (len(p),WINDOW,4) or not np.isfinite(actions).all() or (abs(actions) > 1).any(): raise ValueError("binary history presence and normalised actions required")
    present = present.astype(bool)
    if not present[:,0].all() or (present[:,1:]&~present[:,:-1]).any(): raise ValueError("history must be a consecutive prefix beginning at current input")
    elapsed = p[:,0,13,None]-p[:,:,13]
    if np.any(present&~np.isclose(elapsed,.1*np.arange(WINDOW),atol=1e-7,rtol=0)): raise ValueError("future, gapped or reordered history")
    flat = flatten({"proprio":p.reshape(-1,15),"local_height_m":height.reshape(-1,5,5),"range_valid":mask.reshape(-1,5,5)}).reshape(len(p),WINDOW,65)
    flat[~present] = 0; actions = actions.copy(); actions[~present] = 0
    return flat,actions,present


def history_observations(flat):
    return {"proprio":flat[:,:,:15],"local_height_m":flat[:,:,15:40].reshape(-1,WINDOW,5,5),"range_valid":flat[:,:,40:65].reshape(-1,WINDOW,5,5)}


def prepare(history,actions,present,base):
    current = history[:,0]; previous = history[:,1]
    base_prediction = base.predict(observations(current),actions[:,0],observations(previous),actions[:,1],present[:,1])
    predicted = base_prediction["observation"]; local = neighbours(history,present,predicted[:,:15]); n = len(history)
    old = features(current,actions[:,0],previous,actions[:,1],present[:,1])
    load = np.column_stack((old,history[:,:,8]/3500,(current[:,8,None]-history[:,:,8])*present/100,present,
        history[:,:,4]/2,history[:,:,40:65].mean(axis=2),predicted[:,8]/3500,load_trend(history,present)/3500)).astype(np.float32)
    along,across = np.meshgrid(np.arange(-1,4)/3,np.arange(-2,3)/2,indexing="ij")
    coordinates = np.broadcast_to(np.column_stack((along.ravel(),across.ravel())),(n,25,2))
    context = np.column_stack((current[:,4]/2,predicted[:,4]/2,current[:,6]/1.1,current[:,7],actions[:,0,0],actions[:,0,2],actions[:,0,3]))
    context = np.broadcast_to(context[:,None,:],(n,25,7))
    motion = np.linalg.norm(sample_points(current[:,:15])-sample_points(predicted[:,:15]),axis=-1)
    height = np.concatenate((local["heights"]/1.5,local["distance"]/.75,local["age"]/5,local["valid"],
        current[:,15:40,None]/1.5,current[:,40:65,None],predicted[:,15:40,None]/1.5,coordinates,context,local["contrast"][:,:,None]/1.5,motion[:,:,None]/.75),axis=2).astype(np.float32)
    count = np.maximum(present.sum(axis=1),1); mean = (history[:,:,8]*present).sum(axis=1)/count
    load_std = np.sqrt(((history[:,:,8]-mean[:,None])**2*present).sum(axis=1)/count)
    confidence = np.column_stack((load,local["distance"][:,:,0].mean(axis=1)/.75,np.percentile(local["distance"][:,:,0],95,axis=1)/.75,
        local["contrast"].mean(axis=1)/1.5,1-current[:,40:65].mean(axis=1),load_std/50)).astype(np.float32)
    if load.shape != (n,171) or height.shape != (n,25,26) or confidence.shape != (n,176): raise AssertionError("temporal feature dimensions differ")
    if not all(np.isfinite(a).all() for a in (load,height,confidence)): raise ValueError("nonfinite temporal features")
    return {"load":load,"height":height,"confidence":confidence,"nearest":local["nearest"],"base":predicted,"input_usable":base_prediction["input_usable"]}


def network(size,width,output): return nn.Sequential(nn.Linear(size,width),nn.SiLU(),nn.Linear(width,width),nn.SiLU(),nn.Linear(width,output))


class Heads(nn.Module):
    def __init__(self):
        super().__init__(); self.load = network(171,64,1); self.height = network(26,32,1)
        for head in (self.load,self.height): nn.init.zeros_(head[-1].weight); nn.init.zeros_(head[-1].bias)


class TemporalModel(nn.Module):
    def __init__(self,load_scale,height_scale,base):
        super().__init__(); self.base = base; self.members = nn.ModuleList()
        for seed in (101,211,307): torch.manual_seed(seed); self.members.append(Heads())
        torch.manual_seed(409); self.confidence = network(176,64,4)
        self.register_buffer("load_scale",torch.tensor(float(load_scale),dtype=torch.float64))
        self.register_buffer("height_scale",torch.tensor(float(height_scale),dtype=torch.float64))
        for p in self.base.parameters(): p.requires_grad_(False)

    @torch.no_grad()
    def predict_prepared(self,prepared):
        load_x = torch.as_tensor(prepared["load"]); height_x = torch.as_tensor(prepared["height"]); outputs = []
        for member in self.members:
            observation = prepared["base"].copy()
            observation[:,8] = np.clip(observation[:,8]+member.load(load_x).numpy()[:,0]*self.load_scale.item(),0,3500)
            observation[:,15:40] = np.maximum(0,prepared["nearest"]+member.height(height_x).numpy()[:,:,0]*self.height_scale.item())
            outputs.append(observation)
        ensemble = np.stack(outputs); mean = ensemble.mean(axis=0); spread = ensemble.std(axis=0)
        score = F.softplus(self.confidence(torch.as_tensor(prepared["confidence"]))).numpy().astype(float)
        combined = score.max(axis=1)+np.sqrt(((spread[:,8]/50)**2+((spread[:,15:40]/.05)**2).mean(axis=1))/2)
        return {"observation":mean,"disagreement":combined,"input_usable":prepared["input_usable"],"expected_errors":score,
            "source":"temporal_sensor_residual_ensemble","privileged_inputs":False,
            "known_priors":["frozen observed-motion prior","known sensor mount calibration","nearest valid temporal sample","rated load and nonnegative height"]}

    def predict(self,history,actions,present):
        history,actions,present = validate(history,actions,present)
        return self.predict_prepared(prepare(history,actions,present,self.base))


def fit(prepared,target,recording_ids,episodes,budget,base):
    main = recording_ids%5 != 0; confidence_rows = np.flatnonzero(~main); main_episodes = [e for e in episodes if e["id"]%5 != 0]
    ld = target[:,8]-prepared["base"][:,8]; hd = target[:,15:40]-prepared["nearest"]
    mask = target[:,40:65]; eligible = (mask == 1)&main[:,None]
    load_scale = max(float(ld[main].std()),1.); height_scale = max(float(hd[eligible].std()),.01)
    model = TemporalModel(load_scale,height_scale,base)
    x = torch.as_tensor(prepared["load"]); hx = torch.as_tensor(prepared["height"])
    ly = torch.as_tensor(ld/load_scale,dtype=torch.float32); hy = torch.as_tensor(hd/height_scale,dtype=torch.float32); valid = torch.as_tensor(mask,dtype=torch.float32)
    histories = []
    for member,seed in zip(model.members,(101,211,307)):
        rng = np.random.default_rng(seed); drawn = rng.integers(0,len(main_episodes),len(main_episodes))
        pool = np.concatenate([np.arange(main_episodes[i]["start"],main_episodes[i]["stop"]) for i in drawn])
        optimiser = torch.optim.Adam(member.parameters(),lr=.001); history = []
        for step in range(1500):
            budget.charge("updates"); rows = rng.choice(pool,128,replace=True)
            load_loss = F.mse_loss(member.load(x[rows])[:,0],ly[rows])
            h = member.height(hx[rows])[:,:,0]; height_loss = ((h-hy[rows]).square()*valid[rows]).sum()/valid[rows].sum().clamp_min(1)
            loss = load_loss+height_loss
            if not torch.isfinite(loss): raise FloatingPointError("nonfinite temporal residual loss")
            optimiser.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(member.parameters(),1.,error_if_nonfinite=True); optimiser.step()
            history.append({"update":step+1,"load":float(load_loss.detach()),"height":float(height_loss.detach())})
        histories.append({"seed":seed,"episode_draws":[main_episodes[i]["id"] for i in drawn],"history":history})
    # Confidence labels are computed after head fitting on reserved episodes.
    predictions = []
    for start in range(0,len(confidence_rows),512):
        ids = confidence_rows[start:start+512]
        predictions.append(model.predict_prepared({k:v[ids] for k,v in prepared.items()})["observation"])
    p = np.concatenate(predictions); y = target[confidence_rows]; vm = y[:,40:65]
    errors = np.column_stack((np.linalg.norm(p[:,:2]-y[:,:2],axis=1)/.05,abs(p[:,4]-y[:,4])/.05,abs(p[:,8]-y[:,8])/50,
        (abs(p[:,15:40]-y[:,15:40])*vm).sum(axis=1)/np.maximum(vm.sum(axis=1),1)/.05))
    cx = torch.as_tensor(prepared["confidence"][confidence_rows]); cy = torch.as_tensor(errors,dtype=torch.float32)
    optimiser = torch.optim.Adam(model.confidence.parameters(),lr=.001); rng = np.random.default_rng(409); history = []
    for step in range(1000):
        budget.charge("updates"); rows = rng.integers(0,len(cx),256)
        loss = F.smooth_l1_loss(F.softplus(model.confidence(cx[rows])),cy[rows])
        if not torch.isfinite(loss): raise FloatingPointError("nonfinite confidence loss")
        optimiser.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(model.confidence.parameters(),1.,error_if_nonfinite=True); optimiser.step()
        history.append({"update":step+1,"loss":float(loss.detach())})
    model.eval()
    return model,{"kind":"temporal_sensor_residual_v1","updates":5500,"load_scale":load_scale,"height_scale":height_scale,
        "main_episode_ids":[e["id"] for e in main_episodes],"confidence_episode_ids":[e["id"] for e in episodes if e["id"]%5 == 0],
        "members":histories,"confidence_history":history,"privileged_inputs":False,"physical_queries":0}


def save(path,model,metadata): return checkpoints.save(path,{"kind":"temporal_sensor_residual_v1","weights":model.state_dict(),"metadata":metadata})


def load(path,base_path):
    payload = checkpoints.load(path)
    if payload["kind"] != "temporal_sensor_residual_v1": raise ValueError("temporal checkpoint kind differs")
    meta = payload["metadata"]; base,_ = load_base(base_path); model = TemporalModel(meta["load_scale"],meta["height_scale"],base)
    model.load_state_dict(payload["weights"]); model.eval()
    if not all(torch.isfinite(p).all() for p in model.parameters()): raise ValueError("nonfinite temporal checkpoint")
    return model,meta
