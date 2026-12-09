"""Observed causal windows and separate received targets, without model fitting."""

from .qualification import sha256
from .scoring import canonical_observation, vector


def windows(trace,source_sha256,*,length=6):
    sha256(source_sha256)
    if type(length) is not int or not 1 <= length <= 64:
        raise ValueError('bounded sequence length required')
    frames = trace['frames']
    if not isinstance(frames,list) or not 2 <= len(frames) <= 1001:
        raise ValueError('bounded trajectory required')
    samples = []
    warmup = gaps = partial = 0
    for i in range(len(frames)-1):
        if i+1 < length:
            warmup += 1; continue
        history = frames[i+1-length:i+1]
        # Exported recordings are one trajectory. Explicit reset/episode markers
        # in later formats must never let a history cross a terminal boundary.
        if any(f.get('terminated',False) or f.get('truncated',False) for f in history[:-1]):
            gaps += 1; continue
        identifiers = [f.get('episode_id') for f in [*history,frames[i+1]]]
        if len(set(identifiers)) > 1:
            gaps += 1; continue
        if any(abs(b['t_s']-a['t_s']-0.1) > 1e-7 for a,b in zip(history,history[1:])):
            gaps += 1; continue
        dt = frames[i+1]['t_s']-frames[i]['t_s']
        if abs(dt-0.1) > 1e-7:
            partial += 1; continue
        observations,actions = [],[]
        for offset,frame in enumerate(history):
            p,h,m = canonical_observation(frame['observation'])
            observations.append(p+h+m)
            at = i+1-length+offset
            prior = frames[at-1].get('action') if at else None
            actions.append(vector(prior,4) if prior is not None else None)
        p,h,m = canonical_observation(frames[i+1]['observation'])
        samples.append({'trajectory_sha256':source_sha256,'decision':i,
            'input':{'observations':observations,'previous_applied_actions':actions,
                     'proposed_action':vector(frames[i]['action'],4)},
            'target':{'received_observation':p+h+m,'interval_s':dt}})
    return {'samples':samples,'excluded':{'warmup':warmup,'clock_gap':gaps,'partial_horizon':partial},
            'source_sha256':source_sha256,'input_kind':'observed_numeric_history_and_recorded_actions'}
