"""Causal observation windows and calibrated local sampling geometry, without physics."""
import numpy as np

WINDOW = 6


def window_indices(data):
    n = len(data["action"]); index = np.full((n,WINDOW),-1,dtype=np.int64); index[:,0] = np.arange(n)
    for lag in range(1,WINDOW):
        candidate = np.arange(n)-lag; safe = np.maximum(candidate,0); following = np.minimum(safe+1,n-1)
        valid = (candidate >= 0)&(index[:,lag-1] >= 0)&(data["recording_id"] == data["recording_id"][safe])
        valid &= data["history_present"][following]
        valid &= np.isclose(data["observation"][:,13]-data["observation"][safe,13],lag*.1,rtol=0,atol=1e-7)
        valid &= (data["previous_observation"][following] == data["observation"][safe]).all(axis=1)
        index[valid,lag] = candidate[valid]
    return index


def gather(data,index):
    present = index >= 0; safe = np.maximum(index,0)
    history = data["observation"][safe].copy(); actions = data["action"][safe].copy()
    history[~present] = 0; actions[~present] = 0
    return history,actions,present


def sample_points(proprio):
    p = np.asarray(proprio,dtype=float)
    if p.shape[-1] != 15 or not np.isfinite(p).all(): raise ValueError("finite numeric proprioception required")
    yaw = np.arctan2(p[...,2],p[...,3]); front_yaw = yaw+p[...,5]
    rear = np.stack((np.cos(yaw),np.sin(yaw)),axis=-1)
    front = np.stack((np.cos(front_yaw),np.sin(front_yaw)),axis=-1)
    left = np.stack((-np.sin(front_yaw),np.cos(front_yaw)),axis=-1)
    mouth = p[...,:2]+1.8*rear+(1.6+1.2*np.cos(p[...,6]))[...,None]*front
    along,across = np.meshgrid(np.arange(-1,4)*.75,np.arange(-2,3)*.75,indexing="ij")
    return mouth[...,None,:]+along.ravel()[...,None]*front[...,None,:]+across.ravel()[...,None]*left[...,None,:]


def load_trend(history,present):
    times = -np.arange(WINDOW)*.1; count = present.sum(axis=1)
    tmean = (present*times).sum(axis=1)/np.maximum(count,1)
    ymean = (present*history[:,:,8]).sum(axis=1)/np.maximum(count,1)
    centred = times[None,:]-tmean[:,None]
    denominator = (centred**2*present).sum(axis=1)
    slope = (centred*(history[:,:,8]-ymean[:,None])*present).sum(axis=1)/np.maximum(denominator,1e-12)
    return np.clip(ymean+slope*(.1-tmean),0,3500)


def neighbours(history,present,predicted_proprio):
    """Bound memory by passing at most 512 rows; nearest three fresh sample points."""
    n = len(history)
    if n > 512 or history.shape != (n,WINDOW,65) or present.shape != (n,WINDOW): raise ValueError("six-sample batch cap/shape differs")
    points = sample_points(history[:,:,:15]).reshape(n,WINDOW*25,2); future = sample_points(predicted_proprio)
    valid = (history[:,:,40:65] == 1)&present[:,:,None]&(history[:,:,12,None] == 1)&(history[:,:,11,None] <= .2+1e-9)
    valid = valid.reshape(n,WINDOW*25); heights = history[:,:,15:40].reshape(n,WINDOW*25)
    ages = np.repeat(np.arange(WINDOW),25)
    delta = points[:,None,:,:]-future[:,:,None,:]; distance2 = (delta**2).sum(axis=-1)
    cost = distance2+.0025*ages[None,None,:]; cost = np.where(valid[:,None,:],cost,np.inf)
    selected = np.argpartition(cost,2,axis=-1)[:,:,:3]
    chosen_cost = np.take_along_axis(cost,selected,axis=-1)
    order = np.argsort(chosen_cost,axis=-1,kind="stable"); selected = np.take_along_axis(selected,order,axis=-1)
    possible = np.take_along_axis(valid[:,None,:].repeat(25,axis=1),selected,axis=-1)
    height = np.take_along_axis(heights[:,None,:].repeat(25,axis=1),selected,axis=-1)
    distances = np.sqrt(np.take_along_axis(distance2,selected,axis=-1))
    age = ages[selected]; height = np.where(possible,height,0); distances = np.where(possible,distances,10.)
    weights = possible/np.maximum(distances,.01)**2
    weighted = (height*weights).sum(axis=-1)/np.maximum(weights.sum(axis=-1),1e-12)
    nearest = height[:,:,0]
    return {"nearest":nearest,"weighted":weighted,"heights":height,"distance":distances,"age":age,"valid":possible,
        "contrast":np.max(height,axis=-1)-np.min(height,axis=-1)}
