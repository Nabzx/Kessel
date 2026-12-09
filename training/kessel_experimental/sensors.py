"""Bounded scalar-channel synthetic sensor faults, isolated from runtime inputs."""

import copy
from dataclasses import asdict, dataclass
import heapq
import math
import random

from .contracts import number, positive

CHANNELS = {
    'x_m':('m','world'),'y_m':('m','world'),'heading_rad':('rad','world'),
    'speed_m_s':('m/s','body'),'articulation_rad':('rad','body'),
    'boom_rad':('rad','body'),'bucket_rad':('rad','body'),'carried_kg':('kg','scalar')}


@dataclass(frozen=True)
class Channel:
    unit: str
    frame: str
    period_s: float = 0.1
    resolution: float = 0.0
    minimum: float = -1000000.0
    maximum: float = 1000000.0
    fixed_bias: float = 0.0
    episode_bias_sigma: float = 0.0
    drift_sigma_per_sqrt_s: float = 0.0
    drift_bound: float = 0.0
    noise_sigma: float = 0.0
    noise_tau_s: float = 0.0
    dropout_enter: float = 0.0
    dropout_exit: float = 1.0
    delay_s: float = 0.0
    delay_jitter_s: float = 0.0
    max_age_s: float = 0.2

    def __post_init__(self):
        if (self.unit,self.frame) not in set(CHANNELS.values()):
            raise ValueError('unsupported channel units/frame')
        for k,v in asdict(self).items():
            if k not in ('unit','frame'): number(v,k)
        positive(self.period_s,'sampling period')
        if self.minimum >= self.maximum or self.max_age_s < 0:
            raise ValueError('invalid channel bounds or age')
        for key in ('resolution','episode_bias_sigma','drift_sigma_per_sqrt_s',
                    'drift_bound','noise_sigma','noise_tau_s','delay_s','delay_jitter_s'):
            if getattr(self,key) < 0: raise ValueError('negative sensor parameter')
        if not 0 <= self.dropout_enter <= 1 or not 0 <= self.dropout_exit <= 1:
            raise ValueError('invalid dropout transition probability')
        if self.drift_sigma_per_sqrt_s and not self.drift_bound:
            raise ValueError('drift requires an explicit positive bound')


def validate_record(record, *, previous=None):
    required = {'version','id','receive_s','origin','channels'}
    if not isinstance(record,dict) or set(record) != required:
        raise ValueError('unknown record fields; privileged inputs are forbidden')
    if record['version'] != 'experimental-observation-1' or record['origin'] != 'synthetic_fault_wrapper':
        raise ValueError('unsupported observation provenance')
    if type(record['id']) is not int or record['id'] < 0 or number(record['receive_s']) < 0:
        raise ValueError('invalid observation identity/clock')
    if previous is not None:
        if record['id'] <= previous['id'] or record['receive_s'] < previous['receive_s']:
            raise ValueError('duplicate/reversed observation identity or receive clock')
    channels = record['channels']
    if not isinstance(channels,dict) or not channels or not set(channels) <= CHANNELS.keys():
        raise ValueError('unknown or empty observed channels')
    for name,sample in channels.items():
        if set(sample) != {'value','capture_s','valid','unit','frame','calibration_id','saturated'}:
            raise ValueError('invalid sample fields')
        if (sample['unit'],sample['frame']) != CHANNELS[name]:
            raise ValueError('channel units/frame differ')
        if sample['calibration_id'] != 'uncalibrated-synthetic-1':
            raise ValueError('wrapper cannot claim machine calibration')
        if type(sample['valid']) is not bool or type(sample['saturated']) is not bool:
            raise ValueError('sample flags must be boolean')
        if sample['capture_s'] is None:
            if sample['value'] is not None or sample['valid'] or sample['saturated']:
                raise ValueError('missing sample must remain unavailable')
        else:
            if not 0 <= number(sample['capture_s']) <= record['receive_s']:
                raise ValueError('sample capture occurs after receive clock')
            number(sample['value'])
            if previous is not None and name in previous['channels']:
                old = previous['channels'][name]['capture_s']
                if old is not None and sample['capture_s'] < old:
                    raise ValueError('stale packet replaced a newer capture')
    return record


class SensorStream:
    """Call capture with current synthetic truth; never backfill unobserved history.

    Per-channel RNG, bias, OU noise, drift, sample clock, burst state and delivery
    queues are part of the snapshot. A delayed old packet cannot replace a newer
    capture. Held readings carry their original time and expire by max_age_s.
    """

    def __init__(self, channels, *, seed=0, queue_cap=256):
        if not isinstance(channels,dict) or not channels or not set(channels) <= CHANNELS.keys():
            raise ValueError('named scalar sensor channels required')
        if type(seed) is not int or type(queue_cap) is not int or not 1 <= queue_cap <= 4096:
            raise ValueError('integer seed and bounded queue required')
        self.channels = dict(sorted(channels.items()))
        self.seed,self.queue_cap = seed,queue_cap
        self.rng,self.states = {},{}
        for i,(name,spec) in enumerate(self.channels.items()):
            if not isinstance(spec,Channel) or (spec.unit,spec.frame) != CHANNELS[name]:
                raise ValueError('channel specification differs from declared contract')
            rng = self.rng[name] = random.Random(f'{seed}:{i}:{name}')
            self.states[name] = {'bias':spec.fixed_bias+rng.gauss(0,spec.episode_bias_sigma),
                'drift':0.0,'noise':rng.gauss(0,spec.noise_sigma),'dropout':False,
                'next_capture_s':0.0,'last_sample_s':None,'received':None}
        self.queue = []
        self.sequence = self.record_id = 0
        self.now_s = 0.0
        self.last_capture_call_s = None
        self.counts = dict(captured=0,dropped=0,skipped_capture_slots=0,
                           stale_packets=0,overflow_packets=0,delivered=0)

    def capture(self, truth, now_s):
        number(now_s)
        if now_s < self.now_s or (self.last_capture_call_s is not None and now_s <= self.last_capture_call_s):
            raise ValueError('capture calls require increasing clocks')
        if set(truth) != set(self.channels): raise ValueError('truth channels differ')
        for value in truth.values(): number(value)
        self.now_s = now_s
        self.last_capture_call_s = now_s
        for name,spec in self.channels.items():
            state,rng = self.states[name],self.rng[name]
            if now_s+1e-12 < state['next_capture_s']: continue
            skipped = max(0,int(math.floor((now_s-state['next_capture_s']+1e-12)/spec.period_s)))
            self.counts['skipped_capture_slots'] += skipped
            state['next_capture_s'] += (skipped+1)*spec.period_s
            elapsed = spec.period_s if state['last_sample_s'] is None else now_s-state['last_sample_s']
            state['last_sample_s'] = now_s
            drift = state['drift']+rng.gauss(0,spec.drift_sigma_per_sqrt_s*math.sqrt(elapsed))
            state['drift'] = max(-spec.drift_bound,min(spec.drift_bound,drift))
            if spec.noise_tau_s:
                rho = math.exp(-elapsed/spec.noise_tau_s)
                state['noise'] = rho*state['noise']+rng.gauss(0,spec.noise_sigma*math.sqrt(-math.expm1(-2*elapsed/spec.noise_tau_s)))
            else:
                state['noise'] = rng.gauss(0,spec.noise_sigma)
            if state['dropout']:
                state['dropout'] = not (rng.random() < spec.dropout_exit)
            else:
                state['dropout'] = rng.random() < spec.dropout_enter
            self.counts['captured'] += 1
            if state['dropout']:
                self.counts['dropped'] += 1; continue
            noisy = truth[name]+state['bias']+state['drift']+state['noise']
            quantised = round(noisy/spec.resolution)*spec.resolution if spec.resolution else noisy
            value = min(spec.maximum,max(spec.minimum,quantised))
            sample = dict(value=value,capture_s=now_s,valid=True,unit=spec.unit,frame=spec.frame,
                          calibration_id='uncalibrated-synthetic-1',saturated=value != quantised)
            due = now_s+max(0,spec.delay_s+rng.gauss(0,spec.delay_jitter_s))
            if len(self.queue) >= self.queue_cap:
                self.counts['overflow_packets'] += 1; continue
            self.sequence += 1
            heapq.heappush(self.queue,(due,self.sequence,name,sample))

    def receive(self, now_s):
        number(now_s)
        if now_s < self.now_s: raise ValueError('receive clock moved backwards')
        self.now_s = now_s
        while self.queue and self.queue[0][0] <= now_s:
            _,_,name,sample = heapq.heappop(self.queue)
            previous = self.states[name]['received']
            if previous is not None and sample['capture_s'] <= previous['capture_s']:
                self.counts['stale_packets'] += 1
            else:
                self.states[name]['received'] = sample
                self.counts['delivered'] += 1
        values = {}
        for name,spec in self.channels.items():
            sample = self.states[name]['received']
            if sample is None:
                values[name] = dict(value=None,capture_s=None,valid=False,unit=spec.unit,frame=spec.frame,
                    calibration_id='uncalibrated-synthetic-1',saturated=False)
            else:
                values[name] = dict(sample,valid=now_s-sample['capture_s'] <= spec.max_age_s+1e-12)
        record = dict(version='experimental-observation-1',id=self.record_id,receive_s=now_s,
                      origin='synthetic_fault_wrapper',channels=values)
        self.record_id += 1
        return validate_record(record)

    def state_dict(self):
        return copy.deepcopy(dict(version='experimental-sensor-state-1',seed=self.seed,
            channels={k:asdict(v) for k,v in self.channels.items()},queue_cap=self.queue_cap,
            states=self.states,queue=self.queue,sequence=self.sequence,record_id=self.record_id,
            now_s=self.now_s,last_capture_call_s=self.last_capture_call_s,counts=self.counts,
            rng={k:v.getstate() for k,v in self.rng.items()}))

    @classmethod
    def restore(cls, saved):
        if saved['version'] != 'experimental-sensor-state-1': raise ValueError('unknown snapshot')
        stream = cls({k:Channel(**v) for k,v in saved['channels'].items()},
                     seed=saved['seed'],queue_cap=saved['queue_cap'])
        def tuples(value): return tuple(tuples(v) for v in value) if isinstance(value,(tuple,list)) else value
        for name,state in saved['rng'].items(): stream.rng[name].setstate(tuples(state))
        for key in ('states','sequence','record_id','now_s','last_capture_call_s','counts'):
            setattr(stream,key,copy.deepcopy(saved[key]))
        stream.queue = [(t,n,k,copy.deepcopy(v)) for t,n,k,v in saved['queue']]
        heapq.heapify(stream.queue)
        return stream
