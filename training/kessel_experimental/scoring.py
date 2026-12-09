"""Causal received-observation scores. Empty/partial targets stay unavailable."""

import math

from .contracts import number


def vector(values, size):
    if not isinstance(values, (list,tuple)) or len(values) != size:
        raise ValueError(f"expected {size} numeric values")
    return [number(v) for v in values]


def grid(values):
    if not isinstance(values, (list,tuple)) or len(values) != 5:
        raise ValueError("expected 5 by 5 range grid")
    return [v for row in values for v in vector(row,5)]


def canonical_observation(observation):
    p = vector(observation['proprio'],15)
    heights = grid(observation['local_height_m'])
    mask = grid(observation.get('range_valid',observation.get('range_valid_probability')))
    if p[11] < 0 or not 0 <= p[12] <= 1 or any(h < 0 for h in heights):
        raise ValueError("invalid freshness or heights")
    if any(not 0 <= m <= 1 for m in mask):
        raise ValueError("mask values must be in [0,1]")
    if not math.isclose(math.hypot(p[2],p[3]),1,abs_tol=1e-5):
        raise ValueError("invalid heading representation")
    if 'range_valid' in observation:
        if any(m not in (0,1) for m in mask) or p[12] not in (0,1):
            raise ValueError("observed mask/freshness must be binary")
        mask = [m if p[11] <= 0.2 else 0 for m in mask]
        heights = [h*m for h,m in zip(heights,mask)]
        p[12] = float(p[11] <= 0.2 and any(mask))
    return p, heights, mask


def observation_errors(prediction, target, *, interval_s, horizon_s=0.1):
    number(interval_s); number(horizon_s)
    if interval_s <= 0 or horizon_s <= 0 or interval_s > horizon_s+1e-7:
        raise ValueError("invalid comparison clock")
    p,h,_ = canonical_observation(prediction)
    t,th,mask = canonical_observation(target)
    if any(m not in (0,1) for m in mask):
        raise ValueError("target mask must be observed, not a predicted probability")
    if not math.isclose(interval_s,horizon_s,rel_tol=0,abs_tol=1e-7):
        return None
    count = int(sum(mask))
    angle_p,angle_t = math.atan2(p[2],p[3]),math.atan2(t[2],t[3])
    return {'position_m':math.dist(p[:2],t[:2]),'speed_m_s':abs(p[4]-t[4]),
            'carried_kg':abs(p[8]-t[8]),
            'heading_rad':abs((angle_p-angle_t+math.pi)%(2*math.pi)-math.pi),
            'valid_height_mae_m':sum(abs(a-b)*m for a,b,m in zip(h,th,mask))/count if count else None,
            'target_valid_cells':count}


def summary(values):
    values = sorted(number(v) for v in values if v is not None)
    if not values:
        return {'count':0,'mean':None,'p50':None,'p95':None,'maximum':None}
    def quantile(p):
        at = (len(values)-1)*p
        i = int(at)
        return values[i]+(values[min(i+1,len(values)-1)]-values[i])*(at-i)
    return {'count':len(values),'mean':math.fsum(values)/len(values),
            'p50':quantile(0.5),'p95':quantile(0.95),'maximum':values[-1]}
