"""Read-only received numeric errors with explicit empty and partial targets."""

import math

from .scoring import vector


def errors(predicted,target,interval_s):
    p=vector(predicted,65);t=vector(target,65)
    if not 0<interval_s<=.1+1e-7:raise ValueError('invalid received comparison interval')
    if abs(interval_s-.1)>1e-7:return None
    mask=t[40:]
    if any(v not in (0,1) for v in mask):raise ValueError('observed target mask must be binary')
    count=int(sum(mask)) if t[11]<=.2 else 0
    height=sum(abs(a-b)*m for a,b,m in zip(p[15:40],t[15:40],mask))/count if count else None
    return dict(position_m=math.dist(p[:2],t[:2]),speed_m_s=abs(p[4]-t[4]),
        carried_kg=abs(p[8]-t[8]),valid_height_mae_m=height,target_valid_cells=count)
